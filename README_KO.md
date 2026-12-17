# SHORTS MAKER AI v0.3

고조회수 쇼츠가 **왜 잘 됐는지** 분석하고, 그 공식으로 **한국어·태국어·일본어·영어·스페인어** 쇼츠 대본과 세로형(9:16) MP4를 **한 번의 버튼**으로 만드는 앱입니다.

- Android 앱: WebView 기반 초경량 앱 (`app/`)
- 백엔드: Python FastAPI 서버 (`server/`) — YouTube Data API v3 + LLM + edge-tts + ffmpeg
- 서버가 없어도 앱은 **데모 모드**로 5개 언어 대본과 샘플 트렌드 분석을 제공합니다.
- **API 키는 APK에 넣지 않습니다.** 키는 서버 환경변수에만 보관합니다.

---

## 1. v0.2 → v0.3 변경 사항

| 구분 | v0.2 | v0.3 |
| --- | --- | --- |
| 언어 | 한국어·일본어·스페인어·프랑스어 | **한국어(ko)·태국어(th)·일본어(ja)·영어(en)·스페인어(es)** |
| 트렌드 | 없음 (데모 문구) | **고조회수 쇼츠 분석 + "왜 조회수가 높은지" 이유·인사이트·추천 앵글** |
| 제작 | 대본 템플릿 | **원클릭 파이프라인**: 트렌드 → 대본 → TTS 음성 → 9:16 MP4 |
| 서버 | 없음 | FastAPI 서버 (`server/`), Render/Fly.io/Cloud Run/Docker 배포 지원 |
| 앱 설정 | 없음 | **서버 주소 입력(localStorage 저장)**, 연결 상태 표시, 미연결 시 자동 데모 |
| 수정 | `sw.js` 캐시 v01, app.js에 조지아 문자 `.replace()` hack | 캐시 `shorts-maker-ai-v03`, hack 제거, 대본 전면 재작성 |

## 2. 폴더 구조

```
shorts-maker-ai/
├─ app/                                  # Android 앱 (WebView)
│  ├─ build.gradle                       # versionName 0.3 (versionCode 3)
│  └─ src/main/
│     ├─ AndroidManifest.xml             # INTERNET, cleartext(로컬 서버 테스트용)
│     ├─ java/com/shortsmaker/ai/MainActivity.java
│     └─ assets/www/
│        ├─ index.html                   # v0.3 UI (서버 연결·트렌드 분석·5개 언어)
│        ├─ styles.css
│        ├─ app.js                       # 데모/서버 모드, 작업 폴링, 저장/복사/다운로드
│        ├─ demo-data.js                 # 오프라인 데모: 5개 언어 대본 + 샘플 트렌드
│        ├─ sw.js                        # 캐시 v03
│        └─ manifest.webmanifest
├─ server/                               # FastAPI 백엔드
│  ├─ app/
│  │  ├─ main.py                         # 엔드포인트
│  │  ├─ trends.py                       # YouTube 수집 + 고조회수 원인 분석
│  │  ├─ scripts.py                      # LLM 대본 + 5개 언어 내장 템플릿
│  │  ├─ tts.py                          # edge-tts 문장별 합성·자막 타이밍
│  │  ├─ render.py                       # ffmpeg 9:16 렌더링 (ASS 자막)
│  │  ├─ pipeline.py                     # 원클릭 파이프라인
│  │  ├─ jobs.py                         # 인메모리 작업 큐 (Redis 불필요)
│  │  └─ config.py / languages.py / schemas.py / llm.py
│  ├─ requirements.txt
│  ├─ .env.example
│  ├─ Dockerfile
│  ├─ render.yaml  · fly.toml
│  └─ tests/                             # pytest (6개) + manual_e2e.py
└─ .github/workflows/build-apk.yml       # main 푸시 시 APK 자동 빌드
```

## 3. 앱 사용법

1. 앱을 열면 **데모 모드**로 바로 동작합니다. (네트워크·키 불필요)
2. `01 서버 연결`에 배포한 서버 주소(예: `https://my-api.onrender.com`)를 넣고 **저장·확인**을 누릅니다.
   - 주소를 비우면 데모 모드, 연결 실패 시에도 자동으로 데모 모드로 돌아갑니다.
3. `02 고조회수 트렌드 분석` → **분석하기**: 상위 쇼츠 목록, 조회수, 길이, 훅 유형과 **왜 조회수가 높았는지** 이유가 표시됩니다.
   - 샘플 데이터일 때는 `샘플 데이터` 배지가 붙습니다.
4. `03 제작 설정`에서 주제·키워드·길이·스타일·언어(5개)·나레이션 톤을 고르고 **원클릭 제작 시작**.
5. 서버 모드에서는 진행률이 실시간으로 표시되고, 완료되면 언어별 **MP4·음성 열기** 버튼과 썸네일이 나옵니다.
   - MP4/음성은 휴대폰 브라우저에서 열려 저장됩니다.
6. `내 작업실`에 저장하면 기기(localStorage)에 최대 30개까지 보관됩니다.

## 4. 서버 실행

### 로컬

```bash
cd server
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # 키를 넣거나 비워두세요 (비우면 데모)
uvicorn app.main:app --reload --port 8000
```

- 상태 확인: <http://127.0.0.1:8000/api/health>
- API 문서: <http://127.0.0.1:8000/docs>
- ffmpeg가 없으면 대본·음성만 제공하고, edge-tts가 없으면 무음 트랙으로 렌더링합니다.

### Docker

```bash
cd server
docker build -t shorts-maker-ai-api .
docker run -p 8080:8080 --env-file .env shorts-maker-ai-api
```

### Render (무료, 가장 간단)

1. 이 저장소를 Render에 연결합니다.
2. **New → Blueprint**에서 `server/render.yaml`을 사용합니다.
   (또는 New Web Service → Runtime `Docker` → Root Directory `server`)
3. 환경변수 `YOUTUBE_API_KEY`, `OPENAI_API_KEY` 또는 `GEMINI_API_KEY`를 입력합니다.
4. 배포 후 나온 주소를 앱의 서버 주소에 넣습니다.

> 무료 플랜은 일정 시간 미사용 시 잠들며, 첫 요청에 30~60초가 걸릴 수 있습니다.
> 디스크가 임시라 재시작하면 `/media` 파일이 사라집니다(작업 기록은 인메모리).

### Fly.io / Cloud Run

```bash
cd server
fly launch --copy-config --no-deploy   # fly.toml 사용
fly secrets set YOUTUBE_API_KEY=... OPENAI_API_KEY=...
fly deploy
```

Cloud Run은 `server/`에서 `gcloud run deploy --source .`로 배포할 수 있습니다(컨테이너에 ffmpeg·폰트 포함).

## 5. 환경변수

| 변수 | 설명 |
| --- | --- |
| `YOUTUBE_API_KEY` | YouTube Data API v3 키. 없으면 샘플 트렌드 데이터 |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | OpenAI 대본·분석 (기본 `gpt-4o-mini`) |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Gemini 대안 (기본 `gemini-2.0-flash`) |
| `PUBLIC_BASE_URL` | 다운로드 링크에 쓸 공개 주소 (비우면 요청 호스트 사용) |
| `MEDIA_DIR` | 결과물 저장 경로 (기본 `server/media`) |
| `TTS_ENABLED` / `RENDER_ENABLED` | 음성/영상 생성 끄기 (`false`) |
| `RENDER_FPS` / `RENDER_PRESET` / `RENDER_CRF` | 렌더링 속도·품질 (무료 티어는 24fps 권장) |
| `JOB_WORKERS` / `MAX_JOBS` / `KEEP_JOBS_HOURS` | 동시 작업 수·보관 수·보관 시간 |

## 6. API

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| GET | `/api/health` | 상태·기능(유튜브/LLM/TTS/ffmpeg)·언어 목록 |
| GET | `/api/languages` | 지원 언어와 음성 |
| POST | `/api/trends/analyze` | `{region_code, query, category, max_results, use_llm}` → 고조회수 쇼츠 + 원인 분석 |
| POST | `/api/shorts/generate` | `{topic, keyword, duration, languages[5], voice_tone, style, include_trends}` → 작업 ID (`?sync=true`면 즉시 결과) |
| GET | `/api/shorts/jobs/{id}` | 진행률·단계·대본·음성/MP4 URL |
| DELETE | `/api/shorts/jobs/{id}` | 작업과 파일 삭제 |
| GET | `/media/...` | 생성된 mp3/mp4/jpg |

예시:

```bash
curl -s http://127.0.0.1:8000/api/trends/analyze -H 'Content-Type: application/json' \
  -d '{"max_results":6}'

curl -s "http://127.0.0.1:8000/api/shorts/generate?sync=true" -H 'Content-Type: application/json' \
  -d '{"topic":"science","duration":30,"languages":["ko","th","ja","en","es"],
       "voice_tone":"soft_woman","style":"informative"}'
```

## 7. APK 빌드

가장 쉬운 방법은 GitHub Actions입니다.

1. 코드를 `main` 브랜치에 푸시합니다.
2. 저장소 **Actions → Build Android APK**가 자동 실행됩니다(또는 `Run workflow`).
3. 실행 페이지 하단 **Artifacts → `shorts-maker-ai-debug-apk`** 다운로드 → ZIP을 풀면 `app-debug.apk`.
4. 갤럭시로 옮겨 설치합니다(출처를 알 수 없는 앱 허용 필요).

Android Studio에서 열고 `gradle assembleDebug`로 빌드해도 됩니다. (Android SDK 35, Gradle 8.9+, JDK 17)

## 8. 테스트

```bash
cd server
pip install -r requirements.txt pytest
python -m pytest -q                     # 6 passed (TTS/렌더링은 비활성, 빠름)
python tests/manual_e2e.py ko,th        # 실제 TTS + ffmpeg 렌더링 확인
```

웹 앱은 `node --check app.js && node --check sw.js && node --check demo-data.js`로 문법을 확인합니다.

## 9. 알아둘 점

- YouTube `search` 호출은 쿼터를 100 units 사용합니다. 기본은 `videos.list`(1 unit)만 씁니다.
- 서버가 재시작되면 진행 중이던 작업 기록은 사라집니다(파일은 `KEEP_JOBS_HOURS`까지 유지).
- 생성된 영상은 배경·자막·나레이션으로 구성된 **기본 템플릿**입니다. 실제 게시 전 사실관계·저작권·초상권을 반드시 확인하세요.
- 앱은 로컬 http 서버 테스트를 위해 cleartext 통신을 허용합니다. 운영 시에는 https 서버를 사용하세요.
- `app/src/main/assets/www/`의 웹 파일은 다음 APK 빌드 때 앱에 포함됩니다. Acode로 수정할 수 있지만 APK 컴파일은 Android Studio나 GitHub Actions가 필요합니다.
