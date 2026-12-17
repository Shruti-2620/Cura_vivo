"""Accept a finish only when the words match a tool result."""
from __future__ import annotations

import ast
import re

_CLAIM = re.compile(r"\b(sent|replied|shared|updated|created|saved)\b", re.I)
_PROOF = re.compile(r"\b(success|sent|updated|created|saved|id=)\b", re.I)
_SCORE = re.compile(r"\b\d+(?:\.\d+)?\s*/\s*\d+\b")
_QUOTE = re.compile(r"[\"“]([^\"”]{12,})[\"”]")
_ERROR = re.compile(r"\[SYSTEM: [^\]]*ERROR|Traceback|TIME LIMIT", re.I)
_THIN = re.compile(r"^(task completed\.|done|completed)$", re.I)


def is_thin(text: str) -> bool:
    blob = (text or "").strip()
    if not blob or _THIN.match(blob):
        return True
    low = blob.lower()
    if "open the panel" in low or "open it in the panel" in low or "open the document" in low:
        return True
    if low.startswith("saved ") and ("panel" in low or "open it" in low or len(blob) < 40):
        return True
    return False


def close_from_document(doc: dict | None) -> str:
    if not doc:
        return ""
    content = str(doc.get("content") or "")
    match = re.search(r"(?is)overall assessment\s*\n+(.*?)(?:\n#{1,3}\s|\Z)", content)
    body = (match.group(1) if match else content).strip()
    body = re.sub(r"[#*_`>]", "", body)
    lines = [ln.strip() for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("-")]
    snippet = "\n".join(lines[:4]).strip()
    if len(snippet) > 500:
        snippet = snippet[:500].rsplit(" ", 1)[0].strip()
    return snippet


# A value the model typed in as a stand-in instead of reading it off an API response.
_PLACEHOLDER = re.compile(
    r"(?:<[A-Za-z][A-Za-z _-]{2,}>"          # <document id>
    r"|\{\{[^}]+\}\}"                          # {{doc_id}}
    r"|\bX{4,}\b"                              # XXXXXX
    r"|\b(?:YOUR|SAVED|SOME|THE|NEW|MY)[-_][A-Z0-9]+(?:[-_][A-Z0-9]+)*\b"
    r"|\b[A-Z0-9]{2,}[-_](?:ID|URL|LINK|KEY|TOKEN|FILE|DOC|DOCUMENT)\b"
    r"|\bPLACEHOLDER\b|\bTODO\b|\bexample\.com\b)"
)


def placeholder_in(text: str) -> str:
    """The stand-in value the agent invented, or empty if the value looks real."""
    match = _PLACEHOLDER.search(text or "")
    return match.group(0) if match else ""


def fake_link_in(text: str) -> str:
    """A url built from a template instead of read off an API response."""
    # A template segment may contain spaces (".../d/<file id>/view"), so keep bracketed parts whole.
    pattern = r"https?://(?:[^\s\"')<{]|<[^>\n]*>|\{\{[^}\n]*\}\})+"
    for link in re.findall(pattern, text or ""):
        found = placeholder_in(link)
        if found:
            return found
    return ""


_HTTP_CALL = {
    "get", "post", "put", "patch", "delete", "head", "options",
    "request", "stream", "send", "urlopen",
}
# A url shaped like an endpoint the script is about to call, not one a person clicks.
_ENDPOINT = re.compile(r"(?://api\.|/api/|/v\d+/|/oauth|/token)", re.I)


def _url_head(node: ast.AST) -> str:
    """Leading literal text of a string the script is piecing together, or empty."""
    if isinstance(node, ast.JoinedStr):
        first = node.values[0] if node.values else None
        return first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else ""
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        left = node.left
        return left.value if isinstance(left, ast.Constant) and isinstance(left.value, str) else ""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        target = node.func.value
        return target.value if isinstance(target, ast.Constant) and isinstance(target.value, str) else ""
    return ""


def handmade_link(code: str) -> str:
    """A url the script builds from parts and never calls — so nobody knows it opens.

    An endpoint it is about to request is fine; that gets checked by the response.
    A link meant for a person has to be the one the provider handed back.
    """
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return ""

    parents: dict[int, ast.AST] = {}
    requested: set[str] = set()
    called_nodes: set[int] = set()

    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[id(child)] = parent
        if not isinstance(parent, ast.Call):
            continue
        func = parent.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if name not in _HTTP_CALL:
            continue
        for arg in list(parent.args) + [kw.value for kw in parent.keywords]:
            called_nodes.add(id(arg))
            for inner in ast.walk(arg):
                if isinstance(inner, ast.Name):
                    requested.add(inner.id)

    for node in ast.walk(tree):
        head = _url_head(node)
        if not head.lower().startswith(("http://", "https://")):
            continue
        try:
            text = ast.unparse(node)
        except Exception:
            text = head
        if _ENDPOINT.search(text):
            continue
        # Walk up: an argument of an http call, or assigned to something that is.
        cursor: ast.AST | None = node
        used = False
        while cursor is not None:
            if id(cursor) in called_nodes:
                used = True
                break
            if isinstance(cursor, (ast.Assign, ast.AnnAssign)):
                targets = cursor.targets if isinstance(cursor, ast.Assign) else [cursor.target]
                if any(isinstance(t, ast.Name) and t.id in requested for t in targets):
                    used = True
                break
            cursor = parents.get(id(cursor))
        if not used:
            return text[:120]
    return ""


def _squash(text: str) -> str:
    """Compare prose without caring about escaping or wrapping."""
    return re.sub(r"\s+|\\n|\\r|\\t", "", text or "")


def document_coverage(code: str, documents: list | None) -> float:
    """How much of a saved document is written out inside the script, 0..1."""
    squashed_code = _squash(code)
    best = 0.0
    for doc in (documents or [])[-3:]:
        squashed_doc = _squash(str((doc or {}).get("content") or ""))
        chunks = [squashed_doc[i : i + 60] for i in range(0, len(squashed_doc), 60)]
        chunks = [c for c in chunks if len(c) == 60]
        if not chunks:
            continue
        best = max(best, sum(1 for c in chunks if c in squashed_code) / len(chunks))
    return best


def carries_document(code: str, known: set[str]) -> tuple[bool, set[str]]:
    """Does this script handle the document body, and what did it put it into?

    A file can be created in one call and filled in the next, so the names the body
    flows into are worth remembering for the calls that follow.
    """
    carried = set(known)
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return (any(re.search(rf"\b{re.escape(n)}\b", code) for n in carried), carried)

    def mentions(node: ast.AST) -> bool:
        return any(isinstance(n, ast.Name) and n.id in carried for n in ast.walk(node))

    used = mentions(tree)
    # Repeat: content may pass through several names in one script.
    for _ in range(3):
        grew = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and mentions(node.value):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id not in carried:
                        carried.add(target.id)
                        grew = True
        if not grew:
            break
    return (used, carried)


def abridged_document(code: str, documents: list | None) -> str:
    """Title of a document the script pasted in a shortened form, or empty.

    The agent starts typing the document it already wrote, then cuts it off. The
    beginning matches, the body does not.
    """
    squashed_code = _squash(code)
    if not squashed_code:
        return ""
    for doc in (documents or [])[-3:]:
        content = str((doc or {}).get("content") or "")
        if len(content) < 600:
            continue
        squashed_doc = _squash(content)
        chunks = [squashed_doc[i : i + 60] for i in range(0, len(squashed_doc), 60)]
        chunks = [c for c in chunks if len(c) == 60]
        if not chunks:
            continue
        present = sum(1 for c in chunks if c in squashed_code)
        # Some of the document was copied in, but not the document.
        if present and present < len(chunks) * 0.9:
            return str((doc or {}).get("title") or "the document")
        # Or a summary typed from scratch that simply trails off.
        if re.search(r"""['"][^'"]{120,}(?:\.\.\.|…)['"]""", code, re.S):
            return str((doc or {}).get("title") or "the document")
    return ""


def send_required(objective: str) -> bool:
    """True when the ask requires delivering mail (not drafting / suggesting text)."""
    text = objective or ""
    # Explicit opt-out: "Do not send mail", "don't email them", etc.
    if re.search(
        r"(?is)\b(do not|don't|dont|never)\s+(send|email|e-?mail|mail)\b|"
        r"\b(without sending|no need to send|draft only)\b",
        text,
    ):
        return False
    # Suggest/draft a subject or reply is not a send unless they also say to send it.
    if re.search(
        r"(?is)\b(suggest|draft|propose|write)\b.{0,100}\b(subject(?:\s+line)?|reply|email text)\b",
        text,
    ) and not re.search(
        r"(?i)\b(send (?:it|the|an|this|them)|email (?:it|them|him|her)|mail (?:it|this))\b",
        text,
    ):
        return False
    return bool(re.search(r"\b(send|email|e-mail|mail it|mail this)\b", text, re.I))


_NON_VALUES = {"none", "null", "nil", "unknown", "undefined", "empty", "na", "n/a", "true", "false"}


def _real_value(value: str) -> bool:
    text = (value or "").strip().strip("\"'.,")
    if len(text) < 5 or text.lower() in _NON_VALUES:
        return False
    return not placeholder_in(text)


def provider_id_in(evidence: str) -> str:
    """An id a provider handed back, however the agent chose to print it.

    Accepts id=x, "id": "x", Gmail ID: x, file_id x — the shape of the print
    statement is not the agent's contract, the value is.
    """
    blob = evidence or ""
    for pattern in (
        r"""["']id["']\s*[:=]\s*["']([^"']{5,})""",
        r"(?i)\b(?:\w+[\s_-]+)?id\b\s*[:=]\s*\"?([A-Za-z0-9][A-Za-z0-9_\-]{4,})",
        r"(?i)\bLINK\s*[:=]\s*(\S{8,})",
    ):
        for value in re.findall(pattern, blob):
            if _real_value(value):
                return value
    return ""


def send_proven(evidence: str) -> bool:
    """A document id is not a send. The id has to belong to a delivered message."""
    blob = evidence or ""
    labelled = re.findall(
        r"(?i)\b(?:sent|message|messages|msg|mail|email|gmail|thread)[\s_-]*(?:id)?\b"
        r"\s*[:=]\s*\"?([A-Za-z0-9][A-Za-z0-9_\-]{4,})",
        blob,
    )
    if any(_real_value(value) for value in labelled):
        return True
    # A bare id counts only next to proof that something actually went out.
    if re.search(r"(?i)\b(sent|delivered|queued)\b", blob):
        return bool(provider_id_in(blob))
    return False


def looks_like_mail_send(code: str) -> bool:
    """True when the script is attempting a Gmail/mail send, not just reading secrets."""
    return bool(
        re.search(
            r"(?i)(messages\(\)\.send|messages\.send|/messages/send|users/me/messages|"
            r"gmail\.users\.messages\.send|send_message|sendmail|"
            r"raw\s*=.*base64|uploadType=media.*gmail)",
            code or "",
        )
    )


def api_failure(output: str) -> bool:
    """A script that prints a provider error and exits 0 has still failed."""
    text = output or ""
    if re.search(r"\b[45]\d{2}\b[^\n]{0,40}(error|bad request|unauthorized|forbidden|not found|failed)", text, re.I):
        return True
    if re.search(r"(error|failed)[^\n]{0,40}\b[45]\d{2}\b", text, re.I):
        return True
    if re.search(r'"error"\s*:\s*[{"]', text):
        return True
    # Google client / ADC footguns — often caught and printed with exit 0.
    if re.search(
        r"(?i)(DefaultCredentialsError|Application Default Credentials|"
        r"Could not automatically determine credentials|"
        r"google\.auth\.exceptions|RefreshError|"
        r"Reauthentication is needed|"
        r"invalid_grant|Token has been expired or revoked)",
        text,
    ):
        return True
    if re.search(r"(?i)Traceback \(most recent call last\):", text):
        return True
    if re.search(
        r"(?i)^(Error|Exception|HttpError|TypeError|ValueError|AttributeError)\b",
        text,
        re.M,
    ):
        return True
    return False


def hint_for(output: str) -> str:
    """Point at the provider's own error, not at a helper we no longer ship."""
    text = output or ""
    # Vendor-specific recovery copy lives in adapter packages (e.g. capabilities/google/).
    try:
        from plugins.capabilities.google.blocked import hint_for as google_hint

        ghint = google_hint(text)
        if ghint:
            return ghint
    except Exception:
        pass
    if "has no attribute 'authorize'" in text:
        return (
            "get_secret(provider) is an access_token STRING. Send it as that API's "
            "Authorization header. Do not pass the string where a client object is required."
        )
    if re.search(r"\b(401|403)\b|Unauthorized|Forbidden", text):
        return (
            "The provider refused the credential or the scope, not the request shape. "
            "Check the header format that provider documents, and whether this action is inside "
            "the granted scopes. If the scope is missing, stop and say so."
        )
    if re.search(r"\b(400|404|409|415|422)\b|Bad Request|Unprocessable", text):
        return (
            "The provider rejected the request shape, so the token is fine and retrying as-is will "
            "fail again. Print response.status_code and response.text — the provider names the field "
            "it did not like — then fix that one field. If the message is not clear, look the endpoint "
            "up with search_api_docs before the next attempt."
        )
    if re.search(r"\b429\b|rate limit", text, re.I):
        return "Rate limited. Back off briefly, then retry the same call once."
    name = re.search(r"NameError: name '([^']+)' is not defined", text)
    if name:
        return (
            f"'{name.group(1)}' was never set, or it is a function/client/import — those do not carry "
            "over between calls, only plain values do. Define it in this script, or do the step that "
            "produces it. Do not invent a value for it."
        )
    return ""


def correction_for(result: str, objective: str = "", attempt: int = 0) -> str:
    """The next step after a tool error.

    First failure: fix the one thing the error points at.
    Second failure on the same wall: the approach is wrong, not the arguments.
    """
    text = result or ""
    if "DOCUMENT ERROR" in text and "Title and content" in text:
        return (
            "write_document failed because title or content was empty. "
            "Call write_document again with both fields filled. Do not call complete."
        )
    if "[HINT]" in text:
        # Authorisation / API-disabled: do not nudge more mail/script retries.
        try:
            if provider_blocked(text):
                return ""
        except Exception:
            pass
        hint = text.split("[HINT]", 1)[1].strip().split("\n")[0]
        extra = ""
        low = hint.lower()
        if send_required(objective) and "not authorised" not in low and "contact your admin" not in low:
            extra = (
                " If this is a document, put it on the connected file store, share it, "
                "and include that link in the mail. Do not skip the mail. Do not invent a store that is not connected."
            )
        return f"Follow this exactly, then stop: {hint}.{extra}"

    if "DELEGATION ERROR" in text:
        cal = bool(re.search(r"(?i)\b(calendar|invite|event|htmlLink)\b", objective or ""))
        if cal:
            return (
                "Do not delegate creates or sends. On THIS worker: "
                "call_capability calendar.events.insert (calendarId=primary, sendUpdates=all, "
                "attendees, start/end with timeZone Asia/Kolkata), read the real htmlLink from the "
                "API response, then call_capability gmail.users.messages.send with that link. "
                "Do not invent a calendar URL. Do not call complete until both succeed."
            )
        return (
            "Do not delegate creates, shares, or sends. "
            "On THIS worker use call_capability for every write/send step. "
            "Do not call complete until those capabilities succeed."
        )
    if re.search(r"(?i)request_approval before", text):
        return (
            "Call request_approval once with a short concrete plan for the write/send steps, "
            "then stop and wait for the owner. Do not retry call_capability until approved."
        )
    if "PYTHON EXECUTION ERROR" in text or "TOOL EXECUTION ERROR" in text:
        if attempt >= 1:
            return (
                "That approach failed again. The arguments are not the problem — the approach is. "
                "Call search_api_docs for this exact endpoint and error before writing more code. "
                "Then take a different route: the documented request shape, another endpoint, "
                "or another connected provider. "
                "Do not hand this back to the owner as something to do manually. "
                "If nothing connected can do it, say exactly which capability is missing and stop."
            )
        return (
            "The last call failed. Read the error and name the assumption it disproves, "
            "then change that one thing and retry. Do not resend the same call and do not claim it worked."
        )
    return ""


def _inbound_ask(objective: str) -> str:
    """Subject/snippet/body of the inbound mail — not DIGITAL TWIN boilerplate.

    The webhook objective embeds Required behavior text that mentions score/doc/sheet
    for every mail. Judging those words as the user's ask causes false FAIL
    (e.g. project-completion → Task wrongly rejected for missing score).
    """
    text = objective or ""
    cut = re.split(r"(?is)\nRequired behavior\b", text, maxsplit=1)[0]
    cut = re.split(r"(?is)\nINBOUND MATERIALS\b", cut, maxsplit=1)[0]
    return cut.strip()


def hollow_work(objective: str, evidence: str) -> str:
    """Reject template/placeholder deliverables when the ask needed real judgment."""
    # Only the inbound mail ask — not the twin's standing instructions.
    obj = _inbound_ask(objective)
    blob = evidence or ""
    wants_judgment = bool(
        re.search(
            r"(?i)\b(score|comment|evaluat|review|grade|out of\s*\d+|feedback|"
            r"assess|mark(ing)?|rubric)\b",
            obj,
        )
    )
    if not wants_judgment:
        return ""

    if re.search(
        r"(?i)\[insert\b|\[todo\b|\[your (comment|score|feedback)|"
        r"lorem ipsum|placeholder text|tbd\b|coming soon|"
        r"insert comments and feedback|areas for improvement\.\.\.",
        blob,
    ):
        return (
            "The deliverable still has placeholder / template text. "
            "Read the inbound materials, write a real score and comments grounded in that work, "
            "then update the Doc/Sheet. Do not complete with '[Insert …]' stubs."
        )

    # Asked to update a Sheet/status tracker but append never succeeded
    # (check before soft score — a 404 append is definitive unfinished work)
    if re.search(r"(?i)\b(sheet|spreadsheet)\b", obj) or (
        re.search(r"(?i)\bstatus\b", obj) and re.search(r"(?i)\b(sheet|spreadsheet|tracker)\b", obj)
    ):
        append_ok = bool(
            re.search(
                r"(?i)CAPABILITY SUCCESS.*spreadsheets\.values\.(append|update)",
                blob,
            )
        )
        append_fail = bool(
            re.search(
                r"(?i)CAPABILITY ERROR.*spreadsheets\.values\.(append|update)",
                blob,
            )
        )
        created_sheet = bool(
            re.search(r"(?i)CAPABILITY SUCCESS.*spreadsheets\.create", blob)
        )
        if (created_sheet or append_fail) and not append_ok:
            return (
                "The Sheet was created or targeted but no rows were written "
                "(values.append failed or was skipped). "
                "Use the real spreadsheetId from create (not [SAVED-SHEET-ID]), "
                "append the status/score/comment rows, then continue."
            )

    # Asked for a numeric score but none appears in the work product
    if re.search(r"(?i)\bout of\s*\d+\b|\bscore\b", obj) and not _SCORE.search(blob):
        # Soft: only if we also created a doc (evidence mentions document/create)
        if re.search(r"(?i)document|docs\.google|CAPABILITY SUCCESS.*create", blob):
            return (
                "The ask required a score (e.g. out of 10) but none appears in the Doc/evidence. "
                "Judge the materials and put the real score + brief rationale in the Doc "
                "(and Sheet if asked), then continue."
            )
    return ""


def delivery_gap(objective: str, evidence: str) -> str:
    """A document send needs a stored link in the mail, not only a task-panel file."""
    hollow = hollow_work(objective, evidence)
    if hollow:
        return hollow
    missing = unfinished_send(objective, evidence)
    if missing:
        return missing
    ask = _inbound_ask(objective)
    if not send_required(ask) and not send_required(objective):
        return ""
    # Task-only / deadline follow-ups do not need a Drive Doc link
    if re.search(
        r"(?i)\b(project completion|google task|to[- ]?do|deadline|remind|"
        r"follow[- ]?up|action items?)\b",
        ask,
    ) and not re.search(
        r"(?i)\b(document|doc|sheet|spreadsheet|evaluat|score|out of)\b",
        ask,
    ):
        if send_proven(evidence) or re.search(
            r"(?i)CAPABILITY SUCCESS.*tasks\.tasks\.insert", evidence or ""
        ):
            return ""
    if not re.search(r"\b(document|doc)\b", ask, re.I):
        return ""
    links = re.findall(r"https?://\S+", evidence or "")
    real = [link for link in links if not placeholder_in(link)]
    if real:
        return ""
    if links:
        return (
            f"The link in that mail is a stand-in ({placeholder_in(links[0])}), not a real file. "
            "Create the file on the connected store, read the id or url out of the API response, "
            "share it, and send that."
        )
    # A shared file with a real id counts — the agent printed the id instead of the url.
    if re.search(r"(?i)\b(shared|share[d]?\s+with|permission)\b", evidence or "") and provider_id_in(evidence):
        return ""
    return (
        "The mail has no link the recipient can open. "
        "Put the document on the connected file store, share it, and include that link in the mail. "
        "Print that link so it can be checked."
    )


def unfinished_send(objective: str, evidence: str) -> str:
    """If the ask was to send and no tool printed SENT id=, the run is not done."""
    if not send_required(objective):
        return ""
    if send_proven(evidence):
        return ""
    blocked = provider_blocked(evidence)
    if blocked:
        return blocked
    # Delegate-of-writes was refused — mail never started; do not pretend the provider failed.
    if re.search(r"DELEGATION ERROR", evidence or "", re.I) and not re.search(
        r"CAPABILITY SUCCESS.*(messages\.send|\.send\b)", evidence or "", re.I
    ):
        return (
            "Writes were not started — do not delegate create/send. "
            "Use call_capability on this worker for the calendar/mail steps."
        )
    # Approval gate blocked the write — only if nothing has succeeded since (stale
    # "request_approval before" rows must not fail a run after the owner approved).
    if re.search(r"(?i)request_approval before", evidence or "", re.I) and not re.search(
        r"CAPABILITY SUCCESS", evidence or "", re.I
    ):
        return (
            "The write was blocked pending approval. "
            "Call request_approval, wait for the owner, then retry the send."
        )
    return "The message was not sent. No id came back from the connected provider."


def provider_blocked(evidence: str) -> str:
    """Delegate product/API blockers to provider adapter packages (no vendor names here)."""
    try:
        from plugins.capabilities.google.blocked import blocked_reason

        reason = blocked_reason(evidence)
        if reason:
            return reason
    except Exception:
        pass
    return ""


def gate_final(result: str, evidence: str, objective: str = "") -> tuple[bool, str]:
    """Code check. None of this calls a model.

    Returns (ok, issue). ok False means do not mark complete.
    """
    text = (result or "").strip()
    proof = evidence or ""
    obj = objective or ""
    if not text or is_thin(text):
        return False, "Final answer is empty or only points at a panel. State the finding."
    if re.search(r"\b(i will|i'll|let me|i am going to)\b", text, re.I) and "done" not in text.lower():
        return False, "Final answer describes future intent. Report the finished result."
    if _ERROR.search(proof) and _CLAIM.search(text) and not _PROOF.search(proof):
        return False, "A tool failed. Do not claim the action succeeded."
    fake = placeholder_in(text)
    if fake:
        return False, (
            f"'{fake}' is a stand-in, not a real value. "
            "Use the id or url the API actually returned, or say the step did not happen."
        )

    # Draft / suggest-only asks do not need CAPABILITY SUCCESS proof.
    tool_ask = send_required(obj) or bool(
        re.search(
            r"(?i)\b(create|share|update|append|insert|upload|invite|schedule)\b",
            obj,
        )
    )
    draft_only = bool(
        re.search(
            r"(?is)\b(suggest|draft|propose)\b.{0,120}\b(subject|reply|line)\b|"
            r"\b(do not send|don't send|recommendation-only|no (?:connected )?action)\b",
            obj,
        )
    ) or (
        not tool_ask
        and bool(re.search(r"(?i)\b(suggest|draft|propose|recommend)\b", obj))
    )
    if draft_only and not tool_ask:
        return True, ""

    # "saved preference/memory" is recall language, not a write claim.
    claim_scan = re.sub(
        r"(?i)\bsaved\s+(preference|memory|rule|setting|fact|convention)\b",
        " ",
        text,
    )
    claim_scan = re.sub(
        r"(?i)\b(no send|not sent|without sending|do not send|don't send|"
        r"recommendation-only|no tool)\b",
        " ",
        claim_scan,
    )

    if _CLAIM.search(claim_scan) and not _PROOF.search(proof) and not send_proven(proof):
        return False, "The answer claims a send or write that the tool results do not show."
    if re.search(r"\b(sent|emailed|mailed)\b", text, re.I) and not send_proven(proof):
        return False, "The answer claims a send that has no id from the provider."
    for score in _SCORE.findall(text):
        if score.replace(" ", "") not in proof.replace(" ", "") and score not in proof:
            return False, "State only a score the tool result or document actually contains."

    # Quote grounding is for inbound review / cited materials — not for write confirmations.
    # Docs/Sheets batchUpdate rarely echoes the inserted text, so quoting "## Risks" etc. is normal.
    wrote_ok = bool(
        re.search(
            r"(?i)CAPABILITY SUCCESS.*("
            r"documents\.batchUpdate|documents\.create|values\.(?:append|update)|"
            r"files\.create|permissions\.create|events\.(?:insert|patch|update)|"
            r"tasks\.tasks\.(?:insert|update)|messages\.send"
            r")",
            proof,
        )
    )
    writing_ask = bool(
        re.search(
            r"(?i)\b(append|create|add (?:a )?section|insert|write|patch|update)\b",
            obj,
        )
    )
    if not wrote_ok and not writing_ask:
        for quote in _QUOTE.findall(text):
            if quote not in proof:
                return False, "State only a quote that appears in the tool result or document."
    return True, ""
