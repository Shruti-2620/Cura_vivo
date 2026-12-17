"""Ticket rules shared by the ticket form, Curo and the staff inbox."""
from fastapi import HTTPException

from app.database import db, next_id, now
from plugins.assistant import curo, safety
from plugins.audit.service import log
from plugins.records.access import authorize_record, can_act_for, has_treated, people_for, treating_doctors

MEDICAL = "Medical question"
PLACEHOLDER = "[Write your advice here]"


def event(text: str) -> dict:
    return {"at": now(), "text": text}


def create_ticket(user: dict, subject: str, description: str, category: str, *, patient_id: str = "",
                  doctor_id: str = "", source: str = "form") -> dict:
    """Medical questions go to a treating doctor; everything else goes to support with a drafted reply."""
    patient = authorize_record(user, patient_id or user["patient_id"])
    text = f"{subject}\n{description}"
    emergency = safety.is_emergency(text)
    medical = category == MEDICAL or emergency or safety.is_clinical(text)
    if category == "General":
        category = curo.guess_category(text)
    doctors = treating_doctors(patient["_id"]) if medical else []
    if doctor_id and medical and doctor_id not in [d["id"] for d in doctors]:
        raise HTTPException(422, "Choose a doctor this person has visited.")
    doctor = next((d for d in doctors if d["id"] == doctor_id), doctors[0] if doctors else None)
    ticket = {
        "_id": next_id("TKT"), "patient_id": patient["_id"], "patient_name": patient["name"],
        "raised_by": user["_id"], "raised_by_name": user["name"], "subject": subject,
        "description": description, "category": MEDICAL if medical else category, "medical": medical, "source": source,
        "queue": "doctor" if doctor else "support", "doctor_id": doctor["id"] if doctor else None,
        "assigned_to": None, "assigned_name": doctor["name"] if doctor else None, "status": "Open", "messages": [],
        "events": [event(f"Sent to {doctor['name']}" if doctor else "Sent to support")], "draft": None,
        "emergency": emergency, "created_at": now(), "updated_at": now(),
    }
    db.tickets.insert_one(ticket)
    log(user, "raised ticket", patient_id=patient["_id"], detail=ticket["_id"])
    return ticket


def make_draft(ticket_id: str) -> None:
    """Runs after the ticket is saved, so a slow model never delays the patient."""
    ticket = db.tickets.find_one({"_id": ticket_id})
    if not ticket:
        return
    # The reply is addressed to whoever wrote in, who may be a guardian
    first = ticket["raised_by_name"].split()[0]
    if ticket["queue"] == "doctor":
        # Doctors get a frame to complete, never AI-written medical advice
        draft = {"body": f"Hi {first},\n\nThank you for your question.\n\n{PLACEHOLDER}\n\n{ticket['assigned_name']}",
                 "mode": "template", "sources": [], "note": "Medical advice is written by the doctor. Curo never drafts it."}
    else:
        draft = curo.draft_reply(ticket, first)
        if draft["sources"]:
            db.faqs.update_many({"_id": {"$in": [s["id"] for s in draft["sources"]]}}, {"$inc": {"used": 1}})
    # Skip if the conversation moved on while the model was writing
    db.tickets.update_one(
        {"_id": ticket_id, "queue": ticket["queue"], "messages": {"$size": len(ticket["messages"])}, "status": {"$ne": "Resolved"}},
        {"$set": {"draft": {**draft, "at": now()}}})


def can_open(user: dict, ticket: dict) -> bool:
    if user["role"] == "patient":
        return can_act_for(user, ticket["patient_id"])
    if user["role"] == "doctor":
        return ticket["queue"] == "doctor" and ticket["doctor_id"] == str(user["_id"]) and has_treated(user, ticket["patient_id"])
    return ticket["queue"] == "support"  # support and admin never see doctor conversations


def scope(user: dict) -> dict:
    if user["role"] == "patient":
        return {"patient_id": {"$in": [p["_id"] for p in people_for(user)]}}
    if user["role"] == "doctor":
        return {"queue": "doctor", "doctor_id": str(user["_id"])}
    return {"queue": "support"}
