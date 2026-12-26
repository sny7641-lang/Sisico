/* global Engine, Demo */
const E = Engine, $ = id => document.getElementById(id);
const esc = v => String(v).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const won = n => Math.round(n).toLocaleString('ko-KR');
const pct = r => `<span class="${r >= 0 ? 'u' : 'd'}">${r >= 0 ? '+' : ''}${r.toFixed(2)}%</span>`;
const LABEL = { near: '접근', in: '진입', hit: '목표', out: '이탈', cond: '조건' };
const TITLES = { home: '오늘의 주도', rank: '실시간 순위', search: '조건 검색', alert: '매매 알림', settings: '설정', detail: '종목 상세' };

const load = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
const save = (k, v) => localStorage.setItem(k, JSON.stringify(v));
const saved = load('cfg', {});
const cfg = { ...structuredClone(E.DEFAULTS), ...saved,
  zone: { ...E.DEFAULTS.zone, ...saved.zone }, alerts: { ...E.DEFAULTS.alerts, ...saved.alerts } };
let alerts = load('alerts', []), memory = {}, data = null, screen = 'home', tab = { rank: 'amount', alert: 'all' }, picked = null, timer = 0, run = 0;
const demo = Demo.create();
const saveCfg = () => save('cfg', cfg);
const native = () => window.Capacitor?.Plugins?.LocalNotifications;

async function fetchSnapshot() {
  if (cfg.source === 'demo') return demo.snapshot();
  let base = cfg.server.trim().replace(/\/+$/, '');
  if (!base) throw new Error('설정에 사무실 PC 주소를 넣어주세요');
  if (!/^https?:\/\//.test(base)) base = 'http://' + base;
  const res = await fetch(base + '/snapshot', { headers: { 'x-token': cfg.token.trim() }, signal: AbortSignal.timeout(8000) });
  if (res.status === 401) throw new Error('접속키가 다릅니다');
  if (!res.ok) throw new Error('PC 서버 오류 ' + res.status);
  return res.json();
}

async function tick() {
  const mine = ++run;
  clearTimeout(timer);
  try {
    const snap = await fetchSnapshot();
    if (mine !== run) return;
    data = snap;
    notify(E.detect(data.stocks, cfg, memory));
    $('status').textContent = (cfg.source === 'pc' ? (data.demo ? 'PC 연습 ' : 'PC 실시간 ') : '연습 데이터 ') + new Date(data.time).toTimeString().slice(0, 8);
    if (screen !== 'settings') render();
  } catch (e) {
    if (mine !== run) return;
    $('status').textContent = '연결 끊김';
    toast(e.name === 'TimeoutError' || e instanceof TypeError ? '사무실 PC에 연결할 수 없습니다' : e.message);
  }
  timer = setTimeout(tick, Math.max(2, cfg.interval) * 1000);
}

function toast(msg) {
  const t = $('toast');
  t.textContent = msg; t.style.display = 'block';
  clearTimeout(toast.t); toast.t = setTimeout(() => t.style.display = 'none', 3500);
}

function notify(list) {
  if (!list.length) return;
  const text = a => `${LABEL[a.type]}${a.cond ? ' · ' + a.cond : ''} · ${won(a.price)}원`;
  alerts = [...list.map(a => ({ ...a, time: Date.now(), text: text(a) })), ...alerts].slice(0, 200);
  save('alerts', alerts);
  toast(`${list[0].name} ${text(list[0])}${list.length > 1 ? ` 외 ${list.length - 1}건` : ''}`);
  native()?.schedule({ notifications: list.slice(0, 5).map((a, i) => ({
    id: (Date.now() % 1e8) * 10 + i, title: a.name, body: text(a) })) }).catch(() => {});
}

const stockRow = (s, i, extra) => `<div class="row" data-code="${esc(s.code)}">${i === null ? '' : `<span class="no">${i + 1}</span>`}<div class="n"><b>${esc(s.name)}</b><div class="m">${esc(s.sector)}</div></div><div class="r"><b>${won(s.price)}</b><div>${pct(E.rate(s))}</div></div><div class="r" style="width:66px">${extra ?? won(s.amount) + '억'}</div></div>`;
const card = (rows, empty) => `<div class="card">${rows.length ? rows.join('') : `<div class="empty">${empty}</div>`}</div>`;
const tabs = (key, list) => `<div class="tabs">${list.map(([v, t]) => `<button data-tab="${key}" data-v="${v}" class="${tab[key] === v ? 'on' : ''}">${t}</button>`).join('')}</div>`;

const views = {
  home() {
    const sec = E.sectors(data.stocks, cfg), top = E.leaders(data.stocks, cfg).slice(0, cfg.leaderCount);
    return `<div class="idx">${data.indices.map(x => `<div class="card"><span class="m">${esc(x.name)}</span><b>${x.value.toLocaleString()}</b>${pct(x.rate)}</div>`).join('')}</div>
    <h2><span>주도섹터</span><span>거래대금·상승률·오른 종목</span></h2>${card(sec.slice(0, 5).map((s, i) => `<div class="row"><span class="no">${i + 1}</span><div class="n"><b>${esc(s.name)}</b> <span class="m">오른 종목 ${s.up}/${s.count}</span><div class="bar"><i style="${s.rate < 0 ? 'background:#4c8dff;' : ''}width:${Math.round(s.score / Math.max(0.01, sec[0].score) * 100)}%"></i></div></div><div class="r">${pct(s.rate)}<div class="m">${won(s.amount)}억</div></div></div>`), '섹터가 없습니다')}
    <h2><span>주도주 TOP ${cfg.leaderCount}</span><span>${cfg.leaderMinAmount}억·${cfg.leaderMinRate}% 이상</span></h2>${card(top.map((s, i) => stockRow(s, i)), '기준을 넘는 종목이 없습니다')}`;
  },
  rank() {
    return tabs('rank', [['amount', '거래대금'], ['rate', '상승률']]) + card(E.rank(data.stocks, tab.rank).slice(0, 30).map((s, i) => stockRow(s, i)), '종목이 없습니다');
  },
  search() {
    return cfg.conditions.map(c => {
      const found = E.rank(data.stocks.filter(s => E.matches(s, c)), 'amount');
      return `<h2><span>${esc(c.name)}</span><span>${found.length}건</span></h2>${card(found.map(s => stockRow(s, null)), '지금 들어온 종목이 없습니다')}`;
    }).join('') || '<div class="empty">설정에서 조건식을 추가하세요</div>';
  },
  alert() {
    const list = alerts.filter(a => tab.alert === 'all' || a.type === tab.alert);
    return tabs('alert', [['all', '전체'], ...Object.entries(LABEL)]) + card(list.map(a => `<div class="row" data-code="${esc(a.code)}"><span class="tag ${a.type}">${LABEL[a.type]}</span><div class="n"><b>${esc(a.name)}</b><div class="m">${esc(a.text)}</div></div><span class="m">${new Date(a.time).toTimeString().slice(0, 5)}</span></div>`), '알림이 아직 없습니다') + (alerts.length ? '<button class="btn" data-act="clear">알림 지우기</button>' : '');
  },
  detail() {
    const s = data.stocks.find(x => x.code === picked);
    if (!s) return '<div class="empty">종목을 찾을 수 없습니다</div>';
    const z = E.zoneOf(s, cfg);
    const inp = (k, t) => `<label>${t}<input type="number" id="z_${k}" value="${z ? z[k] : ''}"></label>`;
    return `<div style="padding:4px"><span class="m">${esc(s.name)} · ${esc(s.sector)}</span><div style="font-size:26px;font-weight:700">${won(s.price)} <small style="font-size:14px">${pct(E.rate(s))}</small></div></div>
    <div class="card" style="padding:8px">${chart(s, z)}</div>
    <h2><span>내 매매 구간</span><span>${!z ? '기준봉 없음' : z.manual ? '직접 설정' : '자동 계산'}</span></h2>
    <div class="card">${inp('target', '목표가')}${inp('hi', '매수 관심 위')}${inp('lo', '매수 관심 아래')}${inp('stop', '이탈 기준')}</div>
    <button class="btn main" data-act="zone">이 값으로 저장</button>${z?.manual ? '<button class="btn" data-act="zoneReset">자동 계산으로 되돌리기</button>' : ''}`;
  },
  settings() {
    const num = (path, t) => `<label>${t}<input type="number" step="any" data-cfg="${path}" value="${path.split('.').reduce((o, k) => o[k], cfg)}"></label>`;
    const chk = (path, t) => `<label>${t}<input type="checkbox" data-cfg="${path}" ${path.split('.').reduce((o, k) => o[k], cfg) ? 'checked' : ''}></label>`;
    const txt = (path, t, ph, type = 'text') => `<label>${t}<input class="wide" type="${type}" data-cfg="${path}" value="${esc(cfg[path])}" placeholder="${ph}"></label>`;
    return `<h2>데이터</h2><div class="card"><label>받는 곳<select data-cfg="source"><option value="demo" ${cfg.source === 'demo' ? 'selected' : ''}>연습 데이터</option><option value="pc" ${cfg.source === 'pc' ? 'selected' : ''}>사무실 PC</option></select></label>${txt('server', 'PC 주소', '100.x.x.x:8787')}${txt('token', '접속키', 'PC 화면에 표시', 'password')}${num('interval', '새로고침(초)')}</div>
    <h2>주도주 기준</h2><div class="card">${num('leaderMinAmount', '최소 거래대금(억)')}${num('leaderMinRate', '최소 상승률(%)')}${num('amountWeight', '거래대금 비중(0~100)')}${num('leaderCount', '홈에 표시할 개수')}${num('sectorMinStocks', '섹터 최소 종목 수')}</div>
    <h2>매수 관심 구간 (기준봉)</h2><div class="card">${num('zone.baseDays', '최근 며칠에서 찾기')}${num('zone.baseRate', '기준봉 상승률(%)')}${num('zone.baseAmount', '기준봉 거래대금(억)')}${num('zone.fromPct', '구간 아래(몸통 %)')}${num('zone.toPct', '구간 위(몸통 %)')}${num('zone.targetPct', '목표(구간 위 +%)')}${num('zone.nearPct', '접근 알림(%)')}</div>
    ${cfg.conditions.map((c, i) => `<h2><span>조건식 ${i + 1}</span><span data-del="${i}">삭제</span></h2><div class="card"><label>이름<input class="wide" data-cfg="conditions.${i}.name" value="${esc(c.name)}"></label>${num(`conditions.${i}.minAmount`, '거래대금(억) 이상')}${num(`conditions.${i}.minRate`, '등락률(%) 이상')}${chk(`conditions.${i}.breakPrevHigh`, '전일 고가 돌파')}${num(`conditions.${i}.minPrice`, '최저 가격(0=제한 없음)')}${num(`conditions.${i}.maxPrice`, '최고 가격(0=제한 없음)')}</div>`).join('')}
    <button class="btn" data-act="addCond">조건식 추가</button>
    <h2>알림</h2><div class="card">${Object.entries(LABEL).map(([k, v]) => chk('alerts.' + k, v + ' 알림')).join('')}</div>`;
  }
};

function chart(s, z) {
  const d = [...s.days.slice(-24), { o: s.prevClose, c: s.price, h: Math.max(s.prevClose, s.price), l: Math.min(s.prevClose, s.price) }];
  const vals = d.flatMap(k => [k.h, k.l]).concat(z ? [z.target, z.stop] : []);
  const max = Math.max(...vals), min = Math.min(...vals), y = v => 210 - (v - min) / (max - min || 1) * 200;
  let g = '';
  if (z) {
    g += `<rect x="0" y="${y(z.hi)}" width="375" height="${Math.max(1, y(z.lo) - y(z.hi))}" fill="#f2b84b33"/>`;
    for (const [v, c] of [[z.target, '#4ade80'], [z.stop, '#4c8dff']]) g += `<line x1="0" x2="375" y1="${y(v)}" y2="${y(v)}" stroke="${c}" stroke-dasharray="4 4"/>`;
  }
  d.forEach((k, i) => {
    const x = i * 15 + 2, c = k.c >= k.o ? '#ff5a5f' : '#4c8dff';
    g += `<line x1="${x + 5}" x2="${x + 5}" y1="${y(k.h)}" y2="${y(k.l)}" stroke="${c}"/><rect x="${x}" y="${y(Math.max(k.o, k.c))}" width="10" height="${Math.max(1.5, Math.abs(y(k.o) - y(k.c)))}" fill="${c}"/>`;
  });
  return `<svg viewBox="0 0 375 220">${g}</svg>`;
}

function render(top) {
  $('title').textContent = TITLES[screen];
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('on', b.dataset.s === screen));
  // 입력 중에는 새 시세로 화면을 덮어쓰지 않는다
  if (!top && document.activeElement?.tagName === 'INPUT') return;
  const y = $('view').scrollTop;
  $('view').innerHTML = screen === 'settings' || data ? views[screen]() : '<div class="empty">불러오는 중</div>';
  $('view').scrollTop = top ? 0 : y;
}

// 시세를 덮어쓰면 상세 화면 입력값이 사라지므로, 고치는 동안에는 갱신을 멈춘다
let editing = false;
const baseRender = render;
render = top => { if (top) editing = false; if (!editing) baseRender(top); };

function go(s) { screen = s; render(true); }
const reset = () => { memory = {}; data = null; tick(); };

document.addEventListener('click', e => {
  const t = e.target.closest('[data-s],[data-tab],[data-code],[data-act],[data-del]');
  if (!t) return;
  if (t.dataset.s) return go(t.dataset.s);
  if (t.dataset.tab) { tab[t.dataset.tab] = t.dataset.v; return render(); }
  if (t.dataset.code) { picked = t.dataset.code; return go('detail'); }
  if (t.dataset.del !== undefined) { cfg.conditions.splice(Number(t.dataset.del), 1); saveCfg(); return render(true); }
  const act = t.dataset.act;
  if (act === 'clear') { alerts = []; save('alerts', alerts); }
  if (act === 'addCond') { cfg.conditions.push({ name: `조건식 ${cfg.conditions.length + 1}`, minAmount: 300, minRate: 5, breakPrevHigh: false, minPrice: 0, maxPrice: 0 }); saveCfg(); }
  if (act === 'zone') {
    const v = Object.fromEntries(['target', 'hi', 'lo', 'stop'].map(k => [k, Number($('z_' + k).value)]));
    if (!(v.stop > 0 && v.stop <= v.lo && v.lo <= v.hi && v.hi < v.target)) return toast('이탈 ≤ 아래 ≤ 위 < 목표 순서로 넣어주세요');
    cfg.manual[picked] = v; delete memory[picked]; saveCfg(); toast('저장했습니다');
  }
  if (act === 'zoneReset') { delete cfg.manual[picked]; delete memory[picked]; saveCfg(); }
  render(true);
});

document.addEventListener('input', () => { if (screen === 'detail') editing = true; });
document.addEventListener('change', e => {
  const el = e.target, path = el.dataset.cfg;
  if (!path) return;
  const keys = path.split('.'), last = keys.pop(), obj = keys.reduce((o, k) => o[k], cfg);
  obj[last] = el.type === 'checkbox' ? el.checked : el.type === 'number' ? Number(el.value) || 0 : el.value;
  saveCfg();
  if (['source', 'server', 'token'].includes(path)) reset(); else memory = {};
});

native()?.requestPermissions().catch(() => {});
document.addEventListener('visibilitychange', () => { if (!document.hidden) tick(); });
go('home');
tick();
