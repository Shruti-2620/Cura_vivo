import httpx
import os
import time
import threading

# Short-lived credential cache — list_connections + get_connection on every tool call is slow.
_token_cache: dict[str, tuple[float, dict]] = {}
_list_cache: dict[str, tuple[float, list]] = {}
_cache_lock = threading.Lock()
_CACHE_TTL_SEC = int(os.environ.get("NANGO_TOKEN_CACHE_TTL", "240"))
_LIST_TTL_SEC = int(os.environ.get("NANGO_LIST_CACHE_TTL", "60"))


class NangoClient:
    def __init__(self):
        from dotenv import load_dotenv
        load_dotenv()
        self.base_url = os.environ.get("NANGO_URL", "http://localhost:3003")
        self.secret_key = os.environ.get("NANGO_SECRET_KEY", "")

    def get_connection(self, provider_config_key: str, connection_id: str, force_refresh: bool = True):
        cache_key = f"{provider_config_key}:{connection_id}"
        now = time.monotonic()

        if not force_refresh:
            with _cache_lock:
                hit = _token_cache.get(cache_key)
                if hit and (now - hit[0]) < _CACHE_TTL_SEC:
                    return hit[1]

        # 1. First, find the real Nango connection_id for this user and provider
        connections = self.list_connections(connection_id)
        valid_conns = []
        for c in connections:
            if c.get("provider") == provider_config_key or c.get("provider_config_key") == provider_config_key:
                valid_conns.append(c)

        if not valid_conns:
            return None

        valid_conns.sort(key=lambda x: x.get("id", 0), reverse=True)
        real_connection_id = valid_conns[0].get("connection_id")

        # 2. Fetch the actual credentials using the real_connection_id
        refresh_flag = "true" if force_refresh else "false"
        url = (
            f"{self.base_url}/connection/{real_connection_id}"
            f"?provider_config_key={provider_config_key}&force_refresh={refresh_flag}"
        )
        try:
            response = httpx.get(url, headers={"Authorization": f"Bearer {self.secret_key}"}, timeout=15.0)
            if response.status_code == 200:
                creds = response.json().get("credentials")
                if creds:
                    with _cache_lock:
                        _token_cache[cache_key] = (time.monotonic(), creds)
                return creds
            else:
                print(f"Nango get_connection error: {response.status_code} - {response.text}")
                with _cache_lock:
                    hit = _token_cache.get(cache_key)
                    if hit:
                        return hit[1]
        except Exception as e:
            print(f"Nango get_connection exception: {e}")
            with _cache_lock:
                hit = _token_cache.get(cache_key)
                if hit:
                    return hit[1]
        return None

    def invalidate_list_cache(self, *connection_ids: str) -> None:
        """Drop cached connection lists so GET/DELETE see Nango truth after auth changes."""
        with _cache_lock:
            if not connection_ids:
                _list_cache.clear()
                return
            for cid in connection_ids:
                _list_cache.pop(str(cid), None)

    def invalidate_token_cache(self, provider_config_key: str | None = None) -> None:
        with _cache_lock:
            if not provider_config_key:
                _token_cache.clear()
                return
            prefix = f"{provider_config_key}:"
            for key in [k for k in _token_cache if k.startswith(prefix)]:
                _token_cache.pop(key, None)
    def list_connections(self, connection_id: str, *, bypass_cache: bool = False) -> list:
        now = time.monotonic()
        if not bypass_cache:
            with _cache_lock:
                hit = _list_cache.get(str(connection_id))
                if hit and (now - hit[0]) < _LIST_TTL_SEC:
                    return hit[1]

        url = f"{self.base_url}/connection"
        try:
            response = httpx.get(url, headers={"Authorization": f"Bearer {self.secret_key}"}, timeout=10.0)
            if response.status_code == 200:
                connections = response.json().get("connections", [])
                filtered = [
                    c for c in connections
                    if str(c.get("connection_id")) == connection_id
                    or str(c.get("end_user", {}).get("id")) == connection_id
                ]
                with _cache_lock:
                    _list_cache[str(connection_id)] = (time.monotonic(), filtered)
                return filtered
            else:
                print(f"Nango list_connections error: {response.status_code} - {response.text}")
        except Exception as e:
            print(f"Nango list_connections exception: {e}")
        return []

    def get_configured_providers(self) -> list:
        """Fetch the list of provider_config_keys configured in Nango."""
        configs = self.get_configs()
        if configs:
            return [c.get("provider", c.get("unique_key")) for c in configs]

        env_providers = os.environ.get("NANGO_PROVIDERS")
        if env_providers:
            return [p.strip() for p in env_providers.split(",")]

        return []

    def get_configs(self) -> list:
        """Fetch the raw provider configurations from Nango."""
        url = f"{self.base_url}/config"
        try:
            response = httpx.get(url, headers={"Authorization": f"Bearer {self.secret_key}"}, timeout=10.0)
            if response.status_code == 200:
                return response.json().get("configs", [])
        except Exception:
            pass
        return []

    def create_session(self, provider_config_key: str, connection_id: str) -> str:
        url = f"{self.base_url}/connection/session"
        response = httpx.post(
            url,
            headers={"Authorization": f"Bearer {self.secret_key}"},
            json={
                "end_user": {
                    "id": connection_id
                },
                "allowed_integrations": [provider_config_key]
            },
            timeout=10.0
        )
        if response.status_code in (200, 201):
            data = response.json()
            return data.get("data", {}).get("token") or data.get("token")
        raise Exception(f"Failed to create Nango session: {response.text}")
