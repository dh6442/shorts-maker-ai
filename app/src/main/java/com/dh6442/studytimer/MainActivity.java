package com.dh6442.studytimer;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.media.AudioManager;
import android.media.ToneGenerator;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.util.DisplayMetrics;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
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
import java.util.Date;
import java.util.Locale;

public class MainActivity extends Activity {

    private static final int MODE_POMODORO = 0;
    private static final int MODE_STOPWATCH = 1;
    private static final int[] PRESETS = {25, 50, 90};
    private static final int BREAK_SECONDS = 5 * 60;

    private static final String PREFS = "study_timer";
    private static final String KEY_MODE = "mode";
    private static final String KEY_PRESET = "preset_index";
    private static final String KEY_KEEP_ON = "keep_screen_on";
    private static final String KEY_STAT_DATE = "stat_date";
    private static final String KEY_STAT_SECONDS = "stat_seconds";
    private static final String KEY_STAT_SESSIONS = "stat_sessions";
    private static final String KEY_BANNER_OFF_UNTIL = "banner_off_until";

    private SharedPreferences prefs;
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
        bindViews();
        try {
            applyInsets();
        } catch (Throwable ignored) {
        }
        ensureToday();

        mode = prefs.getInt(KEY_MODE, MODE_POMODORO);
        if (mode != MODE_POMODORO && mode != MODE_STOPWATCH) mode = MODE_POMODORO;
        presetIndex = Math.max(0, Math.min(PRESETS.length - 1, prefs.getInt(KEY_PRESET, 0)));
        phaseBreak = false;
        pomoRemainingMs = presetSeconds() * 1000L;

        switchKeepOn.setChecked(prefs.getBoolean(KEY_KEEP_ON, true));
        setupListeners();
        updateUi();
        setupCrashNotice();
        setupAds();
    }

    @Override
    protected void onResume() {
        super.onResume();
        ensureToday();
        updateUi();
        updateKeepScreenOn();
        scheduleTick();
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

    // ---------------------------------------------------------------- today stats

    private String todayKey() {
        return new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
    }

    private void ensureToday() {
        String today = todayKey();
        if (!today.equals(prefs.getString(KEY_STAT_DATE, ""))) {
            prefs.edit()
                    .putString(KEY_STAT_DATE, today)
                    .putInt(KEY_STAT_SECONDS, 0)
                    .putInt(KEY_STAT_SESSIONS, 0)
                    .apply();
        }
    }

    private void addStudySeconds(int seconds) {
        if (seconds <= 0) return;
        ensureToday();
        int current = prefs.getInt(KEY_STAT_SECONDS, 0);
        prefs.edit().putInt(KEY_STAT_SECONDS, current + seconds).apply();
    }

    private void addSession() {
        ensureToday();
        int current = prefs.getInt(KEY_STAT_SESSIONS, 0);
        prefs.edit().putInt(KEY_STAT_SESSIONS, current + 1).apply();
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
                    ? "휴식 시간 · 5분"
                    : "집중 시간 · " + PRESETS[presetIndex] + "분");
            tvPhase.setTextColor(getColor(phaseBreak ? R.color.accent_break : R.color.accent));
            btnSkipBreak.setVisibility(phaseBreak ? View.VISIBLE : View.GONE);
        } else {
            long elapsed = swAccumMs + (swRunning ? SystemClock.elapsedRealtime() - swChunkStart : 0L);
            renderStopwatch(elapsed);
            tvPhase.setText("자유 스톱워치 · 순공시간 측정");
            tvPhase.setTextColor(getColor(R.color.accent_stopwatch));
            btnSkipBreak.setVisibility(View.GONE);
        }

        boolean running = isRunning();
        btnStart.setEnabled(!running);
        btnStart.setAlpha(running ? 0.4f : 1f);
        btnPause.setEnabled(running);
        btnPause.setAlpha(running ? 1f : 0.4f);

        ensureToday();
        tvTodayTotal.setText(formatTotal(prefs.getInt(KEY_STAT_SECONDS, 0)));
        tvTodaySessions.setText(prefs.getInt(KEY_STAT_SESSIONS, 0) + "회");

        updateAdUi();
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
            state = phaseBreak ? "휴식 중" : "집중 중";
        } else if (remainingMs >= totalMs) {
            state = phaseBreak ? "휴식 준비" : "집중 준비";
        } else {
            state = "일시정지";
        }
        ring.setStateText(state);
    }

    private void renderStopwatch(long elapsedMs) {
        ring.setAccentColor(getColor(R.color.accent_stopwatch));
        ring.setProgress((elapsedMs % 3600000L) / 3600000f);
        ring.setTimeText(formatStopwatch(elapsedMs));
        String state;
        if (swRunning) {
            state = "측정 중";
        } else if (elapsedMs > 0) {
            state = "일시정지";
        } else {
            state = "측정 준비";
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

    private String formatTotal(int seconds) {
        int totalMin = Math.max(0, seconds) / 60;
        if (totalMin < 60) {
            return totalMin + "분";
        }
        int h = totalMin / 60;
        int m = totalMin % 60;
        if (m == 0) {
            return h + "시간";
        }
        return h + "시간 " + m + "분";
    }

    // ---------------------------------------------------------------- finish alarm

    private void notifyFinished(boolean focusDone) {
        String msg = focusDone
                ? "집중 완료! 5분 휴식하세요 🎉"
                : "휴식 끝! 다시 집중해 볼까요?";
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
                Toast.makeText(this, "광고를 불러오는 중이에요. 잠시 후 다시 눌러 주세요.", Toast.LENGTH_SHORT).show();
                safeLoadRewarded();
            }
        } catch (Throwable t) {
            Toast.makeText(this, "광고를 표시할 수 없어요. 잠시 후 다시 눌러 주세요.", Toast.LENGTH_SHORT).show();
        }
    }

    private void grantBannerOff() {
        long until = System.currentTimeMillis() + 24L * 60L * 60L * 1000L;
        prefs.edit().putLong(KEY_BANNER_OFF_UNTIL, until).apply();
        Toast.makeText(this, "보상 획득! 24시간 동안 배너 광고가 꺼집니다.", Toast.LENGTH_LONG).show();
        updateAdUi();
    }

    private void turnBannerOn() {
        prefs.edit().putLong(KEY_BANNER_OFF_UNTIL, 0L).apply();
        Toast.makeText(this, "배너 광고를 다시 켰어요.", Toast.LENGTH_SHORT).show();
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
                long h = mins / 60L;
                long m = mins % 60L;
                String left = (h > 0 ? h + "시간 " : "") + m + "분";
                tvBannerOffInfo.setText("배너 광고 꺼짐 · 남은 시간 " + left + "\n눌러서 배너 다시 켜기");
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
                                Toast.makeText(this, "오류 기록을 클립보드에 복사했어요.", Toast.LENGTH_SHORT).show();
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
