"""Reply and Resolution Assistant: tickets, drafts, human-reviewed replies, statuses."""
import re
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.database import db, now, out
from app.security import get_current_user, rate_limit, require
from plugins.assistant import safety
from plugins.audit.service import log
from plugins.knowledge.service import CATEGORIES, good, search
from plugins.records.access import authorize_record, treating_doctors
from plugins.tickets.service import MEDICAL, PLACEHOLDER, can_open, create_ticket, event, make_draft, scope

router = APIRouter(prefix="/api/v1/tickets", tags=["tickets"])
Status = Literal["Open", "Replied", "Resolved"]
STATUSES = ("Open", "Replied", "Resolved")
responders = require("support", "doctor", "admin")


class Trimmed(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def trim(cls, v):
        return v.strip() if isinstance(v, str) else v


class NewTicket(Trimmed):
    subject: str = Field(min_length=4, max_length=120)
    description: str = Field(min_length=5, max_length=3000)
    category: Literal[tuple(CATEGORIES + [MEDICAL])]
    doctor_id: str = Field(default="", max_length=40)
    patient_id: str = Field(default="", max_length=20)  # a family member, or empty for yourself


class Body(Trimmed):
    body: str = Field(min_length=2, max_length=4000)


class Reply(Body):
    resolve: bool = False


class Change(BaseModel):
    status: Status | None = None
    assigned_to: str | None = Field(default=None, max_length=40)


def load(ticket_id: str, user: dict) -> dict:
    ticket = db.tickets.find_one({"_id": ticket_id})
    if not ticket or not can_open(user, ticket):
        log(user, "tried to open ticket", detail=ticket_id, allowed=False)
        raise HTTPException(404, "Ticket not found.")
    return ticket


def view(ticket: dict, user: dict) -> dict:
    if user["role"] == "patient":
        # Drafts are internal until a person sends them
        ticket = {k: v for k, v in ticket.items() if k not in ("draft", "medical", "raised_by")}
        ticket["messages"] = [{k: v for k, v in m.items() if not k.startswith("draft_")} for m in ticket["messages"]]
    return out(ticket)


@router.get("")
def list_tickets(status: Status | None = None, category: str = "", q: str = "", mine: bool = False, patient_id: str = "",
                 user: dict = Depends(get_current_user)):
    base = scope(user)
    if patient_id:
        # $and keeps the access scope in force whatever id is asked for
        base = {"$and": [base, {"patient_id": patient_id}]}
    counts = {s: db.tickets.count_documents({**base, "status": s}) for s in STATUSES}
    query = dict(base)
    if status:
        query["status"] = status
    if category:
        query["category"] = category
    if mine:
        query["assigned_to"] = str(user["_id"])
    if q.strip():
        rx = {"$regex": re.escape(q.strip()[:80]), "$options": "i"}
        query["$or"] = [{f: rx} for f in ("_id", "subject", "patient_name", "patient_id")]
    fields = {"messages": 0, "events": 0, "draft": 0, "medical": 0, "raised_by": 0}
    rows = list(db.tickets.find(query, fields).sort("updated_at", -1).limit(200))
    return out({"tickets": rows, "counts": counts})


@router.get("/staff")
def staff(user: dict = Depends(require("support", "admin"))):
    return out(list(db.users.find({"role": "support", "active": True}, {"name": 1})))


@router.post("/check")
def check_before_sending(body: dict, user: dict = Depends(require("patient"))):
    """While a patient types: help articles that may already solve it, and safety hints.
    A POST, so health questions never end up in URLs or access logs."""
    q = str(body.get("text", ""))[:1500]
    patient = authorize_record(user, str(body.get("patient_id") or user["patient_id"]))
    medical, emergency = safety.is_clinical(q), safety.is_emergency(q)
    return out({"faqs": [] if medical or emergency else good(search(q, 2)), "medical": medical or emergency,
                "emergency": emergency, "doctors": treating_doctors(patient["_id"])})


@router.post("", status_code=201)
def new_ticket(body: NewTicket, tasks: BackgroundTasks, user: dict = Depends(require("patient"))):
    rate_limit(f"ticket:{user['_id']}", 10, 60)
    ticket = create_ticket(user, body.subject, body.description, body.category, doctor_id=body.doctor_id,
                           patient_id=body.patient_id)
    tasks.add_task(make_draft, ticket["_id"])
    return view(ticket, user)


@router.get("/{ticket_id}")
def get_ticket(ticket_id: str, user: dict = Depends(get_current_user)):
    return view(load(ticket_id, user), user)


@router.post("/{ticket_id}/draft")
def redraft(ticket_id: str, user: dict = Depends(responders)):
    load(ticket_id, user)
    rate_limit(f"draft:{user['_id']}", 15, 60)
    make_draft(ticket_id)
    return view(load(ticket_id, user), user)


@router.post("/{ticket_id}/reply")
def reply(ticket_id: str, body: Reply, user: dict = Depends(responders)):
    """The only way a reply reaches a patient: a signed-in person presses send."""
    ticket = load(ticket_id, user)
    if ticket["status"] == "Resolved":
        raise HTTPException(409, "Reopen the ticket before replying.")
    if PLACEHOLDER in body.body or "[name]" in body.body:
        raise HTTPException(422, "Replace the text in square brackets before sending.")
    draft = ticket.get("draft")
    used = None if not draft else ("sent as drafted" if draft["body"].strip() == body.body else "edited before sending")
    status = "Resolved" if body.resolve else "Replied"
    message = {"id": str(ObjectId()), "from": user["role"], "name": user["name"], "body": body.body, "at": now(),
               "draft_use": used, "draft_mode": draft["mode"] if draft else None}
    change: dict = {"status": status, "draft": None, "updated_at": now()}
    if user["role"] == "support" and not ticket["assigned_to"]:
        change |= {"assigned_to": str(user["_id"]), "assigned_name": user["name"]}
    # Match the conversation we read, so two staff members cannot both answer the same message
    saved = db.tickets.update_one(
        {"_id": ticket_id, "queue": ticket["queue"], "messages": {"$size": len(ticket["messages"])}},
        {"$set": change, "$push": {"messages": message, "events": event(f"{user['name']} replied, marked {status}")}})
    if not saved.modified_count:
        raise HTTPException(409, "This ticket just changed. Reload it and check before sending.")
    log(user, "sent reply", patient_id=ticket["patient_id"], detail=ticket_id)
    return view(load(ticket_id, user), user)


@router.post("/{ticket_id}/message")
def patient_message(ticket_id: str, body: Body, tasks: BackgroundTasks, user: dict = Depends(require("patient"))):
    """A patient's follow-up reopens the ticket and gets a fresh draft."""
    ticket = load(ticket_id, user)
    rate_limit(f"ticket:{user['_id']}", 10, 60)
    message = {"id": str(ObjectId()), "from": "patient", "name": user["name"], "body": body.body, "at": now()}
    urgent = safety.is_emergency(body.body)
    change = {"status": "Open", "draft": None, "updated_at": now(), "emergency": ticket["emergency"] or urgent,
              "medical": ticket["medical"] or urgent or safety.is_clinical(body.body)}
    db.tickets.update_one({"_id": ticket_id}, {"$set": change, "$push": {"messages": message, "events": event("Patient replied, reopened")}})
    tasks.add_task(make_draft, ticket_id)
    return view(load(ticket_id, user), user)


@router.patch("/{ticket_id}")
def change_ticket(ticket_id: str, body: Change, tasks: BackgroundTasks, user: dict = Depends(get_current_user)):
    ticket = load(ticket_id, user)
    change: dict = {}
    events = []
    if body.status and body.status != ticket["status"]:
        if user["role"] == "patient" and body.status != "Resolved":
            raise HTTPException(403, "Reply on the ticket to reopen it.")
        if body.status == "Replied" and not any(m["from"] != "patient" for m in ticket["messages"]):
            raise HTTPException(409, "Send a reply first. The status then changes by itself.")
        change["status"] = body.status
        events.append(event(f"{user['name']} marked it {body.status}"))
    if body.assigned_to is not None:
        if user["role"] not in ("support", "admin"):
            raise HTTPException(403, "Only support staff can assign tickets.")
        person = None
        if body.assigned_to:
            if ObjectId.is_valid(body.assigned_to):
                person = db.users.find_one({"_id": ObjectId(body.assigned_to), "role": "support", "active": True})
            if not person:
                raise HTTPException(422, "Choose an active support member.")
        change |= {"assigned_to": body.assigned_to or None, "assigned_name": person["name"] if person else None}
        events.append(event(f"Assigned to {person['name']}" if person else "Unassigned"))
    if change:
        db.tickets.update_one({"_id": ticket_id}, {"$set": {**change, "updated_at": now()}, "$push": {"events": {"$each": events}}})
        log(user, "updated ticket", detail=ticket_id)
        if change.get("status") == "Open" and not ticket.get("draft"):
            tasks.add_task(make_draft, ticket_id)
    return view(load(ticket_id, user), user)


@router.post("/{ticket_id}/escalate")
def escalate(ticket_id: str, tasks: BackgroundTasks, user: dict = Depends(require("support", "admin"))):
    """Support hands a medical question to a treating doctor and loses sight of it."""
    ticket = load(ticket_id, user)
    doctors = treating_doctors(ticket["patient_id"])
    if not doctors:
        raise HTTPException(409, "This patient has not visited a doctor yet. Ask them to book a visit.")
    d = doctors[0]
    db.tickets.update_one({"_id": ticket_id}, {
        "$set": {"queue": "doctor", "doctor_id": d["id"], "assigned_to": None, "assigned_name": d["name"], "medical": True,
                 "category": MEDICAL, "status": "Open", "draft": None, "updated_at": now()},
        "$push": {"events": event(f"{user['name']} passed this to {d['name']}")}})
    log(user, "escalated to doctor", patient_id=ticket["patient_id"], detail=ticket_id)
    tasks.add_task(make_draft, ticket_id)
    return {"sent_to": d["name"]}
