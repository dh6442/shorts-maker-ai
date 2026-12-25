package com.dh6442.studytimer;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.util.AttributeSet;
import android.view.View;

/** Large circular timer: track ring, progress arc, and centered time/state text. */
public class ProgressRingView extends View {

    private static final int TRACK_COLOR = 0xFF1B2431;
    private static final int TIME_COLOR = 0xFFEAF0F7;
    private static final int STATE_COLOR = 0xFF8A97AA;

    private final Paint trackPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint progressPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint timePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint statePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF arcRect = new RectF();

    private final float density;
    private float progress = 0f;
    private String timeText = "25:00";
    private String stateText = "";

    public ProgressRingView(Context context) {
        this(context, null);
    }

    public ProgressRingView(Context context, AttributeSet attrs) {
        this(context, attrs, 0);
    }

    public ProgressRingView(Context context, AttributeSet attrs, int defStyleAttr) {
        super(context, attrs, defStyleAttr);
        density = getResources().getDisplayMetrics().density;
        try {
            stateText = getContext().getString(R.string.state_ready);
        } catch (Throwable ignored) {
            stateText = "";
        }

        trackPaint.setStyle(Paint.Style.STROKE);
        trackPaint.setStrokeWidth(16f * density);
        trackPaint.setColor(TRACK_COLOR);

        progressPaint.setStyle(Paint.Style.STROKE);
        progressPaint.setStrokeWidth(16f * density);
        progressPaint.setStrokeCap(Paint.Cap.ROUND);
        progressPaint.setColor(0xFF4ADE80);

        timePaint.setColor(TIME_COLOR);
        timePaint.setTextAlign(Paint.Align.CENTER);
        timePaint.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.BOLD));
        timePaint.setFakeBoldText(true);

        statePaint.setColor(STATE_COLOR);
        statePaint.setTextAlign(Paint.Align.CENTER);
        statePaint.setTextSize(13f * density);
        statePaint.setLetterSpacing(0.04f);
    }

    public void setProgress(float p) {
        float clamped = Math.max(0f, Math.min(1f, p));
        if (clamped != progress) {
            progress = clamped;
            invalidate();
        }
    }

    public void setTimeText(String text) {
        if (text != null && !text.equals(timeText)) {
            timeText = text;
            invalidate();
        }
    }

    public void setStateText(String text) {
        if (text != null && !text.equals(stateText)) {
            stateText = text;
            invalidate();
        }
    }

    public void setAccentColor(int color) {
        if (progressPaint.getColor() != color) {
            progressPaint.setColor(color);
            invalidate();
        }
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        int widthMode = MeasureSpec.getMode(widthMeasureSpec);
        int widthSize = MeasureSpec.getSize(widthMeasureSpec);
        int maxSize = (int) (300f * density);
        int size = Math.min(widthSize, maxSize);
        if (size <= 0) {
            size = (int) (240f * density);
        }
        if (widthMode == MeasureSpec.EXACTLY) {
            setMeasuredDimension(widthSize, size);
        } else {
            setMeasuredDimension(size, size);
        }
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        float w = getWidth();
        float h = getHeight();
        if (w <= 0 || h <= 0) return;

        float cx = w / 2f;
        float cy = h / 2f;
        float stroke = 16f * density;
        float radius = Math.min(w, h) / 2f - stroke / 2f - 6f * density;
        if (radius <= 0) return;

        arcRect.set(cx - radius, cy - radius, cx + radius, cy + radius);
        canvas.drawCircle(cx, cy, radius, trackPaint);

        float sweep = 360f * progress;
        if (sweep > 0.6f) {
            canvas.drawArc(arcRect, -90f, sweep, false, progressPaint);
        }

        // Big centered time text, auto-shrunk to fit inside the ring.
        float ts = radius * 0.62f;
        timePaint.setTextSize(ts);
        float tw = timePaint.measureText(timeText);
        float maxTextWidth = radius * 1.55f;
        if (tw > maxTextWidth && tw > 0f) {
            ts = ts * maxTextWidth / tw;
            timePaint.setTextSize(ts);
        }
        canvas.drawText(timeText, cx, cy + ts * 0.30f, timePaint);
        canvas.drawText(stateText, cx, cy + ts * 0.30f + 32f * density, statePaint);
    }
}
