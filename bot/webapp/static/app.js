/* Aql chempionati — Telegram Mini App. Ekranlar dizayndagi «Pastel kartalar» (3-variant) bo'yicha. */
(function () {
  'use strict';

  var tg = window.Telegram && window.Telegram.WebApp;
  var app = document.getElementById('app');

  var S = {
    state: null,          // /api/state javobi
    screen: 'home',       // home | puzzle | result | rating | friends | rules
    puzzle: null,         // ochiq jumboq
    result: null,         // oxirgi javob natijasi
    ratingTab: 'all',
    rating: null,
    friends: null,
    offset: 0,            // server vaqti - qurilma vaqti
    busy: false
  };

  // ------------------------------------------------------------------ ikonlar
  var I = {
    search: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"></circle><path d="m20 20-4-4"></path></svg>',
    arrow: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7M8 7h9v9"></path></svg>',
    back: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"></path></svg>',
    check: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"></path></svg>',
    cross: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"></path></svg>',
    speaker: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11v2a1 1 0 0 0 1 1h2l5 4V6L7 10H5a1 1 0 0 0-1 1zM16 9a4 4 0 0 1 0 6"></path></svg>',
    user: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4"></circle><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"></path></svg>',
    phone: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a1 1 0 0 1-1 1A16 16 0 0 1 4 5a1 1 0 0 1 1-1z"></path></svg>',
    folder: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"></path></svg>',
    bulb: function (s) { s = s || 18; return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9V16h7v-2.1A6 6 0 0 0 12 3z"></path></svg>'; },
    copy: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2"></rect><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"></path></svg>',
    truck: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 7h11v9H3zM14 10h4l3 3v3h-7z"></path><circle cx="7" cy="18" r="2"></circle><circle cx="17" cy="18" r="2"></circle></svg>',
    cal: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3"></rect><path d="M3 10h18M8 3v4M16 3v4"></path></svg>',
    clock: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"></circle><path d="M12 7v5l3 2"></path></svg>',
    home: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"></path></svg>',
    chart: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 20V11M12 20V5M18 20v-6"></path></svg>',
    friends: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="9" cy="8" r="3.5"></circle><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M17 8v6M14 11h6"></path></svg>',
    chat: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z"></path><path d="M8 10h8M8 13h5"></path></svg>',
    chev: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 6 6 6-6 6"></path></svg>',
    help: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"></circle><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7M12 17h.01"></path></svg>'
  };

  var PASTELS = ['#F3CDBF', '#D3E4C9', '#DDD5EA', '#F1DDB8'];
  var MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];

  // --------------------------------------------------------------- yordamchi
  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function num(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ' '); }
  function now() { return Date.now() + S.offset; }
  function initial(name) { return esc((String(name || '?').trim()[0] || '?').toUpperCase()); }
  function pastel(i) { return PASTELS[i % PASTELS.length]; }
  function haptic(type) { try { tg.HapticFeedback.notificationOccurred(type); } catch (e) { /* yo'q */ } }
  function tap() { try { tg.HapticFeedback.impactOccurred('light'); } catch (e) { /* yo'q */ } }

  function dayMonth(iso) {
    var d = new Date(iso);
    return d.getDate() + '-' + MONTHS[d.getMonth()];
  }
  function rangeLabel() {
    var st = S.state;
    if (!st.start) return 'Tez orada';
    var a = new Date(st.start + 'T00:00:00');
    var b = new Date(a.getTime() + (st.days - 1) * 864e5);
    if (a.getMonth() === b.getMonth()) return a.getDate() + '–' + b.getDate() + ' ' + MONTHS[a.getMonth()];
    return a.getDate() + ' ' + MONTHS[a.getMonth()] + ' – ' + b.getDate() + ' ' + MONTHS[b.getMonth()];
  }
  function left(iso) {
    var ms = Math.max(new Date(iso).getTime() - now(), 0);
    var s = Math.floor(ms / 1000), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
    function p(x) { return (x < 10 ? '0' : '') + x; }
    return h > 0 ? p(h) + ':' + p(m) + ':' + p(sec) : p(m) + ':' + p(sec);
  }
  function caseNo(id) {
    // Jumboqning turnirdagi tartib raqami (Ish №)
    var list = S.state && S.state.allIds;
    var i = list ? list.indexOf(id) : -1;
    return i >= 0 ? i + 1 : id;
  }

  function toast(text) {
    var el = document.createElement('div');
    el.className = 'toast pop';
    el.textContent = text;
    document.body.appendChild(el);
    setTimeout(function () { el.remove(); }, 2600);
  }

  function api(path, body) {
    var opts = { headers: { 'Authorization': 'tma ' + (tg ? tg.initData : '') } };
    if (body !== undefined) {
      opts.method = 'POST';
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    return fetch(path, opts).then(function (r) {
      return r.json().catch(function () { return { ok: false, message: 'Server javob bermadi.' }; });
    }).catch(function () {
      return { ok: false, message: "Internet bilan aloqa yo'q." };
    });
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

  function share() {
    var link = S.state.me.ref_link;
    var text = "Isomdek fikrlay olasizmi? «Tanasiz aql» jumboq turniri — qo'shiling!";
    openLink('https://t.me/share/url?url=' + encodeURIComponent(link) + '&text=' + encodeURIComponent(text));
  }

  // --------------------------------------------------------------- yuklash
  function loadState() {
    return api('/api/state').then(function (r) {
      if (!r.ok) { fatal(r.message || 'Xatolik yuz berdi.'); return null; }
      S.offset = new Date(r.now).getTime() - Date.now();
      r.allIds = r.case_ids || [];
      S.state = r;
      return r;
    });
  }

  function fatal(text) {
    app.innerHTML = '<div class="screen" style="justify-content:center;align-items:center;text-align:center">' +
      '<div class="ico lg dark">' + I.search + '</div><h1 class="h-light" style="font-size:30px">' + esc(text) + '</h1></div>';
  }

  function go(screen) {
    S.screen = screen;
    tap();
    render();
    window.scrollTo(0, 0);
  }

  // ------------------------------------------------------------------- menyu
  function nav(active) {
    var items = [['home', I.home, 'Bugun'], ['rating', I.chart, 'Reyting'], ['friends', I.friends, "Do'stlar"], ['rules', I.help, 'Qoidalar']];
    return '<nav class="nav" aria-label="Asosiy menyu">' + items.map(function (it) {
      var on = it[0] === active;
      return '<button data-go="' + it[0] + '" class="' + (on ? 'on' : '') + '" aria-label="' + it[2] + '"' +
        (on ? ' aria-current="page"' : '') + '>' + it[1] + (on ? it[2] : '') + '</button>';
    }).join('') + '</nav>';
  }

  // ========================================================= 1 · KIRISH
  function screenJoin() {
    var st = S.state, me = st.me;
    var subOk = !me.missing.length;
    var stack = '<div class="stack"><span style="background:#F3CDBF">A</span><span style="background:#D3E4C9">S</span><span style="background:#DDD5EA">J</span></div>';

    var big;
    if (!subOk) {
      var ch = me.missing[0];
      big = '<div class="card peach span2">' +
        '<div class="between"><span class="ico">' + I.speaker + '</span><span class="chip dark">1-qadam</span></div>' +
        '<div style="font-size:22px;font-weight:500;line-height:1.15">' + esc(ch.title) + ' kanaliga obuna bo\'ling</div>' +
        '<div class="small sub" style="line-height:1.4">O\'ynash faqat kanal obunachilari uchun. Obuna bo\'lgach «Tekshirish»ni bosing.</div>' +
        '<button class="pill-btn" data-act="open-channel">Obuna bo\'lish<span class="arrow">' + I.arrow + '</span></button>' +
        '<button class="soft-btn" data-act="check-sub">Tekshirish</button></div>';
    } else {
      big = '<div class="card peach span2">' +
        '<div class="between"><span class="ico">' + I.phone + '</span><span class="chip dark">Oxirgi qadam</span></div>' +
        '<div style="font-size:22px;font-weight:500;line-height:1.15">Telefon raqamingiz</div>' +
        '<div class="small sub" style="line-height:1.4">Yutsangiz, kuryer kitobni olib kelishdan oldin qo\'ng\'iroq qiladi.</div>' +
        '<button class="pill-btn" data-act="phone">Raqamni ulashish<span class="arrow">' + I.arrow + '</span></button></div>';
    }

    return '<div class="screen">' +
      '<div class="row" style="gap:10px"><img class="mini-cover" src="/static/cover.jpg" alt="«Tanasiz aql» muqovasi">' +
      '<div class="grow"><div class="brand">Aql chempionati</div><div class="tiny muted">«Tanasiz aql» kitobi asosida</div></div>' +
      '<div class="chip" style="font-size:13px;font-weight:600;padding:8px 12px">' + esc(rangeLabel()) + '</div>' + adminDot() + '</div>' +
      '<h1 class="h-light h-xl" style="margin-top:18px">Isomdek fikrlay olasizmi?</h1>' +
      '<div class="row" style="flex-wrap:wrap;margin-top:8px">' +
      chipNum(st.days, 'kun', 'dark') + chipNum(st.total_puzzles || 22, 'jumboq', '#F1DDB8') + chipNum(st.top, 'kitob', '#DDD5EA') + '</div>' +
      '<div class="label" style="margin-top:10px">Qatnashish uchun ' + (me.need_phone ? 3 : 2) + ' qadam</div>' +
      '<div class="grid2">' +
      '<div class="card mint" style="gap:22px"><div class="between"><span class="ico">' + I.speaker + '</span>' +
      (subOk ? '<span class="chip">Tayyor</span>' : '<span class="chip dark">Kerak</span>') + '</div>' +
      '<div style="font-size:19px;font-weight:500;line-height:1.15">Kanalga<br>obuna</div></div>' +
      '<button class="card lilac tapable" style="gap:22px" data-act="edit-name"><div class="between" style="width:100%"><span class="ico">' + I.user + '</span><span class="chip">Tayyor</span></div>' +
      '<div style="font-size:19px;font-weight:500;line-height:1.15">Ism:<br>' + esc(me.name) + '</div></button>' +
      big + '</div>' +
      '<div class="grow"></div>' +
      '<div class="row small muted" style="gap:10px;font-weight:500">' + stack +
      (st.players ? num(st.players) + " kishi allaqachon o'ynayapti · bepul" : "Bepul · faqat kanal obunachilari uchun") + '</div>' +
      '</div>';
  }

  // Adminlar uchun sariq «A» — admin panelga kirish
  function adminDot() {
    if (!S.state.me.is_admin) return '';
    return '<button class="ico yellow" data-go="adm-home" aria-label="Admin panel" style="width:40px;height:40px;border:0;cursor:pointer;font-weight:700;font-size:15px">A</button>';
  }

  function chipNum(n, text, color) {
    var dark = color === 'dark';
    return '<span class="row" style="height:44px;padding:0 16px 0 6px;border-radius:999px;background:' + (dark ? '#18100A;color:#fff' : '#fff') +
      ';font-size:14px;font-weight:600"><span style="width:32px;height:32px;border-radius:999px;background:' + (dark ? '#fff;color:#18100A' : color) +
      ';display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700">' + esc(n) + '</span>' + esc(text) + '</span>';
  }

  // ========================================================== 2 · BUGUN
  function screenHome() {
    var st = S.state, me = st.me;
    if (st.status === 'finished') return screenFinal();

    var focus = null, others = [];
    st.today.forEach(function (p) {
      if (!focus && p.state === 'open' && !p.mine) focus = p;
    });
    if (!focus) st.today.forEach(function (p) { if (!focus && p.state === 'upcoming') focus = p; });
    st.today.forEach(function (p) { if (p !== focus) others.push(p); });

    // Sarlavha
    var title;
    if (st.status === 'not_set' || st.status === 'before') {
      title = st.start ? 'Turnir<br>' + esc(dayMonth(st.start + 'T00:00:00')) + 'da boshlanadi' : 'Turnir<br>tez orada';
    } else if (focus && focus.state === 'open') {
      title = st.day + '-kun. Ish №' + caseNo(focus.id) + '<br>sizni kutyapti';
    } else if (focus) {
      title = st.day + '-kun. Keyingi ish<br>' + esc(focus.opens) + ' da';
    } else {
      title = st.day + '-kun. Bugungi<br>ishlar yopildi';
    }

    // Kunlar
    var days = '';
    for (var d = 1; d <= st.days; d++) {
      var cls = d < st.day ? 'done' : (d === st.day ? 'now' : '');
      days += '<span class="' + cls + '">' + (d < st.day ? '✓' : d) + '</span>';
    }

    return '<div class="screen with-nav">' +
      '<div class="row" style="gap:10px">' +
      '<div class="avatar" style="width:40px;height:40px;background:#F3CDBF;font-size:15px">' + initial(me.name) + '</div>' +
      '<div class="grow small muted" style="font-size:14px">Salom, <b style="color:#18100A;font-weight:600">' + esc(me.name) + '</b></div>' +
      '<button class="row" data-go="friends" aria-label="Ishoralar" style="height:40px;padding:0 14px 0 8px;border-radius:999px;background:#fff;border:0;font-size:14px;font-weight:700;gap:6px;cursor:pointer">' +
      '<span class="ico yellow" style="width:28px;height:28px">' + I.bulb(16) + '</span>' + me.hints_left + ' ishora</button>' + adminDot() + '</div>' +
      '<h1 class="h-light" style="margin-top:4px">' + title + '</h1>' +
      '<div class="day-chips">' + days + '</div>' +
      heroCard(focus) +
      '<div class="grid2">' + sideCard(others[0]) + rankCard() + '</div>' +
      (others.length > 1 ? '<div class="grid2">' + others.slice(1).map(sideCard).join('') + '</div>' : '') +
      barsCard() +
      '</div>' + nav('home');
  }

  function heroCard(p) {
    var st = S.state;
    if (!p) {
      var nx = st.next;
      return '<div class="card lg black" style="gap:18px">' +
        '<div class="row"><span class="ico">' + I.folder + '</span><span class="grow small sub">' +
        (nx ? esc(nx.kind) + ' · ' + esc(nx.opens) : 'Turnir') + '</span>' +
        (nx ? '<span class="chip">' + nx.points + ' ball</span>' : '') + '</div>' +
        '<div style="font-size:26px;line-height:1.15">' + (nx ? 'Keyingi ish ' + esc(dayMonth(nx.opens_at)) + ' ' + esc(nx.opens) + ' da ochiladi' : "Jumboqlar tez orada e'lon qilinadi") + '</div>' +
        (nx ? '<div class="between"><span class="small sub">Ochilishiga</span><span style="font-size:22px;font-weight:300" data-countdown="' + esc(nx.opens_at) + '">' + left(nx.opens_at) + '</span></div>' : '') +
        '</div>';
    }
    if (p.state === 'upcoming') {
      return '<div class="card lg black" style="gap:18px">' +
        '<div class="row"><span class="ico">' + I.folder + '</span><span class="grow small sub">' + esc(p.kind) + ' · ' + esc(p.opens) + '</span>' +
        '<span class="chip">' + p.points + ' ball</span><span class="chip yellow">+' + st.bonus + ' · ' + st.top + ' joy</span></div>' +
        '<div style="font-size:26px;line-height:1.15">Ish №' + caseNo(p.id) + ' ' + esc(p.opens) + ' da ochiladi</div>' +
        '<div class="between"><span class="small sub">Ochilishiga qoldi</span>' +
        '<span style="font-size:30px;font-weight:300;letter-spacing:-1px" data-countdown="' + esc(p.opens_at) + '">' + left(p.opens_at) + '</span></div>' +
        '</div>';
    }
    return '<button class="card lg black tapable" style="gap:18px" data-open="' + p.id + '">' +
      '<div class="row" style="width:100%"><span class="ico">' + I.folder + '</span><span class="grow small sub">' + esc(p.kind) + ' · ' + esc(p.opens) + '</span>' +
      '<span class="chip">' + p.points + ' ball</span>' +
      (p.bonus_left > 0 ? '<span class="chip yellow">+' + st.bonus + ' · ' + p.bonus_left + ' joy</span>' : '') + '</div>' +
      '<div style="font-size:26px;line-height:1.15">' + esc(p.title) + '</div>' +
      '<div class="between" style="width:100%"><div class="row small sub">' +
      '<div class="stack"><span style="background:#F1DDB8"></span><span style="background:#D3E4C9"></span><span style="background:#DDD5EA"></span></div>' +
      (p.answers ? num(p.answers) + ' kishi javob berdi' : 'Birinchi bo\'lib yeching') + '</div>' +
      '<span class="round-btn">' + I.arrow + '</span></div></button>';
  }

  function sideCard(p) {
    var st = S.state, me = st.me;
    if (!p) {
      var solved = st.cases.filter(function (c) { return c === 'correct'; }).length;
      return '<div class="card mint"><div class="between"><span class="ico">' + I.folder + '</span><span class="chip">' + solved + '/' + st.total_puzzles + '</span></div>' +
        '<div><div style="font-size:17px;font-weight:500">' + st.total_puzzles + ' ish</div><div class="small sub">' + solved + ' tasi topildi</div></div></div>';
    }
    if (p.mine && p.mine.correct) {
      return '<div class="card mint"><div class="between"><span class="ico">' + I.check + '</span><span class="chip">+' + p.mine.points + '</span></div>' +
        '<div><div style="font-size:17px;font-weight:500">' + esc(p.kind) + '</div><div class="small sub">' + esc(p.opens) + ' · topildi</div></div></div>';
    }
    if (p.mine) {
      return '<div class="card white"><div class="between"><span class="ico" style="background:#F6EEE2">' + I.cross + '</span><span class="chip bg">0</span></div>' +
        '<div><div style="font-size:17px;font-weight:500">' + esc(p.kind) + '</div><div class="small sub">' + esc(p.opens) + ' · topilmadi</div></div></div>';
    }
    if (p.state === 'open') {
      return '<button class="card peach tapable" data-open="' + p.id + '"><div class="between" style="width:100%"><span class="ico">' + I.folder + '</span><span class="chip dark">Ochiq</span></div>' +
        '<div><div style="font-size:17px;font-weight:500">' + esc(p.kind) + '</div><div class="small sub">' + p.points + ' ball · yechish</div></div></button>';
    }
    if (p.state === 'upcoming') {
      return '<div class="card white"><div class="between"><span class="ico" style="background:#F6EEE2">' + I.clock + '</span><span class="chip bg">' + p.points + ' ball</span></div>' +
        '<div><div style="font-size:17px;font-weight:500">' + esc(p.kind) + '</div><div class="small sub">' + esc(p.opens) + ' da ochiladi</div></div></div>';
    }
    return '<div class="card white"><div class="between"><span class="ico" style="background:#F6EEE2">' + I.clock + '</span><span class="chip bg">—</span></div>' +
      '<div><div style="font-size:17px;font-weight:500">' + esc(p.kind) + '</div><div class="small sub">' + esc(p.opens) + ' · o\'tkazib yuborildi</div></div></div>';
  }

  function rankCard() {
    var st = S.state, me = st.me, inTop = me.winner;
    var title = me.blogger ? 'Blogger' : (inTop ? 'Top ' + st.top + ' dasiz' : 'Top ' + st.top + ' gacha');
    var sub = me.blogger ? 'reyting uchun o\'ynaysiz' : (inTop ? 'kitob chizig\'idasiz' : (me.points > 0 ? 'yana ' + me.gap + ' ball' : 'birinchi javobni bering'));
    return '<button class="card pink tapable" data-go="rating">' +
      '<div class="between" style="width:100%"><span class="num-light" style="font-size:30px;line-height:36px">' + (me.points > 0 ? me.rank : '—') + '</span><span class="chip">o\'rin</span></div>' +
      '<div><div style="font-size:17px;font-weight:500">' + title + '</div>' +
      '<div class="small sub">' + sub + '</div></div></button>';
  }

  function barsCard() {
    var st = S.state, me = st.me;
    var max = 1;
    st.bars.forEach(function (b) { max = Math.max(max, b.base + b.bonus); });
    var scale = 64 / Math.max(max, 20);
    var cols = st.bars.map(function (b) {
      if (!b.base && !b.bonus) return '<div><div class="empty"></div></div>';
      var h1 = Math.max(Math.round(b.base * scale), 4), h2 = Math.round(b.bonus * scale);
      return '<div>' + (h2 ? '<div class="b2" style="height:' + h2 + 'px"></div>' : '') +
        '<div class="b1' + (b.day === st.day ? ' today' : '') + (h2 ? '' : ' only') + '" style="height:' + h1 + 'px"></div></div>';
    }).join('');
    var chip = me.points === 0 ? 'Boshlaymiz' : (me.winner || (me.blogger && me.rank <= st.top) ? 'Ajoyib natija' : "Zo'r boshlanish");
    return '<div class="card white" style="gap:10px;padding:14px 16px">' +
      '<div class="row"><span class="grow small muted">Ballaringiz kunlar bo\'yicha</span>' +
      '<span style="font-size:22px;font-weight:500">' + me.points + '</span><span class="chip bg">' + chip + '</span></div>' +
      '<div class="bars" style="grid-template-columns:repeat(' + st.days + ',minmax(0,1fr))">' + cols + '</div></div>';
  }

  // ========================================================= 3 · JUMBOQ
  function screenPuzzle() {
    var st = S.state, p = S.puzzle;
    if (!p) return '<div class="loader"><span></span></div>';
    var answered = p.mine;

    var hintBlock = '';
    if (p.hint) {
      hintBlock = '<div class="card yellow" style="gap:8px"><div class="row"><span class="ico">' + I.bulb(18) + '</span>' +
        '<b style="font-weight:600">Ishora</b></div><div style="line-height:1.45;white-space:pre-line">' + esc(p.hint) + '</div></div>';
    } else if (p.has_hint && !answered && p.state === 'open') {
      var sub = p.hints_left > 0 ? p.hints_left + ' ta bor · topilsa ' + st.penalty + ' ball kam' : "Ishora yo'q · do'st chaqiring";
      hintBlock = '<button class="row tapable" data-act="hint" style="gap:12px;padding:8px 8px 8px 16px;border:0;border-radius:999px;background:#fff;text-align:left">' +
        '<span class="grow"><span style="display:block;font-size:15px;font-weight:600">Ishora olish</span><span class="small muted">' + sub + '</span></span>' +
        '<span class="ico yellow" style="width:44px;height:44px">' + I.bulb(20) + '</span></button>';
    }

    var bottom;
    if (answered) {
      bottom = '<div class="card ' + (answered.correct ? 'mint' : 'white') + '" style="flex-direction:row;align-items:center">' +
        '<span class="ico">' + (answered.correct ? I.check : I.cross) + '</span><span class="grow" style="font-weight:600">' +
        (answered.correct ? 'Topdingiz · +' + answered.points + ' ball' : 'Javobingiz qabul qilingan') + '</span></div>';
    } else if (p.state !== 'open') {
      bottom = '<div class="card white" style="flex-direction:row;align-items:center"><span class="ico" style="background:#F6EEE2">' + I.clock + '</span><span class="grow" style="font-weight:600">Bu jumboq yopilgan</span></div>';
    } else {
      bottom = '<label for="javob" class="label" style="padding-left:4px">Javobingiz · faqat bitta urinish</label>' +
        '<div class="answer-box"><input id="javob" maxlength="200" autocomplete="off" placeholder="Bir-ikki so\'z">' +
        '<button class="send" data-act="send" aria-label="Javobni yuborish">' + I.arrow + '</button></div>';
    }

    return '<div class="screen">' +
      '<div class="row"><button class="round-btn" data-go="home" aria-label="Orqaga">' + I.back + '</button><span class="grow"></span>' +
      (p.state === 'open' ? '<span class="chip xl" style="font-weight:600"><span data-countdown="' + esc(p.closes_at) + '">' + left(p.closes_at) + '</span>&nbsp;qoldi</span>' : '') +
      (p.bonus_left > 0 && p.state === 'open' && !answered ? '<span class="chip xl yellow">+' + st.bonus + ' · ' + p.bonus_left + ' joy</span>' : '') + '</div>' +
      '<article class="card lg peach">' +
      '<div class="row"><span class="ico">' + I.folder + '</span><span class="grow small sub">Ish №' + caseNo(p.id) + ' · ' + esc(p.kind) + '</span><span class="chip dark">' + p.points + ' ball</span></div>' +
      '<h1 class="h-light" style="font-size:32px;letter-spacing:-0.8px;line-height:1.08">' + esc(p.title) + '</h1>' +
      (p.image ? '<img class="puzzle-img" src="' + esc(p.image) + '" alt="Dalil rasmi">' : '') +
      '<p class="body-text" style="color:#2A2418">' + esc(p.body) + '</p></article>' +
      hintBlock + '<div class="grow"></div>' + bottom + '</div>';
  }

  // ========================================================= 4 · NATIJA
  function screenResult() {
    var st = S.state, r = S.result.result, pz = S.result.puzzle, me = S.result.me;
    var up = r.rank_before - r.rank_after;
    var ok = r.correct;
    var closesNote = pz.kind === 'Tezkor jumboq' ? "To'g'ri javob 15:30 dagi postda" : "To'g'ri javob ertangi 10:00 postida";

    var chips = ok
      ? '<span class="chip lg" style="font-weight:600">+' + r.base + ' jumboq</span>' +
        (r.bonus ? '<span class="chip lg yellow">+' + r.bonus + ' tezlik</span>' : '') +
        (r.hint_used ? '<span class="chip lg soft" style="font-weight:600">ishora −' + r.penalty + '</span>' : '<span class="chip lg soft" style="font-weight:600">ishorasiz</span>')
      : '<span class="chip lg soft" style="font-weight:600">' + closesNote + '</span>';

    return '<div class="screen" style="gap:10px">' +
      '<section class="card xl ring-deco pop ' + (ok ? 'mint' : 'pink') + '" style="gap:6px">' +
      '<div class="row"><span class="ico">' + (ok ? I.check : I.cross) + '</span><span class="small" style="font-weight:600">Ish №' + caseNo(pz.id) + ' · ' +
      (ok ? 'topildi · ' + r.correct_no + '-bo\'lib' : 'topilmadi') + '</span></div>' +
      '<h1 class="h-light" style="margin-top:26px;font-size:34px;letter-spacing:-0.8px">' + (ok ? 'Isomdek<br>fikrladingiz' : 'Bu safar<br>topilmadi') + '</h1>' +
      '<div style="font-size:112px;line-height:1;font-weight:300;letter-spacing:-5px">' + (ok ? '+' + r.points : '0') + '</div>' +
      '<div class="row" style="gap:6px;margin-top:6px;flex-wrap:wrap">' + chips + '</div></section>' +
      '<div class="grid2">' +
      '<div class="card white" style="gap:6px"><div class="small muted">O\'rningiz</div>' +
      '<div class="row" style="align-items:baseline;gap:6px">' + (up > 0 ? '<span style="font-size:16px;color:#8A8A8A;text-decoration:line-through">' + r.rank_before + '</span>' : '') +
      '<span class="num-light" style="font-size:36px">' + r.rank_after + '</span></div>' +
      (up > 0 ? '<span class="chip mint" style="align-self:flex-start">' + up + ' pog\'ona yuqori</span>' : '<span class="chip bg" style="align-self:flex-start">' + me.points + ' ball</span>') + '</div>' +
      (me.blogger ? '<div class="card pink" style="gap:6px"><div class="small sub">Bloggerlar reytingi</div>' +
        '<div class="num-light" style="font-size:36px">' + me.points + ' <span style="font-size:16px;letter-spacing:0">ball</span></div>' +
        '<div class="tiny sub">Bloggerlar kitob uchun bellashmaydi</div></div>' :
      '<div class="card pink" style="gap:6px"><div class="small sub">' + (me.gap ? 'Kitobgacha' : 'Top ' + st.top) + '</div>' +
      '<div class="num-light" style="font-size:36px">' + (me.gap ? me.gap + ' <span style="font-size:16px;letter-spacing:0">ball</span>' : 'ichida') + '</div>' +
      '<div class="progress" style="margin-top:4px"><div style="width:' + (me.gap ? Math.min(98, Math.round(100 * me.points / Math.max(me.points + me.gap, 1))) : 100) + '%"></div></div></div>') +
      '</div>' +
      '<div class="grow"></div>' +
      '<div class="small muted center" style="font-size:14px;padding:0 20px">Javobni aytmang — havola yuboring. Do\'stingiz kirsa, sizga ishora.</div>' +
      '<button class="pill-btn tall" data-go="friends">Do\'stni sinab ko\'rish<span class="arrow">' + I.arrow + '</span></button>' +
      '<button class="soft-btn" data-go="home">Bosh sahifa</button></div>';
  }

  // ======================================================== 5 · REYTING
  function screenRating() {
    var st = S.state, data = S.rating;
    var tabs = [['all', 'Umumiy'], ['today', 'Bugun'], ['bloggers', 'Bloggerlar']].map(function (t) {
      return '<button class="tab' + (S.ratingTab === t[0] ? ' on' : '') + '" data-tab="' + t[0] + '">' + t[1] + '</button>';
    }).join('');

    var body;
    if (!data) {
      body = '<div class="loader" style="min-height:240px"><span></span></div>';
    } else if (!data.items.length) {
      body = '<div class="card white center" style="padding:28px 16px"><div style="font-size:17px;font-weight:500">Hali ball yo\'q</div>' +
        '<div class="small muted">Birinchi to\'g\'ri javob — birinchi o\'rin.</div></div>';
    } else {
      var topStyles = [['#18100A', '#fff', 'yellow'], ['#F1DDB8', '#18100A', ''], ['#DDD5EA', '#18100A', '']];
      var top3 = data.items.slice(0, 3).map(function (it, i) {
        var s = topStyles[i];
        return '<div class="card" style="padding:12px;border-radius:22px;background:' + s[0] + ';color:' + s[1] + '">' +
          '<div class="between"><span class="ico" style="width:34px;height:34px;font-weight:700">' + initial(it.name) + '</span>' +
          '<span class="chip ' + s[2] + '" style="padding:4px 9px">' + it.place + '</span></div>' +
          '<div style="min-width:0"><div style="font-size:14px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + (it.blogger ? '🎥 ' : '') + esc(it.name) + '</div>' +
          '<div class="num-light" style="font-size:24px;letter-spacing:-0.6px">' + it.points + '</div></div></div>';
      }).join('');
      var lineAt = data.tab === 'bloggers' ? 0 : data.line;
      var bookLine = '<div class="book-line"><i></i>Kitob chizig\'i<i></i></div>';
      var rest = data.items.slice(3).map(function (it, i) {
        return (lineAt && it.place === lineAt + 1 && lineAt >= 3 ? bookLine : '') + '<div class="lrow"' + (it.me ? ' style="background:#FFF0C2;margin:0 -16px;padding:10px 16px"' : '') + '>' +
          '<span style="width:24px;font-size:14px;color:#6B6B6B">' + it.place + '</span>' +
          '<span class="avatar" style="background:' + pastel(i + 1) + '">' + initial(it.name) + '</span>' +
          '<span class="grow" style="font-size:15px;font-weight:500;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(it.name) + '</span>' + (it.blogger ? '<span class="chip lilac" title="Blogger — kitob yutmaydi">🎥 blogger</span>' : '') +
          '<span style="font-size:16px;font-weight:600">' + it.points + '</span></div>';
      }).join('');
      var line = lineAt && data.items.length <= lineAt ? bookLine : '';
      body = '<div class="grid3">' + top3 + '</div>' +
        (rest || line ? '<div class="card list white">' + rest + line + '</div>' : '');
    }

    var me = data ? data.me : null;
    var mine = me ? '<div class="row" style="gap:12px;padding:10px 10px 10px 16px;border-radius:999px;background:#FFC807">' +
      '<span style="font-size:14px;font-weight:700">' + (me.points > 0 ? me.place : '—') + '</span>' +
      '<span class="grow" style="font-size:14px"><b style="font-weight:600">Siz</b> · ' +
      (me.blogger ? 'blogger · kitob o\'ynalmaydi' : me.winner ? 'kitob chizig\'idasiz' : (me.points > 0 ? 'chiziqqacha ' + me.gap + ' ball' : 'hali ball yo\'q')) + '</span>' +
      '<span class="chip dark" style="height:36px;padding:0 14px;font-size:15px;font-weight:600">' + me.points + '</span></div>' : '';

    return '<div class="screen with-nav">' +
      '<h1 class="h-light">Eng aqlli ' + st.top + '</h1>' +
      '<div class="row" style="gap:6px">' + tabs + '</div>' + body + mine +
      (S.ratingTab === 'all' ? '<div class="tiny muted center">Ball teng bo\'lsa — tezroq javob bergan yuqorida. 🎥 Bloggerlar kitob yutmaydi — ularning o\'rni keyingi o\'yinchiga o\'tadi.</div>' : '') +
      (S.ratingTab === 'bloggers' ? '<div class="tiny muted center">Bloggerlar faqat o\'zaro bellashadi, kitob yutmaydi.</div>' : '') +
      '</div>' + nav('rating');
  }

  // ======================================================= 6 · DO'STLAR
  function screenFriends() {
    var f = S.friends, st = S.state;
    if (!f) return '<div class="screen with-nav"><div class="loader"><span></span></div></div>' + nav('friends');
    var list = f.items.length ? f.items.map(function (it, i) {
      return '<div class="lrow" style="padding:9px 0;border-bottom:0"><span class="avatar" style="width:32px;height:32px;font-size:13px;background:' +
        (it.confirmed ? pastel(i) : '#EDE3D3') + '">' + initial(it.name) + '</span>' +
        '<span class="grow" style="font-size:15px;font-weight:500;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(it.name) + '</span>' +
        '<span class="chip ' + (it.confirmed ? 'mint' : 'yellow') + '">' + (it.confirmed ? '+1 ishora' : 'obuna kutilmoqda') + '</span></div>';
    }).join('') : '<div class="small muted" style="padding:14px 0">Hali hech kim yo\'q. Birinchi do\'stingizni chaqiring!</div>';

    return '<div class="screen with-nav">' +
      '<h1 class="h-light">Do\'st chaqiring —<br>ishora oling</h1>' +
      '<div class="grid2">' +
      '<div class="card yellow" style="justify-content:space-between;gap:10px"><span class="ico">' + I.bulb(18) + '</span>' +
      '<div><div class="num-light" style="font-size:56px;letter-spacing:-2px">' + f.left + '</div><div style="font-size:14px;font-weight:600">ishora tayyor</div></div></div>' +
      '<div style="display:flex;flex-direction:column;gap:10px">' +
      statRow('Taklif qildingiz', f.invited, 'white') + statRow("Obuna bo'ldi", f.confirmed, 'mint') + statRow('Ishlatildi', f.used, 'white') +
      '</div></div>' +
      '<div class="card lilac" style="gap:12px"><div class="small sub">Shaxsiy havolangiz</div>' +
      '<div class="row"><span class="link-field">' + esc(f.link.replace('https://', '')) + '</span>' +
      '<button class="round-btn" data-act="copy" aria-label="Havolani nusxalash">' + I.copy + '</button></div>' +
      '<button class="pill-btn" data-act="share">Telegramda ulashish<span class="arrow">' + I.arrow + '</span></button></div>' +
      '<div class="card list white">' + list + '</div>' +
      '<div class="tiny muted center">Do\'stingiz havola orqali botga kirib, kanalga obuna bo\'lsa — sizga 1 ishora. Ishora bilan topilgan javob ' + st.penalty + ' ball kam.</div>' +
      '</div>' + nav('friends');
  }

  function statRow(label, value, color) {
    return '<div class="' + color + '" style="padding:12px 14px;border-radius:20px;display:flex;justify-content:space-between;align-items:center">' +
      '<span class="small sub" style="color:' + (color === 'mint' ? '#2E4A3C' : '#5E5E5E') + '">' + label + '</span><b style="font-size:18px;font-weight:600">' + value + '</b></div>';
  }

  // ======================================================= 7 · QOIDALAR
  function screenRules() {
    var st = S.state;
    var tile = function (cls, n, title, sub) {
      return '<div class="card ' + cls + '" style="gap:0"><div class="num-light" style="font-size:52px;letter-spacing:-2px">' + n + '</div>' +
        '<div style="margin-top:10px;font-size:15px;font-weight:600">' + title + '</div><div class="small sub">' + sub + '</div></div>';
    };
    var day = [['10:00', 'Reyting', '#DDD5EA', ''], ['13:00', 'Tezkor jumboq', '#F1DDB8', ''], ['15:30', 'Javob posti', '#D3E4C9', ''],
      ['20:30', 'Asosiy jumboq', '#18100A', '#fff'], ['20:30', 'Blogger videosi', '#F3CDBF', ''], ['22:00', 'Eslatma', '#F6EEE2', '']].map(function (d) {
      return '<div style="padding:10px;border-radius:16px;background:' + d[2] + ';color:' + (d[3] || '#18100A') + '"><div style="font-size:15px;font-weight:600">' + d[0] + '</div><div class="tiny" style="font-weight:500">' + d[1] + '</div></div>';
    }).join('');
    return '<div class="screen with-nav">' +
      '<h1 class="h-light">Qoidalar oddiy</h1>' +
      '<div class="grid2">' +
      tile('peach', 5, 'Tezkor jumboq', 'har kuni 13:00') +
      tile('black', 10, 'Asosiy jumboq', 'har kuni 20:30') +
      tile('mint', '+' + st.bonus, "Tez bo'lsangiz", 'birinchi ' + st.top + ' kishi') +
      tile('pink', '−' + st.penalty, 'Ishora olsangiz', 'topsangiz ham') + '</div>' +
      '<div class="row" style="flex-wrap:wrap;gap:6px">' +
      ['Bitta urinish', 'Javob faqat botga', "Teng ball — tezrog'i yutadi"].map(function (t) {
        return '<span class="chip" style="font-size:13px;font-weight:600;padding:9px 14px">' + t + '</span>';
      }).join('') +
      '<span class="chip lilac" style="font-size:13px;font-weight:600;padding:9px 14px">' + st.days + '-kun: 2 ta super jumboq, 20 balldan</span></div>' +
      '<div class="card white" style="gap:10px"><div class="between"><span style="font-size:15px;font-weight:600">Bir kun</span><span class="chip bg">har kuni</span></div>' +
      '<div class="grid3" style="gap:6px">' + day + '</div></div>' +
      '<div class="tiny muted center">Kommentdagi javobga ball berilmaydi. ' + st.days + '-kuni yarim tunda turnir yopiladi.</div>' +
      (st.support ? '<button class="card white support" data-act="support"><span class="sup-ico">' + I.chat + '</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-size:16px;font-weight:600">Qo\'llab-quvvatlash</span>' +
        '<span class="small sub">Savollaringiz bo\'lsa yozing</span></span><span class="muted" style="display:flex">' + I.chev + '</span></button>' : '') +
      '<button class="dev-sign" data-act="dev"><span>Developed by</span><b>Alisher Anvarov</b><svg width="9" height="9" viewBox="0 0 10 10" aria-hidden="true"><path d="M2.5 7.5l5-5M3.5 2.5h4v4" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg></button>' +
      '</div>' + nav('rules');
  }

  // ========================================================== 8 · FINAL
  function screenFinal() {
    var st = S.state, me = st.me, win = me.winner;
    var solved = st.cases.filter(function (c) { return c === 'correct'; }).length;
    var head = win
      ? '<section class="card xl ring-deco yellow" style="gap:14px">' +
        '<div class="row"><span class="chip dark">Turnir yopildi</span><span class="chip">Top ' + st.top + '</span><span class="grow"></span>' + adminDot() + '</div>' +
        '<div class="row" style="gap:14px;align-items:flex-end"><div class="grow"><h1 class="h-light" style="font-size:40px;letter-spacing:-1.2px;line-height:1.02">Kitob<br>sizniki!</h1>' +
        '<div style="margin-top:10px;font-size:14px;font-weight:500">' + me.rank + '-o\'rin · ' + me.points + ' ball</div></div>' +
        '<div class="book"><img src="/static/cover.jpg" alt="«Tanasiz aql» muqovasi"></div></div></section>'
      : '<section class="card xl ring-deco lilac" style="gap:14px">' +
        '<div class="row"><span class="chip dark">Turnir yopildi</span><span class="grow"></span>' + adminDot() + '</div>' +
        '<h1 class="h-light" style="font-size:40px;letter-spacing:-1.2px;line-height:1.02">Rahmat,<br>' + esc(me.name) + '!</h1>' +
        '<div style="font-size:14px;font-weight:500">' + (me.points > 0 ? me.rank + '-o\'rin · ' + me.points + ' ball' : 'Keyingi turnirda kutamiz') + '</div></section>';
    var delivery = '';
    if (win) {
      delivery = '<div class="card white" style="gap:12px"><div class="row" style="gap:10px"><span class="ico peach" style="background:#F1DDB8">' + I.truck + '</span>' +
        '<span style="font-size:14px;line-height:1.35">' + (me.address ? 'Manzilingiz qabul qilindi. Kitob chiqqan kuni kuryer olib keladi.' : 'Kitob chiqqan kuni kuryer olib keladi. Manzilingizni yuboring.') + '</span></div>' +
        (me.address ? '<button class="soft-btn" style="background:#F6EEE2" data-act="address">Manzilni o\'zgartirish</button>'
          : '<button class="pill-btn" data-act="address">Manzilni yuborish<span class="arrow">' + I.arrow + '</span></button>') + '</div>';
    }
    var chat = '';
    if (win) {
      if (S.wc === undefined) { S.wc = null; api('/api/wchat').then(function (r) { S.wc = r.ok ? r.items : []; if (S.screen === 'home') render(); }); }
      var last = (S.wc || []).slice(-4).map(function (m) {
        return '<div style="display:flex;justify-content:' + (m.mine ? 'flex-end' : 'flex-start') + '"><div class="small" style="max-width:85%;padding:8px 12px;border-radius:16px;white-space:pre-wrap;line-height:1.35;' +
          (m.mine ? 'background:#18100A;color:#fff;border-bottom-right-radius:5px' : 'background:#F6EEE2;border-bottom-left-radius:5px') + '">' + esc(m.text) + '</div></div>';
      }).join('');
      chat = '<div class="card white" style="gap:10px"><div class="row" style="gap:10px"><span class="ico lilac">💬</span>' +
        '<span class="grow" style="font-size:14px;line-height:1.35">' + (last ? 'Admin bilan yozishma' : 'Savolingiz bormi? Adminga yozing — javob shu yerga va botga keladi.') + '</span></div>' +
        (last ? '<div style="display:flex;flex-direction:column;gap:6px">' + last + '</div>' : '') +
        '<button class="soft-btn" style="background:#F6EEE2" data-act="wchat">Adminga yozish</button></div>';
    }
    return '<div class="screen with-nav" style="gap:10px">' + head +
      '<div class="grid3">' +
      '<div class="card white" style="gap:0;padding:12px;border-radius:20px"><div class="num-light" style="font-size:26px">' + solved + '</div><div class="tiny muted">ish topildi</div></div>' +
      '<div class="card mint" style="gap:0;padding:12px;border-radius:20px"><div class="num-light" style="font-size:26px">' + me.points + '</div><div class="tiny sub">jami ball</div></div>' +
      '<div class="card lilac" style="gap:0;padding:12px;border-radius:20px"><div class="num-light" style="font-size:26px">' + me.hints_earned + '</div><div class="tiny sub">do\'st keldi</div></div></div>' +
      delivery + chat + '<div class="grow"></div>' +
      '<div class="card pink" style="flex-direction:row;align-items:center;gap:12px"><span class="ico">' + I.cal + '</span>' +
      '<span class="grow"><span style="display:block;font-size:15px;font-weight:600">Jumboqlar davom etadi</span><span class="small sub">Har shanba yangi ish · har oy mini-turnir</span></span></div>' +
      '</div>' + nav('home');
  }

  // ------------------------------------------------------------------ oyna
  function sheet(title, field, placeholder, value, onSave, max) {
    var bg = document.createElement('div');
    bg.className = 'sheet-bg';
    bg.innerHTML = '<div class="sheet pop"><div style="font-size:22px;font-weight:500">' + esc(title) + '</div>' +
      (field === 'textarea'
        ? '<textarea rows="3" maxlength="' + (max || 300) + '" placeholder="' + esc(placeholder) + '">' + esc(value) + '</textarea>'
        : '<input maxlength="32" placeholder="' + esc(placeholder) + '" value="' + esc(value) + '">') +
      '<button class="pill-btn" data-save>Saqlash<span class="arrow">' + I.check + '</span></button>' +
      '<button class="soft-btn" data-cancel>Bekor qilish</button></div>';
    document.body.appendChild(bg);
    var input = bg.querySelector('input,textarea');
    input.focus();
    bg.addEventListener('click', function (e) {
      if (e.target === bg || e.target.closest('[data-cancel]')) bg.remove();
      if (e.target.closest('[data-save]')) {
        onSave(input.value.trim(), function () { bg.remove(); });
      }
    });
  }

  // --------------------------------------------------------------- amallar
  function openPuzzle(id) {
    S.puzzle = null;
    S.screen = 'puzzle';
    render();
    api('/api/puzzle/' + id).then(function (r) {
      if (!r.ok) { toast(r.message); go('home'); return; }
      S.puzzle = r.puzzle;
      render();
    });
  }

  function sendAnswer() {
    var input = document.getElementById('javob');
    var value = input ? input.value.trim() : '';
    if (!value) { toast('Javobni yozing'); return; }
    confirmBox('Javobingiz: «' + value + '»\nFaqat bitta urinish. Yuborilsinmi?').then(function (yes) {
      if (!yes || S.busy) return;
      S.busy = true;
      api('/api/answer', { puzzle_id: S.puzzle.id, answer: value }).then(function (r) {
        S.busy = false;
        if (!r.ok) { toast(r.message); return; }
        haptic(r.result.correct ? 'success' : 'error');
        S.result = r;
        loadState().then(function () { go('result'); });
      });
    });
  }

  function openHint() {
    var p = S.puzzle;
    if (p.hints_left <= 0) { go('friends'); loadFriends(); return; }
    confirmBox('Ishora ochilsinmi? Javob topilsa ' + S.state.penalty + ' ball kam yoziladi.').then(function (yes) {
      if (!yes) return;
      api('/api/hint', { puzzle_id: p.id }).then(function (r) {
        if (!r.ok) { toast(r.message); return; }
        p.hint = r.hint;
        p.hints_left = r.hints_left;
        S.state.me.hints_left = r.hints_left;
        render();
      });
    });
  }

  function requestPhone() {
    if (!tg || !tg.requestContact || !tg.isVersionAtLeast('6.9')) {
      toast("Telegram'ni yangilang yoki botga raqamingizni yuboring.");
      return;
    }
    tg.requestContact(function (sent) {
      if (!sent) { toast('Raqam ulashilmadi'); return; }
      var tries = 0;
      (function poll() {
        loadState().then(function (st) {
          if (st && st.me.phone) { haptic('success'); render(); return; }
          if (++tries < 10) setTimeout(poll, 1200);
          else toast("Raqam hali kelmadi. Bir ozdan so'ng qayta oching.");
        });
      })();
    });
  }

  function loadRating() {
    S.rating = null;
    render();
    api('/api/leaderboard?tab=' + S.ratingTab).then(function (r) {
      if (r.ok) { S.rating = r; render(); } else toast(r.message);
    });
  }

  function loadFriends() {
    api('/api/friends').then(function (r) {
      if (r.ok) { S.friends = r; render(); } else toast(r.message);
    });
  }

  app.addEventListener('click', function (e) {
    var el = e.target.closest('[data-go],[data-open],[data-act],[data-tab]');
    if (!el) return;
    if (el.dataset.go) {
      var to = el.dataset.go;
      if (to === 'rating') { S.screen = 'rating'; tap(); loadRating(); return; }
      if (to === 'friends') { S.screen = 'friends'; tap(); render(); loadFriends(); return; }
      if (to === 'home') { loadState().then(function () { go('home'); }); return; }
      if (to.indexOf('adm') === 0 && window.AqlAdmin) { tap(); window.AqlAdmin.open(to); return; }
      go(to);
      return;
    }
    if (el.dataset.open) { openPuzzle(el.dataset.open); return; }
    if (el.dataset.tab) { S.ratingTab = el.dataset.tab; tap(); loadRating(); return; }
    switch (el.dataset.act) {
      case 'send': sendAnswer(); break;
      case 'hint': openHint(); break;
      case 'phone': requestPhone(); break;
      case 'share': share(); break;
      case 'open-channel': openLink(S.state.me.missing[0].url); break;
      case 'dev': openLink('https://t.me/alisheranvar'); break;
      case 'support': if (S.state.support) openLink('https://t.me/' + encodeURIComponent(S.state.support)); break;
      case 'check-sub':
        api('/api/check-sub', {}).then(function (r) {
          if (!r.ok) { toast(r.message); return; }
          if (r.missing.length) { haptic('error'); toast("Hali obuna bo'lmadingiz"); }
          loadState().then(render);
        });
        break;
      case 'copy':
        var link = S.friends ? S.friends.link : S.state.me.ref_link;
        (navigator.clipboard ? navigator.clipboard.writeText(link) : Promise.reject()).then(
          function () { toast('Havola nusxalandi'); }, function () { toast(link); });
        break;
      case 'edit-name':
        sheet('Ismingiz', 'input', 'Reytingda ko\'rinadigan ism', S.state.me.name, function (v, close) {
          api('/api/name', { name: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            S.state.me.name = r.name; close(); render();
          });
        });
        break;
      case 'wchat':
        sheet('Adminga xabar', 'textarea', 'Savolingiz yoki xabaringiz', '', function (v, close) {
          api('/api/wchat', { text: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            S.wc = r.items; close(); haptic('success'); toast('Xabar yuborildi'); render();
          });
        }, 1000);
        break;
      case 'address':
        sheet('Yetkazish manzili', 'textarea', S.state.me.phone ? 'Shahar, ko\'cha, uy, mo\'ljal' : 'Shahar, ko\'cha, uy, mo\'ljal va telefon raqamingiz', '', function (v, close) {
          api('/api/address', { address: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            S.state.me.address = true; close(); haptic('success'); toast('Manzil yuborildi'); render();
          });
        });
        break;
    }
  });

  app.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && e.target.id === 'javob') sendAnswer();
  });

  // ---------------------------------------------------------------- chizish
  function render() {
    if (!S.state) return;
    var st = S.state;
    var html;
    if (isAdminScreen()) html = window.AqlAdmin.render();
    else if (!st.me.registered) html = screenJoin();
    else if (S.screen === 'puzzle') html = screenPuzzle();
    else if (S.screen === 'result' && S.result) html = screenResult();
    else if (S.screen === 'rating') html = screenRating();
    else if (S.screen === 'friends') html = screenFriends();
    else if (S.screen === 'rules') html = screenRules();
    else html = screenHome();
    app.innerHTML = html;

    if (tg && tg.BackButton) {
      var inner = isAdminScreen() ? window.AqlAdmin.inner() : st.me.registered && (S.screen === 'puzzle' || S.screen === 'result');
      if (inner) tg.BackButton.show(); else tg.BackButton.hide();
    }
  }

  function isAdminScreen() {
    return S.screen.indexOf('adm') === 0 && S.state.me.is_admin && !!window.AqlAdmin;
  }

  // Taymerlar: har soniyada; vaqt tugasa holat qayta yuklanadi
  setInterval(function () {
    var els = document.querySelectorAll('[data-countdown]');
    var expired = false;
    els.forEach(function (el) {
      var target = new Date(el.dataset.countdown).getTime();
      el.textContent = left(el.dataset.countdown);
      if (target - now() <= 0) expired = true;
    });
    if (expired && !S.busy && S.screen === 'home') {
      S.busy = true;
      setTimeout(function () { loadState().then(function () { S.busy = false; render(); }); }, 1500);
    }
  }, 1000);

  // ------------------------------------------------------------------ start
  if (!tg || !tg.initData) {
    fatal("Mini App'ni Telegram ichidan oching.");
    return;
  }
  tg.ready();
  tg.expand();
  try { tg.setHeaderColor('#F6EEE2'); tg.setBackgroundColor('#F6EEE2'); } catch (e) { /* eski versiya */ }
  if (tg.BackButton) tg.BackButton.onClick(function () {
    if (isAdminScreen()) { window.AqlAdmin.back(); return; }
    loadState().then(function () { go('home'); });
  });

  // Admin panel (admin.js) shu yordamchilardan foydalanadi
  window.AQL = {
    S: S, I: I, tg: tg, app: app, api: api, esc: esc, num: num, toast: toast, confirmBox: confirmBox,
    haptic: haptic, tap: tap, left: left, now: now, MONTHS: MONTHS, render: render, loadState: loadState,
    go: function (screen) { loadState().then(function () { go(screen); }); }
  };

  loadState().then(function (st) {
    if (!st) return;
    // Botdagi /admin tugmasi Mini App'ni #admin bilan ochadi
    if (location.hash === '#admin' && st.me.is_admin && window.AqlAdmin) { window.AqlAdmin.open('adm-home'); return; }
    render();
  });
})();
