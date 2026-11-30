"""인스타 릴스용: 유튜브판 index.html을 받아 내용 전체를 안쪽으로(피드 4:5 안전영역 y285~1635) 옮긴다."""
import pathlib, re
src = (pathlib.Path(__file__).parent / "../hillstate-59b-trade/index.html").read_text()
T = "transform-origin: 50% 0; transform: translateY(108px) scale(.92);"
s = src.replace('style="z-index:2"', f'style="z-index:2; {T}"').replace('style="z-index:5"', f'style="z-index:5; {T}"')
s = s.replace("#logo {{".replace("{{","{"), "#logo {")
s = re.sub(r"#logo \{ position: absolute; right: 36px; top: 178px; width: 170px;", "#logo { position: absolute; right: 60px; top: 300px; width: 150px;", s)
s = s.replace("#foot { position: absolute; left: 0; right: 0; bottom: 0; height: 120px;", "#foot { position: absolute; left: 70px; right: 70px; top: 1515px; height: 104px; border-radius: 24px;")
assert s.count(T) == 7 and "top: 300px" in s and "top: 1515px" in s, "pattern miss"
(pathlib.Path(__file__).parent / "index.html").write_text(s)
