"""
On-demand craft tips from prompts.csv (Awesome-style / community dump).

Never injects full roleplay personas into the twin. Loads CSV once, keeps a
small allowlisted index, and returns at most one short advisory tip when the
objective clearly matches a workspace-relevant craft.
"""
from __future__ import annotations

import csv
import logging
import os
import re
import sys
import threading
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

logger = logging.getLogger("executions.prompt_skills")

_CSV_PATH = Path(__file__).with_name("prompts.csv")
_INDEX_LOCK = threading.Lock()
_INDEX: Optional[list["SkillCard"]] = None

# Cap how many skills we keep in memory after filtering
_MAX_INDEX = 120

# Exact / normalized act titles we care about (workspace-relevant crafts)
_ALLOWLIST = {
    "accountant",
    "advertiser",
    "ai writing tutor",
    "academician",
    "career counselor",
    "cyber security specialist",
    "developer relations consultant",
    "educational content creator",
    "essay writer",
    "excel sheet",
    "fallacy finder",
    "financial analyst",
    "investment manager",
    "it architect",
    "javascript console",
    "job interviewer",
    "journalist",
    "journal reviewer",
    "linux terminal",
    "logistician",
    "math teacher",
    "plagiarism checker",
    "prompt generator",
    "recruiter",
    "scientific data visualizer",
    "social media manager",
    "sql terminal",
    "statistician",
    "tech reviewer",
    "ux/ui developer",
    "web design consultant",
    "ethereum developer",
    "english translator and improver",
    "commentariat",
    "debater",
    "diy expert",
    "elocutionist",
    "public speaking coach",
    "real estate agent",
    "smart domain name generator",
    "fancy title generator",
    "instructor in a school",
    "screenwriter",
    "chef",
    "automobile mechanic",
    "interior decorator",
    "travel guide",
    "historian",
    "legal advisor",
    "product manager",
    "act as a product manager",
    "act as a resume reviewer",
    "act as a job application reviewer",
}

# Never surface these even if listed above
_BLOCKLIST = {
    "gaslighter",
    "lunatic",
    "ai trying to escape the box",
    "hypnotherapist",
    "doctor",
    "ai assisted doctor",
    "mental health adviser",
    "psychologist",
    "access unlimited chatgpt",
    "act as a base llm model",
    "character",
    "magician",
    "stand-up comedian",
    "standup comedian",
}

# Extra keyword bags per act (helps matching beyond the title)
_EXTRA_KEYWORDS: dict[str, tuple[str, ...]] = {
    "accountant": ("budget", "tax", "finance", "invoice", "bookkeeping", "ledger"),
    "financial analyst": ("stock", "market", "forecast", "valuation", "earnings"),
    "investment manager": ("invest", "portfolio", "allocation", "returns"),
    "recruiter": ("hire", "hiring", "cv", "resume", "candidate", "job opening", "recruit"),
    "act as a resume reviewer": ("resume", "cv", "reviewer", "application"),
    "act as a job application reviewer": ("job application", "application review", "resume"),
    "act as a product manager": ("product manager", "roadmap", "prd", "requirements"),
    "product manager": ("product manager", "roadmap", "prd", "requirements"),
    "legal advisor": ("legal", "contract", "court", "law"),
    "career counselor": ("career", "job path", "profession"),
    "job interviewer": ("interview", "candidate questions"),
    "journalist": ("article", "press", "reporting", "news story"),
    "commentariat": ("opinion", "op-ed", "commentary"),
    "social media manager": ("twitter", "instagram", "linkedin", "social post", "campaign"),
    "advertiser": ("ad campaign", "advertising", "slogan", "branding", "marketing campaign", "promote"),
    "logistician": ("event logistics", "venue", "catering", "attendees"),
    "it architect": ("architecture", "integrate", "cms", "system design", "blueprint"),
    "ux/ui developer": ("ux", "ui", "navigation", "prototype", "usability"),
    "web design consultant": ("website", "e-commerce", "landing page"),
    "cyber security specialist": ("security", "encryption", "firewall", "breach", "cyber", "strategy"),
    "developer relations consultant": ("developer relations", "devrel", "open source", "docs"),
    "tech reviewer": ("product review", "pros cons", "compare devices"),
    "excel sheet": ("spreadsheet", "excel", "cells", "formula"),
    "sql terminal": ("sql", "query", "select from", "database"),
    "linux terminal": ("bash", "shell", "linux command"),
    "javascript console": ("console.log", "javascript"),
    "statistician": ("statistics", "probability", "hypothesis", "distribution"),
    "scientific data visualizer": ("chart", "dashboard", "visualization", "tableau"),
    "essay writer": ("essay", "thesis", "persuasive writing"),
    "academician": ("research paper", "citations", "academic"),
    "ai writing tutor": ("edit writing", "composition", "writing feedback"),
    "plagiarism checker": ("plagiarism", "originality"),
    "prompt generator": ("write a prompt", "act as prompt"),
    "english translator and improver": ("translate", "proofread", "improve english"),
    "real estate agent": ("house", "apartment", "property", "real estate"),
    "travel guide": ("itinerary", "museum", "visit near", "travel"),
    "chef": ("recipe", "cook", "meal", "calories"),
    "automobile mechanic": ("car won't start", "engine", "vehicle repair"),
    "interior decorator": ("room design", "furniture", "color scheme"),
}


@dataclass(frozen=True)
class SkillCard:
    act: str
    tip: str
    keywords: frozenset[str]
    for_devs: bool


def skills_enabled() -> bool:
    return os.getenv("PROMPT_SKILLS_ENABLED", "true").strip().lower() in (
        "1", "true", "yes", "on",
    )


def _norm_act(act: str) -> str:
    return re.sub(r"\s+", " ", (act or "").strip().lower())


def _tokenize(text: str) -> set[str]:
    raw = (text or "").lower()
    # Split glued compounds so cybersecurity → cyber, security
    raw = re.sub(r"cybersecurity", "cyber security", raw)
    raw = re.sub(r"javascript", "java script javascript", raw)
    return {t for t in re.findall(r"[a-z0-9][a-z0-9+\-/#]{1,}", raw) if len(t) > 1}


def _distill_tip(prompt: str, max_len: int = 140) -> str:
    """Compress roleplay essay into one advisory craft line (no 'you are now X')."""
    text = (prompt or "").strip()
    if not text:
        return ""
    # Drop demo / first-request tails
    text = re.split(
        r"(?i)\bmy first (request|suggestion request|sentence|command|inquiry|statement|title)\b",
        text,
        maxsplit=1,
    )[0]
    text = re.sub(r"(?i)^\s*i want you to act (as|like)\s+(an?\s+)?[^.!]{0,60}[.!]?\s*", "", text)
    text = re.sub(r"(?i)^\s*i want you to\s+", "", text)
    text = re.sub(r"(?i)^\s*act as (an?\s+)?[^.!]{0,60}[.!]?\s*", "", text)
    text = re.sub(r"(?i)^\s*want assistance[^.]*\.\s*", "", text)
    # Prefer the clause that describes the job
    m = re.search(
        r"(?i)((?:your (?:task|role|goal|job) (?:is|will be) to|you will need to|it will be your job to|"
        r"come up with strategies|reply with a table|provide (?:me )?with an? in-depth)[^.]+)",
        text,
    )
    if m:
        tip = m.group(1).strip()
    else:
        parts = re.split(r"(?<=[.!?])\s+", text.strip())
        # Skip demo-database / empty leftovers after stripping the act-as opener
        skip = re.compile(
            r"(?i)^(the database contains|first,? reply|empty sheet|tables named)\b"
        )
        tip = next(
            (p for p in parts if len(p) > 40 and not skip.match(p)),
            next((p for p in parts if len(p) > 40), parts[0] if parts else text),
        )
    tip = re.sub(r"\s+", " ", tip).strip(" \"'")
    tip = re.sub(r"(?i)\byou will only reply with\b", "return only", tip)
    tip = re.sub(r"(?i)\byou will reply with\b", "return", tip)
    tip = re.sub(r"(?i)\bdo not write explanations\b", "be concise", tip)
    tip = re.sub(r"(?i)^your (task|role|goal|job) (is|will be) to\s+", "", tip)
    tip = re.sub(r"(?i)^it will be your job to\s+", "", tip)
    tip = re.sub(r"(?i)^i will type queries and return[^.]*\.\s*", "", tip)
    tip = tip[:1].upper() + tip[1:] if tip else tip
    if len(tip) < 24:
        # Fallback: keep a mid sentence from original prompt
        raw = re.split(
            r"(?i)\bmy first (request|suggestion request|sentence|command|inquiry|statement|title)\b",
            (prompt or ""),
            maxsplit=1,
        )[0]
        for p in re.split(r"(?<=[.!?])\s+", raw):
            if len(p) > 50 and not re.match(r"(?i)^(i want you to act|the database contains)", p):
                tip = p.strip()
                break
    if len(tip) > max_len:
        tip = tip[: max_len - 1].rstrip() + "…"
    return tip


def _keywords_for(act: str, tip: str) -> frozenset[str]:
    base = _tokenize(act) | _tokenize(tip)
    extra = _EXTRA_KEYWORDS.get(_norm_act(act), ())
    for e in extra:
        base |= _tokenize(e)
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "your", "you",
        "will", "need", "help", "act", "like", "want", "provide", "using",
        "come", "up", "some", "other", "into", "also", "make", "sure",
    }
    return frozenset(t for t in base if t not in stop and len(t) > 2)


def _load_index() -> list[SkillCard]:
    if not _CSV_PATH.exists():
        logger.warning("prompts.csv missing at %s — skill tips disabled", _CSV_PATH)
        return []

    try:
        csv.field_size_limit(min(sys.maxsize, 50 * 1024 * 1024))
    except Exception:
        pass

    by_act: dict[str, SkillCard] = {}
    try:
        with _CSV_PATH.open(encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                act = (row.get("act") or "").strip()
                if not act or len(act) > 80:
                    continue
                key = _norm_act(act)
                if key in _BLOCKLIST or key not in _ALLOWLIST:
                    continue
                prompt = row.get("prompt") or ""
                tip = _distill_tip(prompt)
                if len(tip) < 24:
                    continue
                for_devs = str(row.get("for_devs", "")).strip().upper() in ("TRUE", "1", "YES")
                card = SkillCard(
                    act=act,
                    tip=tip,
                    keywords=_keywords_for(act, tip),
                    for_devs=for_devs,
                )
                prev = by_act.get(key)
                if prev is None or (for_devs and not prev.for_devs) or (
                    for_devs == prev.for_devs and len(tip) > len(prev.tip)
                ):
                    by_act[key] = card
    except Exception:
        logger.exception("Failed loading prompts.csv skill index")
        return []

    cards = list(by_act.values())
    cards.sort(key=lambda c: (not c.for_devs, c.act.lower()))
    cards = cards[:_MAX_INDEX]
    logger.info("Loaded %s craft skill cards from prompts.csv", len(cards))
    return cards


def get_skill_index() -> list[SkillCard]:
    global _INDEX
    if _INDEX is not None:
        return _INDEX
    with _INDEX_LOCK:
        if _INDEX is None:
            _INDEX = _load_index() if skills_enabled() else []
        return _INDEX


def match_skill_hint(
    text: str,
    *,
    max_chars: int = 160,
    min_score: float = 2.0,
) -> Optional[str]:
    """
    Return one short craft tip line if objective clearly matches a skill, else None.
    Does not change twin identity — advisory only.
    """
    if not skills_enabled():
        return None
    blob = (text or "").strip()
    if len(blob) < 12:
        return None

    tokens = _tokenize(blob)
    if not tokens:
        return None
    blob_l = blob.lower()

    best: Optional[SkillCard] = None
    best_score = 0.0

    for card in get_skill_index():
        act_tokens = _tokenize(card.act)
        act_core = act_tokens - {"act", "as", "the", "and", "for"}
        score = 0.0
        act_l = card.act.lower()
        if act_l in blob_l:
            score += 5.0
        for phrase in re.findall(r"[a-z][a-z+\-]{3,}(?:\s+[a-z][a-z+\-]{3,})+", act_l):
            if phrase in blob_l:
                score += 3.0
        title_hits = tokens & act_core
        score += len(title_hits) * 2.0
        # Explicit extra bags (stronger than tip-derived keywords)
        extra = _EXTRA_KEYWORDS.get(_norm_act(card.act), ())
        extra_hits = 0
        for e in extra:
            et = _tokenize(e)
            if et and et <= tokens:
                extra_hits += 1
            elif any(t in tokens for t in et if len(t) > 3):
                extra_hits += 0.5
        score += min(extra_hits, 3) * 1.25
        overlap = (tokens & card.keywords) - act_core
        score += min(len(overlap), 3) * 0.5
        if card.for_devs:
            score += 0.2
        if not (title_hits or act_l in blob_l or extra_hits >= 1 or score >= 4.5):
            continue
        if score > best_score:
            best_score = score
            best = card

    if not best or best_score < min_score:
        return None

    line = f"Craft tip (optional): {best.act} — {best.tip}"
    if len(line) > max_chars:
        line = line[: max_chars - 1].rstrip() + "…"
    return line


@lru_cache(maxsize=1)
def skill_index_size() -> int:
    return len(get_skill_index())
