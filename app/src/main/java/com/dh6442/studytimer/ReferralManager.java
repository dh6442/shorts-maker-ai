package com.dh6442.studytimer;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Study Timer v0.5 — referral ("invite friends, 72h ad-free for both").
 *
 * Flow
 *  1. Every device gets an anonymous id: sha256(ANDROID_ID) (or a random install UUID
 *     when ANDROID_ID is unavailable). No names, emails or advertising ids leave the phone.
 *  2. POST issue   -> my 7-character referral code (idempotent per device)
 *  3. POST claim   -> a new device enters a friend's code (one claim per device, no self-referral)
 *  4. POST complete-> sent when the claiming device finishes its first focus session
 *                     (pomodoro focus complete, or stopwatch >= 1 minute); the server then
 *                     adds 72h of banner-free time to BOTH users.
 *  5. GET  status  -> polled on app resume so the referrer picks up the reward when a
 *                     friend completes their first session.
 *
 * The server URL comes from gradle.properties -> referralServerUrl -> @string/referral_server_url.
 * When it is empty the app runs in "server not connected" demo mode: the whole flow still
 * works locally on the device so it can be tested before a backend is attached.
 */
final class ReferralManager {

    interface Listener {
        /** banner_off_until was extended by a referral reward (server or demo). */
        void onReferralRewardApplied(long untilMs, boolean fromOwnClaim);

        /** codes / counts / claim status changed and are worth re-rendering. */
        void onReferralStateChanged();
    }

    interface ClaimCallback {
        void onSuccess();

        void onError(String errorCode);
    }

    static final String KEY_BANNER_OFF_UNTIL = "banner_off_until";
    private static final String KEY_DEVICE_ID = "referral_device_id";
    private static final String KEY_MY_CODE = "referral_my_code";
    private static final String KEY_CLAIMED_CODE = "referral_claimed_code";
    private static final String KEY_CLAIM_STATUS = "referral_claim_status";
    private static final String KEY_INVITED_COUNT = "referral_invited_count";
    private static final String KEY_REWARDED_COUNT = "referral_rewarded_count";
    private static final String KEY_SERVER_UNTIL = "referral_server_banner_off_until";
    private static final String KEY_CLAIM_SESSION_DONE = "referral_claim_session_done";
    private static final String KEY_LAST_SYNC_AT = "referral_last_sync_at";

    static final String CLAIM_NONE = "none";
    static final String CLAIM_PENDING = "pending";
    static final String CLAIM_COMPLETED = "completed";

    private static final long REWARD_MS = 72L * 60L * 60L * 1000L;
    private static final long SYNC_THROTTLE_MS = 15_000L;
    private static final String CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    private static final int CODE_LEN = 7;

    private final Context ctx;
    private final SharedPreferences prefs;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private volatile Listener listener;

    ReferralManager(Context context) {
        this.ctx = context.getApplicationContext();
        this.prefs = ctx.getSharedPreferences(MainActivity.PREFS, Context.MODE_PRIVATE);
    }

    void setListener(Listener l) {
        this.listener = l;
    }

    // ---------------------------------------------------------------- config & local state

    /** Server base URL from gradle.properties, or "" when not connected (demo mode). */
    String serverUrl() {
        String url = "";
        try {
            url = ctx.getString(R.string.referral_server_url);
        } catch (Throwable ignored) {
        }
        if (url == null) return "";
        url = url.trim();
        if (!url.startsWith("http://") && !url.startsWith("https://")) return "";
        return url;
    }

    boolean isServerConfigured() {
        return !serverUrl().isEmpty();
    }

    String deviceId() {
        String stored = prefs.getString(KEY_DEVICE_ID, "");
        if (stored != null && !stored.isEmpty()) return stored;
        String raw = null;
        try {
            raw = Settings.Secure.getString(ctx.getContentResolver(), Settings.Secure.ANDROID_ID);
        } catch (Throwable ignored) {
        }
        if (raw == null || raw.trim().isEmpty()) {
            raw = "install:" + UUID.randomUUID().toString();
        }
        String hashed = sha256Hex("study-timer-referral:" + raw.trim());
        hashed = hashed.substring(0, 32).toLowerCase(Locale.US);
        prefs.edit().putString(KEY_DEVICE_ID, hashed).apply();
        return hashed;
    }

    /** My code: server-issued when connected, otherwise a deterministic local demo code. */
    String myCode() {
        String code = prefs.getString(KEY_MY_CODE, "");
        if (code != null && !code.isEmpty()) return code;
        if (isServerConfigured()) return "";
        String h = sha256Hex("study-timer-demo-code:" + deviceId());
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < CODE_LEN; i++) {
            int v = Integer.parseInt(h.substring(i * 2, i * 2 + 2), 16);
            sb.append(CODE_ALPHABET.charAt(v % CODE_ALPHABET.length()));
        }
        String demo = sb.toString();
        prefs.edit().putString(KEY_MY_CODE, demo).apply();
        return demo;
    }

    String claimedCode() {
        return prefs.getString(KEY_CLAIMED_CODE, "");
    }

    String claimStatus() {
        String s = prefs.getString(KEY_CLAIM_STATUS, CLAIM_NONE);
        if (CLAIM_PENDING.equals(s) || CLAIM_COMPLETED.equals(s)) return s;
        return CLAIM_NONE;
    }

    int invitedCount() {
        return prefs.getInt(KEY_INVITED_COUNT, 0);
    }

    int rewardedCount() {
        return prefs.getInt(KEY_REWARDED_COUNT, 0);
    }

    // ---------------------------------------------------------------- actions

    /** Polls the server (or issues my code if missing). Throttled unless force=true. */
    void sync(final boolean force) {
        try {
            if (!isServerConfigured()) {
                notifyStateChanged();
                return;
            }
            long now = System.currentTimeMillis();
            if (!force && now - prefs.getLong(KEY_LAST_SYNC_AT, 0L) < SYNC_THROTTLE_MS) return;
            prefs.edit().putLong(KEY_LAST_SYNC_AT, now).apply();

            io.execute(new Runnable() {
                @Override
                public void run() {
                    try {
                        boolean hasCode = !prefs.getString(KEY_MY_CODE, "").isEmpty();
                        JSONObject resp;
                        if (!hasCode) {
                            JSONObject body = new JSONObject();
                            body.put("deviceId", deviceId());
                            resp = httpJson("POST", "issue", body, null);
                        } else {
                            resp = httpJson("GET", "status", null, "deviceId=" + enc(deviceId()));
                        }
                        if (resp == null || !resp.optBoolean("ok", false)) return;
                        boolean wasPending = CLAIM_PENDING.equals(claimStatus());
                        applyStatePayload(resp, wasPending);
                        if (CLAIM_PENDING.equals(claimStatus())
                                && prefs.getBoolean(KEY_CLAIM_SESSION_DONE, false)) {
                            sendComplete();
                        }
                        notifyStateChanged();
                    } catch (Throwable ignored) {
                    }
                }
            });
        } catch (Throwable ignored) {
        }
    }

    /** Enters a friend's referral code (one per device, never my own code). */
    void claim(final String rawCode, final ClaimCallback cb) {
        final String code = normalizeCode(rawCode);
        if (code.length() < 6 || code.length() > 8) {
            main.post(() -> cb.onError("invalid_code"));
            return;
        }
        if (!claimedCode().isEmpty()) {
            main.post(() -> cb.onError("already_claimed"));
            return;
        }
        final String mine = myCode();
        if (!mine.isEmpty() && mine.equals(code)) {
            main.post(() -> cb.onError("self_referral"));
            return;
        }

        if (!isServerConfigured()) {
            // Local demo: accept the code and treat the next focus session as completion.
            prefs.edit()
                    .putString(KEY_CLAIMED_CODE, code)
                    .putString(KEY_CLAIM_STATUS, CLAIM_PENDING)
                    .putBoolean(KEY_CLAIM_SESSION_DONE, false)
                    .apply();
            notifyStateChanged();
            main.post(cb::onSuccess);
            return;
        }

        io.execute(new Runnable() {
            @Override
            public void run() {
                String error = "network";
                try {
                    JSONObject body = new JSONObject();
                    body.put("deviceId", deviceId());
                    body.put("code", code);
                    JSONObject resp = httpJson("POST", "claim", body, null);
                    if (resp != null && resp.optBoolean("ok", false)) {
                        applyStatePayload(resp, false);
                        prefs.edit()
                                .putString(KEY_CLAIMED_CODE, resp.optString("claimedCode", code))
                                .putString(KEY_CLAIM_STATUS, CLAIM_PENDING)
                                .putBoolean(KEY_CLAIM_SESSION_DONE, false)
                                .apply();
                        notifyStateChanged();
                        main.post(cb::onSuccess);
                        return;
                    }
                    error = resp != null ? resp.optString("error", "unknown") : "network";
                } catch (Throwable t) {
                    error = "network";
                }
                final String err = error;
                main.post(() -> cb.onError(err));
            }
        });
    }

    /**
     * Call whenever a qualifying focus session completes (pomodoro focus finished, or
     * stopwatch measured at least 1 minute). Only meaningful while a claim is pending.
     */
    void onFocusSessionCompleted() {
        try {
            if (!CLAIM_PENDING.equals(claimStatus())) return;
            prefs.edit().putBoolean(KEY_CLAIM_SESSION_DONE, true).apply();
            if (!isServerConfigured()) {
                grantDemoReward();
                return;
            }
            io.execute(new Runnable() {
                @Override
                public void run() {
                    try {
                        sendComplete();
                    } catch (Throwable ignored) {
                    }
                    notifyStateChanged();
                }
            });
        } catch (Throwable ignored) {
        }
    }

    // ---------------------------------------------------------------- internals

    private void sendComplete() {
        JSONObject resp;
        try {
            JSONObject body = new JSONObject();
            body.put("deviceId", deviceId());
            resp = httpJson("POST", "complete", body, null);
        } catch (Throwable t) {
            return;
        }
        if (resp == null || !resp.optBoolean("ok", false)) return;
        boolean rewarded = resp.optBoolean("rewarded", false);
        boolean already = resp.optBoolean("alreadyCompleted", false);
        long until = resp.optLong("bannerOffUntil", 0L);
        if (rewarded || "completed".equals(resp.optString("claimStatus", ""))) {
            prefs.edit()
                    .putString(KEY_CLAIM_STATUS, CLAIM_COMPLETED)
                    .putBoolean(KEY_CLAIM_SESSION_DONE, false)
                    .apply();
            // Apply the new banner-free time first so the payload pass below is a no-op
            // and the reward toast is attributed to the claimer's own completion.
            boolean fresh = applyServerUntil(until);
            applyStatePayload(resp, true);
            if (fresh && !already) notifyRewardApplied(until, true);
        }
    }

    private void grantDemoReward() {
        long now = System.currentTimeMillis();
        long until = Math.max(now, prefs.getLong(KEY_BANNER_OFF_UNTIL, 0L)) + REWARD_MS;
        prefs.edit()
                .putLong(KEY_BANNER_OFF_UNTIL, until)
                .putString(KEY_CLAIM_STATUS, CLAIM_COMPLETED)
                .putBoolean(KEY_CLAIM_SESSION_DONE, false)
                .apply();
        notifyRewardApplied(until, true);
        notifyStateChanged();
    }

    private void applyStatePayload(JSONObject resp, boolean ownClaimHint) {
        try {
            SharedPreferences.Editor ed = prefs.edit();
            String code = resp.optString("code", "");
            if (code != null && !code.isEmpty() && !"null".equals(code)) {
                ed.putString(KEY_MY_CODE, code);
            }
            if (resp.has("invitedCount")) ed.putInt(KEY_INVITED_COUNT, resp.optInt("invitedCount", 0));
            if (resp.has("rewardedCount")) ed.putInt(KEY_REWARDED_COUNT, resp.optInt("rewardedCount", 0));
            if (resp.has("claimStatus")) {
                String cs = resp.optString("claimStatus", CLAIM_NONE);
                if (!CLAIM_PENDING.equals(cs) && !CLAIM_COMPLETED.equals(cs)) cs = CLAIM_NONE;
                ed.putString(KEY_CLAIM_STATUS, cs);
            }
            if (resp.has("claimedCode")) {
                String cc = resp.optString("claimedCode", "");
                if (cc == null || cc.isEmpty() || "null".equals(cc)) {
                    ed.remove(KEY_CLAIMED_CODE);
                } else {
                    ed.putString(KEY_CLAIMED_CODE, cc);
                }
            }
            ed.apply();
            long until = resp.optLong("bannerOffUntil", 0L);
            if (until > 0L) {
                boolean fresh = applyServerUntil(until);
                if (fresh) notifyRewardApplied(until, ownClaimHint);
            }
        } catch (Throwable ignored) {
        }
    }

    /** Stores a server-side banner-free timestamp; returns true when it is a newer reward. */
    private boolean applyServerUntil(long serverUntil) {
        if (serverUntil <= 0L) return false;
        long known = prefs.getLong(KEY_SERVER_UNTIL, 0L);
        if (serverUntil <= known) return false;
        prefs.edit().putLong(KEY_SERVER_UNTIL, serverUntil).apply();
        long local = prefs.getLong(KEY_BANNER_OFF_UNTIL, 0L);
        if (serverUntil > local) {
            prefs.edit().putLong(KEY_BANNER_OFF_UNTIL, serverUntil).apply();
        }
        return true;
    }

    static String normalizeCode(String raw) {
        if (raw == null) return "";
        StringBuilder sb = new StringBuilder();
        String upper = raw.toUpperCase(Locale.US);
        for (int i = 0; i < upper.length(); i++) {
            char c = upper.charAt(i);
            if ((c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z')) sb.append(c);
        }
        return sb.toString();
    }

    private String endpoint(String base, String action, String query) {
        if (base.contains("script.google.com") || base.endsWith("/exec")) {
            String sep = base.contains("?") ? "&" : "?";
            return base + sep + "action=" + action + (query != null && !query.isEmpty() ? "&" + query : "");
        }
        String root = base;
        while (root.endsWith("/")) root = root.substring(0, root.length() - 1);
        return root + "/referral/" + action + (query != null && !query.isEmpty() ? "?" + query : "");
    }

    private JSONObject httpJson(String method, String action, JSONObject body, String query) throws Exception {
        String url = endpoint(serverUrl(), action, query);
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(url).openConnection();
            conn.setConnectTimeout(10000);
            conn.setReadTimeout(20000);
            conn.setInstanceFollowRedirects(false);
            conn.setUseCaches(false);
            conn.setRequestProperty("Accept", "application/json");
            byte[] payload = null;
            if ("POST".equals(method)) {
                payload = (body != null ? body.toString() : "{}").getBytes(StandardCharsets.UTF_8);
                conn.setRequestMethod("POST");
                conn.setDoOutput(true);
                conn.setFixedLengthStreamingMode(payload.length);
                // text/plain keeps the request a "simple" CORS request; both Apps Script and
                // the reference server.py parse the JSON body regardless of Content-Type.
                conn.setRequestProperty("Content-Type", "text/plain; charset=utf-8");
                OutputStream os = conn.getOutputStream();
                try {
                    os.write(payload);
                    os.flush();
                } finally {
                    try {
                        os.close();
                    } catch (Throwable ignored) {
                    }
                }
            } else {
                conn.setRequestMethod("GET");
            }

            int status = conn.getResponseCode();
            if (status == 301 || status == 302 || status == 303 || status == 307 || status == 308) {
                // Apps Script web apps answer POSTs with a 302 to script.googleusercontent.com
                // that carries the JSON result. Follow it with a fresh GET request.
                String location = conn.getHeaderField("Location");
                conn.disconnect();
                conn = null;
                if (location == null || location.isEmpty()) throw new Exception("redirect without location");
                HttpURLConnection c2 = (HttpURLConnection) new URL(location).openConnection();
                conn = c2;
                c2.setConnectTimeout(10000);
                c2.setReadTimeout(20000);
                c2.setInstanceFollowRedirects(false);
                c2.setRequestMethod("GET");
                c2.setRequestProperty("Accept", "application/json");
                status = c2.getResponseCode();
            }

            InputStream stream = status >= 400 ? conn.getErrorStream() : conn.getInputStream();
            String text = stream != null ? readAll(stream) : "";
            if (text.trim().isEmpty()) return null;
            return new JSONObject(text.trim());
        } finally {
            if (conn != null) {
                try {
                    conn.disconnect();
                } catch (Throwable ignored) {
                }
            }
        }
    }

    private static String readAll(InputStream is) throws Exception {
        try {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[4096];
            int n;
            while ((n = is.read(buf)) > 0) out.write(buf, 0, n);
            return new String(out.toByteArray(), StandardCharsets.UTF_8);
        } finally {
            try {
                is.close();
            } catch (Throwable ignored) {
            }
        }
    }

    private static String enc(String s) {
        try {
            return URLEncoder.encode(s, "UTF-8");
        } catch (Throwable t) {
            return s;
        }
    }

    private static String sha256Hex(String input) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] digest = md.digest(input.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder(digest.length * 2);
            for (byte b : digest) {
                sb.append(String.format(Locale.US, "%02x", b & 0xff));
            }
            return sb.toString();
        } catch (Throwable t) {
            return String.format(Locale.US, "%064x", input.hashCode() & 0xffffffffL);
        }
    }

    private void notifyRewardApplied(final long untilMs, final boolean fromOwnClaim) {
        final Listener l = listener;
        if (l == null) return;
        main.post(new Runnable() {
            @Override
            public void run() {
                try {
                    l.onReferralRewardApplied(untilMs, fromOwnClaim);
                } catch (Throwable ignored) {
                }
            }
        });
    }

    private void notifyStateChanged() {
        final Listener l = listener;
        if (l == null) return;
        main.post(new Runnable() {
            @Override
            public void run() {
                try {
                    l.onReferralStateChanged();
                } catch (Throwable ignored) {
                }
            }
        });
    }
}
