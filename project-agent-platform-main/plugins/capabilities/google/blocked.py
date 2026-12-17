"""Google Cloud / Workspace blockers — keep product names and GCP quirks here."""
from __future__ import annotations

import re


def blocked_reason(evidence: str) -> str:
    """Human reason when a Google product API cannot complete the job.

    Used so the run stops cleanly (e.g. Slides API disabled) instead of the
    generic 'No id came back from the connected provider' send-gap failure.
    """
    text = evidence or ""
    # Validation / bad body shape is not an admin/API-disabled problem.
    if re.search(r"(?i)INVALID_ARGUMENT|invalid argument|Request contains an invalid", text):
        if not re.search(
            r"(?i)accessNotConfigured|SERVICE_DISABLED|insufficient authentication scopes|"
            r"ACCESS_TOKEN_SCOPE_INSUFFICIENT",
            text,
        ):
            return ""
    if re.search(
        r"(?i)(accessNotConfigured|SERVICE_DISABLED|API has not been used|"
        r"has not been enabled|is(?:\s+\w+)?\s+disabled|"
        r"enable(?:d)? the .+ API|enable .+ by visiting|"
        r"Cloud (?:Console|project)|Google Cloud Console|"
        r"prevents me from creating|cannot create the presentation|"
        r"API is (?:\w+\s+)?(?:disabled|not available)|"
        r"missing (?:a )?required (?:oauth )?scope|"
        r"Request had insufficient authentication scopes|"
        r"ACCESS_TOKEN_SCOPE_INSUFFICIENT)",
        text,
    ):
        product = "This Google Workspace feature"
        for pattern, label in (
            (r"slides|presentation|deck", "Google Slides"),
            (r"sheets|spreadsheet", "Google Sheets"),
            (r"docs\.googleapis|documents\.create|\bDocs API\b|\bGoogle Docs\b", "Google Docs"),
            (r"\btasks\.|Tasks API|\bGoogle Tasks\b", "Google Tasks"),
            (r"\bdrive\b", "Google Drive"),
            (r"gmail|messages\.send", "Gmail"),
            (r"calendar", "Google Calendar"),
        ):
            if re.search(pattern, text, re.I):
                product = label
                break
        return (
            f"{product} is not authorised on this connection. "
            f"Contact your admin to enable the API and grant the required scopes, then retry."
        )
    return ""


def hint_for(output: str) -> str:
    """Google-only recovery hints for capability / script errors."""
    text = output or ""
    if re.search(r"(?i)Unknown name [\"']?valueInputOption", text) or (
        re.search(r"(?i)valueInputOption", text)
        and re.search(r"(?i)Cannot find field|INVALID_ARGUMENT", text)
    ):
        return (
            "Sheets values.append: put valueInputOption (and spreadsheetId, range) in "
            "params/query — not in the JSON body. Body is only {\"values\": [[...]]}. "
            "Retry call_capability with that shape; do not switch to execute_python."
        )
    if re.search(r"(?i)Requested entity was not found|404", text) and re.search(
        r"(?i)spreadsheet|sheets\.googleapis", text
    ):
        return (
            "Spreadsheet id is wrong or inaccessible. First drive.files.list "
            "(mimeType spreadsheet / name contains the assignment sheet title) to get the "
            "real id, store it, then values.append with spreadsheetId in params."
        )
    if re.search(r"(?i)INVALID_ARGUMENT|invalid argument", text) and re.search(
        r"(?i)tasks\.|Tasks API|googleapis", text
    ):
        return (
            "Bad request shape on an existing capability — fix params/body and retry "
            "call_capability (Tasks `due` must be RFC 3339 like 2026-09-18T00:00:00.000Z). "
            "Do not switch to execute_python while tasks.tasks.insert (or the matching method) exists."
        )
    if blocked_reason(text):
        return (
            "This Google product is not authorised (API disabled or missing scope). "
            "Contact your admin — do not invent fake success. "
            "execute_python cannot bypass a disabled API or missing OAuth scope."
        )
    if re.search(
        r"(?i)(DefaultCredentialsError|Application Default Credentials|"
        r"Could not automatically determine credentials|google\.auth\.exceptions)",
        text,
    ):
        return (
            "get_secret('google') is an access_token STRING. Use Authorization: Bearer … "
            "or google.oauth2.credentials.Credentials(token=…). Prefer call_capability."
        )
    if re.search(
        r"(?i)Authorized user info was not in the expected format|missing fields:\s*email|"
        r"refresh_token",
        text,
    ):
        return (
            "Do not invent a google-sheets.js / Nango connection object. "
            "Use call_capability for sheets/drive/gmail methods with get_secret only as a Bearer token."
        )
    return ""
