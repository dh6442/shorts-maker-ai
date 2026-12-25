package com.dh6442.studytimer;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.view.View;
import android.widget.RemoteViews;

import java.util.Calendar;

/**
 * 다크 테마 홈 화면 위젯 (v0.4).
 *
 * 오늘 순공시간과 D-Day(설정된 경우)를 보여 주고, 탭하면 앱을 엽니다.
 * 타이머가 기록을 갱신할 때마다 MainActivity가 {@link #updateAllWidgets(Context)}를 호출해
 * 즉시 갱신합니다. 모든 동작은 try/catch로 보호되어 위젯 오류가 앱을 방해하지 않습니다.
 */
public class StudyWidgetProvider extends AppWidgetProvider {

    @Override
    public void onUpdate(Context context, AppWidgetManager appWidgetManager, int[] appWidgetIds) {
        try {
            if (context == null || appWidgetManager == null) return;
            int[] ids = appWidgetIds;
            if (ids == null || ids.length == 0) {
                ids = appWidgetManager.getAppWidgetIds(
                        new ComponentName(context.getApplicationContext(), StudyWidgetProvider.class));
            }
            if (ids == null || ids.length == 0) return;
            RemoteViews views = buildViews(context.getApplicationContext());
            for (int id : ids) {
                try {
                    appWidgetManager.updateAppWidget(id, views);
                } catch (Throwable ignored) {
                }
            }
        } catch (Throwable ignored) {
        }
    }

    @Override
    public void onEnabled(Context context) {
        super.onEnabled(context);
        try {
            updateAllWidgets(context);
        } catch (Throwable ignored) {
        }
    }

    /** 설치된 모든 홈 화면 위젯 인스턴스를 즉시 갱신합니다. */
    static void updateAllWidgets(Context context) {
        try {
            if (context == null) return;
            Context app = context.getApplicationContext();
            AppWidgetManager manager = AppWidgetManager.getInstance(app);
            if (manager == null) return;
            ComponentName name = new ComponentName(app, StudyWidgetProvider.class);
            int[] ids = manager.getAppWidgetIds(name);
            if (ids == null || ids.length == 0) return;
            RemoteViews views = buildViews(app);
            for (int id : ids) {
                try {
                    manager.updateAppWidget(id, views);
                } catch (Throwable ignored) {
                }
            }
        } catch (Throwable ignored) {
        }
    }

    private static RemoteViews buildViews(Context context) {
        RemoteViews views = new RemoteViews(context.getPackageName(), R.layout.widget_study);
        try {
            StudyHistoryStore history = new StudyHistoryStore(context);
            String today = StudyFormat.dateKey(Calendar.getInstance());
            views.setTextViewText(R.id.widgetTodayValue,
                    StudyFormat.formatTotal(context, history.getSeconds(today)));
        } catch (Throwable ignored) {
        }
        try {
            String dday = StudyFormat.ddayBadgeText(context);
            if (dday == null || dday.isEmpty()) {
                views.setViewVisibility(R.id.widgetDday, View.GONE);
            } else {
                views.setViewVisibility(R.id.widgetDday, View.VISIBLE);
                views.setTextViewText(R.id.widgetDday, dday);
            }
        } catch (Throwable ignored) {
        }
        try {
            Intent launch = new Intent(context, MainActivity.class);
            launch.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            int flags = PendingIntent.FLAG_UPDATE_CURRENT;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                flags |= PendingIntent.FLAG_IMMUTABLE;
            }
            PendingIntent pi = PendingIntent.getActivity(context, 0, launch, flags);
            views.setOnClickPendingIntent(R.id.widgetRoot, pi);
        } catch (Throwable ignored) {
        }
        return views;
    }
}
