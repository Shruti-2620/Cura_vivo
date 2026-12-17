from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.database import db, next_id, now, out
from app.security import require
from plugins.audit.service import log
from plugins.knowledge.service import CATEGORIES, good, search

router = APIRouter(prefix="/api/v1/faqs", tags=["knowledge"])
staff = require("support", "admin")


class Faq(BaseModel):
    question: str = Field(min_length=8, max_length=200)
    answer: str = Field(min_length=10, max_length=2000)
    category: Literal[tuple(CATEGORIES)]
    keywords: str = Field(default="", max_length=200)


@router.get("")
def list_faqs(q: str = ""):
    """Public: the help centre works before signing in."""
    fields = {"updated_by": 0}
    if q.strip():
        return out(good(search(q[:400], 5)))
    return out(list(db.faqs.find({}, fields).sort([("category", 1), ("_id", 1)])))


@router.post("", status_code=201)
def create_faq(body: Faq, user: dict = Depends(staff)):
    row = {"_id": next_id("FAQ"), **body.model_dump(), "used": 0, "updated_at": now(), "updated_by": user["name"]}
    db.faqs.insert_one(row)
    log(user, "added FAQ", detail=row["_id"])
    return out(row)


@router.put("/{faq_id}")
def update_faq(faq_id: str, body: Faq, user: dict = Depends(staff)):
    change = {**body.model_dump(), "updated_at": now(), "updated_by": user["name"]}
    if not db.faqs.update_one({"_id": faq_id}, {"$set": change}).matched_count:
        raise HTTPException(404, "FAQ not found.")
    log(user, "edited FAQ", detail=faq_id)
    return out(db.faqs.find_one({"_id": faq_id}))


@router.delete("/{faq_id}", status_code=204)
def delete_faq(faq_id: str, user: dict = Depends(staff)):
    if not db.faqs.delete_one({"_id": faq_id}).deleted_count:
        raise HTTPException(404, "FAQ not found.")
    log(user, "deleted FAQ", detail=faq_id)
