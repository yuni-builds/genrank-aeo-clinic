"""오프라인 데모용 FixtureClient.

AEO_FIXTURES_DIR=tests/fixtures 로 두면 API 키 없이도 화면을 미리 볼 수 있다.
(실제 GenRank API 호출이 아니라 표본 응답을 돌려준다 — 화면 확인·데모 전용)
"""

from __future__ import annotations

import json
from pathlib import Path


class FixtureClient:
    configured = True

    def __init__(self, directory: str | Path):
        d = Path(directory)
        self.overview_doc = json.loads((d / "overview.json").read_text(encoding="utf-8"))
        self.matrix_doc = json.loads((d / "matrix.json").read_text(encoding="utf-8"))
        self.history_doc = json.loads((d / "history.json").read_text(encoding="utf-8"))
        self.graph_doc = json.loads((d / "graph.json").read_text(encoding="utf-8"))
        search_doc = json.loads((d / "search_entity.json").read_text(encoding="utf-8"))
        self.search_doc = search_doc if isinstance(search_doc, list) else [search_doc]
        cats = json.loads((d / "categories_search.json").read_text(encoding="utf-8"))
        self.categories = cats.get("categories") or []

    def search_entities(self, *, q=None, domain=None, limit=10, region_id=None):
        ent = self.search_doc[0]
        if domain and (ent.get("website") or "") != domain:
            return []
        if q and q not in (ent.get("name") or "") and q not in (ent.get("aliases") or []):
            return []
        return self.search_doc[:limit]

    def search_categories(self, *, q=None, limit=10):
        return self.categories[:limit]

    def get_overview(self, entity_id, *, region_id=None):
        return self.overview_doc, {"cached": True, "stale": False}

    def get_matrix(self, key, *, limit=5, pin=None):
        return self.matrix_doc, {"cached": True, "stale": False}

    def get_history(self, key, *, weeks=4, top=5, entity=None):
        return self.history_doc, {"cached": True, "stale": False}

    def get_graph(self, key, *, nodes=25, min_answers=2, domains=10):
        return self.graph_doc, {"cached": True, "stale": False}
