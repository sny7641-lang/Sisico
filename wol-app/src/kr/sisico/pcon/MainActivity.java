package kr.sisico.pcon;

import android.app.Activity;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.SystemClock;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.text.Editable;
import android.text.InputFilter;
import android.text.InputType;
import android.text.TextWatcher;
import android.util.Base64;
import android.view.Gravity;
import android.view.KeyCharacterMap;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.PixelCopy;
import android.view.InputDevice;
import android.view.View;
import android.view.inputmethod.InputMethodManager;
import android.webkit.CookieManager;
import android.webkit.JsResult;
import android.webkit.WebChromeClient;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONObject;
import org.json.JSONTokener;
import java.io.InputStream;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** 공유기 관리 페이지를 뒤에서 열고, 보안코드만 앱에서 받아 PC를 켠다. */
public class MainActivity extends Activity {
    private interface Result { void on(Object value); }

    private final Handler handler = new Handler();
    private SharedPreferences prefs;
    private String agent;
    private WebView web;
    private LinearLayout panel, captchaBox, settingsBox;
    private TextView status;
    private ImageView captchaImage;
    private EditText code, url, password, pcName;
    private Button peek, retry, settings, newCode;

    private boolean running, loginTried, sending, sent, loggedIn;
    private long deadline;
    private int run;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("pcon", MODE_PRIVATE);
        try (InputStream in = getAssets().open("agent.js")) {
            byte[] buf = new byte[in.available()];
            int n = 0;
            while (n < buf.length) n += in.read(buf, n, buf.length - n);
            agent = new String(buf, "UTF-8");
        } catch (Exception e) { throw new RuntimeException(e); }
        buildUi();
        if (prefs.getString("url", "").isEmpty() || loadPassword().isEmpty()) showSettings(); else showHome();
    }

    private int dp(int v) { return (int) (v * getResources().getDisplayMetrics().density); }

    private Button button(LinearLayout parent, String text, View.OnClickListener l) {
        Button x = new Button(this);
        x.setText(text);
        x.setOnClickListener(l);
        parent.addView(x, new LinearLayout.LayoutParams(-1, dp(52)));
        return x;
    }

    private EditText field(LinearLayout parent, String label, int type) {
        TextView t = new TextView(this);
        t.setText(label);
        t.setPadding(0, dp(12), 0, 0);
        parent.addView(t);
        EditText e = new EditText(this);
        e.setSingleLine();
        e.setInputType(type);
        parent.addView(e, new LinearLayout.LayoutParams(-1, -2));
        return e;
    }

    private void buildUi() {
        FrameLayout root = new FrameLayout(this);
        root.setFitsSystemWindows(true);
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, String u) { return !sameHost(u); }
            @Override public void onReceivedError(WebView v, android.webkit.WebResourceRequest r, android.webkit.WebResourceError e) {
                if (r.isForMainFrame()) stop("접속하지 못했습니다. 주소(IP가 바뀌었을 수 있음)를 확인해 주세요.");
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onJsAlert(WebView v, String u, String m, JsResult r) { status.setText(m); r.confirm(); return true; }
            @Override public boolean onJsConfirm(WebView v, String u, String m, JsResult r) {
                status.setText(m);
                if (sent) r.confirm(); else r.cancel();
                return true;
            }
        });
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));

        panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setBackgroundColor(Color.WHITE);
        panel.setClickable(true);
        panel.setPadding(dp(24), dp(24), dp(24), dp(12));

        status = new TextView(this);
        status.setTextSize(20);
        status.setTextColor(Color.BLACK);
        status.setGravity(Gravity.CENTER);
        status.setPadding(0, dp(12), 0, dp(16));
        panel.addView(status, new LinearLayout.LayoutParams(-1, -2));

        captchaBox = new LinearLayout(this);
        captchaBox.setOrientation(LinearLayout.VERTICAL);
        captchaImage = new ImageView(this);
        captchaImage.setScaleType(ImageView.ScaleType.FIT_CENTER);
        captchaBox.addView(captchaImage, new LinearLayout.LayoutParams(-1, dp(110)));
        code = new EditText(this);
        code.setSingleLine();
        code.setTextSize(30);
        code.setGravity(Gravity.CENTER);
        code.setHint("보안코드 6자리");
        // 영문 자판이 바로 뜨도록 비밀번호(보이는) 형식 사용
        code.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        code.setFilters(new InputFilter[] { new InputFilter.LengthFilter(6) });
        code.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int a, int c, int d) {}
            public void onTextChanged(CharSequence s, int a, int c, int d) {}
            public void afterTextChanged(Editable s) {
                if (s.length() == 6 && !sending) sendCode(s.toString().toLowerCase(java.util.Locale.US));
            }
        });
        captchaBox.addView(code, new LinearLayout.LayoutParams(-1, -2));
        newCode = button(captchaBox, "새 보안코드 받기", v -> { code.setText(""); js("newCaptcha", null, null); });
        captchaBox.setVisibility(View.GONE);
        panel.addView(captchaBox);

        settingsBox = new LinearLayout(this);
        settingsBox.setOrientation(LinearLayout.VERTICAL);
        url = field(settingsBox, "접속 주소 (예: http://123.45.67.89:88)", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        password = field(settingsBox, "관리자 웹 접속 암호", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        pcName = field(settingsBox, "PC 설명 (Wake on LAN 목록의 이름)", InputType.TYPE_CLASS_TEXT);
        button(settingsBox, "저장", v -> save());
        settingsBox.setVisibility(View.GONE);
        panel.addView(settingsBox);

        retry = button(panel, "PC 켜기", v -> leave(this::start));
        settings = button(panel, "설정", v -> showSettings());
        root.addView(panel, new FrameLayout.LayoutParams(-1, -1));

        peek = new Button(this);
        peek.setText("실행 화면 보기");
        peek.setOnClickListener(v -> {
            boolean hide = panel.getVisibility() == View.VISIBLE;
            panel.setVisibility(hide ? View.INVISIBLE : View.VISIBLE);
            peek.setText(hide ? "실행 화면 숨기기" : "실행 화면 보기");
        });
        peek.setVisibility(View.GONE);
        root.addView(peek, new FrameLayout.LayoutParams(-2, dp(48), Gravity.BOTTOM | Gravity.END));
        banner = new TextView(this);
        banner.setTextColor(Color.WHITE);
        banner.setBackgroundColor(0xCC000000);
        banner.setPadding(dp(12), dp(6), dp(12), dp(6));
        banner.setVisibility(View.GONE);
        root.addView(banner, new FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM | Gravity.START));
        setContentView(root);
    }

    /** 첫 화면: 버튼을 눌러야 접속을 시작한다. */
    private void showHome() {
        running = false;
        run++;
        status.setText("버튼을 누르면 PC를 켭니다.");
        banner.setVisibility(View.GONE);
        hideKeyboard();
        panel.setVisibility(View.VISIBLE);
        settingsBox.setVisibility(View.GONE);
        captchaBox.setVisibility(View.GONE);
        retry.setText("PC 켜기");
        retry.setVisibility(View.VISIBLE);
        settings.setVisibility(View.VISIBLE);
        peek.setVisibility(View.GONE);
    }

    private void showSettings() {
        running = false;
        run++;
        status.setText("처음 한 번만 입력하면 이 폰에 저장됩니다.");
        url.setText(prefs.getString("url", ""));
        password.setText(loadPassword());
        pcName.setText(prefs.getString("pc", "내PC"));
        panel.setVisibility(View.VISIBLE);
        settingsBox.setVisibility(View.VISIBLE);
        captchaBox.setVisibility(View.GONE);
        retry.setVisibility(View.GONE);
        settings.setVisibility(View.GONE);
        peek.setVisibility(View.GONE);
    }

    private void save() {
        String u = url.getText().toString().trim();
        if (u.isEmpty() || password.getText().length() == 0) { status.setText("주소와 암호를 입력해 주세요."); return; }
        if (!u.contains("://")) u = "http://" + u;
        prefs.edit().putString("url", u).putString("pc", pcName.getText().toString().trim().isEmpty() ? "내PC" : pcName.getText().toString().trim()).apply();
        savePassword(password.getText().toString());
        showHome();
    }

    private void start() {
        run++;
        running = true;
        peek.setVisibility(View.VISIBLE);
        retry.setText("PC 켜기 (다시 시도)");
        loginTried = sending = sent = false;
        step = "접속";
        screen = "";
        codeSent = false;
        insideCount = 0;
        deadline = SystemClock.uptimeMillis() + 30000;
        settingsBox.setVisibility(View.GONE);
        captchaBox.setVisibility(View.GONE);
        retry.setVisibility(View.GONE);
        settings.setVisibility(View.VISIBLE);
        panel.setVisibility(View.VISIBLE);
        peek.setText("실행 화면 보기");
        status.setText("공유기에 접속하는 중…");
        final int mine = run;
        CookieManager.getInstance().removeAllCookies(done -> {
            if (mine != run) return;
            web.clearCache(false);
            web.loadUrl(prefs.getString("url", ""));
            later(1500, this::tick);
        });
    }

    private void stop(String message) {
        banner.setVisibility(View.GONE);
        panel.setVisibility(View.VISIBLE);
        peek.setText("실행 화면 보기");
        running = false;
        run++;
        status.setText(message);
        captchaBox.setVisibility(View.GONE);
        retry.setVisibility(View.VISIBLE);
    }

    private void later(int ms, Runnable r) {
        final int mine = run;
        handler.postDelayed(() -> { if (mine == run && running) r.run(); }, ms);
    }

    /** 지금 어떤 화면인지 보고 다음 동작을 한다. */
    private void tick() {
        if (SystemClock.uptimeMillis() > deadline) {
            stop("자동 진행이 멈췄습니다. (화면: " + screen + ", 마지막: " + step + ")\n'실행 화면 보기'에서 확인해 주세요.");
            return;
        }
        js("state", null, value -> {
            if (!(value instanceof JSONObject)) { later(700, this::tick); return; }
            JSONObject o = (JSONObject) value;
            screen = o.optString("s");
            switch (screen) {
                case "busy":
                    stop("다른 접속이 남아 있어 로그인할 수 없습니다.\n10분 뒤에 다시 눌러 주세요.");
                    return;
                case "login":
                    if (!loginTried && sameHost(web.getUrl())) {
                        loginTried = true;
                        status.setText("암호를 넣는 중…");
                        js("login", null, null);
                    }
                    break;
                case "captcha":
                    deadline = SystemClock.uptimeMillis() + 30000;   // 입력하는 동안은 기다림
                    if (!sending) showCaptcha(o);
                    break;
                default:
                    break;
            }
            boolean loggedScreen = screen.equals("notice") || screen.equals("inside") || screen.equals("detail");
            // 보안코드를 보낸 뒤 로그인 화면도 보안코드 창도 아니면 로그인된 것
            if (loggedScreen || codeSent && screen.equals("unknown")) {
                if (++insideCount >= 3) { navigate(); return; }
            } else insideCount = 0;
            later(900, this::tick);
        });
    }

    private void showCaptcha(JSONObject o) {
        Bitmap bmp = null;
        try {
            String data = o.optString("img");
            if (data.startsWith("data:")) {
                byte[] raw = Base64.decode(data.substring(data.indexOf(',') + 1), Base64.DEFAULT);
                bmp = BitmapFactory.decodeByteArray(raw, 0, raw.length);
            }
            if (bmp == null && o.has("rect") && web.getWidth() > 0) {   // 그림을 못 읽으면 화면에서 잘라냄
                org.json.JSONArray r = o.getJSONArray("rect");
                double k = web.getWidth() / r.getDouble(4);
                Bitmap full = Bitmap.createBitmap(web.getWidth(), web.getHeight(), Bitmap.Config.ARGB_8888);
                web.draw(new Canvas(full));
                int x = Math.max(0, (int) (r.getDouble(0) * k)), y = Math.max(0, (int) (r.getDouble(1) * k));
                int w = Math.min(full.getWidth() - x, (int) (r.getDouble(2) * k));
                int h = Math.min(full.getHeight() - y, (int) (r.getDouble(3) * k));
                if (w > 0 && h > 0) bmp = Bitmap.createBitmap(full, x, y, w, h);
            }
        } catch (Exception ignored) {}
        if (bmp != null) captchaImage.setImageBitmap(bmp);
        status.setText(bmp != null ? "그림의 글자 6개를 입력하세요." : "'실행 화면 보기'에서 그림을 확인하고 여기에 입력하세요.");
        if (captchaBox.getVisibility() != View.VISIBLE) {
            captchaBox.setVisibility(View.VISIBLE);
            code.setText("");
            code.requestFocus();
            handler.postDelayed(() -> ((InputMethodManager) getSystemService(INPUT_METHOD_SERVICE)).showSoftInput(code, 0), 200);
        }
    }

    private void hideKeyboard() {
        View f = getCurrentFocus();
        if (f != null) ((InputMethodManager) getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(f.getWindowToken(), 0);
    }

    /** 입력한 6글자를 사이트에 자판으로 쳐 넣고 로그인. */
    private void sendCode(String text) {
        if (!running) return;
        sending = true;
        codeSent = true;
        status.setText("로그인하는 중…");
        hideKeyboard();
        deadline = SystemClock.uptimeMillis() + 30000;
        web.requestFocus();
        js("focusCaptcha", null, found -> later(200, () -> {
            KeyEvent[] keys = KeyCharacterMap.load(KeyCharacterMap.VIRTUAL_KEYBOARD).getEvents(text.toCharArray());
            if (keys != null) for (KeyEvent k : keys) web.dispatchKeyEvent(k);
            later(500, () -> js("fillCaptcha", text, x -> later(300, () -> js("submitCaptcha", null, y -> {
                // 잠시 뒤에도 보안코드 창이 남아 있으면 다시 입력받음
                later(3000, () -> {
                    sending = false;
                    code.setText("");
                    captchaBox.setVisibility(View.GONE);
                });
            }))));
        }));
    }

    private String step = "", screen = "";
    private TextView banner;
    private boolean codeSent;
    private int insideCount;

    /** 화면 폭(px)에 대한 비율 위치를 손가락으로 누른 것처럼 터치. */
    private void tapAt(float x, float y) {
        long t = SystemClock.uptimeMillis();
        MotionEvent down = MotionEvent.obtain(t, t, MotionEvent.ACTION_DOWN, x, y, 0);
        down.setSource(InputDevice.SOURCE_TOUCHSCREEN);
        web.dispatchTouchEvent(down);
        down.recycle();
        handler.postDelayed(() -> {
            MotionEvent up = MotionEvent.obtain(t, t + 60, MotionEvent.ACTION_UP, x, y, 0);
            up.setSource(InputDevice.SOURCE_TOUCHSCREEN);
            web.dispatchTouchEvent(up);
            up.recycle();
        }, 60);
    }

    /** 스크립트가 알려준 자리(알림창 '확인')를 터치한다. */
    private void tap(Object value) {
        if (!(value instanceof JSONObject)) return;
        JSONObject o = (JSONObject) value;
        org.json.JSONArray p = o.optJSONArray("tap");
        double w = o.optDouble("w", 0);
        if (p == null || w <= 0) return;
        float k = (float) (web.getWidth() / w);
        tapAt((float) p.optDouble(0) * k, (float) p.optDouble(1) * k);
    }

    /** 화면 그림을 보고 판단하는 조건. 좌표는 화면 폭 = 1. */
    private interface Look { boolean ok(Bitmap before, Bitmap now); }

    private static int light(Bitmap b, float fx, float fy) {
        int c = b.getPixel((int) (fx * b.getWidth()), Math.min(b.getHeight() - 1, (int) (fy * b.getWidth())));
        return (Color.red(c) * 3 + Color.green(c) * 6 + Color.blue(c)) / 10;
    }

    /** 두 화면에서 4px 간격으로 본 점 중 다른 점이 limit 개를 넘는가. */
    private static boolean differs(Bitmap a, Bitmap b, int limit) {
        if (a.getWidth() != b.getWidth() || a.getHeight() != b.getHeight()) return true;
        int n = 0;
        for (int y = 0; y < a.getHeight(); y += 4)
            for (int x = 0; x < a.getWidth(); x += 4)
                if (a.getPixel(x, y) != b.getPixel(x, y) && ++n > limit) return true;
        return false;
    }

    private static boolean pink(Bitmap b, float fx, float fy) {
        int w = b.getWidth();
        for (int y = (int) ((fy - .02f) * w); y < (fy + .02f) * w && y < b.getHeight(); y += 3)
            for (int x = (int) ((fx - .02f) * w); x < (fx + .02f) * w; x += 3) {
                int c = b.getPixel(x, y);
                if (Color.red(c) > 180 && Color.green(c) < 90 && Color.blue(c) > 80) return true;
            }
        return false;
    }

    private static final Look ANY = (a, b) -> true;
    private static final Look CHANGED = (a, b) -> differs(a, b, 30);
    private static final Look PAGE = (a, b) -> light(b, .6f, .057f) > 235;          // 로딩이 끝나 위쪽 막대가 밝음
    private static final Look DRAWER = (a, b) -> light(b, .85f, .5f) < 170;         // 메뉴가 열려 오른쪽이 어두움
    private static final Look NEW_PAGE = (a, b) -> light(b, .85f, .5f) > 235 && light(b, .6f, .057f) > 235;
    private static final Look CHECKED = (a, b) -> pink(b, .087f, 1.905f);

    private static final class Touch {
        final String name; final float x, y; final int wait; final boolean fromCenter;
        final Look ready, expect;
        Touch(String name, float x, float y, int wait, Look ready, Look expect) { this(name, x, y, wait, ready, expect, false); }
        /** fromCenter: 알림창처럼 화면 가운데에 뜨는 것은 y를 세로 중앙에서 잰다. */
        Touch(String name, float x, float y, int wait, Look ready, Look expect, boolean fromCenter) {
            this.name = name; this.x = x; this.y = y; this.wait = wait;
            this.ready = ready; this.expect = expect; this.fromCenter = fromCenter;
        }
    }

    // 위치는 GAPD-7500 관리 화면 녹화에서 잰 값 (화면 폭 = 1)
    private static final Touch[] TO_PC_ON = {
        new Touch("삼선 메뉴", 0.058f, 0.057f, 800, PAGE, DRAWER),
        new Touch("고급 설정", 0.427f, 0.181f, 800, DRAWER, CHANGED),
        new Touch("세부 설정", 0.102f, 0.971f, 1200, DRAWER, NEW_PAGE),
        new Touch("내PC 체크", 0.087f, 1.905f, 800, PAGE, CHECKED),
        new Touch("PC 켜기", 0.109f, 2.019f, 2500, CHECKED, ANY),
    };
    private static final Touch[] LOG_OUT = {
        new Touch("사람 모양", 0.899f, 0.057f, 800, ANY, CHANGED),
        new Touch("로그아웃", 0.761f, 0.282f, 1000, ANY, CHANGED),
        new Touch("로그아웃 확인", 0.639f, 0.102f, 1500, ANY, ANY, true),
    };

    /** 차례대로 누른다. 화면이 준비되지 않거나 원하는 화면이 안 나오면 fail. */
    private void play(Touch[] list, int i, Runnable done, Runnable fail) {
        if (i >= list.length) { done.run(); return; }
        press(list, i, false, done, fail);
    }

    private void press(Touch[] list, int i, boolean again, Runnable done, Runnable fail) {
        Touch t = list[i];
        step = t.name;
        Runnable giveUp = () -> {
            if (panel.getVisibility() != View.VISIBLE) { fail.run(); return; }
            showSite(true);
            press(list, i, false, done, fail);
        };
        banner.setText("화면 기다리는 중: " + t.name);
        status.setText("진행 중… " + t.name);
        settle(null, t.ready, 30, before -> {
            if (before == null) { giveUp.run(); return; }
            // 이미 체크돼 있으면 다시 누르지 않는다(누르면 해제됨)
            if ((t.expect == CHECKED || t.expect == DRAWER) && t.expect.ok((Bitmap) before, (Bitmap) before)) { play(list, i + 1, done, fail); return; }
            banner.setText("누르는 중: " + t.name);
            later(300, () -> snapshot(shot -> {
                Bitmap from = shot != null ? (Bitmap) shot : (Bitmap) before;
                float y = t.y * web.getWidth() + (t.fromCenter ? web.getHeight() * 0.5f : 0);
                tapAt(t.x * web.getWidth(), y);
                later(t.wait, () -> {
                    if (t.expect == ANY) { play(list, i + 1, done, fail); return; }
                    settle(from, t.expect, 16, after -> {
                        if (after != null) play(list, i + 1, done, fail);
                        else if (!again) press(list, i, true, done, fail);
                        else giveUp.run();
                    });
                });
            }));
        });
    }

    /** 화면이 1초쯤 멈춰 있고(로딩 끝) 조건에 맞을 때까지 기다린다. 끝내 아니면 null. */
    private void settle(Bitmap from, Look look, int tries, Result result) { settle(from, look, tries, null, 0, result); }

    private void settle(Bitmap from, Look look, int tries, Bitmap last, int still, Result result) {
        later(500, () -> snapshot(shot -> {
            if (shot == null) { result.on(null); return; }
            Bitmap now = (Bitmap) shot;
            int same = last != null && !differs(last, now, 5) ? still + 1 : 0;
            // 로그인 알림창이 늦게 뜬 경우(화면 전체가 아주 어두움)에는 '확인'을 누른다
            if (look == PAGE && same >= 2 && light(now, .6f, .057f) < 70)
                tapAt(web.getWidth() * 0.5f, web.getHeight() * 0.5f + web.getWidth() * 0.19f);
            if (same >= 2 && look.ok(from == null ? now : from, now)) result.on(now);
            else if (tries <= 0) result.on(null);
            else settle(from, look, tries - 1, now, same, result);
        }));
    }

    /** 지금 사이트 화면. 실패하면 null. */
    private void snapshot(Result result) {
        final int mine = run;
        int[] at = new int[2];
        web.getLocationInWindow(at);
        try {
            Bitmap b = Bitmap.createBitmap(web.getWidth(), web.getHeight(), Bitmap.Config.ARGB_8888);
            if (panel.getVisibility() == View.VISIBLE) {   // 앱 화면이 덮고 있음
                Canvas canvas = new Canvas(b);
                canvas.translate(-web.getScrollX(), -web.getScrollY());
                web.draw(canvas);
                result.on(b);
                return;
            }
            android.graphics.Rect area = new android.graphics.Rect(at[0], at[1], at[0] + web.getWidth(), at[1] + web.getHeight());
            PixelCopy.request(getWindow(), area, b, code -> {
                if (mine == run) result.on(code == PixelCopy.SUCCESS ? b : null);
            }, handler);
        } catch (Exception e) { result.on(null); }
    }

    private void showSite(boolean on) {
        panel.setVisibility(on ? View.INVISIBLE : View.VISIBLE);
        banner.setVisibility(on ? View.VISIBLE : View.GONE);
        peek.setText(on ? "실행 화면 숨기기" : "실행 화면 보기");
    }

    private void navigate() {
        sent = true;
        loggedIn = true;
        sending = false;
        captchaBox.setVisibility(View.GONE);
        status.setText("PC 켜는 중…");
        hideKeyboard();
        later(2500, () -> {
            // 로그인 직후 알림창의 '확인' 자리 (알림창이 없으면 아무 일도 없는 곳)
            tapAt(web.getWidth() * 0.5f, web.getHeight() * 0.5f + web.getWidth() * 0.19f);
            Runnable failed = () -> {
                String at = step;
                logout(0, ok -> {
                    stop("'" + at + "'에서 원하는 화면이 나오지 않아 멈췄습니다.\nPC는 켜지 않았습니다."
                            + (Boolean.TRUE.equals(ok) ? "\n로그아웃했습니다."
                            : "\n'실행 화면 보기'에서 로그아웃해 주세요."));
                });
            };
            later(1500, () -> play(TO_PC_ON, 0, () -> logout(0, ok -> {
                stop("PC 켜기를 눌렀습니다."
                        + (Boolean.TRUE.equals(ok) ? "\n로그아웃했습니다."
                        : "\n로그아웃을 확인하지 못했습니다. '실행 화면 보기'에서 확인해 주세요."));
                retry.setText("한 번 더 켜기");
            }), failed));
        });
    }

    /** 로그아웃하지 않으면 공유기가 10분간 재접속을 막는다. 로그인 화면이 보이면 성공. */
    private void logout(int tries, Result done) {
        waitLogin(0, already -> {
            if (Boolean.TRUE.equals(already)) { done.on(true); return; }
            Runnable after = () -> waitLogin(14, ok -> {
                if (Boolean.TRUE.equals(ok)) done.on(true);
                else if (tries >= 1) done.on(false);
                else logout(tries + 1, done);
            });
            play(LOG_OUT, 0, after, after);
        });
    }

    private void waitLogin(int tries, Result done) {
        js("state", null, value -> {
            String st = value instanceof JSONObject ? ((JSONObject) value).optString("s") : "";
            if (st.equals("login")) { loggedIn = false; done.on(true); }
            else if (tries <= 0) done.on(false);
            else later(700, () -> waitLogin(tries - 1, done));
        });
    }

    /** 로그인한 채로 다시 시작하거나 나갈 때는 먼저 로그아웃. */
    private void leave(Runnable next) {
        if (!loggedIn) { next.run(); return; }
        run++;
        running = true;
        status.setText("로그아웃하는 중…");
        logout(0, ok -> {
            if (Boolean.TRUE.equals(ok)) next.run();
            else { loggedIn = false; stop("로그아웃을 못 했습니다. '실행 화면 보기'에서 로그아웃해 주세요."); }
        });
    }

    @Override public void onBackPressed() { leave(this::finish); }

    private boolean sameHost(String u) {
        if (u == null) return false;
        String mine = Uri.parse(prefs.getString("url", "")).getHost();
        return mine != null && mine.equalsIgnoreCase(Uri.parse(u).getHost());
    }

    private void js(String action, String codeText, Result result) {
        if (!sameHost(web.getUrl())) { if (result != null) result.on(null); return; }
        try {
            JSONObject cfg = new JSONObject().put("action", action).put("pcName", prefs.getString("pc", "내PC"));
            if (action.equals("login")) cfg.put("password", loadPassword());
            if (codeText != null) cfg.put("code", codeText);
            final int mine = run;
            web.evaluateJavascript(agent.trim() + "(" + cfg + ")", raw -> {
                if (result == null || mine != run) return;
                Object v = null;
                try { v = new JSONTokener(raw).nextValue(); } catch (Exception ignored) {}
                result.on(v);
            });
        } catch (Exception e) { stop("오류: " + e.getMessage()); }
    }

    // 암호는 폰의 보안 키로 암호화해서 저장
    private SecretKey key() throws Exception {
        KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
        ks.load(null);
        if (!ks.containsAlias("pcon")) {
            KeyGenerator g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
            g.init(new KeyGenParameterSpec.Builder("pcon", KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
            g.generateKey();
        }
        return (SecretKey) ks.getKey("pcon", null);
    }

    private void savePassword(String p) {
        try {
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.ENCRYPT_MODE, key());
            prefs.edit().putString("iv", Base64.encodeToString(c.getIV(), Base64.NO_WRAP))
                    .putString("pw", Base64.encodeToString(c.doFinal(p.getBytes("UTF-8")), Base64.NO_WRAP)).apply();
        } catch (Exception e) { status.setText("암호 저장 실패: " + e.getMessage()); }
    }

    private String loadPassword() {
        try {
            String pw = prefs.getString("pw", "");
            if (pw.isEmpty()) return "";
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, Base64.decode(prefs.getString("iv", ""), Base64.NO_WRAP)));
            return new String(c.doFinal(Base64.decode(pw, Base64.NO_WRAP)), "UTF-8");
        } catch (Exception e) { return ""; }
    }

    @Override protected void onDestroy() {
        running = false;
        handler.removeCallbacksAndMessages(null);
        web.destroy();
        super.onDestroy();
    }
}
