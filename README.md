# AEO Clinic — AI 추천 처방전

## 1분 로컬 실행 방법

```bash
pip install -r requirements.txt
GENRANK_API_KEY=grk_... python run.py        # → http://127.0.0.1:5000
# 키 없이 화면만 미리 보기(오프라인 데모): AEO_FIXTURES_DIR=tests/fixtures python run.py
```

**라이브 배포**: https://genrank-aeo-clinic.onrender.com — 로그인 없이 첫 화면에서 실시간 실측 + 실데이터 진단 쇼케이스를 바로 볼 수 있습니다.

> 브랜드명(또는 도메인)만 넣으면 6개 AI 서비스가 우리 브랜드를 얼마나·어떻게 말하는지 **GenRank.com** 데이터로 진단하고,
> **AEO 종합 점수(100점)** · **실시간 대상 도메인 실측(GPTBot·ClaudeBot·Google-Extended·PerplexityBot 응답·HTML 텍스트 추출량·JSON-LD)** ·
> **교차 분석(공식 스펙 누락 리스크 · 유령 브랜드 격차 지수)** · **처방 코드 3종(robots.txt · llms.txt · JSON-LD)** ·
> **두 브랜드 비교(/compare)** · **개발팀 전달용 패치 티켓(Markdown·Slack)**을 처방하는 AI 검색 노출(AEO) 진단 웹앱.
>
> 데이터: **GenRank.com API v2** (한국 지수, `language=ko`) + 진단 시점 실시간 HTTP 실측 · 모든 화면에 `출처: GenRank.com` 표기
> 공모전: GenRank.com 개발·영상 공모전 2027 · 개발 트랙 (접수 2026-12-21 ~ 2027-01-11 23:59)

![AEO Clinic 소셜 카드 (og:image 1200×630)](aeo_clinic/static/og-image.png)

---

## 누구를 위한 도구인가

**“매주 월요일 오전 주간 마케팅·그로스 회의 10분 전, 자사 도메인 배포 직후 — AI 크롤러 차단 여부와 경쟁사 대비 인용 출처 변화를 확인하고, 개발자에게 넘길 패치 티켓(GitHub 이슈·Slack)을 바로 발급받는 인하우스 그로스·SEO 담당자.”**

첫 화면 최상단에 이 시나리오(`WHO · WHEN`)와 1클릭 워크플로를 배치했습니다.

1. **브랜드·도메인 입력** → GenRank.com 지수 실데이터로 즉시 진단 (첫 화면 쇼케이스는 검색·로그인 없이 바로)
2. **실시간 실측 + 교차 분석** → 지금 이 순간 GPTBot·ClaudeBot·Google-Extended·PerplexityBot으로 도메인을 직접 요청해 응답 코드·HTML 텍스트량·JSON-LD를 확인하고, GenRank 언급률·인용 출처와 교차 분석 · 경쟁사는 `/compare`로 나란히 비교
3. **패치 티켓 복사** → `robots.txt` · `llms.txt` · `JSON-LD` 처방 코드 + Before → After 점수 시뮬레이션 + 개발팀에 붙여넣을 **Markdown(GitHub 이슈)·Slack** 티켓 초안 원클릭 복사

## 화면 (실제 배포 화면, 2026-12-29)

| 첫 화면 — 실시간 실측 + 진단 쇼케이스 (데스크톱) | 두 브랜드 비교 `/compare` |
|---|---|
| ![홈 쇼케이스](docs/screenshots/home-showcase.png) | ![브랜드 비교](docs/screenshots/compare.png) |

| 진단서 — AEO 점수 · 실시간 실측 | 처방 코드 3종 (robots.txt · llms.txt · JSON-LD) |
|---|---|
| ![AEO 점수와 실시간 실측](docs/screenshots/report-score-blockers.png) | ![처방 코드](docs/screenshots/report-prescription-codes.png) |

| 개발팀 전달용 패치 티켓 (Markdown · Slack) | Before → After 예상 점수 시뮬레이터 |
|---|---|
| ![패치 티켓](docs/screenshots/report-ticket.png) | ![시뮬레이터](docs/screenshots/report-before-after-simulator.png) |

| 첫 화면 — 390px 모바일 | 진단서 — 390px 모바일 |
|---|---|
| ![390px 모바일 홈](docs/screenshots/mobile-home.png) | ![390px 모바일 진단서](docs/screenshots/mobile-report.png) |

- 스크린샷은 https://genrank-aeo-clinic.onrender.com/ · `/compare` · `/rx/쿠팡` 의 실제 배포 화면을 `scripts/capture_screenshots.py`(Playwright Headless Chromium)로 촬영했습니다 — 데스크톱 1440px, 모바일 390px 뷰포트(@2x = 780px 폭).
- 스타일: 오프화이트 종이(`#FAF9F6`) · 딥 잉크(`#141414`) · 단일 포인트 틸/그린(`#0F766E`) · 1px 헤어라인 · 모노스페이스 숫자 · 비대칭 2단 레이아웃의 **에디토리얼 / 의료 처방전 톤**. 그림자·그라데이션·이모지 아이콘·왼쪽 색 띠·균일 카드 격자를 쓰지 않습니다. 모바일은 `@media (max-width: 640px)`에서 한 열로 쌓이고 가로 스크롤이 없습니다(390px 실측 `scrollWidth == clientWidth == 390`).

---

## 이번 개선(2026-12-29 v3) — 2차 AI 심사(40.2/80) 루브릭 반영

| 2차 심사 지적 (점수) | v3에서 바꾼 것 |
|---|---|
| **독창성 0 / 데이터의 새 쓰임 3.5** — “점수·차단 원인은 GenRank 페이지에서 볼 수 있는 내용 위주, 데이터 결합의 새 사실 없음” | **실시간 도메인 실측 × GenRank 데이터 교차 결합** — 진단 시점에 AEO Clinic 서버가 대상 도메인에 `User-Agent: GPTBot · ClaudeBot · Google-Extended · PerplexityBot`으로 직접 HTTP 요청을 보내 **응답 코드·응답 크기·HTML 본문 텍스트 추출량·`<title>`·`meta description`·JSON-LD 개수(Organization/FAQPage)·robots.txt 허용 규칙·llms.txt·sitemap.xml**을 측정하고 GenRank 언급률·자사 인용률·인용 출처와 교차 분석합니다. 예: **쿠팡 — GenRank 언급률 12.1%(407/3,358회)인데 지금 실측 GPTBot HTTP 403 (Akamai) · HTML 369B ‘Access Denied’ · JSON-LD 0개 · llms.txt 403 → AI 답변 407회 중 자사 인용 10회(2.5%), 나머지 397회는 youtube.com·네이버 블로그 등 외부 출처**. **스타벅스 — GPTBot 200·llms.txt 200이지만 Organization/FAQPage JSON-LD 0개, 자사 인용 0/85회**. **토스 — GPTBot 200이지만 HTML 56.1KB에서 본문 텍스트 47자뿐인 JS 껍데기, llms.txt 404**. 첫 화면과 `/rx/<slug>`에 실측 카드로 표시하고, GenRankBot 읽기 시각·응답과 비교해 **일치/변화**까지 보여 줍니다. 추가로 자체 지표 **공식 스펙 누락 리스크(0–100)**, **유령 브랜드 격차 지수(0–100)**, **AI 엔진별 교차표(엔진 언급률 × 그 엔진 크롤러 허용 상태 × 자사 인용 없이 추정된 언급 횟수)**를 계산합니다. |
| **사용자와 문제 2** — 구체적 이용자·순간 미정의 | 첫 화면 최상단에 **`WHO · WHEN` 시나리오**(“매주 월요일 오전 주간 마케팅·그로스 회의 10분 전, 자사 도메인 배포 직후 … 인하우스 그로스·SEO 담당자”)와 **01 → 02 → 03 1클릭 워크플로**를 배치. README 첫 문단에도 동일하게 정의. |
| **디자인과 만듦새 2.5** — “AI 디자인 감점: 보라/파랑 그라데이션, 이모지 아이콘, 한쪽 색 띠 카드, 균일 카드·숫자 상자 격자, 빛나는 유리 상자”, “실제 모바일 화면 자료 부족” | CSS 전면 재작성 — `#FAF9F6` 종이 바탕 · `#141414` 딥 잉크 · 단일 포인트 `#0F766E` · 1px 헤어라인 · 모노스페이스 숫자(`ui-monospace`) · 비대칭 2단 레이아웃(왼쪽 점수 레일 0.72fr / 오른쪽 엔진·차단 원인 1.7fr). `box-shadow` 0건, `linear-gradient` 0건, 왼쪽 색 띠(`border-left: 4/6px`) 0건, 이모지 아이콘 0건(`✚`·`🎉`·`✓` 제거). 모바일 `@media (max-width: 640px)` 정비 + **390px 실제 렌더링 스크린샷** `docs/screenshots/mobile-home.png` · `mobile-report.png` 첨부. |
| **GenRank.com 연결 4.7** — “첫 화면에 브랜드별 데이터 페이지 링크가 없다” | 첫 화면 쇼케이스의 **4개 브랜드 카드(쿠팡·스타벅스·토스·올리브영 앱) 각각에 ① 브랜드 데이터 페이지(`rep.links.entity`) ② 카테고리 페이지(`rep.links.category`) ③ 질문 페이지(`rep.links.question`, `/ko-kr/q/<slug>`) 딥링크 버튼**을 직접 노출. 활성 브랜드 CTA에도 브랜드·카테고리·대표 질문 링크 3종, 쇼케이스 안에 **대표 질문 Top 3 질문별 순위 링크**, 진단서의 대표 질문 목록에도 각 질문 페이지 링크. |
| **안정성 8.5** — “README에서 실행 방법을 찾지 못함” | README **맨 위 1~8줄**에 `## 1분 로컬 실행 방법` — `pip install -r requirements.txt` · `GENRANK_API_KEY=grk_... python run.py` 를 배치. |
| **독창적 실무 기능 요구** | **두 브랜드 나란히 AI 노출 비교 `/compare`** (AEO 점수·6개 AI 엔진별 노출률·실시간 GPTBot 응답·JSON-LD·공식 스펙 누락 리스크·유령 브랜드 격차·항목별 우세 요약 + 뒤처진 브랜드의 비교 벤치마크 패치 티켓) · **개발팀 전달용 패치 티켓** (GitHub 이슈용 Markdown · Slack mrkdwn 원클릭 복사, `/rx/<slug>#ticket`). |
| **검색 노출 9** — “진단 페이지별 공유 설정 확인 안 됨” | `/rx/<slug>`마다 **고유 `og:image`** — `/rx/<slug>/og.png`(1200×630 PNG, 브랜드 이름·AEO 점수·등급·4개 구성요소, Pillow + 저장소 내 Noto Sans KR 서브셋 글꼴로 동적 렌더) + 브랜드별 `og:title`·`og:description`·`og:url`·`canonical`·`twitter:image`. |

### v2에서 이어지는 것 (1차 심사 27.0/80 반영)

- 첫 화면 실데이터 진단 쇼케이스(쿠팡·스타벅스·토스·올리브영 앱, 저장된 GenRank.com API v2 실응답 스냅샷, `?live=1` 실시간 재진단·실패 시 스냅샷 폴백)
- AEO 종합 점수(100점): AI 노출 35 + AI 엔진 커버리지 15 + 인용·신뢰 25 + 사이트 AI 접근성 25
- 핵심 차단 원인 3가지 · 처방 카드 3장 · 처방 코드 3종 자동 생성(복사/다운로드) · Before → After 예상 점수 시뮬레이터
- ‘이 진단 저장’(localStorage) + `/my` 내 진단 기록 · `/llms.txt` · `/sitemap.xml` · `/robots.txt`

---

## 무엇을 하는가

0. **첫 화면 (`/`)** — 검색·로그인 없이 바로 보이는 실제 처방전 + 실시간 실측 + 교차 분석
   - `WHO · WHEN` 시나리오 · 3단계 워크플로 · 검색창 · 예시 칩 · `쿠팡 vs 스타벅스 비교` 칩
   - **브랜드 탭 4개**(쿠팡 · 스타벅스 · 토스 · 올리브영 앱) — 각 탭에 AEO 점수
   - **AEO 종합 점수 링** + 4개 구성요소 막대 · **6개 AI 엔진별 노출률** · **GenRank.com 질문별 순위 Top 3(질문 페이지 딥링크)** · **핵심 차단 원인 3가지**
   - **실시간 실측 카드** — 지금 이 순간 대상 도메인의 GPTBot·ClaudeBot·Google-Extended·PerplexityBot 응답 코드·응답 크기, HTML 본문 텍스트 추출량·JS 껍데기 여부, `<title>`·`meta description`·JSON-LD 개수(Organization/FAQPage), robots.txt 허용 규칙, llms.txt·sitemap.xml 상태, GenRankBot 읽기와 비교(일치/변화)와 한 줄 실측 팩트·해석
   - **교차 분석 카드** — 공식 스펙 누락 리스크(0–100, robots.txt AI 허용 40 · sitemap.xml 30 · llms.txt 30, JSON-LD는 미측정 표시) · 유령 브랜드 격차 지수(0–100 = AI 노출 강도 − 공식 출처 인용 강도) · 외부 출처 의존도 · AI 엔진별 교차표
   - **GenRank.com 브랜드별 데이터 4종 카드** — 브랜드·카테고리·질문 페이지 딥링크 버튼
   - `?live=1` → GenRank API 실시간 재진단(실패 시 저장 스냅샷 자동 대체)
1. **브랜드 찾기** — `GET /search?q=브랜드명` 또는 `?domain=도메인` → 없으면 “아직 AI가 이 브랜드를 모릅니다” 카드 + 가까운 카테고리 추천
2. **진단 리포트** (`/rx/<slug>`) — AEO 점수 · 실시간 실측 · 교차 분석(+엔진별 교차표) · 핵심 차단 원인 3 · 처방 카드 3장 · 처방 코드 3종 · 시뮬레이터 · **개발팀 전달용 패치 티켓** · 6개 AI 성적표 · 4주 추이 · 경쟁 구도 · 인용 출처 · 사이트 접근성 · 대표 질문(질문 페이지 딥링크) · 다른 브랜드와 비교 링크
3. **두 브랜드 비교** (`/compare?a=브랜드A&b=브랜드B`) — 브랜드 A/B 요약 카드(브랜드·카테고리 딥링크) · **1분 요약**(항목별 우세 수, 엔진별 우세 수, 가장 큰 엔진 격차) · **항목별 비교표**(AEO 점수 · 4개 구성요소 · 4주 언급률·횟수 · 자사 사이트 인용률 · 유령 브랜드 격차 · 공식 스펙 누락 리스크 · AI 크롤러 허용 · 공식 스펙 파일 · 카테고리 순위 · **실시간 GPTBot 응답·HTML 텍스트량·JSON-LD·llms.txt**) · **AI 엔진별 노출률 비교**(6개 엔진 쌍별 막대 + 격차 %p) · 뒤처진 브랜드의 비교 벤치마크 패치 티켓. 쇼케이스 4개 브랜드는 저장 스냅샷(API 0회), 다른 브랜드는 실시간 진단.
4. **개발팀 전달용 패치 티켓** (`/rx/<slug>#ticket`) — 이 진단의 점수·차단 원인 Top 3·반영 항목 체크리스트(+점수)·패치 파일 링크·완료 기준을 그대로 옮긴 **Markdown(GitHub 이슈·지라)** / **Slack mrkdwn** 초안. `복사` 버튼으로 원클릭 복사.
5. **저장 · 주간 갱신** — ‘이 진단 저장’(localStorage) → `/my`. 진단서는 열 때마다 최신 데이터로 재계산.

### AEO 종합 점수 산출식 (자체 지표, 100점)

| 구성요소 | 배점 | 계산 |
|---|---|---|
| AI 노출 | 35 | `min(1, 4주 언급률 / 0.40) × 35` — GenRank `mentions_4w / trials_4w` |
| AI 엔진 커버리지 | 15 | `(언급된 AI 엔진 수 / 6) × 15` — matrix 셀의 `mentions > 0` |
| 인용·신뢰 | 25 | 자사 사이트 인용률 16 (`min(1, cited_answers/mentions ÷ 0.10) × 16`) + 웹사이트 연결 4 + 인용 증거 페이지 5 |
| 사이트 AI 접근성 | 25 | HTTP 200·HTTPS 5 + AI 크롤러 허용(open 1·partial 0.4 비율) 8 + robots.txt 3 + sitemap.xml 3 + llms.txt 3 + 외부 링크 3 |

등급: **A** ≥80 · **B** ≥65 · **C** ≥50 · **D** ≥35 · **E** <35

### 교차 분석 지표 (자체 지표 — GenRank.com 공식 지표 아님)

| 지표 | 정의 |
|---|---|
| **공식 스펙 누락 리스크 (0–100, 높을수록 위험)** | GenRankBot 읽기(`entity.site.reading`) 기준 — robots.txt의 AI 크롤러 허용(40) + sitemap.xml(30) + llms.txt(30) 중 빠진 가중치. JSON-LD는 GenRank API v2가 측정하지 않아 점수에서 제외하고 ‘미측정’으로 표시하며, 실시간 실측(JSON-LD 개수·Organization/FAQPage)으로 보완합니다. |
| **유령 브랜드 격차 지수 (0–100, 높을수록 격차 큼)** | `AI 노출 강도 − 공식 출처 인용 강도`. AI 노출 강도 = 4주 언급률 ÷ 40% × 100, 공식 출처 인용 강도 = 자사 사이트 인용률 ÷ 10% × 100 (각 0~100). AI가 브랜드를 말하는 힘에 비해 공식 홈페이지가 답변 근거로 인용되는 힘이 얼마나 뒤처지는지. |
| **외부 출처 의존도 (%)** | 브랜드를 언급한 답변 중 자사 사이트를 인용하지 않은 비율(상위 외부 출처 도메인·인용 횟수 표시). |
| **AI 엔진별 교차표** | 6개 AI 엔진별 언급률(matrix) × 그 엔진 크롤러의 허용 상태(reading.crawlers를 엔진→크롤러 토큰 매핑: OpenAI GPTBot·ChatGPT-User·OAI-SearchBot / Anthropic ClaudeBot·Claude-User·Claude-SearchBot / Google-Extended·Googlebot / Naver Yeti·Naver·Daum) × 자사 인용 없이 추정된 언급 횟수(엔진 언급 × 외부 의존도). 엔진별 인용 수는 API가 주지 않아 브랜드 전체 인용률을 적용한 **추정치**임을 명시. |

### 실시간 실측 (`aeo_clinic/sitecheck.py`)

진단 시점에 AEO Clinic 서버가 대상 도메인에 **직접 HTTP 요청**을 보내 확인합니다(GenRank 스냅샷과 별개).

- `User-Agent: GPTBot` · `ClaudeBot` · `Google-Extended` · `PerplexityBot` 각각으로 `https://<domain>/` GET → 상태 코드 · 응답 크기 · 응답 시간
- GPTBot이 받은 HTML에서 본문 텍스트 추출(script/style 제거) 글자 수 · **JS 껍데기 판정**(HTTP 200 + 200자 미만 + 2KB 초과) · `<title>` · `meta description` · **JSON-LD 개수/유형(Organization · FAQPage 포함)**
- `robots.txt` 상태와 4개 봇 토큰의 허용/일부 차단/차단 규칙 · `Sitemap:` 선언 여부 · `llms.txt` 상태·크기·첫 줄 · `sitemap.xml` 상태·`<loc>` 개수
- GenRankBot 읽기(`reading.status`, `read_at`)와 비교해 **일치 / 변화(GenRank 200 → 지금 403)** 표기
- 결과는 메모리 + 디스크(`AEO_CACHE_DIR/sitecheck`, 기본 TTL 30분)에 캐시하고, 앱 시작 시 쇼케이스 4개 도메인을 백그라운드에서 미리 점검합니다. `AEO_LIVE_SITE_CHECK=0`으로 끌 수 있습니다(테스트는 기본 꺼짐 → 네트워크 없이 결정적).

### 페이지별 메타태그 · 공유 카드

- 홈: `og:image` = `/static/og-image.png` (1200×630)
- **진단서(`/rx/<slug>`)**: `og:image` = **`/rx/<slug>/og.png`** — 브랜드 이름 · AEO 점수 · 등급 · 4개 구성요소 막대가 들어간 1200×630 PNG를 요청 시 동적 렌더(Pillow + `aeo_clinic/static/fonts/NotoSansKR-Bold-subset.ttf`, OFL 1.1). `og:title` = `{브랜드} AEO 진단 {점수}/100 ({등급}) — AEO Clinic`, `og:description` = 6개 AI 노출률·처방 코드·시뮬레이터 요약, `og:url`·`canonical` = `/rx/<slug>`, `og:image:alt`·`twitter:image:alt` 브랜드별 문구
- 비교(`/compare`): `canonical`·`og:url` = `/compare?a=…&b=…`, `og:title` = `{A} vs {B} — AI 검색 노출 비교`, `og:description` 브랜드별
- 모든 페이지: `og:type` · `og:site_name` · `og:locale=ko_KR` · `og:image:width/height` · `twitter:card=summary_large_image` · `twitter:title/description/image` · `WebApplication` JSON-LD
- `/robots.txt`(Sitemap·AI 크롤러 Allow) · `/llms.txt` · `/sitemap.xml`(`/` · `/compare` · 쇼케이스 진단서 4개)

### GenRank.com 연결 (딥링크)

모든 숫자 블록에 해당 GenRank.com 페이지 링크와 `출처: GenRank.com` 표기가 붙습니다. 첫 화면 **4개 브랜드 카드 각각**에 브랜드·카테고리·질문 링크가 버튼으로 바로 노출됩니다.

| 대상 | URL | 리포트 필드 |
|---|---|---|
| 브랜드 데이터 페이지 | `https://www.genrank.com/ko-kr/e/{slug}` | `rep.links.entity` |
| 카테고리 페이지 | `https://www.genrank.com/ko-kr/c/{key}` | `rep.links.category` |
| 질문 페이지 | `https://www.genrank.com/ko-kr/q/{question_slug}` | `rep.links.question` · `questions[].url` |
| AI가 인용한 출처 | `https://www.genrank.com/ko-kr/sources` | `rep.links.sources` |
| API 문서 | `https://www.genrank.com/data/api` | `rep.links.docs` |
| 질문 제안 | `https://www.genrank.com/ko-kr/proposals` | — |

## 라우트

| 라우트 | 설명 |
|---|---|
| `GET /` | 첫 화면 — WHO·WHEN 시나리오 + 실데이터 진단 쇼케이스(탭 `?demo=브랜드`, 실시간 `?live=1`) + 실시간 실측 + 교차 분석 + GenRank 브랜드·카테고리·질문 딥링크 |
| `GET /compare?a=&b=` | 두 브랜드 나란히 비교 — 요약·항목별 비교표·AI 엔진별 노출률·실시간 실측 비교·패치 티켓 (기본 쿠팡 vs 스타벅스) |
| `GET /search?q=` | 브랜드/도메인 검색 → 1건이면 `/rx/<slug>`로 이동 |
| `GET /rx/<slug>` | 진단서 — AEO 점수 · 실시간 실측 · 교차 분석 · 차단 원인 3 · 처방 카드 3 · 처방 코드 3종 · 시뮬레이터 · **패치 티켓** · 6개 AI 성적표 · 추이 · 경쟁 · 출처 · 사이트 접근성 · 질문 |
| `GET /rx/<slug>/json` | 같은 내용 + `aeo_score` · `blockers` · `simulator` · `cross_analysis` · `live_site_check` · `patch_ticket` JSON |
| `GET /rx/<slug>/og.png` | 브랜드별 공유 카드 PNG (1200×630, 동적 렌더) |
| `GET /rx/<slug>/code/robots.txt` | ① robots.txt 패치 (`?download=1` 첨부 다운로드) |
| `GET /rx/<slug>/code/llms.txt` | ② 브랜드 맞춤 llms.txt |
| `GET /rx/<slug>/code/jsonld.json` | ③ Organization + FAQPage JSON-LD (순수 JSON) |
| `GET /my` | 내 진단 기록 (브라우저 저장 목록) |
| `GET /static/og-image.png` | 기본 공유 카드 PNG 1200×630 |
| `GET /llms.txt` · `/robots.txt` · `/sitemap.xml` · `/healthz` | 사이트 메타·헬스체크 |

## 사용한 GenRank API v2 엔드포인트

| 호출 | 용도 |
|---|---|
| `GET /entities/search?q=&domain=&language=ko` | 브랜드 찾기 |
| `GET /categories?q=&language=ko` | 지수에 없을 때 가까운 카테고리 추천 |
| `GET /entities/{id}/overview?language=ko` | 핵심 지표·카테고리 순위·대표 질문(질문 slug 포함)·공동 언급·인용 출처·4주 추이·`entity.site`(읽기·크롤러·인용) |
| `GET /categories/{key}/matrix?language=ko&limit=5&pin={id}` | 6개 AI 성적표 + 상위 브랜드 비교 |
| `GET /categories/{key}/history?language=ko&weeks=4&top=5&entity={slug}` | 4주 순위 추이 |
| `GET /categories/{key}/graph?language=ko&nodes=25&min_answers=2&domains=10` | 경쟁 구도(공동 언급) · 인용 출처 흐름 |
| `GET /runs?language=ko` | (스모크 테스트) 최신 에디션 상태 |

### 한도 보호 (API 쿼터)

- 기본(공모전 참가 키): 분당 30 · 하루 1,000 · 한 달 10,000건 (2027-01-19까지)
- 앱은 요청을 **디스크 캐시**(`var/cache/`, ETag + `If-None-Match`, 기본 TTL 6시간)에 보관하고, 분당 요청 수를 스스로 제한(`GENRANK_MINUTE_LIMIT`, 기본 30)합니다.
- 첫 화면 쇼케이스는 저장된 실데이터 스냅샷을 먼저 사용해 GenRank API 호출 0회. `?live=1`만 실시간 5회 호출 후 실패 시 스냅샷 대체.
- 실시간 실측은 GenRank API를 쓰지 않고 대상 도메인에만 직접 요청하며 30분 캐시합니다.
- 새 진단 1건 = 검색 1회 + overview 1 + matrix 1 + history 1 + graph 1 ≈ **최대 5회** (캐시 히트 시 0회). 처방 코드·점수·시뮬레이터·티켓·OG 이미지는 추가 호출 없음.
- 429/503 응답은 오류 페이지에서 `Retry-After` 안내로 보여 줍니다.

## 실행 방법 (상세)

```bash
git clone https://github.com/yuni-builds/genrank-aeo-clinic.git
cd genrank-aeo-clinic
python3 -m venv .venv && source .venv/bin/activate   # 선택
pip install -r requirements.txt

cp .env.example .env        # 그리고 .env 에 GENRANK_API_KEY=grk_... 입력 (또는 환경변수)
python run.py               # http://127.0.0.1:5000
```

- 키 발급: https://www.genrank.com/api-key (Google 로그인 → 무료 발급, 1회만 표시)
- **키는 절대 커밋하지 않습니다.** `.gitignore`에 `.env`·`var/` 포함, `.env.example`만 저장소에 둡니다.
- 키 없이 화면만 미리 보기(오프라인 데모): `AEO_FIXTURES_DIR=tests/fixtures python run.py` — 표본 픽스처로 배포 화면 전체를 렌더링합니다.
- 환경변수: `GENRANK_API_KEY` · `GENRANK_API_BASE` · `GENRANK_SITE_BASE` · `GENRANK_LANGUAGE` · `GENRANK_MINUTE_LIMIT` · `AEO_CACHE_DIR` · `AEO_CACHE_TTL` · `AEO_LIVE_SITE_CHECK`(기본 1, 0이면 실시간 실측 끔) · `AEO_SITE_CHECK_TTL`(기본 1800초) · `FLASK_SECRET_KEY`
- 배포 예시: `gunicorn -w 2 -b 0.0.0.0:$PORT 'aeo_clinic.app:create_app()'` (환경변수 `GENRANK_API_KEY` 설정)
- `og-image.png` 재생성: `python scripts/generate_og_image.py --fonts /path/to/NotoSansKR` (Noto Sans KR 글꼴 필요)

### 스모크 테스트 (실제 API 호출)

```bash
export GENRANK_API_KEY=...            # 또는 .env
python scripts/smoke_test.py 쿠팡
```

## 테스트

```bash
python3 -m unittest discover -s tests -v      # 71개
# 또는
pytest -q
```

- `tests/fixtures/*.json` — API v2 OpenAPI 스키마에 맞춘 표본 응답
- `tests/test_aeo_clinic.py` — 진단 계산 · 처방 규칙 3장 · 라우팅/렌더링 · 딥링크 인코딩
- `tests/test_improvements.py` — AEO 점수 · 차단 원인 3 · 시뮬레이터 · 처방 코드 3종 · 쇼케이스 스냅샷 · OG 메타 · 코드 다운로드 · `/my`·`/llms.txt`·`/sitemap.xml`
- `tests/test_v3.py` — **교차 분석**(공식 스펙 누락 리스크·유령 브랜드 격차·엔진별 교차표·JSON-LD 미측정) · **실시간 실측**(robots 파서·텍스트 추출·실측 팩트 결합·FakeChecker 주입 렌더) · **`/compare`**(비교표·우세 판정·폴백·실시간 실측 행) · **패치 티켓**(Markdown·Slack) · **브랜드별 OG 이미지**(1200×630, 브랜드별 상이) · **질문·브랜드·카테고리 딥링크** · **디자인 가드**(640px 브레이크포인트·팔레트·그림자/그라데이션/왼쪽 색 띠/이모지 0건) · README 상단 실행법 · 390px 모바일 스크린샷 존재·폭

## 프로젝트 구조

```
genrank-aeo-clinic/
├── run.py                      # 로컬 실행 (Flask)
├── requirements.txt            # Flask · requests · gunicorn · Pillow (브랜드별 OG 렌더)
├── Procfile                    # 배포 시작 명령 (gunicorn)
├── render.yaml                 # Render 무료 Web Service 블루프린트
├── aeo_clinic/
│   ├── app.py                  # 라우트: /, /compare, /search, /rx/<slug>, /json, /og.png, /code/<kind>, /my, /llms.txt, /robots.txt, /sitemap.xml, /healthz
│   ├── genrank.py              # GenRank API v2 클라이언트 (캐시·ETag·분당 보호·딥링크 URL: e/ c/ q/)
│   ├── diagnosis.py            # 원본 응답 → 진단 리포트 계산 (사이트 감사·질문 URL 포함)
│   ├── prescription.py         # 처방 카드 3장 규칙
│   ├── scoring.py              # AEO 종합 점수(100점) · 핵심 차단 원인 3 · Before→After 시뮬레이터
│   ├── prescription_code.py    # 처방 코드 3종 생성 (robots.txt · llms.txt · JSON-LD)
│   ├── cross.py                # 교차 분석: 공식 스펙 누락 리스크 · 유령 브랜드 격차 · AI 엔진별 교차표
│   ├── sitecheck.py            # 실시간 대상 도메인 실측 (4개 AI 크롤러 UA·robots·llms·sitemap·JSON-LD·텍스트 추출)
│   ├── compare.py              # 두 브랜드 비교 계산 (/compare)
│   ├── ticket.py               # 개발팀 전달용 패치 티켓 (Markdown · Slack)
│   ├── og.py                   # 진단서별 og:image 동적 렌더 (1200×630 PNG)
│   ├── bundle.py               # raw → 리포트·점수·코드·교차 분석 묶음
│   ├── showcase.py             # 첫 화면 쇼케이스 로더 (스냅샷/실시간/폴백 + 실측 + 딥링크)
│   ├── fixtures.py             # 오프라인 데모용 FixtureClient
│   ├── data/showcase/*.json    # 대표 브랜드 4개 실데이터 스냅샷 (출처: GenRank.com, 2026-12-29)
│   ├── templates/              # base · index · _live_card · report · compare · search · not_found · error · my
│   └── static/
│       ├── style.css           # 에디토리얼 스타일 · @media (max-width: 960px / 640px)
│       ├── app.js              # 복사 버튼 · 시뮬레이터 · 진단 저장/내 기록
│       ├── og-image.png        # 기본 공유 카드 1200×630
│       └── fonts/NotoSansKR-Bold-subset.ttf (+ OFL.txt)  # og:image 동적 렌더용 한글 글꼴 서브셋 (OFL 1.1)
├── docs/screenshots/           # 홈·비교·진단서·코드·시뮬레이터 + mobile-home.png · mobile-report.png (390px)
├── scripts/generate_og_image.py  # 기본 og-image 생성 (Pillow + Noto Sans KR)
├── scripts/smoke_test.py       # 실제 API 연결 스모크 테스트
└── tests/                      # unittest + fixtures (71 tests)
```

## 배포 (무료 티어)

저장소에 `Procfile`과 `render.yaml`을 포함해 두었습니다. **Render 무료 Web Service**(GitHub 저장소 연결 → Blueprint 또는 Web Service 생성)로 바로 배포할 수 있습니다. `main` push 시 자동 재배포됩니다.

| 항목 | 값 |
|---|---|
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn -w 2 -b 0.0.0.0:$PORT 'aeo_clinic.app:create_app()'` |
| 필수 환경변수 | `GENRANK_API_KEY` (GenRank.com API v2 키 — 서버에서만 보관) |
| 권장 환경변수 | `FLASK_SECRET_KEY` (임의의 긴 문자열), `AEO_CACHE_DIR=/tmp/aeo-cache` (무료 인스턴스는 파일 시스템이 임시) |
| 선택 환경변수 | `AEO_LIVE_SITE_CHECK=1`(기본), `AEO_SITE_CHECK_TTL=1800` |

무료 티어 참고(2026-12 기준): Render 무료는 **750 인스턴스 시간/월 · 512MB RAM · 0.1 CPU**, 15분 유휴 시 슬립(첫 요청 깨어나기 약 1분), 카드 등록 없이 사용 가능합니다. `ProxyFix`를 적용해 프록시 뒤에서도 `og:image` 절대 URL이 `https://`로 생성됩니다.

## 다음 단계 (로드맵)

- [x] GitHub 공개 저장소 + README에 AI 도구 사용 범위·`출처: GenRank.com` 표기·실행/테스트 방법 정리
- [x] 배포 URL 확보 (Render 무료 Web Service)
- [x] 첫 화면 실데이터 진단 쇼케이스 + 브랜드 전환 탭
- [x] AEO 종합 점수(100점) · 핵심 차단 원인 3가지
- [x] 처방 코드 3종 자동 생성(robots.txt · llms.txt · JSON-LD) + 복사/다운로드
- [x] Before → After 예상 점수 시뮬레이터
- [x] OG 이미지(1200×630) · 페이지별 공유 메타 · twitter card · llms.txt · sitemap
- [x] 진단 저장 · 내 진단 기록(`/my`) · 주간 갱신 안내
- [x] 1차 AI 심사(27.0/80) 피드백 반영 재제출 → 2차 40.2/80
- [x] v3: 실시간 도메인 실측 × GenRank 교차 분석 · `/compare` · 패치 티켓 · 브랜드별 OG · 질문 딥링크 · 에디토리얼 디자인 · 390px 모바일 스크린샷 · README 최상단 실행법
- [ ] 시연 영상 갱신 (v2 화면 기준 → v3 화면 기준)

## AI 도구 사용 범위 (공모전 규칙 고지)

GenRank.com 공모전 규칙("AI 도구를 썼다면 출처와 쓴 범위를 적습니다 — 적으면 직접 만든 작품으로 인정")에 따라 아래와 같이 고지합니다.

| 구분 | 내용 |
|---|---|
| 사용한 AI 도구 | **Claude(Anthropic)** 기반 코딩 어시스턴트 — Pickle (사용자의 1:1 AI 비서) |
| AI가 한 범위 | 이 저장소의 코드·문서 작성 전반: Flask 앱(`aeo_clinic/app.py`), GenRank API v2 클라이언트(`genrank.py`), 진단·처방 로직(`diagnosis.py`·`prescription.py`), AEO 점수·시뮬레이터(`scoring.py`), 처방 코드 생성(`prescription_code.py`), 교차 분석(`cross.py`), 실시간 도메인 실측(`sitecheck.py`), 비교(`compare.py`), 패치 티켓(`ticket.py`), 브랜드별 OG 렌더(`og.py`), 쇼케이스(`showcase.py`), HTML 템플릿·CSS·JS, 단위 테스트·표본 픽스처(`tests/`), 스크린샷 촬영 스크립트, 이 README 초안 |
| 사람이 한 범위 | 서비스 아이디어·기획 선택, GenRank.com 공모전 참가 등록(개발 트랙·참가 번호 1016)과 API v2 키 발급, 실제 API 응답(쿠팡 등)으로 결과 검증, 최종 검토·제출 |
| 참고한 공개 자료 | GenRank.com 공개 API v2 문서 `https://www.genrank.com/api/v2/docs.md`(v2.13.1) 및 OpenAPI 3.1 스펙 `https://www.genrank.com/api/v2/docs`, `aeo_clinic/data/showcase/*.json`은 같은 API의 실제 응답(2026-12-29) |
| 외부 라이브러리 | Python 3.12 표준 라이브러리, Flask, requests, gunicorn, Pillow(브랜드별 og:image 렌더), fontTools(개발 시 글꼴 서브셋 생성용) |
| 글꼴 | Noto Sans KR Bold 서브셋(한글 음절·라틴·기호) — SIL Open Font License 1.1, `aeo_clinic/static/fonts/OFL.txt` |
| 데이터 출처 | **출처: GenRank.com** — AI 노출 데이터는 GenRank.com API v2 응답이며, 모든 화면에 `출처: GenRank.com` 표기. 실시간 실측값은 진단 시점에 AEO Clinic 서버가 대상 도메인에 직접 보낸 HTTP 요청 결과임을 화면에 명시 |

- 비율(%)·AEO 종합 점수·공식 스펙 누락 리스크·유령 브랜드 격차 지수는 API가 제공한 횟수(counts)와 실측값으로 이 앱이 계산한 값이며 GenRank.com의 공식 지표가 아닙니다.
- API 키(`GENRANK_API_KEY`)는 저장소에 포함하지 않습니다(`.env`·환경변수로만 주입).
- 데이터·표현 규칙: GenRank.com 공개 API 문서의 이용약관(Terms of Service §3)과 출처 표기 규칙을 따릅니다.
