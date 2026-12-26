package com.sisico.vocab;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Bundle;
import android.speech.RecognizerIntent;
import android.speech.tts.TextToSpeech;
import android.text.InputType;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Small search window over the home screen: type a word, see Naver's meaning, keep it for the app. */
public class PopupActivity extends Activity {
    private static final int INK = Color.parseColor("#17262b");
    private static final int MUTED = Color.parseColor("#5b6b70");
    private static final int ACCENT = Color.parseColor("#0f6b66");

    private static final int SPEECH = 1;

    private final ExecutorService net = Executors.newSingleThreadExecutor();
    private EditText input;
    private LinearLayout results;
    private TextToSpeech tts;
    private boolean ttsReady;
    private int latest;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(16), dp(16), dp(16), dp(12));

        LinearLayout bar = new LinearLayout(this);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        input = new EditText(this);
        input.setHint("단어나 문장");
        input.setSingleLine(true);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        input.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        input.setTextColor(INK);
        input.setOnEditorActionListener((v, action, event) -> {
            boolean enter = event != null && event.getKeyCode() == KeyEvent.KEYCODE_ENTER && event.getAction() == KeyEvent.ACTION_DOWN;
            if (action == EditorInfo.IME_ACTION_SEARCH || enter) search();
            return true;
        });
        bar.addView(input, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        bar.addView(button("검색", this::search));
        root.addView(bar);

        LinearLayout mics = new LinearLayout(this);
        mics.addView(button("🎤 영어로 말하기", () -> listen("en-US")), new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        mics.addView(button("🎤 한국어로 말하기", () -> listen("ko-KR")), new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        root.addView(mics);

        results = new LinearLayout(this);
        results.setOrientation(LinearLayout.VERTICAL);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(results);
        root.addView(scroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        setContentView(root);
        getWindow().setLayout((int) (getResources().getDisplayMetrics().widthPixels * 0.94f), ViewGroup.LayoutParams.WRAP_CONTENT);
        getWindow().setGravity(Gravity.TOP);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE
                | WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        input.requestFocus();
        tts = new TextToSpeech(this, status -> ttsReady = status == TextToSpeech.SUCCESS && tts.setLanguage(Locale.US) >= 0);
    }

    /** Android's speech window: no microphone permission is needed for this */
    private void listen(String language) {
        Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, language);
        try {
            startActivityForResult(intent, SPEECH);
        } catch (ActivityNotFoundException e) {
            message("이 휴대폰에서 음성인식을 사용할 수 없어요.");
        }
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != SPEECH || result != RESULT_OK || data == null) return;
        ArrayList<String> said = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
        if (said == null || said.isEmpty()) return;
        input.setText(said.get(0));
        input.setSelection(input.length());
        search();
    }

    private void search() {
        final String q = input.getText().toString().trim();
        if (q.isEmpty()) return;
        final int mine = ++latest;
        if (NaverDict.isSentence(q)) {
            translate(q, mine);
            return;
        }
        message("네이버 사전에서 ‘" + q + "’ 뜻을 찾는 중이에요…");
        net.execute(() -> {
            List<NaverDict.Entry> found = null;
            try {
                found = NaverDict.search(q);
            } catch (Exception e) {
                // shown below as a connection problem
            }
            final List<NaverDict.Entry> list = found;
            runOnUiThread(() -> {
                if (mine != latest || isFinishing()) return;
                if (list == null) message("네이버 사전에 연결하지 못했어요. 인터넷을 확인하고 다시 검색해 주세요.");
                else if (list.isEmpty()) message("‘" + q + "’ 뜻을 찾지 못했어요. 철자를 확인해 주세요.");
                else show(list);
            });
        });
    }

    private void translate(String q, int mine) {
        message("번역하는 중이에요…");
        net.execute(() -> {
            String found = "";
            try {
                found = NaverDict.translate(q);
            } catch (Exception e) {
                // shown below as a connection problem
            }
            final String out = found;
            runOnUiThread(() -> {
                if (mine != latest || isFinishing()) return;
                if (out.isEmpty()) {
                    message("번역하지 못했어요. 인터넷을 확인하고 다시 검색해 주세요.");
                    return;
                }
                boolean ko = NaverDict.isKorean(q);
                results.removeAllViews();
                ((InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(input.getWindowToken(), 0);
                results.addView(label((ko ? "한국어 → 영어" : "영어 → 한국어") + " · 구글 자동 번역", 13, MUTED));
                TextView answer = label(out, 18, INK);
                answer.setTextIsSelectable(true);
                results.addView(answer);
                LinearLayout row = new LinearLayout(this);
                row.addView(button("영어 듣기", () -> {
                    if (ttsReady) tts.speak(ko ? out : q, TextToSpeech.QUEUE_FLUSH, null, "sentence");
                }));
                row.addView(button("번역 복사", () -> ((ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE))
                        .setPrimaryClip(ClipData.newPlainText("번역", out))));
                results.addView(row);
            });
        });
    }

    private void message(String text) {
        results.removeAllViews();
        results.addView(label(text, 14, MUTED));
    }

    private void show(List<NaverDict.Entry> list) {
        results.removeAllViews();
        ((InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(input.getWindowToken(), 0);
        for (NaverDict.Entry e : list) {
            TextView word = label(e.word + (e.ipa.isEmpty() ? "" : "  [" + e.ipa + "]"), 19, INK);
            word.setTypeface(Typeface.DEFAULT_BOLD);
            results.addView(word);
            for (NaverDict.Sense s : e.senses) {
                if (!s.pos.isEmpty()) results.addView(label(s.pos, 13, MUTED));
                for (int i = 0; i < s.means.size(); i++) results.addView(label((i + 1) + ". " + s.means.get(i), 16, INK));
            }
            LinearLayout row = new LinearLayout(this);
            row.addView(button("발음 듣기", () -> {
                if (ttsReady) tts.speak(e.word, TextToSpeech.QUEUE_FLUSH, null, "word");
            }));
            final Button add = button("내 단어에 추가", null);
            add.setOnClickListener(v -> {
                if (keep(e)) {
                    add.setText("저장했어요");
                    add.setEnabled(false);
                }
            });
            row.addView(add);
            results.addView(row);
        }
        results.addView(label("저장한 단어는 다음에 앱을 열면 단어장에 들어갑니다.", 12, MUTED));
    }

    /** Queue the word where the app's Preferences plugin can read it; importWidgetWords() picks it up. */
    private boolean keep(NaverDict.Entry e) {
        SharedPreferences sp = getSharedPreferences("CapacitorStorage", Context.MODE_PRIVATE);
        try {
            JSONArray queue = new JSONArray(sp.getString("widget_queue", "[]"));
            queue.put(new JSONObject().put("word", e.word).put("pos", e.senses.get(0).pos).put("meaning", e.meaning()));
            return sp.edit().putString("widget_queue", queue.toString()).commit();
        } catch (JSONException err) {
            return false;
        }
    }

    private TextView label(String text, int sp, int color) {
        TextView t = new TextView(this);
        t.setText(text);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setPadding(dp(4), dp(4), dp(4), 0);
        return t;
    }

    private Button button(String text, Runnable action) {
        Button b = new Button(this);
        b.setText(text);
        b.setTextColor(ACCENT);
        b.setAllCaps(false);
        if (action != null) b.setOnClickListener(v -> action.run());
        return b;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    @Override
    protected void onDestroy() {
        net.shutdownNow();
        if (tts != null) tts.shutdown();
        super.onDestroy();
    }
}
