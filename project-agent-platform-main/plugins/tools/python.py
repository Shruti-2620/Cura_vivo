from plugins.tools.base import BaseTool
from typing import Any, Dict
import io
import json
import os
import re
import threading
import logging

logger = logging.getLogger("tools.python")

# Shared warm sandbox — avoids 10-15s Docker cold start on first tool call.
_warm_containers: Dict[str, Any] = {}
_pool_lock = threading.Lock()
_GLOBAL_KEY = "__global_warm__"
_SANDBOX_IMAGE = "agent-sandbox:v2"
_SANDBOX_LABEL = "project-agent.sandbox"
_SANDBOX_ROLE = "project-agent.sandbox.role"
_SANDBOX_EXEC = "project-agent.execution_id"
# Cap in-flight per-execution sandboxes so a busy board cannot flood Docker.
_MAX_EXEC_SANDBOXES = int(os.environ.get("SANDBOX_MAX_EXEC_CONTAINERS", "4"))
_image_ready = False


def _sandbox_richtext() -> str:
    """The shared markdown converter, so the sandbox and the capability tools agree."""
    try:
        from plugins.capabilities.richtext import sandbox_source

        return "\n" + sandbox_source() + "\n"
    except Exception as e:
        logger.warning("Could not embed the markdown converter: %s", e)
        return "\n"


def _ensure_image(client):
    global _image_ready
    if _image_ready:
        try:
            client.images.get(_SANDBOX_IMAGE)
            return
        except Exception:
            _image_ready = False
    try:
        client.images.get(_SANDBOX_IMAGE)
        _image_ready = True
        return
    except Exception:
        dockerfile_content = """
FROM python:3.11-slim
RUN pip install --no-cache-dir httpx google-api-python-client slack_sdk notion-client PyMuPDF python-docx
"""
        f = io.BytesIO(dockerfile_content.encode("utf-8"))
        client.images.build(fileobj=f, tag=_SANDBOX_IMAGE, rm=True)
        _image_ready = True


def _kill_container(client, cid: str) -> None:
    try:
        c = client.containers.get(cid)
        try:
            c.kill()
        except Exception:
            pass
        try:
            c.remove(force=True)
        except Exception:
            pass
    except Exception:
        pass


def _spawn_container(client, env_vars: dict | None = None, *, role: str = "execution", execution_id: str = ""):
    labels = {
        _SANDBOX_LABEL: "1",
        _SANDBOX_ROLE: role,
    }
    if execution_id:
        labels[_SANDBOX_EXEC] = str(execution_id)
    return client.containers.run(
        _SANDBOX_IMAGE,
        command=["sleep", "7200"],
        environment=env_vars or {},
        detach=True,
        network_mode="bridge",
        mem_limit="256m",
        cpu_period=100000,
        cpu_quota=80000,
        labels=labels,
        # Drop when the sleep exits so a forgotten box cannot linger forever.
        auto_remove=True,
    )


def reap_orphan_sandboxes(*, keep_ids: set[str] | None = None) -> int:
    """Remove agent-sandbox containers this process is not tracking (restart leftovers)."""
    keep = set(keep_ids or ())
    removed = 0
    try:
        import docker
        client = docker.from_env()
    except Exception as e:
        logger.warning("Sandbox reap skipped (no docker): %s", e)
        return 0

    try:
        labeled = client.containers.list(
            all=True,
            filters={"label": f"{_SANDBOX_LABEL}=1"},
        )
    except Exception:
        labeled = []

    # Also catch pre-label orphans from older builds.
    try:
        by_image = client.containers.list(all=True, filters={"ancestor": _SANDBOX_IMAGE})
    except Exception:
        by_image = []

    seen = set()
    for c in list(labeled) + list(by_image):
        if c.id in seen:
            continue
        seen.add(c.id)
        if c.id in keep:
            continue
        try:
            c.kill()
        except Exception:
            pass
        try:
            c.remove(force=True)
        except Exception:
            pass
        removed += 1

    if removed:
        logger.info("Reaped %s orphan sandbox container(s)", removed)
    return removed


def cleanup_sandbox_for_execution(execution_id: str | int | None) -> None:
    """Public hook: drop the warm box for a finished / paused execution."""
    if execution_id is None:
        return
    _cleanup_container(str(execution_id))


def _evict_excess_exec_sandboxes(client) -> None:
    """If too many per-execution boxes are open, kill the oldest tracked ones."""
    exec_items = [
        (k, v) for k, v in _warm_containers.items() if k != _GLOBAL_KEY
    ]
    overflow = len(exec_items) - _MAX_EXEC_SANDBOXES
    if overflow <= 0:
        return
    # Dict insertion order ≈ oldest first.
    for key, cid in exec_items[:overflow]:
        _warm_containers.pop(key, None)
        _kill_container(client, cid)
        logger.info("Evicted excess sandbox %s (exec %s)", cid[:12], key)


def _refill_warm_pool_async(client):
    """Background: keep a global warm container after one is claimed."""
    def _work():
        try:
            _ensure_image(client)
            with _pool_lock:
                existing = _warm_containers.get(_GLOBAL_KEY)
                if existing:
                    try:
                        c = client.containers.get(existing)
                        if c.status == "running":
                            return
                    except Exception:
                        _warm_containers.pop(_GLOBAL_KEY, None)
                c = _spawn_container(client, {}, role="warm", execution_id="")
                _warm_containers[_GLOBAL_KEY] = c.id
                logger.info("Refilled warm sandbox pool %s", c.id[:12])
        except Exception as e:
            logger.warning("Sandbox warm refill failed: %s", e)

    threading.Thread(target=_work, daemon=True, name="sandbox-refill").start()


def _get_warm_container(client, execution_id: str, env_vars: dict):
    claimed_global = False
    with _pool_lock:
        cid = _warm_containers.get(execution_id)
        if cid:
            try:
                c = client.containers.get(cid)
                if c.status == "running":
                    return c
            except Exception:
                _warm_containers.pop(execution_id, None)

        global_cid = _warm_containers.get(_GLOBAL_KEY)
        if global_cid and execution_id != _GLOBAL_KEY:
            try:
                c = client.containers.get(global_cid)
                if c.status == "running":
                    _warm_containers[execution_id] = global_cid
                    _warm_containers.pop(_GLOBAL_KEY, None)
                    try:
                        c.reload()
                    except Exception:
                        pass
                    claimed_global = True
                    container = c
                else:
                    container = None
            except Exception:
                container = None
        else:
            container = None

        if container is None:
            _ensure_image(client)
            _evict_excess_exec_sandboxes(client)
            container = _spawn_container(
                client, env_vars, role="execution", execution_id=execution_id
            )
            _warm_containers[execution_id] = container.id

    if claimed_global:
        _refill_warm_pool_async(client)
    return container


def prewarm_sandbox():
    """Startup hook: first user tool call should not pay Docker cold-start."""
    try:
        import docker
        client = docker.from_env()
        _ensure_image(client)
        # Backend restarts used to leave dozens of sleep-7200 orphans.
        reap_orphan_sandboxes(keep_ids=set())
        with _pool_lock:
            _warm_containers.clear()
            c = _spawn_container(client, {}, role="warm", execution_id="")
            _warm_containers[_GLOBAL_KEY] = c.id
            logger.info("Pre-warmed Python sandbox container %s", c.id[:12])
    except Exception as e:
        logger.warning("Sandbox prewarm skipped: %s", e)


def _cleanup_container(execution_id: str):
    with _pool_lock:
        cid = _warm_containers.pop(str(execution_id), None)
        warm_cid = _warm_containers.get(_GLOBAL_KEY)
    if cid and cid != warm_cid:
        try:
            import docker as _docker
            _kill_container(_docker.from_env(), cid)
            logger.info("Cleaned sandbox for execution %s (%s)", execution_id, cid[:12])
        except Exception:
            pass
    try:
        import docker as _docker
        client = _docker.from_env()
        for c in client.containers.list(
            all=True,
            filters={"label": f"{_SANDBOX_EXEC}={execution_id}"},
        ):
            if warm_cid and c.id == warm_cid:
                continue
            _kill_container(client, c.id)
    except Exception:
        pass


class ExecutePythonTool(BaseTool):
    def __init__(self, db=None, user_id=None, execution_id=None, state=None):
        self.db = db
        self.user_id = user_id
        self.execution_id = execution_id
        self.state = state
        
    @property
    def name(self) -> str:
        return "execute_python"

    @property
    def needs_approval(self) -> bool:
        return True
        
    @property
    def description(self) -> str:
        return (
            "Run Python against a connected provider. "
            "get_secret(provider) returns that provider's access token STRING — use it as "
            "Authorization: Bearer …. Prefer call_capability when the provider has a capability spec. "
            "Use only providers in the Connected list. "
            "If you do not know that provider's API, search first, then call it. "
            "Values you assign (ids, links, tokens, text) carry over to your next call in this task; "
            "imports, functions, and clients do not — recreate those. "
            "document_text holds any document this task already wrote — upload that variable "
            "instead of retyping or summarising it; md_to_html(document_text) is there for stores "
            "that render rich text instead of showing raw # and * marks. "
            "Storing it where a person reads it: markdown shows # and * literally, so send a type "
            "the provider converts — md_to_html(document_text) is available for that. "
            "Print the id or link the API returns. Do not claim success without that."
        )
        
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string", 
                    "description": (
                        "Complete script for the connected provider. "
                        "get_secret(provider) is that provider's token. "
                        "Look up the API if you do not know it. Print ids and links. "
                        "Plain values assigned here are still set on your next call in this task; "
                        "re-do imports and re-create clients every time. "
                        "document_text / documents[-1]['content'] already hold this task's document — "
                        "pass the variable, never a pasted copy. md_to_html() converts it when the "
                        "destination renders rich text."
                    ),
                }
            },
            "required": ["code"],
        }
        
    def _documents_from_run(self) -> list:
        """Prefer the live run state; fall back to what was persisted for this execution."""
        meta = getattr(getattr(self, "state", None), "metadata", None)
        if isinstance(meta, dict) and meta.get("documents"):
            return meta["documents"]
        if not (self.db and self.execution_id):
            return []
        from plugins.executions.models import Execution

        row = self.db.query(Execution).filter(Execution.id == int(self.execution_id)).first()
        output = row.output if row and isinstance(row.output, dict) else {}
        return output.get("documents") or []

    def _saved_documents(self) -> list:
        """Documents this task already produced, so a script never has to retype one."""
        try:
            docs = self._documents_from_run()
            if not isinstance(docs, list):
                return []
            return [
                {
                    "title": str((d or {}).get("title") or "Document"),
                    "content": str((d or {}).get("content") or ""),
                    "content_type": str((d or {}).get("content_type") or "markdown"),
                }
                for d in docs
                if isinstance(d, dict) and (d.get("content") or "").strip()
            ]
        except Exception as e:
            logger.warning("Could not load saved documents for sandbox: %s", e)
            return []

    @staticmethod
    def _fake_link(code: str) -> str:
        try:
            from plugins.executions.evidence import fake_link_in
        except Exception:
            return ""
        return fake_link_in(code)

    def _note_document_handled(self, code: str, documents: list) -> None:
        """Remember whether the document body ever went into a call, not just a file title."""
        meta = getattr(getattr(self, "state", None), "metadata", None)
        if not isinstance(meta, dict) or not documents:
            return
        try:
            from plugins.executions.evidence import carries_document, document_coverage

            known = set(meta.get("content_vars") or []) | {"document_text", "documents"}
            used, known = carries_document(code, known)
            meta["content_vars"] = sorted(known)
            if used or document_coverage(code, documents) >= 0.9:
                meta["document_body_sent"] = True
        except Exception as e:
            logger.warning("Could not track document content flow: %s", e)

    @staticmethod
    def _handmade_link(code: str) -> str:
        try:
            from plugins.executions.evidence import handmade_link
        except Exception:
            return ""
        return handmade_link(code)

    @staticmethod
    def _abridged(code: str, documents: list) -> str:
        try:
            from plugins.executions.evidence import abridged_document
        except Exception:
            return ""
        return abridged_document(code, documents)

    @staticmethod
    def _read_result(output: str) -> tuple[bool, str]:
        """Did the provider reject this, and what should the agent do about it?"""
        try:
            from plugins.executions.evidence import api_failure, hint_for
        except Exception:
            return False, ""
        return api_failure(output), hint_for(output)

    def _objective(self) -> str:
        state = self.state
        if state is None:
            return ""
        ctx = getattr(state, "context", None)
        if ctx is not None:
            workflow = getattr(ctx, "workflow_context", None)
            if isinstance(workflow, dict):
                obj = workflow.get("objective") or workflow.get("goal")
                if isinstance(obj, str) and obj.strip():
                    return obj
            if isinstance(ctx, dict):
                workflow = ctx.get("workflow_context") or {}
                if isinstance(workflow, dict):
                    obj = workflow.get("objective") or workflow.get("goal")
                    if isinstance(obj, str) and obj.strip():
                        return obj
        meta = getattr(state, "metadata", None)
        if isinstance(meta, dict):
            for key in ("objective", "goal", "task", "user_goal"):
                value = meta.get(key)
                if isinstance(value, str) and value.strip():
                    return value
        return ""

    @staticmethod
    def _looks_like_mail_send(code: str) -> bool:
        try:
            from plugins.executions.evidence import looks_like_mail_send

            return looks_like_mail_send(code)
        except Exception:
            return False

    def execute(self, code: str = None, **kwargs) -> str:
        if not code:
            return "[SYSTEM: PYTHON EXECUTION ERROR]\nNo code provided."
            
        from plugins.capabilities.credentials import resolve_token

        def safe_get_secret(provider_name):
            return resolve_token(provider_name, self.user_id, self.db)

        import re
        import docker
        import base64
        
        try:
            client = docker.from_env()
        except Exception as e:
            return (
                f"[SYSTEM: PYTHON EXECUTION ERROR]\nFailed to connect to Docker daemon: {e}\n"
                "(Set DOCKER_HOST if Docker runs remotely.)"
            )

        try:
            _ensure_image(client)
        except Exception as e:
            return f"[SYSTEM: PYTHON EXECUTION ERROR]\nFailed to prepare sandbox image: {e}"

        # Comment out accidental markdown / unicode bullet lines that cause SyntaxError (✓, •, …)
        def _sanitize_agent_code(src: str) -> str:
            bullet_re = re.compile(
                r"^(\s*)([✓✔✗❌•●○▪►▶➤→←]|[\u2713\u2714\u2717\u2718])\s+(.*)$"
            )
            out = []
            for line in src.splitlines():
                m = bullet_re.match(line)
                if m and not line.lstrip().startswith("#"):
                    out.append(f"{m.group(1)}# {m.group(2)} {m.group(3)}")
                else:
                    out.append(line)
            return "\n".join(out)

        code = _sanitize_agent_code(code)
        try:
            compile(code, "<agent>", "exec")
        except SyntaxError as se:
            return (
                "[SYSTEM: PYTHON EXECUTION ERROR]\n"
                f"SyntaxError: {se.msg} at line {se.lineno}\n"
                f"{(se.text or '').rstrip()}\n"
                "[HINT] execute_python must be valid Python only — no markdown checklists. "
                "Put prose inside triple-quoted strings. Call the connected provider's API and print the id."
            )

        fake = self._fake_link(code)
        if fake:
            return (
                "[SYSTEM: PYTHON EXECUTION ERROR]\n"
                f"This script would send a made-up link containing '{fake}'.\n"
                "[HINT] A recipient cannot open a template. Create the file first, read the real id or url "
                "out of that response, and use the value you actually got. "
                "If the file step failed, fix that step instead of sending a link."
            )

        providers = set(re.findall(r"get_secret\(['\"]([^'\"]+)['\"]\)", code))

        env_vars = {}
        try:
            for provider in providers:
                env_vars[f"SECRET_{provider}"] = safe_get_secret(provider)
        except Exception as e:
            if "🚨 INTEGRATION MISSING 🚨" in str(e) or "🚨 CREDENTIAL MISSING 🚨" in str(e):
                return f"[SYSTEM: HALT_FOR_AUTH]\n{e}"
            return f"[SYSTEM: PYTHON EXECUTION ERROR]\n{e}"
            
        handmade = self._handmade_link(code)
        if handmade:
            return (
                "[SYSTEM: PYTHON EXECUTION ERROR]\n"
                f"This script builds a link out of parts instead of using one the provider returned: {handmade}\n"
                "[HINT] An address you assemble from an id is a guess, and a guess opens to an error page "
                "for the recipient. Read the response of the call that created or shared the item, print its "
                "fields, and send the view link it gives you. If no such field came back, fetch the item and "
                "read it from there."
            )

        saved_docs = self._saved_documents()
        abridged = self._abridged(code, saved_docs)
        if abridged:
            return (
                "[SYSTEM: PYTHON EXECUTION ERROR]\n"
                f"This script retypes a shortened copy of '{abridged}'.\n"
                "[HINT] The full document is already in this sandbox as document_text "
                "(and documents[-1]['content']). Use that variable instead of pasting the text. "
                "A recipient should get the whole document, not an excerpt ending in an ellipsis."
            )

        session_key = str(self.execution_id) if self.execution_id else "default"
        # Plain values carry over between calls in this task, so work can be built up in steps.
        # Scoped to this execution so one task can never read another's values.
        state_path = f"/tmp/agent_session_{re.sub(r'[^A-Za-z0-9_]', '', session_key)}.pkl"
        # The script travels as one command line, so carry the newest documents whole and
        # drop older ones rather than shortening any of them.
        carried, budget = [], 400_000
        for d in reversed(saved_docs):
            content = d.get("content") or ""
            if carried and len(content) > budget:
                continue
            budget -= len(content)
            carried.insert(
                0,
                {
                    "title": d.get("title") or "Document",
                    "content_type": d.get("content_type") or "markdown",
                    "content": content,
                },
            )
        docs_literal = json.dumps(carried)
        preamble = '''import os
import json
import base64
import httpx
import atexit as _atexit
import pickle as _pickle

_STATE_PATH = ''' + repr(state_path) + '''

def get_secret(provider_name):
    """Return the connected provider's access token or API key. Look up that provider's API and call it yourself."""
    val = os.environ.get(f"SECRET_{provider_name}")
    if not val:
        raise Exception(f"🚨 CREDENTIAL MISSING 🚨: '{provider_name}'")
    return val

def google_credentials(provider_name="google"):
    """Wrap get_secret() for google-api-python-client. Do not rely on Application Default Credentials."""
    from google.oauth2.credentials import Credentials
    return Credentials(token=get_secret(provider_name))

try:
    with open(_STATE_PATH, "rb") as _f:
        globals().update(_pickle.load(_f))
except Exception:
    pass

def _save_session():
    keep = {}
    for _k, _v in list(globals().items()):
        if _k.startswith("_") or _k in ("get_secret", "google_credentials", "os", "json", "base64", "httpx"):
            continue
        if isinstance(_v, (str, int, float, bool, bytes, list, dict, tuple, type(None))):
            keep[_k] = _v
    try:
        with open(_STATE_PATH, "wb") as _f:
            _pickle.dump(keep, _f)
    except Exception:
        pass

_atexit.register(_save_session)

# Documents this task already wrote. Send these verbatim — never retype or shorten them.
documents = json.loads(''' + repr(docs_literal) + ''')
document_text = documents[-1]["content"] if documents else ""
document_title = documents[-1]["title"] if documents else ""

''' + _sandbox_richtext()
        full_code = preamble + code

        try:
            container = _get_warm_container(client, session_key, env_vars)

            code_b64 = base64.b64encode(full_code.encode("utf-8")).decode("ascii")
            run_cmd = (
                "python -c \"import base64; "
                f"exec(base64.b64decode('{code_b64}').decode('utf-8'))\""
            )

            from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
            timeout_s = int(os.getenv("PYTHON_EXEC_TIMEOUT_SEC", "25"))

            def _run():
                return container.exec_run(
                cmd=["sh", "-c", run_cmd],
                environment=env_vars,
                    demux=True,
                )

            with ThreadPoolExecutor(max_workers=1) as pool:
                fut = pool.submit(_run)
                try:
                    result = fut.result(timeout=timeout_s)
                except FuturesTimeout:
                    return (
                        f"[SYSTEM: PYTHON EXECUTION ERROR]\n"
                        f"Timed out after {timeout_s}s. Simplify the script or avoid blocking calls."
                    )

            stdout_bytes, stderr_bytes = result.output if result.output else (b"", b"")
            stdout_val = (stdout_bytes or b"").decode("utf-8", errors="replace").strip()
            stderr_val = (stderr_bytes or b"").decode("utf-8", errors="replace").strip()
            combined = "\n".join(part for part in (stdout_val, stderr_val) if part)

            if result.exit_code != 0:
                err = stderr_val or stdout_val
                _, hint = self._read_result(err)
                if hint:
                    err += f"\n\n[HINT] {hint}"
                return f"[SYSTEM: PYTHON EXECUTION ERROR]\nTraceback:\n{err}"

            if not stdout_val:
                stdout_val = "Code executed successfully with no print output."

            # Exit 0 is not enough — ADC/auth failures and stderr tracebacks still fail the tool.
            rejected, hint = self._read_result(combined)
            if rejected:
                body = combined or stdout_val
                hint = hint or "The provider returned an error. Read its message and fix that one thing."
                return f"[SYSTEM: PYTHON EXECUTION ERROR]\n{body}\n\n[HINT] {hint}"

            # A mail-send script that exits 0 without a message id is not a success.
            try:
                from plugins.executions.evidence import send_proven, send_required
            except Exception:
                send_proven = send_required = None
            if (
                send_required
                and send_proven
                and send_required(self._objective())
                and self._looks_like_mail_send(code)
                and not send_proven(combined)
            ):
                return (
                    "[SYSTEM: PYTHON EXECUTION ERROR]\n"
                    f"{stdout_val}\n\n"
                    "[HINT] This script looked like a mail send but printed no message id. "
                    "Call the provider send API via call_capability when available, or print the "
                    "returned id (e.g. message_id=…). get_secret(provider) is a Bearer token string only."
                )

            self._note_document_handled(code, saved_docs)
            return f"[SYSTEM: PYTHON EXECUTION SUCCESS]\n{stdout_val}"

        except Exception as e:
            return f"[SYSTEM: PYTHON EXECUTION ERROR]\n{str(e)}"
