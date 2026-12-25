package com.dh6442.studytimer;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 날짜 × 과목별 공부 기록 영구 저장소 (v0.4).
 *
 * SharedPreferences("study_history")에
 * - 날짜별 전체 합계: 순공시간(초) "s_" + yyyy-MM-dd, 완료 세션 수 "c_" + yyyy-MM-dd (v0.3 그대로)
 * - 날짜 × 과목: "sub_s_" + yyyy-MM-dd + "_" + subjectId, "sub_c_" + yyyy-MM-dd + "_" + subjectId
 * - 사용자 과목 목록(JSON): "custom_subjects", 선택된 과목: "selected_subject"
 * 를 저장합니다.
 *
 * v0.3까지 쌓인 기록(합계만 있음)은 손실 없이 유지되며, 과목별 합이 전체 합계보다 작은
 * 날짜의 나머지는 기본 과목("general", 일반)의 기록으로 간주합니다. v0.2의 오늘 하루치
 * 키(stat_date / stat_seconds / stat_sessions)는 최초 실행 시 해당 날짜로 한 번만 이관합니다.
 */
final class StudyHistoryStore {

    static final String SUBJECT_GENERAL = "general";
    static final String SUBJECT_ENGLISH = "english";
    static final String SUBJECT_CERT = "cert";
    static final String SUBJECT_READING = "reading";
    static final String SUBJECT_CODING = "coding";
    private static final String[] BUILTIN_IDS = {
            SUBJECT_GENERAL, SUBJECT_ENGLISH, SUBJECT_CERT, SUBJECT_READING, SUBJECT_CODING
    };

    private static final String PREFS = "study_history";
    private static final String PREFIX_SECONDS = "s_";
    private static final String PREFIX_SESSIONS = "c_";
    private static final String PREFIX_SUB_SECONDS = "sub_s_";
    private static final String PREFIX_SUB_SESSIONS = "sub_c_";
    private static final String KEY_CUSTOM_SUBJECTS = "custom_subjects";
    private static final String KEY_SELECTED_SUBJECT = "selected_subject";

    // v0.2 이전 버전이 "study_timer" prefs에 오늘 하루치로만 남기던 키들
    private static final String LEGACY_KEY_STAT_DATE = "stat_date";
    private static final String LEGACY_KEY_STAT_SECONDS = "stat_seconds";
    private static final String LEGACY_KEY_STAT_SESSIONS = "stat_sessions";
    private static final String KEY_MIGRATED = "legacy_today_migrated";

    private final SharedPreferences prefs;

    /** 과목 하나(내장 과목은 이름을 리소스에서, 사용자 과목은 저장된 이름을 사용). */
    static final class Subject {
        final String id;
        final String name;
        final boolean builtin;

        Subject(String id, String name, boolean builtin) {
            this.id = id;
            this.name = name;
            this.builtin = builtin;
        }
    }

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

    static boolean isBuiltinSubject(String id) {
        if (id == null) return false;
        for (String b : BUILTIN_IDS) {
            if (b.equals(id)) return true;
        }
        return false;
    }

    static int builtinLabelRes(String id) {
        if (SUBJECT_ENGLISH.equals(id)) return R.string.subject_english;
        if (SUBJECT_CERT.equals(id)) return R.string.subject_cert;
        if (SUBJECT_READING.equals(id)) return R.string.subject_reading;
        if (SUBJECT_CODING.equals(id)) return R.string.subject_coding;
        return R.string.subject_general;
    }

    // ---------------------------------------------------------------- totals (v0.3)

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

    /** 전체 합계에만 더합니다(과목 미지정분은 기본 과목으로 계산됨). */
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

    // ---------------------------------------------------------------- subjects (v0.4)

    /** 내장 과목 5종 + 사용자 과목 목록을 반환합니다. */
    List<Subject> getSubjects(Context context) {
        List<Subject> list = new ArrayList<>();
        try {
            for (String id : BUILTIN_IDS) {
                list.add(new Subject(id, context.getString(builtinLabelRes(id)), true));
            }
            JSONArray arr = readCustomArray();
            for (int i = 0; i < arr.length(); i++) {
                JSONObject o = arr.optJSONObject(i);
                if (o == null) continue;
                String id = o.optString("id", "");
                String name = o.optString("name", "");
                if (id.isEmpty() || name.isEmpty() || isBuiltinSubject(id)) continue;
                list.add(new Subject(id, name, false));
            }
        } catch (Throwable ignored) {
        }
        return list;
    }

    private JSONArray readCustomArray() {
        try {
            String raw = prefs.getString(KEY_CUSTOM_SUBJECTS, "");
            if (raw != null && !raw.isEmpty()) {
                return new JSONArray(raw);
            }
        } catch (Throwable ignored) {
        }
        return new JSONArray();
    }

    private void writeCustomArray(JSONArray arr) {
        try {
            if (arr == null) return;
            prefs.edit().putString(KEY_CUSTOM_SUBJECTS, arr.toString()).apply();
        } catch (Throwable ignored) {
        }
    }

    /** 사용자 과목을 추가하고 새 id를 반환합니다. 빈 이름·중복이면 ""를 반환합니다. */
    String addCustomSubject(Context context, String rawName) {
        try {
            String name = rawName == null ? "" : rawName.trim();
            if (name.isEmpty()) return "";
            List<Subject> existing = getSubjects(context);
            for (Subject s : existing) {
                if (s.name.equalsIgnoreCase(name)) return "";
            }
            String id = "u" + System.currentTimeMillis();
            int guard = 0;
            while (existsId(existing, id) && guard++ < 1000) {
                id = id + "x";
            }
            JSONArray arr = readCustomArray();
            JSONObject o = new JSONObject();
            o.put("id", id);
            o.put("name", name);
            arr.put(o);
            writeCustomArray(arr);
            return id;
        } catch (Throwable t) {
            return "";
        }
    }

    private static boolean existsId(List<Subject> list, String id) {
        for (Subject s : list) {
            if (s.id.equals(id)) return true;
        }
        return false;
    }

    /**
     * 사용자 과목을 삭제합니다. 그 과목으로 쌓인 기록은 기본 과목(일반)으로 옮겨져
     * 전체 합계와 과목별 비율이 깨지지 않습니다. 내장 과목은 삭제할 수 없습니다.
     */
    boolean removeCustomSubject(String id) {
        try {
            if (id == null || isBuiltinSubject(id)) return false;
            JSONArray arr = readCustomArray();
            JSONArray next = new JSONArray();
            boolean removed = false;
            for (int i = 0; i < arr.length(); i++) {
                JSONObject o = arr.optJSONObject(i);
                if (o == null) continue;
                if (id.equals(o.optString("id", ""))) {
                    removed = true;
                    continue;
                }
                next.put(o);
            }
            if (!removed) return false;
            moveSubjectRecords(id, SUBJECT_GENERAL);
            writeCustomArray(next);
            if (id.equals(getSelectedSubject())) {
                setSelectedSubject(SUBJECT_GENERAL);
            }
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    private void moveSubjectRecords(String fromId, String toId) {
        try {
            if (fromId == null || toId == null || fromId.equals(toId)) return;
            List<String> keys = new ArrayList<>(prefs.getAll().keySet());
            for (String key : keys) {
                try {
                    if (key == null) continue;
                    boolean isSec = key.startsWith(PREFIX_SUB_SECONDS);
                    boolean isCnt = key.startsWith(PREFIX_SUB_SESSIONS);
                    if (!isSec && !isCnt) continue;
                    String prefix = isSec ? PREFIX_SUB_SECONDS : PREFIX_SUB_SESSIONS;
                    String suffix = "_" + fromId;
                    if (!key.startsWith(prefix) || !key.endsWith(suffix)) continue;
                    int start = prefix.length();
                    int end = key.length() - suffix.length();
                    if (end <= start) continue;
                    String date = key.substring(start, end);
                    if (!isValidDateKey(date)) continue;
                    Object value = prefs.getAll().get(key);
                    if (isSec) {
                        long v = value instanceof Long ? Math.max(0L, (Long) value) : 0L;
                        if (v > 0L) addRawSubjectSeconds(date, toId, v);
                    } else {
                        int v = value instanceof Integer ? Math.max(0, (Integer) value) : 0;
                        if (v > 0) addRawSubjectSessions(date, toId, v);
                    }
                    prefs.edit().remove(key).apply();
                } catch (Throwable ignored) {
                }
            }
        } catch (Throwable ignored) {
        }
    }

    // ---------------------------------------------------------------- selected subject

    String getSelectedSubject() {
        try {
            String id = prefs.getString(KEY_SELECTED_SUBJECT, SUBJECT_GENERAL);
            if (id != null && !id.isEmpty()) return id;
        } catch (Throwable ignored) {
        }
        return SUBJECT_GENERAL;
    }

    void setSelectedSubject(String id) {
        try {
            if (id == null || id.isEmpty()) return;
            prefs.edit().putString(KEY_SELECTED_SUBJECT, id).apply();
        } catch (Throwable ignored) {
        }
    }

    // ---------------------------------------------------------------- per date × subject (v0.4)

    /**
     * 해당 날짜·과목의 순공시간(초).
     * 기본 과목은 명시적으로 저장된 값 + 아직 과목이 지정되지 않은 v0.3 이전 기록(합계 - 과목별 합)을 포함합니다.
     */
    long getSubjectSeconds(String date, String subjectId) {
        return getSubjectSeconds(date, subjectId, null);
    }

    long getSubjectSeconds(String date, String subjectId, List<Subject> subjects) {
        if (!isValidDateKey(date) || subjectId == null || subjectId.isEmpty()) return 0L;
        try {
            long raw = Math.max(0L, prefs.getLong(PREFIX_SUB_SECONDS + date + "_" + subjectId, 0L));
            if (!SUBJECT_GENERAL.equals(subjectId)) return raw;
            long total = getSeconds(date);
            long assigned = sumStoredSubjectSeconds(date, subjects);
            long unassigned = Math.max(0L, total - assigned);
            return raw + unassigned;
        } catch (Throwable t) {
            return 0L;
        }
    }

    private long sumStoredSubjectSeconds(String date, List<Subject> subjects) {
        try {
            long sum = 0L;
            if (subjects != null) {
                for (Subject s : subjects) {
                    if (s == null) continue;
                    sum += Math.max(0L, prefs.getLong(PREFIX_SUB_SECONDS + date + "_" + s.id, 0L));
                }
                return sum;
            }
            String prefix = PREFIX_SUB_SECONDS + date + "_";
            for (Map.Entry<String, ?> e : prefs.getAll().entrySet()) {
                if (e.getKey() != null && e.getKey().startsWith(prefix)) {
                    Object v = e.getValue();
                    if (v instanceof Long) sum += Math.max(0L, (Long) v);
                }
            }
            return sum;
        } catch (Throwable t) {
            return 0L;
        }
    }

    int getSubjectSessions(String date, String subjectId, List<Subject> subjects) {
        if (!isValidDateKey(date) || subjectId == null || subjectId.isEmpty()) return 0;
        try {
            int raw = Math.max(0, prefs.getInt(PREFIX_SUB_SESSIONS + date + "_" + subjectId, 0));
            if (!SUBJECT_GENERAL.equals(subjectId)) return raw;
            int total = getSessions(date);
            int assigned = 0;
            if (subjects != null) {
                for (Subject s : subjects) {
                    if (s == null) continue;
                    assigned += Math.max(0, prefs.getInt(PREFIX_SUB_SESSIONS + date + "_" + s.id, 0));
                }
            }
            return raw + Math.max(0, total - assigned);
        } catch (Throwable t) {
            return 0;
        }
    }

    /** 전체 합계와 과목별 기록을 함께 갱신합니다. */
    void addSubjectSeconds(String date, String subjectId, long seconds) {
        if (!isValidDateKey(date) || seconds <= 0L || subjectId == null || subjectId.isEmpty()) return;
        try {
            String subKey = PREFIX_SUB_SECONDS + date + "_" + subjectId;
            long nextTotal = getSeconds(date) + seconds;
            long nextSub = Math.max(0L, prefs.getLong(subKey, 0L)) + seconds;
            prefs.edit()
                    .putLong(PREFIX_SECONDS + date, nextTotal)
                    .putLong(subKey, nextSub)
                    .apply();
        } catch (Throwable ignored) {
        }
    }

    void addSubjectSession(String date, String subjectId) {
        addSubjectSessions(date, subjectId, 1);
    }

    void addSubjectSessions(String date, String subjectId, int count) {
        if (!isValidDateKey(date) || count <= 0 || subjectId == null || subjectId.isEmpty()) return;
        try {
            String subKey = PREFIX_SUB_SESSIONS + date + "_" + subjectId;
            int nextTotal = getSessions(date) + count;
            int nextSub = Math.max(0, prefs.getInt(subKey, 0)) + count;
            prefs.edit()
                    .putInt(PREFIX_SESSIONS + date, nextTotal)
                    .putInt(subKey, nextSub)
                    .apply();
        } catch (Throwable ignored) {
        }
    }

    private void addRawSubjectSeconds(String date, String subjectId, long seconds) {
        try {
            if (!isValidDateKey(date) || seconds <= 0L || subjectId == null || subjectId.isEmpty()) return;
            String subKey = PREFIX_SUB_SECONDS + date + "_" + subjectId;
            long next = Math.max(0L, prefs.getLong(subKey, 0L)) + seconds;
            prefs.edit().putLong(subKey, next).apply();
        } catch (Throwable ignored) {
        }
    }

    private void addRawSubjectSessions(String date, String subjectId, int count) {
        try {
            if (!isValidDateKey(date) || count <= 0 || subjectId == null || subjectId.isEmpty()) return;
            String subKey = PREFIX_SUB_SESSIONS + date + "_" + subjectId;
            int next = Math.max(0, prefs.getInt(subKey, 0)) + count;
            prefs.edit().putInt(subKey, next).apply();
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
