import os
import re
import sys
from plugins.executions.state import AgentState, ExecutionInfo, AgentIO
from plugins.executions.prompt_builder import (
    build_system_rules,
    trim_messages,
    summarize_old_tool_results,
    max_agent_turns,
    route_model,
    capable_model,
    default_timezone,
    env_bool,
)
from plugins.executions.chat_messages import (
    is_plan_not_result as _is_plan_not_result,
    append_assistant as _append_assistant,
    clean_stored_messages as _clean_stored_messages,
    prior_tool_success as _prior_tool_success,
    is_clarifying_user_turn as _is_clarifying_user_turn,
    synthesize_closing as _synthesize_closing,
    close_todo_checklist as _close_todo_checklist,
)

# Module-level cache so Nango /config is only fetched once per process
_nango_providers_cache: str = ""


def _thin_answer(text: str) -> bool:
    blob = (text or "").strip().lower()
    if not blob or blob in {"task completed.", "done", "completed"}:
        return True
    if "open it in the panel" in blob or "open the document panel" in blob or "open the document" in blob:
        return True
    if blob.startswith("saved ") and ("panel" in blob or "open it" in blob or len(blob) < 40):
        return True
    return False


def _repair_tool_call_pairs(messages: list) -> list:
    """Make assistant tool_calls contiguous with their tool replies.

    OpenAI rejects histories where anything (user/assistant/nudge) sits between an
    assistant tool_calls message and its tool results. Also drops orphan tool rows
    and stubs missing replies.
    """
    if not messages:
        return messages

    # Index tool replies by id (last wins if duplicates)
    by_id: dict = {}
    for msg in messages:
        if isinstance(msg, dict) and msg.get("role") == "tool" and msg.get("tool_call_id"):
            by_id[msg["tool_call_id"]] = msg

    consumed: set = set()
    out: list = []

    for msg in messages:
        if not isinstance(msg, dict):
            continue

        # Skip tool rows here — they are re-attached under their assistant
        if msg.get("role") == "tool":
            continue

        # Drop ephemeral UI bubbles if they leaked into persisted history
        if msg.get("live") or (
            msg.get("role") == "assistant"
            and not msg.get("tool_calls")
            and str(msg.get("content") or "").startswith("⚡ Executing")
        ):
            continue

        if msg.get("role") == "assistant" and msg.get("tool_calls"):
            tcs = [tc for tc in (msg.get("tool_calls") or []) if isinstance(tc, dict) and tc.get("id")]
            if not tcs:
                text = msg.get("content") if isinstance(msg.get("content"), str) else ""
                if text and text.strip():
                    slim = dict(msg)
                    slim.pop("tool_calls", None)
                    out.append(slim)
                continue

            new_msg = dict(msg)
            new_msg["tool_calls"] = tcs
            out.append(new_msg)
            for tc in tcs:
                tid = tc["id"]
                reply = by_id.get(tid)
                if reply is not None:
                    out.append(reply)
                    consumed.add(tid)
                else:
                    out.append({
                        "role": "tool",
                        "tool_call_id": tid,
                        "content": "[SYSTEM: tool result omitted from history]",
                    })
                    consumed.add(tid)
            continue

        out.append(msg)

    return out


def _close_from_document(doc: dict) -> str:
    """The chat answer is the finding, not a pointer at the panel."""
    import re

    content = str((doc or {}).get("content") or "")
    match = re.search(r"(?is)overall assessment\s*\n+(.*?)(?:\n#{1,3}\s|\Z)", content)
    body = (match.group(1) if match else content).strip()
    body = re.sub(r"[#*_`>]", "", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    lines = [ln.strip() for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("-")]
    snippet = "\n".join(lines[:4]).strip()
    if len(snippet) > 500:
        snippet = snippet[:500].rsplit(" ", 1)[0].strip()
    return snippet


def _parse_tool_arguments(raw: str, tool_name: str) -> dict:
    """Parse tool args. Recover write_document when the model emits broken JSON."""
    import json
    import re

    text = (raw or "").strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        pass

    # Close a truncated object so a cut-off string can still parse.
    trimmed = text
    if trimmed.count('"') % 2 == 1:
        trimmed += '"'
    if not trimmed.endswith("}"):
        trimmed += "}"
    try:
        data = json.loads(trimmed)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    if tool_name != "write_document":
        raise json.JSONDecodeError("invalid tool arguments", text, 0)

    def _field(name: str) -> str:
        match = re.search(rf'"{name}"\s*:\s*"', text)
        if not match:
            return ""
        rest = text[match.end():]
        # Stop at the next JSON key, not at an unescaped quote inside the body.
        end = re.search(r'",\s*"[A-Za-z_]+"\s*:', rest)
        chunk = rest[: end.start()] if end else rest
        chunk = re.sub(r'"\s*}\s*$', "", chunk)
        return chunk.replace("\\n", "\n").replace('\\"', '"').replace("\\t", "\t")

    title = _field("title") or "Document"
    content_type = _field("content_type") or "markdown"
    content = _field("content")
    if not content and not title:
        raise json.JSONDecodeError("invalid tool arguments", text, 0)
    return {"title": title, "content_type": content_type or "markdown", "content": content}


def _fill_write_document(args: dict, draft: str, docs: list, objective: str) -> dict:
    """Empty write_document calls still have a body: the draft, or the document already saved."""
    data = dict(args or {})
    title = (data.get("title") or data.get("name") or "").strip()
    content = (data.get("content") or data.get("body") or data.get("text") or data.get("markdown") or "").strip()
    if title and content:
        data["title"] = title
        data["content"] = content
        data.setdefault("content_type", "markdown")
        return data
    text = (draft or "").strip()
    if len(text) > 80 and not text.lower().startswith("[system"):
        data["title"] = title or "Document"
        data["content"] = text
        data.setdefault("content_type", "markdown")
        return data
    if docs:
        last = docs[-1] or {}
        data["title"] = title or (last.get("title") or "Document")
        data["content"] = content or (last.get("content") or "")
        data["content_type"] = data.get("content_type") or last.get("content_type") or "markdown"
    return data

class AgentRuntime:
    """
    H-031 Agent Runtime: Executes the agent loop with token-efficient prompts/tools.
    """
    def __init__(self):
        pass
        
    async def execute(self, state: AgentState, db=None) -> AgentState:
        try:
            # Reconstruct prompt and context from state
            objective = state.context.workflow_context.get("objective", "")
            system_rules = state.context.execution_context.get("system_instructions", "")
            trigger = state.context.workflow_context.get("trigger")
            user_directives = state.context.workflow_context.get("user_directives")
            
            # Connected integrations (dynamic from Nango — no hardcoded provider list)
            user_saas_credentials = []
            previous_output = {}
            user_id = None
            org_id = None
            if db:
                from plugins.executions.models import Execution
                exec_obj = db.query(Execution).filter(Execution.id == state.identity.execution_id).first()
                if exec_obj:
                    previous_output = exec_obj.output or {}
                    org_id = exec_obj.organization_id
                if exec_obj and exec_obj.todo:
                    org_id = exec_obj.todo.organization_id
                    user_id = exec_obj.todo.created_by
                    
                    from plugins.executions.workspace_scope import load_capabilities
                    try:
                        caps = load_capabilities(user_id, db)
                        user_saas_credentials = list(caps.connections)
                    except Exception as e:
                        print(f"Warning: Failed to fetch Nango connections: {e}")
                    
            cred_text = "\n".join(
                [f"- Name: {c['name']}, Provider: {c['provider']}, Connection ID: {c['id']}" for c in user_saas_credentials]
            ) or "None"
            
            user_timezone = default_timezone()
            if db:
                from plugins.executions.models import Execution
                exec_obj = db.query(Execution).filter(Execution.id == state.identity.execution_id).first()
                if exec_obj and exec_obj.todo:
                    plan_data = exec_obj.todo.plan_data
                    if plan_data:
                        if isinstance(plan_data, str):
                            import json
                            try:
                                plan_data = json.loads(plan_data)
                            except Exception:
                                plan_data = {}
                        user_timezone = plan_data.get("user_timezone", user_timezone)
            
            from datetime import datetime
            import zoneinfo
            try:
                tz = zoneinfo.ZoneInfo(user_timezone)
            except Exception:
                tz = zoneinfo.ZoneInfo("UTC")
            current_time = datetime.now(tz).strftime("%Y-%m-%d %I:%M %p %Z")
            
            capability_hints = []
            try:
                from plugins.capabilities.registry import spec_providers as _spec_providers

                google_rules_added = False
                for spec in _spec_providers(user_id, db):
                    hint = (spec.runtime_hint or "").strip()
                    if hint:
                        capability_hints.append(f"{spec.name}: {hint}")
                    else:
                        capability_hints.append(
                            f"{spec.name} (`{spec.provider}`) has a spec — look the method up, then call it."
                        )
                    # Vendor-specific operating rules live in capabilities/<provider>/ — not generic prompts.
                    if not google_rules_added:
                        try:
                            from plugins.capabilities.google import has_adapter, runtime_rules

                            if has_adapter(spec.provider, spec.name or ""):
                                rules = (runtime_rules() or "").strip()
                                if rules:
                                    capability_hints.append(rules)
                                    google_rules_added = True
                        except Exception:
                            pass
            except Exception as e:
                print(f"Warning: capability hints skipped: {e}")
            
            system_rules = build_system_rules(
                base_instructions=system_rules or "",
                connections=user_saas_credentials,
                current_time=current_time,
                trigger=trigger,
                user_directives=user_directives,
                capability_hints=capability_hints or None,
            )
            subagents = state.context.execution_context.get("subagents", [])
            
            import os
            import json
            import openai
            from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
            import asyncio
            
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable is missing")
            
            client = openai.AsyncOpenAI(
                api_key=api_key,
                base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
                timeout=float(os.getenv("OPENAI_REQUEST_TIMEOUT", "25")),
            )
            
            from plugins.tools import get_all_tools
            
            tool_instances = get_all_tools(
                db=db, 
                user_id=state.context.organization_context.get("user_id") or user_id,
                execution_id=state.identity.execution_id,
                state=state,
                trigger=trigger,
            )
            
            tools = [t.get_openai_schema() for t in tool_instances]
            tool_map = {t.name: t for t in tool_instances}

            # Load messages from state if we are continuing
            messages = _clean_stored_messages(state.metadata.get("messages", []) or [])
            
            # --- SANITIZE PAST MESSAGES ---
            # Keep recent tool evidence (IDs, receipts) so continues don't invent state.
            # Drop only older bulky tool dumps; always keep approval + last N tool results.
            # CRITICAL: every assistant tool_calls id must have a matching tool message
            # or the provider rejects the request (400 unpaired tool_call_id).
            KEEP_RECENT_TOOLS = int(os.getenv("AGENT_KEEP_RECENT_TOOL_RESULTS", "8"))
            cleaned_past = []

            tool_indices = [
                i for i, m in enumerate(messages)
                if isinstance(m, dict) and m.get("role") == "tool"
            ]
            keep_tool_idx = set(tool_indices[-KEEP_RECENT_TOOLS:]) if tool_indices else set()
            for i, m in enumerate(messages):
                if not isinstance(m, dict) or m.get("role") != "tool":
                    continue
                raw = m.get("content")
                text = raw if isinstance(raw, str) else ""
                if "[SYSTEM: WAITING FOR USER APPROVAL]" in text or "[SYSTEM: DOCUMENT SAVED]" in text:
                    keep_tool_idx.add(i)

            keep_tc_ids = set()
            for i in keep_tool_idx:
                tcid = messages[i].get("tool_call_id")
                if tcid:
                    keep_tc_ids.add(tcid)

            for i, msg in enumerate(messages):
                if not isinstance(msg, dict):
                    continue
                role = msg.get("role")
                raw_content = msg.get("content")
                content_text = raw_content if isinstance(raw_content, str) else ""

                if role == "tool":
                    if i in keep_tool_idx:
                        if (
                            len(content_text) > 4000
                            and "[SYSTEM: DOCUMENT SAVED]" not in content_text
                            and "[SYSTEM: WAITING FOR USER APPROVAL]" not in content_text
                        ):
                            slim = dict(msg)
                            slim["content"] = content_text[:4000] + "\n...[truncated for continue]"
                            cleaned_past.append(slim)
                        else:
                            cleaned_past.append(msg)
                    continue

                if role == "assistant" and msg.get("tool_calls"):
                    tcs = msg.get("tool_calls") or []
                    # Only keep tool_calls that still have a matching tool row (or are approval
                    # whose tool row we forced into keep_tc_ids). Never keep siblings of approval
                    # whose responses were trimmed — that causes unpaired tool_call_id 400s.
                    kept_tcs = [
                        tc
                        for tc in tcs
                        if isinstance(tc, dict) and tc.get("id") in keep_tc_ids
                    ]
                    if kept_tcs:
                        new_msg = dict(msg)
                        new_msg["tool_calls"] = kept_tcs
                        cleaned_past.append(new_msg)
                        continue
                    if not content_text.strip():
                        continue
                    new_msg = dict(msg)
                    new_msg.pop("tool_calls", None)
                    cleaned_past.append(new_msg)
                    continue

                cleaned_past.append(msg)

            messages = trim_messages(cleaned_past)
            messages = summarize_old_tool_results(messages)
            messages = _repair_tool_call_pairs(messages)
            # Build prompt
            if not any(m.get("role") == "user" for m in messages):
                # Dynamically fetch configured Nango providers
                global _nango_providers_cache
                nango_providers = _nango_providers_cache
                if not nango_providers:
                    try:
                        import httpx as _httpx
                        _nango_url = os.environ.get("NANGO_URL", "http://localhost:3003")
                        _nango_secret = os.environ.get("NANGO_SECRET_KEY", "")
                        if _nango_secret:
                            _res = _httpx.get(f"{_nango_url}/config", headers={"Authorization": f"Bearer {_nango_secret}"}, timeout=0.5)
                            if _res.status_code == 200:
                                configs = _res.json().get("configs", [])
                                nango_providers = ", ".join([c.get("provider", c.get("unique_key")) for c in configs])
                                _nango_providers_cache = nango_providers  # cache for next time
                    except Exception:
                        pass
                
                if not nango_providers:
                    nango_providers = "configured providers via Nango"
                
                resolved_system_rules = system_rules.replace("{{NANGO_PROVIDERS}}", nango_providers)
                
                # Compact first-turn pack (avoid duplicating the full system essay as a user message)
                prompt = f"{resolved_system_rules}\n\nObjective:\n{objective}"
                try:
                    from plugins.executions.prompt_skills import match_skill_hint
                    craft = match_skill_hint(objective)
                    if craft:
                        prompt += f"\n\n{craft}"
                except Exception as e:
                    print(f"Warning: prompt skill hint skipped: {e}")
                if subagents:
                    prompt += "\n\nSubagents (use delegate):\n"
                    for sub in subagents:
                        prompt += f"- {sub['name']}: {sub.get('description') or ''}\n"
                
                # Fetch memories — for Gmail, bias recall toward reusable work criteria
                if db and org_id and user_id:
                    try:
                        from plugins.memory.service import MemoryService
                        memory_service = MemoryService(db)
                        recall_q = objective[:200]
                        if trigger == "gmail_push_notification":
                            recall_q = (
                                f"work_criteria policy criteria rules {objective[:280]}"
                            )
                        memories = memory_service.search_memories(
                            org_id, user_id, recall_q, limit=5 if trigger == "gmail_push_notification" else 3
                        )
                        if memories:
                            memory_context = (
                                "Memories (reuse work_criteria ONLY if fingerprint matches "
                                "THIS job; different topic/document = new path):\n"
                                + "\n".join(f"- {m.content[:320]}" for m in memories)
                            )
                            prompt += f"\n\n{memory_context}"
                        # Past mistakes → do not repeat (private + org-global access/share)
                        try:
                            from plugins.executions.lessons import (
                                recall_lessons,
                                format_lessons_block,
                                maybe_save_user_correction_lesson,
                                classify_lesson_scope,
                            )
                            # Inbound platform feedback (e.g. Access Denied) → org-wide lesson
                            _is_g, _kind = classify_lesson_scope(objective)
                            if _kind == "access_share" or (
                                _is_g and _kind in ("python_import", "helper_api", "auth_token")
                            ):
                                maybe_save_user_correction_lesson(
                                    db,
                                    organization_id=org_id,
                                    user_id=user_id,
                                    user_text=objective[:800],
                                    objective=objective,
                                )
                            lessons = recall_lessons(
                                db,
                                organization_id=org_id,
                                user_id=user_id,
                                query=objective[:400],
                            )
                            block = format_lessons_block(lessons)
                            if block:
                                prompt += f"\n\n{block}"
                        except Exception as le:
                            print(f"Warning: lesson recall skipped: {le}")
                        try:
                            from plugins.skills.service import recall_skills, format_skills_block

                            recipes = recall_skills(
                                db,
                                organization_id=org_id,
                                query=objective[:400],
                            )
                            recipe_block = format_skills_block(recipes)
                            if recipe_block:
                                prompt += f"\n\n{recipe_block}"
                        except Exception as se:
                            print(f"Warning: skill recall skipped: {se}")
                    except Exception as e:
                        print(f"Warning: Failed to recall agent memories via pgvector: {e}")
                
                messages.append({"role": "user", "content": prompt})
            
            # If user replied (or we are continuing internally), append as user message
            user_reply = state.metadata.get("user_reply")
            if user_reply is not None:
                reply_text = user_reply if user_reply.strip() else "Please proceed."
                messages.append({
                    "role": "user",
                    "content": f"[User Reply]\n{reply_text}"
                })
                # Persist corrective feedback so later runs avoid the same mistake
                # (Access Denied / share issues → org-global; other corrections → private)
                if db and org_id and user_id and reply_text.strip():
                    try:
                        from plugins.executions.lessons import maybe_save_user_correction_lesson
                        maybe_save_user_correction_lesson(
                            db,
                            organization_id=org_id,
                            user_id=user_id,
                            user_text=reply_text,
                            objective=objective,
                        )
                    except Exception as le:
                        print(f"Warning: user correction lesson skipped: {le}")
                state.metadata["user_reply"] = None # clear it
                state.metadata["has_approved_plan"] = True # unlock write actions

            max_turns = max_agent_turns(trigger)
            agent_model = route_model(objective, trigger)
            turn = 0
            # Set before the loop so a zero-turn config cannot leave them unbound below.
            status = "EXECUTING"
            response_text = ""
            has_called_complete = False
            used_execute_python = False
            gmail_twin_nudge_sent = False
            # Continues inherit prior tool results — do not treat a Q&A turn as "no work yet".
            ran_any_tool = any(
                isinstance(m, dict) and m.get("role") == "tool" for m in messages
            )
            plan_only_nudge_sent = False
            enable_write_judge = env_bool("ENABLE_WRITE_JUDGE", False)
            
            while turn < max_turns:
                turn += 1
                messages = trim_messages(messages)
                messages = summarize_old_tool_results(messages)

                # Pick up mid-run user replies queued onto agent_state.metadata (e.g. chat)
                if db and state.identity.execution_id:
                    try:
                        from plugins.executions.models import Execution as _ExecPending
                        from sqlalchemy.orm.attributes import flag_modified
                        _pending_exec = db.query(_ExecPending).filter(
                            _ExecPending.id == int(state.identity.execution_id)
                        ).first()
                        if _pending_exec and isinstance(_pending_exec.agent_state, dict):
                            _agent_state = dict(_pending_exec.agent_state)
                            _meta = dict(_agent_state.get("metadata") or {})
                            _queued_reply = _meta.pop("user_reply", None)
                            if _queued_reply:
                                messages.append({
                                    "role": "user",
                                    "content": f"[User Reply]\n{_queued_reply}"
                                })
                                state.metadata["has_approved_plan"] = True
                                if org_id and user_id:
                                    try:
                                        from plugins.executions.lessons import maybe_save_user_correction_lesson
                                        maybe_save_user_correction_lesson(
                                            db,
                                            organization_id=org_id,
                                            user_id=user_id,
                                            user_text=str(_queued_reply),
                                            objective=objective,
                                        )
                                    except Exception as le:
                                        print(f"Warning: queued correction lesson skipped: {le}")
                                _agent_state["metadata"] = _meta
                                _pending_exec.agent_state = _agent_state
                                flag_modified(_pending_exec, "agent_state")
                                db.commit()
                    except Exception as e:
                        print(f"Warning: Failed to pick up queued user reply: {e}")

                # After trim / user inject — enforce contiguous tool_call pairs before the API
                messages = _repair_tool_call_pairs(messages)

                try:
                    # Optional tracer (off in speed mode — saves DB round-trips)
                    tracer, trace_id = None, None
                    if db and state.identity.execution_id and env_bool("AGENT_ENABLE_TRACER", False):
                        try:
                            from plugins.executions.tracer import AgentTracer
                            tracer = AgentTracer(db, int(state.identity.execution_id))
                            trace_id = tracer.start_trace(
                                operation_type="llm_call",
                                operation_name=agent_model,
                                input_data={"turn": turn, "message_count": len(messages), "tool_count": len(tools)},
                            )
                        except Exception as e:
                            print(f"Tracer init failed: {e}")

                    _last_stream_save = {"t": 0.0}
                    _pending_tokens = {"n": 0}
                    # Persist UI stream at most every ~1s so Task Board shows live thinking
                    _STREAM_SAVE_INTERVAL = float(os.getenv("AGENT_STREAM_SAVE_INTERVAL", "1.0"))
                    _live = {"phase": "thinking", "text": "", "tools": []}

                    def _messages_for_ui():
                        """Append ephemeral live status so the Task Board isn't stuck on 'Working…'."""
                        out = list(messages)
                        phase = _live.get("phase") or ""
                        text = (_live.get("text") or "").strip()
                        tools = [t for t in (_live.get("tools") or []) if t]
                        if phase == "thinking":
                            preview = text[-1500:] if len(text) > 1500 else text
                            body = "🤔 Thinking…"
                            if preview:
                                body += f"\n{preview}"
                            out.append({"role": "assistant", "content": body, "live": True})
                        elif phase == "preparing_tools":
                            names = ", ".join(tools) if tools else "tools"
                            out.append({
                                "role": "assistant",
                                "content": f"⚡ Preparing: {names}…",
                                "live": True,
                            })
                        elif phase == "tool":
                            names = ", ".join(tools) if tools else "tool"
                            out.append({
                                "role": "assistant",
                                "content": f"⚡ Executing {names}…",
                                "live": True,
                            })
                        return out

                    def _save_intermediate_state(force: bool = False, persist_status: bool = False):
                        if not state.identity.execution_id:
                            return
                        import time as _time
                        now = _time.monotonic()
                        if not force and (now - _last_stream_save["t"]) < _STREAM_SAVE_INTERVAL:
                            return
                        _last_stream_save["t"] = now
                        # Own session — never commit the worker's shared Session from a thread
                        # (causes "commit() can't be called here; _prepare_impl already in progress").
                        from app.database.database import SessionLocal
                        session = SessionLocal()
                        try:
                            from plugins.executions.models import Execution
                            from app.database.models import User
                            from sqlalchemy.orm.attributes import flag_modified
                            exec_obj = session.query(Execution).filter(
                                Execution.id == int(state.identity.execution_id)
                            ).first()
                            if exec_obj:
                                # Merge documents so a mid-run save never wipes a richer prior list
                                prev_out = exec_obj.output if isinstance(exec_obj.output, dict) else {}
                                prev_docs = (
                                    prev_out.get("documents")
                                    if isinstance(prev_out.get("documents"), list)
                                    else []
                                )
                                new_docs = state.metadata.get("documents") or []

                                def _score(docs):
                                    return sum(
                                        len((d or {}).get("content") or "")
                                        if isinstance(d, dict)
                                        else 0
                                        for d in (docs or [])
                                    )

                                docs = new_docs if _score(new_docs) >= _score(prev_docs) else prev_docs
                                ui_msgs = _messages_for_ui()
                                prev_msgs = (
                                    prev_out.get("messages")
                                    if isinstance(prev_out.get("messages"), list)
                                    else []
                                )
                                # Never shrink the chat transcript mid-run (model trim is separate).
                                if len(prev_msgs) > len(ui_msgs):
                                    prev_solid = [
                                        m for m in prev_msgs if isinstance(m, dict) and not m.get("live")
                                    ]
                                    new_solid = [
                                        m for m in ui_msgs if isinstance(m, dict) and not m.get("live")
                                    ]
                                    if len(prev_solid) > len(new_solid):
                                        live_tail = [
                                            m for m in ui_msgs if isinstance(m, dict) and m.get("live")
                                        ]
                                        ui_msgs = prev_solid + live_tail
                                out = {
                                    "response": {"final_response": response_text},
                                    "messages": ui_msgs,
                                    "documents": docs,
                                    "live_status": {
                                        "phase": _live.get("phase"),
                                        "text": (_live.get("text") or "")[-1500:],
                                        "tools": list(_live.get("tools") or []),
                                    },
                                }
                                exec_obj.output = out
                                flag_modified(exec_obj, "output")
                                # Persist pause statuses immediately so Approve UI unlocks
                                if persist_status and status in (
                                    "WAITING_FOR_REPLY",
                                    "WAITING_FOR_INTEGRATION",
                                    "WAITING_FOR_APPROVAL",
                                ):
                                    exec_obj.status = status
                                    state.execution.status = status
                                    if exec_obj.todo and status in (
                                        "WAITING_FOR_REPLY",
                                        "WAITING_FOR_INTEGRATION",
                                        "WAITING_FOR_APPROVAL",
                                    ):
                                        exec_obj.todo.status = status
                            if _pending_tokens["n"] and state.context.organization_context.get("user_id"):
                                user = session.query(User).filter(
                                    User.id == state.context.organization_context.get("user_id")
                                ).first()
                                if user:
                                    user.total_tokens_used = (user.total_tokens_used or 0) + _pending_tokens["n"]
                                    _pending_tokens["n"] = 0
                            session.commit()
                        except Exception as e:
                            print(f"Failed to commit intermediate state: {e}")
                            try:
                                session.rollback()
                            except Exception:
                                pass
                        finally:
                            try:
                                session.close()
                            except Exception:
                                pass

                    # Show thinking immediately before the LLM call
                    response_text = ""
                    _live["phase"] = "thinking"
                    _live["text"] = ""
                    _live["tools"] = []
                    await asyncio.to_thread(_save_intermediate_state, True)

                    # --- STREAMING LLM CALL ---
                    
                    from openai import RateLimitError
                    
                    max_retries = 2
                    base_delay = 2
                    
                    import json
                    early_by_id: dict = {}
                    started_idx: set = set()

                    def _try_start_read(idx: int) -> None:
                        if idx in started_idx or idx >= len(tool_calls_raw):
                            tc = tool_calls_raw[idx] if idx < len(tool_calls_raw) else None
                            if tc and tc.get("id") and f"idx:{idx}" in early_by_id:
                                early_by_id[tc["id"]] = early_by_id.pop(f"idx:{idx}")
                            return
                        tc = tool_calls_raw[idx]
                        name = tc["function"]["name"]
                        raw_args = tc["function"]["arguments"]
                        tool = tool_map.get(name)
                        if not tool or not raw_args:
                            return
                        try:
                            data = json.loads(raw_args)
                        except Exception:
                            return
                        if not isinstance(data, dict):
                            return
                        from plugins.executions.tool_plan import effect_of as _effect_of
                        if _effect_of(tool, data) != "read":
                            return
                        started_idx.add(idx)
                        key = tc.get("id") or f"idx:{idx}"
                        early_by_id[key] = asyncio.create_task(asyncio.to_thread(tool.execute, **data))
                    
                    # Bound before the retry loop so the code after it never reads an unset name.
                    tool_calls_raw = []
                    finish_reason = None
                    
                    for attempt in range(max_retries + 1):
                        response_text = ""
                        tool_calls_raw = []
                        finish_reason = None
                        for task in early_by_id.values():
                            task.cancel()
                        early_by_id.clear()
                        started_idx.clear()
                        
                        try:
                            async with await client.chat.completions.create(
                                model=agent_model,
                                messages=messages,
                                tools=tools,
                                stream=True,
                                max_tokens=int(os.getenv("AGENT_MAX_OUTPUT_TOKENS", "2200")),
                                stream_options={"include_usage": True}
                            ) as stream:
                                async for chunk in stream:
                                    delta = chunk.choices[0].delta if chunk.choices else None
                                    
                                    if hasattr(chunk, "usage") and chunk.usage:
                                        try:
                                            _pending_tokens["n"] += int(chunk.usage.total_tokens or 0)
                                        except Exception:
                                            pass
                                            
                                    if not delta:
                                        continue
        
                                    finish_reason = chunk.choices[0].finish_reason or finish_reason
        
                                    if delta.content:
                                        response_text += delta.content
                                        _live["phase"] = "thinking"
                                        _live["text"] = response_text
                                        if len(response_text) % 180 < 4:
                                            await asyncio.to_thread(_save_intermediate_state, False)
        
                                    if delta.tool_calls:
                                        for tc_delta in delta.tool_calls:
                                            idx = tc_delta.index
                                            while len(tool_calls_raw) <= idx:
                                                tool_calls_raw.append({"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                                            if tc_delta.id:
                                                tool_calls_raw[idx]["id"] = tc_delta.id
                                            if tc_delta.function:
                                                if tc_delta.function.name:
                                                    tool_calls_raw[idx]["function"]["name"] += tc_delta.function.name
                                                if tc_delta.function.arguments:
                                                    tool_calls_raw[idx]["function"]["arguments"] += tc_delta.function.arguments
                                        names = [
                                            t["function"]["name"]
                                            for t in tool_calls_raw
                                            if t["function"]["name"]
                                        ]
                                        if names:
                                            prev_names = list(_live.get("tools") or [])
                                            _live["phase"] = "preparing_tools"
                                            _live["tools"] = names
                                            # Force UI update when tool name first appears or args grow a lot
                                            args_len = sum(len(t["function"]["arguments"]) for t in tool_calls_raw)
                                            if names != prev_names or args_len % 500 < 20:
                                                await asyncio.to_thread(_save_intermediate_state, True)
                                        for i in range(len(tool_calls_raw)):
                                            _try_start_read(i)
                            break # Success, exit retry loop
                        except RateLimitError as e:
                            if attempt < max_retries:
                                print(f"RateLimitError encountered. Retrying in {base_delay} seconds...")
                                await asyncio.sleep(min(base_delay, 2))
                                base_delay *= 2
                            else:
                                raise e
                        except Exception as stream_err:
                            timed_out = "Timeout" in type(stream_err).__name__ or "ReadTimeout" in str(stream_err)
                            if not timed_out or attempt > 0:
                                raise stream_err
                            print(f"Model stream timed out; retrying once without streaming: {stream_err}")
                            completion = await client.chat.completions.create(
                                model=agent_model,
                                messages=messages,
                                tools=tools,
                                stream=False,
                                max_tokens=int(os.getenv("AGENT_MAX_OUTPUT_TOKENS", "2200")),
                            )
                            msg = completion.choices[0].message
                            response_text = msg.content or ""
                            finish_reason = completion.choices[0].finish_reason
                            if msg.tool_calls:
                                tool_calls_raw = [
                                    {
                                        "id": tc.id,
                                        "type": "function",
                                        "function": {
                                            "name": tc.function.name,
                                            "arguments": tc.function.arguments or "",
                                        },
                                    }
                                    for tc in msg.tool_calls
                                ]
                            break

                    # Reconstruct message_dump from streamed parts
                    import json as _json
                    message_dump = {"role": "assistant", "content": response_text or None}
                    tool_calls = None
                    if tool_calls_raw:
                        tool_calls = [
                            type("TC", (), {
                                "id": tc["id"],
                                "type": "function",
                                "function": type("F", (), {
                                    "name": tc["function"]["name"],
                                    "arguments": tc["function"]["arguments"]
                                })()
                            })()
                            for tc in tool_calls_raw
                        ]
                        message_dump["tool_calls"] = tool_calls_raw

                    messages.append(message_dump)
                    if response_text and not state.metadata.get("plan_note"):
                        state.metadata["plan_note"] = response_text.strip()[:1200]
                    if tool_calls_raw and any(tc["function"]["name"] for tc in tool_calls_raw):
                        _live["phase"] = "preparing_tools"
                        _live["tools"] = [
                            tc["function"]["name"]
                            for tc in tool_calls_raw
                            if tc["function"]["name"]
                        ]
                        _live["text"] = ""
                    else:
                        _live["phase"] = ""
                        _live["text"] = ""
                        _live["tools"] = []
                    await asyncio.to_thread(_save_intermediate_state, True)

                    
                    if not tool_calls:
                        # Plain-text end of turn: treat as done unless clearly asking the user something.
                        if has_called_complete:
                            status = "COMPLETED"
                            break

                        text = (response_text or "").strip()
                        text_l = text.lower()

                        # Digital twin guard: don't let Gmail runs interview the owner instead of using tools
                        lazy_owner_quiz = any(
                            p in text_l
                            for p in (
                                "which file",
                                "which sheet",
                                "which document",
                                "what score",
                                "what comment",
                                "what status",
                                "share the link",
                                "provide the file",
                                "file name or",
                            )
                        )
                        if (
                            trigger == "gmail_push_notification"
                            and lazy_owner_quiz
                            and not used_execute_python
                            and not gmail_twin_nudge_sent
                            and turn < max_turns - 1
                        ):
                            gmail_twin_nudge_sent = True
                            messages.append({
                                "role": "user",
                                "content": (
                                    "[SYSTEM: DIGITAL TWIN CORRECTION]\n"
                                    "Do NOT interview the owner in chat.\n"
                                    "Fingerprint this work type; recall work_criteria memories — "
                                    "reuse only on clear match. Different topic/document → new path.\n"
                                    "If they said handle / take care / proceed / out of N: "
                                    "parse materials, act with matched policy or this thread’s content, "
                                    "use that party's file only, ONE request_approval, then act.\n"
                                    "After learning criteria/policy: save_memory category=work_criteria "
                                    "with fingerprint + rules/scale.\n"
                                    "Obey any Past lessons; after a fix: "
                                    "platform issues → mistake_lesson_global is_global=true; "
                                    "owner prefs → mistake_lesson private."
                                ),
                            })
                            await asyncio.to_thread(_save_intermediate_state, True)
                            continue

                        # An unfinished send is not a question for the owner, it is unfinished work.
                        from plugins.executions.evidence import (
                            send_proven as _proven,
                            send_required as _needs_send,
                            provider_blocked as _blocked,
                        )

                        def _ends(blob: str, keep: int = 800) -> str:
                            # Ids are printed last. Cutting the tail off makes a real send look undone,
                            # and the agent sends a second copy.
                            if len(blob) <= keep * 2:
                                return blob
                            return blob[:keep] + "\n…\n" + blob[-keep:]

                        tool_evidence = "\n".join(
                            _ends(str(m.get("content") or ""))
                            for m in messages
                            if m.get("role") == "tool"
                        )
                        # Full-thread scan for provider blockers (disabled API, missing scopes).
                        # Vendor matching lives in adapter packages via provider_blocked() — not here.
                        thread_blob = "\n".join(
                            str(m.get("content") or "")
                            for m in messages
                            if m.get("role") in ("assistant", "tool", "user")
                        )
                        blocked_reason = (
                            state.metadata.get("provider_blocked_reason")
                            or _blocked(thread_blob + "\n" + (text or ""))
                        )
                        # A file with a title and none of the text in it is not the document.
                        if (
                            state.metadata.get("documents")
                            and _needs_send(objective)
                            and not state.metadata.get("document_body_sent")
                            and not state.metadata.get("empty_file_nudge")
                            and used_execute_python
                            and turn < max_turns
                            and not blocked_reason
                        ):
                            state.metadata["empty_file_nudge"] = True
                            messages.append({
                                "role": "user",
                                "content": (
                                    "[SYSTEM: EMPTY FILE]\n"
                                    "None of the document text has been put into a request yet — whatever you "
                                    "created has a name and nothing inside it.\n"
                                    "Creating a file and filling it can be two different calls. Write "
                                    "document_text into it now, then read the file back and print how much of it "
                                    "is there. Only then is it ready to share."
                                ),
                            })
                            await asyncio.to_thread(_save_intermediate_state, True)
                            continue

                        if _needs_send(objective) and not _proven(tool_evidence):
                            # Blocked product/API → stop with that reason. Never pile on NOT SENT / no-id.
                            if blocked_reason:
                                status = "FAILED"
                                response_text = blocked_reason
                                _append_assistant(messages, response_text)
                                break
                            # Re-scan assistant text alone (complete() may land here without tool errors).
                            blocked_now = _blocked((text or "") + "\n" + thread_blob)
                            if blocked_now:
                                state.metadata["provider_blocked_reason"] = blocked_now
                                status = "FAILED"
                                response_text = blocked_now
                                _append_assistant(messages, response_text)
                                break
                            if not state.metadata.get("send_gap_nudge") and turn < max_turns:
                                state.metadata["send_gap_nudge"] = True
                                has_cap_ok = bool(
                                    re.search(r"CAPABILITY SUCCESS", tool_evidence or "", re.I)
                                )
                                if (
                                    re.search(r"(?i)request_approval before", tool_evidence or "")
                                    and not has_cap_ok
                                ):
                                    nudge_body = (
                                        "[SYSTEM: NOT SENT]\n"
                                        "Writes are locked until approval. "
                                        "Call request_approval with a short plan for the calendar event "
                                        "and confirmation email, then wait. After Approve, retry "
                                        "call_capability — do not claim the message was sent."
                                    )
                                elif re.search(r"DELEGATION ERROR", tool_evidence or "", re.I) and not has_cap_ok:
                                    nudge_body = (
                                        "[SYSTEM: NOT SENT]\n"
                                        "Delegate was refused — writes never started. "
                                        "On THIS worker use call_capability for calendar.events.insert "
                                        "(sendUpdates=all) and gmail.users.messages.send with the real "
                                        "htmlLink from the API. Do not delegate again. Do not invent links."
                                    )
                                elif re.search(
                                    r"(?i)CAPABILITY SUCCESS.*(?:calendar\.events\.insert|htmlLink=)",
                                    tool_evidence or "",
                                ):
                                    nudge_body = (
                                        "[SYSTEM: NOT SENT]\n"
                                        "The calendar event exists and its htmlLink is already in the tool "
                                        "results. Now call_capability gmail.users.messages.send to the address "
                                        "in the objective with that real htmlLink in the body. Do not invent a "
                                        "link. Do not call request_approval again."
                                    )
                                else:
                                    nudge_body = (
                                        "[SYSTEM: NOT SENT]\n"
                                        "Nothing was delivered and the owner cannot do this by hand — you are the owner.\n"
                                        "Use call_capability for the mail/send method with the real file link "
                                        "already in task metadata. Fix bad arguments and retry the capability — "
                                        "do not abandon it for execute_python while a send method exists.\n"
                                        "execute_python only if no mail/send capability is published. "
                                        "If the API is disabled or a scope is missing, name that — do not invent success."
                                    )
                                messages.append({
                                    "role": "user",
                                    "content": nudge_body,
                                })
                                await asyncio.to_thread(_save_intermediate_state, True)
                                continue
                            from plugins.executions.evidence import unfinished_send as _unsent
                            status = "FAILED"
                            response_text = (
                                text
                                or _unsent(objective, tool_evidence)
                                or "The message was not sent. No id came back from the connected provider."
                            )
                            _append_assistant(messages, response_text)
                            break

                        # A stated plan is not a finished task. Make it run what it just described.
                        if (
                            not ran_any_tool
                            and not plan_only_nudge_sent
                            and not _prior_tool_success(messages)
                            and not _is_clarifying_user_turn(messages)
                            and turn < max_turns
                            and _is_plan_not_result(text)
                        ):
                            plan_only_nudge_sent = True
                            messages.append({
                                "role": "user",
                                "content": (
                                    "[SYSTEM: NOT DONE]\n"
                                    "That is a plan, not a result. Nothing has happened in the real world yet.\n"
                                    "Run the first real action now. If a step is blocked, act on the part that is not blocked "
                                    "and say what is left."
                                ),
                            })
                            await asyncio.to_thread(_save_intermediate_state, True)
                            continue

                        asks_user = bool(
                            text
                            and (
                                "?" in text[-120:]
                                or any(
                                    p in text_l
                                    for p in (
                                        "please reply",
                                        "should i",
                                        "do you want",
                                        "confirm whether",
                                        "paste your",
                                        "provide your",
                                    )
                                )
                            )
                        )

                        # Gate: sheet/doc/send still unfinished — do not mark WAIT_REPLY / COMPLETED
                        from plugins.executions.evidence import delivery_gap as _gap_done
                        finish_blob = f"{tool_evidence}\n{text or ''}"
                        still_missing = _gap_done(objective, finish_blob)
                        if (
                            still_missing
                            and turn < max_turns
                            and not state.metadata.get("finish_gap_nudge")
                        ):
                            state.metadata["finish_gap_nudge"] = True
                            messages.append({
                                "role": "user",
                                "content": f"[SYSTEM: NOT DONE]\n{still_missing}",
                            })
                            await asyncio.to_thread(_save_intermediate_state, True)
                            continue
                        if still_missing:
                            status = "FAILED"
                            response_text = still_missing
                            _append_assistant(messages, still_missing)
                            break

                        # Polite closings ("let me know") are not real waits when work is done
                        if asks_user and "let me know" in text_l and "?" not in (text[-120:] or ""):
                            asks_user = False

                        status = "WAITING_FOR_REPLY" if asks_user else "COMPLETED"
                        break
                        
                    # Default status is COMPLETED unless a tool tells us to pause
                    status = "COMPLETED"
                    
                    from plugins.executions.tool_plan import order_calls, effect_of, needs_approval_of

                    def _effect_for(call) -> str:
                        tool = tool_map.get(call.function.name)
                        data = {}
                        try:
                            parsed = _parse_tool_arguments(call.function.arguments, call.function.name)
                            if isinstance(parsed, dict):
                                data = parsed
                        except Exception:
                            pass
                        return effect_of(tool, data) if tool else "write"

                    tool_calls = order_calls(list(tool_calls), _effect_for)
                    deferred_fix_nudges: list[str] = []

                    for tool_call in tool_calls:
                        action = tool_call.function.name
                        ran_any_tool = True
                        if action == "execute_python" or action == "call_capability":
                            used_execute_python = True
                        try:
                            ai_data = _parse_tool_arguments(tool_call.function.arguments, action)
                        except Exception as e:
                            messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": f"[SYSTEM: JSON PARSING ERROR]\n{e}"})
                            continue
                            
                        if action in tool_map:
                            try:
                                tool = tool_map[action]
                                if action == "write_document":
                                    existing = state.metadata.get("documents") or []
                                    ai_data = _fill_write_document(ai_data, response_text, existing, objective)
                                    if (not ai_data.get("title") or not ai_data.get("content")) and existing:
                                        saved = existing[-1] or {}
                                        messages.append({
                                            "role": "tool",
                                            "tool_call_id": tool_call.id,
                                            "content": (
                                                "[SYSTEM: DOCUMENT SAVED]\n"
                                                f"Title: {saved.get('title') or 'Document'}\n"
                                                "Already saved in this task. Do not call write_document again. "
                                                "If the ask was to send it, use the connected file provider and the connected mail provider. "
                                                "Store, share, then send the link. Complete only after the API returns an id."
                                            ),
                                        })
                                        continue
                                if action == "request_approval" and state.metadata.get("has_approved_plan"):
                                    messages.append({
                                        "role": "tool",
                                        "tool_call_id": tool_call.id,
                                        "content": (
                                            "[SYSTEM: ALREADY APPROVED]\n"
                                            "The owner already approved this run. Do not pause again. "
                                            "Continue with call_capability for the planned writes now."
                                        ),
                                    })
                                    deferred_fix_nudges.append(
                                        "Owner already approved. Call call_capability for the next write "
                                        "(e.g. drive.files.list then docs.documents.batchUpdate). "
                                        "Do not call request_approval again."
                                    )
                                    continue
                                if needs_approval_of(tool, ai_data) and not state.metadata.get("has_approved_plan"):
                                    messages.append({
                                        "role": "tool",
                                        "tool_call_id": tool_call.id,
                                        "content": (
                                            "[SYSTEM ERROR: Use request_approval before this write or send "
                                            f"('{action}').]"
                                        ),
                                    })
                                    deferred_fix_nudges.append(
                                        "Call request_approval once with a short concrete plan for the "
                                        "write/send steps (what you will create, who you will invite/email, "
                                        "what link you will include). Then stop and wait for the owner. "
                                        "Do not call call_capability or complete until approved."
                                    )
                                    continue
                                if enable_write_judge and effect_of(tool, ai_data) == "write":
                                    has_approved = state.metadata.get("has_approved_plan", False)
                                    last_plan = state.metadata.get("last_approved_plan", "None")
                                    if not has_approved:
                                        judge_prompt = (
                                            f"Tool '{action}' args={ai_data}. "
                                            "Reply READ or WRITE only."
                                        )
                                    else:
                                        judge_prompt = (
                                            f"Approved plan:\n{last_plan}\n\n"
                                            f"Tool '{action}' args={ai_data}\n"
                                            "AUTHORIZED or UNAUTHORIZED only."
                                        )
                                    try:
                                        judge_res = await client.chat.completions.create(
                                            model=os.getenv("OPENAI_TRIAGE_MODEL", "gpt-4o-mini"),
                                            messages=[{"role": "user", "content": judge_prompt}],
                                            temperature=0.0,
                                            max_tokens=5,
                                        )
                                        classification = (judge_res.choices[0].message.content or "").strip().upper()
                                        if not has_approved and "WRITE" in classification:
                                            messages.append({
                                                "role": "tool", 
                                                "tool_call_id": tool_call.id, 
                                                "content": (
                                                    "[SYSTEM ERROR: Use request_approval before write actions "
                                                    f"like '{action}'.]"
                                                ),
                                            })
                                            deferred_fix_nudges.append(
                                                "Call request_approval once with a short concrete plan for the "
                                                "write/send steps, then stop and wait for the owner."
                                            )
                                            continue
                                        if has_approved and "UNAUTHORIZED" in classification:
                                            messages.append({
                                                "role": "tool", 
                                                "tool_call_id": tool_call.id, 
                                                "content": (
                                                    f"[SYSTEM ERROR: '{action}' is outside the approved plan. "
                                                    "Use request_approval again.]"
                                                ),
                                            })
                                            state.metadata["has_approved_plan"] = False
                                            deferred_fix_nudges.append(
                                                "That write is outside the approved plan. "
                                                "Call request_approval again with an updated plan, then wait."
                                            )
                                            continue
                                    except Exception as e:
                                        print(f"LLM Judge failed: {e}")
                                        
                                # Start tool trace
                                tool_tracer_id = None
                                if tracer:
                                    tool_tracer_id = tracer.start_trace(
                                        operation_type="tool_execution",
                                        operation_name=action,
                                        input_data={"tool": action}
                                    )
                                
                                # --- LIVE UI: phase only — do not insert assistant rows into messages
                                # (that would sit between parallel tool replies and break OpenAI pairing).
                                _live["phase"] = "tool"
                                live_label = action
                                if action == "call_capability" and isinstance(ai_data, dict):
                                    detail = (
                                        str(ai_data.get("method") or "").strip()
                                        or str(ai_data.get("goal") or "").strip()[:60]
                                    )
                                    if detail:
                                        live_label = f"{action}:{detail}"
                                _live["tools"] = [live_label]
                                _live["text"] = ""
                                await asyncio.to_thread(_save_intermediate_state, True)
                                
                                early = early_by_id.pop(tool_call.id, None)
                                if early is None:
                                    result = await asyncio.to_thread(tool.execute, **ai_data)
                                else:
                                    result = await early

                                _live["phase"] = "thinking"
                                _live["tools"] = []
                                _live["text"] = ""
                                
                                if action == "request_approval" and isinstance(result, str) and "[SYSTEM: WAITING FOR USER APPROVAL]" in result:
                                    state.metadata["last_approved_plan"] = result.replace("[SYSTEM: WAITING FOR USER APPROVAL]", "").strip()
                                    
                                # End tool trace
                                if tracer and tool_tracer_id:
                                    tracer.end_trace(tool_tracer_id, output_data={"result": result})
                                    
                                # Capture documents BEFORE truncating tool output for the chat log
                                result_full = str(result)
                                if "[SYSTEM: DOCUMENT SAVED]" in result_full:
                                    try:
                                        import json
                                        doc_json = result_full.split("[SYSTEM: DOCUMENT SAVED]\n", 1)[1].strip()
                                        doc = json.loads(doc_json)
                                        if "documents" not in state.metadata:
                                            state.metadata["documents"] = []
                                        state.metadata["documents"].append(doc)
                                        # Keep chat light — full body lives in output.documents / DocumentViewer
                                        result_str = (
                                            "[SYSTEM: DOCUMENT SAVED]\n"
                                            f"Title: {doc.get('title', 'Untitled')}\n"
                                            f"Type: {doc.get('content_type', 'markdown')}\n"
                                            f"Chars: {len(doc.get('content') or '')}\n"
                                            "The full body is kept for you as document_text. "
                                            "Pass media={'content': 'document_text', 'convert_from': 'markdown'} "
                                            "to call_capability, or the document_text variable in execute_python. "
                                            "Do not retype or shorten the text."
                                        )
                                    except Exception as e:
                                        print(f"Failed to parse document: {e}")
                                        result_str = result_full
                                else:
                                    result_str = result_full
                                if len(result_str) > 10000:
                                    result_str = result_str[:10000] + (
                                        f"\n...[TRUNCATED. Output too long ({len(result_full)} chars).]"
                                    )
                                if action == "execute_python" and "[SYSTEM: PYTHON EXECUTION SUCCESS]" in result_str:
                                    snippet = str(ai_data.get("code") or "").strip()
                                    if snippet:
                                        state.metadata.setdefault("python_recipes", []).append(snippet[:4000])
                                messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": result_str})
                                # Persist docs into execution.output immediately so the viewer can open mid-run
                                await asyncio.to_thread(_save_intermediate_state, True)

                                # Provider product not authorised (e.g. Slides API disabled) —
                                # stop now with that reason. Do not FIX THIS / NOT SENT / more tools.
                                from plugins.executions.evidence import provider_blocked as _blocked_now
                                import re as _re_block

                                block = state.metadata.get("provider_blocked_reason") or _blocked_now(
                                    result_str
                                )
                                if not block and _re_block.search(
                                    r"(?i)contact your admin|not authorised on this connection",
                                    result_str or "",
                                ):
                                    block = (
                                        "This feature is not authorised on this connection. "
                                        "Contact your admin to enable the API and grant the required scopes, then retry."
                                    )
                                if block:
                                    state.metadata["provider_blocked_reason"] = block
                                    status = "FAILED"
                                    response_text = block
                                    state.execution.status = status
                                    idx = tool_calls.index(tool_call)
                                    for remaining_tc in tool_calls[idx + 1 :]:
                                        messages.append(
                                            {
                                                "role": "tool",
                                                "tool_call_id": remaining_tc.id,
                                                "content": (
                                                    "[SYSTEM: SKIPPED — this product is not "
                                                    "authorised. Contact your admin.]"
                                                ),
                                            }
                                        )
                                    _append_assistant(messages, response_text)
                                    state.io.final_output = {
                                        "messages": messages,
                                        "response": {"final_response": response_text},
                                        "documents": state.metadata.get("documents", []),
                                    }
                                    await asyncio.to_thread(_save_intermediate_state, True, True)
                                    return state
                                
                                # Do not accept a weak finish — reviewer must pass before COMPLETED
                                if "[SYSTEM: COMPLETION SUCCESS]" in result_str:
                                    proposed = (ai_data.get("message") or response_text or "").strip()
                                    docs = state.metadata.get("documents") or []
                                    if _thin_answer(proposed) and docs:
                                        proposed = _close_from_document(docs[-1]) or proposed
                                    evidence_bits = []
                                    for past in messages[-12:]:
                                        if past.get("role") == "tool" and past is not messages[-1]:
                                            evidence_bits.append(str(past.get("content") or "")[:800])
                                    for doc in docs[-2:]:
                                        evidence_bits.append(str((doc or {}).get("content") or "")[:4000])
                                    from plugins.executions.evidence import delivery_gap as _gap
                                    missing_send = _gap(objective, "\n".join(evidence_bits))
                                    attempts = int(state.metadata.get("result_review_attempts") or 0)
                                    if missing_send:
                                        ok, issues = False, missing_send
                                    else:
                                        try:
                                            from plugins.executions.review import review_final
                                            ok, issues = review_final(objective, proposed, "\n".join(evidence_bits))
                                        except Exception as re_err:
                                            print(f"Warning: result review skipped: {re_err}")
                                            ok, issues = True, ""
                                    if not ok and attempts < 1:
                                        state.metadata["result_review_attempts"] = attempts + 1
                                        result_str = (
                                            "[SYSTEM: RESULT REJECTED]\n"
                                            "The final answer is not good enough. Fix it, then call complete again.\n"
                                            f"Issues: {issues}"
                                        )
                                        messages[-1]["content"] = result_str
                                        has_called_complete = False
                                        status = "EXECUTING"
                                    elif ok:
                                        has_called_complete = True
                                        status = "COMPLETED"
                                        response_text = proposed or "Task completed."
                                        state.metadata["result_checked"] = True
                                        if not ok and issues:
                                            response_text = f"{response_text}\n\nNote: {issues}"
                                        # Keep the system token for the loop, but show the real answer in chat.
                                        messages[-1]["content"] = "[SYSTEM: COMPLETION SUCCESS]"
                                        if response_text and response_text != "Task completed.":
                                            _append_assistant(messages, response_text)
                                        try:
                                            _close_todo_checklist(db, state.identity.execution_id)
                                        except Exception as _cl_err:
                                            print(f"Warning: checklist close skipped: {_cl_err}")
                                        try:
                                            from plugins.skills.service import save_skill

                                            sequence = state.metadata.get("capability_sequence") or []
                                            recipe = (
                                                json.dumps(sequence)
                                                if sequence
                                                else (state.metadata.get("python_recipes") or [""])[-1]
                                            )
                                            provider = sequence[0]["provider"] if sequence else None
                                            if recipe:
                                                save_skill(
                                                    db,
                                                    organization_id=org_id,
                                                    task_summary=objective[:240],
                                                    successful_code=recipe,
                                                    provider=provider,
                                                    sdk_used="spec" if sequence else "execute_python",
                                                )
                                        except Exception as sk_err:
                                            print(f"Warning: skill save skipped: {sk_err}")
                                    else:
                                        has_called_complete = False
                                        status = "FAILED"
                                        response_text = issues or "The task did not finish. The last tool result was not a success."
                                        _append_assistant(messages, response_text)

                                # First failure: fix the one thing. Second: change approach. Third: stop.
                                # Defer FIX THIS until after all tool_calls in this turn — inserting a user
                                # message between parallel tool replies causes OpenAI 400 unpaired tool_call_id.
                                is_tool_error = (
                                    ("[SYSTEM:" in result_str and "ERROR" in result_str)
                                    or result_str.startswith("[SYSTEM ERROR:")
                                )
                                if is_tool_error:
                                    from plugins.executions.evidence import correction_for
                                    streak = int(state.metadata.get("tool_error_streak") or 0)
                                    nudge = correction_for(result_str, objective, attempt=streak)
                                    if nudge:
                                        prior = state.metadata.get("last_tool_error") or ""
                                        if prior == nudge and streak >= 2:
                                            status = "FAILED"
                                            response_text = nudge
                                            _append_assistant(messages, nudge)
                                        else:
                                            state.metadata["tool_error_streak"] = streak + 1
                                            state.metadata["last_tool_error"] = nudge
                                            # A run that is stuck gets the model that can reason its way out.
                                            if streak >= 1:
                                                agent_model = capable_model()
                                            deferred_fix_nudges.append(nudge)
                                else:
                                    state.metadata["tool_error_streak"] = 0

                                # Auto-learn from tool failures (global platform vs private owner)
                                if db and org_id and user_id:
                                    try:
                                        from plugins.executions.lessons import maybe_save_tool_failure_lesson
                                        maybe_save_tool_failure_lesson(
                                            db,
                                            organization_id=org_id,
                                            user_id=user_id,
                                            tool_name=action,
                                            result=result_str,
                                            objective=objective,
                                        )
                                    except Exception as le:
                                        print(f"Warning: tool failure lesson skipped: {le}")
                                
                                # Handle special statuses
                                if "[SYSTEM: WAITING FOR USER APPROVAL]" in result_str:
                                    status = "WAITING_FOR_APPROVAL"
                                    response_text = ai_data.get("draft_content", "Please review.")
                                    state.metadata["last_approved_plan"] = response_text
                                    state.metadata["has_approved_plan"] = False
                                elif "[SYSTEM: HALT_FOR_AUTH]" in result_str:
                                    status = "WAITING_FOR_REPLY"
                                    err_msg = result
                                    provider = "the app"
                                    try: provider = err_msg.split("'")[1]
                                    except: pass
                                    
                                    if "🚨 INTEGRATION MISSING 🚨" in err_msg:
                                        # Nango Supported App - Trigger the Connect UI
                                        status = "WAITING_FOR_INTEGRATION"
                                        state.execution.status = status
                                        messages[-1]["content"] = f"[SYSTEM: WAITING FOR INTEGRATION {provider}]"
                                        
                                        idx = tool_calls.index(tool_call)
                                        for remaining_tc in tool_calls[idx+1:]:
                                            messages.append({"role": "tool", "tool_call_id": remaining_tc.id, "content": "[SYSTEM: EXECUTION HALTED DUE TO PREVIOUS TOOL REQUIRING AUTHENTICATION]"})
                                            
                                        state.io.final_output = {
                                            "integration_required": True,
                                            "provider": provider,
                                            "messages": messages,
                                            "documents": state.metadata.get("documents", []),
                                        }
                                        return state
                                    else:
                                        # No connected integration — do not ask for a vendor API key.
                                        from plugins.executions.workspace_scope import load_capabilities
                                        caps = load_capabilities(user_id, db)
                                        status = "COMPLETED"
                                        has_called_complete = True
                                        state.execution.status = status
                                        response_text = caps.skip_message()
                                        messages[-1]["content"] = f"[SYSTEM: SKIPPED OUT OF WORKSPACE]\n{response_text}"
                                        _append_assistant(messages, response_text)
                                        
                                        idx = tool_calls.index(tool_call)
                                        for remaining_tc in tool_calls[idx+1:]:
                                            messages.append({"role": "tool", "tool_call_id": remaining_tc.id, "content": "[SYSTEM: SKIPPED — workspace cannot use this provider]"})
                                            
                                        state.io.final_output = {
                                            "messages": messages,
                                            "response": {"final_response": response_text},
                                            "documents": state.metadata.get("documents", []),
                                        }
                                        return state
                                    
                                elif "[SYSTEM: WAITING FOR INTEGRATION" in result_str:
                                    provider = ai_data.get("provider", "unknown")
                                    status = "WAITING_FOR_INTEGRATION"
                                    state.execution.status = status
                                    
                                    idx = tool_calls.index(tool_call)
                                    for remaining_tc in tool_calls[idx+1:]:
                                        messages.append({"role": "tool", "tool_call_id": remaining_tc.id, "content": "[SYSTEM: EXECUTION HALTED DUE TO PREVIOUS TOOL REQUIRING AUTHENTICATION]"})
                                        
                                    state.io.final_output = {
                                        "integration_required": True,
                                        "provider": provider,
                                        "messages": messages,
                                        "documents": state.metadata.get("documents", []),
                                    }
                                    return state

                            except Exception as e:
                                err_content = f"[SYSTEM: TOOL EXECUTION ERROR]\n{e}"
                                messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": err_content})
                                if db and org_id and user_id:
                                    try:
                                        from plugins.executions.lessons import maybe_save_tool_failure_lesson
                                        maybe_save_tool_failure_lesson(
                                            db,
                                            organization_id=org_id,
                                            user_id=user_id,
                                            tool_name=action,
                                            result=err_content,
                                            objective=objective,
                                        )
                                    except Exception as le:
                                        print(f"Warning: tool exception lesson skipped: {le}")
                        else:
                            messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": f"[SYSTEM: UNKNOWN TOOL]\nThe tool {action} does not exist."})

                    # After every tool_call in this turn has a reply, apply deferred FIX THIS nudges
                    if deferred_fix_nudges and status not in (
                        "WAITING_FOR_REPLY",
                        "WAITING_FOR_INTEGRATION",
                        "WAITING_FOR_APPROVAL",
                        "FAILED",
                    ):
                        # Default status before tools is COMPLETED — keep the loop open so the
                        # model can actually follow the correction (e.g. call request_approval).
                        if not has_called_complete:
                            status = "EXECUTING"
                        messages.append({
                            "role": "user",
                            "content": f"[SYSTEM: FIX THIS]\n{deferred_fix_nudges[-1]}",
                        })

                    # A successful tool batch is not the end — e.g. calendar insert still needs
                    # the confirmation mail. Only pause/fail/complete() should stop the loop.
                    if (
                        status == "COMPLETED"
                        and not has_called_complete
                        and ran_any_tool
                    ):
                        status = "EXECUTING"
                            
                    if status in [
                        "WAITING_FOR_REPLY",
                        "WAITING_FOR_INTEGRATION",
                        "WAITING_FOR_APPROVAL",
                        "FAILED",
                        "COMPLETED",
                    ]:
                        _live["phase"] = ""
                        _live["text"] = ""
                        _live["tools"] = []
                        await asyncio.to_thread(_save_intermediate_state, True, True)
                        break

                    if has_called_complete:
                        status = "COMPLETED"
                        _live["phase"] = ""
                        _live["text"] = ""
                        _live["tools"] = []
                        await asyncio.to_thread(_save_intermediate_state, True, True)
                        break
                        
                    await asyncio.to_thread(_save_intermediate_state)
                    continue
                    
                except Exception as inner_e:
                    print(f"Error inside execution loop: {inner_e}")
                    raise inner_e
                
            # Max turns: keep COMPLETED when we already have an answer; don't force WAIT_REPLY
            if turn >= max_turns and not has_called_complete:
                if status not in ("WAITING_FOR_INTEGRATION", "WAITING_FOR_APPROVAL", "FAILED", "WAITING_FOR_REPLY"):
                    text = (response_text or "").strip()
                    asks_user = bool(text and "?" in text[-120:])
                    status = "WAITING_FOR_REPLY" if asks_user else "COMPLETED"
                
            # A send that never returned an id is not done, even if the model stopped talking.
            # Also re-check sheet/doc hollow work for WAITING_FOR_REPLY (polite close ≠ done).
            if status in ("COMPLETED", "WAITING_FOR_REPLY"):
                from plugins.executions.evidence import delivery_gap, send_required
                blob = "\n".join(
                    str(m.get("content") or "")
                    for m in messages
                    if m.get("role") in ("tool", "assistant")
                )
                missing = delivery_gap(objective, blob)
                if (
                    not missing
                    and state.metadata.get("documents")
                    and used_execute_python
                    and send_required(objective)
                    and not state.metadata.get("document_body_sent")
                ):
                    missing = (
                        "The file that was shared is empty. The document text was never written into it — "
                        "only a title was created. Put document_text into the file, read it back, then share."
                    )
                if state.metadata.get("sheet_rows_pending") and not missing:
                    missing = (
                        "A spreadsheet was created but no rows were written. "
                        "Call sheets.spreadsheets.values.append with the real spreadsheetId first."
                    )
                if missing:
                    status = "FAILED"
                    response_text = missing
                    _append_assistant(messages, missing)
                elif status == "WAITING_FOR_REPLY":
                    # Soft closing questions after successful delivery → COMPLETED
                    text = (response_text or "").strip()
                    hard_ask = bool(text and "?" in text[-120:] and any(
                        p in text.lower()
                        for p in ("please reply", "should i", "do you want", "confirm whether", "provide your")
                    ))
                    if not hard_ask:
                        status = "COMPLETED"

            # Silent DONE after a successful write (no complete() / empty model text) still needs a human closing.
            if status == "COMPLETED" and not (response_text or "").strip():
                response_text = _synthesize_closing(messages) or "Task completed."
                _append_assistant(messages, response_text)
            if status == "COMPLETED":
                try:
                    _close_todo_checklist(db, state.identity.execution_id)
                except Exception as _cl_err:
                    print(f"Warning: checklist close skipped: {_cl_err}")

            # Update state with final output
            state.execution.status = status
            
            # --- ZERO-LATENCY ASYNC SUMMARIZATION ---
            # Compress old messages in the background before saving state
            if len(messages) > 15:
                try:
                    # Ensure we cut at a 'user' message to avoid splitting assistant tool_calls and tool results
                    cut_index = len(messages) - 10
                    while cut_index < len(messages) and messages[cut_index].get("role") != "user":
                        cut_index += 1
                        
                    # Fallback if no user message found in the last 10
                    if cut_index >= len(messages) - 2:
                        cut_index = len(messages) - 10
                        
                    old_messages = messages[1:cut_index]
                    recent_messages = messages[cut_index:]
                    existing_summary = state.metadata.get("chat_summary", "")
                    
                    summarize_prompt = "Summarize the following old chat messages into a tight, dense 2-3 sentence summary of the conversation history. Maintain core facts and decisions."
                    if existing_summary:
                        summarize_prompt += f"\nHere is the existing summary of even older messages to merge with: {existing_summary}"
                    
                    messages_text = ""
                    for m in old_messages:
                        role = m.get("role", "system").upper()
                        # Do not include massive tool outputs or system prompts in the compression text to save tokens
                        content = m.get("content") or ""
                        if not isinstance(content, str):
                            content = ""
                        if len(content) > 1000:
                            content = content[:1000] + "...[TRUNCATED]"
                        messages_text += f"{role}: {content}\n"
                        
                    summarize_prompt += f"\n\nNew messages to compress:\n{messages_text}"
                    
                    summary_res = await client.chat.completions.create(
                        model=os.getenv("OPENAI_TRIAGE_MODEL", "gpt-4o-mini"),
                        messages=[{"role": "user", "content": summarize_prompt}],
                        max_tokens=250
                    )
                    new_summary = summary_res.choices[0].message.content
                    state.metadata["chat_summary"] = new_summary
                    
                    # Rebuild the messages array
                    messages = [messages[0]] + [{"role": "system", "content": f"[SYSTEM: CHAT HISTORY SUMMARY]\n{new_summary}"}] + recent_messages
                    state.metadata["messages"] = messages
                except Exception as e:
                    print(f"Failed to compress chat history: {e}")
            else:
                state.metadata["messages"] = messages

            messages = _clean_stored_messages(messages)
            state.metadata["messages"] = messages
                
            # Always publish a complete final_output (never drop documents from mid-run saves)
            docs = state.metadata.get("documents") or []
            existing_fo = getattr(state.io, "final_output", None)
            if isinstance(existing_fo, dict):
                fo = dict(existing_fo)
                fo.setdefault("messages", messages)
                fo.setdefault("response", {"final_response": response_text})
                if docs:
                    fo["documents"] = docs
                elif not fo.get("documents"):
                    fo["documents"] = []
                if state.metadata.get("result_checked"):
                    fo["result_checked"] = True
                state.io.final_output = fo
            else:
                state.io.final_output = {
                    "response": {"final_response": response_text},
                    "messages": messages,
                    "documents": docs,
                    "result_checked": bool(state.metadata.get("result_checked")),
                }
        except Exception as e:
            import traceback
            traceback.print_exc()
            state.execution.status = "FAILED"
            state.errors.error_message = str(e)
        return state
