package ir.ntstudio.naji;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.webkit.WebChromeClient;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebSettings;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.InputType;
import android.content.SharedPreferences;
import android.graphics.Color;

public class MainActivity extends Activity {
    private WebView webView;
    private SharedPreferences prefs;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("naji_settings", MODE_PRIVATE);
        String saved = prefs.getString("server_url", "");
        if (saved.isEmpty()) showServerDialog();
        else loadServer(saved);
    }

    private void showServerDialog() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(36, 28, 36, 12);
        box.setBackgroundColor(Color.WHITE);

        TextView title = new TextView(this);
        title.setText("اتصال به سرور ناجی");
        title.setTextSize(21);
        title.setTextColor(Color.rgb(35, 35, 35));
        title.setGravity(Gravity.CENTER);
        box.addView(title);

        TextView hint = new TextView(this);
        hint.setText("آدرس سرور آنلاین ناجی را وارد کن. نمونه: https://your-domain.com");
        hint.setTextSize(14);
        hint.setTextColor(Color.DKGRAY);
        hint.setPadding(0, 20, 0, 10);
        box.addView(hint);

        EditText input = new EditText(this);
        input.setSingleLine(true);
        input.setHint("https://...");
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        input.setText(prefs.getString("server_url", ""));
        box.addView(input);

        new AlertDialog.Builder(this)
            .setView(box)
            .setCancelable(false)
            .setPositiveButton("اتصال", (dialog, which) -> {
                String url = input.getText().toString().trim();
                if (!url.startsWith("https://") && !url.startsWith("http://")) {
                    url = "https://" + url;
                }
                while (url.endsWith("/")) url = url.substring(0, url.length() - 1);
                if (url.matches("^https?://[^\\s]+$") && url.contains(".")) {
                    prefs.edit().putString("server_url", url).apply();
                    loadServer(url);
                } else {
                    showServerDialog();
                }
            })
            .setNegativeButton("خروج", (dialog, which) -> finish())
            .show();
    }

    private void loadServer(String url) {
        webView = new WebView(this);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(true);
        webView.setWebViewClient(new WebViewClient());
        webView.setWebChromeClient(new WebChromeClient());
        setContentView(webView);
        webView.loadUrl(url);
        webView.setOnLongClickListener(v -> {
            showServerDialog();
            return true;
        });
    }

    @Override public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack();
        else super.onBackPressed();
    }
}
