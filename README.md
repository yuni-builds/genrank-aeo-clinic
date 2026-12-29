# AEO Clinic — AI 추천 처방전

> 브랜드명(또는 도메인)만 넣으면 **6개 AI 서비스가 우리 브랜드를 얼마나·어떻게 말하는지** 진단하고,
> **AEO 종합 점수(100점)** · **핵심 차단 원인 3가지** · **바로 붙여넣는 처방 코드 3종**(robots.txt · llms.txt · JSON-LD) ·
> **Before → After 예상 점수 시뮬레이터**까지 처방하는 AI 검색 노출(AEO) 진단 웹앱.
>
> 데이터: **GenRank.com API v2** (한국 지수, `language=ko`) · 모든 화면에 `출처: GenRank.com` 표기
> 공모전: GenRank.com 개발·영상 공모전 2027 · 개발 트랙 (접수 2026-12-21 ~ 2027-01-11 23:59)

**라이브 배포**: https://genrank-aeo-clinic.onrender.com — 로그인 없이 첫 화면에서 바로 실제 진단 쇼케이스를 볼 수 있습니다.

![AEO Clinic 소셜 카드 (og:image 1200×630)](aeo_clinic/static/og-image.png)

## 화면 (실제 배포 화면, 2026-12-29)

| 첫 화면 — 실데이터 진단 쇼케이스 | 진단서 — AEO 종합 점수 · 핵심 차단 원인 3가지 |
|---|---|
| ![홈 쇼케이스](docs/screenshots/home-showcase.png) | ![AEO 점수와 차단 원인](docs/screenshots/report-score-blockers.png) |

| 처방 코드 3종 (robots.txt · llms.txt · JSON-LD) | Before → After 예상 점수 시뮬레이터 |
|---|---|
| ![처방 코드](docs/screenshots/report-prescription-codes.png) | ![시뮬레이터](docs/screenshots/report-before-after-simulator.png) |

- 스크린샷은 https://genrank-aeo-clinic.onrender.com/ 와 `/rx/쿠팡`의 실제 화면입니다.
- 레이아웃은 모바일 우선 반응형(`style.css` 960px / 560px 브레이크포인트)으로, 좁은 화면에서는 쇼케이스·점수 카드·코드 카드가 한 열로 쌓입니다.

---

## 이번 개선(2026-12-29 v2) — 1차 AI 심사 피드백 반영

| 1차 심사 지적 | v2에서 바꾼 것 |
|---|---|
| "공개된 화면에는 실제 진단 결과나 근거가 나타나지 않습니다" | **첫 화면(`/`) 중앙에 실데이터 진단 쇼케이스** — 쿠팡·스타벅스·토스·올리브영 앱 실제 GenRank API 응답 스냅샷으로 AEO 종합 점수 링 · AI 엔진별 노출률 차트 · 핵심 차단 원인 3가지 · 원클릭 브랜드 전환 탭을 검색·로그인 없이 즉시 표시 (`?demo=스타벅스`, `?live=1`로 실시간 재진단) |
| "처방 카드에 할 일은 있으나 화면에서 바로 실행하는 기능이 없음" | **바로 복붙/다운로드하는 처방 코드 3종 자동 생성** — ① AI 봇 허용 `robots.txt` 패치 ② 브랜드 맞춤형 `llms.txt` ③ `Organization` + `FAQPage` JSON-LD. 복사 버튼 + `.txt`/`.json` 다운로드 엔드포인트 |
| "독창성 0 — 브랜드 AI 노출 진단은 흔한 형식" | **AEO 종합 점수(100점) + Before → After 예상 점수 시뮬레이터** — 실제 감점 항목을 체크박스로 골라 예상 점수·등급 변화를 즉시 계산 |
| "검색 노출 — og:image 없음(0/3)" | **`static/og-image.png`(1200×630) 생성·포함**, `og:image`·`og:title`·`og:description`·`og:url`·`twitter:card=summary_large_image`·`canonical` 메타태그를 페이지별로 설정, `/llms.txt`·`sitemap.xml` 제공 |
| "다시 찾아올 이유가 주는 저장·알림·주간 갱신 기능이 없음" | **‘이 진단 저장’ + ‘내 진단 기록’(`/my`)** — 진단서를 브라우저에 저장하고 주간 새 에디션 때 다시 열어 점수 변화 확인. `/rx/<브랜드>`는 열 때마다 최신 에디션으로 재계산 |
| "휴대폰 화면 구성을 확인할 자료가 없음" | 첫 화면·진단서 모두 모바일 우선 반응형(CSS 미디어쿼리 960px/560px) + `viewport` 메타 |

## 무엇을 하는가

0. **첫 화면 라이브 진단 쇼케이스 (`/`)** — 검색·로그인 없이 바로 보이는 실제 처방전
   - 탭으로 대표 브랜드 4개(쿠팡 · 스타벅스 · 토스 · 올리브영 앱) 원클릭 전환
   - **AEO 종합 점수 링**(0~100) + 4개 구성요소 막대 · **AI 엔진별 노출률 차트** · **핵심 차단 원인 3가지**
   - `?live=1` → GenRank API 실시간 재진단(실패 시 저장된 실데이터 스냅샷으로 자동 대체)
   - 스냅샷: `aeo_clinic/data/showcase/*.json` — 2026-12-29에 GenRank.com API v2에서 받은 실제 응답(출처: GenRank.com)
1. **브랜드 찾기** — `GET /entities/search?q=브랜드명` 또는 `?domain=도메인`
   - 없으면 **“아직 AI가 이 브랜드를 모릅니다”** 카드 + 가까운 카테고리 추천(`/categories?q=`), 그 카테고리에서 AI가 지금 추천하는 브랜드(leaders) 표시
2. **진단 리포트** (`/rx/<slug>`)
   - **AEO 종합 점수(100점)** — 아래 산출식, 구성요소별 상세
   - **핵심 차단 원인 3가지** — 감점 규칙으로 자동 선정(회복 가능 점수 표시)
   - **6개 AI 성적표** — `GET /categories/{key}/matrix` (pin=이 브랜드): ChatGPT · 네이버 AI 브리핑 · 네이버 AI탭 · Claude · Gemini · 구글 AI 개요별 언급/시도 + 같은 카테고리 상위 브랜드 비교표
   - **4주 추이** — `GET /categories/{key}/history?entity=` 및 overview의 trend (순위 변화 ▲/▼)
   - **경쟁 구도 · 인용 출처** — `GET /categories/{key}/graph` + overview의 `co_mentions` · `sources`
   - **내 사이트 AI 접근성** — overview의 `entity.site`: GenRankBot이 읽은 홈페이지 응답·HTTPS·robots.txt·크롤러별 허용 상태(open/partial/closed)·sitemap·llms.txt·Common Crawl 링크·인용 페이지
   - **대표 질문 Top 10** — overview의 `questions` (4주 포함률·평균 순위)
3. **처방 카드 3장** (규칙 기반, 모든 카드에 근거 숫자 + GenRank.com 딥링크)
   - ① **AI 크롤러 허용** — 닫힌 AI 크롤러·응답 상태·sitemap·llms.txt에서 가장 급한 문제 1개와 고치는 법
   - ② **인용되는 페이지 보강** — 자사 사이트 인용 0회면 AI가 대신 인용한 상위 출처를, 인용 중이면 인용 페이지를 강화
   - ③ **약한 AI에서 질문형 콘텐츠로** — 6개 AI 중 가장 약한 서비스, 대표 질문, 4주 순위 변화, 가장 자주 함께 언급되는 경쟁 브랜드
4. **바로 복붙하는 처방 코드 3종** (`/rx/<slug>#codes`) — 진단값으로 자동 생성, 복사 버튼 + 다운로드
   - ① **AI 봇 허용 `robots.txt` 패치** — AI 검색·답변 크롤러 14종 + 전통 검색엔진 Allow, `Sitemap:` 안내, 차단된 크롤러 경고 주석
     → `/rx/<slug>/code/robots.txt` (`?download=1` → 첨부 다운로드)
   - ② **브랜드 맞춤형 `llms.txt`** — 소개·분류·별칭·AI 답변 현황·대표 질문(GenRank 측정 질문)·주요 페이지
     → `/rx/<slug>/code/llms.txt`
   - ③ **`Organization` + `FAQPage` JSON-LD** — 실제 상호·URL·설명·별칭 + 대표 질문(답변 자리는 `[공식 답변 작성]` 안내, 사실을 지어내지 않음)
     → `/rx/<slug>/code/jsonld.json` (순수 JSON) / 화면에는 `<script type="application/ld+json">` 스니펫
5. **Before → After 예상 점수 시뮬레이터** (`/rx/<slug>#simulator`)
   - 이 진단의 실제 감점 항목(예: robots.txt 크롤러 차단 +5.8점, JSON-LD 삽입 +4.8점, 질문형 답변 페이지 +14.6점)을 체크박스로 고르면
   - Before 점수 → After 예상 점수·등급·막대가 즉시 갱신(모두 체크 시 100점까지, 서버 렌더 + `static/app.js`)
6. **저장 · 주간 갱신** — 진단서의 ‘이 진단 저장’(브라우저 `localStorage`) → `/my` 내 진단 기록. GenRank 지수는 매주 새 에디션으로 갱신되며 `/rx/<slug>`는 열 때마다 최신 데이터로 재계산

### AEO 종합 점수 산출식 (자체 지표, 100점)

| 구성요소 | 배점 | 계산 |
|---|---|---|
| AI 노출 | 35 | `min(1, 4주 언급률 / 0.40) × 35` — GenRank `mentions_4w / trials_4w` |
| AI 엔진 커버리지 | 15 | `(언급된 AI 엔진 수 / 6) × 15` — matrix 셀의 `mentions > 0` |
| 인용·신뢰 | 25 | 자사 사이트 인용률 16 (`min(1, cited_answers/mentions ÷ 0.10) × 16`) + 웹사이트 연결 4 + 인용 증거 페이지 5 |
| 사이트 AI 접근성 | 25 | HTTP 200·HTTPS 5 + AI 크롤러 허용(open 1·partial 0.4 비율) 8 + robots.txt 3 + sitemap.xml 3 + llms.txt 3 + 외부 링크 3 |

등급: **A** ≥80(AI 추천 상위권) · **B** ≥65(노출 양호) · **C** ≥50(개선 여지) · **D** ≥35(차단 원인 있음) · **E** <35(AI가 읽지 못하는 상태)

> 점수·비율(%)은 GenRank.com API가 제공한 **횟수(counts: mentions, trials, answers)** 만으로 AEO Clinic이 계산한 값이며 GenRank.com의 공식 지표가 아닙니다.

### 페이지별 메타태그 · 공유 카드

- `og:image` = `/static/og-image.png` (1200×630, `scripts/generate_og_image.py`로 재생성) · `og:image:width/height/alt`
- `og:title` · `og:description` · `og:url` · `og:site_name` · `og:locale=ko_KR` · `twitter:card=summary_large_image` · `twitter:title/description/image` · `canonical`
- 진단서(`/rx/<slug>`)는 브랜드별 제목/설명: 예) `쿠팡 AEO 진단 46.5/100 (D) — AI 추천 처방전 · AEO Clinic`
- `base.html`에 `WebApplication` JSON-LD, `/robots.txt`(Sitemap·AI 크롤러 Allow), `/llms.txt`, `/sitemap.xml`(쇼케이스 진단서 포함)

### GenRank.com 연결 (딥링크)

모든 숫자 블록에 해당 GenRank.com 페이지 링크와 `출처: GenRank.com` 표기가 붙습니다.

| 대상 | URL |
|---|---|
| 브랜드 페이지 | `https://www.genrank.com/ko-kr/e/{slug}` |
| 카테고리 페이지 | `https://www.genrank.com/ko-kr/c/{key}` |
| AI가 인용한 출처 | `https://www.genrank.com/ko-kr/sources` |
| API 문서 | `https://www.genrank.com/data/api` |
| 질문 제안 | `https://www.genrank.com/ko-kr/proposals` |

## 라우트

| 라우트 | 설명 |
|---|---|
| `GET /` | 첫 화면 — 실데이터 진단 쇼케이스(탭 `?demo=브랜드`, 실시간 `?live=1`) + 검색 |
| `GET /search?q=` | 브랜드/도메인 검색 → 1건이면 `/rx/<slug>`로 이동, 여러 건이면 선택 목록, 0건이면 카테고리 추천 |
| `GET /rx/<slug>` | 진단서 — AEO 점수 · 차단 원인 3 · 처방 카드 3 · **처방 코드 3종** · **시뮬레이터** · 6개 AI 성적표 · 추이 · 경쟁 · 출처 · 사이트 접근성 · 질문 |
| `GET /rx/<slug>/json` | 같은 내용 + `aeo_score` · `blockers` · `simulator` · `prescription_codes` JSON |
| `GET /rx/<slug>/code/robots.txt` | ① robots.txt 패치 (`?download=1` 첨부 다운로드) |
| `GET /rx/<slug>/code/llms.txt` | ② 브랜드 맞춤 llms.txt |
| `GET /rx/<slug>/code/jsonld.json` | ③ Organization + FAQPage JSON-LD (순수 JSON) |
| `GET /my` | 내 진단 기록 (브라우저 저장 목록, 클라이언트 렌더) |
| `GET /static/og-image.png` | 1200×630 공유 카드 PNG |
| `GET /llms.txt` · `/robots.txt` · `/sitemap.xml` · `/healthz` | 사이트 메타·헬스체크 |

## 사용한 GenRank API v2 엔드포인트

| 호출 | 용도 |
|---|---|
| `GET /entities/search?q=&domain=&language=ko` | 브랜드 찾기 |
| `GET /categories?q=&language=ko` | 지수에 없을 때 가까운 카테고리 추천 |
| `GET /entities/{id}/overview?language=ko` | 핵심 지표·카테고리 순위·대표 질문·공동 언급·인용 출처·4주 추이·`entity.site` |
| `GET /categories/{key}/matrix?language=ko&limit=5&pin={id}` | 6개 AI 성적표 + 상위 브랜드 비교 |
| `GET /categories/{key}/history?language=ko&weeks=4&top=5&entity={slug}` | 4주 순위 추이 |
| `GET /categories/{key}/graph?language=ko&nodes=25&min_answers=2&domains=10` | 경쟁 구도(공동 언급) · 인용 출처 흐름 |
| `GET /runs?language=ko` | (스모크 테스트) 최신 에디션 상태 |

### 한도 보호 (API 쿼터)

- 기본(공모전 참가 키): 분당 30 · 하루 1,000 · 한 달 10,000건 (2027-01-19까지)
- 앱은 요청을 **디스크 캐시**(`var/cache/`, ETag + `If-None-Match`, 기본 TTL 6시간)에 보관하고, 분당 요청 수를 스스로 제한(`GENRANK_MINUTE_LIMIT`, 기본 30)합니다.
- 첫 화면 쇼케이스는 저장된 실데이터 스냅샷을 먼저 사용해 API 호출 0회(탭 전환도 0회). `?live=1`만 실시간 5회 호출 후 실패 시 스냅샷 대체.
- 새 진단 1건 = 검색 1회 + overview 1 + matrix 1 + history 1 + graph 1 ≈ **최대 5회** (캐시 히트 시 0회). 처방 코드·점수·시뮬레이터는 추가 호출 없음.
- 429/503 응답은 오류 페이지에서 `Retry-After` 안내로 보여 줍니다.

## 실행 방법

```bash
git clone https://github.com/yuni-builds/genrank-aeo-clinic.git
cd genrank-aeo-clinic
python3 -m venv .venv && source .venv/bin/activate   # 선택
pip install -r requirements.txt

cp .env.example .env        # 그리고 .env 에 GENRANK_API_KEY=grk_... 입력
python run.py               # http://127.0.0.1:5000
```

- 키 발급: https://www.genrank.com/api-key (Google 로그인 → 무료 발급, 1회만 표시)
- **키는 절대 커밋하지 않습니다.** `.gitignore`에 `.env`·`var/` 포함, `.env.example`만 저장소에 둡니다.
- 키 없이 화면만 미리 보기(오프라인 데모): `AEO_FIXTURES_DIR=tests/fixtures python run.py` — 표본 픽스처로 배포 화면 전체를 렌더링합니다.
- 배포 예시: `gunicorn -w 2 -b 0.0.0.0:$PORT 'aeo_clinic.app:create_app()'` (환경변수 `GENRANK_API_KEY` 설정)
- `og-image.png` 재생성: `python scripts/generate_og_image.py --fonts /path/to/NotoSansKR` (Noto Sans KR 글꼴 필요)

### 스모크 테스트 (실제 API 호출)

```bash
export GENRANK_API_KEY=...            # 또는 .env
python scripts/smoke_test.py 쿠팡
```

## 테스트

```bash
python3 -m unittest discover -s tests -v      # 42개
# 또는
pytest -q
```

- `tests/fixtures/*.json` — API v2 OpenAPI 스키마에 맞춘 표본 응답(overview·matrix·history·graph·search·categories)
- `tests/test_aeo_clinic.py` — 진단 계산 · 처방 규칙 3장(상태별 분기) · 라우팅/렌더링 · 딥링크 인코딩
- `tests/test_improvements.py` — AEO 점수 계산(부분 합=총점) · 차단 원인 3 · 시뮬레이터(감점 합=100−현재 점수, fix id 유일) · 처방 코드 3종(robots/llms/JSON-LD 파싱) · 첫 화면 쇼케이스(스냅샷·탭·live 폴백) · OG 메타태그 · `og-image.png` 1200×630 · 코드 다운로드 엔드포인트 · `/my`·`/llms.txt`·`/sitemap.xml`

## 프로젝트 구조

```
genrank-aeo-clinic/
├── run.py                      # 로컬 실행 (Flask)
├── requirements.txt
├── Procfile                    # 배포 시작 명령 (gunicorn)
├── render.yaml                 # Render 무료 Web Service 블루프린트
├── aeo_clinic/
│   ├── app.py                  # 라우트: /, /search, /rx/<slug>, /json, /code/<kind>, /my, /llms.txt, /robots.txt, /sitemap.xml, /healthz
│   ├── genrank.py              # GenRank API v2 클라이언트 (캐시·ETag·분당 보호·오류)
│   ├── diagnosis.py            # 원본 응답 → 진단 리포트 계산 (사이트 감사 포함)
│   ├── prescription.py         # 처방 카드 3장 규칙
│   ├── scoring.py              # AEO 종합 점수(100점) · 핵심 차단 원인 3 · Before→After 시뮬레이터
│   ├── prescription_code.py    # 처방 코드 3종 생성 (robots.txt · llms.txt · JSON-LD)
│   ├── bundle.py               # raw → 리포트·점수·코드 묶음
│   ├── showcase.py             # 첫 화면 쇼케이스 로더 (스냅샷/실시간/폴백)
│   ├── data/showcase/*.json    # 대표 브랜드 4개 실데이터 스냅샷 (출처: GenRank.com, 2026-12-29)
│   ├── templates/              # base · index · report · search · not_found · error · my
│   └── static/
│       ├── style.css           # 반응형 스타일 (960px / 560px 브레이크포인트)
│       ├── app.js              # 복사 버튼 · 시뮬레이터 · 진단 저장/내 기록
│       └── og-image.png        # 1200×630 공유 카드
├── scripts/generate_og_image.py  # og-image 생성 (Pillow + Noto Sans KR)
├── scripts/smoke_test.py       # 실제 API 연결 스모크 테스트
└── tests/                      # unittest + fixtures (42 tests)
```

## 배포 (무료 티어)

저장소에 `Procfile`과 `render.yaml`을 포함해 두었습니다. **Render 무료 Web Service**(GitHub 저장소 연결 → Blueprint 또는 Web Service 생성)로 바로 배포할 수 있습니다. `main` push 시 자동 재배포됩니다.

| 항목 | 값 |
|---|---|
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn -w 2 -b 0.0.0.0:$PORT 'aeo_clinic.app:create_app()'` |
| 필수 환경변수 | `GENRANK_API_KEY` (GenRank.com API v2 키 — 서버에서만 보관) |
| 권장 환경변수 | `FLASK_SECRET_KEY` (임의의 긴 문자열), `AEO_CACHE_DIR=/tmp/aeo-cache` (무료 인스턴스는 파일 시스템이 임시) |

무료 티어 참고(2026-12 기준): Render 무료는 **750 인스턴스 시간/월 · 512MB RAM · 0.1 CPU**, 15분 유휴 시 슬립(첫 요청 깨어나기 약 1분), 카드 등록 없이 사용 가능합니다. `ProxyFix`를 적용해 프록시 뒤에서도 `og:image` 절대 URL이 `https://`로 생성됩니다.

## 다음 단계 (로드맵)

- [x] GitHub 공개 저장소 공개 + README에 AI 도구 사용 범위·`출처: GenRank.com` 표기·실행/테스트 방법 정리
- [x] 배포 URL 확보 (Render 무료 Web Service)
- [x] 첫 화면 실데이터 진단 쇼케이스 + 브랜드 전환 탭
- [x] AEO 종합 점수(100점) · 핵심 차단 원인 3가지
- [x] 처방 코드 3종 자동 생성(robots.txt · llms.txt · JSON-LD) + 복사/다운로드
- [x] Before → After 예상 점수 시뮬레이터
- [x] OG 이미지(1200×630) · 페이지별 공유 메타 · twitter card · llms.txt · sitemap
- [x] 진단 저장 · 내 진단 기록(`/my`) · 주간 갱신 안내
- [x] 1차 AI 심사(27.0/80) 피드백 반영 재제출
- [ ] 시연 영상 갱신 (v2 화면 기준)

## AI 도구 사용 범위 (공모전 규칙 고지)

GenRank.com 공모전 규칙("AI 도구를 썼다면 출처와 쓴 범위를 적습니다 — 적으면 직접 만든 작품으로 인정")에 따라 아래와 같이 고지합니다.

| 구분 | 내용 |
|---|---|
| 사용한 AI 도구 | **Claude(Anthropic)** 기반 코딩 어시스턴트 — Pickle (사용자의 1:1 AI 비서) |
| AI가 한 범위 | 이 저장소의 코드·문서 작성 전반: Flask 앱(`aeo_clinic/app.py`), GenRank API v2 클라이언트(`genrank.py`), 진단·처방 로직(`diagnosis.py`·`prescription.py`), AEO 점수·시뮬레이터(`scoring.py`), 처방 코드 생성(`prescription_code.py`), 쇼케이스(`showcase.py`), HTML 템플릿·CSS·JS, OG 이미지 생성 스크립트, 단위 테스트·표본 픽스처(`tests/`), 스모크 테스트(`scripts/smoke_test.py`), 이 README 초안 |
| 사람이 한 범위 | 서비스 아이디어·기획 선택, GenRank.com 공모전 참가 등록(개발 트랙·참가 번호 1016)과 API v2 키 발급, 실제 API 응답(쿠팡 등)으로 결과 검증, 최종 검토·제출 |
| 참고한 공개 자료 | GenRank.com 공개 API v2 문서 `https://www.genrank.com/api/v2/docs.md`(v2.13.1) 및 OpenAPI 3.1 스펙 `https://www.genrank.com/api/v2/docs`, `aeo_clinic/data/showcase/*.json`은 같은 API의 실제 응답(2026-12-29) |
| 외부 라이브러리 | Python 3.12 표준 라이브러리, Flask, requests, gunicorn (각 오픈소스 라이선스에 따름). OG 이미지 생성에만 Pillow 사용(개발 스크립트) |
| 데이터 출처 | **출처: GenRank.com** — 모든 데이터는 GenRank.com API v2 응답이며, 모든 화면에 `출처: GenRank.com` 표기 |

- 비율(%)·AEO 종합 점수는 API가 제공한 횟수(counts)로 이 앱이 계산한 값이며 GenRank.com의 공식 지표가 아닙니다.
- API 키(`GENRANK_API_KEY`)는 저장소에 포함하지 않습니다(`.env`·환경변수로만 주입).
- 데이터·표현 규칙: GenRank.com 공개 API 문서의 이용약관(Terms of Service §3)과 출처 표기 규칙을 따릅니다.
