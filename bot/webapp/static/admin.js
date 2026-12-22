/* Aql chempionati — Mini App ichidagi admin panel.
   Ekranlar: Boshqaruv · Jumboqlar (+ forma, statistika) · E'lon · Sozlamalar. */
(function () {
  'use strict';

  var Q = window.AQL;
  if (!Q) return;
  var S = Q.S, I = Q.I, esc = Q.esc, num = Q.num, api = Q.api, toast = Q.toast;

  var SLOTS = {
    quick: { title: 'Tezkor', kind: 'Tezkor jumboq', points: 5, opens: '13:00', closes: '15:30', next: false },
    main: { title: 'Asosiy', kind: 'Asosiy jumboq', points: 10, opens: '20:30', closes: '10:00', next: true },
    super: { title: 'Super', kind: 'Super jumboq', points: 20, opens: '20:30', closes: '23:59', next: false }
  };

  var A = {
    ov: null,        // /api/admin/overview
    list: null,      // /api/admin/puzzles
    form: null,      // tahrirlanayotgan jumboq
    stat: null,      // /api/admin/puzzle/{id}
    aud: null,       // auditoriyalar
    msg: { segment: 'idle', text: '', play: true, image: '' },
    job: null,       // e'lon jarayoni
    set: null,       // sozlamalar
    jobTimer: null
  };

  // ---------------------------------------------------------------- ikonlar
  var J = {
    game: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="6" width="20" height="12" rx="6"></rect><path d="M7 10v4M5 12h4M15.5 11h.01M18 13h.01"></path></svg>',
    grid: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="2"></rect><rect x="14" y="3" width="7" height="7" rx="2"></rect><rect x="3" y="14" width="7" height="7" rx="2"></rect><rect x="14" y="14" width="7" height="7" rx="2"></rect></svg>',
    mega: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 11v2a1 1 0 0 0 1 1h3l8 5V5L7 10H4a1 1 0 0 0-1 1zM19 9a4 4 0 0 1 0 6"></path></svg>',
    gear: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"></path></svg>',
    plus: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"></path></svg>',
    minus: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M5 12h14"></path></svg>',
    pen: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16zM14 6l4 4"></path></svg>',
    image: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="3"></rect><circle cx="9" cy="10" r="2"></circle><path d="m21 16-5-5-9 9"></path></svg>',
    file: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M12 18v-6M9 15l3 3 3-3"></path></svg>',
    trophy: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 21h8M9 17h6"></path></svg>',
    trash: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"></path></svg>',
    eye: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"></path><circle cx="12" cy="12" r="3"></circle></svg>'
  };

  // ------------------------------------------------------------- yordamchi
  function auth() { return { 'Authorization': 'tma ' + (Q.tg ? Q.tg.initData : '') }; }

  function raw(path, body, type) {
    var headers = auth();
    if (type) headers['Content-Type'] = type;
    return fetch(path, { method: 'POST', headers: headers, body: body }).then(function (r) {
      return r.json().catch(function () { return { ok: false, message: 'Server javob bermadi.' }; });
    }).catch(function () { return { ok: false, message: "Internet bilan aloqa yo'q." }; });
  }

  function pickFile(accept, cb) {
    var input = document.createElement('input');
    input.type = 'file';
    input.accept = accept;
    input.onchange = function () { if (input.files[0]) cb(input.files[0]); };
    input.click();
  }

  function uploadImage(cb) {
    pickFile('image/jpeg,image/png,image/webp', function (f) {
      if (f.size > 5 * 1024 * 1024) { toast('Rasm 5 MB dan katta.'); return; }
      var fd = new FormData();
      fd.append('file', f, f.name);
      toast('Rasm yuklanmoqda…');
      raw('/api/admin/upload', fd).then(function (r) {
        if (!r.ok) { toast(r.message); return; }
        cb(r.url);
      });
    });
  }

  function dateOf(day) {
    var start = (A.list && A.list.start) || (A.ov && A.ov.start);
    if (!start) return '';
    var d = new Date(start + 'T00:00:00');
    d.setDate(d.getDate() + day - 1);
    return d.getDate() + ' ' + Q.MONTHS[d.getMonth()];
  }

  function rangeOf(start, days) {
    if (!start) return 'Sana belgilanmagan';
    var a = new Date(start + 'T00:00:00');
    var b = new Date(a.getTime() + (days - 1) * 864e5);
    var M = Q.MONTHS;
    if (a.getMonth() === b.getMonth()) return a.getDate() + '–' + b.getDate() + ' ' + M[a.getMonth()];
    return a.getDate() + ' ' + M[a.getMonth()] + ' – ' + b.getDate() + ' ' + M[b.getMonth()];
  }

  function hms(iso) {
    var d = new Date(iso);
    function p(x) { return (x < 10 ? '0' : '') + x; }
    return p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
  }

  function pct(a, b) { return b ? Math.round(a * 100 / b) : 0; }

  function show(screen) {
    S.screen = screen;
    Q.render();
    window.scrollTo(0, 0);
  }

  function rerender() {
    var y = window.scrollY;
    Q.render();
    window.scrollTo(0, y);
  }

  function loading() { return '<div class="loader" style="min-height:50vh"><span></span></div>'; }

  // ------------------------------------------------------------ umumiy qism
  function top() {
    return '<div class="between">' +
      '<button class="row" data-a="exit" style="height:40px;padding:0 14px 0 10px;border-radius:999px;background:#fff;border:0;font-size:14px;font-weight:600;gap:6px;cursor:pointer">' +
      J.game + "O'yinga</button>" +
      '<span class="brand" style="font-size:12px;color:var(--muted)">Admin panel</span>' +
      '<span class="ico yellow lg" style="font-weight:700;font-size:15px">A</span></div>';
  }

  function nav(active) {
    var items = [['adm-home', J.grid, 'Boshqaruv'], ['adm-puzzles', I.folder, 'Jumboqlar'],
      ['adm-send', J.mega, "E'lon"], ['adm-settings', J.gear, 'Sozlamalar']];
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

  function stateChip(p) {
    if (p.state === 'closed') return '<span class="chip mint">Yopildi</span>';
    if (p.state === 'open') return '<span class="chip yellow">● <span data-countdown="' + esc(p.closes_at) + '" style="margin-left:4px">' + Q.left(p.closes_at) + '</span></span>';
    return '<span class="chip bg">Kutilmoqda</span>';
  }

  function stepper(key, value) {
    return '<div class="row" style="gap:6px">' +
      '<button class="round-btn" style="width:36px;height:36px;background:var(--bg)" data-a="step" data-k="' + key + '" data-d="-1" aria-label="Kamaytirish">' + J.minus + '</button>' +
      '<span class="num-light" style="min-width:34px;text-align:center;font-size:22px">' + esc(value) + '</span>' +
      '<button class="round-btn" style="width:36px;height:36px;background:var(--bg)" data-a="step" data-k="' + key + '" data-d="1" aria-label="Oshirish">' + J.plus + '</button></div>';
  }

  function toggle(on, act) {
    return '<button data-a="' + act + '" role="switch" aria-checked="' + (on ? 'true' : 'false') + '" style="width:52px;height:30px;border-radius:999px;border:0;cursor:pointer;padding:3px;display:flex;' +
      'justify-content:' + (on ? 'flex-end' : 'flex-start') + ';background:' + (on ? 'var(--ink)' : '#E6DACA') + '">' +
      '<span style="width:24px;height:24px;border-radius:999px;background:' + (on ? 'var(--yellow)' : '#fff') + '"></span></button>';
  }

  var fieldCss = 'width:100%;border:0;outline:none;background:#fff;border-radius:18px;padding:13px 16px;font-size:16px;resize:vertical';

  // =================================================== A1 · BOSHQARUV
  function screenHome() {
    var o = A.ov;
    if (!o) return '<div class="screen with-nav">' + top() + loading() + '</div>' + nav('adm-home');
    var chip = {
      running: '<span class="chip yellow">● Davom etmoqda</span>',
      before: '<span class="chip">Hali boshlanmagan</span>',
      finished: '<span class="chip mint">Yakunlangan</span>',
      not_set: '<span class="chip">Sana belgilanmagan</span>'
    }[o.status];
    var day = o.status === 'finished' ? o.days : (o.day || 0);
    var hero = '<div class="card lg black" style="gap:16px">' +
      '<div class="between">' + chip + '<span class="small sub">' + esc(rangeOf(o.start, o.days)) + '</span></div>' +
      (o.status === 'not_set'
        ? '<div style="font-size:20px;font-weight:500;line-height:1.25">Turnir sanasini belgilang</div>' +
          '<button class="pill-btn" style="background:#fff;color:var(--ink)" data-a="tab" data-to="adm-settings">Sozlamalarga o\'tish<span class="arrow" style="background:var(--ink);color:#fff">' + I.arrow + '</span></button>'
        : '<div class="num-light" style="font-size:44px">' + day + '-kun <span style="color:#8C8378">/ ' + o.days + '</span></div>' +
          '<div class="progress" style="background:rgba(255,255,255,0.15)"><div style="background:var(--yellow);width:' + pct(day, o.days) + '%"></div></div>' +
          (o.next
            ? '<div class="between small"><span>' + esc(o.next.opens) + ' · ' + esc(o.next.kind) + ' ochiladi</span>' +
              '<span class="chip yellow" data-countdown="' + esc(o.next.at) + '">' + Q.left(o.next.at) + '</span></div>'
            : '<div class="small sub">' + (o.status === 'finished' ? "Turnir tugadi — g'oliblar ro'yxatini yuklab oling." : 'Navbatdagi jumboq yo\'q.') + '</div>')) +
      '</div>';

    function stat(color, label, value, sub) {
      return '<div class="card ' + color + '" style="gap:10px"><div class="small sub" style="font-weight:500">' + label + '</div>' +
        '<div class="num-light" style="font-size:32px">' + value + '</div><div class="tiny sub">' + sub + '</div></div>';
    }

    function action(color, icon, title, sub, act) {
      return '<button class="lrow tapable" ' + act + ' style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left">' +
        '<span class="ico lg ' + color + '">' + icon + '</span><span class="grow"><span style="display:block;font-weight:600">' + title + '</span>' +
        '<span class="tiny muted">' + sub + '</span></span>' + I.arrow + '</button>';
    }

    return '<div class="screen with-nav">' + top() +
      '<h1 class="h-light" style="margin-top:6px">Boshqaruv</h1>' + hero +
      '<div class="grid2">' +
      stat('mint', 'Obunachilar', num(o.users), '+' + num(o.users_today) + ' bugun') +
      stat('peach', "O'yinchilar", num(o.players), 'raqam qoldirganlar') +
      stat('lilac', 'Bugungi javob', num(o.answers_today), pct(o.correct_today, o.answers_today) + "% to'g'ri") +
      stat('pink', 'Takliflar', num(o.refs), num(o.refs_confirmed) + ' tasdiqlangan') +
      '</div>' +
      '<div class="card white list">' +
      action('yellow', J.plus, "Jumboq qo'shish", o.puzzles + ' ta jumboq yuklangan', 'data-a="new"') +
      action('mint', J.mega, "E'lon yuborish", "Obunachilarga xabar", 'data-a="tab" data-to="adm-send"') +
      action('yellow', J.trophy, "G'oliblar va manzillar", (o.status === 'finished' ? 'Kitob oladigan ' : 'Hozirgi top ') + o.top + ' kishi', 'data-a="go-winners"') +
      action('peach', J.file, 'Top ' + o.top + " ro'yxati", 'CSV fayl botga yuboriladi', 'data-a="export"') +
      action('lilac', J.file, "Foydalanuvchilar (Excel)", 'Hamma obunachilar ro\'yxati botga yuboriladi', 'data-a="export-users"') +
      '</div>' + activityCard() + '</div>' + nav('adm-home');
  }

  // ==================================================== A2 · JUMBOQLAR
  function screenPuzzles() {
    var L = A.list;
    if (!L) return '<div class="screen with-nav">' + top() + loading() + '</div>' + nav('adm-puzzles');
    var byDay = {};
    L.items.forEach(function (p) { (byDay[p.day] = byDay[p.day] || []).push(p); });
    var maxDay = Math.max(L.days, Object.keys(byDay).reduce(function (m, d) { return Math.max(m, +d); }, 0));

    var chips = '';
    for (var d = 1; d <= maxDay; d++) {
      var items = byDay[d] || [];
      var dot = !items.length ? '#E6DACA' : items.every(function (p) { return p.state === 'closed'; }) ? '#8DB27A' : 'var(--yellow)';
      var cur = d === L.day;
      chips += '<button data-a="jump" data-d="' + d + '" style="flex-shrink:0;width:44px;height:52px;border-radius:999px;border:1px solid ' + (cur ? 'var(--ink)' : '#E6DACA') +
        ';background:' + (cur ? 'var(--ink)' : '#fff') + ';color:' + (cur ? '#fff' : 'var(--ink)') + ';font-weight:600;font-size:14px;cursor:pointer;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px">' +
        d + '<span style="width:6px;height:6px;border-radius:999px;background:' + (cur ? 'var(--yellow)' : dot) + '"></span></button>';
    }

    var groups = '';
    for (d = 1; d <= maxDay; d++) {
      if (!byDay[d]) continue;
      groups += '<div id="adm-day-' + d + '" class="between" style="margin-top:6px;scroll-margin-top:12px"><div class="label" style="color:var(--ink);font-weight:600">' + d + '-kun' +
        (dateOf(d) ? ' <span class="muted" style="font-weight:500">· ' + esc(dateOf(d)) + '</span>' : '') + '</div>' +
        (d === L.day ? '<span class="chip dark">Bugun</span>' : '') + '</div>' +
        '<div class="card white list">' + byDay[d].map(function (p) {
          return '<button class="lrow tapable" data-a="stat" data-id="' + p.id + '" style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left;align-items:flex-start">' +
            '<span style="width:52px;flex-shrink:0"><span style="display:block;font-weight:700">' + esc(p.opens) + '</span><span class="tiny muted">' + esc(SLOTS[p.slot].title) + '</span></span>' +
            '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(p.title) + '</span>' +
            '<span class="tiny muted">' + num(p.answers) + ' javob · ' + num(p.correct) + " to'g'ri · " + p.points + ' ball</span></span>' +
            stateChip(p) + '</button>';
        }).join('') + '</div>';
    }
    if (!groups) {
      groups = '<div class="card peach" style="gap:10px"><div style="font-size:20px;font-weight:500">Hali jumboq yo\'q</div>' +
        '<div class="small sub" style="line-height:1.4">«Yangi jumboq» bilan bittalab qo\'shing yoki namunadagi JSON faylni «Fayldan» yuklang.</div></div>';
    }

    return '<div class="screen with-nav">' + top() +
      '<div class="between" style="align-items:flex-end;margin-top:6px"><h1 class="h-light">Jumboqlar</h1>' +
      '<span class="small muted" style="font-weight:500;padding-bottom:4px">' + L.items.length + ' ta · ' + L.days + ' kun</span></div>' +
      '<div class="day-chips">' + chips + '</div>' +
      '<div class="row" style="gap:8px">' +
      '<button class="pill-btn" data-a="new" style="flex:1">Yangi jumboq<span class="arrow">' + J.plus + '</span></button>' +
      '<button class="soft-btn" data-a="import" style="width:auto;padding:0 18px;height:52px;gap:6px">' + J.file + 'Fayldan</button></div>' +
      groups + '</div>' + nav('adm-puzzles');
  }

  // ======================================================== A3 · FORMA
  function blankForm(day) {
    var d = SLOTS.quick;
    return { id: null, day: day || 1, slot: 'quick', title: '', text: '', image: '', answers: [], hint: '',
      points: d.points, opens: d.opens, closes: d.closes, closes_next_day: d.next, answered: 0 };
  }

  function formFrom(p) {
    return { id: p.id, day: p.day, slot: p.slot, title: p.title, text: p.body, image: p.image || '', answers: p.answers_list.slice(),
      hint: p.hint || '', points: p.points, opens: p.opens, closes: p.closes, closes_next_day: !!p.closes_next_day, answered: p.answers };
  }

  function screenForm() {
    var f = A.form;
    var bonus = A.set ? A.set.values.game_bonus : '';
    var topN = A.set ? A.set.values.game_top : '';
    var seg = Object.keys(SLOTS).map(function (k) {
      var on = f.slot === k;
      return '<button data-a="slot" data-s="' + k + '" style="flex:1;height:40px;border-radius:999px;border:0;cursor:pointer;font-weight:600;font-size:14px;background:' +
        (on ? 'var(--ink);color:#fff' : 'transparent;color:var(--ink)') + '">' + SLOTS[k].title + '</button>';
    }).join('');

    var img = f.image
      ? '<div style="position:relative"><img class="puzzle-img" src="' + esc(f.image) + '" alt="">' +
        '<button class="round-btn" data-a="img-del" aria-label="Rasmni olib tashlash" style="position:absolute;right:10px;top:10px;width:36px;height:36px">' + I.cross + '</button></div>'
      : '<button data-a="img" style="height:96px;border-radius:20px;border:2px dashed #DCCDB8;background:transparent;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:8px;color:var(--muted);font-weight:600">' +
        J.image + 'Rasm qo\'shish (ixtiyoriy)</button>';

    var answers = f.answers.map(function (a, i) {
      return '<span class="chip lg mint" style="gap:6px">' + esc(a) +
        '<button data-a="ans-del" data-i="' + i + '" aria-label="O\'chirish" style="border:0;background:none;padding:0;cursor:pointer;display:flex">' + I.cross + '</button></span>';
    }).join('');

    function label(t) { return '<div class="label" style="margin-top:4px">' + t + '</div>'; }

    return '<div class="screen">' +
      backRow('<span class="chip lg">' + f.day + '-kun</span><span class="chip lg">' + esc(f.opens) + '</span>') +
      '<h1 class="h-light">' + (f.id ? 'Jumboqni<br>tahrirlash' : 'Yangi<br>jumboq') + '</h1>' +
      (f.answered ? '<div class="card pink" style="padding:12px 14px"><div class="small sub">Bu jumboqqa ' + f.answered + ' ta javob berilgan. Javoblar yoki ball o\'zgarsa — hammasi qayta sanaladi.</div></div>' : '') +
      '<div class="row" style="padding:4px;border-radius:999px;background:#fff">' + seg + '</div>' +
      '<div class="card white" style="gap:12px">' +
      '<div class="between"><span style="font-weight:600">Kun</span>' + stepper('day', f.day) + '</div>' +
      '<div class="between"><span style="font-weight:600">Ball</span>' + stepper('points', f.points) + '</div>' +
      '<div class="between"><span style="font-weight:600">Ochiladi</span><input type="time" data-f="opens" value="' + esc(f.opens) + '" style="border:0;background:var(--bg);border-radius:12px;padding:8px 10px;font-weight:600"></div>' +
      '<div class="between"><span style="font-weight:600">Yopiladi</span><span class="row"><input type="time" data-f="closes" value="' + esc(f.closes) + '" style="border:0;background:var(--bg);border-radius:12px;padding:8px 10px;font-weight:600"></span></div>' +
      '<div class="between"><span class="small" style="font-weight:500">Ertasi kuni yopiladi</span>' + toggle(f.closes_next_day, 'next-day') + '</div>' +
      (bonus && +bonus > 0 ? '<div><span class="chip yellow">+' + esc(bonus) + ' ball birinchi ' + esc(topN) + ' kishiga</span></div>' : '') +
      '</div>' +
      label('Sarlavha') +
      '<input data-f="title" maxlength="120" placeholder="Masalan: Yopiq xonadagi sir" value="' + esc(f.title) + '" style="' + fieldCss + '">' +
      label('Jumboq matni') +
      '<textarea data-f="text" rows="6" maxlength="3000" placeholder="Jumboq sharti…" style="' + fieldCss + '">' + esc(f.text) + '</textarea>' +
      img +
      label("To'g'ri javoblar") +
      (answers ? '<div class="row" style="flex-wrap:wrap;gap:6px">' + answers + '</div>' : '') +
      '<div class="answer-box" style="box-shadow:none"><input id="adm-ans" maxlength="100" placeholder="Javob variantini yozing">' +
      '<button class="send" style="width:44px;height:44px" data-a="ans-add" aria-label="Qo\'shish">' + J.plus + '</button></div>' +
      '<div class="tiny muted" style="padding:0 6px">Katta-kichik harf va tutuq belgisi farq qilmaydi. Bir nechta variant qo\'shish mumkin.</div>' +
      label('Ishora') +
      '<div class="row" style="align-items:flex-start;gap:10px"><span class="ico yellow lg">' + I.bulb(18) + '</span>' +
      '<textarea data-f="hint" rows="2" maxlength="500" placeholder="O\'yinchi ishora ochsa ko\'radi (ixtiyoriy)" style="' + fieldCss + '">' + esc(f.hint) + '</textarea></div>' +
      '<div class="row" style="gap:8px;margin-top:6px">' +
      '<button class="pill-btn tall" data-a="save" style="flex:1">Saqlash<span class="arrow">' + I.check + '</span></button>' +
      '<button class="soft-btn" data-a="preview" style="width:auto;padding:0 18px;height:56px;gap:6px">' + J.eye + 'Ko\'rish</button></div>' +
      (f.id && !f.answered ? '<button class="soft-btn" data-a="delete" style="color:var(--ember);gap:6px">' + J.trash + 'Jumboqni o\'chirish</button>' : '') +
      '</div>';
  }

  // ========================================================= A4 · STAT
  function screenStat() {
    var R = A.stat;
    if (!R) return '<div class="screen">' + backRow() + loading() + '</div>';
    var p = R.puzzle;
    var rate = pct(p.correct, p.answers);
    var wrong = R.wrong.length
      ? R.wrong.map(function (w, i) {
          return '<div class="lrow"><span class="grow" style="font-weight:600;word-break:break-word">' + esc(w.answer) + '</span>' +
            '<span class="chip bg">×' + w.count + '</span>' +
            '<button class="chip mint" data-a="accept" data-i="' + i + '" style="border:0;cursor:pointer;height:32px">Qabul qilish</button></div>';
        }).join('')
      : '<div class="small muted" style="padding:12px 0">Hozircha xato javob yo\'q.</div>';

    return '<div class="screen">' +
      backRow(stateChip(p) + '<button class="round-btn" data-a="edit" aria-label="Tahrirlash">' + J.pen + '</button>') +
      '<div class="small muted" style="font-weight:500;margin-top:4px">Ish №' + (p.no || p.id) + ' · ' + esc(p.kind) + ' · ' + p.day + '-kun</div>' +
      '<h1 class="h-light" style="font-size:30px">' + esc(p.title) + '</h1>' +
      '<div class="card lg black" style="gap:14px">' +
      '<div class="row" style="align-items:baseline;gap:8px"><span class="num-light" style="font-size:48px">' + rate + '%</span><span class="sub small">to\'g\'ri topdi</span></div>' +
      '<div class="progress" style="background:rgba(255,255,255,0.15)"><div style="background:var(--yellow);width:' + rate + '%"></div></div>' +
      '<div class="grid3">' +
      '<div><div class="num-light" style="font-size:24px">' + num(p.answers) + '</div><div class="tiny sub">javob</div></div>' +
      '<div><div class="num-light" style="font-size:24px">' + num(p.correct) + '</div><div class="tiny sub">to\'g\'ri</div></div>' +
      '<div><div class="num-light" style="font-size:24px">' + num(R.hints) + '</div><div class="tiny sub">ishora</div></div></div></div>' +
      (R.first ? '<div class="card peach" style="padding:14px 16px"><div class="small sub">Birinchi to\'g\'ri javob</div>' +
        '<div style="font-weight:600">' + hms(R.first.at) + ' da — ' + esc(R.first.name) + '</div></div>' : '') +
      '<div class="card white list" style="padding-top:12px"><div style="font-weight:600;padding-bottom:4px">Ko\'p yozilgan xato javoblar</div>' + wrong + '</div>' +
      '<div class="tiny muted" style="padding:0 6px;line-height:1.4">«Qabul qilish» — javob to\'g\'ri deb hisoblanadi, shu javobni yozganlarning ballari qayta sanaladi.</div>' +
      '<div class="card lilac" style="padding:14px 16px;gap:6px"><div class="small sub">To\'g\'ri javoblar</div><div class="row" style="flex-wrap:wrap;gap:6px">' +
      p.answers_list.map(function (a) { return '<span class="chip">' + esc(a) + '</span>'; }).join('') + '</div></div>' +
      '</div>';
  }

  // ========================================================= A5 · E'LON
  function screenSend() {
    var m = A.msg, job = A.job;
    var aud = A.aud ? A.aud.map(function (a) {
      var on = a.key === m.segment;
      return '<button data-a="seg" data-k="' + a.key + '" class="card white" style="gap:8px;cursor:pointer;border:2px solid ' + (on ? 'var(--ink)' : 'transparent') + '">' +
        '<div class="between" style="width:100%"><span class="num-light" style="font-size:24px">' + num(a.count) + '</span>' +
        '<span style="width:22px;height:22px;border-radius:999px;display:flex;align-items:center;justify-content:center;' +
        (on ? 'background:var(--ink);color:#fff' : 'border:2px solid #E6DACA') + '">' + (on ? I.check.replace(/18/g, '14') : '') + '</span></div>' +
        '<div class="small" style="font-weight:500;line-height:1.25">' + esc(a.label) + '</div></button>';
    }).join('') : '';
    var count = 0;
    (A.aud || []).forEach(function (a) { if (a.key === m.segment) count = a.count; });
    var minutes = Math.max(1, Math.ceil(count / 25 / 60));

    var progress = '';
    if (job) {
      var done = job.sent + job.failed + job.blocked;
      progress = '<div class="card ' + (job.done ? 'mint' : 'black') + '" style="gap:10px">' +
        '<div class="between"><span style="font-weight:600">' + (job.done ? (job.test ? 'Sinov yuborildi' : 'E\'lon yuborildi') : 'Yuborilmoqda…') + '</span>' +
        '<span class="small sub">' + esc(job.segment) + '</span></div>' +
        '<div class="progress" style="background:' + (job.done ? 'rgba(255,255,255,0.6)' : 'rgba(255,255,255,0.15)') + '"><div style="background:' + (job.done ? 'var(--ink)' : 'var(--yellow)') + ';width:' + pct(done, job.total) + '%"></div></div>' +
        '<div class="small sub">' + num(job.sent) + ' yetdi · ' + num(job.blocked) + ' bloklagan · ' + num(job.failed) + ' xato · jami ' + num(job.total) + '</div></div>';
    }

    var busy = job && !job.done;
    return '<div class="screen with-nav">' + top() +
      '<h1 class="h-light" style="margin-top:6px">E\'lon</h1>' + progress +
      '<div class="label">Kimga?</div>' +
      (A.aud ? '<div class="grid2">' + aud + '</div>' : loading()) +
      '<div class="label">Xabar</div>' +
      '<textarea data-m="text" rows="6" maxlength="3800" placeholder="Bugun 20:30 da asosiy jumboq ochiladi…" style="' + fieldCss + '">' + esc(m.text) + '</textarea>' +
      '<div class="tiny muted" style="padding:0 6px">**qalin** va _qiya_ yozish mumkin.</div>' +
      '<details' + (m.buttons ? ' open' : '') + ' style="background:#fff;border-radius:20px;padding:12px 14px"><summary style="font-weight:600;cursor:pointer">Qo\'shimcha tugmalar (ixtiyoriy)</summary>' +
      '<textarea data-m="buttons" rows="3" placeholder="Kanalimiz - @kanal" style="' + fieldCss + ';background:var(--bg);margin:10px 0 8px">' + esc(m.buttons || '') + '</textarea>' + BUTTONS_HELP + '</details>' +
      (m.image ? '<div style="position:relative"><img class="puzzle-img" src="' + esc(m.image) + '" alt="">' +
        '<button class="round-btn" data-a="msg-img-del" aria-label="Rasmni olib tashlash" style="position:absolute;right:10px;top:10px;width:36px;height:36px">' + I.cross + '</button></div>' : '') +
      '<div class="between" style="flex-wrap:wrap">' +
      '<span class="row" style="gap:10px">' + toggle(m.play, 'msg-play') + '<span class="small" style="font-weight:500">«🧩 O\'ynash» tugmasi</span></span>' +
      (m.image ? '' : '<button class="chip lg" data-a="msg-img" style="border:0;cursor:pointer;gap:6px">' + J.image.replace(/20/g, '16') + 'Rasm qo\'shish</button>') + '</div>' +
      (count ? '<div class="card lilac" style="padding:12px 16px"><div class="small sub">' + num(count) + ' kishiga taxminan ' + minutes + ' daqiqada yetib boradi</div></div>' : '') +
      '<button class="pill-btn tall" data-a="send"' + (busy || !count ? ' disabled' : '') + '>' + num(count) + ' kishiga yuborish<span class="arrow">' + I.arrow + '</span></button>' +
      '<button class="soft-btn" data-a="send-test"' + (busy ? ' disabled' : '') + '>Avval o\'zimga sinab ko\'rish</button>' +
      '</div>' + nav('adm-send');
  }

  // ===================================================== A6 · SOZLAMALAR
  function screenSettings() {
    var T = A.set;
    if (!T) return '<div class="screen with-nav">' + top() + loading() + '</div>' + nav('adm-settings');
    var v = T.values, B = A.bot;
    function linkRow(act, label, value, sub) {
      return '<button class="lrow tapable" data-a="go-' + act + '" style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left">' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + label + '</span><span class="tiny muted">' + sub + '</span></span>' +
        (value ? '<span class="chip bg" style="max-width:120px;overflow:hidden;text-overflow:ellipsis">' + esc(value) + '</span>' : '') + I.arrow + '</button>';
    }
    function row(label, right, sub) {
      return '<div class="lrow"><span class="grow"><span style="display:block;font-weight:600">' + label + '</span>' +
        (sub ? '<span class="tiny muted">' + sub + '</span>' : '') + '</span>' + right + '</div>';
    }
    function head(t) { return '<div class="brand" style="font-size:11px;color:var(--muted);padding-top:12px">' + t + '</div>'; }
    var timeCss = 'border:0;background:var(--bg);border-radius:12px;padding:8px 10px;font-weight:600';

    var channels = T.channels.length ? T.channels.map(function (c) {
      return '<div class="lrow"><span class="ico lg mint">' + I.speaker + '</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(c.title) + '</span>' +
        '<span class="tiny muted">' + num(c.joined) + ' kishi bot orqali qo\'shildi</span></span>' +
        (c.admin ? '<span class="chip mint">Bot admin</span>' : '<span class="chip pink">Admin emas</span>') +
        '<button class="round-btn" data-a="ch-del" data-id="' + c.id + '" aria-label="O\'chirish" style="width:34px;height:34px;background:var(--bg)">' + I.cross + '</button></div>';
    }).join('') : '<div class="small muted" style="padding:10px 0">Majburiy kanal yo\'q — hamma o\'ynay oladi.</div>';

    return '<div class="screen with-nav">' + top() +
      '<h1 class="h-light" style="margin-top:6px">Sozlamalar</h1>' +
      '<div class="card white list">' + head('Turnir') +
      row('Boshlanish', '<input type="date" data-s="game_start" value="' + esc(v.game_start) + '" style="' + timeCss + '">', esc(rangeOf(v.game_start, +v.game_days || 10))) +
      row('Kunlar', stepper('game_days', v.game_days || 10)) +
      row('Kitob oladiganlar', stepper('game_top', v.game_top || 22), 'Top ro\'yxat') +
      row('Tezlik bonusi', stepper('game_bonus', v.game_bonus || 0), 'birinchi ' + esc(v.game_top) + ' kishiga') +
      row('Ishora jarimasi', stepper('game_hint_penalty', v.game_hint_penalty || 0), 'ishora ochilsa ayiriladi') +
      row('Kechki eslatma', '<input type="time" data-s="game_reminder" value="' + esc(v.game_reminder) + '" style="' + timeCss + '">', 'yechmaganlarga · bo\'sh = o\'chiq') +
      '</div>' +
      '<div class="card white list">' + head('Majburiy kanal') + channels +
      '<button class="lrow tapable" data-a="ch-add" style="width:100%;background:none;border:0;text-align:left"><span class="ico lg yellow">' + J.plus + '</span><span style="font-weight:600">Kanal qo\'shish</span></button>' +
      '</div>' +
      '<div class="card white list">' + head('Bot') +
      row('Bot ishlayapti', toggle(T.bot_enabled, 'bot-toggle'), T.bot_enabled ? 'Hamma foydalana oladi' : 'Faqat adminlar uchun') +
      row('Telefon raqam so\'rash', toggle(T.need_phone, 'phone-toggle'), T.need_phone ? 'O\'ynashdan oldin raqam so\'raladi' : 'Obuna bo\'lgani yetarli') +
      (B ? row('Do\'st ham obuna bo\'lsin', toggle(B.toggles.ref_requires_sub, 'tg-ref_requires_sub'), 'shunda taklif (ishora) sanaladi') +
        row('Yangi foydalanuvchi xabari', toggle(B.toggles.notify_new_users, 'tg-notify_new_users'), 'log kanalga yoki adminlarga') +
        linkRow('log', 'Log kanal', B.log_chat ? (B.log_title || B.log_chat) : 'ulanmagan', 'yangi foydalanuvchilar xabari shu yerga') +
        linkRow('interval', 'Excel avtomatik', intervalLabel(B), 'foydalanuvchilar ro\'yxati log kanalga') : '') +
      linkRow('texts', 'Bot matnlari', '', 'start xabari, qoidalar, tugmalar…') +
      linkRow('support', 'Qo\'llab-quvvatlash', v.support_username ? '@' + v.support_username : 'yashirin', 'Qoidalar sahifasidagi tugma · bo\'sh = yashirin') +
      '<button class="lrow tapable" data-a="bloggers" style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left"><span class="grow"><span style="display:block;font-weight:600">Bloggerlar</span><span class="tiny muted">Reytingda bor, kitob yutmaydi</span></span><span class="chip bg">' + T.bloggers.length + ' ta</span>' + I.arrow + '</button>' +
      linkRow('admins', 'Adminlar', T.admins + ' ta', 'qo\'shish va olib tashlash') +
      '</div>' +
      '<button class="soft-btn" data-a="export" style="gap:6px">' + J.trophy + 'Top ro\'yxatni yuklab olish (CSV)</button>' +
      '</div>' + nav('adm-settings');
  }

  // ================================================= BOT MATNLARI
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

  var BUTTONS_HELP = '<div class="tiny muted" style="line-height:1.6;padding:0 6px">Har qator — alohida qator, bir qatorda bir nechta tugma uchun <b>|</b> bilan ajrating.<br>' +
    '<b>Kanal - @kanal</b> — Telegram havola<br><b>Sayt - https://site.uz</b> — havola<br>' +
    '<b>Taklif qilish - ref</b> — har kimning shaxsiy taklif havolasi<br><b>Botga o\'tish - bot</b><br>' +
    '<b>Ulashish - share:Zo\'r bot!</b><br><b>Shartlar - alert:3 ta do\'st taklif qiling</b> — bosilganda oyna</div>';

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
        media = '<div class="card lilac" style="flex-direction:row;align-items:center;gap:10px;padding:12px 14px"><span class="ico">' + J.image + '</span>' +
          '<span class="grow small" style="font-weight:500">Xabarga ' + esc(t.media_kind) + ' biriktirilgan</span>' +
          '<button class="chip" data-a="tx-img" style="border:0;cursor:pointer">Almashtirish</button>' +
          '<button class="round-btn" data-a="tx-img-del" aria-label="O\'chirish" style="width:34px;height:34px">' + I.cross + '</button></div>';
      } else {
        media = '<button data-a="tx-img" style="height:72px;border-radius:20px;border:2px dashed #DCCDB8;background:transparent;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:8px;color:var(--muted);font-weight:600">' +
          J.image + 'Rasm qo\'shish (ixtiyoriy)</button>';
      }
    }
    var rows = t.kind === 'button' ? 2 : (t.kind === 'alert' ? 3 : 9);
    return '<div class="screen">' +
      backRow((t.custom ? '<span class="chip mint">o\'zgartirilgan</span>' : '<span class="chip">standart</span>')) +
      '<div class="small muted" style="font-weight:500">' + esc(kinds[t.kind] || '') + '</div>' +
      '<h1 class="h-light" style="font-size:28px">' + esc(t.title) + '</h1>' +
      '<textarea data-t="text" rows="' + rows + '" maxlength="' + t.limit + '" style="' + fieldCss + ';font-size:15px;line-height:1.45">' + esc(t.text) + '</textarea>' +
      (t.kind === 'html' ? '<div class="tiny muted" style="padding:0 6px;line-height:1.5">&lt;b&gt;qalin&lt;/b&gt;, &lt;i&gt;kursiv&lt;/i&gt;, &lt;a href="https://..."&gt;havola&lt;/a&gt; ishlaydi.</div>' : '') +
      ph + media +
      (t.rich ? '<details' + (t.buttons_text ? ' open' : '') + ' style="background:#fff;border-radius:20px;padding:12px 14px"><summary style="font-weight:600;cursor:pointer">Tugmalar (ixtiyoriy)</summary>' +
        '<textarea data-t="buttons" rows="3" placeholder="Kanal - @kanal" style="' + fieldCss + ';background:var(--bg);margin:10px 0 8px">' + esc(t.buttons_text) + '</textarea>' + BUTTONS_HELP + '</details>' : '') +
      '<button class="pill-btn tall" data-a="tx-save">Saqlash<span class="arrow">' + I.check + '</span></button>' +
      '<button class="soft-btn" data-a="tx-preview" style="gap:6px">' + J.eye + 'Botda ko\'rish (saqlangani)</button>' +
      (t.custom ? '<button class="soft-btn" data-a="tx-reset" style="color:var(--ember)">Standartga qaytarish</button>' : '') +
      '</div>';
  }

  // ===================================================== ADMINLAR
  function screenAdmins() {
    var B = A.bot;
    var list = !B ? loading() : '<div class="card white list">' + B.admins.map(function (a) {
      return '<div class="lrow"><span class="avatar" style="background:' + (a.main ? 'var(--yellow)' : 'var(--lilac)') + '">' + esc((a.name || '?')[0].toUpperCase()) + '</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600">' + esc(a.name || 'Nomaʼlum') + (a.me ? ' <span class="muted" style="font-weight:500">(siz)</span>' : '') + '</span>' +
        '<span class="tiny muted">' + a.id + (a.username ? ' · @' + esc(a.username) : '') + '</span></span>' +
        (a.main ? '<span class="chip yellow">asosiy</span>' : (B.can_manage ? '<button class="round-btn" data-a="adm-del" data-id="' + a.id + '" aria-label="O\'chirish" style="width:34px;height:34px;background:var(--bg)">' + I.cross + '</button>' : '')) +
        '</div>';
    }).join('') +
      (B.can_manage ? '<button class="lrow tapable" data-a="adm-add" style="width:100%;background:none;border:0;text-align:left"><span class="ico lg yellow">' + J.plus + '</span><span style="font-weight:600">Admin qo\'shish</span></button>' : '') +
      '</div>';
    return '<div class="screen">' + backRow() + '<h1 class="h-light">Adminlar</h1>' + list +
      '<div class="tiny muted" style="padding:0 6px;line-height:1.5">' + (B && B.can_manage
        ? 'Yangi admin avval botga /start bosgan bo\'lishi kerak. Telegram ID ni @userinfobot orqali bilish mumkin.'
        : 'Adminlarni faqat asosiy adminlar qo\'sha oladi.') + ' Asosiy adminlar serverdagi .env faylida (ADMIN_IDS).</div></div>';
  }

  // ================================================= G'OLIBLAR
  function screenWinners() {
    var W = A.win;
    if (!W) return '<div class="screen">' + backRow() + '<h1 class="h-light">G\'oliblar</h1>' + loading() + '</div>';
    var f = A.winFilter || 'all';
    var list = W.items.filter(function (w) { return f === 'all' || (f === 'no' ? !w.address : !!w.address); });
    var noAddr = W.items.length - W.with_address;
    function tab(k, label) {
      var on = f === k;
      return '<button class="chip" data-a="win-f" data-f="' + k + '" style="border:0;cursor:pointer;padding:8px 14px;font-size:13px;font-weight:600;background:' + (on ? 'var(--ink);color:#fff' : '#fff') + '">' + label + '</button>';
    }
    var cards = list.map(function (w) {
      var medal = w.place <= 3 ? ['var(--yellow)', '#E6E3DE', '#F1D3B0'][w.place - 1] : 'var(--bg)';
      return '<div class="card white" style="gap:10px;padding:14px 16px">' +
        '<div class="row" style="gap:12px"><span class="avatar" style="background:' + medal + ';font-weight:700">' + w.place + '</span>' +
        '<span class="grow" style="min-width:0"><a href="tg://user?id=' + w.id + '" style="display:block;font-weight:600;color:inherit;text-decoration:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(w.name) + '</a>' +
        '<span class="tiny muted">' + (w.username ? '@' + esc(w.username) + ' · ' : '') + w.points + ' ball · ' + w.solved + ' ish</span></span></div>' +
        (w.phone ? '<a href="tel:' + esc(w.phone.replace(/[^+\d]/g, '')) + '" class="small" style="color:inherit;text-decoration:none;font-weight:600">📞 ' + esc(w.phone) + '</a>' : '<span class="small muted">📞 Raqam yo\'q</span>') +
        (w.address
          ? '<div class="small" style="background:var(--bg);border-radius:14px;padding:10px 12px;line-height:1.4;white-space:pre-wrap;user-select:text">📍 ' + esc(w.address) + '</div>'
          : '<div class="small" style="background:#F6C9CB;border-radius:14px;padding:10px 12px">📍 Manzil hali yuborilmagan</div>') +
        '<button class="lrow tapable" data-a="wchat" data-id="' + w.id + '" style="width:100%;background:none;border:0;padding:4px 0 0;text-align:left;gap:10px">' +
        '<span class="ico ' + (w.unread ? 'yellow' : 'lilac') + '" style="width:34px;height:34px;font-size:15px">💬</span>' +
        '<span class="grow" style="min-width:0"><span style="display:block;font-weight:600;font-size:14px">' + (w.unread ? w.unread + ' ta yangi xabar' : (w.msgs ? 'Yozishma' : 'Xabar yozish')) + '</span>' +
        (w.last ? '<span class="tiny muted" style="display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + (w.last.from_admin ? 'Siz: ' : '') + esc(w.last.text) + '</span>' : '') +
        '</span>' + I.arrow + '</button>' +
        '</div>';
    }).join('');
    return '<div class="screen">' + backRow() + '<h1 class="h-light">G\'oliblar</h1>' +
      '<div class="grid2">' +
      '<div class="card mint" style="gap:6px"><div class="num-light" style="font-size:30px">' + W.with_address + '<span style="color:#7d8f84;font-size:20px"> / ' + W.items.length + '</span></div><div class="tiny sub">manzil yuborgan</div></div>' +
      '<div class="card pink" style="gap:6px"><div class="num-light" style="font-size:30px">' + noAddr + '</div><div class="tiny sub">manzil kutilmoqda</div></div></div>' +
      (W.status !== 'finished' ? '<div class="tiny muted" style="padding:0 6px">Turnir hali tugamagan — bu hozirgi top ' + W.top + ' kishi, ro\'yxat o\'zgarishi mumkin.</div>' : '') +
      (A.wbulk
        ? '<div class="card white" style="gap:10px"><div style="font-weight:600">Xabar: ' + list.length + ' kishiga</div>' +
          '<textarea id="wbulk" rows="4" maxlength="2000" placeholder="Masalan: Kitobingizni yetkazishimiz uchun manzilingizni yuboring" style="' + fieldCss + ';background:var(--bg)"></textarea>' +
          '<div class="row" style="gap:8px"><button class="pill-btn grow" data-a="wbulk-send">Yuborish<span class="arrow">' + I.arrow + '</span></button>' +
          '<button class="soft-btn" data-a="wbulk-toggle" style="width:auto;padding:0 18px">Bekor</button></div>' +
          '<div class="tiny muted">Xabar bot orqali boradi, g\'olib «Javob yozish» tugmasi bilan javob qaytaradi.</div></div>'
        : (list.length ? '<button class="soft-btn" data-a="wbulk-toggle" style="background:#fff;gap:6px">📣 ' + (f === 'no' ? 'Manzil yubormaganlarga' : f === 'yes' ? 'Manzil yuborganlarga' : 'Hamma g\'oliblarga') + ' yozish · ' + list.length + '</button>' : '')) +
      '<div class="row" style="gap:6px;flex-wrap:wrap">' + tab('all', 'Hammasi · ' + W.items.length) + tab('no', 'Manzilsiz · ' + noAddr) + tab('yes', 'Manzilli · ' + W.with_address) + '</div>' +
      (cards || '<div class="card white small muted">' + (W.items.length ? 'Bu bo\'limda hech kim yo\'q.' : 'Hali ball to\'plagan o\'yinchi yo\'q.') + '</div>') +
      '</div>';
  }

  function screenWChat() {
    var C = A.wc;
    if (!C) return '<div class="screen">' + backRow() + loading() + '</div>';
    var u = C.user;
    var bubbles = C.items.map(function (m) {
      var me = !!m.from_admin;
      return '<div style="display:flex;justify-content:' + (me ? 'flex-end' : 'flex-start') + '">' +
        '<div style="max-width:82%;padding:10px 14px;border-radius:18px;' + (me ? 'border-bottom-right-radius:6px;background:var(--ink);color:#fff' : 'border-bottom-left-radius:6px;background:#fff') + '">' +
        '<div class="small" style="white-space:pre-wrap;line-height:1.4;user-select:text">' + esc(m.text) + '</div>' +
        '<div class="tiny" style="opacity:.55;margin-top:4px;text-align:right">' + esc((m.created_at || '').slice(5, 16).replace('T', ' ')) + '</div></div></div>';
    }).join('');
    return '<div class="screen" style="gap:12px">' + backRow() +
      '<div class="row" style="gap:12px"><span class="avatar" style="background:var(--yellow);font-weight:700">' + (u.place || '?') + '</span>' +
      '<span class="grow" style="min-width:0"><a href="tg://user?id=' + u.id + '" style="display:block;font-size:20px;font-weight:600;color:inherit;text-decoration:none">' + esc(u.name) + '</a>' +
      '<span class="tiny muted">' + (u.username ? '@' + esc(u.username) + ' · ' : '') + esc(u.phone || 'raqam yo\'q') + '</span></span></div>' +
      (u.address ? '<div class="small" style="background:#fff;border-radius:14px;padding:10px 12px;line-height:1.4">📍 ' + esc(u.address) + '</div>' : '') +
      '<div style="display:flex;flex-direction:column;gap:8px">' + (bubbles || '<div class="small muted" style="text-align:center;padding:20px 0">Hali yozishma yo\'q. Birinchi xabarni yozing — u bot orqali boradi.</div>') + '</div>' +
      '<div class="card white" style="gap:10px;position:sticky;bottom:10px"><textarea id="wmsg" rows="3" maxlength="2000" placeholder="Xabar yozing…" style="' + fieldCss + ';background:var(--bg)"></textarea>' +
      '<button class="pill-btn" data-a="wchat-send">Yuborish<span class="arrow">' + I.arrow + '</span></button></div></div>';
  }

  function openWChat(id) {
    A.wc = null; A.wcId = id; show('adm-wchat');
    api('/api/admin/wchat/' + id).then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      A.wc = r; rerender(); window.scrollTo(0, document.body.scrollHeight);
    });
  }

  // ================================================= FAOLLIK (Boshqaruv)
  function activityCard() {
    var a = A.act;
    if (!a) return '';
    function cell(v, l) { return '<div><div class="num-light" style="font-size:24px">' + num(v) + '</div><div class="tiny muted">' + l + '</div></div>'; }
    var ch = a.channels.map(function (c) {
      return '<div class="lrow" style="padding:8px 0"><span class="grow small" style="font-weight:600;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(c.title) + '</span>' +
        '<span class="small muted">' + (c.members != null ? num(c.members) + ' obunachi · ' : '') + '+' + num(c.joined) + ' bot orqali</span></div>';
    }).join('');
    return '<div class="card white" style="gap:12px"><div class="between"><span style="font-weight:600">Faollik</span><span class="tiny muted">botni ishlatganlar</span></div>' +
      '<div class="grid2" style="grid-template-columns:repeat(4,minmax(0,1fr))">' + cell(a.dau, '24 soat') + cell(a.wau, '7 kun') + cell(a.mau, '30 kun') + cell(a.blocked, 'bloklagan') + '</div>' +
      (ch ? '<div>' + ch + '</div>' : '') + '</div>';
  }

  // ------------------------------------------------------------- yuklash
  function loadOverview() { api('/api/admin/overview').then(function (r) { if (r.ok) { A.ov = r; rerender(); } else toast(r.message); }); }
  function loadList() { api('/api/admin/puzzles').then(function (r) { if (r.ok) { A.list = r; rerender(); } else toast(r.message); }); }
  function loadSettings(cb) {
    api('/api/admin/settings').then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      A.set = r;
      if (cb) cb(); else rerender();
    });
  }
  function loadAudiences() { api('/api/admin/audiences').then(function (r) { if (r.ok) { A.aud = r.items; rerender(); } else toast(r.message); }); }
  function loadStat(id) {
    A.stat = null;
    show('adm-stat');
    api('/api/admin/puzzle/' + id).then(function (r) {
      if (!r.ok) { toast(r.message); open('adm-puzzles'); return; }
      A.stat = r;
      rerender();
    });
  }

  function pollJob() {
    clearTimeout(A.jobTimer);
    api('/api/admin/broadcast').then(function (r) {
      if (!r.ok) return;
      A.job = r.job;
      if (S.screen === 'adm-send') rerender();
      if (A.job && !A.job.done) A.jobTimer = setTimeout(pollJob, 1500);
      else if (A.job && A.job.done && !A.job.test) loadAudiences();
    });
  }

  function intervalLabel(B) {
    var l = 'o\'chiq';
    B.intervals.forEach(function (i) { if (i.value === B.export_interval) l = i.label; });
    return l;
  }
  function loadBot(cb) { api('/api/admin/bot').then(function (r) { if (r.ok) { A.bot = r; if (cb) cb(); else rerender(); } else toast(r.message); }); }
  function loadTexts() { api('/api/admin/texts').then(function (r) { if (r.ok) { A.texts = r; rerender(); } else toast(r.message); }); }
  function openText(key) {
    A.text = null;
    show('adm-text');
    api('/api/admin/text/' + key).then(function (r) {
      if (!r.ok) { toast(r.message); open('adm-texts'); return; }
      r.newImage = ''; r.removeMedia = false;
      A.text = r;
      rerender();
    });
  }
  function saveBot(data, note) {
    api('/api/admin/bot', data).then(function (r) {
      if (!r.ok) { toast(r.message); return; }
      if (note) toast(note);
      loadBot();
    });
  }

  function open(screen) {
    if (screen === 'adm-home') { A.ov = null; loadOverview(); api('/api/admin/activity').then(function (r) { if (r.ok) { A.act = r; rerender(); } }); }
    if (screen === 'adm-texts') { loadTexts(); }
    if (screen === 'adm-winners') { A.win = null; api('/api/admin/winners').then(function (r) { if (r.ok) { A.win = r; rerender(); } else toast(r.message); }); }
    if (screen === 'adm-admins') { loadBot(); }
    if (screen === 'adm-puzzles') { loadList(); }
    if (screen === 'adm-send') { loadAudiences(); pollJob(); }
    if (screen === 'adm-settings') { loadSettings(); loadBot(); }
    show(screen);
  }

  function newPuzzle() {
    var day = (A.list && A.list.day) || (A.ov && A.ov.day) || 1;
    A.form = blankForm(day);
    A.formBack = S.screen;
    if (!A.set) loadSettings(function () { if (S.screen === 'adm-form') rerender(); });
    show('adm-form');
  }

  function editPuzzle() {
    A.form = formFrom(A.stat.puzzle);
    A.formBack = 'adm-stat';
    if (!A.set) loadSettings(function () { if (S.screen === 'adm-form') rerender(); });
    show('adm-form');
  }

  function back() {
    if (S.screen === 'adm-form') {
      if (A.formBack === 'adm-stat' && A.stat) { show('adm-stat'); return; }
      open(A.formBack === 'adm-home' ? 'adm-home' : 'adm-puzzles');
      return;
    }
    if (S.screen === 'adm-stat') { open('adm-puzzles'); return; }
    if (S.screen === 'adm-text') { open('adm-texts'); return; }
    if (S.screen === 'adm-texts' || S.screen === 'adm-admins') { open('adm-settings'); return; }
    if (S.screen === 'adm-winners') { open('adm-home'); return; }
    if (S.screen === 'adm-wchat') { open('adm-winners'); return; }
    Q.go('home');
  }

  function savePuzzle() {
    var f = A.form;
    var pending = document.getElementById('adm-ans');
    if (pending && pending.value.trim()) addAnswer(pending.value.trim());
    if (!f.title.trim() || !f.text.trim()) { toast('Sarlavha va matnni yozing.'); return; }
    if (!f.answers.length) { toast("Kamida bitta to'g'ri javob qo'shing."); return; }
    var body = { day: f.day, slot: f.slot, title: f.title, text: f.text, image: f.image, answers: f.answers, hint: f.hint,
      points: f.points, opens: f.opens, closes: f.closes, closes_next_day: f.closes_next_day };
    if (f.id) body.id = f.id;
    api('/api/admin/puzzle', body).then(function (r) {
      if (!r.ok) { Q.haptic('error'); toast(r.message); return; }
      Q.haptic('success');
      toast('Saqlandi');
      A.list = null;
      if (f.id) loadStat(r.id); else open('adm-puzzles');
    });
  }

  function addAnswer(v) {
    var key = v.toLowerCase();
    if (A.form.answers.some(function (a) { return a.toLowerCase() === key; })) return false;
    A.form.answers.push(v);
    return true;
  }

  function preview() {
    var f = A.form;
    var bg = document.createElement('div');
    bg.className = 'sheet-bg';
    bg.innerHTML = '<div class="sheet pop" style="max-height:90vh;overflow:auto">' +
      '<div class="between"><span class="chip dark">' + esc(SLOTS[f.slot].kind) + ' · ' + f.points + ' ball</span><span class="chip">' + esc(f.opens) + '</span></div>' +
      '<div class="card peach lg" style="gap:12px"><div style="font-size:24px;font-weight:500;line-height:1.15">' + esc(f.title || 'Sarlavha') + '</div>' +
      (f.image ? '<img class="puzzle-img" src="' + esc(f.image) + '" alt="">' : '') +
      '<p class="body-text">' + esc(f.text || 'Jumboq matni…') + '</p></div>' +
      '<button class="soft-btn" data-cancel>Yopish</button></div>';
    document.body.appendChild(bg);
    bg.addEventListener('click', function (e) { if (e.target === bg || e.target.closest('[data-cancel]')) bg.remove(); });
  }

  function textSheet(title, placeholder, value, onSave, multi) {
    var bg = document.createElement('div');
    bg.className = 'sheet-bg';
    bg.innerHTML = '<div class="sheet pop"><div style="font-size:22px;font-weight:500">' + esc(title) + '</div>' +
      (multi ? '<textarea rows="3" placeholder="' + esc(placeholder) + '">' + esc(value) + '</textarea>'
        : '<input placeholder="' + esc(placeholder) + '" value="' + esc(value) + '">') +
      '<button class="pill-btn" data-save>Saqlash<span class="arrow">' + I.check + '</span></button>' +
      '<button class="soft-btn" data-cancel>Bekor qilish</button></div>';
    document.body.appendChild(bg);
    var input = bg.querySelector('input,textarea');
    input.focus();
    bg.addEventListener('click', function (e) {
      if (e.target === bg || e.target.closest('[data-cancel]')) bg.remove();
      if (e.target.closest('[data-save]')) onSave(input.value.trim(), function () { bg.remove(); });
    });
  }

  function choiceSheet(title, options, current, onPick) {
    var bg = document.createElement('div');
    bg.className = 'sheet-bg';
    bg.innerHTML = '<div class="sheet pop"><div style="font-size:22px;font-weight:500">' + esc(title) + '</div>' +
      '<div class="card white list">' + options.map(function (o) {
        var on = o[0] === current;
        return '<button class="lrow tapable" data-v="' + esc(o[0]) + '" style="width:100%;background:none;border-left:0;border-right:0;border-top:0;text-align:left;font-weight:' + (on ? 700 : 500) + '">' +
          '<span class="grow">' + esc(o[1]) + '</span>' + (on ? I.check : '') + '</button>';
      }).join('') + '</div><button class="soft-btn" data-cancel>Bekor qilish</button></div>';
    document.body.appendChild(bg);
    bg.addEventListener('click', function (e) {
      var item = e.target.closest('[data-v]');
      if (item) { bg.remove(); onPick(+item.dataset.v); return; }
      if (e.target === bg || e.target.closest('[data-cancel]')) bg.remove();
    });
  }

  function saveSetting(data, note) {
    return api('/api/admin/settings', data).then(function (r) {
      if (!r.ok) { toast(r.message); loadSettings(); return; }
      if (r.rescored) toast('Saqlandi · ballar qayta sanaldi');
      else if (note) toast(note);
      loadSettings();
    });
  }

  function sendBroadcast(test) {
    var m = A.msg;
    var box = document.querySelector('[data-m="text"]');
    if (box) m.text = box.value;
    if (!m.text.trim() && !m.image) { toast('Xabar matnini yozing.'); return; }
    var go = function () {
      api('/api/admin/broadcast', { segment: m.segment, text: m.text, image: m.image, play: m.play, buttons: m.buttons || '', test: !!test }).then(function (r) {
        if (!r.ok) { toast(r.message); return; }
        A.job = r.job;
        if (!test) { m.text = ''; m.image = ''; m.buttons = ''; }
        Q.haptic('success');
        rerender();
        pollJob();
      });
    };
    if (test) { go(); return; }
    var count = 0;
    (A.aud || []).forEach(function (a) { if (a.key === m.segment) count = a.count; });
    Q.confirmBox(num(count) + " kishiga e'lon yuborilsinmi?").then(function (ok) { if (ok) go(); });
  }

  var stepLimits = { day: [1, 31], points: [0, 100], game_days: [1, 31], game_top: [1, 1000], game_bonus: [0, 100], game_hint_penalty: [0, 100] };

  // ---------------------------------------------------------------- hodisalar
  Q.app.addEventListener('input', function (e) {
    var t = e.target;
    if (t.dataset.f && A.form) A.form[t.dataset.f] = t.value;
    if (t.dataset.m) A.msg[t.dataset.m] = t.value;
    if (t.dataset.t && A.text) A.text[t.dataset.t === 'text' ? 'text' : 'buttons_text'] = t.value;
  });

  Q.app.addEventListener('change', function (e) {
    var t = e.target;
    if (t.dataset.f && A.form) {
      A.form[t.dataset.f] = t.value;
      if (t.dataset.f === 'opens' || t.dataset.f === 'closes') { autoNextDay(); rerender(); }
    }
    if (t.dataset.s && A.set) {
      var data = {};
      data[t.dataset.s] = t.value;
      saveSetting(data, 'Saqlandi');
    }
  });

  Q.app.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && e.target.id === 'adm-ans') { e.preventDefault(); clickAdd(); }
  });

  function autoNextDay() {
    var f = A.form;
    if (f.opens && f.closes) f.closes_next_day = f.closes <= f.opens;
  }

  function clickAdd() {
    var input = document.getElementById('adm-ans');
    var v = input ? input.value.trim() : '';
    if (!v) { if (input) input.focus(); return; }
    if (!addAnswer(v)) toast('Bu javob allaqachon bor.');
    rerender();
    var again = document.getElementById('adm-ans');
    if (again) again.focus();
  }

  Q.app.addEventListener('click', function (e) {
    var el = e.target.closest('[data-a]');
    if (!el || S.screen.indexOf('adm') !== 0) return;
    var f = A.form, a = el.dataset.a;
    Q.tap();
    switch (a) {
      case 'exit': Q.go('home'); break;
      case 'tab': open(el.dataset.to); break;
      case 'back': back(); break;
      case 'new': newPuzzle(); break;
      case 'stat': loadStat(el.dataset.id); break;
      case 'edit': editPuzzle(); break;
      case 'jump':
        var target = document.getElementById('adm-day-' + el.dataset.d);
        if (target) target.scrollIntoView({ behavior: 'smooth' }); else toast(el.dataset.d + "-kunga jumboq yo'q");
        break;
      case 'import':
        pickFile('application/json,.json', function (file) {
          if (file.size > 2000000) { toast('Fayl 2 MB dan katta.'); return; }
          file.text().then(function (text) {
            raw('/api/admin/import', text, 'application/json').then(function (r) {
              if (!r.ok) { Q.haptic('error'); toast(r.message); return; }
              Q.haptic('success');
              toast('Yuklandi: ' + r.added + ' ta yangi, ' + r.updated + ' ta yangilandi');
              loadList();
            });
          });
        });
        break;
      case 'export':
        api('/api/admin/export', {}).then(function (r) { toast(r.ok ? 'Fayl botga yuborildi (' + r.total + " o'yinchi)" : r.message); });
        break;

      // forma
      case 'slot':
        var d = SLOTS[el.dataset.s];
        f.slot = el.dataset.s; f.points = d.points; f.opens = d.opens; f.closes = d.closes; f.closes_next_day = d.next;
        rerender();
        break;
      case 'step':
        var k = el.dataset.k, lim = stepLimits[k], delta = +el.dataset.d;
        if (S.screen === 'adm-form') {
          f[k] = Math.min(lim[1], Math.max(lim[0], (+f[k] || 0) + delta));
          rerender();
        } else if (A.set) {
          var cur = +A.set.values[k] || 0;
          var next = Math.min(lim[1], Math.max(lim[0], cur + delta));
          if (next === cur) return;
          A.set.values[k] = String(next);
          rerender();
          clearTimeout(A.stepTimer);
          A.stepTimer = setTimeout(function () { var data = {}; data[k] = next; saveSetting(data); }, 700);
        }
        break;
      case 'next-day': f.closes_next_day = !f.closes_next_day; rerender(); break;
      case 'img': uploadImage(function (url) { f.image = url; rerender(); }); break;
      case 'img-del': f.image = ''; rerender(); break;
      case 'ans-add': clickAdd(); break;
      case 'ans-del': f.answers.splice(+el.dataset.i, 1); rerender(); break;
      case 'save': savePuzzle(); break;
      case 'preview': preview(); break;
      case 'delete':
        Q.confirmBox("Jumboq o'chirilsinmi?").then(function (ok) {
          if (!ok) return;
          api('/api/admin/puzzle/' + f.id + '/delete', {}).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            toast("O'chirildi");
            open('adm-puzzles');
          });
        });
        break;

      // statistika
      case 'accept':
        var w = A.stat.wrong[+el.dataset.i], pid = A.stat.puzzle.id;
        Q.confirmBox('«' + w.answer + "» to'g'ri deb qabul qilinsinmi? " + w.count + ' kishining bali qayta sanaladi.').then(function (ok) {
          if (!ok) return;
          api('/api/admin/puzzle/' + pid + '/accept', { answer: w.answer }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            Q.haptic('success');
            toast("Qabul qilindi: +" + r.added + " to'g'ri javob");
            loadStat(pid);
          });
        });
        break;

      // e'lon
      case 'seg': A.msg.segment = el.dataset.k; rerender(); break;
      case 'msg-play': A.msg.play = !A.msg.play; rerender(); break;
      case 'msg-img': uploadImage(function (url) { A.msg.image = url; rerender(); }); break;
      case 'msg-img-del': A.msg.image = ''; rerender(); break;
      case 'send': sendBroadcast(false); break;
      case 'send-test': sendBroadcast(true); break;

      // sozlamalar
      case 'bot-toggle':
        var on = !A.set.bot_enabled;
        Q.confirmBox(on ? 'Bot hamma uchun yoqilsinmi?' : "Bot o'chirilsinmi? Faqat adminlar foydalana oladi.").then(function (ok) {
          if (ok) saveSetting({ bot_enabled: on }, on ? 'Bot yoqildi' : "Bot o'chirildi");
        });
        break;
      case 'phone-toggle':
        var need = !A.set.need_phone;
        Q.confirmBox(need ? "O'ynash uchun telefon raqam so'ralsinmi?"
          : "Telefon raqam so'ralmasin? Kanalga obuna bo'lgan har kim darhol o'ynay oladi (g'oliblarning raqamini keyin o'zingiz so'raysiz).").then(function (ok) {
          if (ok) saveSetting({ need_phone: need }, need ? "Raqam so'raladi" : "Raqam so'ralmaydi");
        });
        break;
      case 'export-users':
        api('/api/admin/export-users', {}).then(function (r) { toast(r.ok ? 'Fayl botga yuborildi (' + num(r.total) + ' kishi)' : r.message); });
        break;
      case 'go-texts': open('adm-texts'); break;
      case 'go-winners': open('adm-winners'); break;
      case 'win-f': A.winFilter = el.dataset.f; rerender(); break;
      case 'wchat': openWChat(+el.dataset.id); break;
      case 'wchat-send': (function () {
        var t = document.getElementById('wmsg'), v = t ? t.value.trim() : '';
        if (!v) { toast('Xabarni yozing'); return; }
        el.disabled = true;
        api('/api/admin/wchat/' + A.wcId, { text: v }).then(function (r) {
          el.disabled = false;
          if (!r.ok) { toast(r.message); return; }
          A.wc.items = r.items; rerender(); toast('Yuborildi'); window.scrollTo(0, document.body.scrollHeight);
        });
      })(); break;
      case 'wbulk-toggle': A.wbulk = !A.wbulk; rerender(); break;
      case 'wbulk-send': (function () {
        var t = document.getElementById('wbulk'), v = t ? t.value.trim() : '';
        if (!v) { toast('Xabarni yozing'); return; }
        var f = A.winFilter || 'all';
        var ids = A.win.items.filter(function (w) { return f === 'all' || (f === 'no' ? !w.address : !!w.address); }).map(function (w) { return w.id; });
        Q.confirmBox(ids.length + ' kishiga yuborilsinmi?').then(function (ok) {
          if (!ok) return;
          el.disabled = true;
          api('/api/admin/wsend', { ids: ids, text: v }).then(function (r) {
            el.disabled = false;
            if (!r.ok) { toast(r.message); return; }
            toast(r.sent + ' / ' + r.total + ' kishiga yetdi'); A.wbulk = false; open('adm-winners');
          });
        });
      })(); break;
      case 'go-admins': open('adm-admins'); break;
      case 'text': openText(el.dataset.k); break;
      case 'tg-ref_requires_sub':
      case 'tg-notify_new_users':
        var tk = a.slice(3), tv = {};
        tv[tk] = !A.bot.toggles[tk];
        A.bot.toggles[tk] = tv[tk];
        rerender();
        saveBot(tv, 'Saqlandi');
        break;
      case 'go-log':
        textSheet('Log kanal', '@kanal yoki -100… ID (bo\'sh — o\'chirish)', '', function (v, close) {
          if (!v) {
            api('/api/admin/log-chat/delete', {}).then(function (r) { close(); toast(r.ok ? 'Log kanal o\'chirildi' : r.message); loadBot(); });
            return;
          }
          api('/api/admin/log-chat', { ref: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); toast('Ulandi: ' + r.title); loadBot();
          });
        });
        break;
      case 'go-support':
        textSheet('Qo\'llab-quvvatlash', '@username (bo\'sh — tugma yashiriladi)', A.set.values.support_username ? '@' + A.set.values.support_username : '', function (v, close) {
          api('/api/admin/settings', { support_username: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); toast(v ? 'Saqlandi' : 'Tugma yashirildi'); loadSettings();
          });
        });
        break;
      case 'go-interval':
        choiceSheet('Excel qanchalik tez-tez yuborilsin?', A.bot.intervals.map(function (i) { return [i.value, i.label]; }), A.bot.export_interval, function (v) {
          saveBot({ export_interval: v }, 'Saqlandi');
        });
        break;
      case 'adm-add':
        textSheet("Admin qo'shish", 'Telegram ID (masalan 123456789)', '', function (v, close) {
          api('/api/admin/admins', { id: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); toast('Admin qilindi: ' + r.name); loadBot();
          });
        });
        break;
      case 'adm-del':
        Q.confirmBox('Adminlikdan olinsinmi?').then(function (ok) {
          if (!ok) return;
          api('/api/admin/admins/' + el.dataset.id + '/delete', {}).then(function (r) { if (!r.ok) toast(r.message); loadBot(); });
        });
        break;

      // matn tahrirlash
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
          if (!r.ok) { Q.haptic('error'); toast(r.message); return; }
          Q.haptic('success');
          toast(r.note ? 'Saqlandi. ' + r.note : 'Saqlandi');
          openText(tx.key);
        });
        break;
      case 'tx-preview':
        api('/api/admin/text/' + A.text.key + '/preview', {}).then(function (r) { toast(r.ok ? 'Botga yuborildi — chatni oching' : r.message); });
        break;
      case 'tx-reset':
        Q.confirmBox('Matn, rasm va tugmalar standart holatga qaytarilsinmi?').then(function (ok) {
          if (!ok) return;
          api('/api/admin/text/' + A.text.key + '/reset', {}).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            toast('Standart holat tiklandi'); openText(A.text.key);
          });
        });
        break;
      case 'bloggers':
        textSheet('Bloggerlar', 'Telegram ID raqamlari, vergul bilan', A.set.bloggers.join(', '), function (v, close) {
          api('/api/admin/settings', { bloggers: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); toast('Saqlandi'); loadSettings();
          });
        }, true);
        break;
      case 'ch-add':
        textSheet("Kanal qo'shish", '@kanal yoki https://t.me/kanal', '', function (v, close) {
          if (!v) return;
          api('/api/admin/channel', { ref: v }).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            close(); toast('Qo\'shildi: ' + r.title); loadSettings();
          });
        });
        break;
      case 'ch-del':
        Q.confirmBox("Kanal majburiy obunadan olib tashlansinmi?").then(function (ok) {
          if (!ok) return;
          api('/api/admin/channel/' + el.dataset.id + '/delete', {}).then(function (r) {
            if (!r.ok) { toast(r.message); return; }
            loadSettings();
          });
        });
        break;
    }
  });

  // ----------------------------------------------------------------- eksport
  window.AqlAdmin = {
    open: open,
    back: back,
    inner: function () { return ['adm-form', 'adm-stat', 'adm-texts', 'adm-text', 'adm-admins', 'adm-winners', 'adm-wchat'].indexOf(S.screen) >= 0; },
    render: function () {
      switch (S.screen) {
        case 'adm-puzzles': return screenPuzzles();
        case 'adm-form': return A.form ? screenForm() : screenPuzzles();
        case 'adm-stat': return screenStat();
        case 'adm-send': return screenSend();
        case 'adm-settings': return screenSettings();
        case 'adm-texts': return screenTexts();
        case 'adm-text': return screenText();
        case 'adm-admins': return screenAdmins();
        case 'adm-winners': return screenWinners();
        case 'adm-wchat': return screenWChat();
        default: return screenHome();
      }
    }
  };
})();
