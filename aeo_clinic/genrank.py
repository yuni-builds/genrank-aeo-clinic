"""GenRank.com API v2 클라이언트.

- 모든 요청: Authorization: Bearer <key> + language=ko (한국 지수)
- 응답은 디스크 캐시(ETag/If-None-Match, TTL)로 보관해 API 한도(분당/일/월)를 보호한다.
- 공개 문서: https://www.genrank.com/api/v2/docs.md (v2.13.1)
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

import requests

log = logging.getLogger(__name__)

API_BASE = "https://www.genrank.com/api/v2"
SITE_BASE = "https://www.genrank.com"


class GenRankError(Exception):
    """GenRank API 오류(또는 클라이언트 보호 오류)를 담는다."""

    def __init__(self, status: int, code: str, message: str, retry_after: int | None = None):
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after
        super().__init__(f"[{status} {code}] {message}")


class DiskCache:
    """요청 단위 JSON 캐시. 값은 {stored_at, etag, payload}."""

    def __init__(self, directory: str | Path):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _path(self, key: str) -> Path:
        return self.dir / f"{key}.json"

    def get(self, key: str) -> dict | None:
        path = self._path(key)
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return None

    def set(self, key: str, entry: dict) -> None:
        path = self._path(key)
        tmp = path.with_suffix(".tmp")
        with self._lock:
            tmp.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)


def cache_key(path: str, params: dict[str, Any]) -> str:
    canonical = urlencode(sorted((k, str(v)) for k, v in params.items()))
    return hashlib.sha1(f"{path}?{canonical}".encode("utf-8")).hexdigest()


class GenRankClient:
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = API_BASE,
        language: str = "ko",
        cache_dir: str | Path | None = None,
        cache_ttl: int = 6 * 3600,
        timeout: float = 25.0,
        minute_limit: int = 30,
        session: requests.Session | None = None,
    ):
        self.api_key = (api_key or "").strip()
        self.base_url = base_url.rstrip("/")
        self.language = language
        self.cache_ttl = cache_ttl
        self.timeout = timeout
        self.minute_limit = max(1, int(minute_limit))
        self.session = session or requests.Session()
        self.cache = DiskCache(cache_dir) if cache_dir else None
        self._recent: deque[float] = deque()
        self.last_headers: dict[str, str] = {}

    # ------------------------------------------------------------------ core
    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _throttle(self) -> None:
        now = time.monotonic()
        while self._recent and now - self._recent[0] > 60:
            self._recent.popleft()
        if len(self._recent) >= self.minute_limit:
            wait = int(60 - (now - self._recent[0])) + 1
            raise GenRankError(
                429,
                "CLIENT_RATE_LIMIT",
                f"이 앱의 분당 요청 보호 한도({self.minute_limit}회)에 도달했습니다. 약 {wait}초 뒤에 다시 시도해 주세요.",
                retry_after=wait,
            )
        self._recent.append(now)

    def get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        ttl: int | None = None,
        use_cache: bool = True,
    ) -> tuple[dict, dict]:
        """GET 요청 → (payload, meta{cached, stale}). 실패 시 GenRankError."""
        if not self.configured:
            raise GenRankError(
                401,
                "NO_API_KEY",
                "GenRank API 키가 설정되어 있지 않습니다. .env의 GENRANK_API_KEY(또는 환경변수)를 넣어 주세요.",
            )
        q = dict(params or {})
        q.setdefault("language", self.language)
        ttl = self.cache_ttl if ttl is None else ttl
        key = cache_key(path, q)
        now = time.time()
        entry = self.cache.get(key) if (self.cache and use_cache) else None

        if entry and now - float(entry.get("stored_at", 0)) < ttl:
            return entry["payload"], {"cached": True, "stale": False}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": "AEOClinic/0.1 (GenRank API v2 client)",
        }
        if entry and entry.get("etag"):
            headers["If-None-Match"] = entry["etag"]

        self._throttle()
        url = f"{self.base_url}{path}"
        try:
            resp = self.session.get(url, params=q, headers=headers, timeout=self.timeout)
        except requests.RequestException as exc:  # network failure
            if entry:
                return entry["payload"], {"cached": True, "stale": True}
            raise GenRankError(503, "NETWORK_ERROR", f"GenRank API에 연결하지 못했습니다: {exc}") from exc

        self.last_headers = {k: v for k, v in resp.headers.items() if k.lower().startswith("x-") or k.lower() == "retry-after"}

        if resp.status_code == 304 and entry:
            entry["stored_at"] = now
            if self.cache:
                self.cache.set(key, entry)
            return entry["payload"], {"cached": True, "stale": False}

        if resp.status_code >= 400:
            if resp.status_code >= 500 and entry:
                return entry["payload"], {"cached": True, "stale": True}
            try:
                body = resp.json()
            except ValueError:
                body = {}
            code = str(body.get("code") or "HTTP_ERROR")
            message = str(body.get("error") or resp.text[:300] or f"HTTP {resp.status_code}")
            retry = body.get("retry_after_seconds")
            if retry is None and resp.headers.get("Retry-After"):
                try:
                    retry = int(resp.headers["Retry-After"])
                except ValueError:
                    retry = None
            raise GenRankError(resp.status_code, code, message, retry)

        payload = resp.json()
        if self.cache and use_cache:
            self.cache.set(key, {"stored_at": now, "etag": resp.headers.get("ETag"), "payload": payload})
        return payload, {"cached": False, "stale": False}

    # ------------------------------------------------------------ endpoints
    def search_entities(
        self,
        *,
        q: str | None = None,
        domain: str | None = None,
        limit: int = 10,
        region_id: str | None = None,
    ) -> list[dict]:
        params: dict[str, Any] = {"limit": limit}
        if q:
            params["q"] = q
        if domain:
            params["domain"] = domain
        if region_id:
            params["region_id"] = region_id
        data, _ = self.get("/entities/search", params, ttl=24 * 3600)
        return list(data.get("entities") or [])

    def search_categories(self, *, q: str | None = None, limit: int = 10) -> list[dict]:
        params: dict[str, Any] = {"limit": limit}
        if q:
            params["q"] = q
        data, _ = self.get("/categories", params, ttl=24 * 3600)
        return list(data.get("categories") or [])

    def get_overview(self, entity_id: str, *, region_id: str | None = None) -> tuple[dict, dict]:
        params: dict[str, Any] = {}
        if region_id:
            params["region_id"] = region_id
        return self.get(f"/entities/{quote(str(entity_id), safe='')}/overview", params)

    def get_category(self, key: str) -> tuple[dict, dict]:
        return self.get(f"/categories/{quote(key, safe='')}")

    def get_matrix(self, key: str, *, limit: int = 5, pin: list[str] | None = None) -> tuple[dict, dict]:
        params: dict[str, Any] = {"limit": limit}
        if pin:
            params["pin"] = list(pin)
        return self.get(f"/categories/{quote(key, safe='')}/matrix", params)

    def get_history(
        self, key: str, *, weeks: int = 4, top: int = 5, entity: str | None = None
    ) -> tuple[dict, dict]:
        params: dict[str, Any] = {"weeks": weeks, "top": top}
        if entity:
            params["entity"] = entity
        return self.get(f"/categories/{quote(key, safe='')}/history", params)

    def get_graph(self, key: str, *, nodes: int = 25, min_answers: int = 2, domains: int = 10) -> tuple[dict, dict]:
        params: dict[str, Any] = {"nodes": nodes, "min_answers": min_answers, "domains": domains}
        return self.get(f"/categories/{quote(key, safe='')}/graph", params)

    def get_models(self) -> tuple[dict, dict]:
        return self.get("/models", {}, ttl=24 * 3600)

    def get_runs(self) -> tuple[dict, dict]:
        return self.get("/runs", {}, ttl=120)


# ---------------------------------------------------------------- deep links
def entity_page_url(slug: str, site_base: str = SITE_BASE) -> str:
    return f"{site_base}/ko-kr/e/{quote(str(slug), safe='')}"


def category_page_url(key: str, site_base: str = SITE_BASE) -> str:
    return f"{site_base}/ko-kr/c/{quote(str(key), safe='')}"


def question_page_url(slug: str, site_base: str = SITE_BASE) -> str:
    """GenRank.com 질문 페이지 — 예: https://www.genrank.com/ko-kr/q/ai-assistants-best-general"""
    return f"{site_base}/ko-kr/q/{quote(str(slug), safe='')}"


def sources_page_url(site_base: str = SITE_BASE) -> str:
    return f"{site_base}/ko-kr/sources"


def api_docs_url(site_base: str = SITE_BASE) -> str:
    return f"{site_base}/data/api"


def attach_live(
    client: GenRankClient,
    entity_ref: str,
    *,
    category_key: str | None = None,
    site_base: str = SITE_BASE,
) -> dict:
    """실제 API 호출을 묶어 overview·matrix·history·graph를 한 번에 가져온다 (diagnosis 참고)."""
    overview, _ = client.get_overview(entity_ref)
    entity = overview.get("entity") or {}
    categories = overview.get("categories") or []
    primary = None
    if categories:
        if category_key:
            primary = next((c for c in categories if c.get("key") == category_key), None)
        primary = primary or categories[0]
    out = {"overview": overview, "primary": primary, "matrix": None, "history": None, "graph": None}
    if primary:
        key = primary["key"]
        out["matrix"], _ = client.get_matrix(key, limit=5, pin=[entity.get("id") or entity_ref])
        out["history"], _ = client.get_history(key, weeks=4, top=5, entity=entity.get("slug") or entity_ref)
        out["graph"], _ = client.get_graph(key, nodes=25, min_answers=2, domains=10)
    return out
