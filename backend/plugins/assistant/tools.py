"""Curo's tools. Same shape as the original platform's BaseTool: a schema, and an approval flag.

Privacy rule: record tools return the real data to the patient's screen as a card,
and tell the model only that it was shown. Medicines and notes never reach the AI provider.
"""
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.database import db
from plugins.knowledge import service as knowledge
from plugins.knowledge.service import CATEGORIES
from plugins.records.access import treating_doctors


@dataclass
class Turn:
    """What one Curo reply collects for the screen."""
    user: dict
    message: str
    subject: dict  # the family member this reply is about
    people: list = field(default_factory=list)  # every id this user may act for
    named: bool = False  # the message is about one particular person
    cards: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    action: dict | None = None


class BaseTool(ABC):
    name: str
    description: str
    parameters: dict = {"type": "object", "properties": {}}
    needs_approval = False

    @abstractmethod
    def execute(self, turn: Turn, **kwargs) -> str: ...

    def get_openai_schema(self) -> dict:
        return {"type": "function", "function": {
            "name": self.name, "description": self.description, "parameters": self.parameters}}


class SearchFaqs(BaseTool):
    name = "search_faqs"
    description = "Search the hospital's help articles. Use for any question about how the hospital or the app works."
    parameters = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}

    def execute(self, turn, query: str = "", **_):
        rows = knowledge.good(knowledge.search(str(query))) or knowledge.good(knowledge.search(turn.message))
        for r in rows:
            if r["_id"] not in [s["id"] for s in turn.sources]:
                turn.sources.append({"id": r["_id"], "title": r["question"]})
        return "\n\n".join(f"Q: {r['question']}\nA: {r['answer']}" for r in rows) or "No help article covers this."


def whose(turn: Turn) -> str:
    """Tells the model who the result is about, by relationship only, never by name."""
    relation = turn.subject["relationship"]
    return "the patient" if relation == "Me" else f"the patient's {'family member' if relation == 'Other' else relation.lower()}, not the patient"


def add_card(turn: Turn, kind: str, items: list) -> None:
    if kind not in [c["type"] for c in turn.cards]:
        turn.cards.append({"type": kind, "items": items, "person": turn.subject["name"]})


class ListPrescriptions(BaseTool):
    name = "show_my_prescriptions"
    description = "Show saved prescriptions on screen, for the patient or the family member they asked about."

    def execute(self, turn, **_):
        rows = list(db.visits.find({"patient_id": turn.subject["_id"], "prescription": {"$ne": ""}}).sort("date", -1).limit(10))
        if not rows:
            return "The patient has no saved prescriptions."
        add_card(turn, "prescriptions", [
            {"visit_id": v["_id"], "date": v["date"], "doctor": v["doctor_name"], "text": v["prescription"]} for v in rows])
        return f"{len(rows)} saved prescription(s) of {whose(turn)} are now shown on screen. You cannot see their contents."


class ListVisits(BaseTool):
    name = "show_my_visits"
    description = "Show past visits on screen, for the patient or the family member they asked about."

    def execute(self, turn, **_):
        rows = list(db.visits.find({"patient_id": turn.subject["_id"]}).sort("date", -1).limit(10))
        if not rows:
            return "The patient has no visits on record."
        add_card(turn, "visits", [
            {"visit_id": v["_id"], "date": v["date"], "doctor": v["doctor_name"], "specialty": v["specialty"],
             "reason": v["reason"]} for v in rows])
        return f"{len(rows)} visit(s) of {whose(turn)} are now shown on screen. You cannot see their contents."


class TicketStatus(BaseTool):
    name = "show_ticket_status"
    description = "Show the live status of support tickets on screen. Use for any question about an existing ticket."

    def execute(self, turn, **_):
        # A ticket number in the message wins; the access scope still applies to it
        wanted = re.search(r"\bTKT-\d+\b", turn.message, re.I)
        query: dict = {"patient_id": {"$in": turn.people} if wanted or not turn.named else turn.subject["_id"]}
        if wanted:
            query["_id"] = wanted.group().upper()
        rows = list(db.tickets.find(query).sort("updated_at", -1).limit(6))
        if not rows:
            return "No such ticket was found." if wanted else "The patient has no tickets."
        add_card(turn, "tickets", [{"ticket_id": t["_id"], "subject": t["subject"], "status": t["status"],
                                    "person": t["patient_name"], "date": t["updated_at"]} for t in rows])
        counts = ", ".join(f"{sum(t['status'] == s for t in rows)} {s}" for s in ("Open", "Replied", "Resolved"))
        return f"{len(rows)} ticket(s) are now shown on screen with their live status: {counts}."


class CreateTicket(BaseTool):
    name = "create_support_ticket"
    description = ("Propose a ticket to the hospital support team when help articles do not solve the problem or the patient "
                   "asks for a person. The patient must confirm it.")
    needs_approval = True
    parameters = {"type": "object", "properties": {
        "subject": {"type": "string", "description": "Short subject, under 12 words"},
        "category": {"type": "string", "enum": CATEGORIES}}, "required": ["subject", "category"]}

    def execute(self, turn, subject: str = "", category: str = "General", **_):
        # The body is always the patient's own words; the model only suggests a title
        subject = (str(subject).strip() or turn.message)[:120]
        turn.action = {"type": "ticket", "subject": subject if len(subject) >= 4 else "Help request",
                       "description": turn.message[:3000],
                       "patient_id": turn.subject["_id"], "person": turn.subject["name"], "category": category if category in CATEGORIES else "General"}
        return "A ticket draft is on screen. It is NOT sent yet: ask the patient to check it and press send."


class AskDoctor(BaseTool):
    name = "ask_my_doctor"
    description = "Use for ANY question about symptoms, medicines, doses, results or treatment. Passes it to a doctor who has treated the patient."
    needs_approval = True

    def execute(self, turn, **_):
        doctors = treating_doctors(turn.subject["_id"])
        if not doctors:
            return "The patient has not visited a doctor on CURA yet, so they should book a visit. Do not give medical advice."
        turn.action = {"type": "doctor", "subject": "Question for my doctor", "description": turn.message[:3000],
                       "patient_id": turn.subject["_id"], "person": turn.subject["name"], "doctors": doctors, "doctor_id": doctors[0]["id"]}
        return "A message to the patient's own doctor is on screen. It is NOT sent yet. Do not give medical advice."


TOOLS = {t.name: t for t in (SearchFaqs(), ListPrescriptions(), ListVisits(), TicketStatus(), CreateTicket(), AskDoctor())}
