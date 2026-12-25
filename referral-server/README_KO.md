# 공부 타이머 v0.5 — 추천 코드 서버 (`referral-server/`)

신규 사용자가 친구의 추천 코드를 입력하고 **첫 집중 1세션**을 완료하면, 추천자와 신규 사용자 **양쪽 모두 72시간(3일) 광고 끄기**를 받는 기능의 가벼운 백엔드입니다.

| 파일 | 용도 |
| --- | --- |
| `Code.gs` | **Google Apps Script 웹앱**용 (현재 배포본 — 무료, 카드 불필요). Script Properties에 저장 |
| `privacy.html` | Apps Script HTML 파일 `privacy` — `?page=privacy`로 제공되는 공개 개인정보 처리방침 (`downloads/play-store-assets/privacy-policy.html`과 동일) |
| `server.py` | Python 3 표준 라이브러리만 쓰는 자체 호스팅용 서버 (JSON 파일 저장). 로컬 테스트·다른 호스팅용 |
| `test_server.py` | `server.py` 단위·HTTP 테스트 12개 |
| `test_codegs.py` | `Code.gs`를 QuickJS로 실행해 API·`?page=privacy` 39개 케이스 검증 (`pip install quickjs` 필요) |

## 현재 배포된 서버 (Google Apps Script)

- 프로젝트: **공부 타이머 추천 코드 서버** (`dh6442@gmail.com` 계정)
- 편집 URL: <https://script.google.com/home/projects/1hwa2y6mqjZcK3Mf7Aet0u9GbXciuuuxWUWR8IbXdlOcYK9U0a0U0PGNm/edit>
- 웹앱 URL(앱에 연결됨):
  `https://script.google.com/macros/s/AKfycbwSnBpNAsTTzmqICa2MV7trAYRnPcQ09Lfc8BQANtffw2bVxHxnJJcaFNYvRI28uoFCOw/exec`
- 공개 개인정보 처리방침 URL (Play 스토어 등록용):
  `https://script.google.com/macros/s/AKfycbwSnBpNAsTTzmqICa2MV7trAYRnPcQ09Lfc8BQANtffw2bVxHxnJJcaFNYvRI28uoFCOw/exec?page=privacy`
- 배포 설정: 실행 주체 **나(dh6442@gmail.com)**, 액세스 권한 **모든 사용자(Anyone)**
- 데이터 저장: Script Properties (`st05_u_<deviceId>`, `st05_c_<code>`, `st05_l_<deviceId>`)
- 앱 연결: `study-timer/gradle.properties`의 `referralServerUrl=` 값 → `@string/referral_server_url` → `ReferralManager`

### 코드를 고쳐 다시 배포할 때

1. 위 편집 URL → `Code.gs` 전체를 새 내용으로 교체 → 저장(Ctrl+S)
   - `privacy.html`이 없으면 Files **+ → HTML**로 이름 `privacy`(확장자 .html 자동) 파일을 만들고 로컬 `privacy.html` 내용을 붙여 저장
2. **Deploy → Manage deployments → (현재 배포) 연필(Edit) → Version: New version → Deploy**
   - "New deployment"를 새로 만들면 URL이 바뀌므로 반드시 기존 배포를 수정합니다. URL이 바뀌면 `gradle.properties`도 함께 바꾸고 APK를 다시 빌드하세요.
3. 테스트 데이터 지우기: **Project Settings → Script properties**에서 `st05_`로 시작하는 항목 삭제

### Apps Script 한도 참고 (무료 소비자 계정)

- Script runtime: 하루 90분 / 실행 6분(요청당) — 이 API는 요청당 수십 ms라 수천 명도 여유
- Properties 쓰기: 하루 50,000회 수준 — 사용자 1명당 claim/complete 시 2~5회
- URL Fetch는 쓰지 않음(외부 호출 없음)

## API

앱은 Apps Script의 `.../exec` URL에 `?action=` 쿼리로 호출합니다.
`server.py`는 같은 action 쿼리와 함께 REST 경로(`/referral/issue` 등)도 제공합니다.

| 기능 | REST (server.py) | Apps Script (배포본) | 본문 / 쿼리 |
| --- | --- | --- | --- |
| 내 코드 발급(멱등) | `POST /referral/issue` | `POST ?action=issue` | `{"deviceId":"<32 hex>"}` |
| 친구 코드 등록 | `POST /referral/claim` | `POST ?action=claim` | `{"deviceId":"...","code":"ABC2345"}` |
| 첫 세션 완료 확정 | `POST /referral/complete` | `POST ?action=complete` | `{"deviceId":"..."}` |
| 내 상태 조회 | `GET /referral/status?deviceId=...` | `GET ?action=status&deviceId=...` | — |
| 헬스 체크 | `GET /health` | `GET ?action=health` | — |
| 개인정보 처리방침 페이지 | (해당 없음) | `GET ?page=privacy` | — (HTML) |

`?page=privacy`만 HTML(`privacy.html`)을 반환하고, 그 밖의 요청은 항상 JSON입니다. 성공 `{"ok":true, ...}`, 실패 `{"ok":false, "error":"<code>", "message":"..."}`.

### 상태 응답 예시

```json
{
  "ok": true,
  "deviceId": "a1b2c3...",
  "code": "K7M2Q9X",
  "invitedCount": 2,
  "rewardedCount": 1,
  "pendingCount": 1,
  "bannerOffUntil": 1798441940822,
  "claimStatus": "pending",
  "claimedCode": "FRN992P",
  "serverTime": 1798182740822
}
```

- `code`: 내 추천 코드(7자리, 헷갈리는 `0/O/1/I` 제외 32자 알파벳)
- `invitedCount`: 내 코드로 들어온 친구 수(대기+완료)
- `rewardedCount`: 내 코드로 들어온 친구 중 첫 세션을 끝낸 수 = 내가 받은 72시간 보상 횟수
- `pendingCount`: `invitedCount - rewardedCount`
- `bannerOffUntil`: 서버가 계산한 내 광고 끄기 만료 시각(epoch ms). 앱은 `max(앱의 banner_off_until, 이 값)`으로 반영
- `claimStatus`: `none` / `pending` / `completed`, `claimedCode`: 내가 입력한 친구 코드

### 오류 코드

| error | 의미 |
| --- | --- |
| `invalid_device` | deviceId 형식 오류(8~64자 영숫자·`_`·`-`) |
| `invalid_code` | 코드 형식 오류(영숫자 6~8자) |
| `not_found` | 없는 추천 코드 |
| `self_referral` | 자신의 추천 코드 입력 |
| `already_claimed` | 이미 다른 코드를 입력한 기기 |
| `invalid_json` / `not_found`(경로) / `server_error` | 요청 오류 |

### 보상 규칙

- `claim` 시점: 기기당 1회만 가능, 본인 코드 불가, 없는 코드 불가 → `pending`
- `complete`: `pending`인 기기가 있으면 완료 처리하고
  - 신규 사용자 `bannerOffUntil = max(now, 기존) + 72h`
  - 추천자 `bannerOffUntil = max(now, 기존) + 72h`, `rewardedCount += 1`
- 같은 기기의 `complete` 재호출은 멱등(추가 보상 없음)
- 추천자가 여러 친구를 초대하면 72시간이 **누적 연장**됩니다

## 앱과의 연결

`study-timer/gradle.properties`:

```properties
referralServerUrl=https://script.google.com/macros/s/.../exec
```

- 값이 비어 있으면 앱은 **서버 미연결(데모 모드)**로 동작합니다: 다이얼로그에 안내 문구가 뜨고, 내 코드 생성·코드 입력·첫 세션 완료 시 로컬 72시간 적용까지 기기 안에서 테스트할 수 있습니다.
- Apps Script URL(`.../exec` 또는 `script.google.com`)이면 `?action=` 방식으로, 그 외 URL이면 `/referral/<action>` REST 방식으로 호출합니다.
- 서버는 POST에 302(script.googleusercontent.com)로 답하므로 앱의 `ReferralManager`가 리다이렉트를 직접 따라갑니다.

## 자체 호스팅 (`server.py`)

```bash
cd referral-server
python3 server.py                 # http://0.0.0.0:8787 , 데이터 ./data.json
PORT=9000 REFERRAL_DATA_FILE=/tmp/referral.json python3 server.py
python3 -m unittest test_server   # 12개 테스트
```

- 외부 의존성 없음(Python 3.8+). JSON 파일에 `users` / `codes` / `claims`를 저장하고 파일 락으로 동시성을 보호합니다.
- 무료 호스팅(Render/Railway/Fly.io 등)에 올릴 때는 `PORT` 환경변수를 그대로 쓰고, 데이터가 유지되도록 디스크 볼륨을 붙이세요.
- HTTPS URL이면 앱에 그대로 넣을 수 있습니다.

## 데이터·프라이버시·어뷰징 한계

- 기기 ID는 폰에서 만든 **익명 해시**(`sha256("study-timer-referral:" + ANDROID_ID)` 앞 32자리)만 전송됩니다. 이름·이메일·광고 ID는 수집하지 않습니다. ANDROID_ID를 못 읽으면 설치 시 만든 UUID를 해시합니다.
- 웹앱 URL은 공개 URL이라 누구나 호출할 수 있습니다(앱에 내장되므로 추출 가능). 다음 방어까지만 서버가 보장합니다:
  - 기기당 코드 입력 1회, 자기 코드 입력 차단, 없는 코드 차단
  - `complete` 1회만 보상(멱등)
- 강한 어뷰징 방지(기기 위조·재설치 반복)는 서버가 deviceId를 자기신고로 받는 구조상 한계가 있습니다. 실제 서비스에서는 Play Integrity API 토큰 검증이나 로그인(Google/이메일) 연동이 필요합니다.
- 테스트로 만든 기록(`deviceId` `aaaa...`, `bbbb...`, `cccc...`, `dddd...`)이 Script Properties에 남아 있을 수 있습니다. Project Settings → Script properties에서 `st05_` 항목을 지우면 초기화됩니다.
