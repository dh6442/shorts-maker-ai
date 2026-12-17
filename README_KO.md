# SHORTS MAKER AI v0.4

고조회수 쇼츠가 **왜 잘 됐는지** 분석하고, 그 공식으로 **한국어·태국어·일본어·영어·스페인어** 쇼츠를 **장면마다 어울리는 B-roll(실사 영상·사진)과 함께** 세로형(9:16) MP4로 **한 번의 버튼**으로 만드는 앱입니다.

- Android 앱: WebView 기반 초경량 앱 (`app/`) — 완성된 MP4를 **휴대폰 다운로드 폴더로 바로 저장**
- 백엔드: Python FastAPI 서버 (`server/`) — YouTube Data API v3 + LLM + edge-tts + Pexels/Pixabay/Openverse B-roll + ffmpeg
- 서버가 없어도 앱은 **데모 모드**로 5개 언어 대본과 장면별 B-roll 큐를 보여줍니다.
- **API 키는 APK에 넣지 않습니다.** 키는 서버 환경변수에만 보관합니다.

---

## 1. v0.3 → v0.4 변경 사항

| 구분 | v0.3 | v0.4 |
| --- | --- | --- |
| 영상 배경 | 단색 그라데이션 1장 | **장면별 B-roll 멀티 신**(장면 수만큼 컷) |
| B-roll 소스 | 없음 | **Pexels·Pixabay(영상/사진) → Openverse·Wikimedia(사진, 키 불필요) → 생성 카드** |
| 장면 설계 | 없음 | `scenes.py`: 대본 문장별 시각 키워드·영문 검색어·Ken Burns 모션 자동 배정 |
| 대본 UI | HOOK/BODY/CTA 텍스트 | **장면별 B-roll 큐**(🎬 키워드 + 모션 + 출처) 표시 |
| 결과물 | 영상 열기 링크 | **인라인 미리보기 + MP4/음성 다운로드 버튼**(Android DownloadManager) |
| 다운로드 | `<a>` 링크(WebView에서 동작 안 함) | `AndroidBridge.downloadFile()` + 서버 `Content-Disposition: attachment` |
| 렌더링 | 그라데이션 프리셋 | 컷 편집 + 줌/팬 + 컬러 그레이딩 + 빈 네트 + 진행 바 + ASS 자막 |
| 버전 | `versionCode 3`, 캐시 `v03` | `versionCode 4`, `versionName 0.4`, 캐시 `shorts-maker-ai-v04` |

## 2. 폴더 구조

```
shorts-maker-ai/
├─ app/                                  # Android 앱 (WebView)
│  ├─ build.gradle                       # versionName 0.4 (versionCode 4)
│  └─ src/main/
│     ├─ AndroidManifest.xml             # INTERNET, WRITE_EXTERNAL_STORAGE(≤API 28)
│     ├─ java/com/shortsmaker/ai/MainActivity.java   # DownloadManager 다운로드 브리지
│     └─ assets/www/
│        ├─ index.html                   # v0.4 UI
│        ├─ styles.css                   # 장면 카드·미리보기·다운로드 UI
│        ├─ app.js                       # 데모/서버 모드, 장면별 B-roll 큐, 미리보기·다운로드
│        ├─ demo-data.js                 # 오프라인 데모: 5개 언어 대본 + 샘플 트렌드
│        ├─ sw.js                        # 캐시 shorts-maker-ai-v04
│        └─ manifest.webmanifest
├─ server/                               # FastAPI 백엔드
│  ├─ app/
│  │  ├─ main.py                         # 엔드포인트 (+ /api/media/download/...)
│  │  ├─ trends.py                       # YouTube 수집 + 고조회수 원인 분석
│  │  ├─ scripts.py                      # LLM 대본 + 5개 언어 내장 템플릿
│  │  ├─ scenes.py                       # ★ 장면 설계·시각 키워드 추출
│  │  ├─ stock.py                        # ★ Pexels/Pixabay/Openverse/Wikimedia B-roll
│  │  ├─ tts.py                          # edge-tts 문장별 합성·자막 타이밍
│  │  ├─ render.py                       # ★ 멀티 신 9:16 렌더링 (Ken Burns + ASS)
│  │  ├─ pipeline.py                     # 원클릭 파이프라인
│  │  ├─ jobs.py                         # 인메모리 작업 큐 + 다운로드 URL
│  │  └─ config.py / languages.py / schemas.py / llm.py
│  ├─ requirements.txt
│  ├─ .env.example
│  ├─ Dockerfile
│  ├─ render.yaml  · fly.toml
│  └─ tests/                             # pytest 34개 + manual_e2e.py
└─ .github/workflows/build-apk.yml       # main 푸시 시 APK 자동 빌드
```

## 3. 앱 사용법

1. 앱을 열면 **데모 모드**로 바로 동작합니다. (네트워크·키 불필요)
2. `01 서버 연결`에 배포한 서버 주소(예: `https://my-api.onrender.com`)를 넣고 **저장·확인**을 누릅니다.
   - 주소를 비우면 데모 모드, 연결 실패 시에도 자동으로 데모 모드로 돌아갑니다.
3. `02 고조회수 트렌드 분석` → **분석하기**: 상위 쇼츠 목록, 조회수, 길이, 훅 유형과 **왜 조회수가 높았는지** 이유가 표시됩니다.
4. `03 제작 설정`에서 주제·키워드·길이·스타일·언어(5개)·나레이션 톤을 고르고 **원클릭 제작 시작**.
5. 결과 화면에서 언어 탭을 고르면 **장면별 대본 + B-roll 큐**가 보입니다.
   - `🎬 B-roll` 옆에 장면마다 검색 키워드와 모션(줌인/팬 등), 실제 소스(Pexels·Openverse·생성 카드)가 표시됩니다.
6. 서버 모드에서 완료되면 결과물 영역에 **9:16 미리보기 플레이어**와 버튼이 나옵니다.
   - **⬇ MP4 다운로드** → 휴대폰 `Download` 폴더에 저장(Android DownloadManager, 완료 알림 표시)
   - **음성 다운로드** → 나레이션 mp3 저장, **미리보기 열기** → 기본 플레이어로 열기
   - 일반 브라우저(서버 주소를 PC에서 열었을 때)에서는 `<a download>` + 서버의 attachment 응답으로 저장됩니다.
7. `내 작업실`에 저장하면 기기(localStorage)에 최대 30개까지 보관됩니다.

## 4. 서버 실행

### 로컬

```bash
cd server
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # 키를 넣거나 비워두세요 (비우면 무료 소스로 동작)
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
3. 환경변수 `YOUTUBE_API_KEY`, `OPENAI_API_KEY`/`GEMINI_API_KEY`, `PEXELS_API_KEY`/`PIXABAY_API_KEY`를 입력합니다.
4. 배포 후 나온 주소를 앱의 서버 주소에 넣습니다.

> 무료 플랜은 일정 시간 미사용 시 잠들며, 첫 요청에 30~60초가 걸릴 수 있습니다.
> 디스크가 임시라 재시작하면 `/media` 파일이 사라집니다(작업 기록은 인메모리).

## 5. B-roll 소스와 키

| 소스 | 키 | 미디어 | 특징 |
| --- | --- | --- | --- |
| Pexels | `PEXELS_API_KEY` | 세로 HD **영상** → 사진 | 무료 (200req/시간·20k/월), 품질 최고 |
| Pixabay | `PIXABAY_API_KEY` | 세로 **영상** → 사진 | 무료 (100req/분) |
| Openverse | 없음 | CC **사진** | 키 없이 바로 동작, 다국어 검색 |
| Wikimedia Commons | 없음 | CC **사진** | 키 없이 동작, 고해상도 |
| 생성 카드 | 없음 | ffmpeg 애니메이션 | 오프라인 최후 수단 |

- 순서: `pexels → pixabay → openverse → wikimedia → 카드` (`STOCK_PROVIDERS`로 변경 가능)
- 검색 결과·다운로드 클립은 `MEDIA_DIR/stock-cache/`에 캐시되어, 같은 대본을 5개 언어로 만들 때 클립을 한 번만 내려받습니다.
- 장면마다 출처(제공자·작성자·원본 링크·라이선스)를 저장하고 `assets[lang].scenes[].broll`, `assets[lang].credits`로 앱에 전달합니다. **게시 전 라이선스 표기를 확인하세요.**

## 6. 환경변수

| 변수 | 설명 |
| --- | --- |
| `YOUTUBE_API_KEY` | YouTube Data API v3 키. 없으면 샘플 트렌드 데이터 |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | OpenAI 대본·분석 (기본 `gpt-4o-mini`) |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Gemini 대안 (기본 `gemini-2.0-flash`) |
| `PEXELS_API_KEY` / `PIXABAY_API_KEY` | B-roll 실사 영상 (무료 티어) |
| `STOCK_PROVIDERS` | 소스 순서 직접 지정 (예: `pexels,openverse`) |
| `STOCK_VIDEO_ENABLED` | `false`면 사진만 사용 |
| `STOCK_CONCURRENCY` / `STOCK_MAX_BYTES` | 동시 다운로드 수 / 클립 최대 용량 |
| `MAX_SCENE_SECONDS` | 한 문장이 이보다 길면 한 번 더 컷 (기본 6.5초) |
| `PUBLIC_BASE_URL` | 다운로드 링크에 쓸 공개 주소 (비우면 요청 호스트 사용) |
| `MEDIA_DIR` | 결과물 저장 경로 (기본 `server/media`) |
| `TTS_ENABLED` / `RENDER_ENABLED` | 음성/영상 생성 끄기 (`false`) |
| `RENDER_FPS` / `RENDER_PRESET` / `RENDER_CRF` | 렌더링 속도·품질 (무료 티어는 24fps 권장) |
| `JOB_WORKERS` / `MAX_JOBS` / `KEEP_JOBS_HOURS` | 동시 작업 수·보관 수·보관 시간 |

## 7. API

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| GET | `/api/health` | 상태·기능(유튜브/LLM/TTS/ffmpeg/B-roll)·언어 목록 |
| GET | `/api/languages` | 지원 언어와 음성 |
| POST | `/api/trends/analyze` | `{region_code, query, category, max_results, use_llm}` → 고조회수 쇼츠 + 원인 분석 |
| POST | `/api/shorts/generate` | `{topic, keyword, duration, languages[5], voice_tone, style, include_trends}` → 작업 ID (`?sync=true`면 즉시 결과) |
| GET | `/api/shorts/jobs/{id}` | 진행률·단계·대본(`visuals` 장면 큐)·음성/MP4 URL·다운로드 URL |
| DELETE | `/api/shorts/jobs/{id}` | 작업과 파일 삭제 |
| GET | `/media/...` | 생성된 mp3/mp4/jpg (인라인 재생, Range 지원) |
| GET | `/api/media/download/...` | **다운로드**(`Content-Disposition: attachment`), `?inline=true`면 인라인 |

완성된 결과물에는 두 종류의 링크가 함께 옵니다.

| 필드 | 용도 |
| --- | --- |
| `video_url` / `poster_url` / `audio_url` | 앱 안 미리보기(`<video>`, `<audio>`) |
| `video_download_url` / `audio_download_url` | attachment 다운로드 |
| `video_filename` / `audio_filename` | 저장 파일명(`shorts-maker-{job}-ko.mp4`) |

예시:

```bash
curl -s http://127.0.0.1:8000/api/trends/analyze -H 'Content-Type: application/json' \
  -d '{"max_results":6}'

curl -s "http://127.0.0.1:8000/api/shorts/generate?sync=true" -H 'Content-Type: application/json' \
  -d '{"topic":"science","duration":30,"languages":["ko","th","ja","en","es"],
       "voice_tone":"soft_woman","style":"informative"}'

curl -OJ http://127.0.0.1:8000/api/media/download/jobs/{job_id}/ko.mp4   # 파일로 저장
```

## 8. APK 빌드

가장 쉬운 방법은 GitHub Actions입니다.

1. 코드를 `main` 브랜치에 푸시합니다.
2. 저장소 **Actions → Build Android APK**가 자동 실행됩니다(또는 `Run workflow`).
3. 실행 페이지 하단 **Artifacts → `shorts-maker-ai-debug-apk`** 다운로드 → ZIP을 풀면 `app-debug.apk`.
4. 갤럭시로 옮겨 설치합니다(출처를 알 수 없는 앱 허용 필요).

Android Studio에서 열고 `gradle assembleDebug`로 빌드해도 됩니다. (Android SDK 35, Gradle 8.9+, JDK 17)

## 9. 테스트

```bash
cd server
pip install -r requirements.txt pytest
python -m pytest -q                     # 34 passed (TTS/렌더링 비활성, 빠름)
python tests/manual_e2e.py ko,th        # 실제 TTS + B-roll 다운로드 + ffmpeg 렌더링
```

웹 앱은 `node --check app.js && node --check sw.js && node --check demo-data.js`로 문법을 확인합니다.

## 10. 알아둘 점

- YouTube `search` 호출은 쿼터를 100 units 사용합니다. 기본은 `videos.list`(1 unit)만 씁니다.
- 서버가 재시작되면 진행 중이던 작업 기록은 사라집니다(파일은 `KEEP_JOBS_HOURS`까지 유지).
- B-roll은 API 키가 없으면 **무료 사진(Openverse·Wikimedia) + Ken Burns 모션**으로 채워집니다. 키를 넣으면 실제 HD 세로 영상 클립으로 바뀝니다.
- 사진을 9:16으로 자를 때는 가운데를 기준으로 크롭합니다. 피사체가 가장자리에 있는 사진은 일부가 잘릴 수 있습니다.
- 생성된 영상은 자동 결과물입니다. **게시 전 사실관계·저작권·초상권·B-roll 라이선스**를 반드시 확인하세요.
- 앱은 로컬 http 서버 테스트를 위해 cleartext 통신을 허용합니다. 운영 시에는 https 서버를 사용하세요.
- `app/src/main/assets/www/`의 웹 파일은 다음 APK 빌드 때 앱에 포함됩니다. Acode로 수정할 수 있지만 APK 컴파일은 Android Studio나 GitHub Actions가 필요합니다.
