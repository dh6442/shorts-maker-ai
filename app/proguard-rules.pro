# =====================================================================
# 공부 타이머 (com.dh6442.studytimer) — R8/ProGuard 규칙
# 릴리스 빌드: minifyEnabled true + shrinkResources true
# =====================================================================

# 스택트레이스 줄번호 유지 — 로컬 크래시 로그(CrashLog → files/last_crash.txt)에서
# 난독화된 클래스명 대신 원래 줄 번호를 볼 수 있게 합니다.
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile

# --- AndroidManifest.xml 진입점 (Application / Activity / AppWidgetProvider) ---
-keep class com.dh6442.studytimer.StudyTimerApp { *; }
-keep class com.dh6442.studytimer.MainActivity { *; }
-keep class com.dh6442.studytimer.StudyWidgetProvider { *; }

# --- 로컬 크래시 기록기 (UncaughtExceptionHandler에서 호출) ---
-keep class com.dh6442.studytimer.CrashLog { *; }

# --- 추천 코드(친구 초대 · 72시간 광고 끄기) 클라이언트 ---
-keep class com.dh6442.studytimer.ReferralManager { *; }
-keep class com.dh6442.studytimer.ReferralManager$* { *; }
-keep interface com.dh6442.studytimer.ReferralManager$* { *; }

# --- XML 레이아웃에서 inflate 하는 커스텀 뷰 ---
-keep class com.dh6442.studytimer.ProgressRingView { *; }
-keep class com.dh6442.studytimer.BarChartView { *; }

# --- Google AdMob (Mobile Ads SDK) ---
# SDK가 자체 consumer 규칙을 포함하지만, 공식 문서의 권장 keep 규칙을 명시해 둡니다.
-keep public class com.google.android.gms.ads.** { public protected *; }
-keep public class com.google.ads.** { public protected *; }
-dontwarn com.google.android.gms.**
