package com.dh6442.studytimer;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.util.AttributeSet;
import android.view.View;

/**
 * 리포트용 막대그래프 (v0.3).
 *
 * 요일별(월~일) 또는 주차별(1주~6주) 순공시간을 깔끔한 막대로 그립니다.
 * - 트랙: 어두운 라운드 막대
 * - 값: 위에서부터 채워지는 라운드 막대 (강조 대상은 앰버색)
 * - 막대 위: 간략 시간 텍스트 ("25분", "1.5시간")
 * - 막대 아래: 구분 라벨 ("월".."일", "1주".."6주")
 * 모든 그리기 동작은 예외 보호(try/catch)되어 있습니다.
 */
public class BarChartView extends View {

    private static final int COLOR_TRACK = 0xFF1B2431;
    private static final int COLOR_BAR = 0xFF4ADE80;
    private static final int COLOR_HIGHLIGHT = 0xFFFBBF24;
    private static final int COLOR_VALUE = 0xFFEAF0F7;
    private static final int COLOR_LABEL = 0xFF8A97AA;
    private static final int COLOR_EMPTY = 0xFF5E6B7D;
    private static final int COLOR_BASE_LINE = 0xFF232B38;

    private final Paint trackPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint barPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint valuePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint labelPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint emptyPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint baseLinePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF rect = new RectF();

    private final float density;
    private final float valueTextSize;
    private final float labelTextSize;
    private final float emptyTextSize;

    private String[] labels = new String[0];
    private long[] values = new long[0];
    private int highlightIndex = -1;

    public BarChartView(Context context) {
        this(context, null);
    }

    public BarChartView(Context context, AttributeSet attrs) {
        this(context, attrs, 0);
    }

    public BarChartView(Context context, AttributeSet attrs, int defStyleAttr) {
        super(context, attrs, defStyleAttr);
        density = getResources().getDisplayMetrics().density;

        trackPaint.setStyle(Paint.Style.FILL);
        trackPaint.setColor(COLOR_TRACK);

        barPaint.setStyle(Paint.Style.FILL);
        barPaint.setColor(COLOR_BAR);

        valueTextSize = 9.5f * density;
        valuePaint.setTextAlign(Paint.Align.CENTER);
        valuePaint.setTextSize(valueTextSize);
        valuePaint.setColor(COLOR_VALUE);
        valuePaint.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.BOLD));

        labelTextSize = 11f * density;
        labelPaint.setTextAlign(Paint.Align.CENTER);
        labelPaint.setTextSize(labelTextSize);
        labelPaint.setColor(COLOR_LABEL);

        emptyTextSize = 13f * density;
        emptyPaint.setTextAlign(Paint.Align.CENTER);
        emptyPaint.setTextSize(emptyTextSize);
        emptyPaint.setColor(COLOR_EMPTY);

        baseLinePaint.setStyle(Paint.Style.FILL);
        baseLinePaint.setColor(COLOR_BASE_LINE);
    }

    /**
     * @param labels        막대 아래 라벨 (null/빈 배열이면 빈 상태 표시)
     * @param values        막대 값 (초)
     * @param highlightIndex 강조할 막대 인덱스 (없으면 -1)
     */
    public void setData(String[] labels, long[] values, int highlightIndex) {
        try {
            this.labels = labels != null ? labels.clone() : new String[0];
            this.values = values != null ? values.clone() : new long[0];
            this.highlightIndex = highlightIndex;
            invalidate();
        } catch (Throwable ignored) {
        }
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        int widthMode = MeasureSpec.getMode(widthMeasureSpec);
        int widthSize = MeasureSpec.getSize(widthMeasureSpec);
        int heightMode = MeasureSpec.getMode(heightMeasureSpec);
        int heightSize = MeasureSpec.getSize(heightMeasureSpec);

        int desiredHeight = (int) (190f * density);
        int width = widthMode == MeasureSpec.UNSPECIFIED ? (int) (300f * density) : widthSize;
        int height;
        if (heightMode == MeasureSpec.EXACTLY) {
            height = heightSize;
        } else if (heightMode == MeasureSpec.AT_MOST) {
            height = Math.min(desiredHeight, heightSize);
        } else {
            height = desiredHeight;
        }
        setMeasuredDimension(Math.max(0, width), Math.max(0, height));
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        try {
            int w = getWidth();
            int h = getHeight();
            if (w <= 0 || h <= 0) return;

            int n = Math.min(labels != null ? labels.length : 0,
                    values != null ? values.length : 0);
            if (n <= 0) {
                canvas.drawText(getContext().getString(R.string.chart_empty_no_data),
                        w / 2f, h / 2f + emptyTextSize * 0.35f, emptyPaint);
                return;
            }

            float padLeft = 2f * density;
            float padRight = 2f * density;
            float padTop = 24f * density;
            float padBottom = 26f * density;
            float chartHeight = h - padTop - padBottom;
            if (chartHeight <= 0f) return;
            float baseline = h - padBottom;

            long max = 0L;
            for (int i = 0; i < n; i++) {
                if (values[i] > max) max = values[i];
            }
            if (max <= 0L) {
                canvas.drawText(getContext().getString(R.string.chart_empty_no_records),
                        w / 2f, h / 2f + emptyTextSize * 0.35f, emptyPaint);
                return;
            }

            float contentWidth = Math.max(1f, w - padLeft - padRight);
            float slot = contentWidth / n;
            float barWidth = Math.min(slot * 0.56f, 28f * density);
            if (barWidth < 4f * density) barWidth = Math.max(2f * density, slot * 0.56f);
            float radius = Math.min(barWidth / 2f, 6f * density);

            // 가로 기준선
            rect.set(padLeft, baseline, w - padRight, baseline + Math.max(1f, density));
            canvas.drawRect(rect, baseLinePaint);

            for (int i = 0; i < n; i++) {
                float cx = padLeft + slot * (i + 0.5f);
                boolean highlight = i == highlightIndex;
                long value = Math.max(0L, values[i]);
                String label = labels[i] != null ? labels[i] : "";

                float left = cx - barWidth / 2f;
                float right = cx + barWidth / 2f;

                // 트랙 (배경 기둥)
                rect.set(left, padTop, right, baseline);
                canvas.drawRoundRect(rect, radius, radius, trackPaint);

                if (value > 0L) {
                    float barHeight = chartHeight * (float) value / (float) max;
                    if (barHeight < 2f * density) barHeight = 2f * density;
                    if (barHeight > chartHeight) barHeight = chartHeight;
                    float top = baseline - barHeight;

                    barPaint.setColor(highlight ? COLOR_HIGHLIGHT : COLOR_BAR);
                    rect.set(left, top, right, baseline);
                    canvas.drawRoundRect(rect, radius, radius, barPaint);

                    // 막대 위 값 텍스트 (슬롯 폭보다 길면 글자 크기를 줄여 맞춤)
                    String valueText = formatCompact(value);
                    valuePaint.setTextSize(valueTextSize);
                    float textWidth = valuePaint.measureText(valueText);
                    float maxWidth = slot - 2f * density;
                    if (maxWidth > 0f && textWidth > maxWidth) {
                        valuePaint.setTextSize(valueTextSize * maxWidth / textWidth);
                    }
                    valuePaint.setColor(highlight ? COLOR_HIGHLIGHT : COLOR_VALUE);
                    float textY = top - 5f * density;
                    if (textY < valuePaint.getTextSize() + 2f * density) {
                        textY = valuePaint.getTextSize() + 2f * density;
                    }
                    canvas.drawText(valueText, cx, textY, valuePaint);
                }

                // 아래 라벨
                labelPaint.setColor(highlight ? COLOR_BAR : COLOR_LABEL);
                labelPaint.setFakeBoldText(highlight);
                canvas.drawText(label, cx, h - 7f * density, labelPaint);
            }
        } catch (Throwable ignored) {
        }
    }

    /** 막대 위에 들어가는 짧은 시간 표기: "25 min", "1 h", "1.5 h" (한국어: "25분", "1시간", "1.5시간"). */
    String formatCompact(long seconds) {
        try {
            Context c = getContext();
            long mins = Math.max(0L, seconds) / 60L;
            if (mins <= 0L) return c.getString(R.string.unit_min, 1);
            if (mins < 60L) return c.getString(R.string.unit_min, (int) mins);
            long h = mins / 60L;
            long m = mins % 60L;
            if (m == 0L) return c.getString(R.string.unit_hour, (int) h);
            return c.getString(R.string.unit_hour_decimal, seconds / 3600.0);
        } catch (Throwable t) {
            return "";
        }
    }
}
