/* Noma nashr referal boti — admin panel (Telegram Mini App).
   Ekranlar: Boshqaruv · Konkurs · E'lon · Sozlamalar (+ kanallar, bot matnlari, adminlar). */
(function () {
  'use strict';

  var tg = window.Telegram && window.Telegram.WebApp;
  var app = document.getElementById('app');
  var S = { screen: 'home' };
  var MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];

  var A = {
    me: null,
    ov: null,      // /api/admin/overview
    act: null,     // /api/admin/activity
    ct: null,      // /api/admin/contest
    ch: null,      // kanallar
    aud: null,     // auditoriyalar
    msg: { segment: 'all', text: '', image: '', buttons: '', source: 'bot' },
    job: null,
    bot: null,     // bot sozlamalari
    texts: null,
    text: null
  };

  // ---------------------------------------------------------------- ikonlar
  function svg(d, w) {
    return '<svg width="' + (w || 18) + '" height="' + (w || 18) + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + d + '</svg>';
  }
  var I = {
    arrow: svg('<path d="M7 17 17 7M8 7h9v9"></path>'),
    back: svg('<path d="m15 18-6-6 6-6"></path>'),
    check: svg('<path d="M20 6 9 17l-5-5"></path>'),
    cross: svg('<path d="M6 6l12 12M18 6 6 18"></path>'),
    plus: svg('<path d="M12 5v14M5 12h14"></path>'),
    minus: svg('<path d="M5 12h14"></path>'),
    grid: svg('<rect x="3" y="3" width="7" height="7" rx="2"></rect><rect x="14" y="3" width="7" height="7" rx="2"></rect><rect x="3" y="14" width="7" height="7" rx="2"></rect><rect x="14" y="14" width="7" height="7" rx="2"></rect>', 20),
    trophy: svg('<path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 21h8M9 17h6"></path>', 20),
    mega: svg('<path d="M3 11v2a1 1 0 0 0 1 1h3l8 5V5L7 10H4a1 1 0 0 0-1 1zM19 9a4 4 0 0 1 0 6"></path>', 20),
    gear: svg('<circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"></path>', 20),
    speaker: svg('<path d="M4 11v2a1 1 0 0 0 1 1h2l5 4V6L7 10H5a1 1 0 0 0-1 1zM16 9a4 4 0 0 1 0 6"></path>'),
    insta: svg('<rect x="3" y="3" width="18" height="18" rx="5"></rect><circle cx="12" cy="12" r="4"></circle><path d="M17.5 6.5h.01"></path>'),
    image: svg('<rect x="3" y="4" width="18" height="16" rx="3"></rect><circle cx="9" cy="10" r="2"></circle><path d="m21 16-5-5-9 9"></path>', 20),
    file: svg('<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M12 18v-6M9 15l3 3 3-3"></path>'),
    dice: svg('<rect x="3" y="3" width="18" height="18" rx="4"></rect><path d="M8 8h.01M16 8h.01M12 12h.01M8 16h.01M16 16h.01"></path>'),
    eye: svg('<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"></path><circle cx="12" cy="12" r="3"></circle>'),
    bolt: svg('<path d="M13 2 4 14h7l-1 8 9-12h-7z"></path>', 20),
    share: svg('<path d="M4 17 10 11l4 4 6-7M14 8h6v6"></path>', 20),
    users: svg('<circle cx="9" cy="8" r="3.5"></circle><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M17 8v6M14 11h6"></path>')
  };

  // ------------------------------------------------------------- yordamchi
  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function num(n) { return String(n == null ? 0 : n).replace(/\B(?=(\d{3})+(?!\d))/g, ' '); }
  function pct(a, b) { return b ? Math.round(a * 100 / b) : 0; }
  function haptic(type) { try { tg.HapticFeedback.notificationOccurred(type); } catch (e) { /* yo'q */ } }
  function tap() { try { tg.HapticFeedback.impactOccurred('light'); } catch (e) { /* yo'q */ } }
  function left(iso) {
    var ms = Math.max(new Date(iso).getTime() - Date.now(), 0);
    var s = Math.floor(ms / 1000), d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
    function p(x) { return (x < 10 ? '0' : '') + x; }
    return (d > 0 ? d + ' kun ' : '') + p(h) + ':' + p(m) + ':' + p(sec);
  }
  // Sana server vaqt mintaqasida ko'rsatiladi: "2026-12-10T20:00..." satridan to'g'ridan-to'g'ri olinadi.
  function dateText(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(iso || '');
    if (!m) return '';
    return (+m[3]) + '-' + MONTHS[+m[2] - 1] + ', ' + m[4] + ':' + m[5];
  }

  function toast(text) {
    var el = document.createElement('div');
    el.className = 'toast pop';
    el.textContent = text;
    document.body.appendChild(el);
    setTimeout(function () { el.remove(); }, 2800);
  }

  function auth() { return { 'Authorization': 'tma ' + (tg ? tg.initData : '') }; }

  function request(path, opts) {
    return fetch(path, opts).then(function (r) {
      return r.json().catch(function () { return { ok: false, message: 'Server javob bermadi.' }; });
    }).catch(function () { return { ok: false, message: "Internet bilan aloqa yo'q." }; });
  }

  function api(path, body) {
    var opts = { headers: auth() };
    if (body !== undefined) {
      opts.method = 'POST';
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    return request(path, opts);
  }

  function confirmBox(text) {
    return new Promise(function (resolve) {
      if (tg && tg.showConfirm && tg.isVersionAtLeast && tg.isVersionAtLeast('6.2')) tg.showConfirm(text, resolve);
      else resolve(window.confirm(text));
    });
  }

  function openLink(url) {
    if (tg && /^https:\/\/t\.me\//.test(url)) tg.openTelegramLink(url);
    else if (tg) tg.openLink(url);
    else window.open(url, '_blank');
  }

  function uploadImage(cb) {
    var input = document.createElement('input');
    input.type = 'file';
    input.accept = 'image/jpeg,image/png,image/webp';
    input.onchange = function () {
      var f = input.files[0];
      if (!f) return;
      if (f.size > 5 * 1024 * 1024) { toast('Rasm 5 MB dan katta.'); return; }
      var fd = new FormData();
      fd.append('file', f, f.name);
      toast('Rasm yuklanmoqda…');
      request('/api/admin/upload', { method: 'POST', headers: auth(), body: fd }).then(function (r) {
        if (!r.ok) { toast(r.message); return; }
        cb(r.url);
      });
    };
    input.click();
  }

  function fatal(text) {
    app.innerHTML = '<div class="screen" style="justify-content:center;align-items:center;text-align:center">' +
      '<div class="ico lg dark">' + I.gear + '</div><h1 class="h-light" style="font-size:28px">' + esc(text) + '</h1></div>';
  }

  function show(screen) {
    S.screen = screen;
    render();
    window.scrollTo(0, 0);
  }

  // Matn yozilayotganda (maydon fokusda) fondagi yangilanishlar (e'lon holati, yuklash) sahifani qayta
  // chizmaydi — aks holda maydon almashib, klaviatura yopilardi. Fokus chiqqach — kechiktirilgani chiziladi.
  var deferred = false;
  function typing() {
    var a = document.activeElement;
    return !!a && app.contains(a) && (a.tagName === 'TEXTAREA' || (a.tagName === 'INPUT' && a.type !== 'file'));
  }

  function rerender() {
    if (typing()) { deferred = true; return; }
    deferred = false;
    var y = window.scrollY;
    render();
    window.scrollTo(0, y);
  }

  // Klaviatura ochiq — pastki menyu matn maydonini yopmasin.
  app.addEventListener('focusin', function () { if (typing()) document.body.classList.add('typing'); });
  app.addEventListener('focusout', function () {
    setTimeout(function () {
      if (typing()) return;
      document.body.classList.remove('typing');
      if (deferred) rerender();
    }, 60);
  });

  function loading() { return '<div class="loader" style="min-height:50vh"><span></span></div>'; }

  var fieldCss = 'width:100%;border:0;outline:none;background:#fff;border-radius:18px;padding:13px 16px;font-size:16px;resize:vertical';
  var inputCss = 'border:0;background:var(--bg);border-radius:12px;padding:8px 10px;font-weight:600;font-size:15px';

  // ------------------------------------------------------------ umumiy qism
  function top() {
    return '<div class="between">' +
      '<span class="brand" style="font-size:12px;color:var(--muted)">Admin panel' + (A.me && A.me.bot ? ' · @' + esc(A.me.bot) : '') + '</span>' +
      '<span class="ico yellow lg" style="font-weight:700;font-size:15px">' + esc(((A.me && A.me.name) || 'A')[0].toUpperCase()) + '</span></div>';
  }

  function nav(active) {
    var items = [['home', I.grid, 'Boshqaruv'], ['contest', I.trophy, 'Konkurs'], ['send', I.mega, "E'lon"], ['settings', I.gear, 'Sozlamalar']];
    return '<nav class="nav" aria-label="Admin menyu">' + items.map(function (it) {
      var on = it[0] === active;
      return '<button data-a="tab" data-to="' + it[0] + '" class="' + (on ? 'on' : '') + '" aria-label="' + it[2] + '"' +
        (on ? ' aria-current="page"' : '') + '>' + it[1] + (on ? it[2] : '') + '</button>';
    }).join('') + '</nav>';
  }

  function backRow(extra) {
    return '<div class="between"><button class="round-btn" data-a="back" aria-label="Orqaga">' + I.back + '</button>' +
      '<div class="row">' + (extra || '') + '</div></div>';
  }

  function stepper(key, value) {
    return '<div class="row" style="gap:6px">' +
      '<button class="round-btn" style="width:36px;height:36px;background:var(--bg)" data-a="step" data-k="' + key + '" data-d="-1" aria-label="Kamaytirish">' + I.minus + '</button>' +
      '<button data-a="num" data-k="' + key + '" class="num-light" style="min-width:40px;text-align:center;font-size:22px;border:0;background:none;cursor:pointer;color:var(--ink)">' + esc(value) + '</button>' +
      '<button class="round-btn" style="width:36px;height:36px;background:var(--bg)" data-a="step" data-k="' + key + '" data-d="1" aria-label="Oshirish">' + I.plus + '</button></div>';
  }

  function toggle(on, act) {
    return '<button data-a="' + act + '" role="switch" aria-checked="' + (on ? 'true' : 'false') + '" style="flex-shrink:0;width:52px;height:30px;border-radius:999px;border:0;cursor:pointer;padding:3px;display:flex;' +
      'justify-content:' + (on ? 'flex-end' : 'flex-start') + ';background:' + (on ? 'var(--accent)' : '#E3E6EB') + '">' +
      '<span style="width:24px;height:24px;border-radius:999px;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.15)"></span></button>';
  }

  function row(label, right, sub) {
    return '<div class="lrow"><span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + label + '</span>' +
      (sub ? '<span class="tiny muted">' + sub + '</span>' : '') + '</span>' + right + '</div>';
  }

  function linkRow(act, label, value, sub, extra) {
    return '<button class="lrow tapable" data-a="' + act + '"' + (extra || '') + ' style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left">' +
      '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + label + '</span>' + (sub ? '<span class="tiny muted">' + sub + '</span>' : '') + '</span>' +
      (value ? '<span class="chip bg" style="max-width:130px;overflow:hidden;text-overflow:ellipsis">' + esc(value) + '</span>' : '') + I.arrow + '</button>';
  }

  function action(color, icon, title, sub, act) {
    return '<button class="lrow tapable" ' + act + ' style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left">' +
      '<span class="ico lg ' + color + '">' + icon + '</span><span class="grow"><span style="display:block;font-weight:600">' + title + '</span>' +
      '<span class="tiny muted">' + sub + '</span></span>' + I.arrow + '</button>';
  }

  function head(t) { return '<div class="brand" style="font-size:11px;color:var(--muted);padding-top:12px">' + t + '</div>'; }

  function statusChip(status) {
    return {
      active: '<span class="chip yellow">● Faol</span>',
      paused: '<span class="chip">⏸ To\'xtatilgan</span>',
      drawn: '<span class="chip mint">🏁 Yakunlangan</span>'
    }[status] || '';
  }

  // ===================================================== BOSHQARUV
  function screenHome() {
    var o = A.ov;
    if (!o) return '<div class="screen with-nav">' + top() + loading() + '</div>' + nav('home');
    var hero = '<div class="card lg black" style="gap:14px">' +
      '<div class="between">' + statusChip(o.status) + '<span class="small sub">Konkurs #' + o.contest_id + '</span></div>' +
      '<div class="row" style="align-items:baseline;gap:8px"><span class="num-light" style="font-size:44px">' + num(o.pool) + '</span>' +
      '<span class="sub small">konkurs ishtirokchisi<br>(' + o.required + '+ taklif)</span></div>' +
      (o.rounds > 1 ? '<div class="progress" style="background:rgba(255,255,255,0.25)"><div style="background:#fff;width:' + pct(o.done, o.rounds) + '%"></div></div>' +
        '<div class="tiny sub">' + o.done + ' / ' + o.rounds + ' o\'yin o\'tkazildi</div>' : '') +
      (o.draw_at
        ? '<div class="between small"><span>G\'oliblar: ' + esc(dateText(o.draw_at)) + '</span><span class="chip yellow" data-countdown="' + esc(o.draw_at) + '">' + left(o.draw_at) + '</span></div>'
        : '<div class="small sub">' + (o.status === 'drawn' ? 'G\'oliblar aniqlangan.' : 'G\'oliblar sanasi belgilanmagan.') + '</div>') +
      '</div>';

    // «Account Summary» uslubi: rangli kvadrat belgi + raqam
    function stat(color, icon, label, value, sub, act) {
      return '<button class="card white tapable" ' + (act || '') + ' style="gap:12px">' +
        '<div class="between"><span class="ico lg ' + color + '">' + icon + '</span><span class="tiny muted">' + label + '</span></div>' +
        '<div><div class="num-light" style="font-size:26px">' + value + '</div><div class="tiny muted" style="margin-top:4px">' + sub + '</div></div></button>';
    }

    return '<div class="screen with-nav">' + top() +
      '<h1 class="h-light" style="margin-top:6px">Boshqaruv</h1>' + hero +
      '<div class="grid2">' +
      stat('blue', I.users.replace(/18/g, '20'), 'Obunachilar', num(o.users), '<b style="color:var(--mint-ink)">+' + num(o.today) + '</b> bugun') +
      stat('rose', I.bolt, 'Faol', num(o.dau), 'oxirgi 24 soatda') +
      stat('amber', I.share, 'Takliflar', num(o.refs), num(o.refs_pending) + ' ta obunani kutmoqda') +
      stat('violet', I.dice, 'Ishtirokchilar', num(o.pool), o.required + '+ taklif qilganlar', 'data-a="tab" data-to="contest"') +
      '</div>' + funnelCard(o) +
      '<div class="card white list">' +
      action('blue', I.trophy, 'Konkurs', 'sana, shartlar, g\'oliblarni aniqlash', 'data-a="tab" data-to="contest"') +
      action('rose', I.mega, "E'lon yuborish", 'varonka bo\'yicha xabar', 'data-a="tab" data-to="send"') +
      action('amber', I.file, 'Foydalanuvchilar (Excel)', 'ro\'yxat botga yuboriladi', 'data-a="export-users"') +
      '</div>' + activityCard() + '</div>' + nav('home');
  }

  // «Visitors Overview» uslubi: konsentrik yoylar — obunachi → taklif qilgan → ishtirokchi
  function funnelCard(o) {
    var max = Math.max(o.users, 1);
    var rows = [['Obunachilar', o.users, '#4BAFCB'], ['Takliflar', o.refs, '#8E7CE6'], ['Ishtirokchilar', o.pool, '#F68FB0']];
    var arcs = rows.map(function (r, i) {
      var rad = 62 - i * 14, len = Math.PI * 1.5 * rad, part = r[1] ? Math.max(Math.sqrt(Math.min(r[1] / max, 1)), 0.15) : 0.02;
      return '<circle cx="75" cy="75" r="' + rad + '" fill="none" stroke="#EEF0F3" stroke-width="6" stroke-linecap="round" stroke-dasharray="' + len + ' 999" transform="rotate(135 75 75)"></circle>' +
        '<circle cx="75" cy="75" r="' + rad + '" fill="none" stroke="' + r[2] + '" stroke-width="6" stroke-linecap="round" stroke-dasharray="' + (len * part) + ' 999" transform="rotate(135 75 75)"></circle>';
    }).join('');
    return '<div class="card white" style="gap:6px"><div class="between"><span style="font-weight:600">Konkurs varonkasi</span><span class="tiny muted">#' + o.contest_id + '</span></div>' +
      '<div class="row" style="gap:14px"><svg width="150" height="140" viewBox="0 0 150 150" aria-hidden="true">' + arcs + '</svg>' +
      '<div class="grow" style="display:flex;flex-direction:column;gap:10px">' + rows.map(function (r) {
        return '<div class="legend"><i style="background:' + r[2] + '"></i><span class="grow muted">' + r[0] + '</span><b>' + num(r[1]) + '</b></div>';
      }).join('') +
      '<div><span class="num-light" style="font-size:30px">' + pct(o.pool, o.users) + '%</span> <span class="tiny muted">ishtirokchi bo\'lgan</span></div></div></div></div>';
  }

  // «Recent Earning» uslubi: vertikal kapsulalar
  function activityCard() {
    var a = A.act;
    if (!a) return '';
    var max = Math.max(a.users, 1);
    var cols = [['24 soat', a.dau], ['7 kun', a.wau], ['30 kun', a.mau], ['Jami', a.users], ['Blok', a.blocked]];
    var ch = a.channels.map(function (c) {
      return '<div class="lrow" style="padding:10px 0"><span class="ico ' + (c.instagram ? 'pink' : 'mint') + '">' + (c.instagram ? I.insta : I.speaker) + '</span>' +
        '<span class="grow small" style="font-weight:600;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(c.title) + '</span>' +
        '<span class="small muted" style="text-align:right">' + (c.instagram
          ? num(c.joined) + ' tekshirgan'
          : (c.members != null ? num(c.members) + ' · ' : '') + '+' + num(c.joined) + ' bot orqali') + '</span></div>';
    }).join('');
    return '<div class="card white" style="gap:14px"><div class="between"><span style="font-weight:600">Faollik</span><span class="tiny muted">botni ishlatganlar</span></div>' +
      '<div class="num-light" style="font-size:26px">' + num(a.dau) + ' <span class="tiny muted" style="font-weight:500">bugun faol</span></div>' +
      '<div class="pills">' + cols.map(function (c, i) {
        return '<div title="' + c[0] + '"><i style="height:' + Math.max(pct(c[1], max), 8) + '%;' + (i === 4 ? 'background:var(--rose)' : '') + '"></i></div>';
      }).join('') + '</div>' +
      '<div class="pills-labels">' + cols.map(function (c) { return '<span>' + num(c[1]) + '</span>'; }).join('') + '</div>' +
      '<div class="pills-labels" style="margin-top:-10px">' + cols.map(function (c) { return '<span>' + c[0] + '</span>'; }).join('') + '</div>' +
      (ch ? '<div>' + ch + '</div>' : '') + '</div>';
  }

  // ======================================================== KONKURS
  function screenContest() {
    var c = A.ct;
    if (!c) return '<div class="screen with-nav">' + top() + loading() + '</div>' + nav('contest');
    var drawn = c.status === 'drawn';
    var multi = c.rounds > 1;
    var nextRound = c.done + 1;

    var hero = '<div class="card lg black" style="gap:14px">' +
      '<div class="between">' + statusChip(c.status) + (multi ? '<span class="small sub">' + c.done + ' / ' + c.rounds + ' o\'yin</span>' : '') + '</div>' +
      (drawn
        ? '<div style="font-size:22px;font-weight:500;line-height:1.2">Konkurs yakunlandi.<br>G\'oliblar quyida.</div>'
        : '<div><div class="small sub">' + (multi ? nextRound + '-o\'yin' : 'G\'oliblar aniqlanadi') + '</div>' +
          '<div style="font-size:24px;font-weight:500">' + (c.draw_at_iso ? esc(dateText(c.draw_at_iso)) : 'Sana belgilanmagan') + '</div>' +
          (c.draw_at_iso ? '<div class="tiny sub" style="margin-top:4px">qoldi: <span data-countdown="' + esc(c.draw_at_iso) + '">' + left(c.draw_at_iso) + '</span></div>' : '') + '</div>' +
          (multi && c.rounds - c.done > 1 ? '<div class="tiny sub">' + esc(c.schedule.replace(/<[^>]+>/g, '')) + '</div>' : '') +
          (c.status === 'active'
            ? '<button class="pill-btn" style="background:rgba(255,255,255,0.18);color:#fff" data-a="ct-toggle">To\'xtatish<span class="arrow" style="background:#fff;color:var(--ink)">⏸</span></button>'
            : '<button class="pill-btn" style="background:#fff;color:var(--ink)" data-a="ct-toggle">Boshlash<span class="arrow" style="background:var(--accent);color:#fff">▶</span></button>')) +
      '</div>';

    var settings = '<div class="card white list">' + head('Shartlar') +
      row('Takliflar soni (N)', stepper('required', c.required), 'ishtirokchi bo\'lish uchun') +
      row('Kunlar soni', stepper('rounds', c.rounds), 'g\'oliblar necha kun aniqlanadi') +
      row(multi ? 'Har kuni g\'oliblar' : 'G\'oliblar soni', stepper('winners_count', c.winners_count), multi ? 'jami ' + c.total_winners + ' ta' : '') +
      (drawn ? '' : row('Sana va vaqt', '<input type="datetime-local" data-c="draw_at" value="' + esc(c.draw_at) + '" style="' + inputCss + ';max-width:min(205px,50vw);font-size:14px">', multi ? 'birinchi (keyingi) o\'yin' : 'g\'oliblar aniqlanadigan vaqt')) +
      linkRow('ct-prize', 'Sovg\'a matni', '', esc(c.prize_text.replace(/<[^>]+>/g, '')).slice(0, 60)) +
      '</div>';

    var pool = '<div class="card peach" style="gap:12px">' +
      '<div class="between"><span style="font-weight:600">Konkurs ishtirokchilari</span><span class="chip">' + c.required + '+ taklif</span></div>' +
      '<div class="row" style="align-items:baseline;gap:8px"><span class="num-light" style="font-size:40px">' + num(c.pool) + '</span><span class="sub small">kishi' +
      (c.winners.length ? ' · yutmaganlar ' + num(c.pool_left) : '') + '</span></div>' +
      '<button class="soft-btn" data-a="ct-export" style="gap:6px;background:var(--bg);box-shadow:none">' + I.file + 'Ishtirokchilar ro\'yxati (CSV)</button></div>';

    var draw = drawn ? '' :
      '<button class="pill-btn tall" data-a="go-live" style="background:var(--ember)">🎰<span class="grow" style="text-align:left;margin-left:8px">' +
      (multi ? nextRound + '-kun: jonli o\'yinni ochish' : 'Jonli o\'yinni ochish') + '</span><span class="arrow">' + I.arrow + '</span></button>' +
      '<div class="tiny muted" style="padding:0 6px;line-height:1.4">G\'oliblar faqat shu yerda, siz tugmani bosganda bittadan tanlanadi. Bot vaqt kelganda o\'zi tanlamaydi.</div>' +
      '<button class="soft-btn" data-a="ct-test" style="gap:6px">🧪 Sinov o\'yini — g\'ildirak bilan</button>' +
      '<div class="tiny muted" style="padding:0 6px;line-height:1.4">Sinovda g\'ildirak xuddi haqiqiydek aylanadi, lekin hech narsa saqlanmaydi va hech kimga yuborilmaydi. Oxirida g\'olibga, hammaga va adminga boradigan xabarlar namunasi faqat sizga keladi.</div>';

    var winners = '';
    if (c.winners.length) {
      var byRound = {};
      c.winners.forEach(function (w) { (byRound[w.round] = byRound[w.round] || []).push(w); });
      winners = '<div class="card white list" style="padding-top:12px"><div class="between" style="padding-bottom:4px"><span style="font-weight:600">G\'oliblar</span><span class="chip mint">' + c.winners.length + ' ta</span></div>' +
        Object.keys(byRound).sort(function (a, b) { return a - b; }).map(function (r) {
          return (multi || Object.keys(byRound).length > 1 ? '<div class="tiny muted" style="padding-top:8px;font-weight:700">' + r + '-o\'yin</div>' : '') +
            byRound[r].map(function (w) {
              return '<div class="lrow"><span class="avatar" style="background:var(--mint)">' + esc(w.name[0] || '?') + '</span>' +
                '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(w.name) + '</span>' +
                '<span class="tiny muted" style="display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">ID ' + w.id + (w.username ? ' · @' + esc(w.username) : ' · username yo\'q') + '</span></span>' +
                (w.username ? '<button class="chip yellow" data-a="write" data-u="' + esc(w.username) + '" style="border:0;cursor:pointer;height:32px">Yozish</button>' : '') + '</div>';
            }).join('');
        }).join('') + '</div>' +
        '<button class="pill-btn" data-a="ct-post">Kanalga e\'lon qilish<span class="arrow">' + I.mega + '</span></button>';
    }

    return '<div class="screen with-nav">' + top() +
      '<h1 class="h-light" style="margin-top:6px">Konkurs #' + c.id + '</h1>' + hero + settings + pool + draw + winners +
      '<button class="soft-btn" data-a="ct-new" style="color:var(--ember)">Yangi konkurs boshlash</button>' +
      '</div>' + nav('contest');
  }

  // ===================================================== JONLI O'YIN
  // Har bosishda server bitta g'olibni tanlaydi va saqlaydi, keyin g'ildirak aynan shu odamda to'xtaydi.
  // Ishtirokchilar egri yoy bo'ylab aylanadi; har birida Telegram profil rasmi (yo'q bo'lsa — bosh harflar).
  var AVC = {}, AVQ = [], AVN = 0;
  var AVG = [['#F7B7C9', '#E6789B'], ['#9EC5FF', '#5B86E5'], ['#FFD3A5', '#F39B5B'], ['#B8E8D2', '#4DB38A'], ['#CDB8FF', '#8C6BE8'], ['#FFE29A', '#E5B33B'], ['#A8E3F0', '#3FA5C4'], ['#F3C2F0', '#C46BC0']];
  function initials(n) { return String(n || '?').trim().split(/\s+/).map(function (x) { return x.charAt(0); }).join('').slice(0, 2).toUpperCase(); }
  function avBg(p) { var g = AVG[Math.abs(p.id) % AVG.length]; return 'linear-gradient(150deg,' + g[0] + ',' + g[1] + ')'; }
  function avHtml(p, cls) {
    return '<span class="lv-av ' + (cls || '') + '" data-av="' + p.id + '" style="background:' + avBg(p) + '">' + esc(initials(p.name)) + '</span>';
  }
  // Rasm kelgach — shu odamning barcha belgilariga qo'yiladi
  function avPaint(el, id) {
    var u = AVC[id];
    if (u) { el.style.backgroundImage = 'url(' + u + ')'; el.classList.add('img'); }
    else if (u === undefined) avFetch(id);
  }
  function avFetch(id) {
    if (AVC.hasOwnProperty(id) || AVQ.indexOf(id) >= 0) return;
    AVQ.push(id); avPump();
  }
  function avPump() {
    while (AVN < 4 && AVQ.length) {
      (function (id) {
        AVN++;
        fetch('/api/admin/avatar/' + id, { headers: auth() }).then(function (r) { return r.ok ? r.blob() : null; })
          .catch(function () { return null; }).then(function (blob) {
            AVN--; AVC[id] = blob ? URL.createObjectURL(blob) : null;
            if (blob) document.querySelectorAll('[data-av="' + id + '"]').forEach(function (el) { avPaint(el, id); });
            avPump();
          });
      })(AVQ.shift());
    }
  }
  function avHydrate() { document.querySelectorAll('[data-av]').forEach(function (el) { avPaint(el, +el.dataset.av); }); }

  function screenLive() {
    var L = A.live;
    if (!L) return '<div class="screen">' + loading() + '</div>';
    var n = L.picked.length, per = L.per_round, full = n >= per || L.closed;
    var slots = '';
    for (var i = 0; i < per; i++) {
      var p = L.picked[i];
      slots += p ? avHtml(p, 'lv-sl f' + (i === L.pop ? ' pop' : '')) : '<span class="lv-sl">' + (i + 1) + '</span>';
    }
    var finished = L.drawn && !L.closed;
    var body = full || finished
      ? '<div class="lv-list">' + L.picked.map(function (p, i) {
          return '<div class="lv-row">' + avHtml(p) + '<span class="grow" style="min-width:0"><b>' + esc(p.name) + '</b><span>' +
            (p.username ? '@' + esc(p.username) : 'username yo\'q') + (p.refs != null ? ' · ' + p.refs + ' taklif' : '') + '</span></span><span class="lv-tag">' + (i + 1) + '-g\'olib</span></div>';
        }).join('') + '</div>' +
        (L.test ? '<div class="lv-ok">🧪 Sinov tugadi — hech narsa saqlanmadi, hech kimga yuborilmadi.</div><div class="lv-ok">📩 ' + (L.testSent || 'Namunaviy xabarlar botda sizga yuborilmoqda…') + '</div>'
          : finished ? '<div class="lv-ok">🏁 Konkurs yakunlangan — barcha o\'yinlar o\'tkazilgan.</div>'
          : '<div class="lv-ok">📣 E\'lon hammaga yuborilmoqda</div><div class="lv-ok">🎁 G\'oliblarga tabrik xabari ketdi</div>')
      : '<div class="lv-wheel" id="lvWheel"><div class="lv-arc"></div><div class="lv-tick"></div><div class="lv-focus" id="lvFocus"></div><div class="lv-badge" id="lvBadge">✓</div></div>';
    var foot = L.test && full
      ? '<button class="pill-btn tall" data-a="live-retest" style="justify-content:center">🧪 Yana sinab ko\'rish</button>'
      : full || finished
      ? (L.round < L.rounds && !finished ? '<button class="pill-btn tall" data-a="live-next" style="justify-content:center">' + (L.round + 1) + '-kunga o\'tish ›</button>' : '<div class="lv-ok">🏆 Konkurs yakunlandi.</div>')
      : '<div class="lv-slots"><div class="lv-sh"><span>Bugungi g\'oliblar</span><b>' + n + ' / ' + per + '</b></div><div class="lv-grid' + (per > 5 ? ' many' : '') + '">' + slots + '</div></div>' +
        '<button class="pill-btn tall lv-go" data-a="live-spin" style="justify-content:center"' + (L.pool_left ? '' : ' disabled') + '>🎰 ' + (n + 1) + '-g\'olibni tanlash</button>' +
        '<div class="tiny muted center">' + (L.pool_left ? per + '-g\'olibdan keyin e\'lon hammaga avtomatik ketadi' : 'Tanlash uchun ishtirokchi qolmadi') + '</div>';
    if (L.test && !full) foot = foot.replace(/<div class="tiny muted center">[^<]*<\/div>$/, '<div class="tiny muted center">Sinov: hech narsa saqlanmaydi, g\'olib va foydalanuvchilarga hech narsa ketmaydi</div>');
    return '<div class="screen lv">' +
      '<div class="between"><button class="lv-back" data-a="live-back">‹ Konkurs</button>' +
      (L.test ? '<span class="lv-live test"><i></i>SINOV</span>' : full || finished ? '<span class="lv-live done"><i></i>YAKUNLANDI</span>' : '<span class="lv-live"><i></i>JONLI</span>') + '</div>' +
      '<div><h1 class="lv-h">' + (L.rounds > 1 ? L.round + '-kun ' : '') + '<span>' + (full ? 'g\'oliblari' : 'o\'yini') + '</span></h1>' +
      '<div class="small muted" style="margin-top:6px">' + (L.test ? 'Sinov o\'yini · ishtirokchilar: ' + num(L.pool_left) + ' kishi' : full ? 'jami ' + (L.rounds * per) + ' tadan ' + L.total_picked + ' tasi tanlandi' : 'Ishtirokchilar: ' + num(L.pool_left) + ' kishi · bugun ' + per + ' ta g\'olib') + '</div></div>' +
      body + '<div class="lv-bottom">' + foot + '</div></div>';
  }

  // --- g'ildirak
  var WH = { s: 0, els: [], spin: false, raf: 0 };
  function wheelPeople() { var L = A.live; return L.people.length ? L.people : L.picked.length ? L.picked : [{ id: 0, name: '?' }]; }
  function wheelInit() {
    var box = document.getElementById('lvWheel');
    avHydrate();
    if (!box) { cancelAnimationFrame(WH.raf); return; }
    // Har safar ro'yxat aralashtiriladi va g'ildirak tasodifiy joydan boshlanadi
    var P0 = A.live.people;
    for (var q = P0.length - 1; q > 0; q--) { var z = Math.floor(Math.random() * (q + 1)), tmp = P0[q]; P0[q] = P0[z]; P0[z] = tmp; }
    WH.s = Math.floor(Math.random() * Math.max(P0.length, 1));
    WH.els = [];
    for (var k = -6; k <= 6; k++) {
      var e = document.createElement('div');
      e.className = 'lv-it';
      e.innerHTML = '<span class="lv-av"></span><span class="lv-nm"><b></b><span></span></span>';
      box.appendChild(e); WH.els.push(e);
    }
    wheelDraw();
    cancelAnimationFrame(WH.raf);
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    // Kutish holati: g'ildirak bittadan qadam tashlaydi — 0,6 s siljiydi, 1,4 s to'xtab turadi
    WH.s = Math.round(WH.s);
    var from = WH.s, t0 = performance.now(), STEP = 600, PAUSE = 1400;
    (function idle(now) {
      if (!document.getElementById('lvWheel')) return;
      if (WH.spin || WH.hold || reduce) { from = Math.round(WH.s); t0 = now; }
      else {
        var t = now - t0;
        if (t >= STEP + PAUSE) { from = Math.round(from + 1); t0 = now; t = 0; }
        var p = Math.min(1, t / STEP), e = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
        WH.s = from + e; wheelDraw();
      }
      WH.raf = requestAnimationFrame(idle);
    })(t0);
  }
  function wheelDraw() {
    var box = document.getElementById('lvWheel');
    if (!box) return;
    var P = wheelPeople(), cy = box.clientHeight / 2, H = 96, base = Math.floor(WH.s), fr = WH.s - base;
    WH.els.forEach(function (e, j) {
      var k = j - 6, d = k - fr, idx = ((base + k) % P.length + P.length) % P.length, p = P[idx];
      if (e._id !== p.id) {
        e._id = p.id;
        var av = e.firstChild;
        av.dataset.av = p.id; av.textContent = initials(p.name); av.className = 'lv-av'; av.style.backgroundImage = ''; av.style.background = avBg(p);
        e._painted = null;
        e.lastChild.firstChild.textContent = p.name;
        e.lastChild.lastChild.textContent = p.username ? '@' + p.username : 'username yo\'q';
      }
      // Rasm: keshda bo'lsa darhol; yo'q bo'lsa — faqat g'ildirak sekin yurganda so'raladi
      // (tez aylanishda yuzlab odam o'tadi, hammasining rasmini so'rash serverni band qiladi)
      if (e._painted !== p.id) {
        if (AVC[p.id]) { avPaint(e.firstChild, p.id); e._painted = p.id; }
        else if (!WH.fast) { avPaint(e.firstChild, p.id); e._painted = p.id; }
      }
      var ad = Math.abs(d), x = 26 + ad * ad * 13 + ad * 10, y = cy + d * H * (1 - ad * 0.03) - 32, sc = 1 - Math.min(ad, 4) * 0.07;
      e.style.transform = 'translate(' + x.toFixed(1) + 'px,' + y.toFixed(1) + 'px) rotate(' + (d * 11).toFixed(2) + 'deg) scale(' + sc.toFixed(3) + ')';
      e.style.opacity = Math.max(0, 1 - ad * 0.24).toFixed(3);
    });
  }

  function liveSheet(res) {
    var u = res.user, ok = res.status === 'ok', L = A.live;
    var el = document.createElement('div');
    el.className = 'lv-sheet';
    el.innerHTML = '<div class="lv-card">' + (L.test ? '<div class="lv-live test" style="align-self:center;margin:-8px 0 12px"><i></i>SINOV — saqlanmaydi</div>' : '') + avHtml(u, 'big') +
      '<div class="lv-big">' + esc(u.name) + '</div>' +
      '<div class="muted" style="margin:2px 0 14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + (u.username ? '@' + esc(u.username) : 'username yo\'q') + '</div>' +
      '<div class="lv-stats"><span><b>' + (u.refs || 0) + '</b>taklif</span><span><b>' + (ok ? L.picked.length : '—') + '</b>g\'olib №</span><span><b>' + L.round + '</b>kun</span></div>' +
      (ok ? '<div class="lv-ok" style="justify-content:center">✅ Kanallarga obuna — tekshirildi</div>'
          : '<div class="lv-ok bad" style="justify-content:center">❌ Kanaldan chiqib ketgan — hisobga olinmaydi</div>') +
      '<button class="pill-btn tall" style="justify-content:center;width:100%">' + (ok ? 'Davom etish' : 'Qayta aylantirish') + '</button></div>';
    document.body.appendChild(el);
    avHydrate();
    el.querySelector('button').onclick = function () { el.remove(); WH.hold = false; rerender(); };
    if (ok) confetti();
  }

  function confetti() {
    var cv = document.createElement('canvas'), W = cv.width = window.innerWidth, H = cv.height = window.innerHeight;
    cv.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:60';
    document.body.appendChild(cv);
    var g = cv.getContext('2d'), cols = ['#E6789B', '#5B86E5', '#F39B5B', '#4DB38A', '#8C6BE8', '#E5B33B'], P = [];
    for (var i = 0; i < 150; i++) P.push({ x: W / 2, y: H * 0.42, vx: (Math.random() - 0.5) * 13, vy: -Math.random() * 15 - 4, c: cols[i % 6], r: Math.random() * 6.3, s: 5 + Math.random() * 5, l: 1 });
    (function f() {
      g.clearRect(0, 0, W, H);
      P.forEach(function (p) { p.x += p.vx; p.y += p.vy; p.vy += 0.42; p.vx *= 0.99; p.r += 0.2; p.l -= 0.008;
        g.save(); g.globalAlpha = Math.max(0, p.l); g.translate(p.x, p.y); g.rotate(p.r); g.fillStyle = p.c; g.fillRect(-p.s / 2, -p.s / 4, p.s, p.s / 2); g.restore(); });
      P = P.filter(function (p) { return p.l > 0 && p.y < H + 20; });
      if (P.length) requestAnimationFrame(f); else cv.remove();
    })();
  }

  // Aylanish egri chizig'i: tezlik r ulushida o'sadi, keyin (1-q)^k bo'lib sekin so'nadi.
  // Jadvaldan yig'indi olinib 0..1 ga keltiriladi — boshi silliq, oxiri juda sekin to'xtaydi.
  function spinCurve(r, k) {
    var N = 400, acc = [0], sum = 0;
    for (var i = 1; i <= N; i++) {
      var p = (i - 0.5) / N, v;
      if (p < r) { var u = p / r; v = 0.08 + 0.92 * u * u * (3 - 2 * u); } else v = Math.pow(1 - (p - r) / (1 - r), k);
      sum += v; acc.push(sum);
    }
    return function (p) { var x = p * N, i = Math.floor(x); if (i >= N) return 1; return (acc[i] + (acc[i + 1] - acc[i]) * (x - i)) / sum; };
  }

  function liveSpin(btn) {
    var L = A.live;
    if (WH.spin) return;
    WH.spin = true; btn.disabled = true;
    var focus = document.getElementById('lvFocus'), badge = document.getElementById('lvBadge'), box = document.getElementById('lvWheel');
    focus.className = 'lv-focus spin'; badge.className = 'lv-badge';
    // So'rov ketguncha g'ildirak tezlashib aylanadi
    var v = 0.002, t0 = performance.now(), got = null;
    (function pre(now) {
      if (got) return;
      v = Math.min(0.22, v + 0.006); WH.s += v; wheelDraw();
      requestAnimationFrame(pre);
    })(t0);
    var req = L.test
      ? api('/api/admin/contest/live-test-pick', { exclude: L.picked.map(function (x) { return x.id; }).concat(L.testSkip || []) })
      : api('/api/admin/contest/live-pick', { round: L.round, index: L.picked.length + 1 });
    req.then(function (r) {
      if (r.ok && L.test) { r.finished = r.status === 'ok' && L.picked.length + 1 >= L.per_round; if (r.status !== 'ok') (L.testSkip = L.testSkip || []).push(r.user.id); }
      got = r;
      if (!r.ok) { haptic('error'); toast(r.message); WH.spin = false; load('/api/admin/contest/live', 'live'); return; }
      var P = L.people, w = -1;
      P.forEach(function (p, i) { if (p.id === r.user.id) w = i; });
      // G'olib ro'yxatda bo'lmasa (ro'yxat eskirgan bo'lsa) — tasodifiy joyga qo'yiladi
      if (w < 0) { w = Math.floor(Math.random() * (P.length + 1)); P.splice(w, 0, r.user); }
      // Har safar boshqacha: 100–1000 ta odam o'tadi, 6,5–9 soniya (to'xtash bilan 10 gacha). Qancha ko'p o'tsa — shuncha tez aylanadi.
      // G'olib ro'yxatda qayerda tursa, g'ildirak o'shangacha boradi (kamida 100 kishi, ro'yxat kichik bo'lsa — bir necha aylana)
      var start = WH.s, dist = 100 + Math.floor(Math.random() * 901);
      var target = Math.ceil(start) + 100;
      target += ((w - target) % P.length + P.length) % P.length;
      while (target - start < dist && P.length > 1) target += P.length;
      var T = 6500 + Math.random() * 2500, t1 = performance.now(), prev = start;
      var curve = spinCurve(0.12 + Math.random() * 0.08, 2 + Math.random() * 0.8);
      (function f(now) {
        var p = Math.min(1, (now - t1) / T);
        WH.s = start + (target - start) * curve(p); wheelDraw();
        var ds = WH.s - prev; prev = WH.s; WH.fast = ds > 0.25 && p < 1;
        box.style.filter = ds > 0.6 ? 'blur(' + Math.min(3, ds * 0.45).toFixed(2) + 'px)' : '';
        if (p < 1) { requestAnimationFrame(f); return; }
        var ok = r.status === 'ok';
        WH.hold = true;
        focus.className = 'lv-focus on';
        badge.textContent = ok ? '✓' : '✕'; badge.className = 'lv-badge on' + (ok ? '' : ' bad');
        haptic(ok ? 'success' : 'error');
        setTimeout(function () {
          WH.spin = false;
          if (ok) {
            L.picked.push(r.user); L.pop = L.picked.length - 1;
            if (!L.test) {
              L.total_picked++; L.days[L.round - 1] = L.picked.length;
              if (r.finished) { L.closed = true; if (L.round >= L.rounds) L.drawn = true; }
            } else if (r.finished) {
              // Sinov tugadi: haqiqiy o'yinda ketadigan xabarlar namunasi faqat shu adminga
              api('/api/admin/contest/test-draw', { winners: L.picked.map(function (x) { return x.id; }) }).then(function (t) {
                L.testSent = t.ok ? 'Namunaviy xabarlar botda — g\'olibga, hammaga va adminlarga boradigan matnlar' : t.message;
                if (S.screen === 'live' && !document.querySelector('.lv-sheet')) rerender();
              });
            }
          }
          L.pool_left = Math.max(0, L.pool_left - 1);
          L.people = L.people.filter(function (x) { return x.id !== r.user.id; });
          liveSheet(r);
        }, 650);
      })(t1);
    });
  }

  // =========================================================== E'LON
  var BUTTONS_HELP = '<div class="tiny muted" style="line-height:1.6;padding:0 6px">Har qator — alohida qator, bir qatorda bir nechta tugma uchun <b>|</b> bilan ajrating.<br>' +
    '<b>Kanal - @kanal</b> — Telegram havola<br><b>Sayt - https://site.uz</b> — havola<br>' +
    '<b>Taklif qilish - ref</b> — har kimning shaxsiy taklif havolasi<br><b>Botga o\'tish - bot</b><br>' +
    '<b>Ulashish - share:Zo\'r bot!</b><br><b>Shartlar - alert:3 ta do\'st taklif qiling</b> — bosilganda oyna</div>';

  function screenSend() {
    var m = A.msg, job = A.job;
    var count = 0, approx = false;
    (A.aud || []).forEach(function (a) { if (a.key === m.segment) { count = a.count; approx = a.approx; } });
    var aud = A.aud ? A.aud.map(function (a, i) {
      var on = a.key === m.segment;
      return '<button data-a="seg" data-k="' + a.key + '" class="card white' + (i === A.aud.length - 1 && A.aud.length % 2 ? ' span2' : '') + '" style="gap:8px;cursor:pointer;border:2px solid ' + (on ? 'var(--accent)' : 'transparent') + '">' +
        '<div class="between" style="width:100%"><span class="num-light" style="font-size:24px">' + (a.approx ? '~' : '') + num(a.count) + '</span>' +
        '<span style="width:22px;height:22px;border-radius:999px;display:flex;align-items:center;justify-content:center;' +
        (on ? 'background:var(--accent);color:#fff' : 'border:2px solid #E3E6EB') + '">' + (on ? I.check.replace(/18/g, '14') : '') + '</span></div>' +
        '<div class="small" style="font-weight:500;line-height:1.25">' + esc(a.label) + '</div></button>';
    }).join('') : '';

    var progress = '';
    if (job) {
      var done = job.sent + job.failed + job.blocked + (job.skipped || 0);
      var title = job.done
        ? (job.stopped ? 'E\'lon to\'xtatildi' : job.test ? 'Sinov yuborildi' : 'E\'lon yuborildi')
        : (job.stopping ? 'To\'xtatilmoqda…' : 'Yuborilmoqda…');
      progress = '<div class="card ' + (job.done ? (job.stopped ? 'peach' : 'mint') : 'black') + '" style="gap:10px">' +
        '<div class="between"><span style="font-weight:600">' + title + '</span>' +
        '<span class="small sub">' + esc(job.segment) + '</span></div>' +
        '<div class="progress" style="background:' + (job.done ? 'var(--line)' : 'rgba(255,255,255,0.25)') + '"><div style="background:' + (job.done ? 'var(--mint-ink)' : '#fff') + ';width:' + pct(done, job.total) + '%"></div></div>' +
        '<div class="small sub">' + num(job.sent) + ' yetdi · ' + num(job.blocked) + ' bloklagan · ' + num(job.failed) + ' xato' +
        (job.skipped ? ' · ' + num(job.skipped) + ' allaqachon obuna' : '') + ' · jami ' + num(job.total) + '</div>' +
        (!job.done && !job.test && !job.stopping
          ? '<button class="soft-btn" data-a="send-stop" style="background:#fff;color:#B3261E">E\'lonni to\'xtatish</button>'
          : '') +
        (job.done && job.stopped ? '<div class="small sub">' + num(job.total - done) + ' kishiga yuborilmadi</div>' : '') +
        '</div>';
    }
    var busy = job && !job.done;
    return '<div class="screen with-nav">' + top() +
      '<h1 class="h-light" style="margin-top:6px">E\'lon</h1>' + progress +
      '<button class="soft-btn" data-a="bcs-open" style="background:#fff">📊 Yuborilgan e\'lonlar statistikasi</button>' +
      '<div class="label">Kimga? <span class="tiny">— varonkada qayerda qolganiga qarab</span></div>' +
      (A.aud ? '<div class="grid2">' + aud + '</div>' : loading()) +
      (approx ? '<div class="tiny muted" style="padding:0 6px">«Obuna bo\'lmaganlar»ning obunasi yuborishdan oldin qayta tekshiriladi — obuna bo\'lganlarga bormaydi.</div>' : '') +
      '<div class="label">Xabar</div>' +
      '<div class="row" style="gap:6px"><button class="tab' + (m.source === 'bot' ? ' on' : '') + '" data-a="src" data-s="bot">Botga yozilgan xabar</button>' +
      '<button class="tab' + (m.source !== 'bot' ? ' on' : '') + '" data-a="src" data-s="panel">Shu yerda yozish</button></div>' +
      (m.source === 'bot' ? draftCard() : panelEditor(m)) +
      '<details' + (m.buttons ? ' open' : '') + ' style="background:#fff;border-radius:20px;padding:12px 14px"><summary style="font-weight:600;cursor:pointer">Tugmalar (ixtiyoriy)</summary>' +
      '<textarea data-m="buttons" rows="3" placeholder="Taklif qilish - ref" style="' + fieldCss + ';background:var(--bg);margin:10px 0 8px">' + esc(m.buttons) + '</textarea>' + BUTTONS_HELP + '</details>' +
      (count ? '<div class="card lilac" style="padding:12px 16px"><div class="small sub">' + (approx ? '~' : '') + num(count) + ' kishiga taxminan ' + Math.max(1, Math.ceil(count / 25 / 60)) + ' daqiqada yetib boradi</div></div>' : '') +
      '<button class="pill-btn tall" data-a="send"' + (busy || !count ? ' disabled' : '') + '>' + (approx ? '~' : '') + num(count) + ' kishiga yuborish<span class="arrow">' + I.arrow + '</span></button>' +
      '<button class="soft-btn" data-a="send-test"' + (busy ? ' disabled' : '') + '>Avval o\'zimga sinab ko\'rish</button>' +
      '</div>' + nav('send');
  }
  // ================================================= E'LONLAR STATISTIKASI
  function dtm(iso) {
    if (!iso) return '';
    var d = new Date(iso.length <= 19 ? iso + 'Z' : iso);
    if (isNaN(d)) return esc(iso);
    function p(n) { return (n < 10 ? '0' : '') + n; }
    return p(d.getDate()) + '.' + p(d.getMonth() + 1) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes());
  }
  function bcNums(b) {
    function box(color, v, l) { return '<div class="card ' + color + '" style="gap:4px;padding:12px 14px"><div class="num-light" style="font-size:24px">' + v + '</div><div class="tiny sub">' + l + '</div></div>'; }
    return '<div class="grid2">' + box('mint', num(b.sent), 'yetib bordi (' + pct(b.sent, b.total) + '%)') +
      box('lilac', num(b.clickers || 0), 'kishi tugma bosdi' + (b.sent ? ' (' + pct(b.clickers || 0, b.sent) + '%)' : '')) +
      box('peach', num(b.blocked), 'botni bloklagan') + box('white', num(b.failed) + (b.skipped ? ' · ' + num(b.skipped) : ''), 'xato' + (b.skipped ? ' · o\'tkazildi' : '')) + '</div>';
  }
  function screenBcs() {
    var D = A.bcs;
    var list = !D ? loading() : !D.items.length ? '<div class="card white"><span class="small muted">Hali e\'lon yuborilmagan. Bundan keyin yuborilgan har bir e\'lon shu yerda ko\'rinadi.</span></div>'
      : D.items.map(function (b) {
        return '<button class="card white" data-a="bc-open" data-id="' + b.id + '" style="gap:8px;cursor:pointer;text-align:left;border:0;width:100%">' +
          '<div class="between" style="width:100%"><span class="chip ' + (b.finished ? (b.stopped ? 'peach' : 'mint') : 'yellow') + '">' + (b.finished ? (b.stopped ? 'To\'xtatilgan' : 'Yuborildi') : 'Yuborilmoqda…') + '</span>' +
          '<span class="tiny muted">' + dtm(b.started) + '</span></div>' +
          '<div class="small" style="line-height:1.4;max-height:58px;overflow:hidden;white-space:pre-wrap">' + (b.preview ? esc(b.preview) : '<span class="muted">' + esc(KIND[b.kind] || b.kind) + '</span>') + '</div>' +
          '<div class="tiny muted">' + esc(b.segment) + ' · ' + num(b.sent) + '/' + num(b.total) + ' yetdi · ' + num(b.blocked) + ' bloklagan' +
          (b.buttons ? ' · 👆 ' + num(b.clickers) + ' kishi bosdi' : '') + (b.joined != null ? ' · ➕ ' + num(b.joined) + ' qo\'shildi' : '') + '</div></button>';
      }).join('');
    return '<div class="screen">' + backRow() + '<h1 class="h-light">E\'lonlar statistikasi</h1>' +
      (D && !D.tracking ? '<div class="small muted">Mini App manzili (WEBAPP_URL) sozlanmagan — havola tugmalari bosilishi sanalmaydi.</div>' : '') +
      '<div class="small muted" style="line-height:1.45">Telegram xabarni kim o\'qiganini botga bildirmaydi. Shuning uchun qancha odamga yetib borgani, kim botni bloklagani va kim e\'lon tugmasini bosgani ko\'rsatiladi.</div>' +
      list + '</div>';
  }
  function screenBc() {
    var D = A.bc;
    if (!D) return '<div class="screen">' + backRow() + loading() + '</div>';
    var b = D.item;
    var maxU = 1; D.buttons.forEach(function (x) { if (x.users > maxU) maxU = x.users; });
    var btns = D.buttons.length ? '<div class="card white" style="gap:10px"><span style="font-weight:600">Tugmalar</span>' + D.buttons.map(function (x) {
      var tr = x.tracked !== false;
      return '<div><div class="between small"><span>' + esc(x.text) + '</span>' + (tr ? '<b>👆 ' + num(x.users) + ' kishi bosdi' + (x.clicks > x.users ? ' · ' + num(x.clicks) + ' marta' : '') + '</b>' : '<span class="tiny muted">Telegram havolasi</span>') + '</div>' +
        (tr ? '<div class="progress" style="margin-top:6px"><div style="background:var(--accent);width:' + pct(x.users, maxU) + '%"></div></div>'
            : '<div class="tiny muted" style="margin-top:4px">To\'g\'ridan ochiladi, shuning uchun bosishlar sanalmaydi. Kanalga kim qo\'shilgani pastda ko\'rinadi.</div>') +
        (x.chat ? (x.chatAdmin === false
          ? '<div class="tiny muted" style="margin-top:4px">«' + esc(x.chat) + '» — bot kanalda admin emas, qo\'shilganlar sanalmaydi</div>'
          : '<div class="small" style="margin-top:6px;background:var(--bg);border-radius:12px;padding:6px 10px">➕ <b>' + num(x.joined || 0) + ' kishi</b> «' + esc(x.chat) + '» ga qo\'shildi' +
            (tr ? ' <span class="tiny muted">· ' + num(x.joinedClick || 0) + ' tasi shu tugmani bosib' + (x.users ? ' (' + pct(x.joinedClick || 0, x.users) + '% bosganlardan)' : '') + '</span>' : '') + '</div>') : '') + '</div>';
    }).join('') + '</div>' : '<div class="small muted">Bu e\'londa tugma bo\'lmagan — bosishlarni sanab bo\'lmaydi.</div>';
    function plist(arr, extra) {
      return arr.map(function (u) {
        return '<div class="lrow" style="padding:8px 0;gap:8px"><span class="grow" style="min-width:0"><span style="display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' +
          '<a href="tg://user?id=' + u.id + '" style="color:inherit;text-decoration:none">' + esc(u.name) + '</a>' + (u.user ? ' <span class="muted" style="font-weight:500">@' + esc(u.user) + '</span>' : '') + '</span>' +
          (extra ? '<span class="tiny muted">' + extra(u) + '</span>' : '') + '</span></div>';
      }).join('');
    }
    var tab = A.bcTab || 'click';
    var tabs = '<div class="row"><button class="tab' + (tab === 'click' ? ' on' : '') + '" data-a="bc-tab" data-t="click">Bosganlar · ' + num(D.clickers.length) + '</button>' +
      '<button class="tab' + (tab === 'blocked' ? ' on' : '') + '" data-a="bc-tab" data-t="blocked">Bloklaganlar · ' + num(b.blocked) + '</button></div>';
    var list = tab === 'click'
      ? (D.clickers.length ? '<div class="card white list">' + plist(D.clickers, function (u) { return '👆 ' + esc(u.btn) + (u.n > 1 ? ' · ' + u.n + ' marta' : '') + ' · ' + dtm(u.when) + (u.joined ? ' · <b style="color:var(--mint-ink)">✅ qo\'shildi</b>' : ''); }) + '</div>' : '<div class="small muted">Hali hech kim tugma bosmagan.</div>')
      : (D.blockedUsers.length ? '<div class="card white list">' + plist(D.blockedUsers) + '</div>' : '<div class="small muted">Hech kim bloklamagan.</div>');
    return '<div class="screen">' + backRow() + '<h1 class="h-light" style="font-size:26px">E\'lon · ' + dtm(b.started) + '</h1>' +
      '<div class="card white" style="gap:6px"><span class="chip bg" style="align-self:flex-start">' + esc(b.segment) + ' · ' + esc(KIND[b.kind] || b.kind) + '</span>' +
      (b.preview ? '<div class="small" style="white-space:pre-wrap;line-height:1.45;max-height:160px;overflow:auto">' + esc(b.preview) + '</div>' : '') + '</div>' +
      bcNums({ total: b.total, sent: b.sent, blocked: b.blocked, failed: b.failed, skipped: b.skipped, clickers: D.clickers.length }) +
      (b.hasChannels ? '<div class="card mint" style="gap:4px;padding:12px 14px"><div class="num-light" style="font-size:24px">➕ ' + num(b.joined) + '</div><div class="tiny sub">kishi e\'londan keyin kanalga qo\'shildi' + (b.sent ? ' (' + pct(b.joined, b.sent) + '% yetib borganlardan)' : '') + '</div></div>' : '') +
      (b.leftAfter ? '<div class="small muted">Shu e\'lon yetib borgan ' + num(b.leftAfter) + ' kishi hozir botni bloklagan.</div>' : '') +
      btns + tabs + list + '</div>';
  }

  var KIND = { text: 'Matn', photo: 'Rasm', video: 'Video', animation: 'GIF', document: 'Fayl', audio: 'Audio', voice: 'Ovozli xabar', video_note: 'Dumaloq video', sticker: 'Stiker', poll: 'So\'rovnoma' };
  function draftCard() {
    var d = A.draft;
    var how = '<div class="small" style="line-height:1.55">1. Botga <b>/elon</b> deb yozing.<br>2. E\'lonni oddiy xabar qilib yuboring — qalin, qiya, havola, spoiler, emoji, rasm yoki video bilan.<br>' +
      '3. Shu yerga qayting: xabar <b>aynan siz yozgandek</b> boradi.</div>' +
      '<div class="small" style="line-height:1.55"><b>PostBot posti:</b> botdagi yozish maydoniga <b>@PostBot kod</b> ni yozing, <b>yubormang</b> — tepada chiqqan postni bosing. Tugmalari ranglari bilan saqlanadi. Kanaldan forward qilsangiz ham bo\'ladi.</div>';
    if (d === undefined) return '<div class="card white">' + loading() + '</div>';
    if (!d) return '<div class="card yellow" style="gap:10px"><span style="font-weight:600">Hali e\'lon yozilmagan</span>' + how +
      '<button class="soft-btn" data-a="draft-reload" style="background:#fff">Yozib bo\'ldim — yangilash</button></div>';
    return '<div class="card white" style="gap:10px"><div class="between"><span class="chip mint">' + esc(KIND[d.kind] || d.kind) + ' · tayyor</span>' +
      '<button class="chip" data-a="draft-del" style="border:0;cursor:pointer;color:#B3261E">O\'chirish</button></div>' +
      (d.preview ? '<div class="small" style="white-space:pre-wrap;line-height:1.45;max-height:180px;overflow:hidden">' + esc(d.preview) + (d.preview.length >= 300 ? '…' : '') + '</div>' : '') +
      ((d.kb || []).length ? '<div style="display:flex;flex-direction:column;gap:6px">' + d.kb.map(function (row) {
        return '<div class="row" style="gap:6px">' + row.map(function (b) {
          var bg = { success: '#3FA55B;color:#fff', danger: '#E0524B;color:#fff', primary: '#3E86E8;color:#fff' }[b.style] || 'var(--bg)';
          return '<span class="chip" style="flex:1;justify-content:center;font-weight:600;background:' + bg + '">' + esc(b.text) + '</span>';
        }).join('') + '</div>';
      }).join('') + '</div>' : '') +
      (d.lost ? '<div class="tiny" style="background:#F6C9CB;border-radius:12px;padding:8px 10px">' + d.lost + ' ta tugma (reaksiya/bosiladigan) ko\'chmaydi — faqat havolali tugmalar ishlaydi.</div>' : '') +
      '<div class="tiny muted" style="line-height:1.5">Bu faqat qisqa ko\'rinish. Haqiqiy ko\'rinishini «O\'zimga sinab ko\'rish» bilan tekshiring. Boshqa e\'lon uchun botga yana <b>/elon</b> deb yozing.</div>' +
      '<button class="soft-btn" data-a="draft-reload">Yangilash</button></div>';
  }
  function panelEditor(m) {
    return '<textarea data-m="text" rows="6" maxlength="3800" placeholder="Konkursimizda ishtirok eting…" style="' + fieldCss + '">' + esc(m.text) + '</textarea>' +
      '<div class="tiny muted" style="padding:0 6px">**qalin** va _qiya_ yozish mumkin.</div>' +
      (m.image ? '<div style="position:relative"><img class="puzzle-img" src="' + esc(m.image) + '" alt="">' +
        '<button class="round-btn" data-a="msg-img-del" aria-label="Rasmni olib tashlash" style="position:absolute;right:10px;top:10px;width:36px;height:36px">' + I.cross + '</button></div>'
        : '<button class="chip lg" data-a="msg-img" style="border:0;cursor:pointer;gap:6px;align-self:flex-start">' + I.image.replace(/20/g, '16') + 'Rasm qo\'shish</button>');
  }

  // ======================================================= SOZLAMALAR
  function intervalLabel(B) {
    var l = 'o\'chiq';
    B.intervals.forEach(function (i) { if (i.value === B.export_interval) l = i.label; });
    return l;
  }

  function screenSettings() {
    var B = A.bot;
    var channels = !A.ch ? loading() : (A.ch.length ? A.ch.map(function (c) {
      var sub = c.instagram
        ? 'Instagram · ' + num(c.joined) + ' kishi «Tekshirish»ni bosgan'
        : (c.members != null ? num(c.members) + ' obunachi · ' : '') + num(c.joined) + ' bot orqali (bugun ' + num(c.joined_today) + ')';
      var chip = c.instagram ? '<span class="chip pink">Instagram</span>' : (c.admin ? '<span class="chip mint">Bot admin</span>' : '<span class="chip pink">Admin emas</span>');
      return '<div class="lrow"><span class="ico lg ' + (c.instagram ? 'pink' : 'mint') + '">' + (c.instagram ? I.insta : I.speaker) + '</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(c.title) + '</span>' +
        '<span class="tiny muted">' + sub + '</span></span>' + chip +
        '<button class="round-btn" data-a="ch-del" data-id="' + c.id + '" aria-label="O\'chirish" style="width:34px;height:34px;background:var(--bg)">' + I.cross + '</button></div>';
    }).join('') : '<div class="small muted" style="padding:10px 0">Majburiy kanal yo\'q.</div>');

    var botCard = !B ? loading() :
      row('Bot ishlayapti', toggle(B.toggles.bot_enabled, 'tg-bot_enabled'), B.toggles.bot_enabled ? 'hamma foydalana oladi' : 'faqat adminlar uchun') +
      row('Do\'st ham obuna bo\'lsin', toggle(B.toggles.ref_requires_sub, 'tg-ref_requires_sub'), 'shunda taklif sanaladi') +
      row('G\'olibda obunani tekshirish', toggle(B.toggles.check_sub_on_draw, 'tg-check_sub_on_draw'), 'kanaldan chiqqanlar yutmaydi') +
      row('Natijani hammaga e\'lon qilish', toggle(B.toggles.announce_results, 'tg-announce_results'), 'g\'oliblar aniqlanganda') +
      row('Yangi foydalanuvchi xabari', toggle(B.toggles.notify_new_users, 'tg-notify_new_users'), 'log kanalga yoki adminlarga') +
      row('Harakatlar logi', toggle(B.toggles.log_actions, 'tg-log_actions'), 'obunachilarning barcha harakatlari log kanalga') +
      linkRow('go-log', 'Log kanal', B.log_chat ? (B.log_title || B.log_chat) : 'ulanmagan', 'yangi foydalanuvchilar xabari shu yerga') +
      linkRow('go-interval', 'Excel avtomatik', intervalLabel(B), 'foydalanuvchilar ro\'yxati') +
      linkRow('go-texts', 'Bot matnlari', '', 'start xabari, qoidalar, g\'oliblar, tugmalar…') +
      linkRow('go-admins', 'Adminlar', B.admins.length + ' ta', 'qo\'shish va olib tashlash');

    return '<div class="screen with-nav">' + top() +
      '<h1 class="h-light" style="margin-top:6px">Sozlamalar</h1>' +
      '<div class="card white list">' + head('Majburiy obuna') + channels +
      '<button class="lrow tapable" data-a="ch-add" style="width:100%;background:none;border:0;text-align:left"><span class="ico lg yellow">' + I.plus + '</span><span style="font-weight:600">Kanal yoki Instagram qo\'shish</span></button>' +
      '</div>' +
      '<div class="card white list">' + head('Bot') + botCard + '</div>' +
      '<button class="soft-btn" data-a="export-users" style="gap:6px">' + I.file + 'Foydalanuvchilar ro\'yxati (Excel)</button>' +
      '</div>' + nav('settings');
  }

  // ===================================================== BOT MATNLARI
  function screenTexts() {
    var T = A.texts;
    var body = !T ? loading() : T.groups.map(function (g) {
      return '<div class="label" style="margin-top:6px;color:var(--ink);font-weight:600">' + esc(g.title) + '</div>' +
        '<div class="card white list">' + g.items.map(function (it) {
          var marks = (it.media ? '<span class="chip lilac">rasm</span>' : '') + (it.buttons ? '<span class="chip peach">tugma</span>' : '') +
            (it.custom ? '<span class="chip mint">o\'zgargan</span>' : '');
          return '<button class="lrow tapable" data-a="text" data-k="' + it.key + '" style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left">' +
            '<span class="grow" style="min-width:0;font-weight:500">' + esc(it.title) + '</span>' +
            '<span class="row" style="gap:4px">' + marks + '</span>' + I.arrow + '</button>';
        }).join('') + '</div>';
    }).join('');
    return '<div class="screen">' + backRow() +
      '<h1 class="h-light">Bot matnlari</h1>' +
      '<div class="small muted" style="line-height:1.4">Botdan foydalanuvchilarga boradigan har bir xabar va tugma yozuvi. Xabarlarga rasm va tugma ham qo\'shish mumkin.</div>' +
      body + '</div>';
  }

  function screenText() {
    var t = A.text;
    if (!t) return '<div class="screen">' + backRow() + loading() + '</div>';
    var kinds = { html: 'Xabar', plain: 'Oddiy matn', button: 'Tugma yozuvi', alert: 'Oyna (tugma bosilganda)' };
    var ph = t.placeholders.length ? '<div class="row" style="flex-wrap:wrap;gap:6px"><span class="tiny muted">Bosing — matnga qo\'shiladi:</span>' +
      t.placeholders.map(function (p) { return '<button class="chip lilac" data-a="ph" data-p="' + esc(p) + '" style="border:0;cursor:pointer">{' + esc(p) + '}</button>'; }).join('') + '</div>' : '';
    var media = '';
    if (t.rich) {
      if (t.newImage) {
        media = '<div style="position:relative"><img class="puzzle-img" src="' + esc(t.newImage) + '" alt="">' +
          '<button class="round-btn" data-a="tx-img-del" aria-label="Rasmni olib tashlash" style="position:absolute;right:10px;top:10px;width:36px;height:36px">' + I.cross + '</button></div>';
      } else if (t.media_kind && !t.removeMedia) {
        media = '<div class="card lilac" style="flex-direction:row;align-items:center;gap:10px;padding:12px 14px"><span class="ico">' + I.image + '</span>' +
          '<span class="grow small" style="font-weight:500">Xabarga ' + esc(t.media_kind) + ' biriktirilgan</span>' +
          '<button class="chip" data-a="tx-img" style="border:0;cursor:pointer">Almashtirish</button>' +
          '<button class="round-btn" data-a="tx-img-del" aria-label="O\'chirish" style="width:34px;height:34px">' + I.cross + '</button></div>';
      } else {
        media = '<button data-a="tx-img" style="height:72px;border-radius:20px;border:2px dashed #D5DAE1;background:transparent;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:8px;color:var(--muted);font-weight:600">' +
          I.image + 'Rasm qo\'shish (ixtiyoriy)</button>';
      }
    }
    var rows = t.kind === 'button' ? 2 : (t.kind === 'alert' ? 3 : 9);
    return '<div class="screen">' +
      backRow(t.custom ? '<span class="chip mint">o\'zgartirilgan</span>' : '<span class="chip">standart</span>') +
      '<div class="small muted" style="font-weight:500">' + esc(kinds[t.kind] || '') + '</div>' +
      '<h1 class="h-light" style="font-size:28px">' + esc(t.title) + '</h1>' +
      '<textarea data-t="text" rows="' + rows + '" maxlength="' + t.limit + '" style="' + fieldCss + ';font-size:15px;line-height:1.45">' + esc(t.text) + '</textarea>' +
      (t.kind === 'html' ? '<div class="tiny muted" style="padding:0 6px;line-height:1.5">&lt;b&gt;qalin&lt;/b&gt;, &lt;i&gt;kursiv&lt;/i&gt;, &lt;a href="https://..."&gt;havola&lt;/a&gt; ishlaydi.</div>' : '') +
      ph + media +
      (t.rich ? '<details' + (t.buttons_text ? ' open' : '') + ' style="background:#fff;border-radius:20px;padding:12px 14px"><summary style="font-weight:600;cursor:pointer">Tugmalar (ixtiyoriy)</summary>' +
        '<textarea data-t="buttons" rows="3" placeholder="Kanal - @kanal" style="' + fieldCss + ';background:var(--bg);margin:10px 0 8px">' + esc(t.buttons_text) + '</textarea>' + BUTTONS_HELP + '</details>' : '') +
      '<button class="pill-btn tall" data-a="tx-save">Saqlash<span class="arrow">' + I.check + '</span></button>' +
      '<button class="soft-btn" data-a="tx-preview" style="gap:6px">' + I.eye + 'Botda ko\'rish (saqlangani)</button>' +
      (t.custom ? '<button class="soft-btn" data-a="tx-reset" style="color:var(--ember)">Standartga qaytarish</button>' : '') +
      '</div>';
  }

  // ========================================================= ADMINLAR
  function screenAdmins() {
    var B = A.bot;
    var list = !B ? loading() : '<div class="card white list">' + B.admins.map(function (a) {
      return '<div class="lrow"><span class="avatar" style="background:' + (a.main ? 'var(--yellow)' : 'var(--lilac)') + '">' + esc((a.name || '?')[0].toUpperCase()) + '</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(a.name || 'Nomaʼlum') + (a.me ? ' <span class="muted" style="font-weight:500">(siz)</span>' : '') + '</span>' +
        '<span class="tiny muted">' + a.id + (a.username ? ' · @' + esc(a.username) : '') + '</span></span>' +
        (a.main ? '<span class="chip yellow">asosiy</span>' : (B.can_manage ? '<button class="round-btn" data-a="adm-del" data-id="' + a.id + '" aria-label="O\'chirish" style="width:34px;height:34px;background:var(--bg)">' + I.cross + '</button>' : '')) +
        '</div>';
    }).join('') +
      (B.can_manage ? '<button class="lrow tapable" data-a="adm-add" style="width:100%;background:none;border:0;text-align:left"><span class="ico lg yellow">' + I.plus + '</span><span style="font-weight:600">Admin qo\'shish</span></button>' : '') +
      '</div>';
    return '<div class="screen">' + backRow() + '<h1 class="h-light">Adminlar</h1>' + list +
      '<div class="tiny muted" style="padding:0 6px;line-height:1.5">' + (B && B.can_manage
        ? 'Yangi admin avval botga /start bosgan bo\'lishi kerak. Telegram ID ni @userinfobot orqali bilish mumkin.'
        : 'Adminlarni faqat asosiy adminlar qo\'sha oladi.') + ' Asosiy adminlar serverdagi .env faylida (ADMIN_IDS).</div></div>';
  }

  // ------------------------------------------------------------ oynalar
  function textSheet(title, placeholder, value, onSave, opts) {
    opts = opts || {};
    var bg = document.createElement('div');
    bg.className = 'sheet-bg';
    bg.innerHTML = '<div class="sheet pop"><div style="font-size:22px;font-weight:500">' + esc(title) + '</div>' +
      (opts.help ? '<div class="small muted" style="line-height:1.5">' + opts.help + '</div>' : '') +
      (opts.multi ? '<textarea rows="3" placeholder="' + esc(placeholder) + '">' + esc(value) + '</textarea>'
        : '<input placeholder="' + esc(placeholder) + '" value="' + esc(value) + '"' + (opts.numeric ? ' inputmode="numeric"' : '') + '>') +
      (opts.second ? '<input data-second placeholder="' + esc(opts.second) + '">' : '') +
      '<button class="pill-btn" data-save>' + esc(opts.button || 'Saqlash') + '<span class="arrow">' + I.check + '</span></button>' +
      '<button class="soft-btn" data-cancel>Bekor qilish</button></div>';
    document.body.appendChild(bg);
    var input = bg.querySelector('input,textarea');
    input.focus();
    bg.addEventListener('click', function (e) {
      if (e.target === bg || e.target.closest('[data-cancel]')) bg.remove();
      if (e.target.closest('[data-save]')) {
        var second = bg.querySelector('[data-second]');
        onSave(input.value.trim(), function () { bg.remove(); }, second ? second.value.trim() : '');
      }
    });
  }

  function choiceSheet(title, options, current, onPick, footer) {
    var bg = document.createElement('div');
    bg.className = 'sheet-bg';
    bg.innerHTML = '<div class="sheet pop" style="max-height:88vh;overflow:auto"><div style="font-size:22px;font-weight:500">' + esc(title) + '</div>' +
      '<div class="card white list">' + options.map(function (o) {
        var on = o[0] === current;
        return '<button class="lrow tapable" data-v="' + esc(o[0]) + '" style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left;font-weight:' + (on ? 700 : 500) + '">' +
          '<span class="grow">' + esc(o[1]) + '</span>' + (on ? I.check : I.arrow) + '</button>';
      }).join('') + '</div>' + (footer || '') + '<button class="soft-btn" data-cancel>Bekor qilish</button></div>';
    document.body.appendChild(bg);
    bg.addEventListener('click', function (e) {
      var item = e.target.closest('[data-v]');
      if (item) { bg.remove(); onPick(item.dataset.v); return; }
      var extra = e.target.closest('[data-extra]');
      if (extra) { bg.remove(); onPick(null, extra.dataset.extra); return; }
      if (e.target === bg || e.target.closest('[data-cancel]')) bg.remove();
    });
  }

  // ------------------------------------------------------------- yuklash
  function load(path, key, cb) {
    api(path).then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      A[key] = key === 'ch' ? r.items : key === 'aud' ? r.items : r;
      if (cb) cb(); else rerender();
    });
  }

  function loadDraft() {
    api('/api/admin/ad-draft').then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      A.draft = r.draft;
      if (S.screen === 'send') rerender();
    });
  }

  function pollJob() {
    clearTimeout(A.jobTimer);
    api('/api/admin/broadcast').then(function (r) {
      if (!r.ok) return;
      A.job = r.job;
      if (S.screen === 'send') rerender();
      if (A.job && !A.job.done) A.jobTimer = setTimeout(pollJob, 1500);
      else if (A.job && A.job.done && !A.job.test) load('/api/admin/audiences', 'aud');
    });
  }

  function open(screen) {
    if (screen === 'home') { A.ov = null; load('/api/admin/overview', 'ov'); load('/api/admin/activity', 'act'); }
    if (screen === 'contest') { load('/api/admin/contest', 'ct'); }
    if (screen === 'live') {
      load('/api/admin/contest/live', 'live', function () {
        if (A.liveTest) { A.live.test = true; A.live.picked = []; A.live.closed = false; A.live.drawn = false; }
        rerender();
      });
    }
    if (screen === 'send') { load('/api/admin/audiences', 'aud'); pollJob(); loadDraft(); }
    if (screen === 'settings') { load('/api/admin/channels', 'ch'); load('/api/admin/bot', 'bot'); }
    if (screen === 'texts') { load('/api/admin/texts', 'texts'); }
    if (screen === 'admins') { load('/api/admin/bot', 'bot'); }
    if (screen === 'bcs') { A.bcs = null; load('/api/admin/broadcasts', 'bcs'); }
    if (screen === 'bc') { A.bc = null; load('/api/admin/broadcasts/' + A.bcId, 'bc'); }
    show(screen);
  }

  function openText(key, back) {
    A.text = null;
    A.textBack = back || 'texts';
    show('text');
    api('/api/admin/text/' + key).then(function (r) {
      if (!r.ok) { toast(r.message); open(A.textBack); return; }
      r.newImage = ''; r.removeMedia = false;
      A.text = r;
      rerender();
    });
  }

  function back() {
    if (S.screen === 'text') { open(A.textBack || 'texts'); return; }
    if (S.screen === 'texts' || S.screen === 'admins') { open('settings'); return; }
    if (S.screen === 'live') { if (!WH.spin) open('contest'); return; }
    if (S.screen === 'bc') { open('bcs'); return; }
    if (S.screen === 'bcs') { open('send'); return; }
    if (tg) tg.close();
  }

  function saveBot(data, note) {
    api('/api/admin/bot', data).then(function (r) {
      if (!r.ok) { toast(r.message); load('/api/admin/bot', 'bot'); return; }
      if (note) toast(note);
      load('/api/admin/bot', 'bot');
    });
  }

  function saveContest(data, note) {
    return api('/api/admin/contest', data).then(function (r) {
      if (!r.ok) { toast(r.message); load('/api/admin/contest', 'ct'); return; }
      A.ct = r;
      toast(r.note || note || 'Saqlandi');
      rerender();
    });
  }

  function sendBroadcast(test) {
    var m = A.msg;
    var box = document.querySelector('[data-m="text"]');
    if (box) m.text = box.value;
    var fromBot = m.source === 'bot';
    if (fromBot && !A.draft) { toast("Avval botga /elon deb yozib, e'lonni yuboring."); return; }
    if (!fromBot && !m.text.trim() && !m.image) { toast('Xabar matnini yozing.'); return; }
    var go = function () {
      api('/api/admin/broadcast', { segment: m.segment, source: fromBot ? 'bot' : 'panel', text: m.text, image: m.image, buttons: m.buttons, test: !!test }).then(function (r) {
        if (!r.ok) { toast(r.message); return; }
        A.job = r.job;
        if (!test && !fromBot) { m.text = ''; m.image = ''; m.buttons = ''; }
        haptic('success');
        rerender();
        pollJob();
      });
    };
    if (test) { go(); return; }
    var count = 0;
    (A.aud || []).forEach(function (a) { if (a.key === m.segment) count = a.count; });
    confirmBox(num(count) + " kishiga e'lon yuborilsinmi?").then(function (ok) { if (ok) go(); });
  }

  var LIMITS = { required: [1, 10000], rounds: [1, 365], winners_count: [1, 1000] };

  // ---------------------------------------------------------------- hodisalar
  app.addEventListener('input', function (e) {
    var t = e.target;
    if (t.dataset.m) A.msg[t.dataset.m] = t.value;
    if (t.dataset.t && A.text) A.text[t.dataset.t === 'text' ? 'text' : 'buttons_text'] = t.value;
  });

  app.addEventListener('change', function (e) {
    var t = e.target;
    if (t.dataset.c === 'draw_at' && t.value) saveContest({ draw_at: t.value }, 'Sana saqlandi');
  });

  app.addEventListener('click', function (e) {
    var el = e.target.closest('[data-a]');
    if (!el) return;
    // Tugma bosildi — yozish tugadi (aks holda `rerender` kechiktirilib qolardi).
    if (typing() && document.activeElement !== el) document.activeElement.blur();
    var a = el.dataset.a, c = A.ct;
    tap();
    switch (a) {
      case 'tab': open(el.dataset.to); break;
      case 'back': back(); break;
      case 'export-users':
        api('/api/admin/export-users', {}).then(function (r) { toast(r.ok ? 'Fayl botga yuborildi (' + num(r.total) + ' kishi)' : r.message); });
        break;

      // konkurs
      case 'step':
        var k = el.dataset.k, lim = LIMITS[k], cur = +c[k];
        var next = Math.min(lim[1], Math.max(lim[0], cur + (+el.dataset.d)));
        if (next === cur) return;
        c[k] = next;
        rerender();
        clearTimeout(A.stepTimer);
        A.stepTimer = setTimeout(function () { var d = {}; d[k] = next; saveContest(d); }, 700);
        break;
      case 'num':
        var key = el.dataset.k;
        textSheet({ required: 'Takliflar soni (N)', rounds: 'Kunlar soni', winners_count: 'G\'oliblar soni' }[key], 'Son', String(c[key]), function (v, close) {
          var d = {}; d[key] = v;
          api('/api/admin/contest', d).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); A.ct = r; toast(r.note || 'Saqlandi'); rerender();
          });
        }, { numeric: true });
        break;
      case 'ct-toggle':
        var activate = c.status !== 'active';
        api('/api/admin/contest/toggle', { active: activate }).then(function (r) {
          if (!r.ok) { haptic('error'); toast(r.message); return; }
          A.ct = r; haptic('success'); toast(activate ? 'Konkurs boshlandi' : 'Konkurs to\'xtatildi'); rerender();
        });
        break;
      case 'ct-prize': openText('prize_text', 'contest'); break;
      case 'ct-export':
        api('/api/admin/contest/export-pool', {}).then(function (r) { toast(r.ok ? 'Fayl botga yuborildi (' + num(r.total) + ' kishi)' : r.message); });
        break;
      case 'go-live': A.live = null; A.liveTest = false; open('live'); break;
      case 'live-back': open('contest'); break;
      case 'live-spin': liveSpin(el); break;
      case 'live-next': A.live = null; open('live'); break;
      case 'ct-test': A.live = null; A.liveTest = true; open('live'); break;
      case 'live-retest': A.live = null; open('live'); break;
      case 'ct-new':
        confirmBox('Joriy konkurs arxivlanadi, takliflar hisobi 0 dan boshlanadi. Sozlamalar saqlanadi, sana qayta belgilanadi. Davom etamizmi?').then(function (ok) {
          if (!ok) return;
          api('/api/admin/contest/new', {}).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            A.ct = r; toast('Yangi konkurs yaratildi. Sanani belgilab, «Boshlash»ni bosing.'); rerender(); window.scrollTo(0, 0);
          });
        });
        break;
      case 'write': openLink('https://t.me/' + el.dataset.u); break;
      case 'ct-post':
        choiceSheet('Qaysi kanalga joylansin?', c.channels.map(function (ch) { return [String(ch.chat_id), ch.title]; }), null, function (chat, extra) {
          if (extra === 'preview') {
            api('/api/admin/contest/post', { preview: true }).then(function (r) { toast(r.ok ? 'Post sizga yuborildi — botda ko\'ring' : r.message); });
            return;
          }
          if (extra === 'other') {
            textSheet('Boshqa kanal', '@kanal yoki -100… ID', '', function (v, close) {
              api('/api/admin/contest/post', { chat: v }).then(function (r) {
                if (!r.ok) { toast(r.message); return; }
                close(); haptic('success'); toast('Kanalga e\'lon qilindi!');
              });
            }, { button: 'Joylash', help: 'Bot o\'sha kanalda admin bo\'lishi kerak.' });
            return;
          }
          confirmBox('G\'oliblar ro\'yxati kanalga joylansinmi?').then(function (ok) {
            if (!ok) return;
            api('/api/admin/contest/post', { chat: chat }).then(function (r) {
              if (!r.ok) { toast(r.message); return; }
              haptic('success'); toast('Kanalga e\'lon qilindi!');
            });
          });
        }, '<button class="soft-btn" data-extra="other">Boshqa kanal…</button>' +
          '<button class="soft-btn" data-extra="preview" style="gap:6px">' + I.eye + 'Avval o\'zimga ko\'rish</button>' +
          '<div class="tiny muted" style="padding:0 6px;line-height:1.5">Oxirgi o\'yin g\'oliblari joylanadi. Post matni «Bot matnlari → G\'oliblar» bo\'limidan olinadi.</div>');
        break;

      // e'lon
      case 'seg': A.msg.segment = el.dataset.k; rerender(); break;
      case 'msg-img': uploadImage(function (url) { A.msg.image = url; rerender(); }); break;
      case 'msg-img-del': A.msg.image = ''; rerender(); break;
      case 'send': sendBroadcast(false); break;
      case 'bcs-open': open('bcs'); break;
      case 'bc-open': A.bcId = el.dataset.id; A.bcTab = 'click'; open('bc'); break;
      case 'bc-tab': A.bcTab = el.dataset.t; rerender(); break;
      case 'send-test': sendBroadcast(true); break;
      case 'src': A.msg.source = el.dataset.s; if (A.msg.source === 'bot') loadDraft(); rerender(); break;
      case 'draft-reload': A.draft = undefined; rerender(); loadDraft(); break;
      case 'draft-del':
        confirmBox("Saqlangan e'lon o'chirilsinmi?").then(function (ok) {
          if (ok) api('/api/admin/ad-draft/delete', {}).then(function () { A.draft = null; rerender(); });
        });
        break;
      case 'send-stop':
        confirmBox("E'lon yuborish to'xtatilsinmi? Yuborilganlar qoladi, qolganlarga bormaydi.").then(function (ok) {
          if (!ok) return;
          api('/api/admin/broadcast/stop', {}).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            A.job = r.job; haptic('success'); rerender(); pollJob();
          });
        });
        break;

      // kanallar
      case 'ch-add':
        textSheet("Kanal yoki Instagram qo'shish", '@kanal, https://t.me/kanal yoki Instagram havolasi', '', function (v, close, title) {
          if (!v) return;
          api('/api/admin/channel', { ref: v, title: title }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); haptic('success'); toast('Qo\'shildi: ' + r.title); load('/api/admin/channels', 'ch');
          });
        }, {
          button: 'Qo\'shish', second: 'Nomi (faqat Instagram uchun, ixtiyoriy)',
          help: '<b>Telegram:</b> avval botni kanalga admin qiling, so\'ng @username yoki ID (-100…) yozing. Yopiq kanal: botni admin qilsangiz, bot sizga kanal ID sini yuboradi — shuni yozing, xohlasangiz havola bilan: <i>-100… https://t.me/+havola</i>. «So\'rov bilan qo\'shilish» havolasi bo\'lsa, so\'rov yuborgan odam obuna bo\'lgan hisoblanadi (botda «Qo\'shilish so\'rovlarini boshqarish» huquqi yoqilgan bo\'lsin).<br>' +
            '<b>Instagram:</b> sahifa havolasini yozing. Obunani bot tekshira olmaydi — foydalanuvchi havolani ochib «Tekshirish»ni bosgach o\'tadi.'
        });
        break;
      case 'ch-del':
        confirmBox('Majburiy ro\'yxatdan olib tashlansinmi?').then(function (ok) {
          if (!ok) return;
          api('/api/admin/channel/' + el.dataset.id + '/delete', {}).then(function (r) { if (!r.ok) toast(r.message); load('/api/admin/channels', 'ch'); });
        });
        break;

      // bot sozlamalari
      case 'tg-bot_enabled':
      case 'tg-ref_requires_sub':
      case 'tg-check_sub_on_draw':
      case 'tg-announce_results':
      case 'tg-notify_new_users':
      case 'tg-log_actions':
        var tk = a.slice(3), tv = {};
        tv[tk] = !A.bot.toggles[tk];
        var apply = function () { A.bot.toggles[tk] = tv[tk]; rerender(); saveBot(tv, 'Saqlandi'); };
        if (tk === 'bot_enabled') {
          confirmBox(tv[tk] ? 'Bot hamma uchun yoqilsinmi?' : 'Bot o\'chirilsinmi? Faqat adminlar foydalana oladi.').then(function (ok) { if (ok) apply(); });
        } else apply();
        break;
      case 'go-log':
        textSheet('Log kanal', '@kanal yoki -100… ID', '', function (v, close) {
          if (!v) {
            api('/api/admin/log-chat/delete', {}).then(function (r) { close(); toast(r.ok ? 'Log kanal o\'chirildi' : r.message); load('/api/admin/bot', 'bot'); });
            return;
          }
          api('/api/admin/log-chat', { ref: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); toast('Ulandi: ' + r.title); load('/api/admin/bot', 'bot');
          });
        }, { help: 'Yopiq kanal yoki guruh yarating, botni u yerga admin qiling. Bo\'sh qoldirib saqlasangiz — log kanal o\'chiriladi.' });
        break;
      case 'go-interval':
        choiceSheet('Excel qanchalik tez-tez yuborilsin?', A.bot.intervals.map(function (i) { return [String(i.value), i.label]; }), String(A.bot.export_interval), function (v) {
          if (v !== null) saveBot({ export_interval: +v }, 'Saqlandi');
        });
        break;
      case 'go-texts': open('texts'); break;
      case 'go-admins': open('admins'); break;
      case 'adm-add':
        textSheet("Admin qo'shish", 'Telegram ID (masalan 123456789)', '', function (v, close) {
          api('/api/admin/admins', { id: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); toast('Admin qilindi: ' + r.name); load('/api/admin/bot', 'bot');
          });
        }, { numeric: true });
        break;
      case 'adm-del':
        confirmBox('Adminlikdan olinsinmi?').then(function (ok) {
          if (!ok) return;
          api('/api/admin/admins/' + el.dataset.id + '/delete', {}).then(function (r) { if (!r.ok) toast(r.message); load('/api/admin/bot', 'bot'); });
        });
        break;

      // matnlar
      case 'text': openText(el.dataset.k); break;
      case 'ph':
        var box = document.querySelector('[data-t="text"]');
        if (box) {
          var ins = '{' + el.dataset.p + '}', pos = box.selectionStart || box.value.length;
          box.value = box.value.slice(0, pos) + ins + box.value.slice(pos);
          A.text.text = box.value;
          box.focus();
        }
        break;
      case 'tx-img': uploadImage(function (url) { A.text.newImage = url; A.text.removeMedia = false; rerender(); }); break;
      case 'tx-img-del':
        if (A.text.newImage) A.text.newImage = ''; else A.text.removeMedia = true;
        rerender();
        break;
      case 'tx-save':
        var tx = A.text, body = { text: tx.text };
        if (tx.rich) {
          body.buttons = tx.buttons_text || '';
          if (tx.newImage) body.image = tx.newImage;
          if (tx.removeMedia) body.remove_media = true;
        }
        api('/api/admin/text/' + tx.key, body).then(function (r) {
          if (!r.ok) { haptic('error'); toast(r.message); return; }
          haptic('success');
          toast(r.note ? 'Saqlandi. ' + r.note : 'Saqlandi');
          openText(tx.key, A.textBack);
        });
        break;
      case 'tx-preview':
        api('/api/admin/text/' + A.text.key + '/preview', {}).then(function (r) { toast(r.ok ? 'Botga yuborildi — chatni oching' : r.message); });
        break;
      case 'tx-reset':
        confirmBox('Matn, rasm va tugmalar standart holatga qaytarilsinmi?').then(function (ok) {
          if (!ok) return;
          api('/api/admin/text/' + A.text.key + '/reset', {}).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            toast('Standart holat tiklandi'); openText(A.text.key, A.textBack);
          });
        });
        break;
    }
  });

  // ---------------------------------------------------------------- chizish
  function render() {
    var html;
    switch (S.screen) {
      case 'contest': html = screenContest(); break;
      case 'live': html = screenLive(); break;
      case 'send': html = screenSend(); break;
      case 'settings': html = screenSettings(); break;
      case 'texts': html = screenTexts(); break;
      case 'text': html = screenText(); break;
      case 'admins': html = screenAdmins(); break;
      case 'bcs': html = screenBcs(); break;
      case 'bc': html = screenBc(); break;
      default: html = screenHome();
    }
    app.innerHTML = html;
    if (S.screen === 'live') wheelInit();
    if (tg && tg.BackButton) {
      if (['texts', 'text', 'admins', 'live', 'bcs', 'bc'].indexOf(S.screen) >= 0) tg.BackButton.show(); else tg.BackButton.hide();
    }
  }

  // Taymerlar
  setInterval(function () {
    document.querySelectorAll('[data-countdown]').forEach(function (el) { el.textContent = left(el.dataset.countdown); });
  }, 1000);

  // ------------------------------------------------------------------ start
  if (!tg || !tg.initData) { fatal("Admin panelni Telegram ichidan oching."); return; }
  tg.ready();
  tg.expand();
  try { tg.setHeaderColor('#F6EEE2'); tg.setBackgroundColor('#F6EEE2'); } catch (e) { /* eski versiya */ }
  if (tg.BackButton) tg.BackButton.onClick(back);

  api('/api/me').then(function (r) {
    if (!r.ok) { fatal(r.message); return; }
    if (!r.is_admin) { fatal('Bu panel faqat bot adminlari uchun.'); return; }
    A.me = r;
    open(location.hash === '#contest' ? 'contest' : location.hash === '#admin-send' ? 'send' : 'home');
  });
})();
