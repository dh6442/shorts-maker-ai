package com.dh6442.studytimer;

import android.app.Application;

/** Installs the local crash-trace handler as early as possible (before any Activity runs). */
public class StudyTimerApp extends Application {

    @Override
    public void onCreate() {
        super.onCreate();
        CrashLog.install(this);
    }
}
