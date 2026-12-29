"""설정 로더.

우선순위: 환경변수 > 프로젝트 루트의 .env 파일 > 기본값.
API 키는 코드/저장소에 절대 커밋하지 않습니다 (.gitignore에 .env, var/ 포함).
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _parse_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            values[key] = value
    return values


def load_settings() -> dict:
    dotenv = _parse_dotenv(PROJECT_ROOT / ".env")

    def get(name: str, default: str | None = None) -> str | None:
        if name in os.environ:
            return os.environ[name]
        return dotenv.get(name, default)

    cache_dir = get("AEO_CACHE_DIR") or str(PROJECT_ROOT / "var" / "cache")
    return {
        "GENRANK_API_KEY": get("GENRANK_API_KEY") or "",
        "GENRANK_API_BASE": get("GENRANK_API_BASE") or "https://www.genrank.com/api/v2",
        "GENRANK_SITE_BASE": get("GENRANK_SITE_BASE") or "https://www.genrank.com",
        "GENRANK_LANGUAGE": get("GENRANK_LANGUAGE") or "ko",
        "GENRANK_MINUTE_LIMIT": int(get("GENRANK_MINUTE_LIMIT") or 30),
        "AEO_CACHE_DIR": cache_dir,
        "AEO_CACHE_TTL": int(get("AEO_CACHE_TTL") or 6 * 3600),
        "AEO_FIXTURES_DIR": get("AEO_FIXTURES_DIR") or "",
        "AEO_LIVE_SITE_CHECK": get("AEO_LIVE_SITE_CHECK") or "1",
        "AEO_SITE_CHECK_TTL": int(get("AEO_SITE_CHECK_TTL") or 1800),
        "FLASK_SECRET_KEY": get("FLASK_SECRET_KEY") or "aeo-clinic-dev",
    }
