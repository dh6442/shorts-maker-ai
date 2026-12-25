package com.dh6442.studytimer;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.os.Build;

import java.text.SimpleDateFormat;
import java.util.Calendar;
import java.util.Locale;
import java.util.TimeZone;

/**
 * Locale-aware formatting helpers shared by the activity and the home-screen widget (v0.4).
 * Every unit, date pattern and D-Day badge text comes from string resources so the default
 * (English) and Korean (values-ko) builds read naturally.
 */
final class StudyFormat {

    static final String PREFS = "study_timer";
    static final String KEY_DDAY_TITLE = "dday_title";
    static final String KEY_DDAY_DATE = "dday_date";

    private static final long DAY_MS = 24L * 60L * 60L * 1000L;

    private StudyFormat() {
    }

    static Locale localeOf(Context context) {
        try {
            Configuration cfg = context.getResources().getConfiguration();
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
                Locale l = cfg.getLocales().get(0);
                if (l != null) return l;
            } else {
                Locale l = cfg.locale;
                if (l != null) return l;
            }
        } catch (Throwable ignored) {
        }
        return Locale.getDefault();
    }

    /** "45 min" / "2 h" / "2 h 10 min" (Korean: "45분" / "2시간" / "2시간 10분"). */
    static String formatTotal(Context context, long seconds) {
        try {
            long totalMin = Math.max(0L, seconds) / 60L;
            if (totalMin < 60L) {
                return context.getString(R.string.unit_min, (int) totalMin);
            }
            long h = totalMin / 60L;
            long m = totalMin % 60L;
            if (m == 0L) {
                return context.getString(R.string.unit_hour, (int) h);
            }
            return context.getString(R.string.unit_hour_min, (int) h, (int) m);
        } catch (Throwable t) {
            return "";
        }
    }

    static String formatSessions(Context context, int sessions) {
        try {
            int n = Math.max(0, sessions);
            return context.getResources().getQuantityString(R.plurals.sessions_count, n, n);
        } catch (Throwable t) {
            return "";
        }
    }

    static String formatDays(Context context, int days) {
        try {
            int n = Math.max(0, days);
            return context.getResources().getQuantityString(R.plurals.days_count, n, n);
        } catch (Throwable t) {
            return "";
        }
    }

    static String formatDate(Context context, Calendar cal, int patternResId) {
        try {
            if (cal == null) return "";
            String pattern = context.getString(patternResId);
            return new SimpleDateFormat(pattern, localeOf(context)).format(cal.getTime());
        } catch (Throwable t) {
            return "";
        }
    }

    /** yyyy-MM-dd key (device timezone). */
    static String dateKey(Calendar c) {
        try {
            return new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(c.getTime());
        } catch (Throwable t) {
            return "";
        }
    }

    /** Parses a yyyy-MM-dd key into a local Calendar, or null when invalid/unset. */
    static Calendar parseDateKey(String key) {
        try {
            if (key == null || key.trim().length() != 10) return null;
            String trimmed = key.trim();
            if (!StudyHistoryStore.isValidDateKey(trimmed)) return null;
            int y = Integer.parseInt(trimmed.substring(0, 4));
            int m = Integer.parseInt(trimmed.substring(5, 7)) - 1;
            int d = Integer.parseInt(trimmed.substring(8, 10));
            if (m < 0 || m > 11 || d < 1 || d > 31) return null;
            Calendar c = Calendar.getInstance();
            c.clear();
            c.set(y, m, d);
            return c;
        } catch (Throwable t) {
            return null;
        }
    }

    /** Days since the Unix epoch for a civil date, computed in UTC so DST never shifts it. */
    static long epochDay(int year, int monthZeroBased, int dayOfMonth) {
        try {
            Calendar c = Calendar.getInstance(TimeZone.getTimeZone("UTC"));
            c.clear();
            c.set(year, monthZeroBased, dayOfMonth);
            long ms = c.getTimeInMillis();
            return ms >= 0L ? ms / DAY_MS : (ms - DAY_MS + 1L) / DAY_MS;
        } catch (Throwable t) {
            return 0L;
        }
    }

    static long todayEpochDay() {
        try {
            Calendar now = Calendar.getInstance();
            return epochDay(now.get(Calendar.YEAR), now.get(Calendar.MONTH), now.get(Calendar.DAY_OF_MONTH));
        } catch (Throwable t) {
            return 0L;
        }
    }

    /**
     * One-line D-Day badge text, or null when no D-Day is set.
     * Future: "D-30 · Exam" / today: "D-Day · Exam" / past: "D+3 · Exam".
     */
    static String ddayBadgeText(Context context) {
        try {
            SharedPreferences p = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            String rawDate = p.getString(KEY_DDAY_DATE, "");
            Calendar target = parseDateKey(rawDate);
            if (target == null) return null;
            String title = p.getString(KEY_DDAY_TITLE, "");
            if (title == null) title = "";
            title = title.trim();
            boolean hasTitle = !title.isEmpty();

            long targetDay = epochDay(target.get(Calendar.YEAR), target.get(Calendar.MONTH),
                    target.get(Calendar.DAY_OF_MONTH));
            long days = targetDay - todayEpochDay();
            if (days > 0) {
                int n = (int) Math.min(days, 99999L);
                return hasTitle
                        ? context.getString(R.string.dday_badge_before, n, title)
                        : context.getString(R.string.dday_badge_before_no_title, n);
            }
            if (days == 0) {
                return hasTitle
                        ? context.getString(R.string.dday_badge_today, title)
                        : context.getString(R.string.dday_badge_today_no_title);
            }
            int n = (int) Math.min(-days, 99999L);
            return hasTitle
                    ? context.getString(R.string.dday_badge_after, n, title)
                    : context.getString(R.string.dday_badge_after_no_title, n);
        } catch (Throwable t) {
            return null;
        }
    }
}
