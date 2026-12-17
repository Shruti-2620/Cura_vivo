"""Works out which family member a message is about. Only people the user may act for are ever considered."""
import re
from dataclasses import dataclass, field

# A question that needs somebody's own data, so guessing the wrong person would matter
PERSONAL = re.compile(r"prescri|medicine|medication|\bvisits?\b|\bhistory\b|\brecords?\b|\bnotes\b|\btickets?\b", re.I)

_WORDS = {
    "Son": "son|boy", "Daughter": "daughter|girl", "Mother": "mother|mom|mum|amma|maa", "Father": "father|dad|appa|papa",
    "Spouse": "wife|husband|spouse|partner", "Sibling": "brother|sister|sibling"}
_CHILD = "child|children|kid|kids"


@dataclass
class Who:
    subject: dict
    named: bool = False
    question: str = ""  # ask this instead of guessing
    options: list = field(default_factory=list)


def resolve(people: list[dict], message: str, history: list[dict], selected: str = "") -> Who:
    """Order: a name, then a relation ("my son"), then "his/her" from the last reply, then the person selected on screen."""
    me, family = people[0], people[1:]
    default = next((p for p in people if p["_id"] == selected), me)
    text = message.lower().replace("’", "'")

    def has(pattern: str) -> bool:
        return re.search(rf"\b({pattern})('?s)?\b", text) is not None

    named = [p for p in family if has(re.escape(p["name"].split()[0].lower()))]
    if not named:
        relations = [r for r, words in _WORDS.items() if has(f"(my|our) ({words})")]
        if has(f"(my|our) ({_CHILD})"):
            relations += ["Son", "Daughter"]
        named = [p for p in family if p["relationship"] in relations]
        if relations and not named:
            return Who(default, question="I can only open records of family members who are linked to you, and I don't see that "
                                         "person in your Family Lobby. You can add or link them there first.")
    if len(named) == 1:
        return Who(named[0], named=True)
    if len(named) > 1:
        asked = message.strip().rstrip("?.! ")
        return Who(default, question="Who is this about?", options=[f"{asked} ({p['name'].split()[0]})" for p in named])
    if re.search(r"\b(his|her|him|he|she)\b", text):
        last = next((m.get("person_id") for m in reversed(history) if m["role"] == "assistant" and m.get("person_id")), None)
        found = next((p for p in family if p["_id"] == last), None)
        if found:
            return Who(found, named=True)
    return Who(default, named=default is not me)
