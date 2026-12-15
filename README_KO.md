# SHORTS MAKER AI v0.2 Android 프로젝트

이 프로젝트는 기존 HTML 시제품을 Android WebView 앱으로 감싼 Android Studio 프로젝트입니다.

## 포함 기능
- 세로형 안드로이드 앱 셸 및 앱 아이콘
- HTML/CSS/JS 시제품 내장(인터넷 없이 기본 데모 실행)
- WebView 로컬 저장소를 통한 작업 기록 저장
- Android 네이티브 클립보드 복사
- TXT 결과물을 휴대폰 다운로드 폴더에 저장

## 중요 제한
이 버전은 UI/데모 시제품입니다. YouTube 실시간 인기 영상 수집, 실제 LLM 대본 생성, 실제 TTS 음성 생성, MP4 렌더링, YouTube 게시 기능은 아직 API 서버와 연결되지 않았습니다. API 키를 APK 안에 직접 넣으면 안 됩니다.

## APK 빌드
가장 쉬운 방법은 GitHub Actions입니다.
1. 이 폴더의 파일을 GitHub 저장소 루트에 업로드합니다.
2. 저장소의 Actions 탭을 엽니다.
3. `Build Android APK` 워크플로를 선택하고 `Run workflow`를 누릅니다.
4. 완료된 실행 페이지 하단 Artifacts에서 `shorts-maker-ai-debug-apk`를 다운로드합니다.
5. ZIP을 풀고 `app-debug.apk`를 갤럭시로 옮겨 설치합니다.

또는 Android Studio에서 이 폴더를 열고 `gradle assembleDebug`를 실행하면 됩니다. 빌드에는 Android SDK 35와 Gradle 8.9 이상이 필요합니다.

## 스마트폰에서 Acode로 수정
- 압축을 풀고 프로젝트 폴더 안 `app/src/main/assets/www/` 폴더를 엽니다.
- `index.html`, `styles.css`, `app.js`를 수정합니다.
- 수정한 웹 파일은 다음 APK 빌드 때 앱에 포함됩니다.

Acode는 코드 편집기이며 APK 컴파일러는 아닙니다. APK 빌드에는 Android Studio 또는 GitHub Actions 같은 빌드 환경이 필요합니다.
