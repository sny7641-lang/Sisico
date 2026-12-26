// 연습용 가짜 시세. 종목명은 모두 지어낸 것이다.
(function (root) {
  const SECTORS = {
    '반도체': ['가온전자', '다온칩스', '미르테크', '새빛세미콘', '아람반도체', '누리회로'],
    '로봇': ['한빛로보틱스', '도담기계', '마루오토', '솔찬모션', '라온서보'],
    '2차전지': ['누리머티리얼', '해든셀', '푸른에너텍', '온빛소재', '그린누리'],
    '바이오': ['새솔바이오', '이든제약', '참누리셀', '다솜진단', '윤슬랩'],
    '조선': ['해온중공업', '바다엔진', '물결테크'],
    'AI': ['도담소프트', '슬기데이터', '아라클라우드', '별솔넷']
  };
  function create(random = Math.random) {
    let seed = 7;
    const fixed = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
    const stocks = [];
    let i = 0;
    for (const [sector, names] of Object.entries(SECTORS)) for (const name of names) {
      let c = Math.round(5000 + fixed() * 60000);
      const days = [], burst = i % 3 === 0 ? 30 - 3 - (i % 8) : -1;
      for (let d = 0; d < 30; d++) {
        const o = c, up = d === burst ? 0.13 + fixed() * 0.08 : (fixed() - 0.5) * 0.04;
        c = Math.round(o * (1 + up));
        days.push({ o, c, h: Math.round(Math.max(o, c) * 1.012), l: Math.round(Math.min(o, c) * 0.988),
          a: d === burst ? Math.round(600 + fixed() * 1500) : Math.round(40 + fixed() * 250) });
      }
      // 기준봉이 있는 종목은 눌림 구간 근처에서 시작
      let price = c;
      if (burst >= 0) { const k = days[burst]; price = Math.round(k.o + (k.c - k.o) * (0.55 + fixed() * 0.2)); }
      // 일부 종목은 오늘 강하게 오르는 상태로 둔다
      let amount = Math.round(50 + fixed() * 700);
      if (burst < 0 && i % 2 === 1) { price = Math.round(c * (1.04 + fixed() * 0.14)); amount = Math.round(350 + fixed() * 1800); }
      stocks.push({ code: 'D' + String(++i).padStart(5, '0'), name, sector, days,
        prevClose: c, prevHigh: days[29].h, price, amount });
    }
    return {
      snapshot() {
        for (const s of stocks) {
          const r = s.price / s.prevClose - 1;
          s.price = Math.max(100, Math.round(s.price * (1 + (random() - 0.48 - r * 0.02) * 0.012)));
          s.amount += Math.round(random() * 12);
        }
        return { time: Date.now(), demo: true, indices: [
          { name: '코스피', value: 2914.2, rate: 0.82 }, { name: '코스닥', value: 861.45, rate: -0.31 }
        ], stocks: stocks.map(s => ({ ...s })) };
      }
    };
  }
  const api = { create };
  if (typeof module !== 'undefined') module.exports = api; else root.Demo = api;
})(this);
