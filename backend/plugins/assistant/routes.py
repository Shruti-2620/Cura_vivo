"""Chat endpoints. Same paths as the original chat plugin, plus the two its page called but the API never had
(/ensure and /regenerate), and /actions for the human confirmation step."""
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from app.database import db, now, out
from app.security import rate_limit, require
from plugins.assistant import curo, llm
from plugins.records.access import people_for
from plugins.tickets.service import MEDICAL, create_ticket, make_draft

router = APIRouter(prefix="/api/v1/chat", tags=["curo"])
patient_only = require("patient")


class ChatMessage(BaseModel):
    message: str = Field(min_length=1, max_length=1500)
    patient_id: str = Field(default="", max_length=20)  # family member selected on screen


class ActionChoice(BaseModel):
    choice: Literal["send", "cancel"]
    subject: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=3000)
    doctor_id: str = Field(default="", max_length=40)


def messages_of(user: dict) -> list[dict]:
    return (db.chatsessions.find_one({"user_id": user["_id"]}) or {}).get("messages", [])


def view(user: dict) -> dict:
    return out({"messages": messages_of(user)})


def reply_to(user: dict, history: list[dict], text: str, selected: str = "") -> dict:
    answer = {**curo.respond(user, people_for(user), history, text, selected), "id": str(ObjectId()), "at": now()}
    if answer["action"]:
        answer["action"]["status"] = "waiting"
    return answer


@router.get("/status")
def status():
    cfg = llm.settings()
    problem = llm.last_problem if cfg["token"] else "not_configured"
    return {"ai": not problem, "model": cfg["models"][0], "provider": llm.provider(cfg), "note": llm.REASONS.get(problem, "")}


@router.get("/session")
def get_session(user: dict = Depends(patient_only)):
    return view(user)


@router.post("/ensure")
def ensure_session(user: dict = Depends(patient_only)):
    db.chatsessions.update_one({"user_id": user["_id"]}, {"$setOnInsert": {"messages": []}}, upsert=True)
    return view(user)


@router.post("/message")
def send_message(body: ChatMessage, user: dict = Depends(patient_only)):
    rate_limit(f"chat:{user['_id']}", 20, 60)
    text = body.message.strip()
    if not text:
        raise HTTPException(422, "Type a message first.")
    answer = reply_to(user, messages_of(user), text, body.patient_id)
    mine = {"id": str(ObjectId()), "role": "user", "content": text, "at": now(), "private": bool(answer.get("private")),
            "person_id": answer["person_id"]}
    # $slice keeps one long-running session from growing without limit
    db.chatsessions.update_one(
        {"user_id": user["_id"]},
        {"$push": {"messages": {"$each": [mine, answer], "$slice": -80}}, "$set": {"updated_at": now()}}, upsert=True)
    return view(user)


@router.post("/regenerate")
def regenerate(user: dict = Depends(patient_only)):
    rate_limit(f"chat:{user['_id']}", 20, 60)
    messages = messages_of(user)
    at = next((i for i in range(len(messages) - 1, -1, -1) if messages[i]["role"] == "user"), None)
    if at is None:
        raise HTTPException(409, "There is nothing to answer again yet.")
    if any((m.get("action") or {}).get("status") in ("sending", "sent") for m in messages[at:]):
        raise HTTPException(409, "That message was already sent.")
    answer = reply_to(user, messages[:at], messages[at]["content"], messages[at].get("person_id", ""))
    db.chatsessions.update_one({"user_id": user["_id"]}, {"$set": {"messages": messages[:at + 1] + [answer]}})
    return view(user)


@router.delete("/session")
def reset_session(user: dict = Depends(patient_only)):
    db.chatsessions.delete_one({"user_id": user["_id"]})
    return {"messages": []}


@router.post("/actions/{message_id}")
def decide_action(message_id: str, body: ActionChoice, tasks: BackgroundTasks, user: dict = Depends(patient_only)):
    """Nothing leaves the chat until the patient presses send."""
    message = next((m for m in messages_of(user) if m["id"] == message_id and m.get("action")), None)
    if not message:
        raise HTTPException(404, "That draft no longer exists.")
    waiting = {"user_id": user["_id"], "messages": {"$elemMatch": {"id": message_id, "action.status": "waiting"}}}
    new = "sending" if body.choice == "send" else "cancelled"
    # Claim it atomically so a double click cannot create two tickets
    if not db.chatsessions.update_one(waiting, {"$set": {"messages.$.action.status": new}}).modified_count:
        raise HTTPException(409, "This was already handled.")
    if body.choice == "cancel":
        return view(user)
    action, here = message["action"], {"user_id": user["_id"], "messages.id": message_id}
    try:
        ticket = create_ticket(
            user, body.subject.strip() or action["subject"], body.description.strip() or action["description"],
            MEDICAL if action["type"] == "doctor" else action["category"],
            patient_id=action["patient_id"], doctor_id=body.doctor_id or action.get("doctor_id", ""), source="curo")
    except Exception:
        db.chatsessions.update_one(here, {"$set": {"messages.$.action.status": "waiting"}})
        raise
    tasks.add_task(make_draft, ticket["_id"])
    db.chatsessions.update_one(here, {"$set": {
        "messages.$.action.status": "sent", "messages.$.action.ticket_id": ticket["_id"], "messages.$.action.sent_to": ticket["assigned_name"]}})
    return view(user)
