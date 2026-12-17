package com.shortsmaker.ai;

import android.Manifest;
import android.app.Activity;
import android.app.DownloadManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import java.io.OutputStream;

public class MainActivity extends Activity {
    private WebView webView;
    private static final int REQ_STORAGE = 1001;
    /** Pending download while the legacy storage permission dialog is open. */
    private String pendingUrl;
    private String pendingName;
    private String pendingMime;

    @Override public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(0xFF142A48);
        getWindow().setNavigationBarColor(0xFF142A48);
        webView = new WebView(this);
        webView.setBackgroundColor(0xFFF3F6FA);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowFileAccessFromFileURLs(true);
        settings.setAllowUniversalAccessFromFileURLs(true);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);
        settings.setTextZoom(100);
        settings.setDatabaseEnabled(true);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        webView.setWebViewClient(new WebViewClient());
        webView.setWebChromeClient(new WebChromeClient());
        // <a download> / direct file URLs that do not go through AndroidBridge
        // still get saved by DownloadManager instead of failing silently.
        webView.setDownloadListener((url, userAgent, contentDisposition, mimeType, contentLength) -> {
            String name = URLUtil.guessFileName(url, contentDisposition, mimeType);
            startDownload(url, name, mimeType);
        });
        // targetSdk 35 draws edge-to-edge: keep the header clear of the status bar.
        webView.setOnApplyWindowInsetsListener((view, insets) -> {
            view.setPadding(
                    insets.getSystemWindowInsetLeft(),
                    insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(),
                    insets.getSystemWindowInsetBottom());
            return insets;
        });
        webView.addJavascriptInterface(new AndroidBridge(this), "AndroidBridge");
        setContentView(webView);
        webView.loadUrl("file:///android_asset/www/index.html");
    }

    @Override public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack(); else super.onBackPressed();
    }

    @Override public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        if (requestCode != REQ_STORAGE) return;
        boolean granted = results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED;
        if (granted && pendingUrl != null) {
            enqueueDownload(pendingUrl, pendingName, pendingMime);
        } else if (!granted) {
            Toast.makeText(this, "저장 권한이 없어 다운로드할 수 없습니다.", Toast.LENGTH_LONG).show();
        }
        pendingUrl = null;
        pendingName = null;
        pendingMime = null;
    }

    /** Called from JS (AndroidBridge.downloadFile) and from setDownloadListener. */
    private void startDownload(String url, String fileName, String mimeType) {
        if (url == null || url.isEmpty()) {
            Toast.makeText(this, "다운로드 주소가 없습니다.", Toast.LENGTH_SHORT).show();
            return;
        }
        if (url.startsWith("blob:")) {
            Toast.makeText(this, "이 파일은 서버 주소에서 내려받아야 합니다.", Toast.LENGTH_LONG).show();
            return;
        }
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q
                && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE)
                != PackageManager.PERMISSION_GRANTED) {
            pendingUrl = url;
            pendingName = fileName;
            pendingMime = mimeType;
            requestPermissions(new String[]{Manifest.permission.WRITE_EXTERNAL_STORAGE}, REQ_STORAGE);
            return;
        }
        enqueueDownload(url, fileName, mimeType);
    }

    private void enqueueDownload(String url, String fileName, String mimeType) {
        try {
            String name = safeFileName(fileName, url, mimeType);
            DownloadManager.Request request = new DownloadManager.Request(Uri.parse(url));
            request.setMimeType(resolveMime(mimeType, name));
            request.setTitle(name);
            request.setDescription("SHORTS MAKER AI");
            request.setNotificationVisibility(
                    DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            request.setAllowedOverMetered(true);
            request.setAllowedOverRoaming(false);
            String cookie = CookieManager.getInstance().getCookie(url);
            if (cookie != null) request.addRequestHeader("Cookie", cookie);
            request.addRequestHeader("User-Agent", webView.getSettings().getUserAgentString());
            request.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name);
            DownloadManager manager = (DownloadManager) getSystemService(Context.DOWNLOAD_SERVICE);
            if (manager == null) throw new Exception("다운로드 서비스를 사용할 수 없습니다.");
            manager.enqueue(request);
            Toast.makeText(this, "다운로드 폴더에 저장 중입니다: " + name, Toast.LENGTH_LONG).show();
        } catch (Exception e) {
            Toast.makeText(this, "다운로드 실패: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    private String resolveMime(String mimeType, String name) {
        if (mimeType != null && !mimeType.isEmpty()) return mimeType;
        String lower = name.toLowerCase();
        if (lower.endsWith(".mp4")) return "video/mp4";
        if (lower.endsWith(".mp3")) return "audio/mpeg";
        if (lower.endsWith(".m4a")) return "audio/mp4";
        if (lower.endsWith(".jpg") || lower.endsWith(".jpeg")) return "image/jpeg";
        if (lower.endsWith(".png")) return "image/png";
        return "application/octet-stream";
    }

    private String safeFileName(String fileName, String url, String mimeType) {
        String name = fileName == null ? "" : fileName.trim();
        if (name.isEmpty()) name = URLUtil.guessFileName(url, null, mimeType);
        name = name.replaceAll("[\\\\/:*?\"<>|]", "_");
        if (name.length() > 90) name = name.substring(name.length() - 90);
        String lower = name.toLowerCase();
        boolean hasExt = lower.matches(".*\\.(mp4|mp3|m4a|jpg|jpeg|png|txt)$");
        if (!hasExt) {
            String mime = resolveMime(mimeType, name);
            if (mime.startsWith("video/")) name += ".mp4";
            else if (mime.startsWith("audio/")) name += ".mp3";
            else if (mime.startsWith("image/")) name += ".jpg";
        }
        return name;
    }

    public class AndroidBridge {
        private final Context context;
        AndroidBridge(Context context) { this.context = context; }

        @JavascriptInterface public void copyText(String text) {
            runOnUiThread(() -> {
                ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
                cm.setPrimaryClip(ClipData.newPlainText("SHORTS MAKER AI", text));
                Toast.makeText(context, "대본을 복사했습니다.", Toast.LENGTH_SHORT).show();
            });
        }

        @JavascriptInterface public void openExternal(String url) {
            runOnUiThread(() -> {
                try {
                    Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
                    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(intent);
                } catch (Exception e) {
                    Toast.makeText(context, "열 수 없습니다: " + e.getMessage(), Toast.LENGTH_LONG).show();
                }
            });
        }

        /** MP4·음성을 다운로드 폴더에 내려받는다 (WebView에서 <a download>가 동작하지 않는 문제 해결). */
        @JavascriptInterface public void downloadFile(String url, String fileName, String mimeType) {
            runOnUiThread(() -> startDownload(url, fileName, mimeType));
        }

        @JavascriptInterface public String appVersion() {
            return "0.4";
        }

        @JavascriptInterface public void saveTextFile(String fileName, String content) {
            runOnUiThread(() -> {
                try {
                    ContentValues values = new ContentValues();
                    values.put(MediaStore.Downloads.DISPLAY_NAME, fileName);
                    values.put(MediaStore.Downloads.MIME_TYPE, "text/plain");
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                        values.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
                    }
                    Uri uri = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                    if (uri == null) throw new Exception("저장 위치를 만들 수 없습니다.");
                    try (OutputStream out = getContentResolver().openOutputStream(uri)) {
                        if (out == null) throw new Exception("파일을 열 수 없습니다.");
                        out.write(content.getBytes("UTF-8"));
                    }
                    Toast.makeText(context, "다운로드 폴더에 저장했습니다.", Toast.LENGTH_LONG).show();
                } catch (Exception e) {
                    Toast.makeText(context, "저장 실패: " + e.getMessage(), Toast.LENGTH_LONG).show();
                }
            });
        }
    }
}
