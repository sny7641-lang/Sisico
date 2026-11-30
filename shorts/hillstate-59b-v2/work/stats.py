"""힐스테이트운정 59B 6개월 실거래 (사장님 제공 목록, 2026.6.1~11.27 계약)."""
import csv, pathlib, re, statistics as st, json
D = pathlib.Path(__file__).resolve().parent.parent / "data/trades_59_user_2026-11-30.tsv"
def v(s):
    s = s.replace(",", "").replace(" ", ""); m = re.match(r"(?:(\d+)억)?(\d+)?", s)
    return int(m.group(1) or 0) * 10000 + int(m.group(2) or 0)
rows = [r for r in csv.DictReader((l for l in open(D, encoding="utf-8") if not l.startswith("#")), delimiter="\t")]
for r in rows:
    if r["kind"] == "월세":
        a, b = r["price"].split("/"); r["dep"], r["rent"] = v(a), int(b)
    else: r["val"] = v(r["price"])
R = [r for r in rows if r["type"] == "59B"]
MONTHS = ["2026-06","2026-07","2026-08","2026-09","2026-10","2026-11"]
def k(kind, ms=MONTHS): return [r for r in R if r["kind"] == kind and r["date"][:7] in ms]
sale = k("매매"); jeon = k("전세"); wol = k("월세")
jn = [r for r in jeon if r["status"] != "갱신"]; jr = [r for r in jeon if r["status"] == "갱신"]
wn = [r for r in wol if r["status"] != "갱신"]
w3 = [r["rent"] for r in wn if r["dep"] == 3000]
S = dict(
  n59a=sum(1 for r in rows if r["type"] == "59A"),
  sale=len(sale), jeon=len(jeon), wol=len(wol), total=len(R),
  sale_med=st.median(r["val"] for r in sale), sale_min=min(r["val"] for r in sale), sale_max=max(r["val"] for r in sale),
  sale_monthly=[(m, len(k("매매",[m])), st.median([r["val"] for r in k("매매",[m])]) if k("매매",[m]) else None) for m in MONTHS],
  jeon_new=len(jn), jeon_renew=len(jr), jn_med=st.median(r["val"] for r in jn), jn_min=min(r["val"] for r in jn), jn_max=max(r["val"] for r in jn),
  jr_med=st.median(r["val"] for r in jr),
  wol_new=len(wn), w3=sorted(w3), w3_med=st.median(w3),
  monthly=[{kd: len(k(kd,[m])) for kd in ("매매","전세","월세")} for m in MONTHS],
)
S["ratio"] = round(S["jn_med"] / S["sale_med"] * 100)
if __name__ == "__main__":
    print(json.dumps(S, ensure_ascii=False, indent=1))


# ---- 앞 3개월(6~8월) vs 뒤 3개월(9~11월) 비교용 ----
def _blk(ms):
    s = [r["val"] for r in k("매매", ms)]; j = k("전세", ms)
    jn = [r["val"] for r in j if r["status"] != "갱신"]; jr = [r["val"] for r in j if r["status"] == "갱신"]
    w = k("월세", ms); w3 = [r["rent"] for r in w if r["status"] != "갱신" and r["dep"] == 3000]
    return dict(total=len([r for r in R if r["date"][:7] in ms]), sale=len(s), sale_med=st.median(s), sale_max=max(s),
                jeon=len(j), jeon_new=len(jn), jeon_renew=len(jr), jeon_new_med=st.median(jn), jeon_renew_med=st.median(jr),
                wol=len(w), wol3=sorted(w3), wol3_med=round(st.median(w3)))
A = _blk(MONTHS[:3]); B = _blk(MONTHS[3:])
TOP = max(k("매매", MONTHS[3:]), key=lambda r: (r["val"], r["date"]))
