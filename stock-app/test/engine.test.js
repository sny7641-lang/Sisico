const test = require('node:test');
const assert = require('node:assert');
const E = require('../www/engine.js');
const Demo = require('../www/demo.js');

const cfg = () => structuredClone(E.DEFAULTS);
const stock = price => ({ code: 'A', name: 'A', sector: 's', price, prevClose: 1150, prevHigh: 1200, amount: 100,
  days: [{ o: 1000, c: 1000, h: 1010, l: 990, a: 10 }, { o: 1000, c: 1200, h: 1210, l: 980, a: 900 }] });

test('기준봉으로 매수 구간을 계산한다', () => {
  assert.deepStrictEqual(E.zoneOf(stock(1150), cfg()), { lo: 1080, hi: 1120, target: 1254, stop: 980, manual: false });
});

test('접근 → 진입 → 목표를 한 번씩 알린다', () => {
  const c = cfg(), m = {};
  const step = p => E.detect([stock(p)], c, m).map(a => a.type);
  assert.deepStrictEqual(step(1180), []);
  assert.deepStrictEqual(step(1130), ['near']);
  assert.deepStrictEqual(step(1100), ['in']);
  assert.deepStrictEqual(step(1100), []);
  assert.deepStrictEqual(step(1260), ['hit']);
});

test('구간에 온 적 없는 종목의 목표 도달은 알리지 않는다', () => {
  const c = cfg(), m = {};
  E.detect([stock(1180)], c, m);
  assert.deepStrictEqual(E.detect([stock(1300)], c, m), []);
});

test('연습 데이터로 주도주·섹터·구간이 나온다', () => {
  const s = Demo.create().snapshot().stocks, c = cfg();
  assert.ok(E.sectors(s, c).length >= 5);
  assert.ok(s.filter(x => E.zoneOf(x, c)).length >= 5);
  assert.ok(Array.isArray(E.leaders(s, c)));
});

test('경계에서 오르내려도 같은 알림은 10분 안에 반복하지 않는다', () => {
  const c = cfg(), m = {};
  const step = (p, t) => E.detect([stock(p)], c, m, t).map(a => a.type);
  step(1180, 0);
  assert.deepStrictEqual(step(1100, 1000), ['in']);
  step(1180, 2000);
  assert.deepStrictEqual(step(1100, 3000), []);
  step(1180, 4000);
  assert.deepStrictEqual(step(1100, 700000), ['in']);
});
