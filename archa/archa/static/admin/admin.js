/* Archa — admin panel (Telegram Mini App, /admin).
   Ekranlar: Boshqaruv · Cheklar · E'lon · Sozlamalar (+ tilaklar, bot matnlari, adminlar). */
(function () {
  'use strict';

  var tg = window.Telegram && window.Telegram.WebApp;
  var app = document.getElementById('app');
  var qs = new URLSearchParams(location.search);
  var S = { screen: qs.get('tab') === 'orders' ? 'orders' : 'home' };
  var A = {
    ov: null, orders: null, ordersTab: 'review', wishes: null, wishQuery: '',
    set: null, aud: null, job: null, admins: null, text: null,
    msg: { segment: 'all', text: '', lang: '', split: false, texts: {}, tab: 'uz', button: true, file: null, preview: '', appWish: false, appKind: 'gold',
      appText: "Archangiz bo'sh turmasin! Yangi yilingiz muborak bo'lsin, orzularingiz ushalsin. Endi havolani do'stlaringizga yuboring — ular ham tilak ossin 🎄" },
    kinds: null, appAuthor: '',
    timer: null, jobTimer: null
  };
  var KINDS = { red: 'qizil o\'yinchoq', gold: 'oltinrang o\'yinchoq', blue: "ko'k o'yinchoq", green: 'yashil o\'yinchoq', silver: 'kumush o\'yinchoq', pink: 'pushti o\'yinchoq', purple: 'binafsha o\'yinchoq', naqsh: 'naqshli o\'yinchoq', kristall: 'kristall o\'yinchoq', yulduz: 'oltin yulduz' };
  var MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];

  if (tg) { try { tg.ready(); tg.expand(); tg.setHeaderColor('#F6EEE2'); tg.setBackgroundColor('#F6EEE2'); if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); } catch (e) { /* eski versiya */ } }

  // ---------------------------------------------------------------- ikonlar
  function svg(d, w, sw) {
    return '<svg width="' + (w || 18) + '" height="' + (w || 18) + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="' + (sw || 2) +
      '" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + d + '</svg>';
  }
  var I = {
    arrow: svg('<path d="M7 17 17 7M8 7h9v9"></path>'),
    back: svg('<path d="m15 18-6-6 6-6"></path>'),
    check: svg('<path d="M20 6 9 17l-5-5"></path>'),
    cross: svg('<path d="M6 6l12 12M18 6 6 18"></path>'),
    plus: svg('<path d="M12 5v14M5 12h14"></path>', 18, 2.4),
    minus: svg('<path d="M5 12h14"></path>', 18, 2.4),
    grid: svg('<rect x="3" y="3" width="7" height="7" rx="2"></rect><rect x="14" y="3" width="7" height="7" rx="2"></rect><rect x="3" y="14" width="7" height="7" rx="2"></rect><rect x="14" y="14" width="7" height="7" rx="2"></rect>', 20),
    receipt: svg('<path d="M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6M9 16h3"></path>', 20),
    mega: svg('<path d="M3 11v2a1 1 0 0 0 1 1h3l8 5V5L7 10H4a1 1 0 0 0-1 1zM19 9a4 4 0 0 1 0 6"></path>', 20),
    gear: svg('<circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"></path>', 20),
    tree: svg('<path d="M12 2 6 10h3l-4 6h5v4h4v-4h5l-4-6h3z"></path>'),
    ball: svg('<circle cx="12" cy="14" r="7"></circle><path d="M10 7V5h4v2M12 3v2"></path>'),
    gift: svg('<rect x="3" y="8" width="18" height="4" rx="1"></rect><path d="M12 8v13M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7M7.5 8a2.5 2.5 0 0 1 0-5C11 3 12 8 12 8s1-5 4.5-5a2.5 2.5 0 0 1 0 5"></path>'),
    users: svg('<circle cx="9" cy="8" r="3.5"></circle><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M17 8v6M14 11h6"></path>'),
    file: svg('<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M12 18v-6M9 15l3 3 3-3"></path>'),
    image: svg('<rect x="3" y="4" width="18" height="16" rx="3"></rect><circle cx="9" cy="10" r="2"></circle><path d="m21 16-5-5-9 9"></path>', 20, 1.8),
    music: svg('<path d="M9 18V5l12-2v13"></path><circle cx="6" cy="18" r="3"></circle><circle cx="18" cy="16" r="3"></circle>'),
    play: svg('<path d="M7 4v16l13-8z"></path>'),
    pause: svg('<path d="M7 4h4v16H7zM14 4h4v16h-4z"></path>'),
    eye: svg('<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"></path><circle cx="12" cy="12" r="3"></circle>'),
    eyeOff: svg('<path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4.1M6.1 6.1C3.6 7.8 2 12 2 12s3.5 7 10 7c1.6 0 3-.4 4.3-1"></path>'),
    speaker: svg('<path d="M4 11v2a1 1 0 0 0 1 1h2l5 4V6L7 10H5a1 1 0 0 0-1 1zM16 9a4 4 0 0 1 0 6"></path>'),
    coins: svg('<ellipse cx="9" cy="7" rx="6" ry="3"></ellipse><path d="M3 7v4c0 1.7 2.7 3 6 3s6-1.3 6-3V7M3 11v4c0 1.7 2.7 3 6 3 1 0 2-.1 2.8-.4M15 13.5c0-1.4 2.7-2.5 6-2.5M15 13.5V17c0 1.4 2.7 2.5 6 2.5"></path>', 20),
    copy: svg('<rect x="9" y="9" width="12" height="12" rx="3"></rect><path d="M5 15V5a2 2 0 0 1 2-2h10"></path>'),
    search: svg('<circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.5-3.5"></path>'),
    santa: svg('<path d="M5.5 10.5C5.5 6.4 8.4 3.5 12 3.5c2.6 0 4.6 1.4 5.7 3.6"/><circle cx="19" cy="8.6" r="1.4"/><rect x="4.5" y="10.5" width="15" height="3" rx="1.5"/><path d="M5.8 13.5v1.7c0 1.6.6 3 1.6 3.9.6 1.2 1.6 1.9 2.6 1.9.6.5 1.3.7 2 .7s1.4-.2 2-.7c1 0 2-.7 2.6-1.9 1-.9 1.6-2.3 1.6-3.9v-1.7"/>', 20)
  };

  // ------------------------------------------------------------- yordamchi
  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function num(n) { return String(n == null ? 0 : n).replace(/\B(?=(\d{3})+(?!\d))/g, ' '); }
  function som(n) { return num(n) + " so'm"; }
  function haptic(t) { try { tg.HapticFeedback.notificationOccurred(t); } catch (e) { /* yo'q */ } }
  function tap() { try { tg.HapticFeedback.impactOccurred('light'); } catch (e) { /* yo'q */ } }
  function pct(a, b) { return b ? Math.round(a * 100 / b) : 0; }
  // Toshkent vaqti (UTC+5) bilan sana
  function when(iso) {
    var d = new Date(new Date(iso).getTime() + 5 * 3600000);
    if (isNaN(d)) return '';
    function p(x) { return (x < 10 ? '0' : '') + x; }
    return d.getUTCDate() + '-' + MONTHS[d.getUTCMonth()] + ', ' + p(d.getUTCHours()) + ':' + p(d.getUTCMinutes());
  }
  function left(iso) {
    var ms = Math.max(new Date(iso).getTime() - Date.now(), 0);
    var s = Math.floor(ms / 1000), d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
    function p(x) { return (x < 10 ? '0' : '') + x; }
    return (d > 0 ? d + ' kun ' : '') + p(h) + ':' + p(m) + ':' + p(sec);
  }
  function toast(text) {
    var el = document.createElement('div');
    el.className = 'toast pop';
    el.textContent = text;
    document.body.appendChild(el);
    setTimeout(function () { el.remove(); }, 2800);
  }
  function auth() {
    if (tg && tg.initData) return { Authorization: 'tma ' + tg.initData };
    if (qs.get('dev')) return { Authorization: 'dev ' + qs.get('dev') + ':' + (qs.get('name') || 'Admin') };
    return {};
  }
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
  function upload(path, fd) { return request(path, { method: 'POST', headers: auth(), body: fd }); }
  function confirmBox(text) {
    return new Promise(function (resolve) {
      if (tg && tg.showConfirm && tg.isVersionAtLeast && tg.isVersionAtLeast('6.2')) tg.showConfirm(text, resolve);
      else resolve(window.confirm(text));
    });
  }
  function pickFile(accept, cb) {
    var input = document.createElement('input');
    input.type = 'file';
    input.accept = accept;
    input.onchange = function () { if (input.files[0]) cb(input.files[0]); };
    input.click();
  }

  // ------------------------------------------------------------- render
  function show(screen) { S.screen = screen; render(); window.scrollTo(0, 0); }
  function rerender() { var y = window.scrollY; render(); window.scrollTo(0, y); }
  function render() {
    var html;
    switch (S.screen) {
      case 'orders': html = screenOrders(); break;
      case 'send': html = screenSend(); break;
      case 'settings': html = screenSettings(); break;
      case 'wishes': html = screenWishes(); break;
      case 'santa': html = screenSanta(); break;
      case 'texts': html = screenTexts(); break;
      case 'text': html = screenText(); break;
      case 'admins': html = screenAdmins(); break;
      case 'users': html = screenUsers(); break;
      case 'balls': html = screenBalls(); break;
      case 'sales': html = screenSales(); break;
      case 'finance': html = screenFinance(); break;
      case 'growth': html = screenGrowth(); break;
      case 'gifts': html = screenGifts(); break;
      case 'posts': html = screenPosts(); break;
      default: html = screenHome();
    }
    app.innerHTML = html;
    var np = app.querySelector('[data-newspage]');
    if (np && A.newsClick) np.addEventListener('click', A.newsClick);
    loadReceipts();
    loadWishMedia();
    if (tg && tg.BackButton) {
      if (['wishes', 'santa', 'texts', 'text', 'admins', 'users', 'gifts', 'finance', 'growth'].indexOf(S.screen) >= 0 || (S.screen === 'posts' && !S.poster)) tg.BackButton.show(); else tg.BackButton.hide();
    }
  }
  function loading() { return '<div class="loader" style="min-height:50vh"><span></span></div>'; }

  function top() {
    return '<div class="between">' +
      '<button class="row" data-a="exit" style="height:40px;padding:0 14px 0 10px;border-radius:999px;background:#fff;border:0;font-size:14px;font-weight:600;gap:6px;cursor:pointer">' +
      I.tree + 'Archaga</button>' +
      '<span class="brand" style="font-size:12px;color:var(--muted)">Admin panel</span>' +
      '<span class="ico yellow lg" style="font-weight:700;font-size:15px">A</span></div>';
  }
  function nav(active) {
    var items = [['home', I.grid, 'Boshqaruv'], ['orders', I.receipt, 'Cheklar'], ['send', I.mega, "E'lon"], ['settings', I.gear, 'Sozlamalar']]
      .filter(function (it) { return S.boss || it[0] !== 'orders'; });   // cheklar — faqat bosh admin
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
  function toggle(on, act) {
    return '<button data-a="' + act + '" role="switch" aria-checked="' + (on ? 'true' : 'false') + '" style="width:52px;height:30px;border-radius:999px;border:0;cursor:pointer;padding:3px;display:flex;flex-shrink:0;' +
      'justify-content:' + (on ? 'flex-end' : 'flex-start') + ';background:' + (on ? 'var(--ink)' : '#E6DACA') + '">' +
      '<span style="width:24px;height:24px;border-radius:999px;background:' + (on ? 'var(--yellow)' : '#fff') + '"></span></button>';
  }
  function head(t) { return '<div class="brand" style="font-size:11px;color:var(--muted);padding-top:12px">' + t + '</div>'; }
  function row(label, right, sub) {
    return '<div class="lrow"><span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + label + '</span>' +
      (sub ? '<span class="tiny muted">' + sub + '</span>' : '') + '</span>' + right + '</div>';
  }
  function linkRow(act, label, value, sub, extra) {
    return '<button class="lrow tapable" data-a="' + act + '"' + (extra || '') + ' style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left">' +
      '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + label + '</span>' + (sub ? '<span class="tiny muted">' + sub + '</span>' : '') + '</span>' +
      (value ? '<span class="chip bg" style="max-width:150px;overflow:hidden;text-overflow:ellipsis">' + esc(value) + '</span>' : '') + I.arrow + '</button>';
  }
  function addRow(act, label) {
    return '<button class="lrow tapable" data-a="' + act + '" style="width:100%;background:none;border:0;text-align:left"><span class="ico lg yellow">' + I.plus + '</span><span style="font-weight:600">' + label + '</span></button>';
  }
  function delBtn(act, attrs) {
    return '<button class="round-btn" data-a="' + act + '" ' + attrs + ' aria-label="O\'chirish" style="width:34px;height:34px;background:var(--bg)">' + I.cross + '</button>';
  }
  var fieldCss = 'width:100%;border:0;outline:none;background:#fff;border-radius:18px;padding:13px 16px;font-size:16px;resize:vertical';

  // =================================================== BOSHQARUV
  // «Hozir onlayn» — oxirgi 2 daqiqada ilovada signal bergan yoki botga yozganlar; har 10 soniyada yangilanadi
  function liveCard(on) {
    if (!on) return '';
    var pts = on.hist && on.hist.length > 1 ? on.hist : [on.total, on.total];
    var mx = Math.max.apply(null, pts.concat([4])) * 1.1, w = 300, h = 46;
    var d = pts.map(function (v, i) { return (i ? 'L' : 'M') + (i * w / (pts.length - 1)).toFixed(1) + ' ' + (h - 2 - v / mx * (h - 4)).toFixed(1); }).join(' ');
    var split = on.bot === null || on.bot === undefined ? '' : (function () {
      var sum = Math.max(1, on.app + on.bot), a = Math.round(on.app / sum * 100);
      return '<div style="display:flex;height:8px;border-radius:99px;overflow:hidden;background:var(--bg)"><span style="width:' + a + '%;background:var(--ink)"></span><span style="width:' + (100 - a) + '%;background:var(--yellow)"></span></div>' +
        '<div class="between small"><span><b>' + num(on.app) + '</b> <span class="muted">ilovada</span></span><span><b>' + num(on.bot) + '</b> <span class="muted">botda</span></span></div>';
    })();
    return '<div class="card lg" style="background:#fff;gap:12px" id="online-card">' +
      '<div class="between"><span style="display:flex;align-items:center;gap:8px;font-weight:600"><span class="odot"></span>Hozir onlayn</span><span class="tiny muted">oxirgi 2 daqiqa · jonli</span></div>' +
      '<div style="display:flex;align-items:flex-end;justify-content:space-between;gap:10px"><div class="num-light" style="font-size:52px;line-height:1">' + num(on.total) + '</div>' +
      '<svg width="170" height="46" viewBox="0 0 300 46" preserveAspectRatio="none" style="margin-bottom:6px"><path d="' + d + ' L300 46 L0 46Z" fill="rgba(52,168,83,.12)"/><path d="' + d + '" fill="none" stroke="#34A853" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg></div>' +
      split +
      '<div class="between small" style="border-top:1px solid var(--line);padding-top:10px"><span class="muted">Bugungi eng yuqori</span><span><b>' + num(on.peak) + '</b>' + (on.peakAt ? ' <span class="muted">· ' + esc(on.peakAt) + ' da</span>' : '') + '</span></div>' +
      '</div>';
  }

  function screenHome() {
    var o = A.ov;
    if (!o) return '<div class="screen with-nav">' + top() + loading() + '</div>' + nav('home');
    var st = o.stats;
    var chip = o.opened ? '<span class="chip mint">Archalar ochildi</span>'
      : o.accepting ? '<span class="chip yellow">● Tilaklar qabul qilinmoqda</span>' : '<span class="chip pink">Tilak yozish to\'xtatilgan</span>';
    var hero = '<div class="card lg black" style="gap:16px">' +
      '<div class="between">' + chip + '<span class="small sub">' + esc(when(o.openAt)) + '</span></div>' +
      (o.opened
        ? '<div style="font-size:22px;font-weight:500;line-height:1.25">Yangi yil muborak! Tilaklar egalariga ochildi.</div>'
        : '<div class="small sub">Archalar ochilishiga</div><div class="num-light" style="font-size:40px" data-countdown="' + esc(o.openAt) + '">' + left(o.openAt) + '</div>') +
      (!o.card ? '<button class="pill-btn" style="background:#fff;color:var(--ink)" data-a="tab" data-to="settings">To\'lov usulini sozlang<span class="arrow" style="background:var(--ink);color:#fff">' + I.arrow + '</span></button>' : '') +
      '</div>';
    function stat(color, label, value, sub) {
      return '<div class="card ' + color + '" style="gap:10px"><div class="small sub" style="font-weight:500">' + label + '</div>' +
        '<div class="num-light" style="font-size:32px">' + value + '</div><div class="tiny sub">' + sub + '</div></div>';
    }
    function action(color, icon, title, sub, act, badge) {
      return '<button class="lrow tapable" ' + act + ' style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left">' +
        '<span class="ico lg ' + color + '">' + icon + '</span><span class="grow"><span style="display:block;font-weight:600">' + title + '</span>' +
        '<span class="tiny muted">' + sub + '</span></span>' + (badge ? '<span class="chip dark">' + badge + '</span>' : '') + I.arrow + '</button>';
    }
    var top10 = o.top.length ? o.top.map(function (t, i) {
      return '<div class="lrow" style="padding:8px 0"><span class="avatar" style="background:' + ['var(--yellow)', 'var(--peach)', 'var(--lilac)'][i] + ';' + (i > 2 ? 'background:var(--bg)' : '') + '">' + (i + 1) + '</span>' +
        '<span class="grow small" style="font-weight:600;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(t.name) + (t.username ? ' <span class="muted" style="font-weight:500">@' + esc(t.username) + '</span>' : '') + '</span>' +
        '<span class="num-light" style="font-size:20px">' + num(t.n) + '</span></div>';
    }).join('') : '<div class="small muted" style="padding:6px 0">Hali hech kim do\'st taklif qilmagan.</div>';

    return '<div class="screen with-nav">' + top() +
      '<h1 class="h-light" style="margin-top:6px">Boshqaruv</h1>' + hero + liveCard(o.online) +
      '<div class="grid2">' +
      '<button data-a="go-users" style="all:unset;display:block;cursor:pointer">' + stat('mint', 'Foydalanuvchilar →', num(st.users), '+' + num(st.users_today) + ' bugun') + '</button>' +
      '<button data-a="go-growth" data-w="trees" style="all:unset;display:block;cursor:pointer">' + stat('peach', 'Archalar →', num(st.trees), '+' + num(st.trees_today) + ' bugun') + '</button>' +
      '<button data-a="go-growth" data-w="wishes" style="all:unset;display:block;cursor:pointer">' + stat('lilac', 'Tilaklar →', num(st.wishes), '+' + num(st.wishes_today) + ' bugun · ' + num(st.premium) + ' premium') + '</button>' +
      (o.boss ? '<button data-a="go-finance" style="all:unset;display:block;cursor:pointer">' +
      (o.expense ? stat('pink', 'Sof foyda →', num(st.uzs - o.expense), num(st.uzs) + ' tushum<br>− ' + num(o.expense) + ' rasxod')
        : stat('pink', 'Daromad →', num(st.uzs), "so'm · " + num(st.packs) + ' paket')) + '</button>' : '') +
      '</div>' +
      langCard(st.langs, st.users) +
      '<div class="card white list">' +
      (st.review ? action('yellow', I.receipt, 'Cheklarni tekshirish', 'To\'lov cheklari tasdiq kutmoqda', 'data-a="tab" data-to="orders"', num(st.review)) : '') +
      (o.boss ? action('pink', I.receipt, 'Savdo', 'Kim qayerda to\'xtayapti, chegirma va taymer', 'data-a="go-sales"') : '') +
      action('mint', I.santa, 'Secret Santa', 'Davralar, kim kimga sovg\'a qiladi, Santa qopi', 'data-a="go-santa"', o.santa ? num(o.santa) : '') +
      action('yellow', I.ball, "O'yinchoqlar", 'Har birining funksiyasi va animatsiyasi', 'data-a="go-balls"') +
      action('peach', I.gift, 'Premium sovg\'a', 'Bloggerlarga o\'yinchoq berish — ular video qiladi', 'data-a="go-gifts"') +
      '</div>' +
      '<div class="card white" style="gap:6px"><div class="between"><span style="font-weight:600">Eng ko\'p do\'st chaqirganlar</span><span class="tiny muted">' + num(st.blocked) + ' kishi botni bloklagan</span></div>' + top10 +
      '<button class="soft-btn" data-a="go-inviters" style="margin-top:6px">Hammasini ko\'rish — kim nechta taklif qilgan</button></div>' +
      '</div>' + nav('home');
  }

  // =================================================== CHEKLAR
  function orderCard(o, review) {
    var what = o.bundle ? '<b>' + esc(o.title) + '</b> (' + o.pack + ' ta o\'yinchoq)' : o.pack ? '<b>' + o.pack + ' × ' + esc(o.title.toLowerCase()) + '</b> paketi' : '<b>' + esc(o.title) + '</b> → «' + esc(o.tree || '') + '» archasi';
    var status = o.revoked ? '<span class="chip pink">Qaytarilgan</span>' : ({ paid: '<span class="chip mint">Tasdiqlangan</span>', rejected: '<span class="chip pink">Rad etilgan</span>' }[o.status] || '');
    var canRevoke = !review && o.status === 'paid' && o.method === 'card';
    return '<div class="card white" style="gap:12px">' +
      '<div class="between"><span class="chip bg">#' + o.id + ' · ' + esc(when(o.created)) + '</span>' +
      '<span class="num-light" style="font-size:22px">' + (o.method === 'stars' ? num(o.amount) + ' ⭐' : som(o.amount)) + '</span></div>' +
      '<div class="row" style="gap:10px"><span class="avatar" style="background:var(--lilac)">' + esc((o.buyer || '?')[0].toUpperCase()) + '</span>' +
      '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(o.buyer) + (o.username ? ' <span class="muted" style="font-weight:500">@' + esc(o.username) + '</span>' : '') + '</span>' +
      '<span class="small muted">' + what + '</span></span>' + status + '</div>' +
      (review && o.receipt ? '<img class="puzzle-img" data-receipt="' + o.id + '" alt="Chek" style="max-height:340px;object-fit:contain;background:var(--bg);cursor:zoom-in">' : '') +
      (review ? '<div class="grid2"><button class="soft-btn" data-a="order-no" data-id="' + o.id + '" style="background:var(--bg);color:var(--ember)">Rad etish</button>' +
        '<button class="pill-btn" data-a="order-ok" data-id="' + o.id + '" style="justify-content:center;padding:0">Tasdiqlash</button></div>' : '') +
      (canRevoke ? '<div class="between" style="gap:10px"><span class="tiny ' + (o.receipt ? 'muted' : '') + '" style="' + (o.receipt ? '' : 'color:var(--ember);font-weight:700') + '">' + (o.receipt ? '🧾 Chek bor' : '⚠️ Chek yuborilmagan') + '</span>' +
        '<button class="soft-btn" data-a="order-revoke" data-id="' + o.id + '" style="width:auto;padding:8px 14px;background:var(--bg);color:var(--ember)">↩️ Tasdiqni qaytarish</button></div>' : '') +
      '</div>';
  }
  function screenOrders() {
    var O = A.orders;
    var tabs = '<div class="row"><button class="tab' + (A.ordersTab === 'review' ? ' on' : '') + '" data-a="otab" data-t="review">Kutilmoqda' + (O && O.review.length ? ' · ' + O.review.length : '') + '</button>' +
      '<button class="tab' + (A.ordersTab === 'history' ? ' on' : '') + '" data-a="otab" data-t="history">Tarix</button></div>';
    var list = !O ? loading() : (A.ordersTab === 'review'
      ? (O.review.length ? O.review.map(function (o) { return orderCard(o, true); }).join('')
        : '<div class="card mint lg" style="gap:6px"><div style="font-size:20px;font-weight:500">Hamma cheklar ko\'rib chiqilgan</div><div class="small sub">Yangi chek kelsa, bot sizga xabar yuboradi.</div></div>')
      : (O.history.length ? O.history.map(function (o) { return orderCard(o, false); }).join('') : '<div class="small muted">Hali to\'lov yo\'q.</div>'));
    return '<div class="screen with-nav">' + top() + '<h1 class="h-light" style="margin-top:6px">Cheklar</h1>' +
      '<div class="small muted" style="line-height:1.4">Odam kartaga pul o\'tkazib, chek rasmini yuklaydi. Pul kelganini tekshirib tasdiqlang — o\'yinchoq o\'sha zahoti archaga osiladi.</div>' +
      tabs + list + '</div>' + nav('orders');
  }
  function loadReceipts() {
    var imgs = app.querySelectorAll('[data-receipt]');
    Array.prototype.forEach.call(imgs, function (img) {
      if (img.src) return;
      fetch('/api/admin/receipt/' + img.dataset.receipt, { headers: auth() }).then(function (r) { return r.ok ? r.blob() : null; })
        .then(function (b) { if (b) img.src = URL.createObjectURL(b); }).catch(function () { /* yo'q */ });
    });
  }

  function loadWishMedia() {
    Array.prototype.forEach.call(app.querySelectorAll('[data-wmedia]'), function (el) {
      if (el.src) return;
      fetch('/api/wish/' + el.dataset.id + '/media/' + el.dataset.wmedia, { headers: auth() }).then(function (r) { return r.ok ? r.blob() : null; })
        .then(function (b) { if (b) el.src = URL.createObjectURL(b); }).catch(function () { /* yo'q */ });
    });
  }

  // =================================================== TILAKLAR
  function screenWishes() {
    var W = A.wishes;
    var list = !W ? loading() : (W.length ? W.map(function (w) {
      return '<div class="card white" style="gap:10px;' + (w.hidden ? 'opacity:.55' : '') + '">' +
        '<div class="between"><span class="chip ' + (w.premium ? 'yellow' : 'bg') + '">#' + w.id + ' · ' + esc(w.kind) + '</span><span class="tiny muted">' + esc(when(w.created)) + '</span></div>' +
        '<p class="body-text" style="font-size:15px">' + esc(w.text) + '</p>' +
        (w.advice ? '<div class="small" style="background:var(--bg);border-radius:14px;padding:8px 12px">2027 uchun: ' + esc(w.advice) + '</div>' : '') +
        (w.riddle ? '<div class="small muted">Topishmoq: ' + esc(w.riddle) + '</div>' : '') +
        (w.photo ? '<img data-wmedia="photo" data-id="' + w.id + '" alt="" style="width:100%;max-height:240px;object-fit:cover;border-radius:14px;background:var(--bg)">' : '') +
        (w.audio ? '<audio data-wmedia="audio" data-id="' + w.id + '" controls preload="none" style="width:100%"></audio>' : '') +
        '<div class="between"><span class="small muted" style="min-width:0">' + esc(w.author) + (w.authorUser ? ' @' + esc(w.authorUser) : '') + (w.anon ? ' (anonim)' : '') + ' → «' + esc(w.tree || '') + '»</span>' +
        '<button class="chip ' + (w.hidden ? 'mint' : 'pink') + '" data-a="wish-hide" data-id="' + w.id + '" data-h="' + (w.hidden ? 0 : 1) + '" style="border:0;cursor:pointer;gap:4px">' +
        (w.hidden ? I.eye + 'Qaytarish' : I.eyeOff + 'Yashirish') + '</button></div></div>';
    }).join('') : '<div class="small muted">Tilak topilmadi.</div>');
    return '<div class="screen">' + backRow() + '<h1 class="h-light">Tilaklar</h1>' +
      '<div class="small muted" style="line-height:1.4">Archa egalari tilaklarni 1-yanvargacha ko\'rmaydi, siz esa shikoyat bo\'lsa shu yerda tekshirib yashira olasiz.</div>' +
      '<div class="answer-box"><input id="wish-q" inputmode="numeric" placeholder="Tilak raqami (masalan 125)" value="' + esc(A.wishQuery) + '">' +
      '<button class="send" data-a="wish-find" aria-label="Qidirish">' + I.search + '</button></div>' + list + '</div>';
  }

  // =================================================== SECRET SANTA
  function santaWish(w) {
    if (!w) return '';
    var t = w.type === 'any' ? "Farqi yo'q" : w.title;
    return '⭐ ' + esc(t) + (w.note ? ' — «' + esc(w.note) + '»' : '');
  }
  function santaMail(m) {
    if (!m.mail || !m.mail.length) return '';
    var key = A.santaMailOpen || {}, k = m.id + ':' + m.targetId, on = !!key[k];
    var head = '<button data-a="santa-mail" data-k="' + k + '" class="chip lilac" style="border:0;cursor:pointer;margin-top:6px">💌 ' + m.mail.length + ' ta xat' + (on ? ' ▲' : ' ▼') + '</button>';
    if (!on) return head;
    return head + '<div style="display:flex;flex-direction:column;gap:6px;margin-top:6px">' + m.mail.map(function (x) {
      var who = x.fromSanta ? '🎅 ' + esc(m.name) + ' (Santa)' : esc(m.target);
      return '<div style="align-self:' + (x.fromSanta ? 'flex-start' : 'flex-end') + ';max-width:86%;background:' + (x.fromSanta ? 'var(--lilac)' : '#fff7df') + ';border-radius:14px;padding:6px 10px">' +
        '<div class="tiny muted">' + who + ' · ' + esc(when(x.when)) + '</div><div class="small" style="white-space:pre-wrap;word-break:break-word">' + esc(x.text) + '</div></div>';
    }).join('') + '</div>';
  }
  function santaGroupCard(g) {
    var open = A.santaAll || A.santaOpen === g.id;
    var chip = g.revealed ? '<span class="chip mint">Ochildi</span>'
      : g.drawn ? '<span class="chip yellow">Taqdir tanlangan · ' + g.sent + '/' + g.n + ' sovg\'a</span>'
      : g.n >= 3 ? '<span class="chip peach">Tayyor · aylantirilmagan</span>' : '<span class="chip bg">Yig\'ilmoqda</span>';
    var body = '';
    var bots = g.members.filter(function (m) { return m.bot; }).length;
    if (open) {
      var byId = {};
      g.members.forEach(function (x) { byId[x.id] = x; });
      body = '<div class="list" style="margin-top:4px">' + g.members.map(function (m) {
        var gi = m.giftInfo, line, tw = m.targetId && byId[m.targetId] ? byId[m.targetId].wish : null;
        var match = tw && gi && ((tw.type === 'toy' && gi.title === tw.title) || (tw.type === 'box' && gi.title.indexOf(tw.title) >= 0));
        var want = m.target ? '<div class="small" style="margin-top:4px;background:#fff7df;border-radius:12px;padding:6px 10px">' + esc(m.target) + ' xohlagan: ' +
          (tw ? '<b>' + santaWish(tw) + '</b>' : '<span class="muted">belgilamagan</span>') + '</div>' : '';
        if (!g.drawn) line = '<span class="tiny muted">taqdir hali tanlanmagan</span>';
        else if (m.bot) line = '<div class="small" style="background:var(--pink);border-radius:12px;padding:6px 10px;margin-top:4px">🤖 <b>Bot qo\'ydi</b> — ' + esc(m.name) + ' sovg\'a qo\'ymadi' +
          (gi && gi.text ? '<br><span class="tiny">«' + esc(gi.text) + '»</span>' : '') + '</div>';
        else if (m.sent) line = '<div class="small" style="background:var(--mint);border-radius:12px;padding:6px 10px;margin-top:4px">🎁 <b>' + esc(gi ? gi.title : (m.gift || "Sovg'a")) + '</b>' +
          (gi && gi.when ? ' <span class="tiny muted">· ' + esc(when(gi.when)) + '</span>' : '') + (match ? ' ✅ xohlaganini berdi' : '') +
          (gi && gi.text ? '<br><span class="tiny">«' + esc(gi.text) + '»</span>' : '') + '</div>';
        else line = '<div class="small" style="background:var(--bg);border-radius:12px;padding:6px 10px;margin-top:4px">⏳ hali sovg\'a qo\'ymagan</div>';
        return '<div style="padding:10px 0;border-top:1px solid var(--line, rgba(0,0,0,.06))">' +
          '<div style="font-weight:600">' + esc(m.name) + (m.owner ? ' 👑' : '') + (m.user ? ' <span class="muted" style="font-weight:500">@' + esc(m.user) + '</span>' : '') +
          (m.target ? ' <span class="muted" style="font-weight:500">🎅→</span> ' + esc(m.target) : '') + '</div>' +
          want + line + santaMail(m) +
          (m.found ? '<div class="tiny muted">🔍 o\'z Santasini topdi</div>' : '') + '</div>';
      }).join('') + '</div>' +
      (!g.drawn && g.n >= 3 ? '<button class="soft-btn" data-a="santa-draw" data-code="' + esc(g.code) + '">🎲 Taqdirni hozir aylantirish</button>' : '');
    }
    return '<div class="card white" style="gap:8px"><button data-a="santa-open" data-id="' + g.id + '" style="all:unset;display:block;cursor:pointer">' +
      '<div class="between"><span style="font-weight:600;font-size:16px">' + esc(g.title) + '</span><span class="tiny muted">' + g.n + ' kishi</span></div>' +
      '<div class="tiny muted" style="margin:4px 0 8px">Tashkilotchi: ' + esc(g.owner) + ' · kod ' + esc(g.code) + ' · ' + esc(when(g.created)) + '</div>' +
      chip + (g.mailN ? ' <span class="chip lilac">💌 ' + g.mailN + ' xat</span>' : '') + (bots ? ' <span class="chip pink">🤖 ' + bots + ' tasini bot qo\'ydi</span>' : '') + '</button>' + body + '</div>';
  }
  function santaSackCard(e) {
    var st = e.target ? (e.bot ? '<span class="chip pink">🤖 bot juft bo\'ldi</span>' : '<span class="chip mint">uchdi</span>') : '<span class="chip yellow">qopda</span>';
    return '<div class="card white" style="gap:6px"><div class="between"><span style="font-weight:600">' + esc(e.name) + (e.user ? ' <span class="muted" style="font-weight:500">@' + esc(e.user) + '</span>' : '') + '</span>' + st + '</div>' +
      '<div class="small">' + esc(e.gift) + ' · ' + som(e.amount) + (e.order ? ' · chek #' + e.order : '') + '</div>' +
      (e.target ? '<div class="tiny muted">🎅 → ' + esc(e.target) + (e.targetUser ? ' @' + esc(e.targetUser) : '') + '</div>' : '') +
      (e.bot ? '<div class="tiny muted">🤖 Bot unga qaytardi: ' + esc(e.botGift ? e.botGift.title : '') + '</div>' : '') +
      ((e.raw.text || e.raw.note) ? '<div class="tiny muted">«' + esc(e.raw.text || e.raw.note) + '»</div>' : '') + '</div>';
  }
  function screenSanta() {
    var D = A.santa;
    if (!D) return '<div class="screen">' + backRow() + '<h1 class="h-light">Secret Santa</h1>' + loading() + '</div>';
    var st = D.stats;
    function stat(color, label, value, sub) {
      return '<div class="card ' + color + '" style="gap:8px"><div class="small sub" style="font-weight:500">' + label + '</div>' +
        '<div class="num-light" style="font-size:28px">' + value + '</div><div class="tiny sub">' + sub + '</div></div>';
    }
    var grid = '<div class="grid2">' +
      stat('mint', 'Davralar', num(st.groups), num(st.drawn) + ' tasida taqdir tanlangan' + (st.ready ? ' · ' + num(st.ready) + ' tayyor' : '')) +
      stat('peach', 'Santalar', num(st.members), num(st.people) + ' xil odam · 💌 ' + num(st.mail) + ' xat') +
      stat('lilac', 'Sovg\'a qo\'yildi', num(st.sent) + '/' + num(st.paired), num(st.bot) + ' tasini bot qo\'ydi') +
      stat('yellow', 'Santa qopi', num(st.sack), num(st.sack_done) + ' uchdi · ' + num(st.sack_bot) + ' bot · ' + som(st.sack_uzs)) +
      '</div>';
    var times = '<div class="small muted" style="line-height:1.5">Davralar o\'zi tanlanadi: <b>' + esc(D.drawAt) + '</b>, kech ochilganlari <b>' + esc(D.lastCall) + '</b>. ' +
      'Sovg\'a qo\'ymaganlarga bot <b>' + esc(D.deadline) + '</b> da tilak osadi. Santa qopi ' + (D.worldDone ? '<b>ochilgan</b>.' : '<b>' + esc(D.drawAt) + '</b> da ochiladi.') + '</div>';
    var tab = A.santaTab || 'groups';
    var tabs = '<div class="row"><button class="tab' + (tab === 'groups' ? ' on' : '') + '" data-a="santa-tab" data-t="groups">Davralar · ' + num(st.groups) + '</button>' +
      '<button class="tab' + (tab === 'sack' ? ' on' : '') + '" data-a="santa-tab" data-t="sack">Santa qopi · ' + num(st.sack) + '</button></div>';
    var list;
    if (tab === 'groups') {
      list = '<div class="answer-box"><input id="santa-q" placeholder="Davra nomi, kodi yoki tashkilotchi" value="' + esc(A.santaQ || '') + '">' +
        '<button class="send" data-a="santa-find" aria-label="Qidirish">' + I.search + '</button></div>' +
        (D.groups.length ? '<button class="soft-btn" data-a="santa-all">' + (A.santaAll ? 'Hammasini yopish' : 'Hammasini ochish — kim kimga nima berdi') + '</button>' + D.groups.map(santaGroupCard).join('') : '<div class="small muted">' + (D.q ? 'Davra topilmadi.' : 'Hali hech kim davra ochmagan.') + '</div>');
    } else {
      list = D.sack.length ? D.sack.map(santaSackCard).join('') : '<div class="small muted">Qopga hali hech kim sovg\'a solmagan.</div>';
    }
    return '<div class="screen">' + backRow() + '<h1 class="h-light">Secret Santa</h1>' + grid + times + tabs + list + '</div>';
  }
  function loadSanta() {
    api('/api/admin/santa' + (A.santaQ ? '?q=' + encodeURIComponent(A.santaQ) : '')).then(function (r) { if (r.ok) { A.santa = r; rerender(); } else toast(r.message); });
  }

  // =================================================== E'LON
  var SEGMENTS_HELP = { all: 'Botni ochgan hamma', owners: "O'z archasini yaratganlar", no_tree: 'Kirgan, lekin archa yaratmaganlar', empty: 'Archasiga hali hech kim tilak osmagan' };
  function countdownCard(busy) {
    var C = A.cd;
    if (!C) return '';
    if (!C.available) return '';
    var L = C.last && C.last.day === C.today ? C.last : null;
    var status, btn;
    if (C.running) { status = 'Hozir yuborilmoqda — yuqorida ko\'rinib turibdi'; btn = ''; }
    else if (C.stalled) {
      var left = L.total - (L.idx != null ? L.idx : L.sent + L.blocked);
      status = 'To\'xtab qolgan: ' + num(L.sent) + ' kishiga yetdi, ' + num(left) + ' kishi qoldi';
      btn = '<button class="pill-btn" data-a="cd-send"' + (busy ? ' disabled' : '') + '>Davom ettirish · ' + num(left) + ' kishi<span class="arrow">' + I.arrow + '</span></button>';
    } else if (L) { status = '✅ Bugun yuborilgan: ' + num(L.sent) + ' kishiga yetdi, ' + num(L.blocked) + ' bloklagan'; btn = ''; }
    else {
      status = 'Bugun hali yuborilmagan · ' + num(C.people) + ' kishi · ~' + Math.max(1, Math.ceil(C.people / 20 / 60)) + ' daqiqa';
      btn = '<button class="pill-btn" data-a="cd-send"' + (busy ? ' disabled' : '') + '>Hammaga yuborish<span class="arrow">' + I.arrow + '</span></button>';
    }
    var plain = esc(String(C.text || '').replace(/<[^>]+>/g, '')).replace(/\n/g, '<br>');
    return '<div class="card white" style="gap:12px">' +
      '<div class="between"><span style="font-weight:600">⏳ Bugungi eslatma</span><span class="chip yellow">' + C.days + ' kun qoldi</span></div>' +
      '<div class="row" style="gap:12px;align-items:flex-start">' +
      (C.image ? '<img src="' + C.image + '" alt="" style="width:96px;height:96px;border-radius:14px;object-fit:cover;flex:none">' : '') +
      '<div class="small" style="line-height:1.35;max-height:96px;overflow:hidden">' + plain + '</div></div>' +
      '<div class="tiny muted">Har kim o\'z tilida oladi, rasm va «Tilak yozish» tugmalari bilan. Avtomatik ketmaydi — faqat shu yerdan.</div>' +
      '<div class="small sub" style="font-weight:600">' + status + '</div>' + btn +
      '<button class="soft-btn" data-a="cd-test"' + (busy ? ' disabled' : '') + '>O\'zimga sinab ko\'rish</button></div>';
  }

  // E'londan oldin har bir archaga «Archam» ilovasi nomidan tilak (oddiy yoki premium o'yinchoq)
  function appWishCard(m) {
    if (!A.kinds || m.segment === 'no_tree') return '';
    var kinds = A.kinds.map(function (k) {
      var on = k.kind === m.appKind;
      return '<button data-a="app-kind" data-k="' + k.kind + '" title="' + esc(k.title) + '" style="position:relative;width:54px;height:62px;border-radius:16px;cursor:pointer;padding:4px 0 0;display:flex;flex-direction:column;align-items:center;gap:2px;' +
        'background:' + (on ? '#fff' : 'rgba(255,255,255,.45)') + ';border:2px solid ' + (on ? 'var(--ink)' : 'transparent') + '">' +
        '<img src="/static/img/ball-' + k.kind + '.png" alt="" style="width:34px;height:40px;object-fit:contain">' +
        (k.premium ? '<span style="position:absolute;top:-6px;right:-6px;font-size:13px">✨</span>' : '') + '</button>';
    }).join('');
    var cur = A.kinds.filter(function (k) { return k.kind === m.appKind; })[0] || {};
    return '<div class="card peach" style="gap:12px">' +
      '<div class="between"><span style="font-weight:700;font-size:16px">🎁 Ilova nomidan tilak osish</span>' + toggle(m.appWish, 'app-wish') + '</div>' +
      '<div class="small sub">Xabar yuborilishidan oldin har bir archaga ' + esc(A.appAuthor) + ' nomidan bitta o\'yinchoq osiladi</div>' +
      (m.appWish ? '<div class="row" style="gap:8px;flex-wrap:wrap">' + kinds + '</div>' +
        '<div class="small" style="font-weight:600">' + esc(cur.title || '') + (cur.premium ? ' · premium' : '') + '</div>' +
        '<textarea data-m="appText" rows="4" maxlength="600" placeholder="Tilak matni" style="' + fieldCss + ';background:#fff">' + esc(m.appText) + '</textarea>' +
        '<div class="tiny sub">Muallif: <b>' + esc(A.appAuthor) + '</b> · shu matnli tilak bitta archaga bir marta osiladi · sinovda osilmaydi</div>' : '') +
      '</div>';
  }


  // ---------------------------------------------------------------- tillar
  var LANG_META = { uz: ['🇺🇿', "O'zbekcha"], ru: ['🇷🇺', 'Русский'], kk: ['🇰🇿', 'Қазақша'], ky: ['🇰🇬', 'Кыргызча'], kaa: ['🇺🇿', 'Qaraqalpaqsha'] };
  var LANG_ORDER = ['uz', 'ru', 'kk', 'ky', 'kaa'];
  function langCard(langs, total) {
    if (!langs) return '';
    var max = 0;
    LANG_ORDER.forEach(function (c) { max = Math.max(max, langs[c] || 0); });
    var rows = LANG_ORDER.slice().sort(function (a, b) { return (langs[b] || 0) - (langs[a] || 0); }).map(function (c) {
      var n = langs[c] || 0;
      return '<div class="langrow"><span class="lflag">' + LANG_META[c][0] + '</span>' +
        '<span class="grow" style="min-width:0"><span class="between small" style="font-weight:600"><span>' + LANG_META[c][1] + '</span>' +
        '<span><b class="num-light" style="font-size:18px">' + num(n) + '</b> <span class="muted tiny" style="margin-left:4px">' + pct(n, total) + '%</span></span></span>' +
        '<span class="lbar"><i style="width:' + (max ? Math.max(n ? 2 : 0, Math.round(n / max * 100)) : 0) + '%"></i></span></span></div>';
    }).join('');
    return '<div class="card white" style="gap:10px"><div class="between"><span style="font-weight:600">Tillar bo\'yicha</span>' +
      '<span class="tiny muted">tanlamaganlar — o\'zbekcha</span></div>' + rows + '</div>';
  }
  function curAud() {
    var m = A.msg, a = null;
    (A.aud || []).forEach(function (x) { if (x.key === m.segment) a = x; });
    return a;
  }
  function audCount() {
    var a = curAud(), m = A.msg;
    if (!a) return 0;
    return m.lang ? ((a.langs || {})[m.lang] || 0) : a.count;
  }
  function langPicker() {
    var a = curAud(), m = A.msg;
    if (!a) return '';
    var L = a.langs || {};
    var chip = function (code, label, n) {
      var on = m.lang === code;
      return '<button class="lchip' + (on ? ' on' : '') + '" data-a="msg-lang" data-k="' + code + '">' + label +
        ' <span class="lcnt">' + num(n) + '</span></button>';
    };
    var chips = chip('', '🌐 Barcha tillar', a.count) + LANG_ORDER.filter(function (c) { return L[c]; }).map(function (c) {
      return chip(c, LANG_META[c][0] + ' ' + LANG_META[c][1], L[c]);
    }).join('');
    return '<div class="label">Qaysi tilda?</div><div class="lchips">' + chips + '</div>' +
      (m.lang ? '<div class="tiny muted" style="padding:0 6px">Faqat ilovani ' + LANG_META[m.lang][1].toLowerCase() + ' tanlaganlarga boradi.</div>'
        : '<div class="between" style="padding:2px 4px"><span class="small" style="font-weight:600">Har tilga alohida matn</span>' + toggle(m.split, 'msg-split') + '</div>');
  }
  function textEditor() {
    var m = A.msg, fieldCssT = fieldCss;
    var ph = "Archangizga hali tilak osilmadimi? Havolani do'stlaringizga yuboring…";
    if (m.lang || !m.split) return '<textarea data-m="text" rows="6" maxlength="3800" placeholder="' + ph + '" style="' + fieldCssT + '">' + esc(m.text) + '</textarea>';
    var L = (curAud() || {}).langs || {};
    var tabs = LANG_ORDER.filter(function (c) { return c === 'uz' || L[c] || (m.texts[c] || '').trim(); }).map(function (c) {
      var on = m.tab === c, filled = (m.texts[c] || '').trim();
      return '<button class="ltab' + (on ? ' on' : '') + '" data-a="msg-tab" data-k="' + c + '">' + LANG_META[c][0] + ' ' + c.toUpperCase() +
        '<span class="ldot' + (filled ? ' ok' : '') + '"></span><span class="lcnt">' + num(L[c] || 0) + '</span></button>';
    }).join('');
    var fb = m.tab !== 'uz' && !(m.texts[m.tab] || '').trim();
    return '<div class="ltabs">' + tabs + '</div>' +
      '<textarea data-lt="' + m.tab + '" rows="6" maxlength="3800" placeholder="' + (m.tab === 'uz' ? ph : LANG_META[m.tab][1] + ' matni') + '" style="' + fieldCssT + '">' + esc(m.texts[m.tab] || '') + '</textarea>' +
      '<div class="tiny muted" style="padding:0 6px">' + (fb ? 'Bo\'sh qolsa, bu tilga o\'zbekcha matn ketadi.' : 'Matni bo\'sh tilga o\'zbekcha matn ketadi. Tugma ham har kimga o\'z tilida.') + '</div>';
  }

  function modeChip(k, label) {
    var on = (A.msg.mode || 'text') === k;
    return '<button class="chip lg" data-a="msg-mode" data-k="' + k + '" style="border:0;cursor:pointer;' + (on ? 'background:var(--ink);color:#fff' : 'background:#fff') + '">' + label + '</button>';
  }
  var POST_KIND = { text: 'Matn', photo: 'Rasm', video: 'Video', animation: 'GIF', document: 'Fayl', audio: 'Audio', voice: 'Ovozli xabar' };
  function postCard() {
    var P = A.post;
    var how = '<div class="tiny sub" style="line-height:1.5">1) Botga kiring. 2) Yozish maydoniga <b>@PostBot kod</b> ni yozing (masalan <b>@PostBot 40599u1my7extx1</b>) va <b>yubormang</b>. ' +
      '3) Tepada postning o\'zi chiqadi — <b>o\'shani bosing</b>. Bot postni saqlaydi, u shu yerda paydo bo\'ladi. Kanaldagi postni botga forward qilsangiz ham bo\'ladi.</div>';
    if (A.post === undefined) return loading();
    if (!P) return '<div class="card peach" style="gap:10px"><div style="font-weight:700">Post hali yo\'q</div>' + how +
      '<button class="soft-btn" data-a="post-reload" style="background:#fff">Yangilash</button></div>';
    var btns = (P.kb || []).map(function (row) {
      return '<div class="row" style="gap:6px">' + row.map(function (b) {
        var bgc = { success: '#3FA55B;color:#fff', danger: '#E0524B;color:#fff', primary: '#3E86E8;color:#fff' }[b.style] || '#fff';
        return '<span class="chip" style="flex:1;justify-content:center;background:' + bgc + ';font-weight:600">' + esc(b.text) + '</span>';
      }).join('') + '</div>';
    }).join('');
    return '<div class="card white" style="gap:10px">' +
      '<div class="between"><span style="font-weight:700">📮 Saqlangan post</span><span class="tiny muted">' + esc(POST_KIND[P.kind] || P.kind) + (P.via ? ' · @' + esc(P.via) : ' · forward') + '</span></div>' +
      (P.preview ? '<div class="small" style="background:var(--bg);border-radius:14px;padding:10px 12px;white-space:pre-wrap;line-height:1.4;max-height:160px;overflow:hidden">' + esc(P.preview) + '</div>' : '') +
      (btns ? '<div style="display:flex;flex-direction:column;gap:6px">' + btns + '</div>' : '<div class="tiny muted">Tugmasiz post</div>') +
      (P.lost ? '<div class="tiny" style="background:#F6C9CB;border-radius:12px;padding:8px 10px">' + P.lost + ' ta tugma (reaksiya/bosiladigan) ko\'chmaydi — faqat havolali tugmalar ishlaydi.</div>' : '') +
      '<div class="tiny muted">Matn, rasm va shriftlar aynan shunday nusxalanadi. Avval «O\'zimga sinab ko\'rish» ni bosing.</div>' +
      '<div class="row" style="gap:8px"><button class="soft-btn" data-a="post-reload" style="background:var(--bg)">Yangilash</button>' +
      '<button class="soft-btn" data-a="post-del" style="background:var(--bg)">O\'chirish</button></div>' +
      '<details><summary class="tiny muted" style="cursor:pointer">Boshqa post qo\'yish</summary>' + how + '</details></div>';
  }
  function loadPost() { api('/api/admin/post').then(function (r) { A.post = r.ok ? r.post : null; if (S.screen === 'send') rerender(); }); }

  function openAtLabel() {
    var v = A.set.openAt || '';   // "2027-01-01T00:00"
    var m = v.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}:\d{2})/);
    return m ? (+m[3]) + '-' + MONTHS[+m[2] - 1] + ' ' + m[4] : v;
  }

  function screenSend() {
    var m = A.msg, job = A.job;
    var aud = A.aud ? A.aud.map(function (a) {
      var on = a.key === m.segment;
      return '<button data-a="seg" data-k="' + a.key + '" class="card white" style="gap:8px;cursor:pointer;border:2px solid ' + (on ? 'var(--ink)' : 'transparent') + '">' +
        '<div class="between" style="width:100%"><span class="num-light" style="font-size:24px">' + num(a.count) + '</span>' +
        '<span style="width:22px;height:22px;border-radius:999px;display:flex;align-items:center;justify-content:center;' +
        (on ? 'background:var(--ink);color:#fff' : 'border:2px solid #E6DACA') + '">' + (on ? I.check.replace(/18/g, '14') : '') + '</span></div>' +
        '<div class="small" style="font-weight:600;line-height:1.25">' + esc(a.label) + '</div><div class="tiny muted" style="line-height:1.3">' + esc(SEGMENTS_HELP[a.key] || '') + '</div></button>';
    }).join('') : '';
    var count = audCount();
    var minutes = Math.max(1, Math.ceil(count / 20 / 60));
    var progress = '';
    if (job) {
      var done = job.sent + job.failed + job.blocked;
      progress = '<div class="card ' + (job.done ? 'mint' : 'black') + '" style="gap:10px">' +
        '<div class="between"><span style="font-weight:600">' + (job.done ? (job.test ? 'Sinov yuborildi' : 'E\'lon yuborildi') : 'Yuborilmoqda…') + '</span>' +
        '<span class="small sub">' + esc(job.segment) + '</span></div>' +
        '<div class="progress" style="background:' + (job.done ? 'rgba(255,255,255,0.6)' : 'rgba(255,255,255,0.15)') + '"><div style="background:' + (job.done ? 'var(--ink)' : 'var(--yellow)') + ';width:' + pct(done, job.total) + '%"></div></div>' +
        (job.byLang && Object.keys(job.byLang).length > 1 ? '<div class="tiny sub">' + LANG_ORDER.filter(function (c) { return job.byLang[c]; }).map(function (c) { return LANG_META[c][0] + ' ' + num(job.byLang[c]); }).join(' · ') + '</div>' : '') +
        '<div class="small sub">' + num(job.sent) + ' yetdi · ' + num(job.blocked) + ' bloklagan · ' + num(job.failed) + ' xato · jami ' + num(job.total) + '</div></div>';
    }
    var busy = job && !job.done;
    return '<div class="screen with-nav">' + top() +
      '<h1 class="h-light" style="margin-top:6px">E\'lon</h1>' + progress +
      countdownCard(busy) +
      '<div class="label">Kimga?</div>' + (A.aud ? '<div class="grid2">' + aud + '</div>' : loading()) +
      langPicker() +
      appWishCard(m) +
      '<div class="label">Xabar</div>' +
      '<div class="row" style="gap:6px">' + modeChip('text', '✍️ Oddiy xabar') + modeChip('post', '📮 Postbot posti') + '</div>' +
      (m.mode === 'post' ? postCard() :
      textEditor() +
      '<div class="tiny muted" style="padding:0 6px">**qalin** va _qiya_ yozish mumkin.</div>' +
      (m.preview ? '<div style="position:relative"><img class="puzzle-img" src="' + esc(m.preview) + '" alt="">' +
        '<button class="round-btn" data-a="msg-img-del" aria-label="Rasmni olib tashlash" style="position:absolute;right:10px;top:10px;width:36px;height:36px">' + I.cross + '</button></div>' : '')) +
      '<div class="between" style="flex-wrap:wrap">' +
      '<span class="row" style="gap:10px">' + toggle(m.button, 'msg-btn') + '<span class="small" style="font-weight:500">«🎄 Archani ochish» tugmasi' + (m.mode === 'post' ? ' (post tugmalari ostiga)' : '') + '</span></span>' +
      (m.preview || m.mode === 'post' ? '' : '<button class="chip lg" data-a="msg-img" style="border:0;cursor:pointer;gap:6px">' + I.image.replace(/20/g, '16') + 'Rasm qo\'shish</button>') + '</div>' +
      (count ? '<div class="card lilac" style="padding:12px 16px"><div class="small sub">' + num(count) + ' kishiga taxminan ' + minutes + ' daqiqada yetib boradi</div></div>' : '') +
      '<button class="pill-btn tall" data-a="send"' + (busy || !count ? ' disabled' : '') + '>' + num(count) + ' kishiga yuborish<span class="arrow">' + I.arrow + '</span></button>' +
      '<button class="soft-btn" data-a="send-test"' + (busy ? ' disabled' : '') + '>Avval o\'zimga sinab ko\'rish</button>' +
      '</div>' + nav('send');
  }

  // =================================================== SOZLAMALAR
  function screenSettings() {
    var T = A.set;
    if (!T) return '<div class="screen with-nav">' + top() + loading() + '</div>' + nav('settings');
    var timeCss = 'border:0;background:var(--bg);border-radius:12px;padding:8px 10px;font-weight:600;max-width:190px';
    var prices = T.prices.map(function (p) {
      return linkRow('price', p.title, som(p.uzs) + (T.stars ? ' · ' + p.stars + ' ⭐' : ''), '', ' data-k="' + p.kind + '"');
    }).join('');
    var packs = T.packs.map(function (p) {
      var save = p.full - p.uzs;
      return '<div class="lrow"><span class="ico lg peach">' + I.ball + '</span><span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + p.qty + ' × ' + esc(p.title.toLowerCase()) + '</span>' +
        '<span class="tiny muted">' + som(p.uzs) + (save > 0 ? ' · ' + som(save) + ' tejaladi' : '') + '</span></span>' + delBtn('pack-del', 'data-id="' + esc(p.id) + '"') + '</div>';
    }).join('');
    var bundles = (T.bundles || []).map(function (b, i) {
      var save = b.full - b.uzs;
      return '<div class="lrow"><span class="ico lg lilac">' + I.gift + '</span><button class="grow" data-a="bundle-edit" data-i="' + i + '" style="min-width:0;background:none;border:0;text-align:left;padding:0;cursor:pointer"><span style="display:block;font-weight:600">' + esc(b.title) + '</span>' +
        '<span class="tiny muted">' + b.list.map(function (x) { return x.qty + ' ' + esc(x.title.toLowerCase()); }).join(', ') + '</span>' +
        '<span class="tiny" style="display:block;font-weight:700">' + som(b.uzs) + (save > 0 ? ' · ' + som(save) + ' tejaladi' : '') + '</span></button>' + delBtn('bundle-del', 'data-i="' + i + '"') + '</div>';
    }).join('');
    var channels = T.channels.length ? T.channels.map(function (c) {
      var lim = c.limit || 0, done = c.passed || 0;
      var sd = new Date(new Date(c.since).getTime() + 5 * 3600000);
      var since = isNaN(sd) ? '' : sd.getUTCDate() + '-' + MONTHS[sd.getUTCMonth()] + 'dan beri';
      return '<div class="chrow">' +
        '<div class="lrow"><span class="ico lg mint">' + I.speaker + '</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(c.title) + '</span>' +
        '<span class="tiny muted">' + esc(c.ref) + '</span></span>' +
        (c.admin === false ? '<span class="chip pink">Bot admin emas</span>' : c.admin ? '<span class="chip mint">Bot admin</span>' : '') +
        delBtn('ch-del', 'data-ref="' + esc(c.ref) + '"') + '</div>' +
        (lim ? '<div class="chbar"><i style="width:' + Math.min(100, pct(done, lim)) + '%"></i></div>' : '') +
        '<div class="between" style="gap:8px;flex-wrap:wrap"><span><b class="num-light" style="font-size:22px">' + num(done) + '</b> <span class="muted small">' +
        (lim ? '/ ' + num(lim) + " o'tdi" : "kishi o'tdi") + '</span></span>' +
        '<span class="tiny muted">bugun <b style="color:var(--ink)">+' + num(c.today || 0) + '</b>' + (since ? ' · ' + since : '') + '</span></div>' +
        '<div><button class="chlim" data-a="ch-limit" data-ref="' + esc(c.ref) + '" data-limit="' + lim + '" data-done="' + done + '">🎯 ' +
        (lim ? 'Limit: ' + num(lim) + ' · ' + num(Math.max(0, lim - done)) + ' qoldi' : "Limit qo'yish") + '</button></div>' +
        '<div class="between" style="gap:10px;padding-top:4px"><span style="min-width:0"><span class="small" style="display:block;font-weight:600">🎁 Tilaklarni o\'qish uchun</span>' +
        '<span class="tiny muted">' + (c.openOnly ? (T.opened ? 'Ilova ochiq, tilaklarni o\'qishda so\'raladi' : openAtLabel() + ' dan keyin tilakni ochishda so\'raladi; ilovaga kirishda so\'ralmaydi') : 'Ilovaga kirishda majburiy') + '</span></span>' +
        toggle(c.openOnly, 'ch-open" data-ref="' + esc(c.ref)) + '</div></div>';
    }).join('') : '<div class="small muted" style="padding:10px 0">Majburiy kanal yo\'q — hamma darhol foydalana oladi.</div>';
    if (T.chStopped && T.chStopped.length) {
      channels += '<div style="padding:12px 0 4px"><div class="tiny muted" style="font-weight:700;letter-spacing:.06em;margin-bottom:6px">LIMITGA YETIB TO\'XTAGANLAR</div>' +
        T.chStopped.map(function (x) {
          return '<div class="between small" style="gap:8px;padding:3px 0"><span style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"><b>' + esc(x.ref) + '</b> <span class="muted">· ' + num(x.n) + ' / ' + num(x.limit) + '</span></span><span class="tiny muted" style="flex:none">' + when(x.at) + '</span></div>';
        }).join('') + '</div>';
    }
    var mu = T.music;
    var music = '<div class="card white list">' + head('Fon musiqasi') +
      row('Musiqa', toggle(mu.on, 'music-toggle'), mu.file ? (mu.on ? (mu.tracks.length > 1 ? "Har ochilganda boshqa qo'shiq yangraydi" : "Har ochilganda boshqa joyidan boshlanadi") : "O'chirilgan") : 'Fayl yuklanmagan') +
      mu.tracks.map(function (t) {
        var on = A.playing === t.file;
        return '<div class="lrow"><button class="round-btn" data-a="music-play" data-f="' + esc(t.file) + '" aria-label="Eshitish" style="background:var(--ink);color:#fff">' + (on ? I.pause : I.play) + '</button>' +
          '<span class="grow" style="font-weight:600;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(t.name) + '</span>' +
          delBtn('music-del', 'data-f="' + esc(t.file) + '"') + '</div>';
      }).join('') +
      (mu.tracks.length < mu.max ? addRow('music-up', mu.file ? "Yana qo'shiq qo'shish" : 'MP3 yuklash') : '') +
      (mu.file ?
        row('Ovoz balandligi', '<div class="row" style="gap:6px"><button class="round-btn" style="width:36px;height:36px;background:var(--bg)" data-a="vol" data-d="-10" aria-label="Pasaytirish">' + I.minus + '</button>' +
          '<span class="num-light" style="min-width:52px;text-align:center;font-size:22px">' + mu.volume + '%</span>' +
          '<button class="round-btn" style="width:36px;height:36px;background:var(--bg)" data-a="vol" data-d="10" aria-label="Oshirish">' + I.plus + '</button></div>')
        : '') +
      '<div class="tiny muted" style="padding:8px 0 10px;line-height:1.4">Telefonlar ovozni foydalanuvchi ekranga tekkandan keyingina yoqishga ruxsat beradi. Ilovada ovozni o\'chirish tugmasi bor.</div></div>';

    return '<div class="screen with-nav">' + top() +
      '<h1 class="h-light" style="margin-top:6px">Sozlamalar</h1>' +
      '<div class="card white list">' + head('Archa') +
      row('Ochilish vaqti', '<input type="datetime-local" data-s="openAt" value="' + esc(T.openAt) + '" style="' + timeCss + '">', 'Toshkent vaqti bilan · tilaklar shu payt ochiladi') +
      row('Tilak qabul qilish', toggle(T.accepting, 'accept-toggle'), T.accepting ? 'Do\'stlar tilak osa oladi' : 'Vaqtincha to\'xtatilgan') +
      '</div>' +
      onlineCard(T.online) +
      '<div class="card white list">' + head("To'lov kartasi (chek bilan)") +
      linkRow('card', 'Karta raqami', T.card ? T.card.replace(/\D/g, '').replace(/(\d{4})(?=\d)/g, '$1 ') : 'kiritilmagan', T.card ? 'Odamlar shu kartaga pul o\'tkazadi' : 'Bo\'sh bo\'lsa premium o\'yinchoqlar sotilmaydi') +
      linkRow('holder', 'Karta egasi', T.holder || '—', 'To\'lov oynasida ko\'rinadi') +
      linkRow('card-type', 'Karta turi', { uzcard: 'Uzcard', humo: 'Humo' }[T.cardBrand] || "noma'lum",
        T.cardType === 'auto' ? 'Avto: raqamdan aniqlanadi · logo to\'lov oynasida' : 'Qo\'lda tanlangan') +
      linkRow('news-posts', 'Kanal postlari', T.newsAuto ? 'har kuni ' + T.newsHour + ':00' : 'qo\'lda', "Tayyor rasmli postlar — bot kanalga o'zi joylaydi") +
      linkRow('news-channel', 'Yangiliklar kanali', T.newsChannel ? '@' + T.newsChannel : "yo'q", "Ilovada «Yana» bo'limida «Kanalimiz» qatori") +
      linkRow('log-channel', 'Log kanal', T.logChannel || 'ulanmagan', "Kim kirdi (kim orqali), archa, tilak, to'lov, kim blokladi — hammasi shu kanalga") +
      linkRow('support', 'Yordam uchun username', T.support ? '@' + T.support : "yo'q", 'Rad etilgan chek xabarida «Adminga yozish» tugmasi') +
      '</div>' +
      themesCard(T.themes || []) +
      '<div class="card white list">' + head('Premium o\'yinchoqlar va bezaklar narxi') + prices +
        (T.themePct ? linkRow('theme-pct', "Bezak to'plamlari chegirmasi", T.themePct.tree + '% · ' + T.themePct.bg + '% · ' + T.themePct.all + '%', 'Barcha archalar · barcha fonlar · hammasi birga') : '') + '</div>' +
      '<div class="card white list">' + head("O'sish") +
        linkRow('ref-goal', "Do'st chaqirish", T.refGoal ? T.refGoal + " do'st = 1 premium o'yinchoq" : "o'chiq", "Havolasi orqali kelib archa ochgan do'stlar hisoblanadi") +
        linkRow('contest-prizes', "Bellashuv sovg'alari", T.contestPrizes ? 'yozilgan' : "yo'q", T.contestPrizes || "Ilovadagi bellashuvda ko'rinadi") +
        linkRow('regions', 'Bellashuv (shaxslar aro)', T.regionsOn ? 'yoqilgan' : "o'chiq",
          T.regionsOn ? "Kimning archasi yorqinroq · ochko narxdan · g'oliblar 1-yanvarda e'lon qilinadi" : "Reyting ilovada ko'rinmaydi") +
        linkRow('total', 'Jami tilaklar soni', T.totalOn ? 'yoqilgan' : "o'chiq", T.totalOn ? "Archa tepasida «Hammasi bo'lib N ta tilak yozildi» (500 dan oshganda)" : 'Ilovada ko\'rinmaydi') +
        linkRow('letters', "O'zimga maktub", (T.letters || 0) + ' ta xat', 'Bot kelasi yangi yil arafasida egasiga yuboradi') + '</div>' +
      '<div class="card white list">' + head("O'yinchoq paketlari") + (packs || '<div class="small muted" style="padding:10px 0">Paket yo\'q.</div>') + addRow('pack-add', "Paket qo'shish") + '</div>' +
      '<div class="card white list">' + head("Aralash to'plamlar") + (bundles || '<div class="small muted" style="padding:10px 0">To\'plam yo\'q.</div>') + addRow('bundle-add', "To'plam qo'shish") + '</div>' +
      '<div class="card white list">' + head('Majburiy kanal') + channels + addRow('ch-add', "Kanal qo'shish") + '</div>' +
      music +
      '<div class="card white list">' + head('Bot') +
      linkRow('go-texts', 'Bot matnlari', '', 'ulashish matni, /start xabari, 1-yanvar xabari') +
      linkRow('go-admins', 'Adminlar', T.admins + ' ta', "qo'shish va olib tashlash") +
      linkRow('backup', 'Baza zaxirasi', T.lastBackup ? when(T.lastBackup) : "hali olinmagan", "Har kuni 04:00 da avtomatik · bosing — hozir olib, botga yuboradi") +
      '</div>' +
      '<div class="card white list">' + head('Xavfli zona') +
      linkRow('wipe', 'Tabrik va daromadni tozalash', '', "Sinov ma'lumotlarini o'chirish · avval zaxira olinadi") +
      '</div>' +
      '</div>' + nav('settings');
  }

  // Admin yuklagan fon va archalar (o'rnatilgan 5+5 tasidan tashqari)
  function themesCard(list) {
    var rows = list.map(function (t) {
      return '<div class="lrow"><img src="' + esc(t.thumb) + '" alt="" style="width:40px;height:46px;object-fit:cover;border-radius:10px;background:var(--bg)">' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(t.title) + '</span>' +
        '<span class="tiny muted">' + (t.part === 'bg' ? 'Fon' : 'Archa') + ' · ' + (t.premium ? som(t.uzs) : 'bepul') + '</span></span>' +
        delBtn('theme-del', 'data-part="' + t.part + '" data-id="' + esc(t.id) + '"') + '</div>';
    }).join('');
    return '<div class="card white list">' + head("Qo'shimcha fon va archalar") +
      (rows || '<div class="small muted" style="padding:10px 0">Hozircha faqat ilovadagi 5 ta fon va 5 ta archa.</div>') +
      addRow('theme-add', "Fon yoki archa qo'shish") + '</div>';
  }
  function themeSheet() {
    var st = { part: 'tree', premium: true, file: null };
    var bg = sheet('<div style="font-size:22px;font-weight:500">Yangi bezak</div>' +
      '<div class="row"><button class="tab on" data-part="tree">Archa</button><button class="tab" data-part="bg">Fon</button></div>' +
      '<div class="small muted" data-hint style="line-height:1.45"></div>' +
      '<div class="label">Nomi</div><input data-v="title" maxlength="40" placeholder="masalan Kumush archa">' +
      '<div class="row"><button class="tab on" data-prem="1">Premium</button><button class="tab" data-prem="0">Bepul</button></div>' +
      '<div data-price><div class="label">Narxi (so\'m)</div><input data-v="uzs" inputmode="numeric" value="12000"></div>' +
      '<button class="chip lg" data-pick style="border:0;cursor:pointer;gap:6px;margin-top:4px">' + I.image.replace(/20/g, '16') + '<span data-fname>Rasm tanlash</span></button>' +
      '<img data-pv alt="" style="display:none;width:120px;height:138px;object-fit:contain;border-radius:14px;background:repeating-conic-gradient(#eee 0 25%,#fff 0 50%) 0 0/16px 16px;align-self:center">' +
      saveBtns,
    function (e, el, close) {
      var t = e.target.closest('[data-part],[data-prem]');
      if (t && t.dataset.part) { st.part = t.dataset.part; sync(); return; }
      if (t && t.dataset.prem) { st.premium = t.dataset.prem === '1'; sync(); return; }
      if (e.target.closest('[data-pick]')) {
        pickFile('image/png,image/webp,image/jpeg', function (f) {
          st.file = f;
          el.querySelector('[data-fname]').textContent = f.name.slice(0, 28);
          var pv = el.querySelector('[data-pv]'); pv.src = URL.createObjectURL(f); pv.style.display = 'block';
        });
        return;
      }
      if (!e.target.closest('[data-save]')) return;
      var title = el.querySelector('[data-v="title"]').value.trim();
      if (title.length < 2) { toast('Nomini yozing.'); return; }
      if (!st.file) { toast('Rasm tanlang.'); return; }
      var fd = new FormData();
      fd.append('part', st.part); fd.append('title', title); fd.append('premium', st.premium ? '1' : '0');
      fd.append('uzs', el.querySelector('[data-v="uzs"]').value);
      fd.append('file', st.file, st.file.name);
      var btn = el.querySelector('[data-save]'); btn.disabled = true; btn.firstChild.textContent = 'Ishlanmoqda…';
      upload('/api/admin/theme', fd).then(function (r) {
        btn.disabled = false; btn.firstChild.textContent = 'Saqlash';
        if (!r.ok) { haptic('error'); toast(r.message); return; }
        haptic('success'); close(); toast("Qo'shildi — ilovadagi «Bezash» oynasida ko'rinadi"); loadSettings();
      });
    });
    function sync() {
      Array.prototype.forEach.call(bg.querySelectorAll('[data-part]'), function (b) { b.classList.toggle('on', b.dataset.part === st.part); });
      Array.prototype.forEach.call(bg.querySelectorAll('[data-prem]'), function (b) { b.classList.toggle('on', (b.dataset.prem === '1') === st.premium); });
      bg.querySelector('[data-price]').style.display = st.premium ? '' : 'none';
      bg.querySelector('[data-hint]').textContent = st.part === 'tree'
        ? "Archa rasmi shaffof fonli PNG yoki WebP bo'lsin (orqa foni yo'q). Server o'zi o'lchamga keltiradi, tagiga soya qo'shadi va o'yinchoqlar joyini hisoblaydi."
        : "Istalgan tik (vertikal) rasm — 1080×1240 ga kesiladi. Xona yoki iliq interyer yaxshi ko'rinadi.";
    }
    sync();
  }

  // Click / Payme: kalitlar faqat serverdagi .env da — bu yerda holati va kassa kabinetiga yoziladigan manzillar
  function onlineCard(on) {
    if (!on) return '';
    var base = on.base || location.origin;
    function line(name, enabled, urls, envs) {
      return '<div class="lrow" style="align-items:flex-start"><span class="grow" style="min-width:0">' +
        '<span style="display:block;font-weight:600">' + name + ' ' + (enabled ? '<span class="chip mint">Ulangan</span>' : '<span class="chip pink">Ulanmagan</span>') + '</span>' +
        urls.map(function (u) { return '<span class="tiny muted" style="display:block;word-break:break-all">' + esc(u[0]) + ': <b>' + esc(base + u[1]) + '</b></span>'; }).join('') +
        (enabled ? '' : '<span class="tiny muted" style="display:block;margin-top:4px">Serverdagi .env ga yozing: ' + esc(envs) + '</span>') +
        '</span></div>';
    }
    return '<div class="card white list">' + head("Click va Payme (avtomatik)") +
      line('Click', on.click, [['Prepare URL', '/pay/click/prepare'], ['Complete URL', '/pay/click/complete']], 'CLICK_SERVICE_ID, CLICK_MERCHANT_ID, CLICK_SECRET_KEY') +
      line('Payme' + (on.test ? ' (sinov)' : ''), on.payme, [['Endpoint URL', '/pay/payme']], 'PAYME_MERCHANT_ID, PAYME_KEY') +
      '<div class="tiny muted" style="padding:8px 0 10px;line-height:1.4">Ulangan bo\'lsa, odamlar to\'lagan zahoti o\'yinchoq osiladi — chek tekshirish shart emas. Karta ham kiritilgan bo\'lsa, «yoki kartaga o\'tkazma» varianti qo\'shimcha ko\'rinadi.</div></div>';
  }

  // =================================================== O'YINCHOQLAR (funksiya va animatsiya namoyishi)
  function screenBalls() {
    var T = A.set;
    var body = !T ? loading() : T.balls.map(function (b) {
      return '<div class="card white" style="gap:10px">' +
        '<div class="row" style="gap:14px;align-items:center"><img src="/static/img/ball-' + b.kind + '.png?v=3" alt="" style="width:64px;height:75px;object-fit:contain;flex:0 0 auto">' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600;font-size:17px">' + esc(b.title) + '</span>' +
        '<span class="small muted">' + som(b.uzs) + '</span></span></div>' +
        '<div class="small" style="line-height:1.4">' + esc(b.about) + '</div>' +
        '<div class="row" style="flex-wrap:wrap;gap:6px">' + b.perks.map(function (p) { return '<span class="chip bg">' + esc(p) + '</span>'; }).join('') + '</div>' +
        '<button class="pill-btn" data-a="fx" data-k="' + b.kind + '">▶ Animatsiyani ko\'rish<span class="arrow">' + I.arrow + '</span></button>' +
        '<div class="tiny muted">' + esc(b.anim) + '</div></div>';
    }).join('') + '<div class="card white" style="gap:8px"><span style="font-weight:600">Bepul o\'yinchoqlar</span>' +
      '<div class="row" style="gap:10px">' + T.free.map(function (k) { return '<img src="/static/img/ball-' + k + '.png?v=3" alt="" style="width:44px;height:52px;object-fit:contain">'; }).join('') + '</div>' +
      '<div class="tiny muted">Har kishi har archaga 1 ta, oddiy tilak (300 belgi), animatsiyasiz.</div></div>';
    return '<div class="screen">' + backRow() + '<h1 class="h-light">O\'yinchoqlar</h1>' +
      '<div class="small muted" style="line-height:1.4">Hamma premium o\'yinchoqda: uzun tilak va surat. Ustiga har birining o\'z funksiyasi va ochilganda o\'z animatsiyasi bor. Narxlar — Sozlamalar bo\'limida.</div>' + body + '</div>';
  }

  function screenTexts() {
    var T = A.set;
    var body = !T ? loading() : '<div class="card white list">' + T.texts.map(function (t) {
      return '<button class="lrow tapable" data-a="text" data-k="' + t.key + '" style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left">' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(t.title) + '</span><span class="tiny muted">' + esc(t.sub) + '</span></span>' +
        (t.custom ? '<span class="chip mint">o\'zgargan</span>' : '') + I.arrow + '</button>';
    }).join('') + '</div>';
    return '<div class="screen">' + backRow() + '<h1 class="h-light">Bot matnlari</h1>' +
      '<div class="small muted" style="line-height:1.4">Foydalanuvchilarga boradigan xabarlar. O\'zgartirsangiz, darhol kuchga kiradi.</div>' + body + '</div>';
  }
  function screenText() {
    var t = A.text;
    if (!t) return '<div class="screen">' + backRow() + loading() + '</div>';
    var ph = t.placeholders.length ? '<div class="row" style="flex-wrap:wrap;gap:6px"><span class="tiny muted">Bosing — matnga qo\'shiladi:</span>' +
      t.placeholders.map(function (p) { return '<button class="chip lilac" data-a="ph" data-p="' + esc(p) + '" style="border:0;cursor:pointer">{' + esc(p) + '}</button>'; }).join('') + '</div>' : '';
    return '<div class="screen">' + backRow(t.custom ? '<span class="chip mint">o\'zgartirilgan</span>' : '<span class="chip">standart</span>') +
      '<div class="small muted" style="font-weight:500">' + esc(t.sub) + '</div>' +
      '<h1 class="h-light" style="font-size:28px">' + esc(t.title) + '</h1>' +
      '<textarea data-t="text" rows="' + (t.key === 'share' ? 3 : 8) + '" maxlength="1500" style="' + fieldCss + ';font-size:15px;line-height:1.45">' + esc(t.text) + '</textarea>' +
      (t.key !== 'share' ? '<div class="tiny muted" style="padding:0 6px;line-height:1.5">&lt;b&gt;qalin&lt;/b&gt; va &lt;i&gt;kursiv&lt;/i&gt; ishlaydi.</div>' : '') + ph +
      '<button class="pill-btn tall" data-a="tx-save">Saqlash<span class="arrow">' + I.check + '</span></button>' +
      (t.custom ? '<button class="soft-btn" data-a="tx-reset" style="color:var(--ember)">Standartga qaytarish</button>' : '') + '</div>';
  }
  // =================================================== KIMLAR KIRDI (kanal statistikasidek)
  function loadUsers(more) {
    var off = more && A.users ? A.users.items.length : 0;
    api('/api/admin/users?offset=' + off + (A.userQ ? '&q=' + encodeURIComponent(A.userQ) : '') +
      (A.userSrc ? '&src=ad' + A.userSrc : A.userRef ? '&ref=' + A.userRef : A.userTab === 'inv' ? '&sort=inv' : '')).then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      if (more && A.users) { A.users.items = A.users.items.concat(r.items); A.users.total = r.total; }
      else { if (A.users && A.users.daily && !r.daily) { r.daily = A.users.daily; r.summary = A.users.summary; } A.users = r; }
      rerender();
    });
  }
  function screenUsers() {
    var U = A.users;
    var head0 = '<div class="screen">' + top() + '<h1 class="h-light" style="margin-top:6px">Kimlar kirdi</h1>';
    if (!U) return head0 + loading() + '</div>';
    var out = head0;
    if (U.summary) {
      var sm = U.summary;
      var max = Math.max.apply(null, U.daily.map(function (x) { return x.n; }).concat([1]));
      var bars = U.daily.map(function (x, i) {
        var h = Math.max(3, Math.round(x.n / max * 100));
        var last = i === U.daily.length - 1;
        return '<div title="' + esc(x.d) + ': ' + x.n + '" style="flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:4px;height:100%">' +
          (x.n && (last || (x.n === max && i < U.daily.length - 3)) ? '<span class="tiny" style="font-weight:600">' + num(x.n) + '</span>' : '') +
          '<span style="display:block;width:100%;height:' + h + '%;border-radius:5px;background:' + (last ? 'var(--ink)' : x.n ? '#f2c94c' : 'var(--bg)') + '"></span></div>';
      }).join('');
      var d0 = U.daily[0].d.slice(5).split('-').reverse().join('.'), d1 = U.daily[U.daily.length - 1].d.slice(5).split('-').reverse().join('.');
      out += '<div class="grid2">' +
        '<div class="card mint" style="gap:8px"><div class="small sub">Jami</div><div class="num-light" style="font-size:32px">' + num(sm.total) + '</div><div class="tiny sub">+' + num(sm.today) + ' bugun · +' + num(sm.week) + ' hafta</div></div>' +
        '<div class="card peach" style="gap:8px"><div class="small sub">Do\'st havolasi orqali</div><div class="num-light" style="font-size:32px">' + (sm.total ? Math.round(sm.via_friend / sm.total * 100) : 0) + '%</div><div class="tiny sub">' + num(sm.via_friend) + ' kishi</div></div>' +
        '<div class="card lilac" style="gap:8px"><div class="small sub">Archa yaratgan</div><div class="num-light" style="font-size:32px">' + num(sm.with_tree) + '</div><div class="tiny sub">' + (sm.total ? Math.round(sm.with_tree / sm.total * 100) : 0) + '% foydalanuvchi</div></div>' +
        '<div class="card pink" style="gap:8px"><div class="small sub">Botni bloklagan</div><div class="num-light" style="font-size:32px">' + num(sm.blocked) + '</div><div class="tiny sub">xabar bormaydi</div></div>' +
        '</div>' +
        '<div class="card peach" style="gap:8px"><div class="between"><span style="font-weight:600">🎁 Tabrik qutisi orqali</span><span class="tiny sub">+' + num(sm.via_card_today || 0) + ' bugun</span></div>' +
        '<div style="display:flex;align-items:baseline;gap:8px"><span class="num-light" style="font-size:32px">' + num(sm.via_card || 0) + '</span><span class="small sub">yangi odam keldi</span></div>' +
        '<div class="tiny sub">' + num(sm.card_trees || 0) + ' tasi archa yaratdi' + (sm.via_card ? ' (' + Math.round((sm.card_trees || 0) / sm.via_card * 100) + '%)' : '') +
        (sm.card_paid != null ? ' · ' + num(sm.card_paid) + ' so\'m to\'ladi' : '') + '</div>' +
        '<div class="tiny sub">' + num(sm.cards || 0) + ' ta quti yaratilgan · ' + num(sm.card_opens || 0) + ' marta ochilgan' +
        (sm.cards ? ' · har qutiga ' + (Math.round((sm.via_card || 0) / sm.cards * 10) / 10) + ' yangi odam' : '') + (sm.card_sales != null ? ' · sotuv ' + num(sm.card_sales) + ' so\'m' : '') + '</div></div>' +
        '<div class="card mint" style="gap:8px"><div class="between"><span style="font-weight:600">🎯 «Meni qanchalik bilasan?» testi</span><span class="tiny sub">+' + num(sm.via_quiz_today || 0) + ' bugun</span></div>' +
        '<div style="display:flex;align-items:baseline;gap:8px"><span class="num-light" style="font-size:32px">' + num(sm.via_quiz || 0) + '</span><span class="small sub">yangi odam test havolasidan keldi</span></div>' +
        '<div class="tiny sub">' + num(sm.quiz_trees || 0) + ' tasi archa yaratdi' + (sm.via_quiz ? ' (' + Math.round((sm.quiz_trees || 0) / sm.via_quiz * 100) + '%)' : '') + '</div>' +
        '<div class="tiny sub">' + num(sm.quizzes || 0) + ' ta test yaratilgan (+' + num(sm.quizzes_today || 0) + ' bugun) · ' + num(sm.quiz_plays || 0) + ' marta yechilgan (+' + num(sm.quiz_plays_today || 0) + ' bugun)' +
        (sm.quiz_started ? ' · ' + num(sm.quiz_started) + ' ta chala' : '') + '</div>' +
        '<div class="tiny sub">' + num(sm.quiz_viral || 0) + ' kishi do\'stining testini yechib, o\'z testini tuzdi' + (sm.quizzes ? ' · har testga ' + (Math.round((sm.quiz_plays || 0) / sm.quizzes * 10) / 10) + ' yechim' : '') + '</div></div>' +
        '<div class="card white" style="gap:10px"><div class="between"><span style="font-weight:600">Yangi foydalanuvchilar · 30 kun</span><span class="tiny muted">kunlik</span></div>' +
        '<div style="display:flex;gap:3px;align-items:flex-end;height:130px">' + bars + '</div>' +
        '<div class="between tiny muted"><span>' + d0 + '</span><span>bugun ' + d1 + '</span></div></div>' +
        '<button class="soft-btn" data-a="export" style="gap:8px">' + I.file + ' Excel (CSV) — botga yuborish</button>';
    }
    if (A.userSrc) {
      var sc = U.src || {};
      out += '<div class="card lilac" style="gap:6px"><div class="small sub">Reklama #' + A.userSrc + (sc.day ? ' · ' + esc(sc.day) : '') + '</div>' +
        '<div style="font-size:22px;font-weight:600">' + esc(sc.title || '') + '</div>' +
        '<div class="small">Havola orqali ' + num(U.total) + ' kishi kirdi' + (sc.amount ? ' · ' + num(sc.amount) + ' so\'m sarflangan' : '') + '</div>' +
        '<button class="soft-btn" data-a="go-finance" style="background:#fff">← Moliyaga qaytish</button></div>';
    } else if (A.userRef) {
      out += '<div class="card peach" style="gap:6px"><div class="small sub">Taklif qilgan odam</div>' +
        '<div style="font-size:22px;font-weight:600">' + esc(U.refName || '') + '</div>' +
        '<div class="small">' + num(U.total) + ' kishini olib kelgan</div>' +
        '<button class="soft-btn" data-a="users-unref" style="background:#fff">← Hamma foydalanuvchilar</button></div>';
    } else {
      out += '<div class="row" style="gap:6px"><button class="tab' + (A.userTab !== 'inv' ? ' on' : '') + '" data-a="users-tab" data-t="new">Oxirgi kirganlar</button>' +
        '<button class="tab' + (A.userTab === 'inv' ? ' on' : '') + '" data-a="users-tab" data-t="inv">Kim nechta taklif qilgan</button></div>';
    }
    out += '<div class="card white" style="gap:8px;padding:10px 14px"><div class="row" style="gap:8px">' +
      '<input data-uq placeholder="Ism, @username yoki ID" value="' + esc(A.userQ || '') + '" style="flex:1;border:0;background:var(--bg);border-radius:12px;padding:10px 12px;font:inherit">' +
      '<button class="chip lg" data-a="users-find" style="border:0;cursor:pointer">Qidirish</button></div></div>';
    var list = U.items.map(function (u) {
      var tags = [];
      if (u.tree) tags.push('🎄 archa · ' + num(u.wishes) + ' tilak');
      if (u.hung) tags.push('✍️ ' + num(u.hung) + ' ta tilak yozgan');
      if (u.ref) tags.push('👥 ' + esc(u.ref) + ' orqali');
      if (u.paid) tags.push('💳 o\'zi ' + num(u.paid) + ' so\'m to\'ladi');
      if (u.treePaid) tags.push('🎁 archasiga ' + num(u.treePaid) + ' so\'mlik sovg\'a');
      var inv = u.invited ? '<button data-a="users-ref" data-id="' + u.id + '" style="all:unset;cursor:pointer;text-align:center;flex:0 0 auto;padding:6px 10px;border-radius:14px;background:var(--yellow)">' +
        '<span class="num-light" style="display:block;font-size:22px;line-height:1">' + num(u.invited) + '</span><span class="tiny" style="font-weight:600">taklif</span></button>' : '';
      if (u.invited) tags.push('📨 ' + num(u.invited) + ' kishi taklif qilgan' + (u.invTrees ? ', ' + num(u.invTrees) + ' tasi archa ochgan' : ''));
      return '<div class="lrow" style="align-items:flex-start"><span class="avatar" style="background:' + ['var(--yellow)', 'var(--peach)', 'var(--lilac)', 'var(--mint)'][u.id % 4] + '">' + esc((u.name || '?').trim().charAt(0).toUpperCase()) + '</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(u.name) +
        (u.username ? ' <span class="muted" style="font-weight:500">@' + esc(u.username) + '</span>' : '') + (u.blocked ? ' <span class="chip pink">bloklagan</span>' : '') + '</span>' +
        '<span class="tiny muted" style="display:block">' + esc(when(u.joined)) + ' · ID ' + u.id +
        ' · <button data-a="gift-user" data-id="' + u.id + '" data-name="' + esc(u.name) + '" style="all:unset;cursor:pointer;color:var(--ink);font-weight:600">🎁 sovg\'a</button></span>' +
        (tags.length ? '<span class="tiny" style="display:block;margin-top:2px">' + tags.join(' · ') + '</span>' : '') + '</span>' +
        (u.tree ? '<button class="tree-thumb" data-a="tree-view" data-id="' + u.id + '" data-t="' + esc(u.tree) + '" data-w="' + u.wishes + '" aria-label="Archasini ko\'rish">' +
          '<img loading="lazy" src="/share/' + u.id + '.jpg?v=' + u.wishes + '" alt=""><span>ko\'rish</span></button>' : '') + inv + '</div>';
    }).join('');
    out += '<div class="card white list"><div class="between" style="padding-top:12px"><span class="brand" style="font-size:11px;color:var(--muted)">' + (A.userQ ? 'Qidiruv natijasi' : A.userSrc ? 'Reklamadan kelganlar' : A.userRef ? 'U taklif qilganlar' : A.userTab === 'inv' ? 'Eng ko\'p taklif qilganlar' : 'Oxirgi qo\'shilganlar') + '</span><span class="tiny muted">' + num(U.total) + ' kishi</span></div>' +
      (list || '<div class="small muted" style="padding:10px 0">Hech kim topilmadi.</div>') +
      (U.items.length < U.total ? '<button class="soft-btn" data-a="users-more" style="margin:10px 0">Yana ko\'rsatish (' + num(U.total - U.items.length) + ')</button>' : '') + '</div>';
    return out + '</div>';
  }
  function treeSheet(id, title, wishes) {
    sheet('<div style="font-size:22px;font-weight:500">🎄 ' + esc(title) + '</div>' +
      '<div class="small muted" style="margin-top:-6px">' + num(wishes) + ' ta tilak · ID ' + id + '</div>' +
      '<img src="/share/' + id + '.jpg?v=' + wishes + '" alt="" style="width:100%;border-radius:20px;display:block;background:#0f2620;min-height:120px">' +
      '<button class="pill-btn" data-open>Ilovada ochish<span class="arrow">' + I.arrow + '</span></button>' +
      '<button class="soft-btn" data-cancel>Yopish</button>',
    function (e) { if (e.target.closest('[data-open]')) { stopPreview(); location.href = '/?t=' + id + (qs.get('dev') ? '&dev=' + encodeURIComponent(qs.get('dev')) + '&name=' + encodeURIComponent(qs.get('name') || 'Admin') : ''); } });
  }
  // =================================================== PREMIUM SOVG'A
  function giftState() { return { user: '', pick: null, items: {}, note: '', notify: true, found: null, prNote: '', prLimit: '' }; }
  // Post uchun sovg'a havolasi: kanal postiga tugma — bosgan har kimga bitta premium o'yinchoq
  function loadPromos() {
    api('/api/admin/promos').then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      A.promos = r;
      if (S.screen === 'gifts') rerender();
    });
  }
  function promoNew(btn) {
    btn.disabled = true;
    api('/api/admin/promo', { note: A.gift.prNote, limit: A.gift.prLimit }).then(function (r) {
      btn.disabled = false;
      if (!r.ok) return toast(r.message);
      haptic('success');
      A.gift.prNote = ''; A.gift.prLimit = '';
      copyText(r.link);
      loadPromos();
    });
  }
  function promoToggle(code, on) {
    api('/api/admin/promo/set', { code: code, active: on }).then(function (r) {
      if (!r.ok) return toast(r.message);
      toast(on ? 'Havola qayta ochildi' : 'Havola to\'xtatildi');
      loadPromos();
    });
  }
  function promoCard() {
    var P = A.promos, g = A.gift;
    var out = '<div class="card white" style="gap:10px"><div class="brand" style="font-size:11px;color:var(--muted)">🔗 Post uchun sovg\'a havolasi</div>' +
      '<div class="small muted" style="line-height:1.5">Havolani kanal postiga tugma qilib qo\'ying. Bosgan har kim bir marta premium o\'yinchoq oladi (o\'zi tanlaydi). Archasi yo\'q bo\'lsa — avval archa yaratadi, keyin oladi.</div>' +
      '<input data-g="prNote" placeholder="Izoh: masalan, Shaxsiy kanal · 12-dekabr posti" value="' + esc(g.prNote) + '" style="border:0;background:var(--bg);border-radius:12px;padding:12px;font:inherit">' +
      '<div class="row" style="gap:8px"><input data-g="prLimit" inputmode="numeric" placeholder="Limit (bo\'sh — cheksiz)" value="' + esc(g.prLimit) + '" style="flex:1;border:0;background:var(--bg);border-radius:12px;padding:12px;font:inherit">' +
      '<button class="chip lg yellow" data-a="pr-new" style="border:0;cursor:pointer">Havola yaratish</button></div>';
    if (!P) return out + loading() + '</div>';
    if (!P.appName) out += '<div class="tiny" style="color:#b4542f">⚠️ Mini App nomi (APP_NAME) sozlanmagan — havola bot chatini ochadi va sovg\'a ishlamaydi.</div>';
    out += P.items.map(function (p) {
      var full = p.limit && p.claimed >= p.limit;
      return '<div class="lrow" style="align-items:flex-start"><span class="avatar" style="background:' + (p.active && !full ? 'var(--mint)' : 'var(--bg)') + '">🎁</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(p.note || p.code) + '</span>' +
        '<span class="tiny muted" style="display:block;word-break:break-all">' + esc(p.link) + '</span>' +
        '<span class="row" style="gap:6px;margin-top:6px;flex-wrap:wrap"><span class="chip mint">oldi: ' + num(p.claimed) + (p.limit ? ' / ' + num(p.limit) : '') + '</span>' +
        (p.today ? '<span class="chip bg">bugun +' + num(p.today) + '</span>' : '') +
        (full ? '<span class="chip pink">limit to\'ldi</span>' : p.active ? '' : '<span class="chip pink">to\'xtatilgan</span>') +
        '<button class="chip" data-a="pr-copy" data-link="' + esc(p.link) + '" style="border:0;cursor:pointer">Nusxalash</button>' +
        '<button class="chip" data-a="pr-toggle" data-code="' + p.code + '" data-on="' + (p.active ? 0 : 1) + '" style="border:0;cursor:pointer">' + (p.active ? 'To\'xtatish' : 'Qayta ochish') + '</button>' +
        '</span></span></div>';
    }).join('');
    return out + '</div>';
  }
  function loadGrants() {
    api('/api/admin/grants').then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      A.grants = r;
      if (S.screen === 'gifts') rerender();
    });
  }
  function giftFind() {
    var q = (A.gift.user || '').trim();
    if (!q) return toast('Ism, @username yoki ID yozing');
    api('/api/admin/users?q=' + encodeURIComponent(q)).then(function (r) {
      if (!r.ok) return toast(r.message);
      A.gift.found = r.items.slice(0, 6);
      rerender();
    });
  }
  function giftCount() { var n = 0; Object.keys(A.gift.items).forEach(function (k) { n += A.gift.items[k]; }); return n; }
  function giftSend(btn) {
    var g = A.gift;
    if (!g.pick && !g.user.trim()) return toast('Kimga sovg\'a qilishni tanlang');
    if (!giftCount()) return toast('Kamida bitta o\'yinchoq tanlang');
    btn.disabled = true;
    api('/api/admin/grant', { user: g.pick ? String(g.pick.id) : g.user, items: g.items, note: g.note, notify: g.notify }).then(function (r) {
      btn.disabled = false;
      if (!r.ok) return toast(r.message);
      haptic('success');
      toast('🎁 ' + r.name + ': ' + r.total + ' ta o\'yinchoq berildi' + (g.notify ? (r.sent ? ', xabar yuborildi' : ' (xabar bormadi — botni bloklagan)') : ''));
      A.gift = giftState();
      loadGrants();
    });
  }
  function giftRevoke(id) {
    confirmBox('Ishlatilmagan o\'yinchoqlar qaytarib olinsinmi? Osib bo\'lingan o\'yinchoqlar archada qoladi.').then(function (yes) {
      if (!yes) return;
      api('/api/admin/grant/' + id + '/revoke', {}).then(function (r) {
        if (!r.ok) return toast(r.message);
        toast(r.taken ? r.taken + ' ta o\'yinchoq qaytarib olindi' : 'Hammasi ishlatilgan — qaytaradigan o\'yinchoq qolmagan');
        loadGrants();
      });
    });
  }
  function screenGifts() {
    var G = A.grants;
    if (!A.gift) A.gift = giftState();
    var g = A.gift;
    var out = '<div class="screen">' + backRow() + '<h1 class="h-light">Premium sovg\'a</h1>' +
      '<div class="small muted" style="padding:0 4px;margin-top:-6px;line-height:1.5">Bloggerga o\'yinchoqlar bering — u ularni istalgan do\'stining archasiga to\'lovsiz osadi va video qiladi.</div>';
    out += promoCard();
    if (!G) return out + loading() + '</div>';
    // 1. kimga
    var who = g.pick
      ? '<div class="lrow" style="padding:4px 0"><span class="avatar" style="background:var(--yellow)">' + esc((g.pick.name || '?').charAt(0).toUpperCase()) + '</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(g.pick.name) + (g.pick.username ? ' <span class="muted" style="font-weight:500">@' + esc(g.pick.username) + '</span>' : '') + '</span>' +
        '<span class="tiny muted">ID ' + g.pick.id + '</span></span>' + delBtn('g-unpick', '') + '</div>'
      : '<div class="row" style="gap:8px"><input data-g="user" placeholder="@username, ism yoki Telegram ID" value="' + esc(g.user) + '" style="flex:1;border:0;background:var(--bg);border-radius:12px;padding:12px;font:inherit">' +
        '<button class="chip lg" data-a="g-find" style="border:0;cursor:pointer">Topish</button></div>' +
        (g.found ? (g.found.length ? g.found.map(function (u) {
          return '<button class="lrow tapable" data-a="g-pick" data-id="' + u.id + '" data-name="' + esc(u.name) + '" data-u="' + esc(u.username || '') + '" style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left">' +
            '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(u.name) + (u.username ? ' <span class="muted" style="font-weight:500">@' + esc(u.username) + '</span>' : '') + '</span>' +
            '<span class="tiny muted">ID ' + u.id + (u.tree ? ' · 🎄 archasi bor' : '') + '</span></span><span class="chip yellow">Tanlash</span></button>';
        }).join('') : '<div class="small muted">Topilmadi. U avval botga /start bosgan bo\'lishi kerak.</div>') : '');
    out += '<div class="card white" style="gap:10px"><div class="brand" style="font-size:11px;color:var(--muted)">1 · Kimga</div>' + who + '</div>';
    // 2. o'yinchoqlar
    var tiles = G.kinds.map(function (k) {
      var n = g.items[k.kind] || 0;
      return '<div style="background:' + (n ? '#FFF6D6' : 'var(--bg)') + ';border:2px solid ' + (n ? 'var(--yellow)' : 'transparent') + ';border-radius:18px;padding:10px 6px 8px;display:flex;flex-direction:column;align-items:center;gap:4px">' +
        '<img src="/static/img/ball-' + k.kind + '.png?v=3" alt="" style="width:46px;height:54px;object-fit:contain">' +
        '<span class="tiny" style="font-weight:600;text-align:center;line-height:1.2;min-height:2.4em">' + esc(k.title) + '</span>' +
        '<span class="row" style="gap:6px;justify-content:center">' +
        '<button data-a="g-step" data-k="' + k.kind + '" data-d="-1" style="width:28px;height:28px;border-radius:999px;border:0;background:#fff;font-size:18px;cursor:pointer">−</button>' +
        '<b style="min-width:16px;text-align:center">' + n + '</b>' +
        '<button data-a="g-step" data-k="' + k.kind + '" data-d="1" style="width:28px;height:28px;border-radius:999px;border:0;background:var(--ink);color:#fff;font-size:18px;cursor:pointer">+</button></span></div>';
    }).join('');
    out += '<div class="card white" style="gap:10px"><div class="between"><span class="brand" style="font-size:11px;color:var(--muted)">2 · Qaysi o\'yinchoqlar</span>' +
      '<span class="row" style="gap:6px"><button class="chip" data-a="g-all" style="border:0;cursor:pointer">Hammasidan 1 tadan</button>' +
      (giftCount() ? '<button class="chip pink" data-a="g-clear" style="border:0;cursor:pointer">Tozalash</button>' : '') + '</span></div>' +
      '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px">' + tiles + '</div></div>';
    // 3. izoh va yuborish
    out += '<div class="card white" style="gap:10px"><div class="brand" style="font-size:11px;color:var(--muted)">3 · Izoh (o\'zingiz uchun)</div>' +
      '<input data-g="note" placeholder="Masalan: Instagram @blogger, video 20-dekabrgacha" value="' + esc(g.note) + '" style="border:0;background:var(--bg);border-radius:12px;padding:12px;font:inherit">' +
      row('Botga xabar yuborish', toggle(g.notify, 'g-notify'), 'Sovg\'a haqida — matnini «Bot matnlari»da o\'zgartirasiz') + '</div>' +
      '<button class="pill-btn" data-a="g-send">🎁 Sovg\'a qilish' + (giftCount() ? ' · ' + giftCount() + ' ta o\'yinchoq' : '') + '<span class="arrow">' + I.check + '</span></button>';
    // tarix
    var titles = {};
    G.kinds.forEach(function (k) { titles[k.kind] = k.title.toLowerCase(); });
    var hist = G.items.map(function (h) {
      var what = Object.keys(h.items).map(function (k) { return h.items[k] + ' × ' + esc(titles[k] || k); }).join(', ');
      return '<div class="lrow" style="align-items:flex-start"><span class="avatar" style="background:var(--peach)">🎁</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(h.name) + (h.username ? ' <span class="muted" style="font-weight:500">@' + esc(h.username) + '</span>' : '') + '</span>' +
        '<span class="small" style="display:block">' + what + '</span>' +
        (h.note ? '<span class="tiny" style="display:block;margin-top:2px">📝 ' + esc(h.note) + '</span>' : '') +
        '<span class="tiny muted" style="display:block;margin-top:2px">' + esc(when(h.created)) + ' · ' + esc(h.by) + '</span>' +
        '<span class="row" style="gap:6px;margin-top:6px;flex-wrap:wrap"><span class="chip mint">osgan: ' + h.used + '</span><span class="chip bg">qolgan: ' + h.left + '</span>' +
        (h.revoked ? '<span class="chip pink">qaytarib olingan' + (h.revoked > 0 ? ' · ' + h.revoked : '') + '</span>'
          : '<button class="chip" data-a="g-revoke" data-id="' + h.id + '" style="border:0;cursor:pointer">Qaytarib olish</button>') + '</span></span></div>';
    }).join('');
    out += '<div class="card white list"><div class="between" style="padding-top:12px"><span class="brand" style="font-size:11px;color:var(--muted)">Berilgan sovg\'alar</span><span class="tiny muted">' + G.items.length + ' ta</span></div>' +
      (hist || '<div class="small muted" style="padding:10px 0">Hali sovg\'a berilmagan.</div>') + '</div>';
    return out + '</div>';
  }
  // =================================================== SAVDO
  function loadFunnel() {
    api('/api/admin/funnel?days=' + (A.fDays || 7)).then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      A.funnel = r;
      if (S.screen === 'sales') rerender();
    });
  }
  function screenSales() {
    var F = A.funnel, T = A.set;
    var out = '<div class="screen">' + backRow() + '<h1 class="h-light">Savdo</h1>';
    if (!F) return out + loading() + '</div>';
    var st = F.steps, days = F.days;
    var conv = st.form ? Math.round(st.paid / st.form * 1000) / 10 : 0;
    out += '<div class="row" style="gap:6px">' + [1, 7, 30].map(function (d) {
      return '<button class="tab' + (d === days ? ' on' : '') + '" data-a="f-days" data-d="' + d + '">' + (d === 1 ? 'Bugun' : d + ' kun') + '</button>';
    }).join('') + '</div>';
    out += '<div class="grid2">' +
      '<div class="card mint" style="gap:8px"><div class="small sub">Konversiya</div><div class="num-light" style="font-size:32px">' + conv + '%</div><div class="tiny sub">tilak ochgandan sotib olgangacha</div></div>' +
      '<div class="card peach" style="gap:8px"><div class="small sub">Bugungi savdo</div><div class="num-light" style="font-size:32px">' + num(F.today.uzs) + '</div><div class="tiny sub">so\'m · ' + num(F.today.count) + ' ta buyurtma</div></div>' +
      '</div>';
    var steps = [['form', 'Tilak oynasini ochdi'], ['pick', 'Premium o\'yinchoqni tanladi'], ['preview', 'Animatsiyani ko\'rdi'], ['checkout', 'To\'lovga o\'tdi'], ['paid', 'To\'ladi']];
    var max = Math.max(st.form, 1), prev = null;
    var bars = steps.map(function (x) {
      var n = st[x[0]] || 0, w = Math.max(2, Math.round(n / max * 100));
      var drop = prev && prev > n ? '<span class="tiny" style="color:var(--ember)">−' + Math.round((prev - n) / prev * 100) + '%</span>' : '';
      prev = x[0] === 'preview' ? prev : n;
      return '<div style="display:flex;flex-direction:column;gap:4px;padding:6px 0"><div class="between"><span class="small" style="font-weight:600">' + x[1] + '</span>' +
        '<span class="row" style="gap:8px">' + drop + '<span class="num-light" style="font-size:20px">' + num(n) + '</span></span></div>' +
        '<span style="display:block;height:10px;border-radius:6px;background:var(--bg)"><span style="display:block;height:100%;width:' + w + '%;border-radius:6px;background:' + (x[0] === 'paid' ? 'var(--ink)' : '#f2c94c') + '"></span></span></div>';
    }).join('');
    out += '<div class="card white" style="gap:4px"><div class="between"><span style="font-weight:600">Voronka</span><span class="tiny muted">noyob odamlar</span></div>' + bars +
      '<div class="tiny muted" style="line-height:1.4;padding-top:6px">Eng katta tushish qayerda bo\'lsa — o\'sha qadamni yaxshilash kerak. Animatsiyani ko\'rish ixtiyoriy, shuning uchun u keyingi qadamni hisoblashga ta\'sir qilmaydi.</div></div>';
    out += '<div class="card white list">' + head('Eng ko\'p sotilgan · ' + (days === 1 ? 'bugun' : days + ' kun')) +
      (F.top.length ? F.top.map(function (t) {
        return '<div class="lrow"><img src="/static/img/ball-' + esc(t.kind.split(':')[0]) + '.png?v=3" alt="" onerror="this.style.visibility=\'hidden\'" style="width:34px;height:40px;object-fit:contain">' +
          '<span class="grow" style="font-weight:600">' + esc(t.title) + '</span><span class="num-light" style="font-size:20px">' + num(t.n) + '</span></div>';
      }).join('') : '<div class="small muted" style="padding:10px 0">Hali sotuv yo\'q.</div>') + '</div>';
    if (T) {
      var sl = T.sale || { pct: 0, first: true, on: false, until: '' };
      var timeCss = 'border:0;background:var(--bg);border-radius:12px;padding:8px 10px;font-weight:600;max-width:190px';
      out += '<div class="card white list">' + head('Chegirma') +
        row('Holati', sl.on ? '<span class="chip mint">Yoqilgan · ' + sl.pct + '%</span>' : '<span class="chip">O\'chiq</span>', sl.on ? 'Ilovada chegirma va taymer ko\'rinmoqda' : 'Chegirma foizini kiriting va saqlang') +
        row('Chegirma foizi', '<input data-sale="pct" inputmode="numeric" value="' + (sl.pct || '') + '" placeholder="30" style="' + timeCss + ';width:90px">', '0 — chegirmani o\'chiradi · 90% gacha') +
        row('Tugash vaqti', '<input type="datetime-local" data-sale="until" value="' + esc(sl.until || '') + '" style="' + timeCss + '">', 'Toshkent vaqti · bo\'sh bo\'lsa — archalar ochilguncha') +
        row('Faqat birinchi xaridga', toggle(sl.first, 'sale-first'), sl.first ? 'Oldin premium olganlarga chegirma yo\'q' : 'Hamma xaridlarga') +
        '<button class="pill-btn" data-a="sale-save" style="margin:12px 0">Chegirmani saqlash<span class="arrow">' + I.check + '</span></button></div>';
    }
    return out + '</div>';
  }
  // =================================================== MOLIYA
  var CATS = [['reklama', '📢', 'Reklama'], ['bloger', '🎥', 'Bloger'], ['server', '🖥', 'Server'], ['dizayn', '🎨', 'Dizayn'], ['boshqa', '🧾', 'Boshqa']];
  function catIcon(c) { for (var i = 0; i < CATS.length; i++) if (CATS[i][0] === c) return CATS[i][1]; return '🧾'; }
  function dayName(d, today) {
    if (d === today) return 'bugun';
    var p = d.split('-');
    return (+p[2]) + '-' + MONTHS[+p[1] - 1];
  }
  function isoDay(dt) { var p = function (x) { return (x < 10 ? '0' : '') + x; }; return dt.getFullYear() + '-' + p(dt.getMonth() + 1) + '-' + p(dt.getDate()); }
  function loadFinance() {
    api('/api/admin/finance?days=' + (A.finDays || 0)).then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      A.fin = r;
      if (S.screen === 'finance') rerender();
    });
  }
  function copyText(t) {
    function done() { haptic('success'); toast('Havola nusxalandi'); }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(done, function () { prompt('Havola:', t); });
    else prompt('Havola:', t);
  }
  function delExpense(id) {
    confirmBox('Bu rasxod o\'chirilsinmi?').then(function (yes) {
      if (!yes) return;
      api('/api/admin/expense/' + id + '/delete', {}).then(function (r) {
        if (!r.ok) return toast(r.message);
        haptic('success'); toast('O\'chirildi'); loadFinance();
      });
    });
  }
  function adCard(e, today) {
    var roi = e.roi == null ? '' : e.roi >= 0 ? '<span class="roi p">+' + e.roi + '% o\'zini oqladi</span>'
      : e.revenue ? '<span class="roi n">' + e.roi + '% zarar</span>' : '<span class="roi n">Hali tushum yo\'q</span>';
    return '<div class="ad">' +
      '<div class="ad-top"><span class="ad-ic ' + (e.cat === 'bloger' ? 'peach' : 'lilac') + '">' + catIcon(e.cat) + '</span>' +
      '<span class="ad-nm"><b>' + esc(e.note || e.catTitle) + '</b><small>' + esc(e.catTitle) + ' · ' + dayName(e.day, today) + ' · #' + e.id + '</small></span>' +
      '<span class="ad-sum">' + num(e.amount) + '</span></div>' +
      '<div class="ad-kpi"><button class="kpi-btn" data-a="fin-users" data-id="' + e.id + '"><b>' + num(e.joined) + '</b>kirdi ›</button><span><b>' + (e.perUser == null ? '—' : num(e.perUser)) + '</b>so\'m/kishi</span>' +
      '<span><b>' + num(e.trees) + '</b>archa</span><span><b>' + num(e.revenue) + '</b>tushum</span></div>' +
      '<div class="between"><span class="tiny muted">' + (e.perTree ? '1 archa = ' + num(e.perTree) + ' so\'m' : e.paid ? num(e.paid) + ' kishi to\'ladi' : 'Hali archa ochilmadi') + '</span>' + roi + '</div>' +
      (e.treeRev ? '<div class="tiny muted">Tushum: o\'zlari <b>' + num(e.selfRev) + '</b> + archalariga do\'stlari <b>' + num(e.treeRev) + '</b></div>' : '') +
      '<div class="ad-link"><span>' + esc(e.link) + '</span>' +
      '<button class="round-btn" data-a="fin-copy" data-link="' + esc(e.link) + '" aria-label="Nusxalash">' + I.copy + '</button>' +
      delBtn('fin-del', 'data-id="' + e.id + '"') + '</div></div>';
  }
  function screenFinance() {
    var F = A.fin;
    var out = '<div class="screen">' + backRow() + '<h1 class="h-light">Moliya</h1>';
    var days = A.finDays || 0;
    out += '<div class="row" style="gap:6px;flex-wrap:wrap">' + [[1, 'Bugun'], [7, '7 kun'], [30, '30 kun'], [0, 'Hammasi']].map(function (d) {
      return '<button class="tab' + (d[0] === days ? ' on' : '') + '" data-a="fin-days" data-d="' + d[0] + '">' + d[1] + '</button>';
    }).join('') + '</div>';
    if (!F) return out + loading() + '</div>';
    out += '<div class="card xl black fin-hero"><span class="small sub">Sof foyda</span>' +
      '<span class="num-light fin-v' + (F.profit < 0 ? ' neg' : '') + '">' + (F.profit < 0 ? '−' : '') + num(Math.abs(F.profit)) + ' <small>so\'m</small></span>' +
      '<div class="fin-eq"><span>Tushum <b>' + num(F.income) + '</b></span><span>− Rasxod <b>' + num(F.expense) + '</b></span>' +
      (F.margin != null ? '<span class="' + (F.margin >= 0 ? 'm-p' : 'm-n') + '">Marja <b>' + F.margin + '%</b></span>' : '') + '</div>' +
      (F.stars ? '<span class="tiny sub">+ ' + num(F.stars) + ' ⭐ Stars alohida (so\'mga qo\'shilmagan)</span>' : '') + '</div>';
    var max = 1;
    F.daily.forEach(function (x) { max = Math.max(max, x.income, x.expense); });
    var n = F.daily.length, step = n > 14 ? 5 : n > 7 ? 2 : 1;
    out += '<div class="card white" style="gap:8px"><div class="between"><span style="font-weight:600">Kunlar bo\'yicha</span>' +
      '<span class="legend"><span><i style="background:var(--mint)"></i>tushum</span><span><i style="background:var(--pink)"></i>rasxod</span></span></div>' +
      '<div class="dbars" style="grid-template-columns:repeat(' + n + ',1fr)">' + F.daily.map(function (x) {
        return '<div data-a="fin-day" data-d="' + esc(x.day) + '"><i class="t" style="height:' + Math.round(x.income / max * 96) + 'px"></i>' +
          '<i class="r" style="height:' + Math.round(x.expense / max * 96) + 'px"></i></div>';
      }).join('') + '</div><div class="dlab" style="grid-template-columns:repeat(' + n + ',1fr)">' + F.daily.map(function (x, i) {
        return '<span>' + ((n - 1 - i) % step === 0 ? (x.day === F.today ? 'bugun' : +x.day.slice(8)) : '') + '</span>';
      }).join('') + '</div><div class="tiny muted" style="text-align:center">Kunni bosing — o\'sha kungi tushum va rasxod</div></div>';
    out += '<div class="card white" style="gap:0;padding:6px 16px"><div class="between" style="padding:10px 0 4px"><span style="font-weight:600">Reklama samaradorligi</span><span class="tiny muted">havola orqali kuzatiladi</span></div>' +
      (F.ads.length ? F.ads.map(function (e) { return adCard(e, F.today); }).join('')
        : '<div class="small muted" style="padding:6px 0 12px;line-height:1.45">Hali reklama yo\'q. «Rasxod qo\'shish» → «Reklama» yoki «Bloger» tanlang — sizga kuzatish havolasi beriladi. Uni postga qo\'ysangiz, kim kirdi, nechta archa ochdi, qancha to\'ladi — hammasi shu yerda ko\'rinadi.</div>') + '</div>';
    if (F.other.length) {
      out += '<div class="card white list">' + head('Boshqa rasxodlar') + F.other.map(function (e) {
        return '<div class="lrow"><span class="ico lg" style="font-size:18px;background:var(--bg)">' + catIcon(e.cat) + '</span><span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(e.note || e.catTitle) + '</span>' +
          '<span class="tiny muted">' + esc(e.catTitle) + ' · ' + dayName(e.day, F.today) + '</span></span><b style="white-space:nowrap">' + num(e.amount) + '</b>' + delBtn('fin-del', 'data-id="' + e.id + '"') + '</div>';
      }).join('') + '</div>';
    }
    if (F.cats.length > 1) {
      out += '<div class="card white list">' + head('Rasxod turlari') + F.cats.map(function (c) {
        return '<div class="lrow"><span class="grow small" style="font-weight:600">' + catIcon(c.cat) + ' ' + esc(c.title) + '</span><span class="tiny muted">' + pct(c.amount, F.expense) + '%</span><b>' + num(c.amount) + '</b></div>';
      }).join('') + '</div>';
    }
    return out + '<div style="height:70px"></div><button class="fab" data-a="fin-add">' + I.plus + 'Rasxod qo\'shish</button></div>';
  }
  // Grafikdagi bitta kun: tushum nimalardan, rasxod nimalarga
  var PAY_NAMES = { click: 'Click', payme: 'Payme', card: 'Karta (chek)' };
  function dayTitle(d) {
    var p = d.split('-'), dt = new Date(+p[0], +p[1] - 1, +p[2]);
    return (+p[2]) + '-' + MONTHS[+p[1] - 1] + ', ' + ['yakshanba', 'dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba'][dt.getDay()];
  }
  function finDaySheet(day) {
    var bg = sheet('<div style="font-size:24px;font-weight:500">' + esc(dayTitle(day)) + '</div>' + loading(), function () {});
    api('/api/admin/finance/day?d=' + encodeURIComponent(day)).then(function (r) {
      var box = bg.querySelector('.sheet');
      if (!box) return;
      if (!r.ok) { box.innerHTML = '<div class="small muted">' + esc(r.message) + '</div>'; return; }
      function tile(cls, label, v, neg) {
        return '<div class="card ' + cls + '" style="gap:4px;padding:12px"><span class="tiny sub" style="font-weight:600">' + label + '</span>' +
          '<span class="num-light" style="font-size:22px;white-space:nowrap">' + (neg ? '−' : '') + num(Math.abs(v)) + '</span></div>';
      }
      var h = '<div class="between"><div style="font-size:24px;font-weight:500">' + esc(dayTitle(day)) + '</div><button class="ico" data-cancel aria-label="Yopish" style="border:0;cursor:pointer">' + I.cross + '</button></div>' +
        '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px">' +
        tile('mint', 'Tushum', r.income) + tile('pink', 'Rasxod', r.expense) + tile(r.profit < 0 ? 'pink' : 'peach', 'Foyda', r.profit, r.profit < 0) + '</div>';
      h += '<div class="card white list" style="gap:0">' + head('Tushum · ' + num(r.count) + ' ta to\'lov') +
        (r.items.length ? r.items.map(function (it) {
          return '<div class="lrow"><span class="grow small" style="font-weight:600;min-width:0">' + esc(it.title) + '</span><span class="tiny muted">' + num(it.n) + ' ta</span><b style="white-space:nowrap">' + num(it.amount) + '</b></div>';
        }).join('') : '<div class="small muted" style="padding:6px 0 12px">Bu kuni to\'lov bo\'lmagan.</div>') +
        (r.methods.length > 1 || (r.methods[0] && r.methods[0].method !== 'card') ? '<div class="tiny muted" style="padding:8px 0 12px">' + r.methods.map(function (m) { return esc(PAY_NAMES[m.method] || m.method) + ' ' + num(m.amount); }).join(' · ') + '</div>' : '') +
        '</div>';
      h += '<div class="card white list" style="gap:0">' + head('Rasxod') +
        (r.expenses.length ? r.expenses.map(function (e) {
          return '<div class="lrow"><span style="font-size:18px">' + catIcon(e.cat) + '</span><span class="grow small" style="min-width:0"><b style="display:block">' + esc(e.note || e.catTitle) + '</b><span class="tiny muted">' + esc(e.catTitle) + '</span></span><b style="white-space:nowrap">' + num(e.amount) + '</b></div>';
        }).join('') : '<div class="small muted" style="padding:6px 0 12px">Bu kuni rasxod yozilmagan.</div>') + '</div>';
      box.innerHTML = h;
    });
  }
  // =================================================== ARCHALAR / TILAKLAR — kunlar bo'yicha
  function loadGrowth() {
    var what = A.grWhat === 'wishes' ? 'wishes' : 'trees';
    api('/api/admin/growth?what=' + what).then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      if (r.what !== (A.grWhat === 'wishes' ? 'wishes' : 'trees')) return;
      A.gr = r;
      if (S.screen === 'growth') rerender();
    });
  }
  function screenGrowth() {
    var W = A.grWhat === 'wishes', G = A.gr;
    var out = '<div class="screen">' + top() + '<h1 class="h-light" style="margin-top:6px">' + (W ? 'Tilaklar' : 'Archalar') + '</h1>' +
      '<div class="row" style="gap:6px">' + [['trees', 'Archalar'], ['wishes', 'Tilaklar']].map(function (t) {
        return '<button class="tab' + ((t[0] === 'wishes') === W ? ' on' : '') + '" data-a="gr-tab" data-w="' + t[0] + '">' + t[1] + '</button>';
      }).join('') + '</div>';
    if (!G || (G.what === 'wishes') !== W) return out + loading() + '</div>';
    var avg = Math.round(G.week / 7);
    function tile(cls, label, v, sub) {
      return '<div class="card ' + cls + '" style="gap:8px"><div class="small sub">' + label + '</div><div class="num-light" style="font-size:32px">' + v + '</div><div class="tiny sub">' + sub + '</div></div>';
    }
    out += '<div class="grid2">' +
      tile(W ? 'lilac' : 'peach', 'Jami', num(G.total), W ? num(G.premium) + ' premium' : 'ochilgan archalar') +
      tile('mint', 'Bugun', '+' + num(G.todayN), W ? num(G.premiumToday) + ' premium' : 'yangi archa') +
      tile('yellow', '7 kunda', '+' + num(G.week), 'kuniga ~' + num(avg)) +
      tile('pink', 'Eng ko\'p kun', num(G.best.n), G.best.n ? dayTitle(G.best.d) : '—') +
      '</div>';
    var sel = A.grSel || G.today, max = 1;
    G.daily.forEach(function (x) { max = Math.max(max, x.n); });
    var bars = G.daily.map(function (x) {
      var h = Math.max(3, Math.round(x.n / max * 100)), ph = x.n ? Math.round(x.p / x.n * h) : 0, on = x.d === sel;
      var col = on ? 'var(--ink)' : x.n ? (W ? '#B9AEDA' : '#E9B97A') : 'var(--bg)';
      return '<div data-a="gr-day" data-d="' + x.d + '" style="flex:1;display:flex;flex-direction:column;justify-content:flex-end;height:100%;cursor:pointer">' +
        '<span style="display:flex;flex-direction:column;justify-content:flex-end;width:100%;height:' + h + '%;border-radius:5px;overflow:hidden;background:' + col + '">' +
        (W && ph ? '<i style="display:block;height:' + Math.round(ph / h * 100) + '%;background:' + (on ? '#f2c94c' : '#8E7FC2') + '"></i>' : '') + '</span></div>';
    }).join('');
    var S0 = G.daily.filter(function (x) { return x.d === sel; })[0] || G.daily[G.daily.length - 1];
    var d0 = G.daily[0].d.slice(5).split('-').reverse().join('.');
    out += '<div class="card white" style="gap:10px"><div class="between"><span style="font-weight:600">Kunlar bo\'yicha · 30 kun</span>' +
      (W ? '<span class="legend"><span><i style="background:#B9AEDA"></i>bepul</span><span><i style="background:#8E7FC2"></i>premium</span></span>' : '<span class="tiny muted">kunni bosing</span>') + '</div>' +
      '<div style="display:flex;gap:3px;align-items:flex-end;height:130px">' + bars + '</div>' +
      '<div class="between tiny muted"><span>' + d0 + '</span><span>bugun</span></div>' +
      '<div class="between" style="border-top:1px solid var(--line);padding-top:10px"><span style="font-weight:600">' + esc(dayTitle(S0.d)) + (S0.d === G.today ? ' · bugun' : '') + '</span>' +
      '<span><b class="num-light" style="font-size:22px">' + num(S0.n) + '</b> <span class="small muted">' + (W ? 'tilak' : 'archa') + '</span></span></div>' +
      (W ? '<div class="between small"><span class="muted">bepul ' + num(S0.n - S0.p) + '</span><span class="muted">premium <b style="color:var(--ink)">' + num(S0.p) + '</b></span></div>' : '') +
      '</div>';
    if (W) out += '<button class="soft-btn" data-a="go-wishes">Tilaklarni ko\'rish va yashirish</button>';
    return out + '</div>';
  }
  function limitSheet(ref, cur, done) {
    var PRE = [1000, 2000, 5000, 10000];
    var bg = sheet('<div style="font-size:24px;font-weight:500">Stop-limit</div>' +
      '<div class="small muted" style="margin-top:-6px">' + esc(ref) + ' — shuncha odam o\'tgach, majburiy obuna o\'zi to\'xtaydi. Hozir: ' + num(done) + ' kishi o\'tgan.</div>' +
      '<div class="lbl">Necha kishi</div><div class="inp-big"><input data-f="limit" inputmode="numeric" placeholder="Masalan 3 500" autocomplete="off" value="' + (cur ? num(cur) : '') + '"><small>kishi</small></div>' +
      '<div class="row" style="gap:6px;flex-wrap:wrap">' + PRE.map(function (v) { return '<button class="tab" data-v="' + v + '">' + num(v) + '</button>'; }).join('') +
      '<button class="tab" data-v="0">Limitsiz</button></div>' + saveBtns,
    function (e, el, close) {
      var inp = el.querySelector('[data-f="limit"]');
      var b = e.target.closest('[data-v]');
      if (b) { inp.value = +b.dataset.v ? num(b.dataset.v) : ''; sync(); return; }
      if (!e.target.closest('[data-save]')) return;
      var v = +(inp.value || '').replace(/\D/g, '') || 0;
      if (v && v <= done) {
        confirmBox(num(done) + ' kishi allaqachon o\'tgan — kanal hozir majburiydan chiqadi. Davom etilsinmi?').then(function (y) { if (y) save(v); });
        return;
      }
      save(v);
    });
    function save(v) {
      api('/api/admin/channel/limit', { ref: ref, limit: v }).then(function (r) {
        if (!r.ok) { haptic('error'); toast(r.message); return; }
        haptic('success'); bg.remove();
        toast(r.stopped ? "Limitga yetgan — kanal majburiydan chiqarildi" : v ? 'Limit: ' + num(v) + ' kishi' : 'Limit olib tashlandi');
        loadSettings();
      });
    }
    var inp = bg.querySelector('[data-f="limit"]');
    function sync() {
      var v = +(inp.value || '').replace(/\D/g, '') || 0;
      bg.querySelectorAll('[data-v]').forEach(function (x) { x.classList.toggle('on', +x.dataset.v === v); });
    }
    inp.addEventListener('input', function () {
      var d = inp.value.replace(/\D/g, '').slice(0, 8);
      inp.value = d ? num(+d) : '';
      sync();
    });
    sync();
  }
  function expenseSheet() {
    var st = { cat: 'reklama', when: 'today' };
    var today = new Date(), yest = new Date(Date.now() - 864e5);
    var bg = sheet('<div style="font-size:24px;font-weight:500">Rasxod qo\'shish</div>' +
      '<div class="lbl">Summa</div><div class="inp-big"><input data-f="amount" inputmode="numeric" placeholder="200 000" autocomplete="off"><small>so\'m</small></div>' +
      '<div class="lbl">Turi</div><div class="cats">' + CATS.map(function (c) { return '<button data-cat="' + c[0] + '">' + c[1] + ' ' + c[2] + '</button>'; }).join('') + '</div>' +
      '<div class="lbl">Qayerga / izoh</div><input data-f="note" maxlength="120" placeholder="@kanal_nomi — kanal posti">' +
      '<div class="lbl">Sana</div><div class="cats"><button data-when="today">Bugun</button><button data-when="yest">Kecha</button>' +
      '<label class="cat-date"><span>📅 Boshqa kun</span><input type="date" data-f="day" max="' + isoDay(today) + '"></label></div>' +
      '<div class="track" data-track><b>🔗 Kuzatish havolasi</b><span class="small">Saqlagandan keyin havola beriladi. Postga shuni qo\'ying — kim kirdi, nechta archa ochdi, qancha to\'ladi, hammasi shu reklamaga yoziladi.</span></div>' +
      saveBtns,
    function (e, el, close) {
      var c = e.target.closest('[data-cat]'), w = e.target.closest('[data-when]');
      if (c) { st.cat = c.dataset.cat; sync(); return; }
      if (w) { st.when = w.dataset.when; el.querySelector('[data-f="day"]').value = ''; el.querySelector('.cat-date span').textContent = '📅 Boshqa kun'; sync(); return; }
      var cp = e.target.closest('[data-copy]');
      if (cp) { copyText(cp.dataset.copy); return; }
      if (e.target.closest('[data-done]')) { close(); loadFinance(); return; }
      if (!e.target.closest('[data-save]')) return;
      var amount = +(el.querySelector('[data-f="amount"]').value || '').replace(/\D/g, '');
      if (!amount) { toast('Summani kiriting'); return; }
      var dv = el.querySelector('[data-f="day"]').value;
      var day = dv || isoDay(st.when === 'yest' ? yest : today);
      var btn = e.target.closest('[data-save]'); btn.disabled = true;
      api('/api/admin/expense', { amount: amount, cat: st.cat, note: el.querySelector('[data-f="note"]').value, day: day }).then(function (r) {
        btn.disabled = false;
        if (!r.ok) { haptic('error'); toast(r.message); return; }
        haptic('success');
        if (!r.expense.link) { close(); toast('Rasxod qo\'shildi'); loadFinance(); return; }
        el.querySelector('.sheet').innerHTML = '<div style="font-size:24px;font-weight:500">Tayyor ✨</div>' +
          '<div class="small muted" style="margin-top:-6px">' + num(r.expense.amount) + ' so\'m · ' + esc(r.expense.catTitle) + (r.expense.note ? ' · ' + esc(r.expense.note) : '') + '</div>' +
          '<div class="track"><b>🔗 Kuzatish havolasi</b><span class="small">Reklama postiga aynan shu havolani qo\'ying. Shu havola orqali kirgan har bir yangi odam shu reklamaga yoziladi.</span>' +
          '<div class="ad-link"><span>' + esc(r.expense.link) + '</span><button class="round-btn" data-copy="' + esc(r.expense.link) + '" aria-label="Nusxalash">' + I.copy + '</button></div></div>' +
          '<button class="pill-btn" data-copy="' + esc(r.expense.link) + '">Havolani nusxalash<span class="arrow">' + I.copy + '</span></button>' +
          '<button class="soft-btn" data-done>Yopish</button>';
      });
    });
    var dateIn = bg.querySelector('[data-f="day"]');
    dateIn.addEventListener('change', function () {
      st.when = dateIn.value ? 'other' : 'today';
      bg.querySelector('.cat-date span').textContent = dateIn.value ? '📅 ' + dayName(dateIn.value, '') : '📅 Boshqa kun';
      sync();
    });
    bg.querySelector('[data-f="amount"]').addEventListener('input', function (e) {
      var v = e.target.value.replace(/\D/g, '').slice(0, 11);
      e.target.value = v ? num(+v) : '';
    });
    function sync() {
      Array.prototype.forEach.call(bg.querySelectorAll('[data-cat]'), function (b) { b.classList.toggle('on', b.dataset.cat === st.cat); });
      Array.prototype.forEach.call(bg.querySelectorAll('[data-when]'), function (b) { b.classList.toggle('on', b.dataset.when === st.when); });
      bg.querySelector('.cat-date').classList.toggle('on', st.when === 'other');
      var tr = bg.querySelector('[data-track]');
      if (tr) tr.style.display = st.cat === 'reklama' || st.cat === 'bloger' ? '' : 'none';
    }
    sync();
  }
  function wipeSheet() {
    sheet('<div style="font-size:22px;font-weight:500">Tabrik va daromadni tozalash</div>' +
      '<div class="small" style="line-height:1.5">Hamma <b>tilaklar</b> (ovoz va suratlari bilan), <b>buyurtmalar va daromad</b>, cheklar, sotib olingan paket va bezaklar o\'chadi. Foydalanuvchilar va ularning archalari qoladi.<br><br>Oldin baza zaxirasi olinib, botga yuboriladi.</div>' +
      '<div class="label">Tasdiqlash uchun <b>TOZALASH</b> deb yozing</div><input data-v="c" autocomplete="off" placeholder="TOZALASH">' +
      '<button class="pill-btn" data-save style="background:#c0392b">O\'chirish<span class="arrow">' + I.check + '</span></button><button class="soft-btn" data-cancel>Bekor qilish</button>',
    function (e, el, close) {
      if (!e.target.closest('[data-save]')) return;
      var v = el.querySelector('[data-v="c"]').value.trim();
      if (v.toUpperCase() !== 'TOZALASH') { toast('TOZALASH deb yozing'); return; }
      var btn = el.querySelector('[data-save]'); btn.disabled = true;
      api('/api/admin/wipe', { confirm: v }).then(function (r) {
        btn.disabled = false;
        if (!r.ok) { haptic('error'); toast(r.message); return; }
        haptic('success'); close();
        toast(num(r.wishes) + ' tilak va ' + num(r.orders) + ' buyurtma o\'chirildi. Zaxira botda.');
        loadSettings();
      });
    });
  }

  // Post yozuvchi uchun yagona sahifa: faqat kanal postlari
  function screenPosts() {
    return '<div class="screen" data-newspage>' + (S.poster ? top() : backRow()) +
      '<h1 class="h-light" style="margin-top:6px">Kanal postlari</h1>' + (A.news || loading()) + '</div>';
  }
  function screenAdmins() {
    var B = A.admins;
    var list = !B ? loading() : '<div class="card white list">' + B.items.map(function (a) {
      return '<div class="lrow"><span class="avatar" style="background:' + (a.main ? 'var(--yellow)' : 'var(--lilac)') + '">' + esc((a.name || '?')[0].toUpperCase()) + '</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(a.name || 'Nomaʼlum') + (a.me ? ' <span class="muted" style="font-weight:500">(siz)</span>' : '') + '</span>' +
        '<span class="tiny muted">' + a.id + (a.username ? ' · @' + esc(a.username) : '') + '</span></span>' +
        (a.main ? '<span class="chip yellow">asosiy</span>' : (B.can_manage ? delBtn('adm-del', 'data-id="' + a.id + '"') : '')) + '</div>';
    }).join('') + (B.can_manage ? addRow('adm-add', "Admin qo'shish") : '') + '</div>';
    return '<div class="screen">' + backRow() + '<h1 class="h-light">Adminlar</h1>' + list +
      (B ? '<div class="label" style="margin-top:8px">Post yozuvchilar</div><div class="card white list">' + (B.posters || []).map(function (a) {
        return '<div class="lrow"><span class="avatar" style="background:var(--mint, #d9f2e3)">' + esc((a.name || '?')[0].toUpperCase()) + '</span>' +
          '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(a.name || 'Nomaʼlum') + '</span>' +
          '<span class="tiny muted">' + a.id + (a.username ? ' · @' + esc(a.username) : '') + ' · faqat kanal postlari</span></span>' +
          (B.can_manage ? delBtn('pst-del', 'data-id="' + a.id + '"') : '') + '</div>';
      }).join('') + (B.can_manage ? addRow('pst-add', "Post yozuvchi qo'shish") : (B.posters || []).length ? '' : '<div class="small muted" style="padding:10px 0">Yo\'q</div>') + '</div>' +
      '<div class="tiny muted" style="padding:0 6px;line-height:1.5">Post yozuvchi admin panelda faqat «Kanal postlari»ni ko\'radi: matnni tahrirlaydi va kanalga joylaydi. Cheklar, pullar va sozlamalar unga yopiq.</div>' : '') +
      '<div class="tiny muted" style="padding:0 6px;line-height:1.5">' + (B && B.can_manage
        ? 'Yangi admin avval botni ochgan bo\'lishi kerak. Telegram ID ni @userinfobot orqali bilish mumkin.'
        : 'Adminlarni faqat asosiy adminlar qo\'sha oladi.') + ' Asosiy adminlar serverdagi .env faylida (ADMIN_IDS).</div></div>';
  }

  // ------------------------------------------------------------- oynalar
  function sheet(inner, onClick) {
    var bg = document.createElement('div');
    bg.className = 'sheet-bg';
    bg.innerHTML = '<div class="sheet pop">' + inner + '</div>';
    document.body.appendChild(bg);
    bg.addEventListener('click', function (e) {
      if (e.target === bg || e.target.closest('[data-cancel]')) { bg.remove(); return; }
      onClick(e, bg, function () { bg.remove(); });
    });
    var first = bg.querySelector('input,textarea');
    if (first) setTimeout(function () { first.focus(); }, 50);
    return bg;
  }
  var saveBtns = '<button class="pill-btn" data-save>Saqlash<span class="arrow">' + I.check + '</span></button><button class="soft-btn" data-cancel>Bekor qilish</button>';
  var REJECTS = [['money', '💸', 'Pul tushmadi', 'Chek bor, lekin kartaga kelmagan'],
    ['notreceipt', '📸', 'Bu chek emas', "Chek o'rniga boshqa rasm · 2 martadan keyin kartaga to'lov 1 kunga yopiladi"],
    ['unclear', '🧾', "Chek o'qilmaydi", "Xira, summa yoki vaqt ko'rinmaydi"],
    ['amount', '🪙', 'Summa kam', "Narxdan kamroq o'tkazilgan"],
    ['reused', '🔁', 'Eski yoki boshqa chek', "Avval ishlatilgan / boshqa to'lov"],
    ['other', '✍️', "O'zim yozaman", "Sababni qo'lda yozish"]];
  function rejectSheet(btn) {
    var pick = 'money';
    var bg = sheet('<div style="font-size:22px;font-weight:500">Nega rad etyapsiz?</div>' +
      '<div class="small muted" style="margin-top:-6px">Sababi odamga chiroyli xabar bo\'lib boradi</div>' +
      REJECTS.map(function (r, i) {
        return '<button data-r="' + r[0] + '" style="display:flex;gap:12px;align-items:center;width:100%;text-align:left;background:#fff;border-radius:16px;padding:12px 14px;cursor:pointer;font:inherit;border:2px solid ' + (i ? 'transparent' : 'var(--ink)') + '">' +
          '<span style="font-size:22px">' + r[1] + '</span><span><b style="display:block">' + r[2] + '</b><span class="tiny muted">' + r[3] + '</span></span></button>';
      }).join('') +
      '<textarea data-note rows="2" placeholder="Sabab — odamga shunday boradi" style="display:none;' + fieldCss + '"></textarea>' +
      '<button class="pill-btn" data-save style="justify-content:center">Rad etish va xabar yuborish</button><button class="soft-btn" data-cancel>Bekor qilish</button>',
    function (e, el, close) {
      var r = e.target.closest('[data-r]');
      if (r) {
        pick = r.dataset.r;
        Array.prototype.forEach.call(el.querySelectorAll('[data-r]'), function (b) { b.style.borderColor = b === r ? 'var(--ink)' : 'transparent'; });
        var note = el.querySelector('[data-note]');
        note.style.display = pick === 'other' ? 'block' : 'none';
        if (pick === 'other') note.focus();
        return;
      }
      if (!e.target.closest('[data-save]')) return;
      var text = el.querySelector('[data-note]').value.trim();
      if (pick === 'other' && !text) { toast('Sababni yozing'); return; }
      e.target.closest('[data-save]').disabled = true;
      api('/api/admin/order/' + btn.dataset.id, { decision: 'no', reason: pick, note: text }).then(function (res) {
        if (!res.ok) { toast(res.message); e.target.closest('[data-save]').disabled = false; return; }
        close(); haptic('success'); toast('Rad etildi — odamga xabar yuborildi'); loadOrders();
      });
    });
  }
  // Yangiliklar kanaliga tayyor postlar: ko'rish, qo'lda joylash, har kuni avtomatik
  function newsSheet() {
    api('/api/admin/news').then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      var done = r.items.filter(function (x) { return x.sent; }).length;
      var row = function (x) {
        return '<div style="display:flex;gap:12px;align-items:center;padding:8px 0;border-bottom:1px solid rgba(0,0,0,.06)">' +
          '<img data-view="' + x.id + '" src="' + x.img + '" style="width:54px;height:68px;object-fit:cover;border-radius:10px;cursor:pointer;flex:none">' +
          '<span class="grow" style="min-width:0"><b style="display:block">' + x.id + '. ' + esc(x.title) + '</b>' +
          '<span class="tiny muted">' + (x.sent ? '✓ joylangan · ' + esc(x.sent.slice(0, 10)) : 'hali joylanmagan') + (x.edited ? ' · tahrirlangan' : '') + '</span>' +
          '<button data-edit="' + x.id + '" style="display:block;margin-top:2px;border:0;background:none;padding:0;font:inherit;font-size:13px;font-weight:700;color:var(--ink);text-decoration:underline;cursor:pointer">✏️ Matnni tahrirlash</button></span>' +
          '<button class="chip ' + (x.sent ? 'bg' : 'yellow') + '" data-send="' + x.id + '" style="border:0;cursor:pointer;font:inherit;font-weight:700">' + (x.sent ? 'Yana' : 'Joylash') + '</button></div>';
      };
      var page = '<div class="small muted">' + (r.channel ? '@' + esc(r.channel) : 'Kanal kiritilmagan') + ' · ' + done + '/' + r.items.length + ' joylangan</div>' +
        (r.botAdmin === true ? '<div style="background:#e3f5e6;border-radius:16px;padding:12px 14px;font-size:14px">✅ <b>@' + esc(r.bot) + '</b> kanalda admin — postlar joylanadi</div>'
          : '<div style="background:#fff3d6;border-radius:16px;padding:12px 14px;font-size:14px;line-height:1.45">⚠️ ' + (r.botAdmin === false ? 'Bot hali kanalda admin emas.' : 'Bot kanalda admin bo\'lishi kerak.') +
            '<button data-askadmin class="pill-btn" style="margin-top:10px">Botni kanalga admin qilish<span class="arrow">' + I.check + '</span></button>' +
            '<div class="tiny muted" style="margin-top:8px">Bot sizga «Kanalni tanlash» tugmasini yuboradi → kanalni tanlang → «Ruxsat berish». ' +
            'Yoki qo\'lda: kanal → Administratorlar → Admin qo\'shish → <b>@' + esc(r.bot) + '</b> <a href="#" data-copybot style="color:inherit;font-weight:700">nusxalash</a></div></div>') +
        '<button data-auto style="display:flex;align-items:center;gap:12px;width:100%;text-align:left;background:#fff;border-radius:16px;padding:12px 14px;border:0;font:inherit;cursor:pointer">' +
          '<span class="grow"><b style="display:block">Har kuni avtomatik</b><span class="tiny muted">' + (r.auto ? 'Yoqilgan: har kuni ' + r.hour + ':00 da navbatdagi post' : "O'chiq — faqat qo'lda") + '</span></span>' +
          '<span class="chip ' + (r.auto ? 'yellow' : 'bg') + '">' + (r.auto ? 'yoqilgan' : "o'chiq") + '</span></button>' +
        (r.auto ? '<button data-hour class="soft-btn">Vaqtni o\'zgartirish (' + r.hour + ':00)</button>' : '') +
        '<div class="card white" style="padding:4px 14px">' + r.items.map(row).join('') + '</div>';
      // To'liq sahifa (oyna emas): ro'yxat uzun — Telegram'da bemalol suriladi
      A.news = page;
      A.newsClick = function (e) {
        var close = function () {};
        var v = e.target.closest('[data-view]'), s = e.target.closest('[data-send]');
        if (e.target.closest('[data-askadmin]')) {
          api('/api/admin/news/askadmin', {}).then(function (res) {
            if (!res.ok) { haptic('error'); toast(res.message); return; }
            haptic('success'); toast('Botga qarang — «Kanalni tanlash» tugmasi yuborildi');
            if (tg && tg.openTelegramLink) setTimeout(function () { tg.openTelegramLink('https://t.me/' + res.bot); }, 600);
          });
        } else if (e.target.closest('[data-copybot]')) {
          e.preventDefault();
          var t = '@' + r.bot;
          (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () { toast('Nusxalandi: ' + t); }, function () { toast(t); });
        } else if (e.target.closest('[data-auto]')) {
          api('/api/admin/news/auto', { on: !r.auto }).then(function (res) {
            if (!res.ok) { toast(res.message); return; }
            haptic('success'); toast(r.auto ? "Avtomatik joylash o'chirildi" : 'Har kuni avtomatik joylanadi'); close(); newsSheet();
          });
        } else if (e.target.closest('[data-hour]')) {
          close();
          textSheet('Soat nechada joylansin? (0–23)', '19', String(r.hour), function (val, c2) {
            api('/api/admin/news/auto', { on: true, hour: +val.replace(/\D/g, '') }).then(function (res) {
              if (!res.ok) { toast(res.message); return; }
              toast('Saqlandi'); c2(); newsSheet();
            });
          }, 'numeric');
        } else if (v || e.target.closest('[data-edit]')) {
          close();
          newsEdit(r.items.filter(function (i) { return i.id === +(v || e.target.closest('[data-edit]')).dataset[v ? 'view' : 'edit']; })[0]);
        } else if (s) {
          var it = r.items.filter(function (i) { return i.id === +s.dataset.send; })[0];
          confirmBox((it.sent ? 'Bu post allaqachon joylangan. Yana joylansinmi?' : '«' + it.title + '» postini') + ' @' + r.channel + ' kanaliga joylaysizmi?').then(function (yes) {
            if (!yes) return;
            s.disabled = true; s.textContent = '…';
            api('/api/admin/news/' + it.id + '/send', {}).then(function (res) {
              if (!res.ok) { haptic('error'); toast(res.message); s.disabled = false; s.textContent = 'Joylash'; return; }
              haptic('success'); toast('Kanalga joylandi'); close(); newsSheet();
            });
          });
        }
      };
      if (S.screen === 'posts') rerender(); else show('posts');
    });
  }
  function newsEdit(x) {
    var fc = 'width:100%;border:0;border-radius:16px;padding:12px 14px;font:inherit;background:#fff;color:var(--ink)';
    var bg = sheet('<div style="font-size:22px;font-weight:500">' + x.id + '. ' + esc(x.title) + '</div>' +
      '<img src="' + x.img + '" style="width:100%;border-radius:16px;display:block">' +
      '<div class="label">Post matni</div>' +
      '<textarea data-t rows="12" maxlength="1500" style="' + fc + ';font-size:15px;line-height:1.45">' + esc(x.raw) + '</textarea>' +
      '<div class="tiny muted" style="margin-top:-6px">**qalin** va _qiya_ ishlaydi · <span data-n></span>/1024 belgi</div>' +
      '<div class="label">Tugma matni</div><input data-b maxlength="40" value="' + esc(x.button) + '">' +
      '<div class="tiny muted" style="margin-top:-6px">Rasmdagi yozuvlar o\'zgarmaydi — faqat rasm ostidagi matn va tugma</div>' +
      saveBtns + (x.edited ? '<button class="soft-btn" data-reset>Asl matnga qaytarish</button>' : ''),
    function (e, b, close) {
      if (e.target.closest('[data-reset]')) {
        confirmBox('Asl matnga qaytarilsinmi?').then(function (yes) {
          if (!yes) return;
          api('/api/admin/news/' + x.id + '/edit', { reset: true }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            haptic('success'); toast('Asl matn tiklandi'); close(); newsSheet();
          });
        });
      } else if (e.target.closest('[data-save]')) {
        api('/api/admin/news/' + x.id + '/edit', { text: b.querySelector('[data-t]').value, button: b.querySelector('[data-b]').value }).then(function (r) {
          if (!r.ok) { haptic('error'); toast(r.message); return; }
          haptic('success'); toast('Saqlandi'); close(); newsSheet();
        });
      }
    });
    var ta = bg.querySelector('[data-t]'), n = bg.querySelector('[data-n]');
    var count = function () { n.textContent = ta.value.replace(/\*\*|(^|\W)_|_(?=\W|$)/g, '$1').length; };
    ta.addEventListener('input', count); count();
  }
  function textSheet(title, placeholder, value, onSave, mode) {
    sheet('<div style="font-size:22px;font-weight:500">' + esc(title) + '</div>' +
      '<input placeholder="' + esc(placeholder) + '" value="' + esc(value) + '"' + (mode ? ' inputmode="' + mode + '"' : '') + '>' + saveBtns,
    function (e, bg, close) { if (e.target.closest('[data-save]')) onSave(bg.querySelector('input').value.trim(), close); });
  }
  function priceSheet(p) {
    var T = A.set;
    sheet('<div style="font-size:22px;font-weight:500">' + esc(p.title) + '</div>' +
      '<div class="label">Narxi (so\'m)</div><input data-v="uzs" inputmode="numeric" value="' + p.uzs + '">' +
      (T.stars ? '<div class="label">Telegram Stars</div><input data-v="stars" inputmode="numeric" value="' + p.stars + '">' : '') + saveBtns,
    function (e, bg, close) {
      if (!e.target.closest('[data-save]')) return;
      var body = { kind: p.kind, uzs: +bg.querySelector('[data-v="uzs"]').value.replace(/\D/g, '') };
      var st = bg.querySelector('[data-v="stars"]');
      if (st) body.stars = +st.value.replace(/\D/g, '');
      saveSetting({ price: body }, 'Narx saqlandi').then(function (ok) { if (ok) close(); });
    });
  }
  function saveBundles(list, note) {
    var body = list.map(function (b) { return { id: b.id, title: b.title, items: b.items, uzs: b.uzs }; });
    return api('/api/admin/bundles', { bundles: body }).then(function (r) {
      if (!r.ok) { haptic('error'); toast(r.message); return false; }
      haptic('success'); if (note) toast(note); loadSettings(); return true;
    });
  }
  function themePctSheet() {
    var P = A.set.themePct, rows = [['tree', 'Barcha archalar'], ['bg', 'Barcha fonlar'], ['all', 'Hammasi birga (archa + fon)']];
    sheet('<div style="font-size:22px;font-weight:500">Bezak to\'plamlari</div>' +
      '<div class="small muted">Odamda hali yo\'q premium bezaklar narxidan shuncha foiz chegirma. Yangi yuklangan bezaklar ham o\'zi qo\'shiladi.</div>' +
      rows.map(function (r) { return '<div class="label">' + r[1] + ' — chegirma, %</div><input data-p="' + r[0] + '" inputmode="numeric" value="' + P[r[0]] + '">'; }).join('') + saveBtns,
    function (e, el, close) {
      if (!e.target.closest('[data-save]')) return;
      var d = {};
      rows.forEach(function (r) { d[r[0]] = +el.querySelector('[data-p="' + r[0] + '"]').value.replace(/\D/g, ''); });
      saveSetting({ themePct: d }, 'Saqlandi').then(function (ok) { if (ok) close(); });
    });
  }
  function refGoalSheet() {
    sheet('<div style="font-size:22px;font-weight:500">Do\'st chaqirish</div>' +
      '<div class="small muted">Odamning havolasi orqali kelib, o\'z archasini ochgan shuncha do\'st uchun 1 ta bepul premium o\'yinchoq (Kristall, Naqshli, Musiqali yoki Salyut). 0 — o\'chiq.</div>' +
      '<div class="label">Nechta do\'st</div><input data-goal inputmode="numeric" value="' + (A.set.refGoal || 0) + '">' + saveBtns,
    function (e, el, close) {
      if (!e.target.closest('[data-save]')) return;
      saveSetting({ refGoal: +el.querySelector('[data-goal]').value.replace(/\D/g, '') || 0 }, 'Saqlandi').then(function (ok) { if (ok) close(); });
    });
  }
  function cardTypeSheet() {
    var T = A.set, cur = T.cardType || 'auto';
    var opts = [['auto', 'Avto', 'Raqamdan aniqlanadi'], ['uzcard', 'Uzcard', ''], ['humo', 'Humo', '']];
    sheet('<div style="font-size:22px;font-weight:500">Karta turi</div>' +
      '<div class="small muted">To\'lov oynasida kartaning rangi va logosi shunga qarab chiqadi</div>' +
      opts.map(function (o) {
        var logo = o[0] === 'auto' ? '' : '<img src="/static/img/card-' + o[0] + '-c.png?v=1" alt="" style="height:24px">';
        return '<button class="lrow tapable" data-ct="' + o[0] + '" style="width:100%;background:' + (cur === o[0] ? 'var(--bg)' : 'none') + ';border:0;border-radius:14px;text-align:left;padding:12px">' +
          '<span class="ico lg ' + (cur === o[0] ? 'yellow' : 'bg') + '">' + (cur === o[0] ? I.check : '') + '</span>' +
          '<span class="grow"><span style="display:block;font-weight:600">' + o[1] + '</span>' + (o[2] ? '<span class="tiny muted">' + o[2] + '</span>' : '') + '</span>' + logo + '</button>';
      }).join('') + '<button class="soft-btn" data-cancel>Yopish</button>',
    function (e, el, close) {
      var b = e.target.closest('[data-ct]');
      if (b) saveSetting({ cardType: b.dataset.ct }, 'Saqlandi').then(function (r) { if (r) close(); });
    });
  }
  function bundleSheet(idx) {
    var T = A.set, list = (T.bundles || []).slice();
    var b = idx >= 0 ? list[idx] : { id: 't' + Date.now().toString(36).slice(-6), title: '', items: {}, uzs: 0 };
    var items = Object.assign({}, b.items);
    var balls = T.prices.filter(function (p) { return p.kind.indexOf(':') < 0; });
    var bg = sheet('<div style="font-size:22px;font-weight:500">' + (idx >= 0 ? "To'plamni tahrirlash" : "Yangi to'plam") + '</div>' +
      '<div class="label">Nomi</div><input data-v="title" maxlength="40" placeholder="masalan Do\'stlar to\'plami" value="' + esc(b.title) + '">' +
      '<div class="label">O\'yinchoqlar</div><div data-items style="max-height:38vh;overflow:auto"></div>' +
      '<div class="label">To\'plam narxi (so\'m)</div><input data-v="uzs" inputmode="numeric" placeholder="masalan 39000" value="' + (b.uzs || '') + '">' +
      '<div class="small muted" data-hint></div>' + saveBtns,
    function (e, el, close) {
      var st = e.target.closest('[data-k]');
      if (st) {
        var k = st.dataset.k, q = (items[k] || 0) + (+st.dataset.d);
        if (q <= 0) delete items[k]; else items[k] = Math.min(50, q);
        paint();
        return;
      }
      if (!e.target.closest('[data-save]')) return;
      var nb = { id: b.id, title: el.querySelector('[data-v="title"]').value.trim(), items: items,
        uzs: +el.querySelector('[data-v="uzs"]').value.replace(/\D/g, '') };
      if (!nb.title) return toast('Nomini yozing');
      if (!Object.keys(items).length) return toast('Kamida 1 ta o\'yinchoq tanlang');
      if (idx >= 0) list[idx] = nb; else list.push(nb);
      saveBundles(list, "To'plam saqlandi").then(function (ok) { if (ok) close(); });
    });
    function paint() {
      bg.querySelector('[data-items]').innerHTML = balls.map(function (p) {
        var q = items[p.kind] || 0;
        return '<div class="lrow"><img src="/static/img/ball-' + p.kind + '.png?v=3" alt="" style="width:32px;height:32px;object-fit:contain">' +
          '<span class="grow" style="font-weight:600;' + (q ? '' : 'opacity:.55') + '">' + esc(p.title) + '<span class="tiny muted" style="display:block;font-weight:500">' + som(p.uzs) + '</span></span>' +
          '<button class="round-btn" data-k="' + p.kind + '" data-d="-1" style="width:34px;height:34px;background:var(--bg)">' + I.minus + '</button>' +
          '<span style="min-width:26px;text-align:center;font-weight:700">' + q + '</span>' +
          '<button class="round-btn" data-k="' + p.kind + '" data-d="1" style="width:34px;height:34px;background:var(--bg)">' + I.plus + '</button></div>';
      }).join('');
      hint();
    }
    function hint() {
      var full = 0, n = 0;
      balls.forEach(function (p) { var q = items[p.kind] || 0; full += p.uzs * q; n += q; });
      var u = +bg.querySelector('[data-v="uzs"]').value.replace(/\D/g, '') || 0;
      bg.querySelector('[data-hint]').textContent = n ? n + ' ta o\'yinchoq · bittalab: ' + som(full) + (u && full > u ? ' · chegirma ' + Math.round((1 - u / full) * 100) + '%' : '') : '';
    }
    bg.addEventListener('input', hint);
    paint();
  }
  function packSheet() {
    var T = A.set, balls = T.prices.filter(function (p) { return p.kind.indexOf(':') < 0; }), kind = balls[0].kind;
    var bg = sheet('<div style="font-size:22px;font-weight:500">Yangi paket</div>' +
      '<div class="row" style="flex-wrap:wrap">' + balls.map(function (p, i) {
        return '<button class="tab' + (i ? '' : ' on') + '" data-kind="' + p.kind + '">' + esc(p.title) + '</button>';
      }).join('') + '</div>' +
      '<div class="label">Nechta o\'yinchoq</div><input data-v="qty" inputmode="numeric" value="3">' +
      '<div class="label">Paket narxi (so\'m)</div><input data-v="uzs" inputmode="numeric" placeholder="masalan 30000">' +
      '<div class="small muted" data-hint></div>' + saveBtns,
    function (e, el, close) {
      var k = e.target.closest('[data-kind]');
      if (k) {
        kind = k.dataset.kind;
        Array.prototype.forEach.call(el.querySelectorAll('[data-kind]'), function (b) { b.classList.toggle('on', b === k); });
        hint();
        return;
      }
      if (!e.target.closest('[data-save]')) return;
      api('/api/admin/pack', { kind: kind, qty: +el.querySelector('[data-v="qty"]').value, uzs: +el.querySelector('[data-v="uzs"]').value.replace(/\D/g, '') })
        .then(function (r) { if (!r.ok) { toast(r.message); return; } close(); toast("Paket qo'shildi"); loadSettings(); });
    });
    function hint() {
      var p = T.prices.filter(function (x) { return x.kind === kind; })[0];
      var q = +bg.querySelector('[data-v="qty"]').value || 0;
      bg.querySelector('[data-hint]').textContent = q > 1 ? 'Bittalab: ' + som(p.uzs * q) : '';
    }
    bg.addEventListener('input', hint);
    hint();
  }

  // ------------------------------------------------------------- yuklash
  function loadOverview() { api('/api/admin/overview').then(function (r) { if (r.ok) { A.ov = r; rerender(); } else fatal(r.message); }); }
  function loadOrders() { api('/api/admin/orders').then(function (r) { if (r.ok) { A.orders = r; rerender(); } else toast(r.message); }); }
  function loadWishes() {
    api('/api/admin/wishes' + (A.wishQuery ? '?id=' + encodeURIComponent(A.wishQuery) : '')).then(function (r) { if (r.ok) { A.wishes = r.items; rerender(); } else toast(r.message); });
  }
  function loadSettings(cb) { api('/api/admin/settings').then(function (r) { if (!r.ok) { toast(r.message); return; } A.set = r; if (cb) cb(); else rerender(); }); }
  function loadAudiences() { api('/api/admin/audiences').then(function (r) { if (r.ok) { A.aud = r.items; A.langs = r.langs; A.kinds = r.kinds; A.appAuthor = r.author; rerender(); } }); }
  function loadAdmins() { api('/api/admin/admins').then(function (r) { if (r.ok) { A.admins = r; rerender(); } else toast(r.message); }); }
  function loadCountdown() { api('/api/admin/countdown').then(function (r) { if (r.ok) { A.cd = r; if (S.screen === 'send') rerender(); } }); }
  function sendCountdown(test) {
    api('/api/admin/countdown/send', { test: !!test }).then(function (r) {
      if (!r.ok) { haptic('error'); toast(r.message); return; }
      haptic('success');
      if (test) toast("Sinov sizga yuborildi");
      A.job = r.job; rerender(); pollJob();
    });
  }
  function pollJob() {
    clearTimeout(A.jobTimer);
    api('/api/admin/broadcast').then(function (r) {
      if (!r.ok) return;
      A.job = r.job;
      if (S.screen === 'send') rerender();
      if (r.job && !r.job.done) A.jobTimer = setTimeout(pollJob, 1500);
      else if (r.job && r.job.kind === 'countdown' && S.screen === 'send') loadCountdown();
    });
  }
  function saveSetting(data, note) {
    return api('/api/admin/settings', data).then(function (r) {
      if (!r.ok) { haptic('error'); toast(r.message); loadSettings(); return false; }
      haptic('success');
      if (note) toast(note);
      loadSettings();
      return true;
    });
  }
  function fatal(text) {
    app.innerHTML = '<div class="screen" style="justify-content:center;align-items:center;text-align:center;gap:16px">' +
      '<div class="ico lg dark">' + I.gear + '</div><h1 class="h-light" style="font-size:26px">' + esc(text) + '</h1>' +
      '<button class="soft-btn" data-a="exit" style="max-width:240px">Archaga qaytish</button></div>';
  }

  function open(screen) {
    if (screen === 'home') { loadOverview(); }
    if (screen === 'orders') { loadOrders(); }
    if (screen === 'send') { loadAudiences(); loadCountdown(); pollJob(); loadPost(); }
    if (screen === 'settings') { loadSettings(); }
    if (screen === 'wishes') { A.wishes = null; loadWishes(); }
    if (screen === 'santa') { A.santa = null; A.santaOpen = 0; A.santaAll = false; loadSanta(); }
    if (screen === 'admins') { loadAdmins(); }
    if (screen === 'users') { A.users = null; A.userQ = ''; A.userRef = 0; A.userSrc = A.nextUserSrc || 0; A.nextUserSrc = 0; A.userTab = A.nextUserTab || 'new'; A.nextUserTab = ''; loadUsers(); }
    if ((screen === 'texts' || screen === 'balls' || screen === 'sales') && !A.set) { loadSettings(); }
    if (screen === 'sales') { A.funnel = null; loadFunnel(); }
    if (screen === 'gifts') { A.grants = null; A.promos = null; loadGrants(); loadPromos(); }
    if (screen === 'finance') { A.fin = null; loadFinance(); }
    if (screen === 'growth') { A.gr = null; A.grSel = ''; loadGrowth(); }
    show(screen);
  }
  function back() {
    stopPreview();
    if (S.screen === 'text') { show('texts'); return; }
    if (S.screen === 'texts' || S.screen === 'admins' || S.screen === 'posts') { if (!S.poster) open('settings'); return; }
    if (S.screen === 'users' && A.userSrc) { open('finance'); return; }
    open('home');
  }
  if (tg && tg.BackButton) tg.BackButton.onClick(back);

  // ---------------------------------------------------------------- musiqa
  var audio = null;
  function stopPreview() { if (audio) { audio.pause(); audio = null; } A.playing = false; }
  function togglePreview(file) {
    var was = A.playing;
    stopPreview();
    if (was === file) { rerender(); return; }
    var t = A.set.music.tracks.filter(function (x) { return x.file === file; })[0];
    if (!t) return;
    audio = new Audio(t.url);
    audio.volume = A.set.music.volume / 100;
    audio.onended = function () { stopPreview(); rerender(); };
    audio.play().then(function () { A.playing = file; rerender(); }).catch(function () { toast("Musiqani ijro etib bo'lmadi."); });
  }
  function uploadMusic() {
    pickFile('audio/mpeg,audio/mp3,audio/mp4,audio/x-m4a,audio/ogg,.mp3,.m4a,.ogg', function (f) {
      if (f.size > 12 * 1024 * 1024) { toast('Fayl 12 MB dan katta.'); return; }
      var fd = new FormData();
      fd.append('file', f, f.name);
      toast('Musiqa yuklanmoqda…');
      upload('/api/admin/music', fd).then(function (r) {
        if (!r.ok) { haptic('error'); toast(r.message); return; }
        haptic('success'); toast("Qo'shiq qo'shildi"); stopPreview(); loadSettings();
      });
    });
  }

  // ---------------------------------------------------------------- e'lon
  function sendBroadcast(test) {
    var m = A.msg;
    if (m.mode === 'post') {
      if (!A.post) { toast("Avval postni botga yuboring."); return; }
      var goPost = function () {
        var fd = new FormData();
        fd.append('segment', m.segment); fd.append('lang', m.lang || ''); fd.append('post', '1');
        fd.append('button', m.button ? '1' : '0'); fd.append('test', test ? '1' : '0');
        if (m.appWish && m.segment !== 'no_tree') {
          if ((m.appText || '').trim().length < 3) { toast('Tilak matnini yozing.'); return; }
          fd.append('app_wish', '1'); fd.append('app_kind', m.appKind); fd.append('app_text', m.appText);
        }
        upload('/api/admin/broadcast', fd).then(function (r) {
          if (!r.ok) { haptic('error'); toast(r.message); return; }
          A.job = r.job; if (r.hung) toast(num(r.hung) + ' ta archaga tilak osildi');
          haptic('success'); rerender(); pollJob();
        });
      };
      if (test) { goPost(); return; }
      confirmBox(num(audCount()) + " kishiga post yuborilsinmi?").then(function (ok) { if (ok) goPost(); });
      return;
    }
    var split = !m.lang && m.split;
    var hasText = split ? LANG_ORDER.some(function (c) { return (m.texts[c] || '').trim(); }) : m.text.trim();
    if (!hasText && !m.file) { toast('Xabar matnini yozing.'); return; }
    if (split && !(m.texts.uz || '').trim() && !m.file) { toast("O'zbekcha matnni ham yozing — u boshqa tillarga zaxira."); return; }
    var go = function () {
      var fd = new FormData();
      fd.append('segment', m.segment);
      fd.append('lang', m.lang || '');
      if (split) { fd.append('text', m.texts.uz || ''); fd.append('texts', JSON.stringify(m.texts)); }
      else fd.append('text', m.text);
      fd.append('button', m.button ? '1' : '0');
      fd.append('test', test ? '1' : '0');
      if (m.appWish && m.segment !== 'no_tree') {
        if ((m.appText || '').trim().length < 3) { toast('Tilak matnini yozing.'); return; }
        fd.append('app_wish', '1'); fd.append('app_kind', m.appKind); fd.append('app_text', m.appText);
      }
      if (m.file) fd.append('file', m.file, m.file.name || 'rasm.jpg');
      upload('/api/admin/broadcast', fd).then(function (r) {
        if (!r.ok) { haptic('error'); toast(r.message); return; }
        A.job = r.job;
        if (r.hung) toast(num(r.hung) + ' ta archaga tilak osildi');
        if (!test) { m.text = ''; m.texts = {}; m.file = null; m.preview = ''; }
        haptic('success');
        rerender();
        pollJob();
      });
    };
    if (test) { go(); return; }
    var count = audCount();
    confirmBox(num(count) + " kishiga" + (m.lang ? ' (' + LANG_META[m.lang][1] + ')' : '') + " e'lon yuborilsinmi?").then(function (ok) { if (ok) go(); });
  }

  // ---------------------------------------------------------------- hodisalar
  app.addEventListener('input', function (e) {
    var t = e.target;
    if (t.dataset.m) A.msg[t.dataset.m] = t.value;
    if (t.dataset.lt) A.msg.texts[t.dataset.lt] = t.value;
    if (t.dataset.t && A.text) A.text.text = t.value;
    if (t.id === 'wish-q') A.wishQuery = t.value.trim();
  });
  app.addEventListener('change', function (e) {
    var t = e.target;
    if (t.dataset.s === 'openAt' && t.value) saveSetting({ openAt: t.value }, 'Ochilish vaqti saqlandi');
  });
  app.addEventListener('input', function (e) {
    var k = e.target.dataset && e.target.dataset.g;
    if (k && A.gift) A.gift[k] = e.target.value;
  });
  app.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && e.target.dataset.g === 'user') { e.preventDefault(); giftFind(); return; }
    if (e.key === 'Enter' && e.target.id === 'santa-q') { e.preventDefault(); A.santaQ = e.target.value; A.santa = null; rerender(); loadSanta(); return; }
    if (e.key === 'Enter' && e.target.id === 'wish-q') { e.preventDefault(); A.wishes = null; rerender(); loadWishes(); }
  });
  app.addEventListener('focusin', function (e) { if (/INPUT|TEXTAREA/.test(e.target.tagName)) document.body.classList.add('typing'); });
  app.addEventListener('focusout', function () { document.body.classList.remove('typing'); });

  app.addEventListener('click', function (e) {
    var img = e.target.closest('[data-receipt]');
    if (img && img.src) { window.open(img.src, '_blank'); return; }
    var el = e.target.closest('[data-a]');
    if (!el) return;
    var a = el.dataset.a, T = A.set;
    tap();
    switch (a) {
      case 'exit': stopPreview(); location.href = '/'; break;
      case 'tab': stopPreview(); open(el.dataset.to); break;
      case 'back': back(); break;
      case 'go-wishes': open('wishes'); break;
      case 'go-santa': A.santaQ = ''; A.santaTab = 'groups'; open('santa'); break;
      case 'santa-mail': A.santaMailOpen = A.santaMailOpen || {}; A.santaMailOpen[el.dataset.k] = !A.santaMailOpen[el.dataset.k]; rerender(); break;
      case 'santa-all': A.santaAll = !A.santaAll; A.santaOpen = 0; rerender(); break;
      case 'santa-tab': A.santaTab = el.dataset.t; rerender(); break;
      case 'santa-open': A.santaOpen = A.santaOpen === +el.dataset.id ? 0 : +el.dataset.id; rerender(); break;
      case 'santa-find': A.santaQ = (app.querySelector('#santa-q') || {}).value || ''; A.santa = null; rerender(); loadSanta(); break;
      case 'santa-draw':
        confirmBox('Shu davrada taqdirni hozir aylantiraymi? Hammaga bot xabar yuboradi.').then(function (yes) {
          if (!yes) return;
          api('/api/admin/santa/draw', { code: el.dataset.code }).then(function (r) { if (!r.ok) { toast(r.message); return; } haptic('success'); toast('Taqdir tanlandi'); loadSanta(); });
        });
        break;
      case 'go-texts': open('texts'); break;
      case 'go-admins': open('admins'); break;
      case 'go-users': open('users'); break;
      case 'go-growth': A.grWhat = el.dataset.w; open('growth'); break;
      case 'gr-tab': A.grWhat = el.dataset.w; open('growth'); break;
      case 'gr-day': A.grSel = el.dataset.d; rerender(); break;
      case 'go-balls': open('balls'); break;
      case 'go-sales': open('sales'); break;
      case 'go-finance': open('finance'); break;
      case 'fin-days': A.finDays = +el.dataset.d; A.fin = null; rerender(); loadFinance(); break;
      case 'fin-add': expenseSheet(); break;
      case 'tree-view': treeSheet(+el.dataset.id, el.dataset.t, +el.dataset.w); break;
      case 'fin-users': A.nextUserSrc = +el.dataset.id; open('users'); break;
      case 'fin-copy': copyText(el.dataset.link); break;
      case 'fin-del': delExpense(+el.dataset.id); break;
      case 'fin-day': finDaySheet(el.dataset.d); break;
      case 'go-gifts': A.gift = null; open('gifts'); break;
      case 'gift-user': A.gift = giftState(); A.gift.user = String(el.dataset.id); A.gift.pick = { id: +el.dataset.id, name: el.dataset.name }; open('gifts'); break;
      case 'g-find': giftFind(); break;
      case 'g-pick':
        A.gift.user = String(el.dataset.id); A.gift.pick = { id: +el.dataset.id, name: el.dataset.name, username: el.dataset.u || '' }; A.gift.found = null; rerender(); break;
      case 'g-unpick': A.gift.user = ''; A.gift.pick = null; rerender(); break;
      case 'g-step':
        var gk = el.dataset.k, gn = (A.gift.items[gk] || 0) + (+el.dataset.d);
        if (gn > 0) A.gift.items[gk] = Math.min(gn, 50); else delete A.gift.items[gk];
        rerender(); break;
      case 'g-all': A.grants.kinds.forEach(function (k) { A.gift.items[k.kind] = Math.max(1, A.gift.items[k.kind] || 0); }); rerender(); break;
      case 'g-clear': A.gift.items = {}; rerender(); break;
      case 'g-notify': A.gift.notify = !A.gift.notify; rerender(); break;
      case 'g-send': giftSend(el); break;
      case 'g-revoke': giftRevoke(+el.dataset.id); break;
      case 'pr-new': promoNew(el); break;
      case 'pr-copy': copyText(el.dataset.link); break;
      case 'pr-toggle': promoToggle(el.dataset.code, el.dataset.on === '1'); break;
      case 'f-days': A.fDays = +el.dataset.d; A.funnel = null; rerender(); loadFunnel(); break;
      case 'sale-first': A.set.sale.first = !A.set.sale.first; rerender(); break;
      case 'sale-save':
        var pct = +(app.querySelector('[data-sale="pct"]').value || '0').replace(/\D/g, '');
        saveSetting({ sale: { pct: pct, until: app.querySelector('[data-sale="until"]').value, first: A.set.sale.first } },
          pct ? 'Chegirma ' + pct + '% yoqildi' : 'Chegirma o\'chirildi');
        break;
      case 'fx': if (window.ArchaFX) { ArchaFX.backdrop = true; if (A.stopFx) A.stopFx(); A.stopFx = ArchaFX.play(el.dataset.k); haptic('success'); } break;
      case 'users-more': loadUsers(true); break;
      case 'users-tab': A.userTab = el.dataset.t; A.users = null; rerender(); loadUsers(); break;
      case 'users-ref': A.userRef = +el.dataset.id; A.userQ = ''; A.users = null; render(); window.scrollTo(0, 0); loadUsers(); break;
      case 'users-unref': A.userRef = 0; A.users = null; rerender(); loadUsers(); break;
      case 'go-inviters': A.nextUserTab = 'inv'; open('users'); break;
      case 'users-find':
        A.userQ = (app.querySelector('[data-uq]') || {}).value || '';
        A.users = null; rerender(); loadUsers();
        break;
      case 'wipe': wipeSheet(); break;
      case 'backup':
        toast('Zaxira olinmoqda…');
        api('/api/admin/backup', {}).then(function (r) {
          if (!r.ok) return toast(r.message);
          A.set.lastBackup = r.last;
          toast('Zaxira botga yuborildi (' + Math.max(1, Math.round(r.size / 1024)) + ' KB)');
          render();
        });
        break;
      case 'export':
        toast('Fayl tayyorlanmoqda…');
        api('/api/admin/export', {}).then(function (r) { toast(r.ok ? 'Fayl botga yuborildi (' + num(r.total) + ' kishi)' : r.message); });
        break;

      // cheklar
      case 'otab': A.ordersTab = el.dataset.t; rerender(); break;
      case 'order-no': rejectSheet(el); break;
      case 'order-revoke':
        confirmBox("Tasdiq bekor qilinsinmi? Berilgan o'yinchoq yoki bezak olib qo'yiladi, odamga «chek kelmagan» degan xabar boradi.").then(function (yes) {
          if (!yes) return;
          el.disabled = true;
          api('/api/admin/order/' + el.dataset.id, { decision: 'revoke' }).then(function (r) {
            if (!r.ok) { toast(r.message); el.disabled = false; return; }
            var t = r.took || {}, bits = [];
            if (t.wish) bits.push("o'yinchoq archadan olindi");
            if (t.credits) bits.push(t.credits + " ta o'yinchoq hisobdan olindi");
            if (t.themes) bits.push(t.themes + ' ta bezak olindi');
            if (t.box) bits.push('quti olindi');
            if (t.card) bits.push("tabrik qutisi o'chirildi");
            haptic('success'); toast('Qaytarildi' + (bits.length ? ': ' + bits.join(', ') : '')); loadOrders();
          });
        });
        break;
      case 'order-ok':
        var ok = true;
        confirmBox(ok ? "To'lov tasdiqlansinmi? O'yinchoq darhol archaga osiladi." : "To'lov rad etilsinmi? Odamga xabar boradi.").then(function (yes) {
          if (!yes) return;
          el.disabled = true;
          api('/api/admin/order/' + el.dataset.id, { decision: ok ? 'ok' : 'no' }).then(function (r) {
            if (!r.ok) { toast(r.message); el.disabled = false; return; }
            haptic('success');
            toast(ok ? 'Tasdiqlandi — o\'yinchoq osildi' : 'Rad etildi');
            loadOrders();
          });
        });
        break;

      // tilaklar
      case 'wish-find': A.wishes = null; rerender(); loadWishes(); break;
      case 'wish-hide':
        var hide = el.dataset.h === '1';
        api('/api/admin/wish/' + el.dataset.id + '/hide', { hidden: hide }).then(function (r) {
          if (!r.ok) { toast(r.message); return; }
          toast(hide ? 'Tilak yashirildi' : 'Tilak qaytarildi');
          loadWishes();
        });
        break;

      // e'lon
      case 'seg': A.msg.segment = el.dataset.k; rerender(); break;
      case 'msg-btn': A.msg.button = !A.msg.button; rerender(); break;
      case 'msg-lang': A.msg.lang = el.dataset.k; rerender(); break;
      case 'msg-split': A.msg.split = !A.msg.split; if (A.msg.split && !A.msg.texts.uz) A.msg.texts.uz = A.msg.text; A.msg.tab = 'uz'; rerender(); break;
      case 'msg-tab': A.msg.tab = el.dataset.k; rerender(); var ta = app.querySelector('textarea[data-lt]'); if (ta) ta.focus(); break;
      case 'app-wish': A.msg.appWish = !A.msg.appWish; rerender(); break;
      case 'app-kind': A.msg.appKind = el.dataset.k; rerender(); break;
      case 'msg-img':
        pickFile('image/jpeg,image/png,image/webp', function (f) {
          if (f.size > 8 * 1024 * 1024) { toast('Rasm 8 MB dan katta.'); return; }
          A.msg.file = f;
          A.msg.preview = URL.createObjectURL(f);
          rerender();
        });
        break;
      case 'msg-img-del': A.msg.file = null; A.msg.preview = ''; rerender(); break;
      case 'send': sendBroadcast(false); break;
      case 'msg-mode': A.msg.mode = el.dataset.k; if (A.msg.mode === 'post') loadPost(); rerender(); break;
      case 'post-reload': A.post = undefined; rerender(); loadPost(); break;
      case 'post-del': confirmBox("Saqlangan post o'chirilsinmi?").then(function (ok) { if (ok) api('/api/admin/post/delete', {}).then(function () { A.post = null; rerender(); }); }); break;
      case 'send-test': sendBroadcast(true); break;

      // sozlamalar
      case 'accept-toggle':
        var on = !T.accepting;
        confirmBox(on ? 'Tilak yozish qayta yoqilsinmi?' : "Tilak yozish vaqtincha to'xtatilsinmi? Do'stlar yangi tilak yoza olmaydi.").then(function (y) {
          if (y) saveSetting({ accepting: on }, on ? 'Tilak yozish yoqildi' : "Tilak yozish to'xtatildi");
        });
        break;
      case 'cd-test':
        sendCountdown(true);
        break;
      case 'cd-send':
        var C = A.cd || {};
        confirmBox(C.stalled ? "Bugungi eslatma to'xtagan joyidan davom ettirilsinmi?" : num(C.people || 0) + " kishiga bugungi eslatma yuborilsinmi?").then(function (y) { if (y) sendCountdown(false); });
        break;
      case 'card':
        textSheet('Karta raqami', '8600 0000 0000 0000', T.card, function (v, close) {
          saveSetting({ card: v }, v ? 'Karta saqlandi' : "Karta o'chirildi").then(function (r) { if (r) close(); });
        }, 'numeric');
        break;
      case 'news-posts': newsSheet(); break;
      case 'news-channel':
        textSheet('Yangiliklar kanali', '@kanal', T.newsChannel ? '@' + T.newsChannel : '', function (v, close) {
          saveSetting({ newsChannel: v }, 'Saqlandi').then(function (r) { if (r) close(); });
        });
        break;
      case 'log-channel':
        sheet('<div style="font-size:22px;font-weight:500">Log kanal</div>' +
          '<div class="tiny muted" style="line-height:1.5">1) Yopiq kanal oching. 2) «Botni kanalga admin qilish»ni bosing — bot sizga tugma yuboradi, kanalni tanlang. ' +
          'Shu bilan kanal o\'zi ulanadi.<br>Yoki botni qo\'lda admin qilib, kanal <b>@username</b> yoki <b>-100…</b> ID sini yozing.</div>' +
          '<input placeholder="@kanal yoki -1001234567890" value="">' +
          '<button class="soft-btn" data-logadmin>Botni kanalga admin qilish</button>' + saveBtns +
          (T.logChannel ? '<button class="soft-btn" data-logoff style="color:#b3261e">Log kanalni uzish</button>' : ''),
        function (e, bg, close) {
          if (e.target.closest('[data-logadmin]')) {
            api('/api/admin/log/askadmin', {}).then(function (r) {
              if (!r.ok) { toast(r.message); return; }
              toast('Botga o\'ting — u «Kanalni tanlash» tugmasini yubordi');
              if (tg && tg.openTelegramLink && r.bot) tg.openTelegramLink('https://t.me/' + r.bot);
            });
          } else if (e.target.closest('[data-save]')) {
            var v = bg.querySelector('input').value.trim();
            if (!v) { toast('Kanalni yozing'); return; }
            saveSetting({ logChannel: v }, 'Log kanal ulandi').then(function (r) { if (r) close(); });
          } else if (e.target.closest('[data-logoff]')) {
            saveSetting({ logChannel: '' }, 'Log kanal uzildi').then(function (r) { if (r) close(); });
          }
        });
        break;
      case 'support':
        textSheet('Yordam uchun username', '@username', T.support ? '@' + T.support : '', function (v, close) {
          saveSetting({ support: v }, 'Saqlandi').then(function (r) { if (r) close(); });
        });
        break;
      case 'holder':
        textSheet('Karta egasi', 'Ism Familiya', T.holder, function (v, close) {
          saveSetting({ holder: v }, 'Saqlandi').then(function (r) { if (r) close(); });
        });
        break;
      case 'price': priceSheet(T.prices.filter(function (p) { return p.kind === el.dataset.k; })[0]); break;
      case 'pack-add': packSheet(); break;
      case 'card-type': cardTypeSheet(); break;
      case 'theme-pct': themePctSheet(); break;
      case 'ref-goal': refGoalSheet(); break;
      case 'contest-prizes':
        textSheet("Bellashuv sovg'alari", "1-o'rin — …, 2–3-o'rin — …", T.contestPrizes || '', function (v, close) {
          saveSetting({ contestPrizes: v }, 'Saqlandi').then(function (r) { if (r) close(); });
        });
        break;
      case 'regions': saveSetting({ regionsOn: !A.set.regionsOn }, A.set.regionsOn ? "Bellashuv o'chirildi" : 'Bellashuv yoqildi'); break;
      case 'total': saveSetting({ totalOn: !A.set.totalOn }, A.set.totalOn ? "Tilaklar soni yashirildi" : "Tilaklar soni ko'rsatiladi"); break;
      case 'letters': toast("Xatlarni hech kim o'qimaydi — faqat egasiga yuboriladi"); break;
      case 'bundle-add': bundleSheet(-1); break;
      case 'bundle-edit': bundleSheet(+el.dataset.i); break;
      case 'bundle-del':
        confirmBox("To'plam o'chirilsinmi? Sotib olinganlari saqlanib qoladi.").then(function (y) {
          if (!y) return;
          var list = T.bundles.filter(function (_, i) { return i !== +el.dataset.i; });
          saveBundles(list, "To'plam o'chirildi");
        });
        break;
      case 'pack-del':
        confirmBox("Paket o'chirilsinmi? Sotib olinganlari saqlanib qoladi.").then(function (y) {
          if (y) api('/api/admin/pack/delete', { id: el.dataset.id }).then(function (r) { if (!r.ok) toast(r.message); loadSettings(); });
        });
        break;
      case 'ch-add':
        textSheet("Kanal qo'shish", '@kanal yoki https://t.me/kanal', '', function (v, close) {
          if (!v) return;
          api('/api/admin/channel', { ref: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); toast("Qo'shildi: " + r.title); loadSettings();
          });
        });
        break;
      case 'ch-limit':
        limitSheet(el.dataset.ref, +el.dataset.limit, +el.dataset.done);
        break;
      case 'ch-open':
        api('/api/admin/channel/open', { ref: el.dataset.ref, on: !T.channels.filter(function (c) { return c.ref === el.dataset.ref; })[0].openOnly }).then(function (r) {
          if (!r.ok) { toast(r.message); return; }
          haptic('success'); loadSettings();
        });
        break;
      case 'ch-del':
        confirmBox('Kanal majburiy obunadan olib tashlansinmi?').then(function (y) {
          if (y) api('/api/admin/channel/delete', { ref: el.dataset.ref }).then(function (r) { if (!r.ok) toast(r.message); loadSettings(); });
        });
        break;
      case 'music-toggle':
        if (!T.music.file) { uploadMusic(); break; }
        saveSetting({ music: { on: !T.music.on } }, T.music.on ? "Musiqa o'chirildi" : 'Musiqa yoqildi');
        break;
      case 'music-up': uploadMusic(); break;
      case 'theme-add': themeSheet(); break;
      case 'theme-del':
        var tp = el.dataset.part, tid = el.dataset.id;
        confirmBox("O'chirilsinmi? Uni tanlaganlarning archasi standart ko'rinishga qaytadi.").then(function (y) {
          if (y) api('/api/admin/theme/delete', { part: tp, id: tid }).then(function (r) { if (!r.ok) toast(r.message); loadSettings(); });
        });
        break;
      case 'music-play': togglePreview(el.dataset.f); break;
      case 'music-del':
        var mf = el.dataset.f;
        confirmBox("Bu qo'shiq o'chirilsinmi?").then(function (y) {
          if (y) { stopPreview(); api('/api/admin/music/delete', { file: mf }).then(function (r) { if (!r.ok) toast(r.message); loadSettings(); }); }
        });
        break;
      case 'vol':
        var v = Math.max(10, Math.min(100, T.music.volume + +el.dataset.d));
        if (v === T.music.volume) break;
        T.music.volume = v;
        if (audio) audio.volume = v / 100;
        rerender();
        clearTimeout(A.volTimer);
        A.volTimer = setTimeout(function () { api('/api/admin/settings', { music: { volume: v } }); }, 600);
        break;

      // matnlar
      case 'text':
        var t = A.set.texts.filter(function (x) { return x.key === el.dataset.k; })[0];
        A.text = JSON.parse(JSON.stringify(t));
        show('text');
        break;
      case 'ph':
        var box = app.querySelector('[data-t="text"]');
        if (box) {
          var ins = '{' + el.dataset.p + '}', pos = box.selectionStart || box.value.length;
          box.value = box.value.slice(0, pos) + ins + box.value.slice(pos);
          A.text.text = box.value;
          box.focus();
        }
        break;
      case 'tx-save':
        saveSetting({ text: { key: A.text.key, value: A.text.text } }, 'Matn saqlandi').then(function (r) {
          if (r) loadSettings(function () { show('texts'); });
        });
        break;
      case 'tx-reset':
        confirmBox('Matn standart holatga qaytarilsinmi?').then(function (y) {
          if (y) saveSetting({ text: { key: A.text.key, value: '' } }, 'Standart matn tiklandi').then(function (r) {
            if (r) loadSettings(function () { show('texts'); });
          });
        });
        break;

      // adminlar
      case 'adm-add':
        textSheet("Admin qo'shish", 'Telegram ID (masalan 123456789)', '', function (v, close) {
          api('/api/admin/admins', { id: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); toast('Admin qilindi: ' + r.name); loadAdmins();
          });
        }, 'numeric');
        break;
      case 'pst-add':
        textSheet("Post yozuvchi qo'shish", 'Telegram ID (masalan 123456789)', '', function (v, close) {
          api('/api/admin/posters', { id: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); toast('Post yozuvchi qilindi: ' + r.name); loadAdmins();
          });
        }, 'numeric');
        break;
      case 'pst-del':
        confirmBox('Post yozuvchilikdan olinsinmi?').then(function (y) {
          if (y) api('/api/admin/posters/' + el.dataset.id + '/delete', {}).then(function (r) { if (!r.ok) toast(r.message); loadAdmins(); });
        });
        break;
      case 'adm-del':
        confirmBox('Adminlikdan olinsinmi?').then(function (y) {
          if (y) api('/api/admin/admins/' + el.dataset.id + '/delete', {}).then(function (r) { if (!r.ok) toast(r.message); loadAdmins(); });
        });
        break;
    }
  });

  // Bosh sahifa ochiq tursa — «Hozir onlayn» har 10 soniyada (faqat shu karta yangilanadi)
  setInterval(function () {
    if (S.screen !== 'home' || !A.ov || document.hidden) return;
    api('/api/admin/online').then(function (r) {
      if (!r.ok || !A.ov) return;
      A.ov.online = r;
      var el = document.getElementById('online-card');
      if (el) el.outerHTML = liveCard(r);
    });
  }, 10000);

  // Ochilishgacha qolgan vaqt har soniyada yangilanadi
  setInterval(function () {
    Array.prototype.forEach.call(document.querySelectorAll('[data-countdown]'), function (n) { n.textContent = left(n.dataset.countdown); });
  }, 1000);

  if (!auth().Authorization) { fatal('Admin panelni bot orqali oching'); return; }
  // Rol: to'liq admin yoki faqat kanal postlarini ko'radigan post yozuvchi
  api('/api/admin/role').then(function (r) {
    if (!r.ok) { fatal('Faqat adminlar uchun.'); return; }
    if (r.role === 'poster') { S.poster = true; newsSheet(); return; }
    S.boss = !!r.boss;
    if (!S.boss && S.screen === 'orders') S.screen = 'home';
    open(S.screen);
  });
})();
