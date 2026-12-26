// 주도주·주도섹터·조건검색·매매구간 계산 (화면과 무관한 순수 함수)
(function (root) {
  const DEFAULTS = {
    source: 'demo', server: '', token: '', interval: 5,
    leaderMinAmount: 300, leaderMinRate: 3, amountWeight: 50, leaderCount: 5,
    sectorMinStocks: 3,
    conditions: [{ name: '거래대금 돌파', minAmount: 300, minRate: 5, breakPrevHigh: true, minPrice: 0, maxPrice: 0 }],
    zone: { baseDays: 20, baseRate: 10, baseAmount: 500, fromPct: 40, toPct: 60, targetPct: 12, nearPct: 1.5 },
    manual: {},
    alerts: { near: true, in: true, hit: true, out: true, cond: true }
  };

  const rate = s => (s.price / s.prevClose - 1) * 100;

  function rank(stocks, key) {
    return [...stocks].sort((a, b) => key === 'amount' ? b.amount - a.amount : rate(b) - rate(a));
  }

  // 점수 = 거래대금·상승률을 후보 안에서 각각 0~1로 맞춘 뒤 비중대로 더한 값
  function leaders(stocks, cfg) {
    const c = stocks.filter(s => s.amount >= cfg.leaderMinAmount && rate(s) >= cfg.leaderMinRate);
    const maxA = Math.max(1, ...c.map(s => s.amount)), maxR = Math.max(0.01, ...c.map(rate));
    const w = cfg.amountWeight / 100;
    return c.map(s => ({ ...s, score: w * s.amount / maxA + (1 - w) * rate(s) / maxR }))
      .sort((a, b) => b.score - a.score);
  }

  function sectors(stocks, cfg) {
    const m = new Map();
    for (const s of stocks) {
      if (!m.has(s.sector)) m.set(s.sector, []);
      m.get(s.sector).push(s);
    }
    const list = [...m].filter(([, v]) => v.length >= cfg.sectorMinStocks).map(([name, v]) => ({
      name, count: v.length,
      up: v.filter(s => rate(s) > 0).length,
      amount: v.reduce((a, s) => a + s.amount, 0),
      rate: v.reduce((a, s) => a + rate(s), 0) / v.length
    }));
    const maxA = Math.max(1, ...list.map(x => x.amount)), maxR = Math.max(0.01, ...list.map(x => x.rate));
    return list.map(x => ({ ...x, score: 0.4 * x.amount / maxA + 0.4 * Math.max(0, x.rate) / maxR + 0.2 * x.up / x.count }))
      .sort((a, b) => b.score - a.score);
  }

  function matches(s, c) {
    return s.amount >= c.minAmount && rate(s) >= c.minRate &&
      (!c.breakPrevHigh || s.price > s.prevHigh) &&
      (!c.minPrice || s.price >= c.minPrice) && (!c.maxPrice || s.price <= c.maxPrice);
  }

  // 기준봉: 최근 baseDays일 안에서 상승률·거래대금을 넘긴 가장 최근 양봉
  function zoneOf(s, cfg) {
    const man = cfg.manual[s.code];
    if (man) return { lo: man.lo, hi: man.hi, target: man.target, stop: man.stop, manual: true };
    const z = cfg.zone, d = s.days || [];
    for (let i = d.length - 1; i >= Math.max(1, d.length - z.baseDays); i--) {
      const k = d[i], up = (k.c / d[i - 1].c - 1) * 100;
      if (up >= z.baseRate && k.a >= z.baseAmount && k.c > k.o) {
        const at = p => Math.round(k.o + (k.c - k.o) * p / 100);
        const hi = at(Math.max(z.fromPct, z.toPct));
        return { lo: at(Math.min(z.fromPct, z.toPct)), hi, target: Math.round(hi * (1 + z.targetPct / 100)), stop: k.l, manual: false };
      }
    }
    return null;
  }

  function stateOf(price, z, nearPct) {
    if (price >= z.target) return 'hit';
    if (price < z.stop) return 'out';
    if (price >= z.lo && price <= z.hi) return 'in';
    if (price > z.hi && price <= z.hi * (1 + nearPct / 100)) return 'near';
    return 'idle';
  }

  // memory를 갱신하고 새로 생긴 알림만 돌려준다. 첫 수신은 기준만 잡는다.
  // 목표·이탈은 접근/진입이 있었던 종목이나 직접 설정한 종목에만 알린다.
  // 같은 종목의 같은 알림은 10분 안에 다시 보내지 않는다 (경계에서 가격이 오르내리는 경우)
  function detect(stocks, cfg, memory, now = Date.now()) {
    const sent = memory.sent || (memory.sent = {});
    return changes(stocks, cfg, memory).filter(a => {
      const k = [a.code, a.type, a.cond || ''].join('|');
      if (k in sent && now - sent[k] < 600000) return false;
      sent[k] = now;
      return true;
    });
  }

  function changes(stocks, cfg, memory) {
    const out = [], first = !memory.ready;
    for (const s of stocks) {
      const m = memory[s.code] || (memory[s.code] = { state: null, armed: false, conds: [] });
      const z = zoneOf(s, cfg);
      if (z) {
        const st = stateOf(s.price, z, cfg.zone.nearPct);
        const relevant = st === 'near' || st === 'in' || m.armed || z.manual;
        if (!first && m.state && st !== m.state && st !== 'idle' && relevant && cfg.alerts[st])
          out.push({ type: st, code: s.code, name: s.name, price: s.price });
        if (st === 'near' || st === 'in') m.armed = true;
        if (st === 'hit' || st === 'out') m.armed = false;
        m.state = st;
      }
      const now = cfg.conditions.filter(c => matches(s, c)).map(c => c.name);
      if (!first && cfg.alerts.cond)
        for (const n of now) if (!m.conds.includes(n)) out.push({ type: 'cond', code: s.code, name: s.name, price: s.price, cond: n });
      m.conds = now;
    }
    memory.ready = true;
    return out;
  }

  const api = { DEFAULTS, rate, rank, leaders, sectors, matches, zoneOf, stateOf, detect };
  if (typeof module !== 'undefined') module.exports = api; else root.Engine = api;
})(this);
