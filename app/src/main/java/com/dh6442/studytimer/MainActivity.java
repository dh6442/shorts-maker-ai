package com.dh6442.studytimer;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DatePickerDialog;
import android.app.NotificationManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.media.AudioManager;
import android.media.ToneGenerator;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.NetworkInfo;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.provider.Settings;
import android.text.InputFilter;
import android.text.InputType;
import android.text.TextUtils;
import android.util.DisplayMetrics;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import com.google.android.gms.ads.AdError;
import com.google.android.gms.ads.AdListener;
import com.google.android.gms.ads.AdRequest;
import com.google.android.gms.ads.AdSize;
import com.google.android.gms.ads.AdView;
import com.google.android.gms.ads.FullScreenContentCallback;
import com.google.android.gms.ads.LoadAdError;
import com.google.android.gms.ads.MobileAds;
import com.google.android.gms.ads.rewarded.RewardedAd;
import com.google.android.gms.ads.rewarded.RewardedAdLoadCallback;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Calendar;
import java.util.List;
import java.util.Locale;

public class MainActivity extends Activity {

    private static final int MODE_POMODORO = 0;
    private static final int MODE_STOPWATCH = 1;
    private static final int[] PRESETS = {25, 50, 90};
    private static final int BREAK_SECONDS = 5 * 60;

    static final String PREFS = "study_timer";
    private static final String KEY_MODE = "mode";
    private static final String KEY_PRESET = "preset_index";
    private static final String KEY_KEEP_ON = "keep_screen_on";
    // v0.2 이하의 오늘 하루치 키(stat_date/stat_seconds/stat_sessions)는 StudyHistoryStore가 이관합니다.
    private static final String KEY_BANNER_OFF_UNTIL = "banner_off_until";
    private static final String KEY_GOAL_MINUTES = "daily_goal_minutes";
    private static final int DEFAULT_GOAL_MINUTES = 120;

    // v0.6: study DND (Do Not Disturb filter backup/restore + pending action after settings)
    private static final String KEY_DND_ACTIVE = "dnd_active";
    private static final String KEY_DND_PREV_FILTER = "dnd_prev_filter";
    private static final String KEY_DND_APPLIED_FILTER = "dnd_applied_filter";
    private static final String KEY_DND_PENDING_ACTION = "dnd_pending_action";
    private static final String DND_PENDING_ENABLE = "enable";
    private static final String DND_PENDING_RESTORE = "restore";

    // v0.3: top-level screens & report periods
    private static final int SCREEN_TIMER = 0;
    private static final int SCREEN_REPORT = 1;
    private static final int REP_DAY = 0;
    private static final int REP_WEEK = 1;
    private static final int REP_MONTH = 2;
    private static final int[] GOAL_OPTIONS_MIN = {30, 60, 90, 120, 180, 240, 300};

    private SharedPreferences prefs;
    private StudyHistoryStore history;
    private final Handler handler = new Handler(Looper.getMainLooper());

    // Timer state
    private int mode = MODE_POMODORO;
    private int presetIndex = 0;

    private boolean pomoRunning = false;
    private boolean phaseBreak = false;
    private long pomoRemainingMs = 25 * 60 * 1000L; // valid while paused
    private long pomoEndAt = 0L;                    // elapsedRealtime deadline while running

    private boolean swRunning = false;
    private long swAccumMs = 0L;                    // accumulated time while paused
    private long swChunkStart = 0L;                 // elapsedRealtime when the running chunk began

    // Views
    private ProgressRingView ring;
    private TextView tvTodayTotal;
    private TextView tvTodaySessions;
    private TextView tabPomodoro;
    private TextView tabStopwatch;
    private TextView tvPhase;
    private TextView btnSkipBreak;
    private LinearLayout presetRow;
    private final TextView[] presetChips = new TextView[3];
    private TextView btnReset;
    private TextView btnStart;
    private TextView btnPause;
    private Switch switchKeepOn;
    private TextView btnRewarded;
    private TextView tvBannerOffInfo;
    private LinearLayout adContainer;
    private FrameLayout adFrame;
    private AdView adView;
    private TextView tvCrashNotice;

    // v0.4: D-Day badge, subject chips & subject report
    private TextView tvDdayBadge;
    private LinearLayout subjectRow;
    private LinearLayout subjectReportContainer;
    private TextView tvSubjectReportEmpty;
    private List<StudyHistoryStore.Subject> subjects = new ArrayList<>();
    private String selectedSubjectId = StudyHistoryStore.SUBJECT_GENERAL;

    // v0.5: referral (invite friends · 72h ad-free) + support developer
    private TextView btnReferral;
    private TextView btnSupportDev;
    private TextView tvAffiliateNotice;
    private ReferralManager referral;
    private AlertDialog referralDialog;
    private Runnable referralDialogRefresher;

    // v0.6: study DND toggle
    private LinearLayout dndCard;
    private TextView tvDndBadge;
    private TextView tvDndDesc;

    // Report views (v0.3)
    private TextView mainTabTimer;
    private TextView mainTabReport;
    private LinearLayout timerContent;
    private LinearLayout reportContent;
    private TextView segDay;
    private TextView segWeek;
    private TextView segMonth;
    private TextView btnPrev;
    private TextView btnNext;
    private TextView btnToday;
    private TextView tvRangeLabel;
    private LinearLayout sectionDay;
    private LinearLayout sectionWeek;
    private LinearLayout sectionMonth;
    private TextView tvDailyTotal;
    private TextView tvDailySessions;
    private TextView tvDailyPercent;
    private TextView tvGoalLabel;
    private TextView btnEditGoal;
    private TextView tvGoalDetail;
    private ProgressBar progressGoal;
    private TextView tvWeeklyTotal;
    private TextView tvWeeklyAvg;
    private TextView tvWeeklySessions;
    private BarChartView weeklyChart;
    private TextView tvMonthlyTotal;
    private TextView tvMonthlyDays;
    private TextView tvMonthlyAvg;
    private BarChartView monthlyChart;
    private TextView tvMonthlyBest;

    // Report state
    private int screen = SCREEN_TIMER;
    private int reportMode = REP_DAY;
    private final Calendar reportCursor = Calendar.getInstance();

    // Ads
    private RewardedAd rewardedAd;
    private boolean rewardedLoading = false;
    private boolean adsInitialized = false;
    private boolean bannerRequested = false;
    private boolean bannerFailed = false;

    private final Runnable ticker = new Runnable() {
        @Override
        public void run() {
            onTick();
            if (pomoRunning || swRunning) {
                handler.postDelayed(this, 200);
            }
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        CrashLog.install(getApplicationContext());
        getWindow().setStatusBarColor(Color.parseColor("#0B0F14"));
        getWindow().setNavigationBarColor(Color.parseColor("#0B0F14"));
        setContentView(R.layout.activity_main);

        prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        history = new StudyHistoryStore(this);
        // v0.2의 오늘 하루치 기록(stat_date/stat_seconds/stat_sessions)을 날짜별 저장소로 1회 이관
        history.migrateFromLegacy(prefs);
        setupReferral();
        bindViews();
        try {
            applyInsets();
        } catch (Throwable ignored) {
        }

        mode = prefs.getInt(KEY_MODE, MODE_POMODORO);
        if (mode != MODE_POMODORO && mode != MODE_STOPWATCH) mode = MODE_POMODORO;
        presetIndex = Math.max(0, Math.min(PRESETS.length - 1, prefs.getInt(KEY_PRESET, 0)));
        phaseBreak = false;
        pomoRemainingMs = presetSeconds() * 1000L;

        switchKeepOn.setChecked(prefs.getBoolean(KEY_KEEP_ON, true));
        setupListeners();
        setupSubjects();
        setupDdayBadge();
        updateUi();
        setupCrashNotice();
        setupAds();
    }

    @Override
    protected void onResume() {
        super.onResume();
        // v0.6: if the user came back from the Do Not Disturb access screen, apply the action now.
        try {
            handleDndPendingAction();
            // Stop showing ON if the system DND filter was changed outside the app (e.g. after a reboot).
            reconcileDndState();
        } catch (Throwable ignored) {
        }
        updateUi();
        if (screen == SCREEN_REPORT) refreshReport();
        updateKeepScreenOn();
        scheduleTick();
        try {
            updateDdayBadge();
            StudyWidgetProvider.updateAllWidgets(this);
        } catch (Throwable ignored) {
        }
        // v0.5: poll the referral server for new friend rewards / claim status.
        try {
            if (referral != null) referral.sync(false);
        } catch (Throwable ignored) {
        }
    }

    @Override
    protected void onStop() {
        super.onStop();
        // Keep the free stopwatch counting in the background, but bank the elapsed
        // chunk now so nothing is lost if the process is killed.
        if (swRunning) {
            long now = SystemClock.elapsedRealtime();
            long delta = now - swChunkStart;
            if (delta > 0) {
                addStudySeconds((int) (delta / 1000L));
                swAccumMs += delta;
                swChunkStart = now;
            }
        }
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        handler.removeCallbacks(ticker);
        try {
            if (adView != null) adView.destroy();
        } catch (Throwable ignored) {
        }
    }

    // ---------------------------------------------------------------- views

    private void bindViews() {
        ring = findViewById(R.id.ring);
        tvTodayTotal = findViewById(R.id.tvTodayTotal);
        tvTodaySessions = findViewById(R.id.tvTodaySessions);
        tabPomodoro = findViewById(R.id.tabPomodoro);
        tabStopwatch = findViewById(R.id.tabStopwatch);
        tvPhase = findViewById(R.id.tvPhase);
        btnSkipBreak = findViewById(R.id.btnSkipBreak);
        presetRow = findViewById(R.id.presetRow);
        presetChips[0] = findViewById(R.id.preset25);
        presetChips[1] = findViewById(R.id.preset50);
        presetChips[2] = findViewById(R.id.preset90);
        btnReset = findViewById(R.id.btnReset);
        btnStart = findViewById(R.id.btnStart);
        btnPause = findViewById(R.id.btnPause);
        switchKeepOn = findViewById(R.id.switchKeepOn);
        btnRewarded = findViewById(R.id.btnRewarded);
        tvBannerOffInfo = findViewById(R.id.tvBannerOffInfo);
        adContainer = findViewById(R.id.adContainer);
        adFrame = findViewById(R.id.adFrame);
        tvCrashNotice = findViewById(R.id.tvCrashNotice);

        // v0.4 views
        tvDdayBadge = findViewById(R.id.tvDdayBadge);
        subjectRow = findViewById(R.id.subjectRow);
        subjectReportContainer = findViewById(R.id.subjectReportContainer);
        tvSubjectReportEmpty = findViewById(R.id.tvSubjectReportEmpty);

        // v0.5 views
        btnReferral = findViewById(R.id.btnReferral);
        btnSupportDev = findViewById(R.id.btnSupportDev);
        tvAffiliateNotice = findViewById(R.id.tvAffiliateNotice);

        // v0.6 views
        dndCard = findViewById(R.id.dndCard);
        tvDndBadge = findViewById(R.id.tvDndBadge);
        tvDndDesc = findViewById(R.id.tvDndDesc);

        // v0.3 report views
        mainTabTimer = findViewById(R.id.mainTabTimer);
        mainTabReport = findViewById(R.id.mainTabReport);
        timerContent = findViewById(R.id.timerContent);
        reportContent = findViewById(R.id.reportContent);
        segDay = findViewById(R.id.segDay);
        segWeek = findViewById(R.id.segWeek);
        segMonth = findViewById(R.id.segMonth);
        btnPrev = findViewById(R.id.btnPrev);
        btnNext = findViewById(R.id.btnNext);
        btnToday = findViewById(R.id.btnToday);
        tvRangeLabel = findViewById(R.id.tvRangeLabel);
        sectionDay = findViewById(R.id.sectionDay);
        sectionWeek = findViewById(R.id.sectionWeek);
        sectionMonth = findViewById(R.id.sectionMonth);
        tvDailyTotal = findViewById(R.id.tvDailyTotal);
        tvDailySessions = findViewById(R.id.tvDailySessions);
        tvDailyPercent = findViewById(R.id.tvDailyPercent);
        tvGoalLabel = findViewById(R.id.tvGoalLabel);
        btnEditGoal = findViewById(R.id.btnEditGoal);
        tvGoalDetail = findViewById(R.id.tvGoalDetail);
        progressGoal = findViewById(R.id.progressGoal);
        tvWeeklyTotal = findViewById(R.id.tvWeeklyTotal);
        tvWeeklyAvg = findViewById(R.id.tvWeeklyAvg);
        tvWeeklySessions = findViewById(R.id.tvWeeklySessions);
        weeklyChart = findViewById(R.id.weeklyChart);
        tvMonthlyTotal = findViewById(R.id.tvMonthlyTotal);
        tvMonthlyDays = findViewById(R.id.tvMonthlyDays);
        tvMonthlyAvg = findViewById(R.id.tvMonthlyAvg);
        monthlyChart = findViewById(R.id.monthlyChart);
        tvMonthlyBest = findViewById(R.id.tvMonthlyBest);
        // NOTE: the AdView is created in code (not inflated from XML).
        // An XML AdView already has its adSize/adUnitId set from attributes, and calling
        // setAdSize()/setAdUnitId() again makes the Mobile Ads SDK throw IllegalStateException.
    }

    private void applyInsets() {
        final View root = findViewById(R.id.root);
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            int left;
            int top;
            int right;
            int bottom;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                Insets bars = insets.getInsets(
                        WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                left = bars.left;
                top = bars.top;
                right = bars.right;
                bottom = bars.bottom;
            } else {
                left = insets.getSystemWindowInsetLeft();
                top = insets.getSystemWindowInsetTop();
                right = insets.getSystemWindowInsetRight();
                bottom = insets.getSystemWindowInsetBottom();
            }
            v.setPadding(left, top, right, bottom);
            return insets;
        });
        root.requestApplyInsets();
    }

    private void setupListeners() {
        tabPomodoro.setOnClickListener(v -> setMode(MODE_POMODORO));
        tabStopwatch.setOnClickListener(v -> setMode(MODE_STOPWATCH));

        for (int i = 0; i < presetChips.length; i++) {
            final int idx = i;
            presetChips[i].setOnClickListener(v -> selectPreset(idx));
        }

        btnStart.setOnClickListener(v -> onStartClicked());
        btnPause.setOnClickListener(v -> onPauseClicked());
        btnReset.setOnClickListener(v -> onResetClicked());
        btnSkipBreak.setOnClickListener(v -> skipBreak());

        switchKeepOn.setOnCheckedChangeListener((buttonView, isChecked) -> {
            prefs.edit().putBoolean(KEY_KEEP_ON, isChecked).apply();
            updateKeepScreenOn();
        });

        btnRewarded.setOnClickListener(v -> onRewardClicked());
        tvBannerOffInfo.setOnClickListener(v -> turnBannerOn());

        // v0.3: top-level tabs & report controls (모두 예외 보호)
        mainTabTimer.setOnClickListener(v -> {
            try {
                setScreen(SCREEN_TIMER);
            } catch (Throwable ignored) {
            }
        });
        mainTabReport.setOnClickListener(v -> {
            try {
                setScreen(SCREEN_REPORT);
            } catch (Throwable ignored) {
            }
        });
        segDay.setOnClickListener(v -> selectReportMode(REP_DAY));
        segWeek.setOnClickListener(v -> selectReportMode(REP_WEEK));
        segMonth.setOnClickListener(v -> selectReportMode(REP_MONTH));
        btnPrev.setOnClickListener(v -> moveReportPeriod(-1));
        btnNext.setOnClickListener(v -> moveReportPeriod(1));
        btnToday.setOnClickListener(v -> goReportToday());
        btnEditGoal.setOnClickListener(v -> showGoalDialog());
        tvGoalLabel.setOnClickListener(v -> showGoalDialog());

        // v0.4: D-Day badge
        if (tvDdayBadge != null) {
            tvDdayBadge.setOnClickListener(v -> {
                try {
                    showDdayDialog();
                } catch (Throwable ignored) {
                }
            });
        }

        // v0.5: invite friends (referral) & support developer
        if (btnReferral != null) {
            btnReferral.setOnClickListener(v -> {
                try {
                    showReferralDialog();
                } catch (Throwable ignored) {
                }
            });
        }
        if (btnSupportDev != null) {
            btnSupportDev.setOnClickListener(v -> {
                try {
                    onSupportDevClicked();
                } catch (Throwable ignored) {
                }
            });
        }

        // v0.6: study DND toggle card
        if (dndCard != null) {
            dndCard.setOnClickListener(v -> {
                try {
                    onDndClicked();
                } catch (Throwable ignored) {
                }
            });
        }
    }

    // ---------------------------------------------------------------- timer logic

    private int presetSeconds() {
        return PRESETS[presetIndex] * 60;
    }

    private long currentPhaseTotalMs() {
        if (mode == MODE_POMODORO) {
            return (phaseBreak ? BREAK_SECONDS : presetSeconds()) * 1000L;
        }
        return 0L;
    }

    private boolean isRunning() {
        return mode == MODE_POMODORO ? pomoRunning : swRunning;
    }

    private void scheduleTick() {
        handler.removeCallbacks(ticker);
        if (pomoRunning || swRunning) {
            handler.postDelayed(ticker, 200);
        }
    }

    private void onTick() {
        if (pomoRunning) {
            long remaining = pomoEndAt - SystemClock.elapsedRealtime();
            if (remaining <= 0) {
                finishPomodoroPhase();
                return;
            }
            renderPomodoro(remaining);
        } else if (swRunning) {
            long elapsed = swAccumMs + (SystemClock.elapsedRealtime() - swChunkStart);
            renderStopwatch(elapsed);
        }
    }

    private void setMode(int newMode) {
        if (newMode == mode) return;
        if (mode == MODE_STOPWATCH) {
            if (swRunning) pauseStopwatch();
        } else {
            if (pomoRunning) pausePomodoro();
        }
        mode = newMode;
        prefs.edit().putInt(KEY_MODE, mode).apply();
        handler.removeCallbacks(ticker);
        updateKeepScreenOn();
        updateUi();
    }

    private void selectPreset(int idx) {
        if (idx < 0 || idx >= PRESETS.length) return;
        if (idx == presetIndex && !phaseBreak) return;
        presetIndex = idx;
        prefs.edit().putInt(KEY_PRESET, idx).apply();
        phaseBreak = false;
        pomoRunning = false;
        pomoRemainingMs = presetSeconds() * 1000L;
        handler.removeCallbacks(ticker);
        updateKeepScreenOn();
        updateUi();
    }

    private void skipBreak() {
        if (!phaseBreak) return;
        phaseBreak = false;
        pomoRunning = false;
        pomoRemainingMs = presetSeconds() * 1000L;
        handler.removeCallbacks(ticker);
        updateKeepScreenOn();
        updateUi();
    }

    private void onStartClicked() {
        long now = SystemClock.elapsedRealtime();
        if (mode == MODE_POMODORO) {
            if (pomoRunning) return;
            if (pomoRemainingMs <= 0) pomoRemainingMs = currentPhaseTotalMs();
            pomoEndAt = now + pomoRemainingMs;
            pomoRunning = true;
        } else {
            if (swRunning) return;
            swChunkStart = now;
            swRunning = true;
        }
        updateKeepScreenOn();
        updateUi();
        scheduleTick();
    }

    private void onPauseClicked() {
        if (mode == MODE_POMODORO) {
            if (!pomoRunning) return;
            pausePomodoro();
            if (pomoRemainingMs <= 0) {
                finishPomodoroPhase();
                return;
            }
        } else {
            if (!swRunning) return;
            pauseStopwatch();
            if (swAccumMs >= 60_000L) notifyFocusSessionCompleted();
        }
        handler.removeCallbacks(ticker);
        updateKeepScreenOn();
        updateUi();
    }

    private void pausePomodoro() {
        long remaining = pomoEndAt - SystemClock.elapsedRealtime();
        pomoRemainingMs = Math.max(0L, remaining);
        pomoRunning = false;
    }

    private void pauseStopwatch() {
        if (!swRunning) return;
        long now = SystemClock.elapsedRealtime();
        long delta = now - swChunkStart;
        if (delta > 0) {
            swAccumMs += delta;
            addStudySeconds((int) (delta / 1000L));
        }
        swRunning = false;
    }

    private void onResetClicked() {
        if (mode == MODE_POMODORO) {
            pomoRunning = false;
            phaseBreak = false;
            pomoRemainingMs = presetSeconds() * 1000L;
        } else {
            if (swRunning) pauseStopwatch();
            if (swAccumMs >= 60_000L) {
                addSession();
                notifyFocusSessionCompleted();
            }
            swAccumMs = 0L;
        }
        handler.removeCallbacks(ticker);
        updateKeepScreenOn();
        updateUi();
    }

    private void finishPomodoroPhase() {
        boolean wasFocus = !phaseBreak;
        pomoRunning = false;
        if (wasFocus) {
            addStudySeconds(presetSeconds());
            addSession();
            phaseBreak = true;
            pomoRemainingMs = BREAK_SECONDS * 1000L;
            notifyFinished(true);
            // v0.5: a completed focus session is the "first session" trigger for referral rewards.
            notifyFocusSessionCompleted();
        } else {
            phaseBreak = false;
            pomoRemainingMs = presetSeconds() * 1000L;
            notifyFinished(false);
        }
        handler.removeCallbacks(ticker);
        updateKeepScreenOn();
        updateUi();
    }

    private void updateKeepScreenOn() {
        boolean on = switchKeepOn != null && switchKeepOn.isChecked() && isRunning();
        if (on) {
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        } else {
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        }
    }

    // ---------------------------------------------------------------- study history (v0.3)

    private String todayKey() {
        return dateKey(Calendar.getInstance());
    }

    private String dateKey(Calendar c) {
        return new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(c.getTime());
    }

    /** 오늘 날짜의 순공시간에 선택된 과목으로 더하고 오늘 요약·리포트·위젯을 갱신합니다. */
    private void addStudySeconds(int seconds) {
        if (seconds <= 0) return;
        try {
            history.addSubjectSeconds(todayKey(), safeSelectedSubjectId(), seconds);
            refreshAfterRecord();
        } catch (Throwable ignored) {
        }
    }

    /** 오늘 날짜의 완료 세션 수를 선택된 과목으로 더합니다. */
    private void addSession() {
        try {
            history.addSubjectSession(todayKey(), safeSelectedSubjectId());
            refreshAfterRecord();
        } catch (Throwable ignored) {
        }
    }

    private void refreshAfterRecord() {
        try {
            if (tvTodayTotal != null && history != null) {
                String today = todayKey();
                tvTodayTotal.setText(formatTotal(history.getSeconds(today)));
                tvTodaySessions.setText(StudyFormat.formatSessions(this, history.getSessions(today)));
            }
            if (screen == SCREEN_REPORT) refreshReport();
            StudyWidgetProvider.updateAllWidgets(this);
        } catch (Throwable ignored) {
        }
    }

    private String safeSelectedSubjectId() {
        try {
            for (StudyHistoryStore.Subject sub : subjects) {
                if (sub.id.equals(selectedSubjectId)) return selectedSubjectId;
            }
        } catch (Throwable ignored) {
        }
        return StudyHistoryStore.SUBJECT_GENERAL;
    }

    // ---------------------------------------------------------------- rendering

    private void updateUi() {
        boolean pomodoro = mode == MODE_POMODORO;

        styleTab(tabPomodoro, pomodoro);
        styleTab(tabStopwatch, !pomodoro);

        presetRow.setVisibility(pomodoro ? View.VISIBLE : View.GONE);
        for (int i = 0; i < presetChips.length; i++) {
            boolean selected = i == presetIndex;
            presetChips[i].setBackgroundResource(
                    selected ? R.drawable.bg_chip_selected : R.drawable.bg_chip);
            presetChips[i].setTextColor(getColor(selected ? R.color.accent : R.color.text_secondary));
            presetChips[i].setTypeface(null, selected ? Typeface.BOLD : Typeface.NORMAL);
        }

        if (pomodoro) {
            long remaining = pomoRunning
                    ? Math.max(0L, pomoEndAt - SystemClock.elapsedRealtime())
                    : Math.max(0L, pomoRemainingMs);
            renderPomodoro(remaining);
            tvPhase.setText(phaseBreak
                    ? getString(R.string.phase_break, BREAK_SECONDS / 60)
                    : getString(R.string.phase_focus, PRESETS[presetIndex]));
            tvPhase.setTextColor(getColor(phaseBreak ? R.color.accent_break : R.color.accent));
            btnSkipBreak.setVisibility(phaseBreak ? View.VISIBLE : View.GONE);
        } else {
            long elapsed = swAccumMs + (swRunning ? SystemClock.elapsedRealtime() - swChunkStart : 0L);
            renderStopwatch(elapsed);
            tvPhase.setText(R.string.phase_stopwatch);
            tvPhase.setTextColor(getColor(R.color.accent_stopwatch));
            btnSkipBreak.setVisibility(View.GONE);
        }

        boolean running = isRunning();
        btnStart.setEnabled(!running);
        btnStart.setAlpha(running ? 0.4f : 1f);
        btnPause.setEnabled(running);
        btnPause.setAlpha(running ? 1f : 0.4f);

        String today = todayKey();
        tvTodayTotal.setText(formatTotal(history.getSeconds(today)));
        tvTodaySessions.setText(StudyFormat.formatSessions(this, history.getSessions(today)));

        updateScreenUi();
        updateAdUi();
        updateDndUi();
    }

    private void styleTab(TextView tab, boolean selected) {
        tab.setBackgroundResource(selected ? R.drawable.bg_segment_selected : R.drawable.bg_segment);
        tab.setTextColor(getColor(selected ? R.color.accent : R.color.text_secondary));
        tab.setTypeface(null, selected ? Typeface.BOLD : Typeface.NORMAL);
    }

    private void renderPomodoro(long remainingMs) {
        long totalMs = currentPhaseTotalMs();
        float progress = totalMs > 0 ? 1f - Math.min(1f, (float) remainingMs / (float) totalMs) : 0f;
        long seconds = (remainingMs + 999L) / 1000L; // ceil so the display starts at 25:00
        ring.setAccentColor(getColor(phaseBreak ? R.color.accent_break : R.color.accent));
        ring.setProgress(progress);
        ring.setTimeText(formatClock(seconds));
        String state;
        if (pomoRunning) {
            state = getString(phaseBreak ? R.string.state_break_running : R.string.state_focus_running);
        } else if (remainingMs >= totalMs) {
            state = getString(phaseBreak ? R.string.state_break_ready : R.string.state_focus_ready);
        } else {
            state = getString(R.string.state_paused);
        }
        ring.setStateText(state);
    }

    private void renderStopwatch(long elapsedMs) {
        ring.setAccentColor(getColor(R.color.accent_stopwatch));
        ring.setProgress((elapsedMs % 3600000L) / 3600000f);
        ring.setTimeText(formatStopwatch(elapsedMs));
        String state;
        if (swRunning) {
            state = getString(R.string.state_measuring);
        } else if (elapsedMs > 0) {
            state = getString(R.string.state_paused);
        } else {
            state = getString(R.string.state_measure_ready);
        }
        ring.setStateText(state);
    }

    private String formatClock(long totalSeconds) {
        long m = totalSeconds / 60L;
        long s = totalSeconds % 60L;
        return String.format(Locale.US, "%02d:%02d", m, s);
    }

    private String formatStopwatch(long ms) {
        long total = Math.max(0L, ms) / 1000L;
        long h = total / 3600L;
        long m = (total % 3600L) / 60L;
        long s = total % 60L;
        if (h > 0) {
            return String.format(Locale.US, "%d:%02d:%02d", h, m, s);
        }
        return String.format(Locale.US, "%02d:%02d", m, s);
    }

    private String formatTotal(long seconds) {
        return StudyFormat.formatTotal(this, seconds);
    }

    // ---------------------------------------------------------------- report (v0.3)

    private void setScreen(int newScreen) {
        try {
            if (newScreen != SCREEN_TIMER && newScreen != SCREEN_REPORT) return;
            screen = newScreen;
            updateScreenUi();
            if (screen == SCREEN_REPORT) {
                clampReportCursor();
                refreshReport();
            }
        } catch (Throwable ignored) {
        }
    }

    private void updateScreenUi() {
        try {
            boolean timer = screen == SCREEN_TIMER;
            styleTab(mainTabTimer, timer);
            styleTab(mainTabReport, !timer);
            if (timerContent != null) {
                timerContent.setVisibility(timer ? View.VISIBLE : View.GONE);
            }
            if (reportContent != null) {
                reportContent.setVisibility(timer ? View.GONE : View.VISIBLE);
            }
        } catch (Throwable ignored) {
        }
    }

    private void selectReportMode(int newMode) {
        try {
            if (newMode != REP_DAY && newMode != REP_WEEK && newMode != REP_MONTH) return;
            reportMode = newMode;
            refreshReport();
        } catch (Throwable ignored) {
        }
    }

    private void goReportToday() {
        try {
            reportCursor.setTimeInMillis(System.currentTimeMillis());
            refreshReport();
        } catch (Throwable ignored) {
        }
    }

    private void moveReportPeriod(int delta) {
        try {
            Calendar today = Calendar.getInstance();
            if (reportMode == REP_DAY) {
                reportCursor.add(Calendar.DAY_OF_MONTH, delta);
            } else if (reportMode == REP_WEEK) {
                reportCursor.add(Calendar.DAY_OF_MONTH, delta * 7);
            } else {
                int day = reportCursor.get(Calendar.DAY_OF_MONTH);
                reportCursor.set(Calendar.DAY_OF_MONTH, 1);
                reportCursor.add(Calendar.MONTH, delta);
                int max = reportCursor.getActualMaximum(Calendar.DAY_OF_MONTH);
                reportCursor.set(Calendar.DAY_OF_MONTH, Math.min(day, max));
            }
            // 미래 기간은 보지 않고 현재 기간으로 고정합니다.
            if (isAfterCurrent(today)) {
                reportCursor.setTimeInMillis(today.getTimeInMillis());
            }
            refreshReport();
        } catch (Throwable ignored) {
        }
    }

    private void clampReportCursor() {
        try {
            Calendar today = Calendar.getInstance();
            if (isAfterCurrent(today)) {
                reportCursor.setTimeInMillis(today.getTimeInMillis());
            }
        } catch (Throwable ignored) {
        }
    }

    private boolean isAfterCurrent(Calendar today) {
        if (reportMode == REP_DAY) {
            return dateKey(reportCursor).compareTo(dateKey(today)) > 0;
        }
        if (reportMode == REP_WEEK) {
            return dateKey(mondayOf(reportCursor)).compareTo(dateKey(mondayOf(today))) > 0;
        }
        int ay = reportCursor.get(Calendar.YEAR);
        int am = reportCursor.get(Calendar.MONTH);
        int ty = today.get(Calendar.YEAR);
        int tm = today.get(Calendar.MONTH);
        return ay > ty || (ay == ty && am > tm);
    }

    private boolean isCurrentPeriod(Calendar today) {
        if (reportMode == REP_DAY) {
            return dateKey(reportCursor).equals(dateKey(today));
        }
        if (reportMode == REP_WEEK) {
            return dateKey(mondayOf(reportCursor)).equals(dateKey(mondayOf(today)));
        }
        return reportCursor.get(Calendar.YEAR) == today.get(Calendar.YEAR)
                && reportCursor.get(Calendar.MONTH) == today.get(Calendar.MONTH);
    }

    /** 해당 날짜가 속한 주의 월요일(00:00)을 돌려줍니다. (주간은 월~일) */
    private Calendar mondayOf(Calendar c) {
        Calendar m = (Calendar) c.clone();
        m.set(Calendar.HOUR_OF_DAY, 0);
        m.set(Calendar.MINUTE, 0);
        m.set(Calendar.SECOND, 0);
        m.set(Calendar.MILLISECOND, 0);
        int dow = m.get(Calendar.DAY_OF_WEEK); // SUNDAY=1 … SATURDAY=7
        int offset = (dow - Calendar.MONDAY + 7) % 7;
        m.add(Calendar.DAY_OF_MONTH, -offset);
        return m;
    }

    private void refreshReport() {
        try {
            styleTab(segDay, reportMode == REP_DAY);
            styleTab(segWeek, reportMode == REP_WEEK);
            styleTab(segMonth, reportMode == REP_MONTH);
            sectionDay.setVisibility(reportMode == REP_DAY ? View.VISIBLE : View.GONE);
            sectionWeek.setVisibility(reportMode == REP_WEEK ? View.VISIBLE : View.GONE);
            sectionMonth.setVisibility(reportMode == REP_MONTH ? View.VISIBLE : View.GONE);

            Calendar today = Calendar.getInstance();
            boolean current = isCurrentPeriod(today);
            btnNext.setEnabled(!current);
            btnNext.setAlpha(current ? 0.3f : 1f);
            btnToday.setVisibility(current ? View.GONE : View.VISIBLE);

            if (reportMode == REP_DAY) {
                renderReportDay(today);
            } else if (reportMode == REP_WEEK) {
                renderReportWeek(today);
            } else {
                renderReportMonth(today);
            }
            renderSubjectReport();
        } catch (Throwable ignored) {
        }
    }

    private void renderReportDay(Calendar today) {
        Calendar c = (Calendar) reportCursor.clone();
        boolean isToday = dateKey(c).equals(dateKey(today));
        tvRangeLabel.setText(formatDayLabel(c, today, isToday));

        String key = dateKey(c);
        long seconds = history.getSeconds(key);
        int sessions = history.getSessions(key);
        int goalMin = getGoalMinutes();
        long goalSec = goalMin * 60L;
        int percent = goalSec > 0 ? (int) Math.min(100L, seconds * 100L / goalSec) : 0;

        tvDailyTotal.setText(formatTotal(seconds));
        tvDailySessions.setText(StudyFormat.formatSessions(this, sessions));
        tvDailyPercent.setText(percent + "%");
        tvDailyPercent.setTextColor(getColor(percent >= 100 ? R.color.accent : R.color.text_primary));
        tvGoalLabel.setText(getString(R.string.daily_goal_format, formatTotal(goalSec), percent));
        progressGoal.setProgress(percent);
        String detail = formatTotal(seconds) + " / " + formatTotal(goalSec);
        if (goalSec > 0 && seconds >= goalSec) {
            detail = detail + " · " + getString(R.string.report_goal_done);
        }
        tvGoalDetail.setText(detail);
    }

    private String formatDayLabel(Calendar c, Calendar today, boolean isToday) {
        String label;
        try {
            int pattern = c.get(Calendar.YEAR) != today.get(Calendar.YEAR)
                    ? R.string.date_pattern_day_year
                    : R.string.date_pattern_day;
            label = StudyFormat.formatDate(this, c, pattern);
            if (isToday) label = label + " · " + getString(R.string.suffix_today);
        } catch (Throwable t) {
            label = "";
        }
        return label;
    }

    private void renderReportWeek(Calendar today) {
        Calendar monday = mondayOf(reportCursor);
        Calendar todayMonday = mondayOf(today);
        boolean isThisWeek = dateKey(monday).equals(dateKey(todayMonday));

        Calendar sunday = (Calendar) monday.clone();
        sunday.add(Calendar.DAY_OF_MONTH, 6);
        tvRangeLabel.setText(formatWeekRange(monday, sunday, isThisWeek));

        String todayKeyStr = dateKey(today);
        long[] values = new long[7];
        long total = 0L;
        int sessions = 0;
        int highlight = -1;
        for (int i = 0; i < 7; i++) {
            Calendar d = (Calendar) monday.clone();
            d.add(Calendar.DAY_OF_MONTH, i);
            String key = dateKey(d);
            values[i] = history.getSeconds(key);
            sessions += history.getSessions(key);
            total += values[i];
            if (key.equals(todayKeyStr)) highlight = i;
        }
        // 이번 주는 지난 날짜 수(오늘 포함)로, 지난 주는 7일로 나눕니다.
        int divisor = isThisWeek ? (highlight >= 0 ? highlight + 1 : 7) : 7;
        long avg = divisor > 0 ? total / divisor : 0L;

        tvWeeklyTotal.setText(formatTotal(total));
        tvWeeklyAvg.setText(formatTotal(avg));
        tvWeeklySessions.setText(StudyFormat.formatSessions(this, sessions));
        String[] weekdayLabels = getResources().getStringArray(R.array.weekday_labels);
        weeklyChart.setData(weekdayLabels, values, highlight);
    }

    private String formatWeekRange(Calendar mon, Calendar sun, boolean isThisWeek) {
        String label;
        try {
            boolean sameYear = mon.get(Calendar.YEAR) == sun.get(Calendar.YEAR);
            int pattern = sameYear ? R.string.date_pattern_month_day : R.string.date_pattern_month_day_year;
            String start = StudyFormat.formatDate(this, mon, pattern);
            String end = StudyFormat.formatDate(this, sun, pattern);
            label = getString(R.string.date_range_format, start, end);
            if (isThisWeek) label = label + " · " + getString(R.string.suffix_this_week);
        } catch (Throwable t) {
            label = "";
        }
        return label;
    }

    private void renderReportMonth(Calendar today) {
        Calendar c = (Calendar) reportCursor.clone();
        int year = c.get(Calendar.YEAR);
        int month = c.get(Calendar.MONTH);
        boolean isThisMonth = year == today.get(Calendar.YEAR) && month == today.get(Calendar.MONTH);
        String monthLabel = StudyFormat.formatDate(this, c, R.string.date_pattern_month);
        tvRangeLabel.setText(monthLabel + (isThisMonth ? " · " + getString(R.string.suffix_this_month) : ""));

        int daysInMonth = c.getActualMaximum(Calendar.DAY_OF_MONTH);
        Calendar day = (Calendar) c.clone();
        day.set(Calendar.DAY_OF_MONTH, 1);
        int firstDow = day.get(Calendar.DAY_OF_WEEK); // SUNDAY=1 … SATURDAY=7
        int offsetMon = (firstDow - Calendar.MONDAY + 7) % 7; // 1일이 월요일이면 0
        int numWeeks = ((offsetMon + daysInMonth - 1) / 7) + 1; // 4~6

        long[] weekTotals = new long[numWeeks];
        long total = 0L;
        int studyDays = 0;
        int bestDay = 0;
        long bestSec = 0L;

        for (int d = 1; d <= daysInMonth; d++) {
            day.set(Calendar.DAY_OF_MONTH, d);
            long sec = history.getSeconds(dateKey(day));
            int wi = Math.min(numWeeks - 1, Math.max(0, (offsetMon + d - 1) / 7));
            weekTotals[wi] += sec;
            total += sec;
            if (sec > 0L) studyDays++;
            if (sec > bestSec) {
                bestSec = sec;
                bestDay = d;
            }
        }
        // 이번 달은 오늘까지의 날짜 수로, 지난 달은 그 달 전체 일수로 나눕니다.
        int divisor = isThisMonth ? today.get(Calendar.DAY_OF_MONTH) : daysInMonth;
        long avg = divisor > 0 ? total / divisor : 0L;

        tvMonthlyTotal.setText(formatTotal(total));
        tvMonthlyDays.setText(StudyFormat.formatDays(this, studyDays));
        tvMonthlyAvg.setText(formatTotal(avg));

        String[] labels = new String[numWeeks];
        for (int i = 0; i < numWeeks; i++) {
            labels[i] = getString(R.string.week_chart_label, i + 1);
        }
        int highlight = -1;
        if (isThisMonth) {
            int td = today.get(Calendar.DAY_OF_MONTH);
            highlight = Math.min(numWeeks - 1, Math.max(0, (offsetMon + td - 1) / 7));
        }
        monthlyChart.setData(labels, weekTotals, highlight);

        if (bestSec > 0L) {
            Calendar bestCal = (Calendar) c.clone();
            bestCal.set(Calendar.DAY_OF_MONTH, bestDay);
            String bestDate = StudyFormat.formatDate(this, bestCal, R.string.date_pattern_month_day);
            tvMonthlyBest.setText(getString(R.string.report_monthly_best_prefix)
                    + ": " + bestDate + " · " + formatTotal(bestSec));
        } else {
            tvMonthlyBest.setText(R.string.report_monthly_best_empty);
        }
    }

    private int getGoalMinutes() {
        int min = DEFAULT_GOAL_MINUTES;
        try {
            min = prefs.getInt(KEY_GOAL_MINUTES, DEFAULT_GOAL_MINUTES);
        } catch (Throwable ignored) {
        }
        if (min < 5) min = 5;
        if (min > 24 * 60) min = 24 * 60;
        return min;
    }

    private void showGoalDialog() {
        try {
            int current = getGoalMinutes();
            int checked = -1;
            for (int i = 0; i < GOAL_OPTIONS_MIN.length; i++) {
                if (GOAL_OPTIONS_MIN[i] == current) {
                    checked = i;
                    break;
                }
            }
            new AlertDialog.Builder(this)
                    .setTitle(R.string.report_goal_dialog_title)
                    .setSingleChoiceItems(getResources().getStringArray(R.array.goal_options_labels), checked, (dialog, which) -> {
                        try {
                            if (which >= 0 && which < GOAL_OPTIONS_MIN.length) {
                                prefs.edit().putInt(KEY_GOAL_MINUTES, GOAL_OPTIONS_MIN[which]).apply();
                            }
                        } catch (Throwable ignored) {
                        }
                        try {
                            dialog.dismiss();
                        } catch (Throwable ignored) {
                        }
                        refreshReport();
                    })
                    .setNegativeButton(R.string.report_cancel, null)
                    .show();
        } catch (Throwable ignored) {
        }
    }

    // ---------------------------------------------------------------- subjects (v0.4)

    private void setupSubjects() {
        try {
            reloadSubjects();
            String saved = history.getSelectedSubject();
            selectedSubjectId = saved;
            if (!subjectExistsInList(selectedSubjectId)) {
                selectedSubjectId = StudyHistoryStore.SUBJECT_GENERAL;
                history.setSelectedSubject(selectedSubjectId);
            }
            rebuildSubjectChips();
        } catch (Throwable ignored) {
        }
    }

    private void reloadSubjects() {
        try {
            subjects = history.getSubjects(this);
        } catch (Throwable t) {
            subjects = new ArrayList<>();
        }
    }

    private boolean subjectExistsInList(String id) {
        try {
            for (StudyHistoryStore.Subject sub : subjects) {
                if (sub.id.equals(id)) return true;
            }
        } catch (Throwable ignored) {
        }
        return false;
    }

    private void rebuildSubjectChips() {
        try {
            if (subjectRow == null) return;
            subjectRow.removeAllViews();
            for (final StudyHistoryStore.Subject sub : subjects) {
                TextView chip = makeSubjectChip(sub.name, sub.id.equals(selectedSubjectId));
                chip.setOnClickListener(v -> {
                    try {
                        selectSubject(sub.id);
                    } catch (Throwable ignored) {
                    }
                });
                if (!sub.builtin) {
                    chip.setOnLongClickListener(v -> {
                        try {
                            showDeleteSubjectDialog(sub);
                        } catch (Throwable ignored) {
                        }
                        return true;
                    });
                }
                subjectRow.addView(chip);
            }
            TextView addChip = makeSubjectChip(getString(R.string.subject_add), false);
            addChip.setTextColor(getColor(R.color.accent));
            addChip.setOnClickListener(v -> {
                try {
                    showAddSubjectDialog();
                } catch (Throwable ignored) {
                }
            });
            subjectRow.addView(addChip);
        } catch (Throwable ignored) {
        }
    }

    private TextView makeSubjectChip(String text, boolean selected) {
        TextView tv = new TextView(this);
        tv.setText(text);
        tv.setTextSize(13f);
        tv.setGravity(Gravity.CENTER);
        tv.setSingleLine(true);
        tv.setEllipsize(TextUtils.TruncateAt.END);
        tv.setBackgroundResource(selected ? R.drawable.bg_chip_selected : R.drawable.bg_chip);
        tv.setTextColor(getColor(selected ? R.color.accent : R.color.text_secondary));
        tv.setTypeface(null, selected ? Typeface.BOLD : Typeface.NORMAL);
        int padH = dp(14);
        int padV = dp(8);
        tv.setPadding(padH, padV, padH, padV);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.rightMargin = dp(8);
        tv.setLayoutParams(lp);
        tv.setClickable(true);
        tv.setFocusable(true);
        return tv;
    }

    private void selectSubject(String id) {
        try {
            if (id == null || id.isEmpty()) return;
            if (!subjectExistsInList(id)) return;
            selectedSubjectId = id;
            history.setSelectedSubject(id);
            rebuildSubjectChips();
        } catch (Throwable ignored) {
        }
    }

    private void showAddSubjectDialog() {
        try {
            final EditText input = new EditText(this);
            input.setHint(R.string.subject_add_hint);
            input.setSingleLine(true);
            input.setInputType(InputType.TYPE_CLASS_TEXT);
            input.setFilters(new InputFilter[]{new InputFilter.LengthFilter(24)});
            input.setTextColor(getColor(R.color.text_primary));
            input.setHintTextColor(getColor(R.color.text_muted));
            FrameLayout container = new FrameLayout(this);
            FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.leftMargin = dp(20);
            lp.rightMargin = dp(20);
            lp.topMargin = dp(8);
            container.addView(input, lp);

            final AlertDialog dialog = new AlertDialog.Builder(this)
                    .setTitle(R.string.subject_add_dialog_title)
                    .setMessage(R.string.subject_add_dialog_message)
                    .setView(container)
                    .setPositiveButton(R.string.subject_add_confirm, null)
                    .setNegativeButton(R.string.report_cancel, null)
                    .show();
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
                try {
                    String name = input.getText() != null ? input.getText().toString().trim() : "";
                    if (name.isEmpty()) {
                        Toast.makeText(this, R.string.subject_name_required, Toast.LENGTH_SHORT).show();
                        return;
                    }
                    String newId = history.addCustomSubject(this, name);
                    if (newId == null || newId.isEmpty()) {
                        Toast.makeText(this, R.string.subject_duplicate, Toast.LENGTH_SHORT).show();
                        return;
                    }
                    reloadSubjects();
                    selectedSubjectId = newId;
                    history.setSelectedSubject(newId);
                    rebuildSubjectChips();
                    Toast.makeText(this, getString(R.string.subject_added_toast, name), Toast.LENGTH_SHORT).show();
                    dialog.dismiss();
                } catch (Throwable ignored) {
                }
            });
        } catch (Throwable ignored) {
        }
    }

    private void showDeleteSubjectDialog(final StudyHistoryStore.Subject sub) {
        try {
            if (sub == null || sub.builtin) return;
            new AlertDialog.Builder(this)
                    .setTitle(R.string.subject_delete_dialog_title)
                    .setMessage(getString(R.string.subject_delete_message, sub.name))
                    .setPositiveButton(R.string.subject_delete_confirm, (dialog, which) -> {
                        try {
                            boolean ok = history.removeCustomSubject(sub.id);
                            if (ok) {
                                Toast.makeText(this, getString(R.string.subject_deleted_toast, sub.name),
                                        Toast.LENGTH_SHORT).show();
                            }
                            reloadSubjects();
                            if (!subjectExistsInList(selectedSubjectId)) {
                                selectedSubjectId = StudyHistoryStore.SUBJECT_GENERAL;
                                history.setSelectedSubject(selectedSubjectId);
                            }
                            rebuildSubjectChips();
                            if (screen == SCREEN_REPORT) refreshReport();
                            StudyWidgetProvider.updateAllWidgets(this);
                        } catch (Throwable ignored) {
                        }
                    })
                    .setNegativeButton(R.string.report_cancel, null)
                    .show();
        } catch (Throwable ignored) {
        }
    }

    // ---------------------------------------------------------------- D-Day (v0.4)

    private void setupDdayBadge() {
        try {
            if (tvDdayBadge == null) return;
            tvDdayBadge.setClickable(true);
            tvDdayBadge.setFocusable(true);
            updateDdayBadge();
        } catch (Throwable ignored) {
        }
    }

    private void updateDdayBadge() {
        try {
            if (tvDdayBadge == null) return;
            String text = StudyFormat.ddayBadgeText(this);
            if (text == null) {
                tvDdayBadge.setText(R.string.dday_badge_unset);
                tvDdayBadge.setTextColor(getColor(R.color.text_secondary));
                tvDdayBadge.setTypeface(null, Typeface.NORMAL);
            } else {
                tvDdayBadge.setText(text);
                tvDdayBadge.setTextColor(getColor(R.color.accent));
                tvDdayBadge.setTypeface(null, Typeface.BOLD);
            }
        } catch (Throwable ignored) {
        }
    }

    private void showDdayDialog() {
        try {
            final SharedPreferences p = getSharedPreferences(PREFS, MODE_PRIVATE);
            final String existingTitle = p.getString(StudyFormat.KEY_DDAY_TITLE, "");
            final String existingDate = p.getString(StudyFormat.KEY_DDAY_DATE, "");
            final Calendar[] chosenRef = {StudyFormat.parseDateKey(existingDate)};
            final boolean hadDday = chosenRef[0] != null;

            View content = getLayoutInflater().inflate(R.layout.dialog_dday, null);
            final EditText etTitle = content.findViewById(R.id.etDdayTitle);
            final TextView tvDate = content.findViewById(R.id.tvDdayDate);
            etTitle.setHint(R.string.dday_title_hint);
            etTitle.setText(existingTitle != null ? existingTitle : "");

            final Runnable renderDate = () -> {
                try {
                    if (chosenRef[0] != null) {
                        tvDate.setText(StudyFormat.formatDate(this, chosenRef[0], R.string.date_pattern_month_day_year));
                        tvDate.setTextColor(getColor(R.color.accent));
                    } else {
                        tvDate.setText(R.string.dday_date_unset);
                        tvDate.setTextColor(getColor(R.color.text_secondary));
                    }
                } catch (Throwable ignored) {
                }
            };
            renderDate.run();

            AlertDialog.Builder builder = new AlertDialog.Builder(this)
                    .setTitle(R.string.dday_dialog_title)
                    .setView(content)
                    .setPositiveButton(R.string.dday_save, null)
                    .setNegativeButton(R.string.dday_cancel, null);
            if (hadDday) {
                builder.setNeutralButton(R.string.dday_clear, null);
            }
            final AlertDialog dialog = builder.show();

            tvDate.setOnClickListener(v -> {
                try {
                    Calendar init = chosenRef[0] != null ? chosenRef[0] : Calendar.getInstance();
                    DatePickerDialog dpd = new DatePickerDialog(this, (view, year, month, dayOfMonth) -> {
                        try {
                            Calendar picked = Calendar.getInstance();
                            picked.clear();
                            picked.set(year, month, dayOfMonth);
                            chosenRef[0] = picked;
                            renderDate.run();
                        } catch (Throwable ignored) {
                        }
                    }, init.get(Calendar.YEAR), init.get(Calendar.MONTH), init.get(Calendar.DAY_OF_MONTH));
                    dpd.show();
                } catch (Throwable ignored) {
                }
            });

            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
                try {
                    String title = etTitle.getText() != null ? etTitle.getText().toString().trim() : "";
                    if (title.isEmpty()) {
                        Toast.makeText(this, R.string.dday_title_required, Toast.LENGTH_SHORT).show();
                        return;
                    }
                    if (chosenRef[0] == null) {
                        Toast.makeText(this, R.string.dday_date_required, Toast.LENGTH_SHORT).show();
                        return;
                    }
                    p.edit()
                            .putString(StudyFormat.KEY_DDAY_TITLE, title)
                            .putString(StudyFormat.KEY_DDAY_DATE, StudyFormat.dateKey(chosenRef[0]))
                            .apply();
                    Toast.makeText(this, R.string.dday_saved_toast, Toast.LENGTH_SHORT).show();
                    dialog.dismiss();
                    updateDdayBadge();
                    StudyWidgetProvider.updateAllWidgets(this);
                } catch (Throwable ignored) {
                }
            });
            if (hadDday) {
                dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v -> {
                    try {
                        p.edit()
                                .remove(StudyFormat.KEY_DDAY_TITLE)
                                .remove(StudyFormat.KEY_DDAY_DATE)
                                .apply();
                        Toast.makeText(this, R.string.dday_cleared_toast, Toast.LENGTH_SHORT).show();
                        dialog.dismiss();
                        updateDdayBadge();
                        StudyWidgetProvider.updateAllWidgets(this);
                    } catch (Throwable ignored) {
                    }
                });
            }
        } catch (Throwable ignored) {
        }
    }

    // ---------------------------------------------------------------- subject report (v0.4)

    private List<String> reportDates() {
        List<String> list = new ArrayList<>();
        try {
            Calendar c = (Calendar) reportCursor.clone();
            if (reportMode == REP_DAY) {
                list.add(dateKey(c));
            } else if (reportMode == REP_WEEK) {
                Calendar d = mondayOf(c);
                for (int i = 0; i < 7; i++) {
                    list.add(dateKey(d));
                    d.add(Calendar.DAY_OF_MONTH, 1);
                }
            } else {
                Calendar d = (Calendar) c.clone();
                d.set(Calendar.DAY_OF_MONTH, 1);
                int days = d.getActualMaximum(Calendar.DAY_OF_MONTH);
                for (int i = 0; i < days; i++) {
                    list.add(dateKey(d));
                    d.add(Calendar.DAY_OF_MONTH, 1);
                }
            }
        } catch (Throwable ignored) {
        }
        return list;
    }

    private void renderSubjectReport() {
        try {
            if (subjectReportContainer == null) return;
            subjectReportContainer.removeAllViews();
            List<String> dates = reportDates();
            List<StudyHistoryStore.Subject> list = history.getSubjects(this);
            if (list.isEmpty() || dates.isEmpty()) {
                if (tvSubjectReportEmpty != null) tvSubjectReportEmpty.setVisibility(View.VISIBLE);
                subjectReportContainer.setVisibility(View.GONE);
                return;
            }
            long total = 0L;
            long[] per = new long[list.size()];
            for (String d : dates) {
                for (int i = 0; i < list.size(); i++) {
                    long sec = history.getSubjectSeconds(d, list.get(i).id, list);
                    if (sec > 0L) {
                        per[i] += sec;
                        total += sec;
                    }
                }
            }
            if (total <= 0L) {
                if (tvSubjectReportEmpty != null) tvSubjectReportEmpty.setVisibility(View.VISIBLE);
                subjectReportContainer.setVisibility(View.GONE);
                return;
            }
            if (tvSubjectReportEmpty != null) tvSubjectReportEmpty.setVisibility(View.GONE);
            subjectReportContainer.setVisibility(View.VISIBLE);

            Integer[] order = new Integer[list.size()];
            for (int i = 0; i < order.length; i++) order[i] = i;
            Arrays.sort(order, (a, b) -> Long.compare(per[b], per[a]));
            for (int idx : order) {
                if (per[idx] <= 0L) continue;
                addSubjectReportRow(list.get(idx).name, per[idx], total);
            }
        } catch (Throwable ignored) {
        }
    }

    private void addSubjectReportRow(String name, long sec, long total) {
        try {
            int percent = total > 0L ? (int) Math.round(sec * 100.0 / (double) total) : 0;

            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.VERTICAL);
            LinearLayout.LayoutParams rowLp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            rowLp.bottomMargin = dp(12);
            row.setLayoutParams(rowLp);

            LinearLayout line = new LinearLayout(this);
            line.setOrientation(LinearLayout.HORIZONTAL);
            line.setGravity(Gravity.CENTER_VERTICAL);

            TextView tvName = new TextView(this);
            tvName.setText(name);
            tvName.setTextColor(getColor(R.color.text_primary));
            tvName.setTextSize(13f);
            tvName.setTypeface(null, Typeface.BOLD);
            tvName.setSingleLine(true);
            tvName.setEllipsize(TextUtils.TruncateAt.END);
            line.addView(tvName, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

            TextView tvTime = new TextView(this);
            tvTime.setText(formatTotal(sec));
            tvTime.setTextColor(getColor(R.color.text_secondary));
            tvTime.setTextSize(12f);
            tvTime.setPadding(0, 0, dp(10), 0);
            line.addView(tvTime, new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

            TextView tvPct = new TextView(this);
            tvPct.setText(getString(R.string.report_subject_percent, percent));
            tvPct.setTextColor(getColor(R.color.accent));
            tvPct.setTextSize(12f);
            tvPct.setTypeface(null, Typeface.BOLD);
            tvPct.setGravity(Gravity.END);
            tvPct.setMinWidth(dp(40));
            line.addView(tvPct, new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

            row.addView(line, new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

            ProgressBar bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
            bar.setMax(100);
            bar.setProgress(Math.max(0, Math.min(100, percent)));
            try {
                bar.setProgressDrawable(getDrawable(R.drawable.progress_goal));
            } catch (Throwable ignored) {
            }
            LinearLayout.LayoutParams barLp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, dp(6));
            barLp.topMargin = dp(5);
            row.addView(bar, barLp);

            subjectReportContainer.addView(row);
        } catch (Throwable ignored) {
        }
    }

    // ---------------------------------------------------------------- referral (v0.5)

    private void setupReferral() {
        try {
            referral = new ReferralManager(getApplicationContext());
            referral.setListener(new ReferralManager.Listener() {
                @Override
                public void onReferralRewardApplied(long untilMs, boolean fromOwnClaim) {
                    try {
                        updateAdUi();
                        int msg;
                        if (!referral.isServerConfigured()) {
                            msg = R.string.referral_toast_demo_reward;
                        } else if (fromOwnClaim) {
                            msg = R.string.referral_toast_reward_granted;
                        } else {
                            msg = R.string.referral_toast_referrer_reward;
                        }
                        Toast.makeText(MainActivity.this, msg, Toast.LENGTH_LONG).show();
                    } catch (Throwable ignored) {
                    }
                }

                @Override
                public void onReferralStateChanged() {
                    try {
                        refreshReferralDialog();
                    } catch (Throwable ignored) {
                    }
                }
            });
        } catch (Throwable ignored) {
        }
    }

    private void notifyFocusSessionCompleted() {
        try {
            if (referral != null) referral.onFocusSessionCompleted();
        } catch (Throwable ignored) {
        }
    }

    private void showReferralDialog() {
        try {
            final View content = getLayoutInflater().inflate(R.layout.dialog_referral, null);
            final TextView tvDemo = content.findViewById(R.id.tvReferralDemoNotice);
            final TextView tvMyCode = content.findViewById(R.id.tvMyCode);
            final TextView btnCopy = content.findViewById(R.id.btnCopyCode);
            final TextView btnShare = content.findViewById(R.id.btnShareCode);
            final TextView tvStats = content.findViewById(R.id.tvMyStats);
            final EditText etCode = content.findViewById(R.id.etFriendCode);
            final TextView btnApply = content.findViewById(R.id.btnClaimCode);
            final TextView tvStatus = content.findViewById(R.id.tvClaimStatus);

            tvDemo.setVisibility(referral.isServerConfigured() ? View.GONE : View.VISIBLE);

            referralDialogRefresher = () -> {
                try {
                    String code = referral.myCode();
                    if (code == null || code.isEmpty()) {
                        tvMyCode.setText(R.string.referral_code_loading);
                        tvMyCode.setTextColor(getColor(R.color.text_muted));
                    } else {
                        tvMyCode.setText(code);
                        tvMyCode.setTextColor(getColor(R.color.accent));
                    }
                    tvStats.setText(getString(R.string.referral_stats_format,
                            referral.invitedCount(), referral.rewardedCount()));

                    String status = referral.claimStatus();
                    if (ReferralManager.CLAIM_PENDING.equals(status)) {
                        tvStatus.setText(R.string.referral_status_pending);
                        tvStatus.setTextColor(getColor(R.color.accent));
                    } else if (ReferralManager.CLAIM_COMPLETED.equals(status)) {
                        tvStatus.setText(R.string.referral_status_completed);
                        tvStatus.setTextColor(getColor(R.color.accent));
                    } else {
                        tvStatus.setText(R.string.referral_hint_none);
                        tvStatus.setTextColor(getColor(R.color.text_secondary));
                    }

                    String claimed = referral.claimedCode();
                    if (claimed != null && !claimed.isEmpty()) {
                        tvStatus.append("\n" + getString(R.string.referral_status_claimed_code_format, claimed));
                        etCode.setText(claimed);
                        etCode.setEnabled(false);
                        etCode.setAlpha(0.6f);
                        btnApply.setEnabled(false);
                        btnApply.setAlpha(0.4f);
                    } else {
                        etCode.setEnabled(true);
                        etCode.setAlpha(1f);
                        btnApply.setEnabled(true);
                        btnApply.setAlpha(1f);
                    }
                } catch (Throwable ignored) {
                }
            };
            referralDialogRefresher.run();

            btnCopy.setOnClickListener(v -> {
                try {
                    copyReferralCode();
                } catch (Throwable ignored) {
                }
            });
            btnShare.setOnClickListener(v -> {
                try {
                    shareReferralCode();
                } catch (Throwable ignored) {
                }
            });
            btnApply.setOnClickListener(v -> {
                try {
                    applyReferralCode(etCode, btnApply);
                } catch (Throwable ignored) {
                }
            });

            AlertDialog dialog = new AlertDialog.Builder(this)
                    .setTitle(R.string.referral_dialog_title)
                    .setView(content)
                    .setNegativeButton(R.string.referral_btn_close, null)
                    .show();
            referralDialog = dialog;
            dialog.setOnDismissListener(d -> {
                referralDialog = null;
                referralDialogRefresher = null;
            });
            // Refresh codes/counts from the server when connected (no-op in demo mode).
            try {
                referral.sync(true);
            } catch (Throwable ignored) {
            }
        } catch (Throwable ignored) {
        }
    }

    private void refreshReferralDialog() {
        try {
            Runnable r = referralDialogRefresher;
            if (r != null && referralDialog != null && referralDialog.isShowing()) r.run();
        } catch (Throwable ignored) {
        }
    }

    private void copyReferralCode() {
        try {
            String code = referral != null ? referral.myCode() : "";
            if (code == null || code.isEmpty()) {
                if (referral != null) referral.sync(true);
                Toast.makeText(this, R.string.referral_err_network, Toast.LENGTH_SHORT).show();
                return;
            }
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("study-timer referral", code));
                Toast.makeText(this, R.string.referral_toast_copied, Toast.LENGTH_SHORT).show();
            }
        } catch (Throwable ignored) {
        }
    }

    private void shareReferralCode() {
        try {
            String code = referral != null ? referral.myCode() : "";
            if (code == null || code.isEmpty()) {
                if (referral != null) referral.sync(true);
                Toast.makeText(this, R.string.referral_err_network, Toast.LENGTH_SHORT).show();
                return;
            }
            Intent send = new Intent(Intent.ACTION_SEND);
            send.setType("text/plain");
            send.putExtra(Intent.EXTRA_TEXT, getString(R.string.referral_share_text, code));
            startActivity(Intent.createChooser(send, getString(R.string.referral_share_title)));
        } catch (Throwable t) {
            Toast.makeText(this, R.string.referral_err_unknown, Toast.LENGTH_SHORT).show();
        }
    }

    private void applyReferralCode(final EditText etCode, final TextView btnApply) {
        try {
            if (etCode == null || btnApply == null) return;
            String input = etCode.getText() != null ? etCode.getText().toString() : "";
            final String normalized = ReferralManager.normalizeCode(input);
            if (normalized.length() < 6 || normalized.length() > 8) {
                Toast.makeText(this, R.string.referral_err_invalid, Toast.LENGTH_SHORT).show();
                return;
            }
            btnApply.setEnabled(false);
            btnApply.setAlpha(0.5f);
            referral.claim(normalized, new ReferralManager.ClaimCallback() {
                @Override
                public void onSuccess() {
                    try {
                        Toast.makeText(MainActivity.this, R.string.referral_toast_claimed_pending, Toast.LENGTH_LONG).show();
                        refreshReferralDialog();
                    } catch (Throwable ignored) {
                    }
                }

                @Override
                public void onError(String errorCode) {
                    try {
                        btnApply.setEnabled(true);
                        btnApply.setAlpha(1f);
                        Toast.makeText(MainActivity.this, referralErrorString(errorCode), Toast.LENGTH_SHORT).show();
                    } catch (Throwable ignored) {
                    }
                }
            });
        } catch (Throwable ignored) {
        }
    }

    private int referralErrorString(String errorCode) {
        if ("invalid_code".equals(errorCode)) return R.string.referral_err_invalid;
        if ("self_referral".equals(errorCode)) return R.string.referral_err_self;
        if ("already_claimed".equals(errorCode)) return R.string.referral_err_already;
        if ("not_found".equals(errorCode)) return R.string.referral_err_not_found;
        if ("network".equals(errorCode)) return R.string.referral_err_network;
        return R.string.referral_err_unknown;
    }

    // ---------------------------------------------------------------- support developer (v0.5)

    private void onSupportDevClicked() {
        try {
            String url = "";
            try {
                url = getString(R.string.coupang_partners_url);
            } catch (Throwable ignored) {
            }
            url = url == null ? "" : url.trim();
            if (url.startsWith("http://") || url.startsWith("https://")) {
                try {
                    Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
                    startActivity(intent);
                    Toast.makeText(this, R.string.support_dev_thanks_toast, Toast.LENGTH_SHORT).show();
                } catch (Throwable t) {
                    Toast.makeText(this, R.string.support_dev_open_failed, Toast.LENGTH_SHORT).show();
                }
            } else {
                Toast.makeText(this, R.string.support_dev_not_ready_toast, Toast.LENGTH_LONG).show();
            }
        } catch (Throwable ignored) {
        }
    }

    // ---------------------------------------------------------------- study DND (v0.6)

    private NotificationManager getNotificationManager() {
        try {
            return (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        } catch (Throwable ignored) {
            return null;
        }
    }

    private boolean isDndActive() {
        return prefs != null && prefs.getBoolean(KEY_DND_ACTIVE, false);
    }

    private void onDndClicked() {
        NotificationManager nm = getNotificationManager();
        if (nm == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.M) {
            Toast.makeText(this, R.string.dnd_toast_unsupported, Toast.LENGTH_SHORT).show();
            return;
        }
        if (isDndActive()) {
            if (!nm.isNotificationPolicyAccessGranted()) {
                // Access was revoked while DND was on: ask again so the backed-up filter can be restored.
                prefs.edit().putString(KEY_DND_PENDING_ACTION, DND_PENDING_RESTORE).apply();
                showDndPermissionDialog();
                return;
            }
            restoreDnd(nm);
            return;
        }
        if (!nm.isNotificationPolicyAccessGranted()) {
            prefs.edit().putString(KEY_DND_PENDING_ACTION, DND_PENDING_ENABLE).apply();
            showDndPermissionDialog();
            return;
        }
        if (enableDnd(nm)) {
            afterDndEnabled();
        } else {
            Toast.makeText(this, R.string.dnd_toast_enable_failed, Toast.LENGTH_LONG).show();
        }
    }

    /** Called from onResume: finishes the DND action the user started before visiting system settings. */
    private void handleDndPendingAction() {
        if (prefs == null) return;
        String action = prefs.getString(KEY_DND_PENDING_ACTION, "");
        if (action == null || action.isEmpty()) return;
        prefs.edit().remove(KEY_DND_PENDING_ACTION).apply();

        NotificationManager nm = getNotificationManager();
        if (nm == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.M) return;
        if (!nm.isNotificationPolicyAccessGranted()) {
            if (DND_PENDING_ENABLE.equals(action)) {
                Toast.makeText(this, R.string.dnd_permission_denied, Toast.LENGTH_SHORT).show();
            }
            updateDndUi();
            return;
        }
        if (DND_PENDING_ENABLE.equals(action)) {
            if (isDndActive()) return;
            if (enableDnd(nm)) {
                afterDndEnabled();
            } else {
                Toast.makeText(this, R.string.dnd_toast_enable_failed, Toast.LENGTH_LONG).show();
            }
        } else if (DND_PENDING_RESTORE.equals(action)) {
            restoreDnd(nm);
        }
    }

    /** Keeps the saved DND state in sync with the device (for example after a reboot resets the filter). */
    private void reconcileDndState() {
        if (!isDndActive()) return;
        NotificationManager nm = getNotificationManager();
        if (nm == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.M) return;
        if (!nm.isNotificationPolicyAccessGranted()) return;
        int applied = prefs.getInt(KEY_DND_APPLIED_FILTER, 0);
        if (applied <= 0) return;
        if (nm.getCurrentInterruptionFilter() == applied) return;
        // Someone or something else changed Do Not Disturb; detach so OFF never overwrites their choice.
        prefs.edit()
                .putBoolean(KEY_DND_ACTIVE, false)
                .remove(KEY_DND_PREV_FILTER)
                .remove(KEY_DND_APPLIED_FILTER)
                .apply();
    }

    private void showDndPermissionDialog() {
        try {
            if (isFinishing()) return;
            new AlertDialog.Builder(this)
                    .setTitle(R.string.dnd_permission_title)
                    .setMessage(R.string.dnd_permission_message)
                    .setPositiveButton(R.string.dnd_permission_open, (d, w) -> {
                        try {
                            startActivity(new Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS));
                        } catch (Throwable t) {
                            prefs.edit().remove(KEY_DND_PENDING_ACTION).apply();
                            Toast.makeText(MainActivity.this, R.string.dnd_toast_settings_failed, Toast.LENGTH_SHORT).show();
                        }
                    })
                    .setNegativeButton(R.string.dnd_permission_cancel, (d, w) ->
                            prefs.edit().remove(KEY_DND_PENDING_ACTION).apply())
                    .show();
        } catch (Throwable ignored) {
        }
    }

    /**
     * Backs up the current interruption filter and switches the device to Do Not Disturb.
     * Prefers INTERRUPTION_FILTER_NONE (block everything), then ALARMS, and falls back to
     * INTERRUPTION_FILTER_PRIORITY when the device does not allow the stricter filters.
     */
    private boolean enableDnd(NotificationManager nm) {
        if (nm == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.M) return false;
        try {
            if (!nm.isNotificationPolicyAccessGranted()) return false;
            int prev = nm.getCurrentInterruptionFilter();
            if (prev <= 0) prev = NotificationManager.INTERRUPTION_FILTER_ALL;
            int applied = applyDndFilter(nm);
            if (applied == 0) return false;
            prefs.edit()
                    .putBoolean(KEY_DND_ACTIVE, true)
                    .putInt(KEY_DND_PREV_FILTER, prev)
                    .putInt(KEY_DND_APPLIED_FILTER, applied)
                    .apply();
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }

    private int applyDndFilter(NotificationManager nm) {
        int[] candidates = {
                NotificationManager.INTERRUPTION_FILTER_NONE,
                NotificationManager.INTERRUPTION_FILTER_ALARMS,
                NotificationManager.INTERRUPTION_FILTER_PRIORITY
        };
        for (int filter : candidates) {
            try {
                nm.setInterruptionFilter(filter);
                if (nm.getCurrentInterruptionFilter() == filter) return filter;
            } catch (SecurityException se) {
                return 0; // policy access was revoked
            } catch (Throwable ignored) {
            }
        }
        return 0;
    }

    private void afterDndEnabled() {
        try {
            updateDndUi();
            int applied = prefs.getInt(KEY_DND_APPLIED_FILTER, NotificationManager.INTERRUPTION_FILTER_NONE);
            boolean fullBlock = applied == NotificationManager.INTERRUPTION_FILTER_NONE
                    || applied == NotificationManager.INTERRUPTION_FILTER_ALARMS;
            boolean networkOn = isNetworkAvailable();
            int msg;
            if (!fullBlock) {
                msg = R.string.dnd_toast_on_priority;
            } else if (!networkOn) {
                msg = R.string.dnd_toast_on_no_network;
            } else {
                msg = R.string.dnd_toast_on;
            }
            Toast.makeText(this, msg, Toast.LENGTH_LONG).show();
            if (networkOn) openInternetPanel();
        } catch (Throwable ignored) {
        }
    }

    /** Restores the interruption filter backed up when Study DND was turned on. */
    private void restoreDnd(NotificationManager nm) {
        try {
            int prev = prefs.getInt(KEY_DND_PREV_FILTER, NotificationManager.INTERRUPTION_FILTER_ALL);
            if (prev <= 0) prev = NotificationManager.INTERRUPTION_FILTER_ALL;
            if (nm != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.M
                    && nm.isNotificationPolicyAccessGranted()) {
                nm.setInterruptionFilter(prev);
            }
        } catch (Throwable ignored) {
        }
        prefs.edit()
                .putBoolean(KEY_DND_ACTIVE, false)
                .remove(KEY_DND_PREV_FILTER)
                .remove(KEY_DND_APPLIED_FILTER)
                .apply();
        updateDndUi();
        boolean networkOn = isNetworkAvailable();
        Toast.makeText(this,
                networkOn ? R.string.dnd_toast_off : R.string.dnd_toast_off_no_network,
                Toast.LENGTH_LONG).show();
    }

    private void updateDndUi() {
        try {
            if (dndCard == null || tvDndBadge == null || tvDndDesc == null) return;
            boolean active = isDndActive();
            dndCard.setBackgroundResource(active ? R.drawable.bg_card_active : R.drawable.bg_card);
            tvDndBadge.setText(active ? R.string.dnd_badge_on : R.string.dnd_badge_off);
            tvDndBadge.setBackgroundResource(active ? R.drawable.bg_badge_on : R.drawable.bg_badge_off);
            tvDndBadge.setTextColor(getColor(active ? R.color.on_accent : R.color.text_secondary));
            if (active) {
                boolean priorityOnly = prefs.getInt(KEY_DND_APPLIED_FILTER, 0)
                        == NotificationManager.INTERRUPTION_FILTER_PRIORITY;
                tvDndDesc.setText(priorityOnly ? R.string.dnd_desc_on_priority : R.string.dnd_desc_on);
                tvDndDesc.setTextColor(getColor(R.color.accent));
            } else {
                tvDndDesc.setText(R.string.dnd_desc_off);
                tvDndDesc.setTextColor(getColor(R.color.text_muted));
            }
            String title = getString(R.string.dnd_title);
            String badge = getString(active ? R.string.dnd_badge_on : R.string.dnd_badge_off);
            dndCard.setContentDescription(title + ", " + badge);
        } catch (Throwable ignored) {
        }
    }

    /** True when the device currently has a Wi-Fi, cellular, ethernet, or VPN network connected. */
    @SuppressWarnings("deprecation")
    private boolean isNetworkAvailable() {
        try {
            ConnectivityManager cm = (ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);
            if (cm == null) return false;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                Network net = cm.getActiveNetwork();
                if (net == null) return false;
                NetworkCapabilities caps = cm.getNetworkCapabilities(net);
                if (caps == null) return false;
                return caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
                        || caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)
                        || caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)
                        || caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN);
            }
            NetworkInfo info = cm.getActiveNetworkInfo();
            return info != null && info.isConnected();
        } catch (Throwable ignored) {
            return false;
        }
    }

    /** Android 10+ does not let apps toggle Wi-Fi/mobile data, so open the system internet panel. */
    private void openInternetPanel() {
        try {
            Intent panel;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                panel = new Intent(Settings.Panel.ACTION_INTERNET_CONNECTIVITY);
            } else {
                panel = new Intent(Settings.ACTION_WIRELESS_SETTINGS);
            }
            startActivity(panel);
        } catch (Throwable t) {
            try {
                startActivity(new Intent(Settings.ACTION_WIRELESS_SETTINGS));
            } catch (Throwable t2) {
                Toast.makeText(this, R.string.dnd_toast_settings_failed, Toast.LENGTH_SHORT).show();
            }
        }
    }

    // ---------------------------------------------------------------- finish alarm

    private void notifyFinished(boolean focusDone) {
        String msg = getString(focusDone ? R.string.toast_focus_done : R.string.toast_break_done);
        try {
            Toast.makeText(this, msg, Toast.LENGTH_LONG).show();
        } catch (Throwable ignored) {
        }
        playAlarm();
    }

    private void playAlarm() {
        try {
            Vibrator vibrator;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                VibratorManager vm = (VibratorManager) getSystemService(Context.VIBRATOR_MANAGER_SERVICE);
                vibrator = vm != null ? vm.getDefaultVibrator() : null;
            } else {
                vibrator = (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);
            }
            if (vibrator != null && vibrator.hasVibrator()) {
                long[] pattern = {0, 300, 150, 300, 150, 500};
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    vibrator.vibrate(VibrationEffect.createWaveform(pattern, -1));
                } else {
                    vibrator.vibrate(pattern, -1);
                }
            }
        } catch (Exception ignored) {
        }

        try {
            final ToneGenerator tone = new ToneGenerator(AudioManager.STREAM_ALARM, 100);
            tone.startTone(ToneGenerator.TONE_PROP_BEEP2, 500);
            handler.postDelayed(() -> {
                try {
                    tone.startTone(ToneGenerator.TONE_PROP_BEEP2, 500);
                } catch (Exception ignored) {
                }
            }, 700);
            handler.postDelayed(() -> {
                try {
                    tone.release();
                } catch (Exception ignored) {
                }
            }, 1800);
        } catch (Exception ignored) {
        }
    }

    // ---------------------------------------------------------------- AdMob

    /**
     * Ads are optional extras: the study timer must keep working even if the Mobile Ads
     * SDK, the network or the Play services are in a bad state, so every ad entry point is
     * wrapped in try/catch (Throwable) as well.
     */
    private void setupAds() {
        try {
            MobileAds.initialize(this, status -> {
                adsInitialized = true;
                try {
                    runOnUiThread(() -> {
                        try {
                            loadRewarded();
                        } catch (Throwable ignored) {
                        }
                    });
                } catch (Throwable ignored) {
                }
            });
        } catch (Throwable ignored) {
        }
        try {
            if (adFrame != null) {
                adFrame.post(() -> {
                    try {
                        loadBanner();
                    } catch (Throwable t) {
                        bannerFailed = true;
                        updateAdUi();
                    }
                });
            }
        } catch (Throwable ignored) {
        }
        updateAdUi();
    }

    /**
     * Creates the banner AdView in code and sets its size and unit id exactly once.
     * (The v0.1 crash came from inflating AdView from XML with ads:adSize / ads:adUnitId and
     * then calling setAdSize()/setAdUnitId() again: the SDK throws IllegalStateException
     * "The ad size can only be set once on AdView.") 
     */
    private void loadBanner() {
        if (adFrame == null || bannerRequested) return;
        bannerRequested = true;
        try {
            if (adView == null) {
                AdView view = new AdView(this);
                view.setAdUnitId(getString(R.string.admob_banner_unit_id));
                view.setAdSize(resolveBannerSize());
                view.setAdListener(new AdListener() {
                    @Override
                    public void onAdLoaded() {
                        bannerFailed = false;
                        updateAdUi();
                    }

                    @Override
                    public void onAdFailedToLoad(LoadAdError adError) {
                        bannerFailed = true;
                        updateAdUi();
                    }
                });
                adView = view;
                adFrame.addView(view);
            }
            adView.loadAd(new AdRequest.Builder().build());
        } catch (Throwable t) {
            bannerFailed = true;
            updateAdUi();
        }
    }

    private AdSize resolveBannerSize() {
        try {
            int widthPx = 0;
            if (adFrame != null) {
                widthPx = adFrame.getWidth() - adFrame.getPaddingLeft() - adFrame.getPaddingRight();
            }
            DisplayMetrics dm = getResources().getDisplayMetrics();
            if (widthPx <= 0) {
                widthPx = dm.widthPixels - dp(16);
            }
            int widthDp = Math.max(1, (int) (widthPx / dm.density));
            AdSize adaptive = AdSize.getCurrentOrientationAnchoredAdaptiveBannerAdSize(this, widthDp);
            if (adaptive != null && adaptive.getWidth() > 0) {
                return adaptive;
            }
        } catch (Throwable ignored) {
        }
        return AdSize.BANNER;
    }

    private void loadRewarded() {
        if (!adsInitialized || rewardedAd != null || rewardedLoading) return;
        rewardedLoading = true;
        try {
            RewardedAd.load(this,
                    getString(R.string.admob_rewarded_unit_id),
                    new AdRequest.Builder().build(),
                    new RewardedAdLoadCallback() {
                        @Override
                        public void onAdLoaded(RewardedAd ad) {
                            rewardedLoading = false;
                            rewardedAd = ad;
                            try {
                                rewardedAd.setFullScreenContentCallback(new FullScreenContentCallback() {
                                    @Override
                                    public void onAdDismissedFullScreenContent() {
                                        rewardedAd = null;
                                        safeLoadRewarded();
                                    }

                                    @Override
                                    public void onAdFailedToShowFullScreenContent(AdError adError) {
                                        rewardedAd = null;
                                        safeLoadRewarded();
                                    }
                                });
                            } catch (Throwable ignored) {
                            }
                        }

                        @Override
                        public void onAdFailedToLoad(LoadAdError loadAdError) {
                            rewardedLoading = false;
                        }
                    });
        } catch (Throwable t) {
            rewardedLoading = false;
        }
    }

    private void safeLoadRewarded() {
        try {
            loadRewarded();
        } catch (Throwable ignored) {
        }
    }

    private void onRewardClicked() {
        try {
            if (rewardedAd != null) {
                rewardedAd.show(this, rewardItem -> {
                    try {
                        grantBannerOff();
                    } catch (Throwable ignored) {
                    }
                });
            } else {
                Toast.makeText(this, R.string.toast_ad_loading, Toast.LENGTH_SHORT).show();
                safeLoadRewarded();
            }
        } catch (Throwable t) {
            Toast.makeText(this, R.string.toast_ad_unavailable, Toast.LENGTH_SHORT).show();
        }
    }

    private void grantBannerOff() {
        long until = System.currentTimeMillis() + 24L * 60L * 60L * 1000L;
        prefs.edit().putLong(KEY_BANNER_OFF_UNTIL, until).apply();
        Toast.makeText(this, R.string.toast_reward_granted, Toast.LENGTH_LONG).show();
        updateAdUi();
    }

    private void turnBannerOn() {
        prefs.edit().putLong(KEY_BANNER_OFF_UNTIL, 0L).apply();
        Toast.makeText(this, R.string.toast_banner_on, Toast.LENGTH_SHORT).show();
        updateAdUi();
    }

    private void updateAdUi() {
        try {
            if (prefs == null || adContainer == null) return;
            long until = prefs.getLong(KEY_BANNER_OFF_UNTIL, 0L);
            long now = System.currentTimeMillis();
            boolean off = now < until;
            adContainer.setVisibility((off || bannerFailed) ? View.GONE : View.VISIBLE);
            btnRewarded.setVisibility(off ? View.GONE : View.VISIBLE);
            tvBannerOffInfo.setVisibility(off ? View.VISIBLE : View.GONE);
            if (off) {
                long mins = Math.max(1L, (until - now) / 60000L);
                String left = formatTotal(mins * 60L);
                tvBannerOffInfo.setText(getString(R.string.banner_off_info, left));
            }
        } catch (Throwable ignored) {
        }
    }

    // ---------------------------------------------------------------- crash trace

    /** Normal screens stay clean: the crash link only appears if a previous run crashed. */
    private void setupCrashNotice() {
        try {
            if (tvCrashNotice == null || !CrashLog.has(this)) return;
            tvCrashNotice.setVisibility(View.VISIBLE);
            tvCrashNotice.setOnClickListener(v -> showCrashDialog());
        } catch (Throwable ignored) {
        }
    }

    private void showCrashDialog() {
        try {
            final String log = CrashLog.read(this);
            new AlertDialog.Builder(this)
                    .setTitle(R.string.crash_dialog_title)
                    .setMessage(log)
                    .setPositiveButton(R.string.crash_copy, (dialog, which) -> {
                        try {
                            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                            if (cm != null) {
                                cm.setPrimaryClip(ClipData.newPlainText("study-timer crash", log));
                                Toast.makeText(this, R.string.toast_crash_copied, Toast.LENGTH_SHORT).show();
                            }
                        } catch (Throwable ignored) {
                        }
                    })
                    .setNeutralButton(R.string.crash_clear, (dialog, which) -> {
                        try {
                            CrashLog.clear(this);
                            if (tvCrashNotice != null) tvCrashNotice.setVisibility(View.GONE);
                        } catch (Throwable ignored) {
                        }
                    })
                    .setNegativeButton(R.string.crash_close, null)
                    .show();
        } catch (Throwable ignored) {
        }
    }

    private int dp(int value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }
}
