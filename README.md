# AEO Clinic — AI 추천 처방전

> 브랜드명(또는 도메인)만 넣으면 **6개 AI 서비스가 우리 브랜드를 얼마나·어떻게 말하는지** 진단하고,
> AI가 인용한 출처와 내 사이트의 AI 접근성까지 점검해 **오늘 할 일 3가지**를 처방하는 AI 검색 노출(AEO) 진단 웹앱.
>
> 데이터: **GenRank.com API v2** (한국 지수, `language=ko`) · 모든 화면에 `출처: GenRank.com` 표기
> 공모전: GenRank.com 개발·영상 공모전 2027 · 개발 트랙 (접수 2026-12-21 ~ 2027-01-11 23:59)

## 무엇을 하는가

1. **브랜드 찾기** — `GET /entities/search?q=브랜드명` 또는 `?domain=도메인`
   - 없으면 **“아직 AI가 이 브랜드를 모릅니다”** 카드 + 가까운 카테고리 추천(`/categories?q=`), 그 카테고리에서 AI가 지금 추천하는 브랜드(leaders) 표시
2. **진단 리포트** (`/rx/<slug>`)
   - **6개 AI 성적표** — `GET /categories/{key}/matrix` (pin=이 브랜드): ChatGPT · 네이버 AI 브리핑 · 네이버 AI탭 · Claude · Gemini · 구글 AI 개요별 언급/시도 + 같은 카테고리 상위 브랜드 비교표
   - **4주 추이** — `GET /categories/{key}/history?entity=` 및 overview의 trend (순위 변화 ▲/▼)
   - **경쟁 구도 · 인용 출처** — `GET /categories/{key}/graph` + overview의 `co_mentions` · `sources` (함께 언급된 브랜드, AI가 인용한 도메인)
   - **내 사이트 AI 접근성** — overview의 `entity.site`: GenRankBot이 읽은 홈페이지 응답·HTTPS·robots.txt·크롤러별 허용 상태(open/partial/closed)·sitemap·llms.txt·Common Crawl 링크·인용 페이지
   - **대표 질문 Top 10** — overview의 `questions` (4주 포함률·평균 순위)
3. **처방 카드 3장** (규칙 기반, 모든 카드에 근거 숫자 + GenRank.com 딥링크)
   - ① **AI 크롤러 허용** — 닫힌 AI 크롤러·응답 상태·sitemap·llms.txt에서 가장 급한 문제 1개와 고치는 법
   - ② **인용되는 페이지 보강** — 자사 사이트 인용 0회면 AI가 대신 인용한 상위 출처를, 인용 중이면 인용 페이지를 강화
   - ③ **약한 AI에서 질문형 콘텐츠로** — 6개 AI 중 가장 약한 서비스, 대표 질문, 4주 순위 변화, 가장 자주 함께 언급되는 경쟁 브랜드

### GenRank.com 연결 (딥링크)

모든 숫자 블록에 해당 GenRank.com 페이지 링크와 `출처: GenRank.com` 표기가 붙습니다.

| 대상 | URL |
|---|---|
| 브랜드 페이지 | `https://www.genrank.com/ko-kr/e/{slug}` |
| 카테고리 페이지 | `https://www.genrank.com/ko-kr/c/{key}` |
| AI가 인용한 출처 | `https://www.genrank.com/ko-kr/sources` |
| API 문서 | `https://www.genrank.com/data/api` |
| 질문 제안 | `https://www.genrank.com/ko-kr/proposals` |

> 비율(%)은 API가 제공한 횟수(언급·시도)로 이 서비스가 계산한 값이며 GenRank.com의 공식 지표가 아닙니다.
> (GenRank API는 counts만 제공: "The API publishes counts (answers, mentions, trials), never derived shares.")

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
- 새 진단 1건 = 검색 1회 + overview 1 + matrix 1 + history 1 + graph 1 ≈ **최대 5회** (캐시 히트 시 0회).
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

### 스모크 테스트 (실제 API 호출)

```bash
export GENRANK_API_KEY=...            # 또는 .env
python scripts/smoke_test.py 쿠팡
```

## 테스트

```bash
python3 -m unittest discover -s tests -v
```

- `tests/fixtures/*.json` — API v2 OpenAPI 스키마에 맞춘 표본 응답(overview·matrix·history·graph·search·categories)
- `tests/test_aeo_clinic.py` — 진단 계산 · 처방 규칙 3장(상태별 분기) · 라우팅/렌더링(검색→리포트, 미등록 브랜드, 429 오류) · 딥링크 인코딩

## 프로젝트 구조

```
genrank-aeo-clinic/
├── run.py                      # 로컬 실행 (Flask)
├── requirements.txt
├── Procfile                    # 배포 시작 명령 (gunicorn)
├── render.yaml                 # Render 무료 Web Service 블루프린트
├── .env.example                # GENRANK_API_KEY 자리만 (실제 키는 .env/환경변수)
├── aeo_clinic/
│   ├── app.py                  # 라우트: /, /search, /rx/<slug>, /rx/<slug>/json, /healthz, /robots.txt, /sitemap.xml
│   ├── genrank.py              # GenRank API v2 클라이언트 (캐시·ETag·분당 보호·오류)
│   ├── diagnosis.py            # 원본 응답 → 진단 리포트 계산 (사이트 감사 포함)
│   ├── prescription.py         # 처방 카드 3장 규칙
│   ├── templates/              # base · index · search · report · not_found · error
│   └── static/style.css
├── scripts/smoke_test.py       # 실제 API 연결 스모크 테스트
└── tests/                      # unittest + fixtures
```

## 배포 (무료 티어)

저장소에 `Procfile`과 `render.yaml`을 포함해 두었습니다. **Render 무료 Web Service**(GitHub 저장소 연결 → Blueprint 또는 Web Service 생성)로 바로 배포할 수 있습니다.

| 항목 | 값 |
|---|---|
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn -w 2 -b 0.0.0.0:$PORT 'aeo_clinic.app:create_app()'` |
| 필수 환경변수 | `GENRANK_API_KEY` (GenRank.com API v2 키 — 서버에서만 보관) |
| 권장 환경변수 | `FLASK_SECRET_KEY` (임의의 긴 문자열), `AEO_CACHE_DIR=/tmp/aeo-cache` (무료 인스턴스는 파일 시스템이 임시) |

무료 티어 참고(2026-12 기준): Render 무료는 **750 인스턴스 시간/월 · 512MB RAM · 0.1 CPU**, 15분 유휴 시 슬립(첫 요청 깨어나기 약 1분), 카드 등록 없이 사용 가능합니다. 대안으로 Vercel Hobby(서버리스, 비상업용 한정·함수 4 CPU시간/월), Fly.io(카드 등록 시 월 $5 크레딧)가 있습니다.

## 다음 단계 (로드맵)

- [x] GitHub 공개 저장소 공개 + README에 AI 도구 사용 범위·`출처: GenRank.com` 표기·실행/테스트 방법 정리
- [ ] 배포 URL 확보 (Render 무료 Web Service — `render.yaml` 준비됨)
- [ ] 브랜드별 정적 페이지 `/rx/<slug>`의 OG 이미지 공유 카드(SNS·카톡 공유)
- [ ] sitemap.xml 에 진단한 브랜드 페이지 자동 등재(검색 노출 점수)
- [ ] 공유 카드 이미지(진단 요약 1장) + SNS 미리보기 메타
- [ ] 시연 영상(2~3분) + 공모전 제출

## AI 도구 사용 범위 (공모전 규칙 고지)

GenRank.com 공모전 규칙("AI 도구를 썼다면 출처와 쓴 범위를 적습니다 — 적으면 직접 만든 작품으로 인정")에 따라 아래와 같이 고지합니다.

| 구분 | 내용 |
|---|---|
| 사용한 AI 도구 | **Claude(Anthropic)** 기반 코딩 어시스턴트 — Pickle (사용자의 1:1 AI 비서) |
| AI가 한 범위 | 이 저장소의 코드·문서 작성 전반: Flask 앱(`aeo_clinic/app.py`), GenRank API v2 클라이언트(`genrank.py`), 진단·처방 로직(`diagnosis.py`·`prescription.py`), HTML 템플릿·CSS, 단위 테스트·표본 픽스처(`tests/`), 스모크 테스트(`scripts/smoke_test.py`), 이 README 초안 |
| 사람이 한 범위 | 서비스 아이디어·기획 선택, GenRank.com 공모전 참가 등록(개발 트랙·참가 번호 1016)과 API v2 키 발급, 실제 API 응답(쿠팡 등)으로 결과 검증, 최종 검토·제출 |
| 참고한 공개 자료 | GenRank.com 공개 API v2 문서 `https://www.genrank.com/api/v2/docs.md`(v2.13.1) 및 OpenAPI 3.1 스펙 `https://www.genrank.com/api/v2/docs` |
| 외부 라이브러리 | Python 3.12 표준 라이브러리, Flask, requests, gunicorn (각 오픈소스 라이선스에 따름) |
| 데이터 출처 | **출처: GenRank.com** — 모든 데이터는 GenRank.com API v2 응답이며, 모든 화면에 `출처: GenRank.com` 표기 |

- 비율(%)은 API가 제공한 횟수(counts)로 이 앱이 계산한 값이며 GenRank.com의 공식 지표가 아닙니다.
- API 키(`GENRANK_API_KEY`)는 저장소에 포함하지 않습니다(`.env`·환경변수로만 주입).
- 데이터·표현 규칙: GenRank.com 공개 API 문서의 이용약관(Terms of Service §3)과 출처 표기 규칙을 따릅니다.
