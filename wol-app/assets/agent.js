(function (cfg) {
  var norm = function (s) { return (s || '').replace(/\s+/g, ' ').trim(); };
  var shown = function (e) {
    var r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
  };
  var all = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  var byText = function (t, anyHidden, root) {
    var list = all('button,a,li,span,div,p,label,input[type=button],input[type=submit]', root).filter(function (e) {
      return norm(e.value && e.tagName === 'INPUT' ? e.value : e.textContent) === t && (anyHidden || shown(e));
    });
    return list.length ? list[list.length - 1] : null;
  };
  var setValue = function (input, v) {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, v);
    ['input', 'change', 'keyup'].forEach(function (n) { input.dispatchEvent(new Event(n, { bubbles: true })); });
  };
  var body = norm(document.body && document.body.innerText);

  // 보안코드 창: '보안코드' 안내와 '취소' 버튼을 함께 품은 가장 작은 상자
  var modal = function () {
    var c = all('div,section,form,dialog').filter(function (e) {
      var t = norm(e.innerText);
      return shown(e) && /보안\s?코드 ?6 ?자리/.test(t) && t.indexOf('취소') >= 0;
    });
    c.sort(function (a, b) { return a.innerText.length - b.innerText.length; });
    return c[0] || null;
  };
  var captchaInputs = function (m) {
    return all('input', m).filter(function (i) { return !/button|submit|checkbox|radio|hidden/.test(i.type); });
  };

  // 아래 동작들은 누를 위치(tap)를 돌려주고, 앱이 그 자리를 손가락처럼 터치한다.
  var W = window.innerWidth;
  var at = function (x, y, what) { return { r: what, tap: [x, y], w: W }; };
  var center = function (e) { var r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; };
  // 화면 안에 실제로 보이고 다른 것에 가려지지 않은 글자만 (옆에 숨은 메뉴 제외)
  var onScreen = function (t) {
    var list = all('button,a,li,span,div,p,label').filter(function (e) {
      if (norm(e.textContent) !== t || !shown(e)) return false;
      var c = center(e);
      if (c[0] < 0 || c[1] < 0 || c[0] >= W || c[1] >= window.innerHeight) return false;
      var hit = document.elementFromPoint(c[0], c[1]);
      return !!hit && (hit === e || e.contains(hit) || hit.contains(e) && norm(hit.textContent) === t);
    });
    return list.length ? list[list.length - 1] : null;
  };
  var tapText = function (t, what) { var e = onScreen(t); if (!e) return null; var c = center(e); return at(c[0], c[1], what); };
  var m = modal();
  var a = cfg.action;

  if (a === 'state') {
    // 닫힌 알림창이 화면 밖/투명하게 남아 있을 수 있어, 실제로 보이는 '확인'만 인정
    if (onScreen('확인')) {
      if (body.indexOf('다른 사용자') >= 0) return { s: 'busy' };
      if (body.indexOf('비정상 종료') >= 0) return { s: 'notice' };
    }
    if (body.indexOf('Wake on LAN') >= 0) return { s: 'detail' };
    if (body.indexOf('연결된 공유기') >= 0) return { s: 'inside' };
    if (m) {
      var pics = all('img,canvas', m).filter(function (e) { var r = e.getBoundingClientRect(); return shown(e) && r.width > 80 && r.height > 30; });
      var out = { s: 'captcha' };
      if (pics[0]) {
        var p = pics[0], r = p.getBoundingClientRect();
        out.rect = [r.left, r.top, r.width, r.height, window.innerWidth];
        try {
          var cv = document.createElement('canvas');
          cv.width = p.naturalWidth || p.width; cv.height = p.naturalHeight || p.height;
          var g = cv.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, cv.width, cv.height); g.drawImage(p, 0, 0);
          out.img = cv.toDataURL('image/png');
        } catch (e) {}
      }
      return out;
    }
    var pw = all('input[type=password]').filter(shown)[0];
    if (pw && byText('로그인')) return { s: 'login' };
    if (body.indexOf('연결된 공유기') >= 0 || body.indexOf('네트워크 관리자') >= 0 && !pw && body.indexOf('암호를 입력') < 0) return { s: 'inside' };
    return { s: 'unknown' };
  }

  if (a === 'ok') return tapText('확인', '확인');

  if (a === 'login') {
    var p2 = all('input[type=password]').filter(shown)[0], b = byText('로그인');
    if (!p2 || !b) return false;
    setValue(p2, cfg.password);
    setTimeout(function () { b.click(); }, 300);
    return true;
  }

  if (a === 'focusCaptcha') {
    if (!m) return false;
    var f = captchaInputs(m);
    f.forEach(function (i) { setValue(i, ''); });
    if (f[0]) { f[0].focus(); f[0].click(); }
    return f.length > 0;
  }
  if (a === 'fillCaptcha') {   // 자판 입력이 안 먹었을 때만 값을 직접 채움
    if (!m) return false;
    var f2 = captchaInputs(m);
    var typed = f2.map(function (i) { return i.value; }).join('');
    if (typed !== cfg.code) {
      if (f2.length >= cfg.code.length) f2.slice(0, cfg.code.length).forEach(function (i, n) { setValue(i, cfg.code[n]); });
      else if (f2[0]) setValue(f2[0], cfg.code);
    }
    return true;
  }
  if (a === 'submitCaptcha') { if (!m) return false; var ok = byText('로그인', false, m); if (ok) ok.click(); return !!ok; }
  if (a === 'newCaptcha') { var n = byText('새 보안코드 받기'); if (n) n.click(); return !!n; }

  // 위치는 화면 폭에 대한 비율 (GAPD-7500 관리 화면 캡처 기준)
  var spot = function (p) { return at(W * p[1], W * p[2], p[0]); };
  var n = Number(cfg.code) || 0;

  if (a === 'goDetail') {      // 삼선 → 고급 설정 → 세부 설정
    return spot([['삼선 메뉴', 0.058, 0.058], ['고급 설정', 0.426, 0.182], ['세부 설정', 0.10, 0.973]][n % 3]);
  }

  if (a === 'logout') {        // 사람 모양 → 로그아웃
    return spot([['사람 모양', 0.898, 0.058], ['로그아웃', 0.76, 0.281]][n % 2]);
  }

  if (a === 'wake') {          // PC 이름이 있는 줄을 체크하고 'PC 켜기'
    var rows = all('tr,li,[role=row]').filter(function (e) { return norm(e.innerText).indexOf(cfg.pcName) >= 0; });
    if (!rows.length) return { r: 'PC 이름 줄 없음' };
    var row = rows[0];
    var box = row.querySelector('input[type=checkbox],[role=checkbox]');
    var checked = box ? (box.checked || box.getAttribute('aria-checked') === 'true') : row.getAttribute('data-pcon') === '1';
    if (!checked) {
      var target = box && box.getBoundingClientRect().width > 5 && getComputedStyle(box).opacity !== '0' ? box : row.firstElementChild;
      if (!target) return { r: '체크칸 없음' };
      target.scrollIntoView({ block: 'center' });
      row.setAttribute('data-pcon', '1');
      var c = center(target);
      return at(c[0], c[1], '내PC 체크');
    }
    var btn = byText('PC 켜기');
    if (!btn) return { r: 'PC 켜기 버튼 없음' };
    var holder = btn.closest('button') || btn;
    if (holder.disabled || holder.getAttribute('aria-disabled') === 'true') return { r: 'PC 켜기 버튼 비활성' };
    holder.scrollIntoView({ block: 'center' });
    var b2 = center(holder);
    return at(b2[0], b2[1], 'sent');
  }

  if (a === 'confirm') return tapText('확인', '확인');   // 누른 뒤 확인창이 뜨면 터치

  return null;
})
