"""Read what a provider can do out of the spec it publishes.

Pure functions plus a file cache. No database, no vendor names: the caller
supplies the spec, the granted scopes, and gets back the methods this user is
actually allowed to call.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from dataclasses import dataclass, asdict, field
from pathlib import Path

logger = logging.getLogger("capabilities.spec")

_VERBS = {
    "create", "insert", "add", "new", "make", "write", "upload",
    "list", "get", "read", "search", "find", "fetch", "export",
    "update", "patch", "edit", "modify", "replace", "append", "set",
    "delete", "remove", "trash", "clear",
    "send", "reply", "share", "permission", "copy", "move",
}

# Everyday words → tokens that appear in discovery method ids.
# Vendor product aliases live in capabilities/<vendor>/.
_ALIASES: dict[str, tuple] = {}

_STOP = {
    "the", "a", "an", "and", "or", "to", "of", "for", "in", "on", "with",
    "this", "that", "it", "its", "from", "into", "please", "should", "will",
    "request", "response", "api", "method", "resource", "using",
}


@dataclass(frozen=True)
class Method:
    """One callable thing, flattened out of a spec."""

    provider: str
    api: str
    version: str
    id: str
    http_method: str
    path: str
    base_url: str
    description: str = ""
    required: tuple = ()
    optional: tuple = ()
    body_fields: tuple = ()
    scopes: tuple = ()
    upload_path: str = ""
    upload_mimes: tuple = ()
    kind: str = "method"
    parent: str = ""

    @property
    def is_read(self) -> bool:
        return self.http_method.upper() in ("GET", "HEAD", "OPTIONS")

    @property
    def effect(self) -> str:
        return "read" if self.is_read else "write"

    def line(self) -> str:
        """One compact line for the model. Never the raw spec."""
        bits = [f"{self.id}"]
        if self.kind == "request":
            bits.append(f"(a request inside {self.parent})")
        else:
            bits.append(f"{self.http_method} {self.path}")
        if self.required:
            bits.append("required: " + ",".join(self.required))
        if self.body_fields:
            shown = ",".join(self.body_fields[:12])
            bits.append(f"body: {shown}")
        if self.upload_path:
            accept = ",".join(self.upload_mimes[:3]) or "any"
            bits.append(f"accepts upload ({accept})")
        if self.description:
            bits.append(self.description[:140])
        return " — ".join(bits)


def tokens(text: str) -> set[str]:
    raw = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(text or ""))
    out = set()
    for piece in re.split(r"[^A-Za-z0-9]+", raw.lower()):
        if len(piece) > 2 and piece not in _STOP:
            out.add(piece)
            if piece.endswith("s") and len(piece) > 3:
                out.add(piece[:-1])
            for alias in _ALIASES.get(piece, ()):
                out.add(alias)
    return out


def scope_tail(scope: str) -> str:
    raw = str(scope or "").strip().rstrip("/")
    if not raw:
        return ""
    if "/auth/" in raw:
        return raw.split("/auth/", 1)[1]
    return raw.rsplit("/", 1)[-1]


# Identity / OIDC scopes are not API grants. Nango often returns only these on the
# connection while the real API scopes live on the token — treating them as the
# grant set would hide every method that declares a scope.
_IDENTITY_SCOPE_TAILS = frozenset({
    "openid", "email", "profile", "userinfo", "userinfo.email", "userinfo.profile",
})


def api_scopes(granted: set[str] | list | tuple | None) -> set[str]:
    """Drop identity-only scopes so they cannot empty the capability index."""
    out = set()
    for scope in granted or ():
        raw = str(scope or "").strip()
        if not raw:
            continue
        tail = scope_tail(raw).lower()
        if not tail or tail in _IDENTITY_SCOPE_TAILS or tail.startswith("userinfo"):
            continue
        out.add(raw)
    return out


def scope_allows(required: tuple | list, granted: set[str]) -> bool:
    """A method with no declared scope is open. A broader grant covers a narrower need.

    When the connection list has no API scope metadata (empty, or only openid/email),
    keep the method — the live token still decides what the API accepts.
    """
    if not required:
        return True
    granted = api_scopes(granted)
    if not granted:
        return True
    granted_tails = {scope_tail(g) for g in granted if g}
    for need in required:
        tail = scope_tail(need)
        if not tail:
            continue
        if tail in granted_tails:
            return True
        for held in granted_tails:
            if not held:
                continue
            # Broader grant covers a narrower need: drive covers drive.file.
            # A narrower grant (drive.readonly) does not cover a broader need (drive).
            if tail.startswith(held + "."):
                return True
    return False


# --- discovery documents -------------------------------------------------


def _schema_properties(doc: dict, ref: str) -> dict:
    schema = (doc.get("schemas") or {}).get(ref) or {}
    return schema.get("properties") or {}


def _union_members(doc: dict, items_ref: str) -> dict:
    """A schema whose properties are all references is a 'pick one of these' union."""
    props = _schema_properties(doc, items_ref)
    if len(props) < 2:
        return {}
    refs = {k: v.get("$ref") for k, v in props.items() if isinstance(v, dict)}
    named = {k: r for k, r in refs.items() if r}
    if len(named) < max(2, int(len(props) * 0.9)):
        return {}
    return named


def _upload_info(method: dict) -> tuple[str, tuple]:
    media = method.get("mediaUpload") or {}
    if not media:
        return "", ()
    simple = ((media.get("protocols") or {}).get("simple") or {})
    return str(simple.get("path") or ""), tuple(media.get("accept") or ())


def _params(method: dict) -> tuple[tuple, tuple]:
    params = method.get("parameters") or {}
    required, optional = [], []
    for name, meta in params.items():
        if isinstance(meta, dict) and meta.get("required"):
            required.append(name)
        else:
            optional.append(name)
    for name in method.get("parameterOrder") or []:
        if name not in required:
            required.append(name)
    return tuple(sorted(set(required))), tuple(sorted(set(optional)))


def flatten_discovery(doc: dict, provider: str) -> list[Method]:
    """Every method in a discovery document, plus each batch request kind."""
    api = str(doc.get("name") or "")
    version = str(doc.get("version") or "")
    root = str(doc.get("rootUrl") or "")
    base_url = str(doc.get("baseUrl") or "") or (root + str(doc.get("servicePath") or ""))
    out: list[Method] = []

    def walk(container: dict):
        for name, method in (container.get("methods") or {}).items():
            if not isinstance(method, dict):
                continue
            required, optional = _params(method)
            ref = (method.get("request") or {}).get("$ref") or ""
            body = _schema_properties(doc, ref) if ref else {}
            upload_path, upload_mimes = _upload_info(method)
            record = Method(
                provider=provider,
                api=api,
                version=version,
                id=str(method.get("id") or f"{api}.{name}"),
                http_method=str(method.get("httpMethod") or "GET").upper(),
                path=str(method.get("path") or ""),
                base_url=base_url,
                description=_clean(method.get("description")),
                required=required,
                optional=optional,
                body_fields=tuple(sorted(body.keys())),
                scopes=tuple(method.get("scopes") or ()),
                upload_path=(root.rstrip("/") + upload_path) if upload_path else "",
                upload_mimes=upload_mimes,
            )
            out.append(record)
            out.extend(_batch_kinds(doc, record, body))
        for child in (container.get("resources") or {}).values():
            if isinstance(child, dict):
                walk(child)

    walk(doc)
    return out


def _batch_kinds(doc: dict, parent: Method, body: dict) -> list[Method]:
    """Editing a document or sheet has no method of its own — it is a batch request kind."""
    found: list[Method] = []
    for field_name, meta in (body or {}).items():
        if not isinstance(meta, dict) or meta.get("type") != "array":
            continue
        items_ref = (meta.get("items") or {}).get("$ref") or ""
        if not items_ref:
            continue
        for kind, ref in _union_members(doc, items_ref).items():
            props = _schema_properties(doc, ref)
            schema = (doc.get("schemas") or {}).get(ref) or {}
            found.append(
                Method(
                    provider=parent.provider,
                    api=parent.api,
                    version=parent.version,
                    id=f"{parent.id}#{kind}",
                    http_method=parent.http_method,
                    path=parent.path,
                    base_url=parent.base_url,
                    description=_clean(schema.get("description")) or f"{kind} inside {field_name}",
                    required=parent.required,
                    body_fields=tuple(sorted(props.keys())),
                    scopes=parent.scopes,
                    kind="request",
                    parent=parent.id,
                )
            )
    return found


def _clean(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


# --- openapi documents ---------------------------------------------------


def flatten_openapi(doc: dict, provider: str) -> list[Method]:
    servers = doc.get("servers") or []
    base_url = str((servers[0] or {}).get("url") if servers else "") or ""
    title = _clean((doc.get("info") or {}).get("title")) or provider
    api = re.sub(r"[^a-z0-9]+", "", title.lower())[:24] or provider
    version = str((doc.get("info") or {}).get("version") or "")
    out: list[Method] = []

    for path, operations in (doc.get("paths") or {}).items():
        if not isinstance(operations, dict):
            continue
        for verb, op in operations.items():
            if verb.lower() not in ("get", "post", "put", "patch", "delete", "head"):
                continue
            if not isinstance(op, dict):
                continue
            required, optional = [], []
            for param in op.get("parameters") or []:
                if not isinstance(param, dict):
                    continue
                (required if param.get("required") else optional).append(str(param.get("name")))
            body_schema = (
                ((op.get("requestBody") or {}).get("content") or {})
                .get("application/json", {})
                .get("schema", {})
            )
            body = body_schema.get("properties") or {}
            scopes: list[str] = []
            for entry in op.get("security") or []:
                for values in (entry or {}).values():
                    scopes.extend(str(v) for v in (values or []))
            out.append(
                Method(
                    provider=provider,
                    api=api,
                    version=version,
                    id=str(op.get("operationId") or f"{api}.{verb}{re.sub(r'[^A-Za-z0-9]+', '.', path)}"),
                    http_method=verb.upper(),
                    path=path.lstrip("/"),
                    base_url=base_url,
                    description=_clean(op.get("summary") or op.get("description")),
                    required=tuple(sorted(set(required))),
                    optional=tuple(sorted(set(optional))),
                    body_fields=tuple(sorted(body.keys())),
                    scopes=tuple(scopes),
                )
            )
    return out


def flatten(doc: dict, provider: str, spec_type: str) -> list[Method]:
    if str(spec_type or "").lower() == "openapi" or doc.get("openapi") or doc.get("swagger"):
        return flatten_openapi(doc, provider)
    return flatten_discovery(doc, provider)


def visible_methods(methods: list[Method], granted: set[str]) -> list[Method]:
    return [m for m in methods if scope_allows(m.scopes, granted)]


# --- the searchable index -------------------------------------------------


@dataclass
class Index:
    provider: str
    methods: list = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.methods)

    def get(self, method_id: str):
        wanted = str(method_id or "").strip()
        for m in self.methods:
            if m.id == wanted:
                return m
        lowered = wanted.lower()
        for m in self.methods:
            if m.id.lower() == lowered:
                return m
        return None

    def closest(self, method_id: str, limit: int = 3) -> list:
        return self.search(str(method_id or "").replace(".", " ").replace("#", " "), limit=limit)

    def search_scored(self, goal: str, limit: int = 6) -> list:
        """[(score, Method)] ranked for a goal."""
        wanted = tokens(goal)
        try:
            from plugins.capabilities.google import expand_goal_tokens, matches

            if matches(self.provider):
                wanted |= expand_goal_tokens(goal)
        except Exception:
            pass
        if not wanted:
            return []
        blob = str(goal or "").lower()
        verbs = wanted & _VERBS
        scored = []
        for m in self.methods:
            id_tokens = tokens(m.id)
            kind_token = m.id.split("#", 1)[-1] if "#" in m.id else ""
            score = len(wanted & id_tokens) * 3.0
            score += len(wanted & tokens(m.description)) * 0.6
            score += len(wanted & tokens(" ".join(m.body_fields))) * 0.4
            if verbs & id_tokens:
                score += 2.0
            # Prefer the action verb as the method's own name (.create, .send, #insertText).
            leaf = m.id.rsplit(".", 1)[-1]
            action = leaf.split("#", 1)[0].lower()
            kind_action = leaf.split("#", 1)[-1].lower() if "#" in leaf else ""
            if action in verbs and m.kind == "method":
                score += 5.0
            if kind_action in verbs:
                score += 5.0
            if m.id.lower() in blob:
                score += 6.0
            # batchUpdate request kinds: "insert text" should prefer #insertText.
            if kind_token:
                kind_tokens = tokens(kind_token)
                score += len(wanted & kind_tokens) * 4.0
                if kind_token.lower() in blob.replace(" ", ""):
                    score += 5.0
            # Penalize destructive ops when the goal does not ask for them.
            if action.startswith("delete") or "delete" in kind_action:
                if "delete" not in wanted and "remove" not in wanted:
                    score -= 4.0
            try:
                from plugins.capabilities.google import adjust_score, matches

                if matches(self.provider):
                    score = adjust_score(m, wanted, verbs, blob, score)
            except Exception:
                pass
            if score > 0:
                scored.append((score, m))
        scored.sort(key=lambda pair: (-pair[0], pair[1].id))
        return scored[:limit]

    def search(self, goal: str, limit: int = 6) -> list:
        return [m for _, m in self.search_scored(goal, limit=limit)]

    def pick_best(self, goal: str, margin: float = 3.0):
        """Clear winner for one-hop calls, or None when two methods are too close.

        ``margin`` is an absolute score gap (not a multiplier). Returns
        (winner_or_None, alternatives).
        """
        scored = self.search_scored(goal, limit=6)
        if not scored:
            return None, []
        best_score, best = scored[0]
        alts = [m for _, m in scored]
        if len(scored) == 1:
            return best, alts
        second = scored[1][0]
        if best_score - second >= margin and best_score >= 3.0:
            return best, alts
        return None, alts


# --- caching --------------------------------------------------------------


def cache_dir() -> Path:
    configured = os.getenv("CAPABILITY_CACHE_DIR")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[2] / ".cache" / "capabilities"


def _cache_key(provider: str, granted: set[str], preferred_apis: list | tuple | None = None) -> str:
    scope_digest = hashlib.sha1("|".join(sorted(granted)).encode("utf-8")).hexdigest()[:12]
    prefer = ",".join(str(a).lower() for a in (preferred_apis or ()) if a)
    prefer_digest = hashlib.sha1(prefer.encode("utf-8")).hexdigest()[:10] if prefer else "nopref"
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", provider or "provider")
    return f"{safe}.{scope_digest}.{prefer_digest}.json"


def _ttl_seconds() -> int:
    try:
        days = float(os.getenv("CAPABILITY_SPEC_TTL_DAYS", "7"))
    except ValueError:
        days = 7.0
    return int(days * 86400)


def _cache_covers_preferred(index: Index, preferred_apis: list | tuple | None) -> bool:
    """Reject stale caches built before preferred APIs were wired (e.g. 5 random APIs)."""
    prefer = [str(a).lower() for a in (preferred_apis or ()) if a]
    if not prefer:
        return True
    blob = " ".join(m.id.lower() for m in index.methods[:80])
    # At least one preferred API name must appear in method ids.
    return any(api in blob for api in prefer[:6])


def read_cache(
    provider: str,
    granted: set[str],
    preferred_apis: list | tuple | None = None,
) -> Index | None:
    path = cache_dir() / _cache_key(provider, granted, preferred_apis)
    try:
        if not path.exists():
            return None
        if time.time() - path.stat().st_mtime > _ttl_seconds():
            return None
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning("Capability cache unreadable (%s): %s", path.name, e)
        return None
    methods = []
    for item in raw.get("methods") or []:
        try:
            methods.append(
                Method(
                    **{
                        **item,
                        "required": tuple(item.get("required") or ()),
                        "optional": tuple(item.get("optional") or ()),
                        "body_fields": tuple(item.get("body_fields") or ()),
                        "scopes": tuple(item.get("scopes") or ()),
                        "upload_mimes": tuple(item.get("upload_mimes") or ()),
                    }
                )
            )
        except TypeError:
            return None
    if not methods:
        return None
    index = Index(provider=provider, methods=methods)
    if not _cache_covers_preferred(index, preferred_apis):
        logger.info(
            "Ignoring stale capability cache %s (preferred APIs missing)",
            path.name,
        )
        return None
    return index


def write_cache(
    index: Index,
    granted: set[str],
    preferred_apis: list | tuple | None = None,
) -> None:
    path = cache_dir() / _cache_key(index.provider, granted, preferred_apis)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "provider": index.provider,
            "preferred_apis": list(preferred_apis or ()),
            "built_at": int(time.time()),
            "methods": [asdict(m) for m in index.methods],
        }
        path.write_text(json.dumps(payload), encoding="utf-8")
    except Exception as e:
        logger.warning("Could not write the capability cache: %s", e)


# --- where documents come from -------------------------------------------


def local_documents() -> dict:
    """Specs shipped inside an installed client library, so no network is needed."""
    try:
        import googleapiclient.discovery_cache.documents as docs_pkg
    except Exception:
        return {}
    folder = Path(list(docs_pkg.__path__)[0])
    found: dict[tuple[str, str], Path] = {}
    try:
        for path in folder.glob("*.json"):
            stem = path.stem
            if "." not in stem:
                continue
            api, version = stem.split(".", 1)
            found[(api, version)] = path
    except Exception as e:
        logger.warning("Could not list local spec documents: %s", e)
    return found


def _version_rank(version: str) -> tuple:
    """Stable versions first, then the highest number."""
    stable = 0 if re.fullmatch(r"v\d+", version or "") else 1
    numbers = [int(n) for n in re.findall(r"\d+", version or "")] or [0]
    return (stable, [-n for n in numbers])


def preferred_documents(available: dict) -> list:
    """One version per api: the newest stable one."""
    by_api: dict[str, list] = {}
    for (api, version), path in available.items():
        by_api.setdefault(api, []).append((version, path))
    chosen = []
    for api, versions in by_api.items():
        versions.sort(key=lambda pair: _version_rank(pair[0]))
        version, path = versions[0]
        chosen.append((api, version, path))
    return chosen


def _doc_scopes(doc: dict) -> set[str]:
    oauth = ((doc.get("auth") or {}).get("oauth2") or {}).get("scopes") or {}
    return set(oauth.keys())


# Rest URL map is supplied by the vendor adapter (e.g. google.discovery.DISCOVERY_REST).


def select_local(
    granted: set[str],
    scan_cap: int | None = None,
    preferred_apis: list | tuple | None = None,
) -> list[dict]:
    """Load only the specs that declare a scope this user granted.

    Preferred APIs are always candidates even when scope metadata is missing.
    """
    candidates = preferred_documents(local_documents())
    if not candidates:
        return []

    granted_tokens: set[str] = set()
    for scope in granted or set():
        granted_tokens |= tokens(scope_tail(scope))

    priority = {str(a).lower(): i for i, a in enumerate(preferred_apis or ())}
    prefer = set(priority)

    def likely(entry) -> tuple:
        api = entry[0]
        pref = priority.get(api, 100)
        scope_hit = 0 if (not granted_tokens) or (tokens(api) & granted_tokens) or api in prefer else 1
        return (pref, scope_hit, api)

    candidates.sort(key=likely)
    cap = scan_cap if scan_cap is not None else int(os.getenv("CAPABILITY_SPEC_SCAN_CAP", "40"))

    unclaimed = {
        tail
        for tail in (scope_tail(s) for s in (granted or set()) if s)
        if tail and not tail.startswith(("openid", "userinfo", "email", "profile"))
    }
    picked = []
    seen_apis = set()
    for position, (api, version, path) in enumerate(candidates):
        if position >= cap:
            break
        # With no scope list, only take preferred APIs so we do not index the whole folder.
        if not granted and prefer and api not in prefer:
            continue
        try:
            doc = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception:
            continue
        doc_scopes = {scope_tail(s) for s in _doc_scopes(doc)}
        if granted and not doc_scopes & unclaimed and not scope_allows(tuple(_doc_scopes(doc)), granted):
            if api not in prefer:
                continue
        picked.append(doc)
        seen_apis.add(api)
        if unclaimed:
            unclaimed -= doc_scopes
            if not unclaimed and not prefer:
                break
        elif prefer and prefer <= seen_apis:
            break
    return picked


def fetch_preferred(
    preferred_apis: list | tuple | None,
    timeout: float = 8.0,
    rest_urls: dict | None = None,
) -> list[dict]:
    """Fetch discovery docs for preferred API names via a vendor Rest URL map."""
    names = [str(a).lower() for a in (preferred_apis or ()) if a]
    if not names:
        return []
    urls = {str(k).lower(): v for k, v in (rest_urls or {}).items()}

    folder = cache_dir() / "discovery"
    docs: list[dict] = []
    missing: list[str] = []

    for name in names:
        path = folder / f"{name}.json"
        try:
            if path.exists() and time.time() - path.stat().st_mtime < _ttl_seconds():
                docs.append(json.loads(path.read_text(encoding="utf-8")))
                continue
        except Exception:
            pass
        missing.append(name)

    if not missing:
        return docs

    try:
        import httpx
    except Exception:
        return docs

    try:
        folder.mkdir(parents=True, exist_ok=True)
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            for name in missing:
                url = urls.get(name)
                if not url:
                    continue
                try:
                    response = client.get(url)
                    response.raise_for_status()
                    payload = response.json()
                    docs.append(payload)
                    try:
                        (folder / f"{name}.json").write_text(
                            json.dumps(payload), encoding="utf-8"
                        )
                    except Exception:
                        pass
                except Exception as e:
                    logger.info("Could not fetch preferred spec %s: %s", name, e)
    except Exception as e:
        logger.warning("Preferred-spec fetch failed: %s", e)
    return docs


def fetch_documents(spec_url: str, granted: set[str], timeout: float = 8.0) -> list[dict]:
    """Directory listing over HTTP, for providers whose spec is not on disk."""
    if not spec_url:
        return []
    try:
        import httpx
    except Exception:
        return []

    # Identity-only scopes must not filter the directory listing to nothing.
    granted = api_scopes(granted)
    granted_tokens: set[str] = set()
    for scope in granted or set():
        granted_tokens |= tokens(scope_tail(scope))

    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            first = client.get(spec_url)
            first.raise_for_status()
            payload = first.json()

            items = payload.get("items")
            if not isinstance(items, list):
                # The url pointed straight at one spec rather than a directory.
                return [payload]

            wanted = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                if item.get("preferred") is False:
                    continue
                name = str(item.get("name") or "")
                url = str(item.get("discoveryRestUrl") or item.get("url") or "")
                if not url:
                    continue
                if granted_tokens and not (tokens(name) & granted_tokens):
                    continue
                wanted.append(url)

            docs = []
            for url in wanted[:12]:
                try:
                    response = client.get(url)
                    response.raise_for_status()
                    docs.append(response.json())
                except Exception as e:
                    logger.info("Could not fetch %s: %s", url, e)
            return docs
    except Exception as e:
        logger.warning("Could not read the spec directory %s: %s", spec_url, e)
        return []


def build_index(
    provider: str,
    granted: set[str],
    spec_type: str = "discovery",
    spec_url: str = "",
    documents: list | None = None,
    preferred_apis: list | tuple | None = None,
) -> Index:
    """Flatten every spec this user has scopes for into one searchable index."""
    preferred = list(preferred_apis or ())
    rest_urls: dict = {}
    try:
        from plugins.capabilities.google import (
            DEFAULT_PREFERRED,
            DISCOVERY_REST,
            matches,
        )

        if matches(provider):
            rest_urls = dict(DISCOVERY_REST)
            if not preferred:
                preferred = list(DEFAULT_PREFERRED)
    except Exception:
        pass

    docs = documents
    if docs is None:
        docs = []
        if str(spec_type).lower() == "discovery":
            local = select_local(granted, preferred_apis=preferred)
            remote = fetch_preferred(preferred, rest_urls=rest_urls)
            # Prefer remote/cached Rest docs when local discovery folder is empty.
            seen = set()
            merged = []
            for doc in (local or []) + (remote or []):
                name = str((doc or {}).get("name") or "").lower()
                if name and name in seen:
                    continue
                if name:
                    seen.add(name)
                merged.append(doc)
            docs = merged
            if not docs:
                docs = fetch_documents(spec_url, granted)
        else:
            docs = fetch_documents(spec_url, granted)

    methods: list[Method] = []
    for doc in docs or []:
        try:
            methods.extend(flatten(doc, provider, spec_type))
        except Exception as e:
            logger.warning("Could not flatten a spec for %s: %s", provider, e)
    visible = visible_methods(methods, granted)
    if methods and not visible:
        logger.warning(
            "All %s methods for %s were hidden by scopes %s — keeping them visible",
            len(methods),
            provider,
            sorted(api_scopes(granted))[:8],
        )
        visible = methods
    if not visible:
        logger.warning(
            "Capability index for %s is empty (preferred=%s, docs=%s)",
            provider,
            preferred,
            len(docs or []),
        )
    return Index(provider=provider, methods=visible)


def load_index(
    provider: str,
    granted: set[str],
    spec_type: str = "discovery",
    spec_url: str = "",
    use_cache: bool = True,
    preferred_apis: list | tuple | None = None,
) -> Index:
    granted = api_scopes(granted)
    preferred = list(preferred_apis or ())
    if use_cache:
        cached = read_cache(provider, granted, preferred)
        if cached is not None:
            return cached
    index = build_index(
        provider,
        granted,
        spec_type=spec_type,
        spec_url=spec_url,
        preferred_apis=preferred,
    )
    if use_cache and index.methods and _cache_covers_preferred(index, preferred):
        write_cache(index, granted, preferred)
    return index
