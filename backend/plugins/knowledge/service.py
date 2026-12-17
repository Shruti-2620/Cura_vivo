"""FAQ retrieval with MongoDB text search. No vector database needed for a hospital FAQ."""
import re

from app.database import db

CATEGORIES = ["Appointments", "Prescriptions", "Medical records", "Billing", "Reports", "Account", "General"]
# Below this score a match is word overlap, not an answer
GOOD_MATCH = 9.0
# Filler that MongoDB does not drop by itself and that would match almost any article
FILLER = set("""can could would will shall please see get got give help come want need tell know let like something anything
someone hi hello hey thanks thank you your use make take still also just now""".split())


def search(text: str, limit: int = 3) -> list[dict]:
    # Strip $text operators (quotes, minus) so user input is always a plain OR search
    raw = re.findall(r"\w+", (text or "").lower())
    words = " ".join(w for w in raw if w not in FILLER)[:400]
    if "who" in raw:  # MongoDB ignores "who", but it is the whole point of a privacy question
        words += " privacy access"
    if not words:
        return []
    rows = db.faqs.find({"$text": {"$search": words}}, {"score": {"$meta": "textScore"}})
    return list(rows.sort([("score", {"$meta": "textScore"})]).limit(limit))


def good(matches: list[dict]) -> list[dict]:
    """Keep strong matches, and only those close to the best one."""
    if not matches or matches[0]["score"] < GOOD_MATCH:
        return []
    return [m for m in matches if m["score"] >= max(GOOD_MATCH, matches[0]["score"] * 0.6)]
