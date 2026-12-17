"""Rules that run before any AI call: emergencies, clinical questions, and removing identifiers."""
import re

EMERGENCY = re.compile(
    r"chest (pain|tight)|pain in (my|the|his|her) chest|heart attack|stroke|can(no|')?t breathe|cannot breathe|"
    r"(trouble|difficulty|struggling) breathing|short(ness)? of breath|unconscious|passed out|not responding|"
    r"severe bleeding|bleeding (heavily|a lot|won'?t stop)|overdos|suicid|kill myself|end my life|want to die|harm myself|"
    r"seizure|face (is )?droop|anaphyla|throat (is )?(closing|swelling)|poison(ed|ing)", re.I)

EMERGENCY_REPLY = (
    "This may be an emergency. **Call 112 now**, or 108 for an ambulance, or go to the nearest emergency department. "
    "Please do not wait for a reply here. If you feel you might hurt yourself, you can also call Tele-MANAS on 14416, any time."
)

_SYMPTOM = (r"pain|ache|aching|hurts?|hurting|fever|rash(es)?|swelling|swollen|swell|dizzy|dizziness|nause\w*|vomit\w*|cough\w*|"
            r"itch\w*|bleeding|infection|migraine|headaches?|palpitations?|numb|numbness|burning|diarrhoea|diarrhea|blood pressure|"
            r"sugar level|breathless\w*|faint\w*|symptoms?")
_ADVICE = re.compile(
    r"side.?effects?|is it (safe|normal)|is it (ok|okay) to (take|stop|drink|eat|exercise|mix|skip)|"
    r"should i (take|stop|start|skip|be worried|worry|continue|increase|reduce)|"
    r"can i (take|stop|skip|mix|combine|drink|double|increase|reduce)|(stop|skip|double|increase|reduce|change) (taking )?(my|the) "
    r"(dose|dosage|medicine|medication|tablets?|pills?)|missed (a|my) dose|how (much|many) .{0,30}(take|mg|tablets?)|interact(s|ion)?\b|"
    r"diagnos\w+ (me|my)|what (is|'s) wrong with me|what (does|do) my .{0,40}mean|(report|result|reading|scan|ecg)s? (is |are )?(normal|bad|abnormal|high|low)|which (medicine|medication|tablet|drug)|"
    r"what (medicine|medication|tablet|drug)s? (should|can|do) i|(am|is) (i|it) (serious|pregnant|contagious)|"
    r"getting worse|feel(ing)? (worse|unwell|sick|weak|ill)|allergic reaction|reaction to", re.I)
_HAVE = re.compile(
    rf"\b(have|has|had|i've|'s got|am|i'm|im|is|got|feels?|keeps?|having|my|his|her|suffering|experiencing|getting)\b.{{0,40}}\b({_SYMPTOM})\b", re.I)
# "show me my headache prescription" is a records request, not a medical question
_RECORDS = re.compile(r"\b(show|see|find|view|open|get|download|where|locate|list|last|previous|old|access)\b.{0,50}"
                      r"\b(prescriptions?|records?|reports?|visits?|history|notes)\b", re.I)


def is_emergency(text: str) -> bool:
    return bool(EMERGENCY.search((text or "").replace("’", "'")))


def is_clinical(text: str) -> bool:
    text = (text or "").replace("’", "'")
    if _ADVICE.search(text):
        return True
    return bool(_HAVE.search(text)) and not _RECORDS.search(text)


def scrub(text: str, people: list[dict]) -> str:
    """Remove direct identifiers before text leaves our server."""
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", text or "")
    text = re.sub(r"\b(CURA|TKT|VST)-\d+\b", "[id]", text, flags=re.I)
    text = re.sub(r"\+?\d[\d\s().-]{7,}\d", "[number]", text)
    for part in re.findall(r"\w{3,}", " ".join(p["name"] for p in people)):
        text = re.sub(rf"\b{re.escape(part)}\b", "[name]", text, flags=re.I)
    return text
