"""Two tools that cover whatever the connected providers publish.

find_capability turns an intention into the exact method to call.
call_capability runs it, with the url, the required fields and the scope all
taken from the provider's own spec rather than from the model's memory.
"""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Dict

from plugins.tools.base import BaseTool

logger = logging.getLogger("tools.capability")

MAX_BODY_CHARS = 1500


def specs_configured(db) -> bool:
    """Cheap check so these tools stay hidden until a provider row points at a spec."""
    if db is None:
        return False
    try:
        from plugins.agents.models import IntegrationProvider

        return (
            db.query(IntegrationProvider)
            .filter(
                IntegrationProvider.is_active == True,  # noqa: E712
                IntegrationProvider.spec_type.isnot(None),
            )
            .first()
            is not None
        )
    except Exception as e:
        logger.info("Could not check for capability specs: %s", e)
        return False


class _CapabilityBase(BaseTool):
    def __init__(self, db=None, user_id=None, execution_id=None, state=None):
        self.db = db
        self.user_id = user_id
        self.execution_id = execution_id
        self.state = state

    def _providers(self):
        from plugins.capabilities.registry import spec_providers

        return spec_providers(self.user_id, self.db)

    def _connected_line(self) -> str:
        names = [f"{s.name} (`{s.provider}`)" for s in self._providers()]
        return ", ".join(names) if names else "none"


class FindCapabilityTool(_CapabilityBase):
    @property
    def name(self) -> str:
        return "find_capability"

    @property
    def effect(self) -> str:
        return "read"

    @property
    def description(self) -> str:
        return (
            "Look up the exact provider method for what you are trying to do, read out of "
            "the provider's own spec. Returns method names with their required fields, body "
            "fields and whether they take an upload. Use this before call_capability instead "
            "of guessing an endpoint."
        )

    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "goal": {
                    "type": "string",
                    "description": (
                        "What you want to happen, in a few words: 'create a document with "
                        "content', 'append rows to a sheet', 'share a file', 'send a mail'."
                    ),
                },
                "provider": {
                    "type": "string",
                    "description": "Optional. Limit the search to one connected provider.",
                },
            },
            "required": ["goal"],
        }

    def execute(self, goal: str = "", provider: str = None, **kwargs) -> str:
        if not str(goal or "").strip():
            return "[SYSTEM: CAPABILITY ERROR]\nSay what you want to do."
        try:
            from plugins.capabilities.registry import search_all, spec_providers

            available = spec_providers(self.user_id, self.db)
            hits = search_all(goal, self.user_id, self.db, provider=provider, limit=8)
        except Exception as e:
            logger.exception("Capability search failed")
            return f"[SYSTEM: CAPABILITY ERROR]\nCould not read the provider spec: {e}"

        if not hits:
            if not available:
                return (
                    "[SYSTEM: CAPABILITY EMPTY]\n"
                    f"No connected provider has a published spec + adapter. "
                    f"Connected: {self._connected_line()}.\n"
                    "Use execute_python against that provider's API."
                )
            return (
                "[SYSTEM: CAPABILITY EMPTY]\n"
                f"No method matched '{goal}' in the loaded specs. Connected: {self._connected_line()}.\n"
                "Retry with a shorter single-step goal (e.g. 'create spreadsheet', 'share file', "
                "'send mail'), then call_capability — not execute_python."
            )

        lines = [f"- [{spec.provider}] {method.line()}" for spec, method in hits]
        return (
            "[SYSTEM: CAPABILITIES FOUND]\n"
            + "\n".join(lines)
            + "\n\nCall one with call_capability(provider, method, params, body, media) "
            "or call_capability(goal=…)."
        )


class CallCapabilityTool(_CapabilityBase):
    @property
    def name(self) -> str:
        return "call_capability"

    @property
    def effect(self) -> str:
        return "write"

    def effect_for(self, data: dict | None = None) -> str:
        """GET/HEAD stay reads so they can start while the rest of the message streams."""
        data = data or {}
        method_id = str(data.get("method") or "")
        provider = data.get("provider")
        goal = str(data.get("goal") or "").strip()
        try:
            if method_id:
                from plugins.capabilities.registry import resolve

                spec, index = resolve(provider, self.user_id, self.db)
                target = index.get(method_id) if index else None
                if target:
                    return target.effect
            elif goal:
                from plugins.capabilities.registry import resolve_goal

                _, target, _ = resolve_goal(goal, self.user_id, self.db, provider=provider or None)
                if target:
                    return target.effect
        except Exception:
            pass
        return "write"

    def needs_approval_for(self, data: dict | None = None) -> bool:
        return self.effect_for(data) != "read"

    @property
    def needs_approval(self) -> bool:
        return True

    @property
    def description(self) -> str:
        return (
            "Run one method from a connected provider's spec. The url, required fields and "
            "scope come from the spec, so nothing is guessed. "
            "Pass method from find_capability, or pass goal alone when the action is obvious "
            "(e.g. 'create a document with content') — a clear match runs in one hop; "
            "if several methods are close, you get a short list instead of a guess. "
            "media={'content': document_text, 'convert_from': 'markdown'} uploads the real "
            "text as rich content in the same call that creates the file. "
            "For a raw-message mail field, pass body={'email': {'to','subject','markdown'}} "
            "and the message is encoded for you. Prints the ids and links the provider returned."
        )

    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "provider": {
                    "type": "string",
                    "description": "A connected provider key. Optional when only one provider has a spec.",
                },
                "method": {
                    "type": "string",
                    "description": "A method id from find_capability, e.g. resource.action. Optional if goal is set.",
                },
                "goal": {
                    "type": "string",
                    "description": (
                        "What you want when you do not know the method id yet. "
                        "Used only when method is empty. Clear matches run immediately."
                    ),
                },
                "params": {
                    "type": "object",
                    "description": "Path and query arguments named by the spec.",
                },
                "body": {"type": "object", "description": "Request body fields named by the spec."},
                "media": {
                    "type": "object",
                    "description": (
                        "Optional upload: {'content': ..., 'mime_type': ..., "
                        "'convert_from': 'markdown'}."
                    ),
                },
            },
            "required": [],
        }

    def execute(
        self,
        provider: str = "",
        method: str = "",
        goal: str = "",
        params: dict = None,
        body: dict = None,
        media: dict = None,
        **kwargs,
    ) -> str:
        from plugins.capabilities.call import CallProblem, build_request, call_signature, surface_fields
        from plugins.capabilities.registry import resolve, resolve_goal

        params = params if isinstance(params, dict) else {}
        body = body if isinstance(body, dict) else None
        media = media if isinstance(media, dict) else None

        method = str(method or "").strip()
        goal = str(goal or "").strip()

        if not method:
            if not goal:
                return (
                    "[SYSTEM: CAPABILITY ERROR]\n"
                    "Pass method (from find_capability) or goal (what you want to happen)."
                )
            try:
                spec, target, alts = resolve_goal(
                    goal, self.user_id, self.db, provider=provider or None
                )
            except Exception as e:
                logger.exception("Could not resolve a goal to a method")
                return f"[SYSTEM: CAPABILITY ERROR]\nCould not look up that goal: {e}"
            if target is None:
                if not alts:
                    return (
                        "[SYSTEM: CAPABILITY EMPTY]\n"
                        f"Nothing in the connected specs matches '{goal}'. "
                        f"Connected: {self._connected_line()}.\n"
                        "Retry with a shorter single-step goal. "
                        "Use call_capability step-by-step (create → share → send). "
                        "execute_python only if no capability method exists for that step."
                    )
                lines = [f"- [{s.provider}] {m.line()}" for s, m in alts[:6]]
                return (
                    "[SYSTEM: CAPABILITY AMBIGUOUS]\n"
                    f"Several methods match '{goal}'. Pick one and call again with method=…\n"
                    + "\n".join(lines)
                )
            # Clear winner — continue with that method.
            provider = spec.provider
            method = target.id
        else:
            try:
                spec, index = resolve(provider, self.user_id, self.db)
            except Exception as e:
                logger.exception("Could not resolve a provider spec")
                return f"[SYSTEM: CAPABILITY ERROR]\nCould not load the provider spec: {e}"

            if not spec or index is None:
                return (
                    "[SYSTEM: CAPABILITY ERROR]\n"
                    f"'{provider}' is not a connected provider with a spec. Connected: {self._connected_line()}."
                )

            target = index.get(method)
            if target is None:
                if not index.methods:
                    return (
                        "[SYSTEM: CAPABILITY ERROR]\n"
                        f"{spec.provider} has a spec configured but the method index is empty "
                        f"(discovery docs did not load). preferred_apis={list(spec.preferred_apis)}.\n"
                        "Check backend logs, or use execute_python."
                    )
                close = index.closest(method, limit=3)
                suggestion = "\n".join(f"- {m.line()}" for m in close)
                return (
                    "[SYSTEM: CAPABILITY ERROR]\n"
                    f"{spec.provider} publishes no method called '{method}'.\n"
                    + (f"Closest matches:\n{suggestion}" if suggestion else "Search again with find_capability.")
                )

        # Providers without an adapter package are script territory.
        try:
            from plugins.capabilities.google import has_adapter

            if not has_adapter(spec.provider, spec.name):
                return (
                    "[SYSTEM: CAPABILITY EMPTY]\n"
                    f"`{spec.provider}` has a spec but no capability adapter package. "
                    "Use execute_python for this provider."
                )
        except Exception:
            pass

        meta = self._metadata()
        try:
            from plugins.capabilities.google import prepare_call, prepare_from_task

            params, body, media = prepare_from_task(target, params, body, media, meta)
            params, body, media = prepare_call(target, params, body, media)
        except Exception as e:
            logger.exception("Google adapter prep failed")
            return f"[SYSTEM: CAPABILITY ERROR]\nCould not prepare that Google call: {e}"

        repeat = self._already_done(spec.provider, target, params, body, media, call_signature)
        if repeat:
            return repeat

        try:
            request = build_request(target, params=params, body=body, media=media)
        except CallProblem as problem:
            return f"[SYSTEM: CAPABILITY ERROR]\n{problem}"
        except Exception as e:
            logger.exception("Could not build the request")
            return f"[SYSTEM: CAPABILITY ERROR]\nCould not build that call: {e}"

        try:
            from plugins.capabilities.credentials import auth_headers

            headers = auth_headers(spec.provider, self.user_id, self.db, spec.auth_style)
        except Exception as e:
            text = str(e)
            if "🚨" in text:
                return f"[SYSTEM: HALT_FOR_AUTH]\n{text}"
            return f"[SYSTEM: CAPABILITY ERROR]\n{text}"

        headers.update(request.headers)
        try:
            import httpx

            timeout = float(os.getenv("CAPABILITY_TIMEOUT_SEC", "30"))
            with httpx.Client(timeout=timeout, follow_redirects=True) as client:
                response = client.request(
                    request.http_method,
                    request.url,
                    params=request.query or None,
                    headers=headers,
                    json=request.json_body,
                    content=request.content,
                )
        except Exception as e:
            return (
                "[SYSTEM: CAPABILITY ERROR]\n"
                f"{target.id} could not be reached: {e}\n"
                "[HINT] If this keeps happening, do this step in execute_python and print the error body."
            )

        return self._report(spec, target, response, surface_fields, media, params, body)

    # --- helpers ---------------------------------------------------------

    def _metadata(self) -> dict | None:
        meta = getattr(getattr(self, "state", None), "metadata", None)
        if not isinstance(meta, dict):
            return None
        # Recipes read objective / Gmail thread ids from metadata; runtime keeps
        # them on workflow_context for webhook-spawned digital-twin runs.
        ctx = getattr(getattr(self, "state", None), "context", None)
        workflow = getattr(ctx, "workflow_context", None) if ctx is not None else None
        if not isinstance(workflow, dict) and isinstance(ctx, dict):
            workflow = ctx.get("workflow_context") or {}
        if isinstance(workflow, dict):
            if not any(
                isinstance(meta.get(k), str) and meta.get(k).strip()
                for k in ("objective", "goal", "task", "user_goal")
            ):
                obj = workflow.get("objective") or workflow.get("goal")
                if isinstance(obj, str) and obj.strip():
                    meta["objective"] = obj
            # Threading must survive into ensure_mail_body or Gmail starts a new conversation.
            for src, dest in (
                ("gmail_thread_id", "gmail_thread_id"),
                ("gmail_thread_id", "thread_id"),
                ("gmail_message_id", "gmail_message_id"),
                ("message_id_hdr", "message_id_hdr"),
                ("rfc_message_id", "rfc_message_id"),
                ("inbound_subject", "inbound_subject"),
                ("email_address", "email_address"),
            ):
                val = workflow.get(src)
                if val and not meta.get(dest):
                    meta[dest] = val
        return meta

    def _already_done(self, provider, target, params, body, media, signer) -> str:
        """A write repeated inside one run is almost always a duplicate, not an intention."""
        if target.is_read:
            return ""
        meta = self._metadata()
        if meta is None:
            return ""
        signature = signer(provider, target.id, params, body, media)
        done = meta.setdefault("capability_calls", {})
        previous = done.get(signature)
        if previous:
            return (
                "[SYSTEM: CAPABILITY ALREADY DONE]\n"
                f"{target.id} was already called with these exact arguments in this task, and it worked:\n"
                f"{previous}\n"
                "Nothing was sent twice. Use that result and move on."
            )
        meta["capability_pending"] = signature
        return ""

    def _remember(self, spec, target, summary: str, params, body, media) -> None:
        meta = self._metadata()
        if meta is None:
            return
        signature = meta.pop("capability_pending", None)
        if signature and not target.is_read:
            meta.setdefault("capability_calls", {})[signature] = summary[:400]
        meta.setdefault("capability_sequence", []).append(
            {
                "provider": spec.provider,
                "method": target.id,
                "params": sorted((params or {}).keys()),
                "body": sorted((body or {}).keys()) if isinstance(body, dict) else [],
                "had_media": bool(media),
            }
        )

    def _note_document(self, media) -> None:
        """The body went over the wire, which is what the empty-file check looks for."""
        meta = self._metadata()
        if meta is None or not isinstance(media, dict):
            return
        content = media.get("content")
        if isinstance(content, str) and len(content.strip()) > 200:
            meta["document_body_sent"] = True

    def _report(self, spec, target, response, surface, media, params=None, body=None) -> str:
        try:
            payload = response.json()
        except Exception:
            payload = None

        raw = response.text or ""
        if response.status_code >= 400:
            hint = ""
            blob = f"{response.status_code} {raw}"
            try:
                from plugins.capabilities.google import has_adapter
                from plugins.capabilities.google.blocked import blocked_reason, hint_for as google_hint

                if has_adapter(spec.provider, getattr(spec, "name", "") or ""):
                    reason = blocked_reason(blob + "\n" + str(getattr(target, "id", "")))
                    if reason:
                        meta = self._metadata()
                        if isinstance(meta, dict):
                            meta["provider_blocked_reason"] = reason
                    hint = google_hint(blob) or hint
            except Exception:
                pass
            if not hint:
                try:
                    from plugins.executions.evidence import hint_for

                    hint = hint_for(blob)
                except Exception:
                    hint = ""
            reason = None
            try:
                meta = self._metadata()
                if isinstance(meta, dict):
                    reason = meta.get("provider_blocked_reason")
            except Exception:
                reason = None
            if reason:
                message = (
                    "[SYSTEM: CAPABILITY ERROR]\n"
                    f"{reason}\n\n"
                    f"{target.id} returned {response.status_code}.\n{raw[:MAX_BODY_CHARS]}"
                )
            else:
                message = (
                    "[SYSTEM: CAPABILITY ERROR]\n"
                    f"{target.id} returned {response.status_code}.\n{raw[:MAX_BODY_CHARS]}"
                )
            if hint:
                message += f"\n\n[HINT] {hint}"
            return message

        fields = surface(payload) if payload is not None else []
        body_text = ""
        if payload is not None:
            try:
                body_text = json.dumps(payload)[:MAX_BODY_CHARS]
            except Exception:
                body_text = raw[:MAX_BODY_CHARS]
        else:
            body_text = raw[:MAX_BODY_CHARS]

        # Provider adapter packages own remember + success wording (no vendor rules here).
        try:
            from plugins.capabilities.google import format_success, has_adapter

            if has_adapter(spec.provider, getattr(spec, "name", "") or ""):
                summary = format_success(
                    target,
                    self._metadata(),
                    payload if isinstance(payload, dict) else None,
                    response.status_code,
                    fields,
                    body_text,
                )
                self._remember(spec, target, summary, params or {}, body, media)
                self._note_document(media)
                try:
                    from plugins.tools.checklist_advance import advance_checklist_for_capability

                    advance_checklist_for_capability(self.db, self.execution_id, target.id)
                except Exception:
                    pass
                return summary
        except Exception:
            pass

        lines = [f"[SYSTEM: CAPABILITY SUCCESS]\n{target.id} returned {response.status_code}."]
        if re.search(r"(?i)(?:^|[.#_])send(?:$|[.#_])", target.id) or target.id.endswith(".send"):
            lines[0] = lines[0].replace("returned", "sent")
            if isinstance(payload, dict) and payload.get("id"):
                lines.append(f"sent message_id={payload.get('id')}")
        if fields:
            lines.append("\n".join(fields))
        if body_text:
            lines.append(body_text)
        summary = "\n".join(lines)

        self._remember(spec, target, summary, params or {}, body, media)
        self._note_document(media)
        try:
            from plugins.tools.checklist_advance import advance_checklist_for_capability

            advance_checklist_for_capability(self.db, self.execution_id, target.id)
        except Exception:
            pass
        return summary
