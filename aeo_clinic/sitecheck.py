"""실시간 대상 도메인 직접 점검 — GenRank.com API 밖의 '지금 이 순간' 실측 데이터.

GenRank.com API v2는 GenRankBot이 언제 읽었는지(예: reading.read_at) 스냅샷으로 보여 주지만,
이 모듈은 진단을 요청한 **지금** AEO Clinic 서버가 대상 도메인에 직접 HTTP 요청을 보내 확인한다.

  · User-Agent: GPTBot / ClaudeBot / Google-Extended / PerplexityBot 으로 홈페이지 응답 코드·응답 크기·시간
  · GPTBot이 받은 HTML에서 본문 텍스트 추출량(글자 수) · <title> · <meta name=description> · JSON-LD 개수/유형
    (Organization · FAQPage 포함 여부), JS 껍데기 HTML 판정
  · robots.txt 응답과 4개 봇 토큰의 허용/차단 규칙, Sitemap: 선언 여부
  · llms.txt 응답(존재·크기·첫 줄), sitemap.xml 응답(존재·<loc> 개수)

결과는 메모리 + 디스크(`AEO_CACHE_DIR/sitecheck`)에 TTL(기본 30분) 동안 캐시한다.
AEO_LIVE_SITE_CHECK=0 이면 꺼진다(테스트 기본값은 꺼짐).
"""

from __future__ import annotations

import hashlib
import html as html_lib
import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import requests

log = logging.getLogger(__name__)

KST = timezone(timedelta(hours=9))

BOT_UAS: list[dict] = [
    {
        "token": "gptbot",
        "label": "GPTBot",
        "service": "ChatGPT (OpenAI)",
        "ua": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.2; +https://openai.com/gptbot",
    },
    {
        "token": "claudebot",
        "label": "ClaudeBot",
        "service": "Claude (Anthropic)",
        "ua": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ClaudeBot/1.0; +claudebot@anthropic.com",
    },
    {
        "token": "google-extended",
        "label": "Google-Extended",
        "service": "Gemini · Google AI 개요",
        "ua": "Mozilla/5.0 (compatible; Google-Extended/1.0; +http://www.google.com/bot.html)",
    },
    {
        "token": "perplexitybot",
        "label": "PerplexityBot",
        "service": "Perplexity",
        "ua": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot",
    },
]

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
_DESC_RE1 = re.compile(r'<meta[^>]+name=["\']description["\'][^>]*content=["\'](.*?)["\']', re.S | re.I)
_DESC_RE2 = re.compile(r'<meta[^>]+content=["\'](.*?)["\'][^>]+name=["\']description["\']', re.S | re.I)
_LD_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I
)
_SCRIPT_STYLE_RE = re.compile(r"<script.*?</script>|<style.*?</style>|<noscript.*?</noscript>", re.S | re.I)
_TAG_RE = re.compile(r"<[^>]+>")


def normalize_domain(value: str | None) -> str:
    """'https://www.coupang.com/path' → 'coupang.com' (소문자, www. 제거)."""
    raw = (value or "").strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "https://" + raw
    try:
        host = urlsplit(raw).hostname or ""
    except ValueError:
        host = ""
    host = host.lower().strip(".")
    if host.startswith("www."):
        host = host[4:]
    return host


def _short(text: str, limit: int = 120) -> str:
    t = " ".join(str(text or "").split())
    return t if len(t) <= limit else t[: limit - 1] + "…"


def extract_text(html: str) -> str:
    body = _SCRIPT_STYLE_RE.sub(" ", html or "")
    text = _TAG_RE.sub(" ", body)
    text = html_lib.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def parse_robots(text: str) -> dict:
    """robots.txt → {rules: {token: allow|disallow|partial}, sitemap_declared: bool}.

    그룹별로 모은 뒤 토큰마다: 전체 차단(Disallow: /) → disallow,
    경로 일부 차단 → partial, 루트 허용(Allow: /) → allow, 규칙 없음 → unspecified.
    """
    rules: dict[str, str] = {}
    sitemap = False
    state: dict[str, dict[str, bool]] = {}
    current_agents: list[str] = []
    in_rules = False

    def touch(tok: str) -> dict[str, bool]:
        return state.setdefault(tok, {"disallow_all": False, "disallow_paths": False, "allow_root": False, "saw_any": False})

    for raw_line in (text or "").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip().lower()
        val = val.strip()
        if key == "sitemap":
            sitemap = True
            continue
        if key == "user-agent":
            token = val.lower().strip()
            if in_rules:
                current_agents = []
                in_rules = False
            if token and token not in current_agents:
                current_agents.append(token)
            continue
        if key in ("allow", "disallow"):
            in_rules = True
            for tok in current_agents or ["*"]:
                st = touch(tok)
                st["saw_any"] = True
                if key == "disallow":
                    if val in ("/", "/*"):
                        st["disallow_all"] = True
                    elif val:
                        st["disallow_paths"] = True
                elif key == "allow" and val in ("/", "/*"):
                    st["allow_root"] = True

    for tok, st in state.items():
        if st["disallow_all"]:
            rules[tok] = "disallow"
        elif st["disallow_paths"]:
            rules[tok] = "partial"
        elif st["allow_root"]:
            rules[tok] = "allow"
        elif st["saw_any"]:
            # 빈 Disallow: (아무것도 막지 않음) → 전체 허용
            rules[tok] = "allow"
    return {"rules": rules, "sitemap_declared": sitemap}


def _rule_for(rules: dict, token: str) -> str:
    tok = token.lower()
    if tok in rules:
        return rules[tok]
    star = rules.get("*")
    if star:
        return star
    return "unspecified"


def _fetch(url: str, ua: str, timeout: tuple[float, float] = (4.0, 8.0), max_bytes: int = 400_000) -> dict:
    started = time.monotonic()
    headers = {
        "User-Agent": ua,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
    }
    try:
        resp = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
        content = resp.content[:max_bytes]
        return {
            "ok": True,
            "status": resp.status_code,
            "bytes": len(resp.content),
            "final_url": resp.url,
            "server": resp.headers.get("server") or "",
            "content_type": resp.headers.get("content-type") or "",
            "text": content.decode(resp.encoding or "utf-8", errors="replace"),
            "ms": int((time.monotonic() - started) * 1000),
            "error": None,
        }
    except requests.RequestException as exc:
        return {
            "ok": False,
            "status": None,
            "bytes": 0,
            "final_url": url,
            "server": "",
            "content_type": "",
            "text": "",
            "ms": int((time.monotonic() - started) * 1000),
            "error": f"{type(exc).__name__}: {str(exc)[:120]}",
        }


def _extract_html_facts(html: str) -> dict:
    title_m = _TITLE_RE.search(html or "")
    title = html_lib.unescape(title_m.group(1)).strip() if title_m else ""
    desc_m = _DESC_RE1.search(html or "") or _DESC_RE2.search(html or "")
    meta_desc = bool(desc_m and desc_m.group(1).strip())
    text = extract_text(html or "")
    ld_types: list[str] = []
    ld_blocks = _LD_RE.findall(html or "")
    has_org = False
    has_faq = False
    for block in ld_blocks:
        try:
            data = json.loads(block)
        except ValueError:
            ld_types.append("invalid")
            continue

        def walk(node):
            nonlocal has_org, has_faq
            if isinstance(node, dict):
                t = node.get("@type")
                if t:
                    vals = t if isinstance(t, list) else [t]
                    for v in vals:
                        if isinstance(v, str):
                            ld_types.append(v)
                            if v.lower() == "organization":
                                has_org = True
                            if v.lower() == "faqpage":
                                has_faq = True
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(data)
    return {
        "title": _short(title, 90),
        "meta_description": meta_desc,
        "text_chars": len(text),
        "text_preview": _short(text, 120),
        "jsonld_count": len(ld_blocks),
        "jsonld_types": sorted(set(ld_types))[:8],
        "has_organization": has_org,
        "has_faq": has_faq,
    }


def _verdict_for(result: dict) -> tuple[str, str]:
    bots = result["bots"]
    home = result["home"]
    gpt = next((b for b in bots if b["token"] == "gptbot"), bots[0] if bots else None)
    robot_blocked = [b["label"] for b in bots if b.get("robots_rule") == "disallow"]
    blocked = [b for b in bots if b["verdict"] == "blocked"]
    if home.get("status") is None and not any(b["status"] for b in bots):
        return "unreachable", "실시간 요청 실패 — 사이트에 연결하지 못함"
    if robot_blocked:
        return "robots_blocked", f"robots.txt가 AI 크롤러 차단 ({', '.join(robot_blocked)})"
    if blocked and (gpt and gpt["verdict"] == "blocked" or len(blocked) == len(bots)):
        st = gpt["status"] if gpt else blocked[0]["status"]
        return "blocked", f"AI 크롤러 차단 — GPTBot HTTP {st}"
    if home.get("js_shell"):
        return "js_shell", f"JS 빈 HTML — AI 크롤러가 본문을 못 읽음 (텍스트 {home.get('text_chars', 0)}자)"
    if blocked:
        return "partial_blocked", f"일부 AI 크롤러 차단 ({len(blocked)}/{len(bots)}곳)"
    if home.get("jsonld_count", 0) == 0:
        return "no_structured", "응답 200이지만 Organization/FAQPage JSON-LD 0개 — 공식 구조화 스펙 없음"
    if not result["llms"]["exists"]:
        return "no_llms", "응답 200 · JSON-LD 있음 · llms.txt 없음"
    return "ok", "AI 크롤러 정상 접근 · llms.txt·JSON-LD 확인"


class SiteChecker:
    """대상 도메인 실시간 점검기 (메모리+디스크 캐시)."""

    def __init__(self, cache_dir: str | Path | None = None, ttl: int = 1800, timeout: tuple[float, float] = (4.0, 8.0)):
        self.ttl = max(30, int(ttl))
        self.timeout = timeout
        self.mem: dict[str, dict] = {}
        self.lock = threading.Lock()
        self.domain_locks: dict[str, threading.Lock] = {}
        self.cache_dir = Path(cache_dir) if cache_dir else None
        if self.cache_dir:
            try:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
            except OSError:
                self.cache_dir = None

    # ------------------------------------------------------------------ cache
    def _disk_path(self, domain: str) -> Path | None:
        if not self.cache_dir:
            return None
        key = hashlib.sha1(domain.encode("utf-8")).hexdigest()[:16]
        return self.cache_dir / f"{key}.json"

    def _cached(self, domain: str) -> dict | None:
        now = time.time()
        with self.lock:
            entry = self.mem.get(domain)
            if entry and now - entry["stored_at"] < self.ttl:
                return entry["data"]
        path = self._disk_path(domain)
        if path and path.is_file():
            try:
                entry = json.loads(path.read_text(encoding="utf-8"))
                if now - float(entry.get("stored_at", 0)) < self.ttl:
                    with self.lock:
                        self.mem[domain] = entry
                    return entry["data"]
            except (OSError, ValueError):
                return None
        return None

    def _store(self, domain: str, data: dict) -> None:
        entry = {"stored_at": time.time(), "data": data}
        with self.lock:
            self.mem[domain] = entry
        path = self._disk_path(domain)
        if path:
            try:
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
                tmp.replace(path)
            except OSError:
                pass

    def _domain_lock(self, domain: str) -> threading.Lock:
        with self.lock:
            lock = self.domain_locks.get(domain)
            if lock is None:
                lock = threading.Lock()
                self.domain_locks[domain] = lock
            return lock

    # ------------------------------------------------------------------ check
    def check(self, website: str | None) -> dict | None:
        domain = normalize_domain(website)
        if not domain:
            return None
        cached = self._cached(domain)
        if cached is not None:
            return cached
        with self._domain_lock(domain):
            cached = self._cached(domain)
            if cached is not None:
                return cached
            try:
                data = self._run(domain)
            except Exception:  # noqa: BLE001 — 실측 실패가 페이지를 막지 않게
                log.exception("site check failed: %s", domain)
                return None
            self._store(domain, data)
            return data

    def _run(self, domain: str) -> dict:
        base = f"https://{domain}"
        tasks: dict[str, tuple[str, str]] = {}
        for bot in BOT_UAS:
            tasks[f"bot:{bot['token']}"] = (f"{base}/", bot["ua"])
        tasks["robots"] = (f"{base}/robots.txt", BROWSER_UA)
        tasks["llms"] = (f"{base}/llms.txt", BROWSER_UA)
        tasks["sitemap"] = (f"{base}/sitemap.xml", BROWSER_UA)
        tasks["browser"] = (f"{base}/", BROWSER_UA)

        results: dict[str, dict] = {}
        with ThreadPoolExecutor(max_workers=min(8, len(tasks))) as pool:
            futs = {pool.submit(_fetch, url, ua, self.timeout): key for key, (url, ua) in tasks.items()}
            for fut in futs:
                key = futs[fut]
                try:
                    results[key] = fut.result()
                except Exception as exc:  # noqa: BLE001
                    results[key] = {"ok": False, "status": None, "bytes": 0, "text": "", "error": str(exc), "ms": 0}

        home_res = results.get("bot:gptbot") or results.get("browser") or {}
        home_html = home_res.get("text") or ""
        facts = _extract_html_facts(home_html)
        html_status = home_res.get("status")
        js_shell = bool(
            html_status == 200
            and facts["text_chars"] < 200
            and (home_res.get("bytes") or 0) > 2000
        )
        home = {
            "status": html_status,
            "final_url": home_res.get("final_url"),
            "bytes": home_res.get("bytes") or 0,
            "server": home_res.get("server") or "",
            "ms": home_res.get("ms"),
            "error": home_res.get("error"),
            "js_shell": js_shell,
            **facts,
        }

        robots_res = results.get("robots") or {}
        robots_text = robots_res.get("text") if robots_res.get("status") == 200 else ""
        parsed_robots = parse_robots(robots_text or "")
        robots_exists = bool(robots_res.get("status") == 200 and robots_text)
        robots_info = {
            "status": robots_res.get("status"),
            "exists": robots_exists,
            "bytes": robots_res.get("bytes") or 0,
            "sitemap_declared": bool(parsed_robots["sitemap_declared"]),
            "rules": {b["token"]: _rule_for(parsed_robots["rules"], b["token"]) for b in BOT_UAS},
            "rule_labels": {},
            "preview": _short(robots_text or "", 160),
        }
        rule_ko = {"allow": "허용", "disallow": "차단", "partial": "일부 차단", "unspecified": "규칙 없음"}
        robots_info["rule_labels"] = {k: rule_ko.get(v, v) for k, v in robots_info["rules"].items()}

        llms_res = results.get("llms") or {}
        llms_exists = bool(llms_res.get("status") == 200 and (llms_res.get("bytes") or 0) > 0 and "html" not in (llms_res.get("content_type") or "").lower())
        first_line = ""
        if llms_exists:
            for line in (llms_res.get("text") or "").splitlines():
                if line.strip():
                    first_line = _short(line, 100)
                    break
        llms_info = {
            "status": llms_res.get("status"),
            "exists": llms_exists,
            "bytes": llms_res.get("bytes") or 0 if llms_exists else 0,
            "preview": first_line,
        }

        sm_res = results.get("sitemap") or {}
        sm_text = sm_res.get("text") or ""
        sm_exists = bool(sm_res.get("status") == 200 and ("<urlset" in sm_text or "<sitemapindex" in sm_text))
        sm_urls = len(re.findall(r"<loc>", sm_text)) if sm_exists else 0
        sitemap_info = {
            "status": sm_res.get("status"),
            "exists": sm_exists,
            "bytes": (sm_res.get("bytes") or 0) if sm_exists else 0,
            "urls": sm_urls,
            "is_index": "<sitemapindex" in sm_text if sm_exists else False,
        }

        bots: list[dict] = []
        for bot in BOT_UAS:
            r = results.get(f"bot:{bot['token']}") or {}
            st = r.get("status")
            err = r.get("error")
            if err:
                verdict, verdict_label = "error", f"요청 실패 ({err.split(':')[0]})"
            elif st in (401, 403, 429, 503):
                verdict, verdict_label = "blocked", f"차단 (HTTP {st})"
            elif st and 200 <= st < 300:
                verdict, verdict_label = "ok", f"정상 (HTTP {st})"
            elif st and 300 <= st < 400:
                verdict, verdict_label = "redirect", f"리다이렉트 (HTTP {st})"
            else:
                verdict, verdict_label = "error", f"HTTP {st if st is not None else '—'}"
            bots.append({
                "token": bot["token"],
                "label": bot["label"],
                "service": bot["service"],
                "status": st,
                "bytes": r.get("bytes") or 0,
                "ms": r.get("ms"),
                "verdict": verdict,
                "verdict_label": verdict_label,
                "robots_rule": robots_info["rules"].get(bot["token"], "unspecified"),
                "robots_rule_label": robots_info["rule_labels"].get(bot["token"], "—"),
            })

        checking = datetime.now(KST)
        result: dict[str, Any] = {
            "domain": domain,
            "url": f"https://{domain}/",
            "checked_at": checking.isoformat(timespec="seconds"),
            "checked_at_label": checking.strftime("%Y-%m-%d %H:%M KST"),
            "home": home,
            "bots": bots,
            "robots": robots_info,
            "llms": llms_info,
            "sitemap": sitemap_info,
            "browser": {
                "status": (results.get("browser") or {}).get("status"),
                "bytes": (results.get("browser") or {}).get("bytes") or 0,
            },
        }
        vkey, vlabel = _verdict_for(result)
        result["verdict"] = {"key": vkey, "label": vlabel}
        return result


# ------------------------------------------------------------------ live block
def build_live_block(live: dict | None, report: dict, cross: dict | None = None) -> dict | None:
    """실시간 실측 결과 + GenRank 데이터 → 화면용 '실측 팩트' 블록."""
    if not live:
        return None
    sa = report.get("site_audit") or {}
    sc = report.get("score") or {}
    ent = report.get("entity") or {}
    name = ent.get("name") or "이 브랜드"
    home = live.get("home") or {}
    bots = live.get("bots") or []
    gpt = next((b for b in bots if b["token"] == "gptbot"), bots[0] if bots else None)
    rate = sc.get("inclusion_rate_4w")
    mentions = sc.get("mentions_4w")
    trials = sc.get("trials_4w")
    cited = sa.get("cited_answers")
    genrank_status = sa.get("status")
    live_status = home.get("status")
    ext_top = ((cross or {}).get("external") or {}).get("top") or []
    top_src = f"{ext_top[0]['domain']}({ext_top[0]['answers']}회)" if ext_top else "외부 출처"

    rate_txt = f"{float(rate) * 100:.1f}%" if rate is not None else "—"
    cite_txt = (
        f"{int(cited)}/{int(mentions)}회({(float(cited) / float(mentions) * 100):.1f}%)"
        if cited is not None and mentions
        else "0회"
    )

    if gpt and gpt["status"] is not None:
        bot_txt = f"{gpt['label']} HTTP {gpt['status']}"
    else:
        bot_txt = "AI 크롤러 응답 없음"

    if home.get("js_shell"):
        html_txt = f"HTML {home.get('bytes', 0) / 1024:.1f}KB에서 본문 텍스트 {home.get('text_chars', 0)}자(JS 껍데기)"
    elif home.get("status") and 200 <= home["status"] < 300:
        html_txt = f"HTML 본문 텍스트 {home.get('text_chars', 0):,}자"
    else:
        html_txt = f"HTML {home.get('bytes', 0):,}B" + (f" · 제목 ‘{home.get('title')}’" if home.get("title") else "")

    jsonld_txt = (
        f"JSON-LD {home.get('jsonld_count', 0)}개"
        + ("(Organization" if home.get("has_organization") else "(Organization 없음")
        + ("·FAQPage)" if home.get("has_faq") else "·FAQPage 없음)")
    )
    llms = live.get("llms") or {}
    llms_txt = f"llms.txt HTTP {llms.get('status') if llms.get('status') is not None else '—'}" + (
        f"({llms.get('bytes', 0):,}B)" if llms.get("exists") else ""
    )

    fact = (
        f"GenRank.com 언급률 {rate_txt}(언급 {int(mentions) if mentions is not None else 0:,}/{int(trials) if trials is not None else 0:,}회) · "
        f"지금 실측({live.get('checked_at_label')}): {bot_txt} · {html_txt} · {jsonld_txt} · {llms_txt} — 자사 사이트 인용 {cite_txt}"
    )

    vkey = (live.get("verdict") or {}).get("key")
    if vkey == "blocked":
        implication = (
            f"AI 크롤러가 공식 페이지를 지금 읽지 못합니다(HTTP {gpt['status'] if gpt else '—'}). "
            f"그래서 AI의 ‘{name}’ 설명은 공식 사이트가 아니라 {top_src} 같은 외부 출처를 근거로 만들어집니다."
        )
    elif vkey == "robots_blocked":
        implication = (
            "robots.txt가 AI 크롤러를 막고 있어, 응답이 200이어도 AI가 공식 페이지를 정식 경로로 읽지 않습니다."
        )
    elif vkey == "js_shell":
        implication = (
            f"응답은 200이지만 HTML에서 추출되는 본문이 {home.get('text_chars', 0)}자뿐인 JS 껍데기입니다. "
            f"JS를 실행하지 않는 AI 크롤러는 사실상 이 페이지를 읽지 못해 {top_src} 등 외부 출처가 계속 인용됩니다."
        )
    elif vkey == "no_structured":
        implication = (
            f"AI 크롤러는 페이지를 읽을 수 있지만 Organization/FAQPage JSON-LD가 0개라 공식 스펙이 없습니다. "
            f"자사 사이트 인용은 {cite_txt}에 머물고 {top_src} 등 외부 출처가 근거를 점유합니다."
        )
    elif vkey in ("no_llms", "ok"):
        implication = (
            f"AI 크롤러 접근은 열려 있습니다(GPTBot HTTP {gpt['status'] if gpt else '—'}). "
            f"남은 과제는 공식 스펙과 콘텐츠로 인용을 늘리는 것입니다 (자사 사이트 인용 {cite_txt})."
        )
    else:
        implication = live["verdict"].get("label", "")

    if sa.get("has_reading") and genrank_status is not None and live_status is not None:
        same = int(genrank_status) == int(live_status)
        diff_note = (
            f"GenRankBot 읽기({(sa.get('read_at') or '')[:10]}): HTTP {genrank_status} ↔ "
            f"지금 실측({live.get('checked_at_label')}): HTTP {live_status} — "
            + ("일치" if same else f"변화 (GenRank {genrank_status} → 지금 {live_status})")
        )
        match = same
    elif not sa.get("present"):
        diff_note = "GenRank.com에 공식 홈페이지가 연결되지 않아 비교할 GenRank 읽기 기록이 없습니다."
        match = None
    else:
        diff_note = "GenRankBot 읽기 기록이 없어 실측만 표시합니다."
        match = None

    return {
        **live,
        "fact": fact,
        "implication": implication,
        "genrank_status": genrank_status,
        "matches_genrank": match,
        "diff_note": diff_note,
        "gpt_bot": gpt,
    }
