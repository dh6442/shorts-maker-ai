package com.dh6442.studytimer;

import android.content.Context;
import android.content.SharedPreferences;

/**
 * 날짜별 공부 기록 영구 저장소 (v0.3).
 *
 * SharedPreferences("study_history")에 날짜(yyyy-MM-dd)별로
 * - 순공시간(초)  키: "s_" + yyyy-MM-dd
 * - 완료 세션 수  키: "c_" + yyyy-MM-dd
 * 를 저장합니다. v0.2의 "오늘 하루치" 키(stat_date / stat_seconds / stat_sessions)에
 * 남아 있는 기록은 최초 실행 시 해당 날짜로 한 번만 이관합니다.
 */
final class StudyHistoryStore {

    private static final String PREFS = "study_history";
    private static final String PREFIX_SECONDS = "s_";
    private static final String PREFIX_SESSIONS = "c_";

    // v0.2 이전 버전이 "study_timer" prefs에 오늘 하루치로만 남기던 키들
    private static final String LEGACY_KEY_STAT_DATE = "stat_date";
    private static final String LEGACY_KEY_STAT_SECONDS = "stat_seconds";
    private static final String LEGACY_KEY_STAT_SESSIONS = "stat_sessions";
    private static final String KEY_MIGRATED = "legacy_today_migrated";

    private final SharedPreferences prefs;

    StudyHistoryStore(Context context) {
        Context app = context.getApplicationContext();
        this.prefs = app.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    /** 날짜 키 형식(yyyy-MM-dd)인지 검사합니다. */
    static boolean isValidDateKey(String date) {
        if (date == null || date.length() != 10) return false;
        if (date.charAt(4) != '-' || date.charAt(7) != '-') return false;
        for (int i = 0; i < 10; i++) {
            if (i == 4 || i == 7) continue;
            char ch = date.charAt(i);
            if (ch < '0' || ch > '9') return false;
        }
        return true;
    }

    long getSeconds(String date) {
        if (!isValidDateKey(date)) return 0L;
        try {
            return Math.max(0L, prefs.getLong(PREFIX_SECONDS + date, 0L));
        } catch (Throwable t) {
            return 0L;
        }
    }

    int getSessions(String date) {
        if (!isValidDateKey(date)) return 0;
        try {
            return Math.max(0, prefs.getInt(PREFIX_SESSIONS + date, 0));
        } catch (Throwable t) {
            return 0;
        }
    }

    void addSeconds(String date, long seconds) {
        if (!isValidDateKey(date) || seconds <= 0L) return;
        try {
            long next = getSeconds(date) + seconds;
            prefs.edit().putLong(PREFIX_SECONDS + date, next).apply();
        } catch (Throwable ignored) {
        }
    }

    void addSession(String date) {
        addSessions(date, 1);
    }

    void addSessions(String date, int count) {
        if (!isValidDateKey(date) || count <= 0) return;
        try {
            int next = getSessions(date) + count;
            prefs.edit().putInt(PREFIX_SESSIONS + date, next).apply();
        } catch (Throwable ignored) {
        }
    }

    /**
     * v0.2에 남아 있던 "오늘 하루치" 기록을 그 날짜의 기록으로 한 번만 이관합니다.
     * (v0.2는 날짜가 바뀔 때마다 키를 0으로 덮어썼기 때문에 남아 있는 값은 마지막 사용일 것)
     */
    void migrateFromLegacy(SharedPreferences legacy) {
        if (legacy == null) return;
        try {
            if (prefs.getBoolean(KEY_MIGRATED, false)) return;
            String date = legacy.getString(LEGACY_KEY_STAT_DATE, "");
            int seconds = Math.max(0, legacy.getInt(LEGACY_KEY_STAT_SECONDS, 0));
            int sessions = Math.max(0, legacy.getInt(LEGACY_KEY_STAT_SESSIONS, 0));
            if (isValidDateKey(date) && (seconds > 0 || sessions > 0)) {
                if (seconds > 0) addSeconds(date, seconds);
                if (sessions > 0) addSessions(date, sessions);
            }
            prefs.edit().putBoolean(KEY_MIGRATED, true).apply();
        } catch (Throwable ignored) {
        }
    }
}
