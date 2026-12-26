package com.sisico.vocab;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Naver English dictionary for the widget popup. Picks entries the same way parseNaver() in www/index.html does. */
final class NaverDict {
    static final class Sense {
        String pos = "";
        final List<String> means = new ArrayList<>();
    }

    static final class Entry {
        String word = "";
        String ipa = "";
        String source = "";
        final List<Sense> senses = new ArrayList<>();

        /** Short meaning saved to the word list */
        String meaning() {
            List<String> out = new ArrayList<>();
            for (Sense s : senses)
                for (int i = 0; i < s.means.size() && i < 2; i++)
                    if (out.size() < 4) out.add(s.means.get(i));
            String m = String.join(", ", out);
            return m.length() > 200 ? m.substring(0, 200) : m;
        }
    }

    static List<Entry> search(String query) throws IOException, JSONException {
        String q = query.trim().toLowerCase();
        URL url = new URL("https://en.dict.naver.com/api3/enko/search?m=mobile&lang=ko&query=" + URLEncoder.encode(q, "UTF-8"));
        HttpURLConnection c = (HttpURLConnection) url.openConnection();
        c.setRequestProperty("Referer", "https://en.dict.naver.com/");
        c.setConnectTimeout(6000);
        c.setReadTimeout(6000);
        try {
            if (c.getResponseCode() != 200) throw new IOException("status " + c.getResponseCode());
            try (InputStream in = c.getInputStream()) {
                ByteArrayOutputStream buf = new ByteArrayOutputStream();
                byte[] b = new byte[8192];
                for (int n; (n = in.read(b)) > 0; ) buf.write(b, 0, n);
                return parse(buf.toString("UTF-8"), q);
            }
        } finally {
            c.disconnect();
        }
    }

    static List<Entry> parse(String json, String q) throws JSONException {
        JSONArray items = new JSONObject(json).getJSONObject("searchResultMap")
                .getJSONObject("searchResultListMap").getJSONObject("WORD").optJSONArray("items");
        List<Entry> out = new ArrayList<>();
        for (int i = 0; items != null && i < items.length() && out.size() < 3; i++) {
            JSONObject it = items.getJSONObject(i);
            Entry e = new Entry();
            e.word = text(it.optString("expEntry"));
            e.source = text(it.optString("sourceDictnameKO"));
            String match = it.optString("matchType");
            boolean exact = match.equals("exact:entry")
                    || (match.equals("exact:subEntry") && (e.word.indexOf(' ') < 0 || e.word.toLowerCase().equals(q)));
            if (!exact) continue;
            JSONArray phon = it.optJSONArray("searchPhoneticSymbolList");
            if (phon != null && phon.length() > 0) e.ipa = text(phon.getJSONObject(0).optString("symbolValue"));
            JSONArray senses = it.optJSONArray("meansCollector");
            for (int s = 0; senses != null && s < senses.length(); s++) {
                JSONObject m = senses.getJSONObject(s);
                Sense sense = new Sense();
                sense.pos = m.isNull("partOfSpeech") ? "" : text(m.optString("partOfSpeech"));
                JSONArray means = m.optJSONArray("means");
                for (int k = 0; means != null && k < means.length() && sense.means.size() < 4; k++) {
                    String v = text(means.getJSONObject(k).optString("value"));
                    if (!v.isEmpty()) sense.means.add(v);
                }
                if (!sense.means.isEmpty()) e.senses.add(sense);
            }
            if (e.senses.isEmpty()) continue;
            if (!out.isEmpty() && !out.get(0).source.equals(e.source)) continue;
            out.add(e);
        }
        return out;
    }

    private static final Pattern ENTITY = Pattern.compile("&(#x[0-9a-fA-F]+|#\\d+|amp|lt|gt|quot|apos|nbsp);");

    /** Naver marks words up with HTML: drop the tags, the entities and the "(→see also)" notes */
    static String text(String html) {
        String t = html.replaceAll("<[^>]*>", "");
        Matcher m = ENTITY.matcher(t);
        StringBuffer sb = new StringBuffer();
        while (m.find()) {
            String n = m.group(1), r;
            if (n.equals("amp")) r = "&";
            else if (n.equals("lt")) r = "<";
            else if (n.equals("gt")) r = ">";
            else if (n.equals("quot")) r = "\"";
            else if (n.equals("apos")) r = "'";
            else if (n.equals("nbsp")) r = " ";
            else r = new String(Character.toChars(n.charAt(1) == 'x' ? Integer.parseInt(n.substring(2), 16) : Integer.parseInt(n.substring(1))));
            m.appendReplacement(sb, Matcher.quoteReplacement(r));
        }
        m.appendTail(sb);
        return sb.toString().replaceAll("\\s*\\(→[^()]*(\\([^()]*\\)[^()]*)*\\)", "").replaceAll("\\s+", " ").trim();
    }
}
