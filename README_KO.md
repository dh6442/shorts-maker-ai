# ⏱️ 공부 타이머 (Study Timer) v0.6

정덕현님이 안드로이드 폰에 바로 설치해 써 볼 수 있는 **초간단 공부 타이머 + 리포트** 앱입니다.
다크/집중 테마 · **영어(기본) / 한국어** 다국어 UI · Google AdMob 테스트 광고(배너 + 보상형)가 들어 있습니다. (v0.4부터 글로벌 출시 대비 기본 리소스는 영어, `values-ko`는 한국어)

## 주요 기능

- **뽀모도로 모드**: 기본 25분 집중 / 5분 휴식, 원탭 프리셋 **25분 · 50분 · 90분**
  - 집중이 끝나면 알림음·진동과 함께 오늘 순공시간과 완료 세션 수에 자동 기록되고, 5분 휴식 단계로 넘어갑니다.
  - 휴식 중에는 "휴식 건너뛰기"로 바로 다음 집중을 준비할 수 있습니다.
- **자유 스톱워치 모드**: 순공시간을 자유롭게 측정
  - 일시정지할 때마다 측정한 시간이 오늘 순공시간에 바로 반영됩니다.
  - 초기화할 때 측정 시간이 1분 이상이면 완료 세션 1회로 기록됩니다.
- **큰 원형 프로그레스 + 타이머 숫자**: 집중(초록) · 휴식(파랑) · 스톱워치(노랑) 색으로 구분
- **시작 · 일시정지 · 초기화** 버튼
- **화면 꺼짐 방지(FLAG_KEEP_SCREEN_ON) 토글**: 기본 ON, 타이머가 실행 중일 때만 화면을 켜 둡니다.
- **오늘의 순공시간 · 완료 세션 수**: 날짜별(`yyyy-MM-dd`)로 로컬 영구 저장(v0.3부터 `StudyHistoryStore`가 모든 날짜 기록을 보관, v0.2의 오늘 기록은 첫 실행 시 해당 날짜로 자동 이관)
- **일간 · 주간 · 월간 리포트 (v0.3)**: 상단 **타이머 / 리포트** 탭으로 전환
  - 리포트 상단 **일간 · 주간 · 월간** 세그먼트 탭, `‹` / `›`로 이전 기간 이동(현재 기간이면 `오늘` 칩으로 복귀)
  - **일간**: 선택한 날의 총 순공시간 · 완료 세션 수 · 목표 달성률, 일일 목표 프로그레스 바(기본 2시간, `목표 변경`으로 30분~5시간 선택)
  - **주간**: 월~일 이번 주 총 순공시간 · 일평균 · 완료 세션 수 + **요일별 막대그래프**(커스텀 `BarChartView`)
  - **월간**: 이번 달 총 순공시간 · 공부한 일수 · 일평균 + **주차별(1~6주) 막대그래프**와 최고 기록
- **과목별 공부 기록 (v0.4)**: 타이머 화면 상단 과목 칩(일반 · 영어 · 자격증 · 독서 · 코딩 + `+ 추가`). 사용자 과목 추가/길게 눌러 삭제, 선택한 과목으로 날짜 × 과목별 기록 저장(기존 v0.3 기록은 일반 과목으로 유지). 리포트 아래쪽에 기간별 과목 시간·비율(%) 요약 카드.
- **D-Day 한 줄 배지 (v0.4)**: 헤더 아래 배지(미설정 `+ D-Day 설정`, 설정 시 `D-30 · 시험명` / 당일 `D-Day · 시험명` / 지난 날 `D+3 · 시험명`). 탭하면 제목과 목표 날짜(DatePickerDialog) 설정·초기화.
- **홈 화면 위젯 (v0.4)**: 다크 테마 `StudyWidgetProvider` — 오늘 순공시간 + D-Day(설정 시), 탭하면 앱 실행. 기록·D-Day가 바뀔 때마다 즉시 갱신.
- **타이머 종료 알림**: 알람 스트림 비프음 2회 + 진동 패턴
- **하단 고정 배너 광고**(Google AdMob 테스트 ID)와 **"광고 보고 24시간 배너 끄기"** 보상형 광고 버튼
  - 배너 영역(adFrame)에는 **코드에서 만든 AdView**가 들어갑니다. XML로 만든 AdView는 `ads:adSize`/`ads:adUnitId`가 이미 설정된 상태라, 코드에서 `setAdSize()`·`setAdUnitId()`를 다시 부르면 SDK가 `IllegalStateException("The ad size can only be set once on AdView.")`를 던져 앱이 즉시 종료됩니다(v0.1 튕김의 원인).
  - 광고·진동·사운드 같은 부가 기능은 모두 try-catch로 보호되어 실패해도 타이머는 정상 동작합니다.
- **로컬 크래시 기록**: 처리되지 않은 예외로 앱이 종료되면 스택트레이스를 앱 내부 저장소(`files/last_crash.txt`)에 남기고, 다음 실행 때 화면 맨 아래 조그마한 **"⚠ 지난 실행 오류 기록 보기"** 링크로 확인·복사·삭제할 수 있습니다(정상 화면에서는 보이지 않음).
- **🎁 친구 초대 · 72시간 광고 끄기 (v0.5)**: 타이머 화면 하단 카드의 `🎁 친구 초대 · 72시간 광고 끄기` 버튼 →
  - **내 추천 코드**(7자리, `알파벳 32자` 혼동 없는 문자) + `복사하기` / `공유하기(Share Sheet)` + 추천으로 들어온 친구 수·받은 72시간 보상 횟수
  - **친구 코드 입력** → `적용하기`. 기기당 1회, 본인 코드 불가, 이미 입력했으면 안내
  - 친구가 코드를 입력한 뒤 **첫 집중 1세션(뽀모도로 집중 1회 완료 또는 스톱워치 1분 이상 측정 후 일시정지/초기화)** 을 완료하면 서버에 완료 신호를 보내 **나와 친구 양쪽에 72시간 광고 스킵**이 적용됩니다(기존 `banner_off_until` 연장 방식)
  - 앱을 열 때마다(`onResume`) 서버에서 새 보상을 확인해 `banner_off_until`에 자동 반영
  - 서버: `gradle.properties`의 `referralServerUrl`(현재 Google Apps Script 웹앱으로 배포된 무료 서버) · 비어 있으면 **서버 미연결(데모 모드)** 안내와 함께 로컬 데모/테스트 동작
  - 서버 소스·API·배포 안내: `referral-server/` (`Code.gs` Apps Script용, `server.py` 자체 호스팅용, 테스트 포함)
- **☕ 개발자 응원하기 (v0.5)**: 하단 카드 버튼. `gradle.properties`의 `coupangPartnersUrl`이 `http(s)` URL이면 외부 브라우저로 열고 감사 토스트, 비어 있으면 "곧 쿠팡 파트너스 링크가 연결될 예정이에요! (현재 테스트 모드)" 안내. 버튼 아래에 쿠팡 파트너스 규정 준수 문구("쿠팡 파트너스 활동의 일환으로 일정액의 수수료를 제공받을 수 있습니다." / EN: "May earn a small affiliate commission at no extra cost to you.")를 항상 표시
- **🔕 공부 방해금지 (v0.6)**: 타이머 화면의 `🔕 공부 방해금지` 토글 카드(오른쪽 `켜짐`/`꺼짐` 배지, 켜면 카드가 초록색으로 강조)
  - **켜기**: `ACCESS_NOTIFICATION_POLICY`(방해 금지 접근) 권한을 확인하고, 없으면 안내 다이얼로그 → `Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS`로 이동. 돌아왔을 때 권한이 허용되어 있으면 자동으로 방해 금지 모드를 켭니다.
  - 켤 때 현재 `NotificationManager.getCurrentInterruptionFilter()`를 `SharedPreferences`(`dnd_prev_filter`)에 백업한 뒤 `INTERRUPTION_FILTER_NONE`(전화·알림 완전 차단) → `ALARMS` → 기기 미지원 시 `PRIORITY` 순으로 적용합니다.
  - **인터넷 패널**: Android 10(API 29)+ 정책상 앱이 와이파이·모바일 데이터를 직접 끌 수 없으므로, 네트워크(Wi-Fi·셀룰러 등)가 연결되어 있으면 켠 직후 `Settings.Panel.ACTION_INTERNET_CONNECTIVITY` 시스템 인터넷 패널을 띄워 한 화면에서 바로 끌 수 있게 합니다. API < 29 또는 패널 미지원 기기는 `Settings.ACTION_WIRELESS_SETTINGS`로 대체합니다.
  - **끄기**: 백업해 둔 이전 방해 금지 필터로 자동 복원하고, 네트워크가 아직 꺼져 있으면 토스트로 다시 켜는 방법을 안내합니다.
  - 다국어: `dnd_*` 문자열 19키를 EN/KO에 동일하게 추가.

## AdMob ID 바꾸는 방법 (한 곳만 수정)

모든 AdMob ID는 `gradle.properties`에 모여 있습니다.

```properties
admobAppId=ca-app-pub-3940256099942544~3347511713
admobBannerUnitId=ca-app-pub-3940256099942544/6300978111
admobRewardedUnitId=ca-app-pub-3940256099942544/5224354917
referralServerUrl=https://script.google.com/macros/s/AKfycbwSnBpNAsTTzmqICa2MV7trAYRnPcQ09Lfc8BQANtffw2bVxHxnJJcaFNYvRI28uoFCOw/exec
coupangPartnersUrl=
```

1. [AdMob 콘솔](https://admob.google.com)에서 앱을 등록하고 **앱 ID**(`~` 포함)와 **배너 광고 단위 ID**, **보상형 광고 단위 ID**(`/` 포함)를 발급받습니다.
2. 위 `gradle.properties`의 세 줄을 본인 ID로 바꿉니다.
   - `app/build.gradle`이 `admobAppId`는 `AndroidManifest.xml`의 `com.google.android.gms.ads.APPLICATION_ID` 메타데이터로,
   - `admobBannerUnitId` / `admobRewardedUnitId`는 각각 `@string/admob_banner_unit_id`, `@string/admob_rewarded_unit_id` 리소스로 자동 주입합니다.
3. 커밋 후 푸시하면 GitHub Actions가 새 APK를 빌드합니다.

> 지금 들어 있는 값은 Google 공식 **테스트 광고 ID**입니다. 실제 ID로 바꾸기 전까지는 테스트 광고만 표시되며 수익이 발생하지 않습니다.

## 빌드

- 로컬: Android SDK + JDK 17 + Gradle 8.9 (Gradle wrapper 포함: `./gradlew`)
  - 디버그 APK: `./gradlew assembleDebug` → `app/build/outputs/apk/debug/app-debug.apk`
  - **Play 스토어 릴리스 AAB: `./gradlew bundleRelease` → `app/build/outputs/bundle/release/app-release.aab`**
- GitHub Actions: `.github/workflows/build-apk.yml` (`study-timer-v0.1` 브랜치 수동 실행 `workflow_dispatch`)
  - `assembleDebug` 실행(CI에서는 `app/build.gradle` 훅으로 `bundleRelease`까지 이어짐) → 디버그 APK 아티팩트 `shorts-maker-ai-debug-apk` (워크플로 파일은 권한상 수정할 수 없어 아티팩트 이름은 그대로입니다)

## 릴리스 서명 · Play 스토어 `.aab` 준비

Play 스토어 업로드용 **Android App Bundle(`.aab`)** 은 `release` 빌드 타입으로 만듭니다. `release`는 `minifyEnabled true` + `shrinkResources true`(R8, 규칙은 `app/proguard-rules.pro`)로 코드·리소스를 줄이고, 업로드 키가 있으면 그 키로 서명합니다.

### 업로드 키 (로컬 전용 · 커밋 금지)
- 키스토어: `keystore/study-timer-upload.jks` — `.gitignore` 대상이라 git에 올라가지 않습니다.
- 별칭(alias): `study-timer-upload` · RSA 2048 · SHA256withRSA · 유효기간 10,000일 (2026-12-25 ~ 2054-05-12)
- 비밀번호: Pickle 금고의 이름 있는 비밀값 **`STUDY_TIMER_KEYSTORE_PASSWORD`** 에 보관 (앱 금고 화면에서 확인)
- ⚠ 이 키와 비밀번호를 잃으면 같은 앱을 업데이트할 수 없습니다. 안전한 곳에 반드시 백업하세요. (Play App Signing을 쓰면 업로드 키는 재설정 요청 가능)

### 서명 설정 (둘 중 하나)
1. `keystore.properties.example`을 같은 위치의 `keystore.properties`로 복사해 `storePassword`/`keyPassword`를 채웁니다. (`.gitignore` 대상)
2. 또는 환경변수: `STUDY_TIMER_KEYSTORE_FILE`, `STUDY_TIMER_KEYSTORE_PASSWORD`, `STUDY_TIMER_KEY_ALIAS`(기본 `study-timer-upload`), `STUDY_TIMER_KEY_PASSWORD`(기본값 = storePassword)
- 값이 없으면(예: CI) 릴리스 빌드는 디버그 키로 대신 서명하지 않고 **미서명(unsigned)** `.aab`를 만듭니다.
- R8 keep 규칙(`app/proguard-rules.pro`): AdMob(`com.google.android.gms.ads.**`, `com.google.ads.**`), `CrashLog`, `StudyWidgetProvider`, `ReferralManager`(+ 콜백 인터페이스), `MainActivity`/`StudyTimerApp`, 커스텀 뷰(`ProgressRingView`, `BarChartView`).

### 앱 아이콘
- Play 등록용 `icon-512x512.png`(다크 네이비 + 에메랄드 타이머 링)를 기준으로 `mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/ic_launcher.png`(48~192 px)·`ic_launcher_round.png`(원형), adaptive icon(`mipmap-anydpi-v26/ic_launcher.xml`, `ic_launcher_foreground.png`·`ic_launcher_background.png`)와 모노크롬 레이어(`drawable/ic_launcher_monochrome.xml`)를 생성해 반영했습니다. `AndroidManifest.xml`의 `android:icon`/`android:roundIcon`이 `@mipmap/...`를 가리킵니다. 생성 스크립트: 작업 공간 `play-store-assets-build/make_launcher_icons.py`
- CI의 `study-timer-v0.1` 브랜치 워크플로(`build-apk.yml`)는 `assembleDebug`만 실행하고 `workflows` 권한이 없어 고칠 수 없어서, `app/build.gradle`에서 CI(`GITHUB_ACTIONS=true`)일 때만 `assembleDebug` → `bundleRelease`가 이어서 돌도록 묶어 두었습니다. 로컬에는 영향 없고 CI에서도 `-PskipReleaseBundle`로 끌 수 있습니다.

## 설치

1. 폰에서 APK를 엽니다. (출처를 알 수 없는 앱 설치 허용 필요)
2. 앱 이름: **공부 타이머** · 패키지: `com.dh6442.studytimer`

## v0.6 기준

- `versionName 0.6` / `versionCode 6`
- **v0.5 → v0.6 추가: 🔕 공부 방해금지(무음 자동 전환 + 시스템 인터넷 패널)**
  - `AndroidManifest.xml`: `ACCESS_NOTIFICATION_POLICY` 권한 추가.
  - `MainActivity`: 방해 금지 카드(`dndCard`·`tvDndBadge`·`tvDndDesc`)·권한 안내 다이얼로그·`enableDnd`/`applyDndFilter`/`restoreDnd`/`handleDndPendingAction`/`isNetworkAvailable`/`openInternetPanel`/`updateDndUi` 추가. 상태 키는 `study_timer` SharedPreferences의 `dnd_*`.
  - `activity_main.xml` + `drawable/bg_card_active.xml`·`bg_badge_on.xml`·`bg_badge_off.xml`: 토글 카드와 켜짐/꺼짐 배지.
  - `values`/`values-ko` 문자열에 `dnd_*` 19키 추가, `app_version`을 v0.6으로 갱신.

## v0.5 기준

- `versionName 0.5` / `versionCode 5`
- **v0.4 → v0.5 추가: 추천 코드(72시간 광고 스킵)·개발자 응원하기**
  - 신규 `ReferralManager`: 기기 익명 ID(`sha256(ANDROID_ID)` 32자리, 불가 시 설치 UUID 해시), `issue`/`claim`/`complete`/`status` HTTP 호출(`HttpURLConnection`, Apps Script 302 리다이렉트 수동 처리), SharedPreferences 상태(`referral_*`), 72h `banner_off_until` 연장, 로컬 데모 모드.
  - `MainActivity`: 하단 카드 `btnReferral`(친구 초대 다이얼로그 `dialog_referral.xml`)·`btnSupportDev`(외부 브라우저 `ACTION_VIEW`)·`tvAffiliateNotice`. 추천 보상은 뽀모도로 집중 완료·스톱워치 1분 이상 측정 완료 시 `onFocusSessionCompleted()`로 확정.
  - `gradle.properties`: `referralServerUrl`(배포된 Apps Script 웹앱 URL), `coupangPartnersUrl`(비어 있음) → `app/build.gradle`에서 `@string/referral_server_url`, `@string/coupang_partners_url`로 주입.
  - 다국어: EN/KO 각각 문자열 161키(동일 키 셋), `referral_*` 26키 + `support_dev_*`/`affiliate_notice` 5키 추가.
  - `referral-server/`: `Code.gs`(Google Apps Script 웹앱, Script Properties 저장), `server.py`(stdlib 자체 호스팅용 REST·action 겸용), `test_server.py`(12 테스트), `README_KO.md`.

## v0.4 기준

- `versionName 0.4` / `versionCode 4`
- **v0.3 → v0.4 추가: 과목·D-Day·위젯·글로벌화**
  - `StudyHistoryStore` 확장: 날짜 × 과목별 순공시간/세션(`sub_s_<날짜>_<과목>`, `sub_c_<날짜>_<과목>`), 사용자 과목 목록(`custom_subjects` JSON), 선택 과목(`selected_subject`). 기존 v0.3 합계(`s_`, `c_`)는 그대로 두고 과목 미지정분은 기본 과목(`general`)으로 계산해 손실 없이 유지. 과목 삭제 시 기록은 기본 과목으로 이동.
  - `MainActivity` · `activity_main.xml`: D-Day 한 줄 배지(`tvDdayBadge`), 가로 스크롤 과목 칩(`subjectRow`, `+ 추가`), 리포트 하단 과목별 요약 카드(`subjectReportContainer`, 시간·비율%·진행 바).
  - 신규 `StudyFormat`: 단위·세션/일수 복수형(`plurals`)·날짜 패턴·D-Day 계산을 로케일 리소스 기반으로 처리.
  - 신규 `StudyWidgetProvider` + `res/layout/widget_study.xml` + `res/xml/study_widget_info.xml`: 다크 홈 화면 위젯(오늘 순공시간·D-Day·탭 실행). 매니페스트에 `APPWIDGET_UPDATE` receiver 등록, 기록 갱신 시 `AppWidgetManager.updateAppWidget` 즉시 호출.
  - 다국어: `res/values/strings.xml` 영어 기본, `res/values-ko/strings.xml` 한국어 전체 번역(문자열 131키 동일). 코드·레이아웃 하드코딩 한국어 제거(`BarChartView`, `ProgressRingView` 포함).
  - 신규 기능(과목 추가/삭제, D-Day DatePicker, 위젯 갱신, 다국어 포맷) 모두 try/catch 보호.

## v0.3 기준

- `versionName 0.3` / `versionCode 3`
- **v0.2 → v0.3 추가: 일간·주간·월간 리포트**
  - 신규 `StudyHistoryStore`: SharedPreferences(`study_history`)에 날짜별 순공시간(`s_yyyy-MM-dd`)·완료 세션 수(`c_yyyy-MM-dd`) 저장. v0.2의 `stat_date/stat_seconds/stat_sessions` 값은 최초 실행 시 해당 날짜 기록으로 1회 이관.
  - 신규 `BarChartView`: 요일별(월~일) / 주차별(1~6주) 막대그래프 커스텀 Canvas View(값 라벨 자동 축소, 트랙·강조색, 빈 상태 문구).
  - `MainActivity` · `activity_main.xml`: 상단 `타이머 / 리포트` 탭, 리포트의 `일간 / 주간 / 월간` 세그먼트, `‹ ›` 기간 이동, `오늘` 복귀, 일일 목표 다이얼로그, 하단 AdMob 배너 영역은 그대로 유지.
  - 리포트 렌더링·탭·기간 이동·목표 설정·그래프 그리기 전체를 try/catch로 보호.

## v0.2 기준

- `versionName 0.2` / `versionCode 2`
- **v0.1 → v0.2 수정: 실행 직후 즉시 튕김**
  - 원인: `activity_main.xml`의 `<com.google.android.gms.ads.AdView ads:adSize="BANNER" ads:adUnitId="...">`로 이미 광고 크기와 단위 ID가 설정된 AdView에 대해, `MainActivity.loadBanner()`가 시작 직후 `setAdSize()`와 `setAdUnitId()`를 다시 호출 → Mobile Ads SDK 내부에서 `IllegalStateException`이 발생해 메인 스레드가 종료.
  - 수정: XML AdView 제거 → 코드에서 `new AdView(this)`로 생성해 `setAdUnitId()`·`setAdSize(adaptive)`를 **딱 한 번씩만** 호출(적응형 배너 계산 실패 시 `AdSize.BANNER`로 폴백). 광고 초기화/로드/보상형·진동·사운드·토스트는 모두 try-catch로 보호. 배너 로드 실패 시 빈 광고 영역을 숨김. 로컬 크래시 기록/확인 기능 추가(`StudyTimerApp`, `CrashLog`).
- `minSdk 23` (Android 6.0+) / `targetSdk 35`
- `com.google.android.gms:play-services-ads:24.2.0`

## v0.1 기준

- `versionName 0.1` / `versionCode 1`
- `minSdk 23` (Android 6.0+) / `targetSdk 35`
- `com.google.android.gms:play-services-ads:24.2.0`
