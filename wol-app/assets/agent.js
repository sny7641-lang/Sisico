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

  var m = modal();
  var a = cfg.action;

  if (a === 'state') {
    // 로그인 직후 알림창은 보안코드 창 위에 뜨므로 먼저 확인
    if (body.indexOf('비정상 종료') >= 0 && byText('확인')) return { s: 'notice' };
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
    if (body.indexOf('Wake on LAN') >= 0) return { s: 'detail' };
    var pw = all('input[type=password]').filter(shown)[0];
    if (pw && byText('로그인')) return { s: 'login' };
    if (body.indexOf('연결된 공유기') >= 0 || body.indexOf('네트워크 관리자') >= 0 && !pw && body.indexOf('암호를 입력') < 0) return { s: 'inside' };
    return { s: 'unknown' };
  }

  if (a === 'ok') { var k = byText('확인'); if (k) k.click(); return !!k; }

  if (a === 'logout') {        // 로그아웃 글자가 없으면 오른쪽 위 사람 모양을 눌러 메뉴를 연다
    var out2 = byText('로그아웃') || byText('로그아웃', true);
    if (out2) { out2.click(); return 'clicked'; }
    window.scrollTo(0, 0);
    var head = byText('네트워크 관리자', true) || byText('U+네트워크 관리자', true);
    var hy = head ? head.getBoundingClientRect().top + head.getBoundingClientRect().height / 2 : 30;
    var icon = document.elementFromPoint(window.innerWidth * 0.9, hy);
    if (icon) icon.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    return 'menu';
  }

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

  if (a === 'goDetail') {      // 메뉴 → 고급 설정 → 세부 설정
    var d = byText('세부 설정');
    if (d) { d.click(); return 'detail'; }
    var adv = byText('고급 설정');
    if (adv) { adv.click(); return 'advanced'; }
    var logo = byText('네트워크 관리자', true) || byText('U+네트워크 관리자', true);
    var y = logo ? logo.getBoundingClientRect().top + logo.getBoundingClientRect().height / 2 : 30;
    var hit = document.elementFromPoint(25, y);
    if (hit) hit.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    return 'menu';
  }

  if (a === 'wake') {          // PC 이름이 있는 줄을 체크하고 'PC 켜기'
    var rows = all('tr,li,[role=row]').filter(function (e) { return norm(e.innerText).indexOf(cfg.pcName) >= 0; });
    if (!rows.length) return 'norow';
    var row = rows[0];
    var box = row.querySelector('input[type=checkbox],[role=checkbox]');
    var target = box || (row.firstElementChild && (row.firstElementChild.querySelector('label,button,span,i,div') || row.firstElementChild));
    if (!target) return 'nobox';
    var checked = box ? (box.checked || box.getAttribute('aria-checked') === 'true') : row.getAttribute('data-pcon') === '1';
    if (!checked) {
      target.scrollIntoView({ block: 'center' });
      target.click(); row.setAttribute('data-pcon', '1');
      return 'checking';
    }
    var btn = byText('PC 켜기');
    if (!btn) return 'nobutton';
    var holder = btn.closest('button') || btn;
    if (holder.disabled || holder.getAttribute('aria-disabled') === 'true') return 'disabled';
    holder.click();
    return 'sent';
  }

  if (a === 'confirm') {       // 누른 뒤 뜨는 확인창
    var c = byText('확인');
    var box2 = c && c.parentElement && c.parentElement.parentElement;
    var msg = box2 ? norm(box2.innerText).slice(0, 80) : '';
    if (c) c.click();
    return msg;
  }
  return null;
})
