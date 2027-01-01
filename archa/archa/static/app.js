/* Mening Yangi yil archam — Mini App */
(() => {
  'use strict';
  const tg = window.Telegram && window.Telegram.WebApp;
  const qs = new URLSearchParams(location.search);
  const $app = document.getElementById('app');
  const IMG = '/static/img/';
  const TREE_RATIO = 1240 / 1080;
  const TH = IMG + 'themes/';
  const THEME_V = 8;
  const DEFAULT_THEME = { bg: 'xona', tree: 'klassik' };

  let S = null;          // /api/state javobi
  let themeMeta = { trees: {} };   // themes.json: har bir archa uchun o'yinchoq joylari va uchi
  let target = null;     // kimning archasi ochilgan (t=...)
  let timer = null;
  let justHung = null;
  let sceneRO = null;       // bosh sahifa sahnasi o'lchamini kuzatuvchi
  let giftMode = false;     // botda yo'q do'stga oldindan tilak yozish
  let groupCode = null;     // jamoaviy tilak havolasi (j + 12 hex)
  let giftCode = null;      // ochilgan sovg'a havolasi (g + 12 hex)   // yangi osilgan tilak (animatsiya uchun)

  // ------------------------------------------------------------------ yordamchilar
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const h = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
  const haptic = (kind = 'light') => { try { tg.HapticFeedback.impactOccurred(kind); } catch (_) {} };
  if (window.ArchaFX) ArchaFX.haptic = () => haptic('light');
  const notify = (kind) => { try { tg.HapticFeedback.notificationOccurred(kind); } catch (_) {} };
  const sum = (n) => Number(n).toLocaleString('ru-RU').replace(/,/g, ' ') + " so'm";
  // chegirma: serverdagi discounted() bilan bir xil — 500 so'mga yaxlitlanadi, kamida 1000
  const salePct = () => (S && S.sale && (!S.sale.until || new Date(S.sale.until).getTime() > Date.now() + clockSkew) ? S.sale.pct : 0);
  const salePrice = (uzs) => { const p = salePct(); return p ? Math.max(1000, Math.round(uzs * (100 - p) / 100 / 500) * 500) : uzs; };
  const kSom = (n) => (n % 1000 ? (n / 1000).toFixed(1) : n / 1000) + 'K';
  const track = (event, kind) => { api('POST', '/api/track', { event, kind: kind || '' }).catch(() => {}); };
  function agoText(iso) {
    const m = Math.max(1, Math.round((Date.now() + clockSkew - new Date(iso).getTime()) / 60000));
    return m < 60 ? m + ' daqiqa oldin' : m < 1440 ? Math.round(m / 60) + ' soat oldin' : Math.round(m / 1440) + ' kun oldin';
  }
  function saleLeft() {
    if (!S.sale || !S.sale.until) return '';
    const ms = new Date(S.sale.until).getTime() - Date.now() - clockSkew;
    if (ms <= 0) return '';
    const h = Math.floor(ms / 3600000), m = Math.floor(ms / 60000) % 60, sec = Math.floor(ms / 1000) % 60;
    return (h >= 24 ? Math.floor(h / 24) + ' kun ' : '') + pad(h % 24) + ':' + pad(m) + ':' + pad(sec);
  }

  function toast(text) {
    const el = document.getElementById('toast');
    el.textContent = text;
    el.classList.add('show');
    clearTimeout(toast.t);
    toast.t = setTimeout(() => el.classList.remove('show'), 2600);
  }

  function authHeader() {
    if (tg && tg.initData) return 'tma ' + tg.initData;
    const dev = qs.get('dev');
    if (dev) return 'dev ' + dev + ':' + (qs.get('name') || 'Mehmon');
    return '';
  }

  // Server bir lahza band bo'lsa (502/503/504 yoki tarmoq uzilishi) so'rov o'zi qayta yuboriladi.
  // POST faqat 502/503 da qaytariladi — bunda so'rov serverga yetmagan, ikki marta bajarilmaydi.
  async function api(method, path, body) {
    const waits = path === '/api/ping' ? [] : [800, 1800, 3500, 6000];
    for (let i = 0; ; i++) {
      let res = null;
      try {
        res = await fetch(path, {
          method,
          headers: { 'Content-Type': 'application/json', Authorization: authHeader() },
          body: body ? JSON.stringify(body) : undefined,
        });
      } catch (_) { res = null; }
      const busy = !res ? method === 'GET' : (res.status === 502 || res.status === 503 || (res.status === 504 && method === 'GET'));
      if (busy && i < waits.length) { await new Promise((r) => setTimeout(r, waits[i])); continue; }
      if (!res) return { ok: false, code: 'net', message: "Internet bilan aloqa yo'q. Qayta urinib ko'ring." };
      try { return await res.json(); } catch (_) {
        return { ok: false, code: 'busy', message: "Hozir juda ko'p odam kirdi. Bir necha soniyadan keyin qayta urinib ko'ring." };
      }
    }
  }

  // «Hozir onlayn»: ilova ko'rinib turganda daqiqasiga bitta yengil signal (orqa fonda — jim)
  const ping = () => { if (!document.hidden && authHeader()) api('POST', '/api/ping'); };
  setInterval(ping, 60000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) ping(); });

  function startParam() {
    const fromQuery = qs.get('t');
    if (fromQuery && /^\d+$/.test(fromQuery)) return fromQuery;
    const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    if (sp && /^t\d+$/.test(sp)) return sp.slice(1);
    return null;
  }

  function giftParam() {
    const fromQuery = qs.get('g');
    if (fromQuery && /^g[0-9a-f]{12}$/.test(fromQuery)) return fromQuery;
    const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    return sp && /^g[0-9a-f]{12}$/.test(sp) ? sp : null;
  }

  // Post sovg'asi havolasi: startapp=p1a2b3c4d — bosgan har kimga bitta premium o'yinchoq
  function promoParam() {
    const fromQuery = qs.get('p');
    if (fromQuery && /^p[0-9a-f]{8}$/.test(fromQuery)) return fromQuery;
    const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    return sp && /^p[0-9a-f]{8}$/.test(sp) ? sp : null;
  }
  let promoCode = promoParam();
  function cardParam() {
    const fromQuery = qs.get('q');
    if (fromQuery && /^q[0-9a-f]{8}$/.test(fromQuery)) return fromQuery;
    const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    return sp && /^q[0-9a-f]{8}$/.test(sp) ? sp : null;
  }
  let cardCode = cardParam();

  function groupParam() {
    const fromQuery = qs.get('j');
    if (fromQuery && /^j[0-9a-f]{12}$/.test(fromQuery)) return fromQuery;
    const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    return sp && /^j[0-9a-f]{12}$/.test(sp) ? sp : null;
  }

  function wantAdmin() {
    const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    return qs.get('admin') === '1' || sp === 'admin';
  }

  // Bot shaxsiy xabar yubora olishi uchun ruxsat (Mini App to'g'ridan-to'g'ri ochilganda kerak)
  function askWriteAccess() {
    try {
      if (tg && tg.requestWriteAccess && tg.isVersionAtLeast && tg.isVersionAtLeast('6.9') && !askWriteAccess.done) {
        askWriteAccess.done = true;
        tg.requestWriteAccess();
      }
    } catch (_) {}
  }

  // Tilak yozishdan oldin: bot foydalanuvchiga xabar yoza olishi shart (ruxsat yoki /start)
  async function ensureWrite(owner, after, why) {
    const r = await api('POST', '/api/write-access', { owner });
    if (r.ok || r.code !== 'start') return true;
    const granted = await new Promise((res) => {
      try {
        if (tg && tg.requestWriteAccess && tg.isVersionAtLeast && tg.isVersionAtLeast('6.9')) {
          return tg.requestWriteAccess((ok) => res(!!ok));
        }
      } catch (_) {}
      res(false);
    });
    if (granted) {
      const r2 = await api('POST', '/api/write-access', { owner, fresh: true });
      if (r2.ok) return true;
    }
    startSheet(owner, r.link, after, why);
    return false;
  }

  const SANTA_WHY = "Secret Santa uchun bot sizga xabar yubora olishi kerak — taqdir tanlaganda, Santangiz yozganda va sovg'a kelganda shu yerdan xabar beramiz.";
  function startSheet(owner, link, after, why) {
    const bg = sheet(`<div class="center" style="font-size:44px">🤖</div>
      <h3 class="center" style="margin:6px 0 8px">Botga ruxsat bering</h3>
      <p class="muted center" style="margin:0 0 16px">${why || "Tilak yozish uchun bot sizga xabar yubora olishi kerak — archa ochilganda va tilagingiz haqida shu yerdan xabar beramiz."}</p>
      <button class="btn ruby" data-allow>✅ Ruxsat berish</button>
      ${link ? '<button class="btn ghost" data-bot style="margin-top:8px">🤖 Botni ochib, Start bosish</button>' : ''}
      <button class="link" data-again style="margin-top:6px">Start bosdim — davom etish</button>`);
    const go = async () => {
      const r = await api('POST', '/api/write-access', { owner, fresh: true });
      if (r.ok) { bg.remove(); (after || wishForm)(); } else toast('Hali ruxsat yo\'q — «Ruxsat berish» yoki botda Start bosing');
    };
    bg.querySelector('[data-allow]').onclick = () => {
      try {
        if (tg && tg.requestWriteAccess && tg.isVersionAtLeast('6.9')) return tg.requestWriteAccess((ok) => (ok ? go() : null));
      } catch (_) {}
      if (link) openLink(link);
    };
    const b = bg.querySelector('[data-bot]');
    if (b) b.onclick = () => openLink(link);
    bg.querySelector('[data-again]').onclick = go;
  }

  // Havolani ulashish: imkon bo'lsa bot nomidan «tayyor xabar» (shareMessage) — Telegram klonlari (iMe va b.)
  // t.me havolasini o'z domeniga almashtira olmaydi; bo'lmasa — oddiy t.me/share/url
  async function shareLink(link, text) {
    if (tg && tg.shareMessage && tg.isVersionAtLeast && tg.isVersionAtLeast('8.0') && /^https:\/\/t\.me\//.test(link)) {
      const r = await api('POST', '/api/share/link', { link, text });
      if (r.ok && r.id) {
        try { tg.shareMessage(r.id, (sent) => { if (sent) toast('Yuborildi 🎁'); }); return; } catch (_) {}
      }
    }
    openLink('https://t.me/share/url?url=' + encodeURIComponent(link) + '&text=' + encodeURIComponent(text));
  }

  function openLink(url) {
    if (tg && /^https:\/\/t\.me\//.test(url)) tg.openTelegramLink(url);
    else if (tg) tg.openLink(url);
    else window.open(url, '_blank');
  }

  // Telegram sarlavhasi rangi: archa sahnasi tepasi bilan bir xil — sahna «yopishtirilgan rasm»dek ajralmaydi
  const BASE_COLOR = '#07151a';
  let headerColor = '';
  function setHeader(color) {
    if (color === headerColor) return;
    headerColor = color;
    try { tg.setHeaderColor(color); } catch (_) {}
  }
  let headerScroll = null;
  function matchHeader(tree, bgId) {
    const top = (themeMeta.bgtop || {})[bgId];
    if (!top) return;
    tree.style.setProperty('--top', top);
    const onScroll = () => setHeader(window.scrollY > tree.offsetHeight * 0.55 ? BASE_COLOR : top);
    if (headerScroll) window.removeEventListener('scroll', headerScroll);
    headerScroll = onScroll;
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }

  function setMain(html) {
    clearInterval(timer);
    if (headerScroll) { window.removeEventListener('scroll', headerScroll); headerScroll = null; }
    setHeader(BASE_COLOR);
    document.body.classList.remove('quiet', 'home-on', 'tabs-on');
    if (sceneRO) { sceneRO.disconnect(); sceneRO = null; }
    $app.innerHTML = '';
    const el = h(html);
    $app.appendChild(el);
    window.scrollTo(0, 0);
    return el;
  }

  // ------------------------------------------------------------------ vaqt
  let clockSkew = 0;
  function countdownParts() {
    const ms = Math.max(0, new Date(S.openAt).getTime() - (Date.now() + clockSkew));
    const s = Math.floor(ms / 1000);
    return { d: Math.floor(s / 86400), h: Math.floor((s % 86400) / 3600), m: Math.floor((s % 3600) / 60), s: s % 60, done: ms === 0 };
  }
  const pad = (n) => String(n).padStart(2, '0');
  function countdownHtml() {
    const c = countdownParts();
    return `<div class="count" data-count>
      ${[['d', 'kun'], ['h', 'soat'], ['m', 'daqiqa'], ['s', 'soniya']].map(([k, l]) =>
        `<div class="glass"><b data-k="${k}">${pad(c[k])}</b><small>${l}</small></div>`).join('')}
    </div>`;
  }
  function tickCountdown(root) {
    const box = root.querySelector('[data-count]');
    if (!box) return;
    timer = setInterval(() => {
      const c = countdownParts();
      if (c.done) { clearInterval(timer); load(); return; }
      for (const k of ['d', 'h', 'm', 's']) box.querySelector(`[data-k="${k}"]`).textContent = pad(c[k]);
    }, 1000);
  }

  // ------------------------------------------------------------------ archa chizish
  // Muzlagan o'yinchoq: rangi ko'rinadi, ustida qirov qatlami (matn baribir yopiq)
  const frosted = (o, opened) => !o.premium && !opened && !o.open && !o.mine;
  // Romantik bezaklar: uzunchoq (180x360), archada o'z animatsiyasi bilan qimirlaydi
  const ROM = ['atirgul', 'maktub', 'medalyon', 'uzuk', 'ikkimiz', 'kaptar'];
  const isRom = (k) => ROM.includes(k);
  function romFx(o) {
    const st = [[30, 30], [62, 55], [40, 78]].map(([x, y], i) => `<i class="r-st" style="left:${x + rand(o.id, 10 + i) * 10 - 5}%;top:${y}%;animation-delay:${(i * 0.6 + rand(o.id, 9)).toFixed(2)}s"></i>`).join('');
    const three = (cls, txt) => [0, 1, 2].map((i) => `<i class="${cls}" style="left:${28 + i * 22}%;animation-delay:${(i * 1.1 + rand(o.id, 11) * 0.5).toFixed(2)}s">${txt}</i>`).join('');
    const kind = o.kind === 'atirgul' ? three('r-pet', '') : o.kind === 'maktub' || o.kind === 'ikkimiz' ? three('r-hrt', '♥') : o.kind === 'kaptar' ? three('r-fth', '') + '<i class="r-hrt r-mid">♥</i>' : o.kind === 'uzuk' ? '<i class="r-flash"></i>' : '';
    return `<i class="r-shine" style="--m:url(${IMG}ball-${o.kind}.png?v=3)"></i>${st}${kind}`;
  }

  // themes.json dagi joylar tartibi — to'ldirish tartibi: har qanday sonda o'yinchoqlar archaga tekis tarqaladi.
  // Yulduz o'yinchoq eng yuqoridagi bo'sh joyni oladi.
  const themeOf = (view) => ({ ...DEFAULT_THEME, ...((view && view.theme) || {}) });
  // Admin yuklagan bezaklar /themes/ dan, o'rnatilganlar /static/img/themes/ dan
  let SRC = {};
  const thImg = (part, id, small) => `${SRC[part + ':' + id] || TH}${part}-${id}${small ? '-s' : ''}.webp?v=${THEME_V}`;
  function mergeCustom(cat) {
    SRC = {};
    themeMeta.bgtop = themeMeta.bgtop || {};
    for (const [part, items] of Object.entries((cat && cat.themes) || {})) {
      for (const it of items) {
        if (!it.src) continue;
        SRC[part + ':' + it.id] = it.src;
        if (it.meta) themeMeta.trees[it.id] = it.meta;
        if (it.top) themeMeta.bgtop[it.id] = it.top;
      }
    }
  }
  const slotsOf = (treeId) => (themeMeta.trees[treeId] || { slots: [] }).slots;
  // Archa sig'imi: shuncha o'yinchoq ko'rinadi. Joy yetmasa — avval o'zingizniki, keyin premium, keyin birinchilar.
  const capOf = (treeId) => {
    const it = (((S.catalog || {}).themes || {}).tree || []).find((x) => x.id === treeId);
    const n = slotsOf(treeId).length;
    return it && it.cap ? Math.min(it.cap, n) : n;
  };
  const shownOrn = (list, cap) => (list.length <= cap ? list
    : [...list].sort((a, b) => (!!b.mine - !!a.mine) || (!!b.premium - !!a.premium) || a.id - b.id).slice(0, cap));
  const placedOf = (view) => {
    const tid = themeOf(view).tree, cap = capOf(tid);
    return assignSlots(shownOrn(ornList(view), cap), slotsOf(tid).slice(0, cap));
  };
  function assignSlots(ornaments, slots) {
    const free = slots.map((_, i) => i);
    const take = (yulduz) => {
      if (!free.length) return undefined;
      let k = 0;
      if (yulduz) free.forEach((s, i) => { if (slots[s].y < slots[free[k]].y) k = i; });
      return free.splice(k, 1)[0];
    };
    const res = [];
    for (const o of [...ornaments].sort((a, b) => a.id - b.id)) {
      const idx = take(o.kind === 'yulduz');
      if (idx === undefined) break;
      res.push({ o, slot: slots[idx] });
    }
    return res;
  }

  // Har bir o'yinchoq: archa shoxiga ip bilan osilgan (shox — haqiqiy 3D render), ip tepasidan tebranadi.
  const rand = (id, k) => { const x = Math.sin(id * 9301 + k * 49297) * 233280; return x - Math.floor(x); };

  // Bo'sh archa: o'yinchoqlar o'rnida xira «kutayotgan» o'yinchoqlar — bosilsa, havola yuboriladi
  const GHOSTS = ['red', 'gold', 'blue', 'kristall', 'naqsh', 'yurak', 'qor'];
  const ornList = (view) => (view.ghosts ? GHOSTS.map((k, i) => ({ id: -1 - i, kind: k, ghost: true })) : view.ornaments);

  function treeHtml(view, opened) {
    const th = themeOf(view);
    const placed = placedOf(view);
    const extra = view.ghosts ? 0 : view.ornaments.length - placed.length;
    const tip = (themeMeta.trees[th.tree] || { tip: 0.06 }).tip;
    const balls = placed.map(({ o, slot }, i) => {
        const amp = (1.6 + rand(o.id, 2) * 1.6).toFixed(2);
        const dur = (3.2 + rand(o.id, 3) * 2.2).toFixed(2);
        const ice = !o.ghost && !isRom(o.kind) && frosted(o, opened);
        return `<button class="orn ${o.ghost ? 'ghost' : ''} ${o.mine ? 'mine' : ''} ${justHung === o.id ? 'new' : ''} ${o.kind === 'yulduz' ? 'star' : ''} ${(o.perks || []).includes('shine') ? 'shine' : ''} ${o.premium && !view.isMine && !isRom(o.kind) ? 'prem' : ''} ${isRom(o.kind) ? 'rom k-' + o.kind : ''} ${o.premium && !o.ghost && !view.isMine ? 'big' : ''}" data-i="${i}" data-id="${o.id}">
          <span class="hang" style="--m:${(0.8 + rand(o.id, 7) * 0.4).toFixed(2)}"><span class="swing" style="--a:${amp}deg;animation-duration:${dur}s;animation-delay:-${(rand(o.id, 4) * 4).toFixed(2)}s">
            <i class="thread"></i>
            <span class="ball ${ice ? 'ice' : ''}"><img src="${IMG}ball-${o.kind}.png?v=3" alt="">${ice ? `<img class="frost" src="${IMG}ball-frost.png?v=3" alt="">` : ''}${isRom(o.kind) && !o.ghost ? romFx(o) : ''}
            ${o.riddle && view.isMine && !o.open ? `<span class="charm"><i></i><img src="${IMG}lock.png?v=7" alt=""></span>` : ''}</span>
          </span></span>
        </button>`;
    });
    return `<div class="tree ${opened ? 'open' : ''}" data-tree data-style="${th.tree}">
      <img class="t-bg" src="${thImg('bg', th.bg)}" alt="">
      ${bgFx(th.bg)}
      <div class="t-stage">
        <div class="glow" style="top:${(tip * 100 - 7).toFixed(1)}%"></div>
        <img class="t-tree" src="${thImg('tree', th.tree)}" alt="">
        <div class="sparks" data-sparks></div>
        ${garlandHtml(view)}
        ${balls.join('')}
        ${boxesHtml(view)}
      </div>
      ${extra > 0 && !view.isMine ? `<div class="more">+${extra} ta o'yinchoq</div>` : ''}
    </div>`;
  }

  function layoutTree(root, view) {
    const tree = root.querySelector('[data-tree]');
    if (!tree) return;
    const th = themeOf(view);
    const placed = placedOf(view);
    if (tree.matches('.screen > .tree:first-child')) matchHeader(tree, th.bg);
    const mask = treeMask(th.tree, () => { place(); sparkle(tree, mask, th.tree); });
    sparkle(tree, mask, th.tree);
    const place = () => {
      const W = tree.clientWidth;
      const H = W * TREE_RATIO;
      tree.querySelectorAll('.orn').forEach((btn) => {
        const { o, slot } = placed[Number(btn.dataset.i)];
        const star = o.kind === 'yulduz', rom = isRom(o.kind);
        const w = Math.max(22 * Math.min(1, H / 470), slot.r * H * 2 * (star ? 1.3 : rom ? 1.35 : 1.0));   // kichik archada (bezash rejimi) sharlar ham kichrayadi
        const hgt = w * (star ? 1 : rom ? 2 : 175 / 150);
        // ip tepasi (ilmoq) archa konturi ichida bo'lsin — chekkada ip havoda osilib qolmasin
        let thread = w * (rom ? 0.2 + rand(o.id, 5) * 0.2 : 0.45 + rand(o.id, 5) * 0.3);
        const capY = slot.y * H - (star ? hgt / 2 : rom ? hgt * 0.45 : hgt - w / 2);
        while (thread > w * 0.22 && maskAt(mask, slot.x, (capY - thread) / H) < 0.75) thread -= w * 0.05;
        const top = capY - thread;   // ilmoq (shoxdagi nuqta)
        btn.style.cssText = `left:${slot.x * W - w / 2}px;top:${top}px;width:${w}px;height:${thread + hgt}px;--t:${thread}px`;
      });
    };
    place();
    window.onresize = place;

    // Tegilsa yoki barmoq ustidan o'tsa — o'yinchoq chayqaladi
    const kick = (btn, dir) => {
      if (!btn || btn.dataset.kicking) return;
      const sw = btn.querySelector('.swing');
      btn.dataset.kicking = '1';
      sw.style.setProperty('--k', (dir || (Math.random() < 0.5 ? -1 : 1)) * (9 + Math.random() * 5) + 'deg');
      sw.classList.remove('kick'); void sw.offsetWidth; sw.classList.add('kick');
      setTimeout(() => { sw.classList.remove('kick'); delete btn.dataset.kicking; }, 1900);
    };
    tree.querySelectorAll('.orn').forEach((btn) => btn.addEventListener('pointerdown', () => kick(btn)));
    let last = null;
    tree.addEventListener('pointermove', (e) => {
      const dx = last ? e.clientX - last : 0;
      last = e.clientX;
      const hit = document.elementFromPoint(e.clientX, e.clientY);
      const btn = hit && hit.closest && hit.closest('.orn');
      if (btn && Math.abs(dx) > 1) kick(btn, Math.sign(dx));
    });
    tree.addEventListener('pointerleave', () => (last = null));
    tree.addEventListener('pointerdown', askMotion, { once: true });
  }

  // ------------------------------------------------------------------ qiyshayish (giroskop)
  // O'yinchoqlar doim yerga qarab osiladi: telefon qiyshaysa, ekranda chayqalib, prujinadek joyiga keladi.
  const tilt = { target: 0, angle: 0, vel: 0, on: false };
  function onOrientation(beta, gamma) {         // gradusda
    const b = (beta * Math.PI) / 180, g = (gamma * Math.PI) / 180;
    const ux = Math.cos(b) * Math.sin(g), uy = Math.sin(b);   // ekran tekisligidagi "yuqori" vektor
    const mag = Math.min(1, Math.hypot(ux, uy) * 1.6);         // telefon yotiq bo'lsa — ta'sir kam
    const theta = (Math.atan2(ux, uy) * 180) / Math.PI;
    tilt.target = Math.max(-32, Math.min(32, -theta)) * mag;
    if (!tilt.on) { tilt.on = true; requestAnimationFrame(tiltLoop); }
  }
  let tiltPrev = 0;
  function tiltLoop(ts) {
    const dt = Math.min(0.05, tiltPrev ? (ts - tiltPrev) / 1000 : 0.016);
    tiltPrev = ts;
    const acc = 38 * (tilt.target - tilt.angle) - 3.2 * tilt.vel;   // so'nuvchi prujina
    tilt.vel += acc * dt;
    tilt.angle += tilt.vel * dt;
    const tree = document.querySelector('[data-tree]');
    if (tree) tree.style.setProperty('--tilt', tilt.angle.toFixed(2) + 'deg');
    requestAnimationFrame(tiltLoop);
  }
  function startMotion() {
    if (startMotion.done) return;
    startMotion.done = true;
    if (tg && tg.DeviceOrientation && tg.isVersionAtLeast && tg.isVersionAtLeast('8.0')) {
      tg.onEvent('deviceOrientationChanged', () => {
        const d = tg.DeviceOrientation;
        onOrientation((d.beta || 0) * 180 / Math.PI, (d.gamma || 0) * 180 / Math.PI);   // Telegram radian beradi
      });
      try { tg.DeviceOrientation.start({ refresh_rate: 40 }); } catch (_) {}
      return;
    }
    window.addEventListener('deviceorientation', (e) => {
      if (e.beta !== null && e.gamma !== null) onOrientation(e.beta, e.gamma);
    });
  }
  function askMotion() {   // iOS brauzerida ruxsat faqat foydalanuvchi tegingandan keyin so'raladi
    if (window.DeviceOrientationEvent && typeof DeviceOrientationEvent.requestPermission === 'function'
        && !(tg && tg.DeviceOrientation)) {
      DeviceOrientationEvent.requestPermission().then((r) => { if (r === 'granted') { startMotion.done = false; startMotion(); } }).catch(() => {});
    }
  }

  // ------------------------------------------------------------------ jonli archa
  // Chiroqlar: archa konturi ichida tasodifiy nuqtalarda miltillaydi (har archa o'z rangida)
  const SPARK_COLORS = { sehrli: ['#a6ffe0', '#dcbcff', '#ffe7a3'], atlas: ['#ffe39a', '#9ef0ff', '#ffb3d9'] };
  function sparkle(tree, mask, id) {
    const box = tree.querySelector('[data-sparks]');
    if (!box || box.dataset.done || !(mask && mask.data)) return;
    box.dataset.done = '1';
    const colors = SPARK_COLORS[id] || ['#fff1c4', '#ffd98a', '#ffe9b0'];
    const meta = themeMeta.trees[id] || { tip: 0.06 };
    const out = [];
    let seed = 7;
    const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    for (let tries = 0; out.length < 34 && tries < 3000; tries++) {
      const x = 0.12 + rnd() * 0.76, y = meta.tip + 0.08 + rnd() * (0.8 - meta.tip);
      if (maskAt(mask, x, y) < 0.95 || maskAt(mask, x, y + 0.03) < 0.9) continue;   // shoxlar ichida, chetida emas
      const big = rnd() < 0.18;
      out.push(`<i class="spark${big ? ' glint' : ''}" style="left:${(x * 100).toFixed(1)}%;top:${(y * 100).toFixed(1)}%;--c:${colors[out.length % colors.length]};--d:${(2.2 + rnd() * 3).toFixed(2)}s;--dl:-${(rnd() * 5).toFixed(2)}s"></i>`);
    }
    box.innerHTML = out.join('');
  }
  // Fon jonliligi: kaminda olov, chiroqlarda iliq nur (themes.json → bgfx)
  function bgFx(id) {
    const fx = (themeMeta.bgfx || {})[id] || [];
    return fx.map((f) => `<i class="bgfx ${f.k}" style="left:${f.x * 100}%;top:${f.y * 100}%;width:${f.w * 100}%"></i>`).join('');
  }

  // Archa konturi niqobi — archa rasmining o'zi (shaffof fon): iplar shox ichida boshlanadi
  const masks = {};
  function treeMask(id, onReady) {
    if (masks[id]) return masks[id];
    const m = masks[id] = { data: null };
    const img = new Image();
    img.onload = () => {
      const c = document.createElement('canvas');
      c.width = 270; c.height = 310;
      const ctx = c.getContext('2d');
      ctx.drawImage(img, 0, 0, c.width, c.height);
      try { m.data = { w: c.width, h: c.height, d: ctx.getImageData(0, 0, c.width, c.height).data }; } catch (_) {}
      if (onReady) onReady();
    };
    img.src = thImg('tree', id);
    return m;
  }
  function maskAt(m, x, y) {
    const md = m && m.data;
    if (!md) return 1;
    const px = Math.max(0, Math.min(md.w - 1, Math.round(x * md.w)));
    const py = Math.max(0, Math.min(md.h - 1, Math.round(y * md.h)));
    return md.d[(py * md.w + px) * 4 + 3] / 255;
  }

  // ------------------------------------------------------------------ ekranlar
  async function load() {
    giftMode = false;
    target = startParam();
    const prm = new URLSearchParams();
    if (target) prm.set('t', target);
    if (giftCode === null) giftCode = giftParam() || '';
    if (giftCode) prm.set('g', giftCode);
    if (groupCode === null) groupCode = groupParam() || '';
    if (groupCode) prm.set('j', groupCode);
    if (cardCode) prm.set('q', cardCode);
    if (quizOwner && !target) prm.set('m', quizOwner);
    if (sessionStorage.getItem('archa-preview') === '1') prm.set('preview', '1');
    const data = await api('GET', '/api/state' + (prm.toString() ? '?' + prm : ''));
    if (!data.ok) return errorScreen(data.message || 'Xatolik yuz berdi');
    if (data.sub) return gateScreen(data.sub);
    S = data;
    mergeCustom(S.catalog);
    clockSkew = new Date(S.now).getTime() - Date.now();
    if (wantAdmin() && S.me.admin) { location.replace('/admin'); return; }
    startMusic(S.music);
    if (S.gift && S.gift.status !== 'ok') {
      giftCode = '';
      toast(S.gift.status === 'own' ? "Bu o'zingiz yozgan sovg'a — havolani do'stingizga yuboring 🎁"
        : S.gift.status === 'taken' ? "Bu sovg'a tilak allaqachon olingan" : "Sovg'a topilmadi — muallif uni o'chirgan bo'lishi mumkin");
    }
    if (S.gift && S.gift.status === 'ok' && S.myTree) return claimGift();
    if (promoCode && S.myTree) { myTreeScreen(); return promoSheet(); }
    if (cardCode) { const c = cardCode; cardCode = null; return cardScreen(c); }
    if (quizOwner && !target) { const o = quizOwner; quizOwner = null; return quizPlay(o); }
    if (groupCode) {
      if (S.group) return groupScreen();
      groupCode = '';
      toast("Jamoaviy tilak topilmadi — muallif uni o'chirgan bo'lishi mumkin");
    }
    if (santaCode && S.myTree !== undefined) { const c = santaCode; santaCode = null; return santaGroup(c); }
    if (S.view) return friendScreen();
    if (target && String(S.me.id) !== target) toast("Bu archa topilmadi — o'zingiznikini oching");
    if (!S.myTree) return createScreen();
    myTreeScreen();
    runOpen();
  }

  // Botdagi /start menyusidan kelgan bo'lim (?open=...) — archa ochilgach bir marta
  const spOpen = (tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param) || '';
  let openWant = qs.get('open') || (/^o_[a-z]+$/.test(spOpen) ? spOpen.slice(2) : ''), openDone = false;
  function runOpen() {
    const k = openWant;
    openWant = '';
    if (k) openDone = true;
    const act = { gift: startGift, letter: letterSheet, ref: refSheet, regions: regionsSheet, quiz: () => (S.myTree.quiz ? quizOwnerScreen() : quizThemes()), santa: santaHub };
    if (act[k]) setTimeout(() => act[k](), 350);
  }

  function errorScreen(msg) {
    setMain(`<div class="screen center"><div class="grow"></div>
      <div class="h2">🎄</div><p class="muted">${esc(msg)}</p>
      <button class="btn ghost small" data-retry>Qayta urinish</button><div class="grow"></div></div>`)
      .querySelector('[data-retry]').onclick = load;
  }

  function createScreen(channels) {
    const name = S.me.name || '';
    const el = setMain(`<div class="screen">
      <div class="center hero-title"><div class="eyebrow">Yangi yil · 2027</div><h1 class="h1">Archangizni<br>bezating</h1></div>
      ${promoCode ? `<div class="nudge" style="margin-bottom:10px">🎁 <b>Sizga premium o'yinchoq sovg'a!</b> Avval archangizni yarating — keyin o'yinchoqni o'zingiz tanlaysiz.</div>` : ''}
      ${S.gift && S.gift.status === 'ok' ? `<div class="nudge" style="margin-bottom:10px">🎁 <b>${esc(S.gift.from || 'Do\'stingiz')}</b> sizga tilak yozdi! Archangizni yarating — tilak darhol osiladi va 1-yanvar 00:00 da ochiladi.</div>` : ''}
      ${treeHtml({ ornaments: [], isMine: true }, false)}
      <div class="glass" style="padding:16px;margin-top:-8px">
        <p class="muted" style="margin:0 0 12px">Do'stlaringiz archangizga shisha o'yinchoqlarda tilak osadi. Tilaklar <b style="color:var(--ink)">1-yanvar 00:00</b> da ochiladi — unga qadar hech kim o'qiy olmaydi.</p>
        <input class="dark-input" data-title maxlength="40" value="${esc(name)}" placeholder="Ismingiz">
        <div class="err" data-err></div>
        <button class="btn gold" data-create>🎄 Archamni yaratish</button>
      </div>
      ${channels ? channelsHtml(channels) : ''}
    </div>`);
    bindChannels(el, () => createScreen());
    el.querySelector('[data-create]').onclick = async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      const r = await api('POST', '/api/tree', { title: el.querySelector('[data-title]').value });
      btn.disabled = false;
      if (r.code === 'sub') return createScreen(r.channels);
      if (!r.ok) { el.querySelector('[data-err]').textContent = r.message; return; }
      notify('success');
      S.myTree = r.tree;
      askWriteAccess();
      if (S.gift && S.gift.status === 'ok') return claimGift();
      myTreeScreen(true);
      if (promoCode) setTimeout(promoSheet, 600);
      const ct = sessionStorage.getItem('archa-card-toy');
      if (ct) {
        sessionStorage.removeItem('archa-card-toy');
        api('POST', '/api/card/toy', { code: ct }).then((t) => { if (t.ok) { S.me.credits = t.credits; toast("🎁 Qutidagi o'yinchoq hisobingizda — do'stingiz archasiga osing"); } });
      }
      if (sessionStorage.getItem('archa-card-make')) { sessionStorage.removeItem('archa-card-make'); setTimeout(cardCreateSheet, 900); }
    };
  }

  // Chiziqli ikonkalar (emoji o'rniga) — bosh sahifa va menyu uchun
  const ICON = {
    send: '<path d="M21 3 10 14"/><path d="m21 3-7 18-4-7-7-4z"/>',
    more: '<circle cx="5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="19" cy="12" r="1.4"/>',
    link: '<path d="M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1"/><path d="M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/>',
    brush: '<path d="M14 4l6 6-9 9H5v-6z"/><path d="m12 6 6 6"/>',
    pen: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
    gift: '<rect x="3" y="8" width="18" height="13" rx="1.5"/><path d="M3 12h18M12 8v13"/><path d="M12 8c-2-4-6-4-6-1.5S10 8 12 8c2 0 6 1 6-1.5S14 4 12 8z"/>',
    mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    bag: '<path d="M5 8h14l-1 13H6z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
    eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>',
    book: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 21V5"/>',
    chev: '<path d="m9 6 6 6-6 6"/>',
    pen: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m14 6 4 4"/>',
    tree: '<path d="M12 3 6 11h3l-4 6h14l-4-6h3z"/><path d="M12 17v4"/>',
    santa: '<path d="M5.5 10.5C5.5 6.4 8.4 3.5 12 3.5c2.6 0 4.6 1.4 5.7 3.6"/><circle cx="19" cy="8.6" r="1.4"/><rect x="4.5" y="10.5" width="15" height="3" rx="1.5"/><path d="M5.8 13.5v1.7c0 1.6.6 3 1.6 3.9.6 1.2 1.6 1.9 2.6 1.9.6.5 1.3.7 2 .7s1.4-.2 2-.7c1 0 2-.7 2.6-1.9 1-.9 1.6-2.3 1.6-3.9v-1.7"/><path d="M9.6 15.4h.01M14.4 15.4h.01" stroke-width="2.3"/><path d="M9.4 17.6c1 .6 1.9.5 2.6-.3.7.8 1.6.9 2.6.3"/>',
    trophy: '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6 6 0 0 1 3.5 6"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    envelope: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    grid: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6"/><path d="M12 17h.01"/>',
    mega: '<path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z"/><path d="M15 9a4 4 0 0 1 0 6M18 6a8 8 0 0 1 0 12"/>',
    spark: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4"/><path d="m12 8 1.4 2.6L16 12l-2.6 1.4L12 16l-1.4-2.6L8 12l2.6-1.4z"/>',
  };
  const icon = (k) => `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICON[k]}</svg>`;

  // Archa sahnasi (to'liq ekran): tepada ism va taymer, o'rtada archa, pastda panel
  function sceneHtml(view, opened, kicker, dock, extra, nav) {
    const c = countdownParts();
    return `<section class="scene${nav ? ' has-nav' : ''}" data-scene>
        <img class="scene-bg" src="${thImg('bg', themeOf(view).bg)}" alt="">
        <header class="scene-top">
          <div class="kicker">${kicker}</div>
          <h1 class="scene-title">${view.isMine ? `<button class="title-edit" data-rename>${esc(view.title)}${icon('pen')}</button>` : esc(view.title)}</h1>
          ${opened ? '<div class="kicker gold">Tilaklar ochildi · Yangi yil muborak</div>'
            : `<div class="clock" data-count>${[['d', 'kun'], ['h', 'soat'], ['m', 'daqiqa'], ['s', 'soniya']].map(([k, l], i) =>
                `${i ? '<i>:</i>' : ''}<span><b data-k="${k}">${pad(c[k])}</b><small>${l}</small></span>`).join('')}</div>`}
          ${S.total ? `<div class="total-pill"><i></i>Hammasi bo'lib <b>${Number(S.total).toLocaleString('ru-RU').replace(/,/g, ' ')}</b> ta tilak ${opened ? 'ochildi' : 'yozildi'}</div>` : ''}
          ${S.preview && view.isMine ? '<button class="preview-tag" data-preview="0">Sinov rejimi — chiqish</button>' : ''}
          ${extra || ''}
        </header>
        <div class="scene-tree">${treeHtml(view, opened)}</div>
        <footer class="dock">${dock}</footer>${nav || ''}
      </section>`;
  }
  // Fon: archa polda tursin — fon rasmidagi pol chizig'i archa tagidan biroz yuqorida bo'ladi
  // (pastki panel polni yopib qo'ymasin: kerak bo'lsa fon biroz kattalashadi)
  const FLOOR = { xona: 0.79, oq: 0.72, kamin: 0.69, kutubxona: 0.74, mehmonxona: 0.72 };
  function placeBg(scene, baseAbs, bgId) {
    const img = scene.querySelector('.scene-bg');
    if (!img) return;
    const r = scene.getBoundingClientRect(), SW = r.width, SH = r.height;
    const baseY = baseAbs - r.top;
    const F = Math.min(0.92, (FLOOR[bgId] || 0.75) + 0.08);   // archa tagi — poldagi shu nuqtada
    const s0 = Math.max(SW / 1080, SH / 1240);
    // pol archa tagiga yetishi shart (aks holda archa devorda «osilib» turadi): kerak bo'lsa rasm kattaroq,
    // pastida bo'shliq qolsa — sahna rangiga silliq o'tadi (u yer panel ostida)
    const s = Math.max(s0, Math.min(s0 * 2.1, (SH - baseY) / (1240 * (1 - F))));
    const bw = 1080 * s, bh = 1240 * s;
    const top = Math.min(0, baseY - F * bh);
    const gap = SH - (top + bh);
    const fade = gap > 0 ? `;-webkit-mask-image:linear-gradient(180deg,#000 ${bh - 160}px,transparent ${bh}px);mask-image:linear-gradient(180deg,#000 ${bh - 160}px,transparent ${bh}px)` : '';
    img.style.cssText = `inset:auto;left:${(SW - bw) / 2}px;top:${top}px;width:${bw}px;height:${bh}px;object-fit:fill${fade}`;
  }
  function sceneFit(el, view) {
    document.body.classList.add('home-on');
    const scene = el.querySelector('[data-scene]');
    const fit = () => {   // archa: tepadagi sarlavha va pastdagi panel orasidagi joyga to'liq sig'adi
      const box = scene.querySelector('.scene-tree'), tree = box.querySelector('.tree');
      const W = box.clientWidth, H = box.clientHeight;
      const w = Math.min(W * 1.06, H / TREE_RATIO);
      tree.style.cssText = `width:${w}px;height:${w * TREE_RATIO}px;left:${(W - w) / 2}px;top:${H - w * TREE_RATIO}px`;
      placeBg(scene, box.getBoundingClientRect().top + H - w * TREE_RATIO * 0.025, themeOf(view).bg);
    };
    fit();
    // Telegram oynasi kattalashsa/kichraysa (expand, klaviatura) — window «resize» bo'lmasligi mumkin:
    // sahnaning o'zini kuzatamiz, archa va o'yinchoqlar birga qayta joylashadi
    if (sceneRO) sceneRO.disconnect();
    let lastW = 0, lastH = 0;
    sceneRO = window.ResizeObserver ? new ResizeObserver(() => {
      const box = scene.querySelector('.scene-tree');
      if (!box || (box.clientWidth === lastW && box.clientHeight === lastH)) return;
      lastW = box.clientWidth; lastH = box.clientHeight;
      fit();
      if (window.onresize) window.onresize();
    }) : null;
    if (sceneRO) sceneRO.observe(scene.querySelector('.scene-tree'));
    else window.addEventListener('resize', fit);
    matchHeader(scene, themeOf(view).bg);
  }

  function myTreeScreen(fresh) {
    const t = S.myTree;
    const opened = S.opened;
    const premium = t.ornaments.filter((o) => o.premium).length;
    const waiting = (S.gifts || []).filter((g) => !g.claimed).length;
    const tv = { ...t, ghosts: !t.count && !opened };
    const n = t.ornaments.length, cap = capOf(themeOf(t).tree);
    const el = setMain(`<div class="screen home">
      ${sceneHtml(tv, opened, 'Yangi yil archasi', `
          <div class="dock-top">${!t.count && !opened ? `<p class="dock-note">Archangiz tayyor. Havolani yuboring — do'stlaringiz tilak osadi.</p>`
            : `<div class="dock-stats"><span><b>${t.count}</b>tilak</span><i></i><span><b>${premium}</b>sovg'a</span>${waiting ? `<i></i><span><b>${waiting}</b>kutmoqda</span>` : ''}</div>`}${opened ? '' : newsPill()}</div>
          <div class="dock-row">${opened ? `<button class="btn prime" data-read>${icon('book')}Tilaklarni o'qish</button>` : `<button class="btn prime" data-share>${icon('send')}Do'stlarga yuborish</button>`}
            ${quizChip(t)}<button class="decor-btn" data-decor>${icon('brush')}<span>Bezash</span>${localStorage.getItem('archa-decor-seen') ? '' : '<i>YANGI</i>'}</button></div>
          ${boxChip(t, opened)}
          ${friendsChip()}
          <button class="pf-chip${(S.friends || []).length ? ' up' : ''}" data-profile>✨ Profilimni bezash</button>
          <button class="cap-chip${n > cap ? ' full' : ''}" data-decor>🎄 <b>${Math.min(n, cap)} / ${cap}</b><i><i style="width:${Math.min(100, n / cap * 100)}%"></i></i>${n > cap ? `+${n - cap} kutmoqda` : 'joy'}</button>`, '', tabNav('tree'))}
      ${opened ? `<div class="after" data-list>${openedListHtml(t)}</div>` : ''}
    </div>`);
    sceneFit(el, tv);
    const read = el.querySelector('[data-read]');
    if (read) read.onclick = () => el.querySelector('[data-list]').scrollIntoView({ behavior: 'smooth' });
    bindNav(el);
    el.querySelectorAll('.orn.ghost').forEach((b) => (b.onclick = () => { haptic(); shareTree(t); }));
    layoutTree(el, tv);
    bindBoxes(el, t);
    const bxc = el.querySelector('[data-boxchip]');
    if (bxc) bxc.onclick = () => {
      haptic();
      const next = sortedBoxes(t).find((b) => b.canOpen && !b.opened);
      return next ? openBox(t, next) : shelfSheet(t);
    };
    tickCountdown(el);
    if (!opened && !openWant && !openDone && !localStorage.getItem(NEW_KEY)) setTimeout(() => { if (!document.querySelector('.sheet-bg')) whatsNew(); }, 900);
    const news = el.querySelector('[data-news]');
    if (news) news.onclick = () => { haptic(); whatsNew(); };
    const share = el.querySelector('[data-share]');
    if (share) share.onclick = () => (!t.want && !localStorage.getItem('archa-want-asked') ? wantSheet(t, () => shareTree(t)) : shareTree(t));
    const copy = el.querySelector('[data-copy]');
    if (copy) copy.onclick = () => copyText(t.link);
    const ren = el.querySelector('[data-rename]');
    if (ren) ren.onclick = () => renameSheet();
    el.querySelectorAll('[data-decor]').forEach((b) => (b.onclick = () => { localStorage.setItem('archa-decor-seen', '1'); themeSheet(); }));
    const giftBtn = el.querySelector('[data-gift]');
    if (giftBtn) giftBtn.onclick = startGift;
    const giftsBtn = el.querySelector('[data-gifts]');
    if (giftsBtn) giftsBtn.onclick = giftsSheet;
    const packsBtn = el.querySelector('[data-packs]');
    if (packsBtn) packsBtn.onclick = packsSheet;
    el.querySelectorAll('[data-preview]').forEach((b) => (b.onclick = () => {
      sessionStorage.setItem('archa-preview', b.dataset.preview);
      haptic();
      load();
    }));
    const adm = el.querySelector('[data-admin]');
    if (adm) adm.onclick = () => { location.href = '/admin'; };
    const fr = el.querySelector('[data-friends]');
    if (fr) fr.onclick = friendsSheet;
    const pf = el.querySelector('[data-profile]');
    if (pf) pf.onclick = () => profileSheet();
    el.querySelectorAll('.orn:not(.ghost)').forEach((b) => (b.onclick = () => ornamentTap(t, Number(b.dataset.id))));
    el.querySelectorAll('[data-wish]').forEach((b) => (b.onclick = () => ornamentTap(t, Number(b.dataset.wish))));
    const lst = el.querySelector('[data-list]');
    if (lst && t.readSub && t.readSub.length) bindChannels(lst, load);
    const qzGo = () => { haptic(); return t.quiz ? quizOwnerScreen() : quizThemes(); };
    el.querySelectorAll('[data-quiz]').forEach((b) => (b.onclick = qzGo));
    garlandTags(el, t);
    if (fresh) setTimeout(() => toast('Archa tayyor! Endi havolani yuboring 🎁'), 300);
    justHung = null;
  }

  // ------------------------------------------------------------------ pastki menyu: Archam · Sovg'alar · Bellashuv · Yana
  const TABS = [['tree', 'tree', 'Archam'], ['shop', 'gift', "Sovg'alar"], ['santa', 'santa', 'Santa'], ['contest', 'trophy', 'Konkurs'], ['more', 'grid', 'Yana']];
  // do'st archasida faqat kerakligi: o'z archasi, sovg'alar, yana
  function tabNav(active, fixed, only) {
    const dots = { shop: !!(S.me.ref && S.me.ref.avail), more: !S.opened && newsUnseen(), santa: !localStorage.getItem('archa-santa-seen') };
    return `<nav class="tabbar${fixed ? ' fixed' : ''}">${TABS.filter(([k]) => (!only || only.includes(k)) && (k !== 'contest' || S.me.contest)).map(([k, ic, t]) =>
      `<button class="tb${k === active ? ' on' : ''}" data-tab="${k}" aria-label="${t}">${icon(ic)}<em>${t}</em>${dots[k] ? '<i class="nd"></i>' : ''}</button>`).join('')}</nav>`;
  }
  // Do'st archasida: menyu o'rniga bitta tugma — o'z archasiga (archasi yo'q bo'lsa — yaratishga)
  function backBar() {
    return `<nav class="tabbar back-bar"><button class="tb" data-back><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg><em>${S.myTree ? 'Mening archam' : "O'z archamni yaratish"}</em></button></nav>`;
  }
  function bindNav(el) {
    const go = { tree: () => (target ? goMine() : myTreeScreen()), shop: shopScreen, santa: santaHub, contest: contestScreen, more: moreScreen };
    // archasi yo'q odam (do'st archasidan kelgan) — avval o'z archasini yaratadi
    el.querySelectorAll('[data-tab]').forEach((b) => (b.onclick = () => { if (b.classList.contains('on')) return; haptic(); (S.myTree ? go[b.dataset.tab] : goMine)(); }));
  }
  function tabScreen(active, html) {
    const el = setMain(`<div class="screen tabscreen">${html}${tabNav(active, true)}</div>`);
    document.body.classList.add('tabs-on');
    bindNav(el);
    return el;
  }
  const rowHtml = (k, ic, title, sub, tag) => `<button class="menu-item" data-m="${k}"><span class="mi">${icon(ic)}</span><span class="mt"><b>${title}</b><small>${esc(sub)}</small></span>${tag || icon('chev')}</button>`;
  const creditsTotal = () => Object.values(S.me.credits || {}).reduce((a, b) => a + b, 0);

  // Sovg'alar: archa o'yinchoqlari, bepul o'yinchoq, to'plamlar, bezaklar
  let shopFilter = 'all';
  const SHOP_FILTERS = [['all', 'Hammasi'], ['love', '❤️ Sevgan insonga'], ['family', '🤲 Oilaga'], ['friend', "🤫 Do'stga"], ['free', 'Bepul']];
  // kimga yozilishiga qarab: bitta o'yinchoq bir nechta guruhda bo'lishi mumkin
  const AUDIENCE = {
    love: ['kaptar', 'atirgul', 'maktub', 'uzuk', 'ikkimiz', 'medalyon', 'yurak'],
    family: ['medalyon', 'surat', 'musiqa', 'video', 'pochta', 'kapsula', 'yulduz'],
    friend: ['sirli', 'jamoa', 'bashorat', 'salyut', 'qor', 'kristall', 'naqsh'],
  };
  const inAud = (p, f) => (AUDIENCE[f] ? AUDIENCE[f].includes(p.kind) : true);
  function shopScreen() {
    const cat = S.catalog, R = S.me.ref;
    const credits = S.me.credits || {};
    const waiting = (S.gifts || []).filter((g) => !g.claimed).length;
    const list = cat.premium.filter((p) => shopFilter === 'all' || inAud(p, shopFilter))
      .sort((a, b) => (AUDIENCE[shopFilter] ? AUDIENCE[shopFilter].indexOf(a.kind) - AUDIENCE[shopFilter].indexOf(b.kind) : 0));
    const FREE_T = { red: "Qizil o'yinchoq", gold: "Oltinrang o'yinchoq", blue: "Ko'k o'yinchoq" };
    const frees = shopFilter === 'all' || shopFilter === 'free' ? cat.free : [];
    const price = (p) => (credits[p.kind] ? `<em class="own">Sizda ×${credits[p.kind]}</em>` : S.me.free ? '<em>tekin</em>'
      : salePct() ? `<em><s>${money(p.uzs)}</s> ${money(salePrice(p.uzs))} so'm</em>` : `<em>${money(p.uzs)} so'm</em>`);
    const cur = R ? R.count % R.goal : 0;
    const el = tabScreen('shop', `<div class="eyebrow">Yilda bir marta</div>
      <h1 class="h1">Sovg'alar</h1>
      <p class="tab-sub">Yilda bir marta aytiladigan tilak uchun — u faqat 1-yanvar 00:00 da ochiladi</p>
      ${salePct() && !S.me.free ? `<div class="sale-bar"><b>−${salePct()}%</b><span>${S.sale.first ? "Birinchi premium o'yinchoqqa chegirma" : "O'yinchoqlarga chegirma"}</span></div>` : ''}
      <div class="shop-chips">${SHOP_FILTERS.map(([k, l]) => `<button class="${k === shopFilter ? 'on' : ''}" data-f="${k}">${l}</button>`).join('')}</div>
      ${R ? `<button class="free-card${R.avail ? ' ready' : ''}" data-ref><img src="${IMG}ball-kristall.png?v=3" alt=""><span class="fc-t"><b>${R.avail ? "Sovg'a tayyor — oling!" : "Bepul o'yinchoq oling"}</b>
        <small>${R.avail ? "Do'stlaringiz archa ochdi — istalgan o'yinchoqni tanlang" : `${R.goal} do'st archa ochsa — 1 tasi sizga · ${cur}/${R.goal}`}</small>
        ${R.avail ? '' : `<i class="fbar"><i style="width:${Math.round(cur / R.goal * 100)}%"></i></i>`}</span>${icon('chev')}</button>` : ''}
      <div class="toy-grid">${frees.map((k) => `<button class="toy" data-free="${k}"><span class="ti"><img src="${IMG}ball-${k}.png?v=3" alt=""></span><b>${FREE_T[k] || "Shisha o'yinchoq"}</b><em class="free">Bepul</em></button>`).join('')}${shopFilter === 'free' ? '' : list.map((p) => `<button class="toy" data-toy="${p.kind}"><span class="ti"><img src="${IMG}ball-${p.kind}.png?v=3" alt=""></span><b>${esc(p.title)}</b>${price(p)}</button>`).join('')}</div>
      <div class="menu shop-more">
        ${(cat.packs || []).length || (cat.bundles || []).length ? rowHtml('packs', 'bag', "To'plamlar — arzonroq", creditsTotal() ? 'Sizda ' + creditsTotal() + " ta o'yinchoq bor" : "Bir nechta do'stga — bir yo'la olsangiz arzon") : ''}
        ${rowHtml('decor', 'brush', 'Archa va fon bezaklari', "O'z archangiz ko'rinishini o'zgartiring")}
        ${S.opened ? '' : rowHtml('gift', 'send', "Botda yo'q do'stga sovg'a", 'Havola orqali tilak yuboring — u archa ochganda osiladi')}
        ${(S.gifts || []).length ? rowHtml('gifts', 'mail', "Yuborgan sovg'alarim", waiting ? waiting + ' ta kutmoqda' : 'Hammasi olingan') : ''}
      </div>`);
    el.querySelectorAll('[data-f]').forEach((b) => (b.onclick = () => { shopFilter = b.dataset.f; haptic(); shopScreen(); }));
    el.querySelectorAll('[data-free]').forEach((b) => (b.onclick = () => freeToySheet(b.dataset.free, b.querySelector('b').textContent)));
    el.querySelectorAll('[data-toy]').forEach((b) => (b.onclick = () => toySheet(cat.premium.find((p) => p.kind === b.dataset.toy))));
    const ref = el.querySelector('[data-ref]');
    if (ref) ref.onclick = refSheet;
    const act = { packs: packsSheet, decor: themeSheet, gift: startGift, gifts: giftsSheet };
    el.querySelectorAll('[data-m]').forEach((b) => (b.onclick = () => act[b.dataset.m]()));
  }

  // Bepul o'yinchoq: har bir do'st archasiga bittadan
  function freeToySheet(kind, title) {
    haptic();
    const bg = sheet(`<img class="ball-big" src="${IMG}ball-${kind}.png?v=3" alt="">
      <div class="center eyebrow">bepul</div>
      <h2 class="h2 center" style="margin:4px 0 6px">${esc(title)}</h2>
      <p class="muted center" style="margin:0 0 14px">Klassik shisha o'yinchoq. Har bir do'stingiz archasiga <b>bittadan bepul</b> tilak osa olasiz — u 1-yanvar 00:00 da ochiladi.</p>
      ${S.myTree && !S.opened ? `<button class="btn gold" data-share>Do'stlarimga archamni yuborish</button>` : ''}
      <p class="muted center" style="font-size:12px;margin:12px 0 0">Do'stingizga osish uchun u yuborgan archa havolasini oching va shu o'yinchoqni tanlang</p>`);
    const sh = bg.querySelector('[data-share]');
    if (sh) sh.onclick = () => { bg.remove(); shareTree(S.myTree); };
  }

  // O'yinchoq haqida: nima qila oladi, ochilishi, «do'stlarim shuni sovg'a qilsin»
  function toySheet(p) {
    haptic();
    const t = S.myTree;
    const bg = sheet(`<img class="ball-big" src="${IMG}ball-${p.kind}.png?v=3" alt="">
      <div class="center eyebrow">${S.me.free ? 'tekin' : money(p.uzs) + " so'm"}</div>
      <h2 class="h2 center" style="margin:4px 0 6px">${esc(p.title)}</h2>
      <p class="muted center" style="margin:0 0 14px">${esc(p.about)}</p>
      ${window.ArchaFX ? `<button class="btn ghost small" data-fx>▶ Ochilishini ko'rish</button>` : ''}
      ${t && !S.opened ? `<button class="btn gold" style="margin-top:8px" data-want>${t.want === p.kind ? "✓ Do'stlaringiz shuni ko'radi" : "Do'stlarim shuni sovg'a qilsin"}</button>` : ''}
      ${S.opened ? '' : `<button class="btn ghost small" style="margin-top:8px" data-gift>Botda yo'q do'stga yuborish</button>`}
      <p class="muted center" style="font-size:12px;margin:12px 0 0">Do'stingizga osish uchun u yuborgan archa havolasini oching va shu o'yinchoqni tanlang</p>`);
    const fx = bg.querySelector('[data-fx]');
    if (fx) fx.onclick = () => { const stop = ArchaFX.play(p.kind); if (stop) setTimeout(stop, 7000); };
    const w = bg.querySelector('[data-want]');
    if (w) w.onclick = async () => {
      const r = await api('POST', '/api/tree/want', { kind: p.kind });
      if (!r.ok) return toast(r.message || 'Xatolik');
      t.want = r.want; bg.remove(); notify('success');
      toast("Saqlandi — do'stlaringiz archangizda shuni ko'radi");
    };
    const g = bg.querySelector('[data-gift]');
    if (g) g.onclick = () => { bg.remove(); form.kind = p.kind; startGift(); };
  }

  // Bellashuv: do'st chaqirish va viloyatlar reytingi
  async function contestScreen() {
    const R = S.me.ref;
    const cur = R ? R.count % R.goal : 0;
    const el = tabScreen('contest', `<div class="eyebrow">Do'stlar va reyting</div>
      <h1 class="h1">Yangi yil konkursi</h1>
      <p class="tab-sub">Archangizga eng ko'p tilak yig'ing — g'oliblar 1-yanvarda e'lon qilinadi</p>
      ${R ? `<button class="ref-strip${R.avail ? ' ready' : ''}" data-ref><span class="mi">${icon(R.avail ? 'gift' : 'users')}</span><span class="rs-t"><b>${R.avail ? "Sovg'a tayyor — oling!" : `${R.goal} do'st — 1 o'yinchoq bepul`}</b>${R.avail ? '' : `<span class="rs-bar"><i style="width:${Math.round(cur / R.goal * 100)}%"></i></span>`}</span>${R.avail ? '' : `<span class="rs-n"><b>${cur}</b>/${R.goal}</span>`}${icon('chev')}</button>` : ''}
      <div data-regions>${S.me.contest ? '<div class="c-card c-load">Yuklanmoqda…</div>' : ''}</div>
      <button class="btn prime" style="margin-top:4px" data-share>${icon('send')}Do'stlarga yuborish</button>`);
    const ref = el.querySelector('[data-ref]');
    if (ref) ref.onclick = refSheet;
    el.querySelector('[data-share]').onclick = () => S.myTree && shareTree(S.myTree);
    if (!S.me.contest) return;
    const box = el.querySelector('[data-regions]');
    const r = await api('GET', '/api/contest');
    if (!document.body.contains(box)) return;
    box.innerHTML = r.ok ? `<div class="c-card">${contestHtml(r)}</div>` : '';
    if (r.ok) bindContest(box, r);
  }

  // Shaxslar bellashuvi: top-3 shohsupa, qolgan hamma o'rinlar (50 tadan), o'z o'rni
  const lbRow = (x, max) => `<div class="${x.me ? 'me' : ''}" data-uid="${x.id}"${x.me && x.name === 'Siz' ? ' data-pin' : ''}><span class="p">${x.place}</span><span class="nm">${esc(x.name)}</span><span class="bar"><i style="width:${Math.max(2, x.points / max * 100)}%"></i></span><span class="v">${Number(x.points).toLocaleString('ru-RU').replace(/,/g, ' ')}</span></div>`;
  // Reyting: keyingi 50 tasi — «Yana ko'rsatish»; o'z o'rni yuklangach, pastdagi «Siz» qatori olib tashlanadi
  // reytingdagi odamni bossa — uning archasi ochiladi (o'ziniki bo'lsa — o'z archasi)
  function openTree(id) {
    haptic();
    document.querySelectorAll('.sheet-bg').forEach((x) => x.remove());
    if (String(id) === String(S.me.id)) return (target ? goMine() : myTreeScreen());
    qs.set('t', String(id));
    load();
  }
  function bindContest(root, r) {
    root.addEventListener('click', (e) => {
      const row = e.target.closest('[data-uid]');
      if (row && root.contains(row)) openTree(row.dataset.uid);
    });
    const btn = root.querySelector('[data-more]');
    if (!btn) return;
    btn.onclick = async () => {
      haptic();
      btn.disabled = true;
      const lb = root.querySelector('[data-lb]'), max = Number(lb.dataset.max) || 1;
      const off = Number(btn.dataset.more);
      const q = await api('GET', '/api/contest?offset=' + off);
      btn.disabled = false;
      if (!q.ok) return toast(q.message || 'Xatolik');
      const first = lb.querySelector('[data-pin]');
      first ? first.insertAdjacentHTML('beforebegin', q.top.map((x) => lbRow(x, max)).join('')) : lb.insertAdjacentHTML('beforeend', q.top.map((x) => lbRow(x, max)).join(''));
      const loaded = off + q.top.length;
      if (r.me && r.me.place <= loaded) lb.querySelectorAll('[data-pin]').forEach((x) => x.remove());
      if (loaded >= q.total || !q.top.length) btn.remove();
      else { btn.dataset.more = loaded; btn.textContent = `Yana ko'rsatish · yana ${(q.total - loaded).toLocaleString('ru-RU').replace(/,/g, ' ')} kishi`; }
    };
  }
  // «1-o'rin — …, 2-o'rin — …» → [{from, to, place, gift}]; tushunilmasa — bo'sh (oddiy matn ko'rinadi)
  function contestPrizes(text) {
    const out = [];
    for (const part of String(text || '').split(',')) {
      const m = part.match(/^\s*(\d+)(?:[–-](\d+))?-o'rin\s*[—–-]\s*(.+?)\s*$/);
      if (!m) return [];
      out.push({ from: +m[1], to: +(m[2] || m[1]), place: `${m[1]}${m[2] ? '–' + m[2] : ''}-o'rin`, gift: m[3] });
    }
    return out;
  }
  // shohsupa ostidagi izoh: hamma sovg'a bir xil turdagi bo'lsa — «Sovg'a — Telegram Premium»
  function prizesNote(list) {
    if (!list.length) return '';
    const kinds = new Set(list.map((x) => (String(x.gift).match(/^\d+\s+(?:yillik|oylik)\s+(.+)$/) || [])[1]));
    const k = kinds.size === 1 ? [...kinds][0] : null;
    return k ? `<p class="pz-note">🎁 <span>Sovg'a —</span> <b>${esc(k)}</b></p>` : '';
  }
  function contestHtml(r) {
    const fmt = (n) => Number(n).toLocaleString('ru-RU').replace(/,/g, ' ');
    const T = r.top, top = T.slice(0, 3), max = Math.max(1, (T[0] || {}).points || 1);
    const days = Math.max(0, Math.ceil((new Date(r.openAt) - Date.now() - clockSkew) / 86400000));
    const me = r.me;
    const rest = T.slice(3);
    const pin = me && me.place > T.length ? `<div class="gap" data-pin>···</div>${lbRow({ ...me, me: true, name: 'Siz' }, max)}` : '';
    // sovg'a — pog'onaning ichida (lavha): «1 yil / Premium»; o'rin bo'sh bo'lsa ham sovg'asi ko'rinadi
    const plaque = (n) => {
      const g = prizeOf(n);
      if (!g) return '';
      const m = String(g).match(/^(\d+)\s+(yillik|oylik)\s+(?:Telegram\s+)?(.+)$/);
      return `<div class="plq">${m ? `<b>${m[1]} <span>${m[2] === 'yillik' ? 'yil' : 'oy'}</span></b><span>${esc(m[3])}</span>` : `<span class="one">${esc(g)}</span>`}</div>`;
    };
    const pod = (x, n, cls, h) => {
      const hh = prizeOf(n) ? h + 50 : h;
      const blk = `<div class="blk${prizeOf(n) ? ' has-pz' : ''}" style="height:${hh}px"><i>${n}</i>${plaque(n)}</div>`;
      return x ? `<div class="pod ${cls}${x.me ? ' me' : ''}" data-uid="${x.id}">${cls === 'p1' ? `<img src="${IMG}ball-yulduz.png?v=3" alt="">` : ''}<b>${esc(x.name)}</b><small>${fmt(x.points)}</small>${blk}</div>`
        : prizeOf(n) ? `<div class="pod ${cls} empty"><b>Bo'sh o'rin</b><small>—</small>${blk}</div>` : '<div class="pod"></div>';
    };
    const note = !me ? "Archangizga hali ochko yo'q. <b>Havolani do'stlaringizga yuboring</b> — har bir tilak ochko beradi."
      : me.place === 1 ? `Siz <b>1-o'rindasiz</b>, ${fmt(me.points)} ochko 🥇 O'rningizni saqlab qoling!`
      : `Siz <b>${me.place}-o'rindasiz</b>, ${fmt(me.points)} ochko. <b>${me.place - 1}-o'ringa ${fmt(me.gap)} ochko</b> yetmayapti.`;
    const prizes = contestPrizes(r.prizes);
    const prizeOf = (p) => (prizes.find((x) => x.from <= p && p <= x.to) || {}).gift;
    const tiers = [['Bepul', r.free]].concat(r.tiers.map((t) => [fmt(t.uzs), t.pts])).map(([a, p]) => `<span>${a}<b>${p}</b></span>`).join('');
    return `<h2 class="h2 center" style="margin:6px 0 2px">Kimning archasi eng yorqin?</h2>
      <p class="muted center" style="font-size:12.5px;margin:0">${days ? `G'oliblar 1-yanvar 00:00 da e'lon qilinadi · ${days} kun qoldi` : "G'oliblar aniqlandi 🎉"}</p>
      ${T.length || prizes.length ? `<div class="podium">${pod(top[1], 2, 'p2', 70)}${pod(top[0], 1, 'p1', 96)}${pod(top[2], 3, 'p3', 54)}</div>` : ''}
      ${T.length ? '' : '<p class="muted center" style="margin:6px 0 16px">Hali hech kim ochko yig\'magan — birinchi bo\'ling!</p>'}
      ${prizesNote(prizes)}
      ${rest.length || pin ? `<div class="lboard" data-lb data-max="${max}">${rest.map((x) => lbRow(x, max)).join('')}${pin}</div>` : ''}
      ${r.total > T.length ? `<button class="lb-more" data-more="${T.length}">Yana ko'rsatish · yana ${fmt(r.total - T.length)} kishi</button>` : ''}
      <div class="reg-you">${icon('trophy')}<div>${note}</div></div>
      ${prizes.length ? '' : r.prizes ? `<div class="reg-you" style="margin-top:8px"><span style="font-size:20px;line-height:1">🎁</span><div><b>Sovg'alar:</b> ${esc(r.prizes)}</div></div>` : ''}
      <div class="tiers"><small>O'yinchoq narxi → ochko</small>${tiers}</div>
      <p class="muted center" style="font-size:11.5px;margin:0 0 6px">Bepul tilak — faqat yozgan do'stning o'z archasi bo'lsa hisoblanadi</p>`;
  }
  async function contestSheet() {
    const r = await api('GET', '/api/contest');
    if (!r.ok) return toast(r.message || 'Xatolik');
    const bg = sheet(`<div class="center eyebrow">Yangi yil konkursi</div>${contestHtml(r)}<button class="btn gold" data-close>Yopish</button>`);
    bindContest(bg, r);
    bg.querySelector('[data-close]').onclick = () => bg.remove();
  }

  // Yana: qolgan hamma narsa
  function moreScreen() {
    const t = S.myTree, opened = S.opened, L = S.me.letter;
    const items = [
      ...(S.me.channel ? [['channel', 'mega', 'Kanalimiz', '@' + S.me.channel + ' · yangiliklar']] : []),
      ...(opened ? [] : [['news', 'spark', 'Yangiliklar', "Ilovadagi so'nggi o'zgarishlar"]]),
      ['letter', 'envelope', "O'zimga maktub", L ? (L.sent ? 'Xat yetib bordi ✉️' : 'Muhrlangan · ' + daysLeft(L.at) + ' kun qoldi') : "Kelasi yilgi o'zingizga xat · bepul"],
      ...(opened ? [] : [['want', 'gift', "Qanday o'yinchoq xohlayman", t.want ? ((S.catalog.premium.find((p) => p.kind === t.want) || {}).title || '') + " — do'stlar ko'radi" : "Do'stlaringizga ishora qiling"]]),
      ['cards', 'gift', 'Tabrik qutisi', "Havola: quti ochiladi, ism oltin harflarda"],
      ['name', 'pen', 'Ismni o\'zgartirish', t.title],
      ['copy', 'link', 'Havolani nusxalash', "Guruh yoki chatga o'zingiz joylang"],
      ...(window.ArchaI18n ? [['lang', 'globe', 'Til · Language', ArchaI18n.langs[ArchaI18n.lang]]] : []),
      ['reset', 'tree', "Archani o'chirish", "Butunlay o'chirib, yangisini noldan ochish"],
      ...(S.me.support ? [['help', 'help', 'Yordam', "Savol bo'lsa — @" + S.me.support + ' ga yozing']] : []),
      ...(S.me.admin && !S.preview ? [['preview', 'eye', "Sinov: ochib ko'rish", "1-yanvardagidek — faqat sizga ko'rinadi"]] : []),
      ...(S.me.admin ? [['admin', 'gear', 'Admin panel', 'Cheklar, statistika, sozlamalar']] : []),
      ...(S.me.poster ? [['admin', 'mega', 'Kanal postlari', 'Postlarni tahrirlash va kanalga joylash']] : []),
    ];
    const tag = (k) => ((k === 'news' && newsUnseen()) || isNew(k) ? '<span class="new-tag">YANGI</span>' : '');
    const el = tabScreen('more', `<div class="eyebrow">Sozlamalar va boshqalar</div>
      <h1 class="h1">Yana</h1>
      <div class="menu more-list">${items.map(([k, ic, title, sub]) => rowHtml(k, ic, title, sub, tag(k))).join('')}</div>`);
    const act = {
      news: whatsNew, letter: letterSheet, want: () => wantSheet(t, moreScreen), copy: () => copyText(t.link),
      help: () => openLink('https://t.me/' + S.me.support),
      channel: () => openLink('https://t.me/' + S.me.channel),
      preview: () => { sessionStorage.setItem('archa-preview', '1'); load(); },
      admin: () => { location.href = '/admin'; },
      lang: langSheet,
      name: () => renameSheet(moreScreen),
      reset: resetSheet,
      cards: () => cardCreateSheet(),
    };
    el.querySelectorAll('[data-m]').forEach((b) => (b.onclick = () => act[b.dataset.m]()));
  }

  // Archani butunlay o'chirish: tilaklar, qutilar, test — hammasi o'chadi; xaridlar qoladi
  function resetSheet() {
    haptic('medium');
    const w = S.myTree.count || 0;
    const bg = sheet(`<h2 class="h2 center" style="margin:4px 0 8px">Archani butunlay o'chirasizmi?</h2>
      <p class="muted center" style="margin:0 0 12px">${w ? `Archangizdagi ${w} ta tilak, sovg'a qutilari, test va girlyanda chiroqlari o'chadi.` : "Archangizdagi tilaklar, sovg'a qutilari, test va girlyanda chiroqlari o'chadi."} Buni qaytarib bo'lmaydi.</p>
      <p class="muted center" style="margin:0 0 16px;font-size:13px">Sotib olgan o'yinchoq va temalaringiz saqlanib qoladi. Keyin yangi archani noldan ochasiz.</p>
      <div class="err" data-err></div>
      <button class="btn danger" data-ok disabled>O'chirish (3)</button>
      <button class="link" style="width:100%" data-close>Bekor qilish</button>`);
    const btn = bg.querySelector('[data-ok]');
    let k = 3;
    const tick = setInterval(() => {
      k -= 1;
      if (!document.body.contains(bg)) return clearInterval(tick);
      if (k > 0) { btn.textContent = `O'chirish (${k})`; return; }
      clearInterval(tick); btn.disabled = false; btn.textContent = "Ha, butunlay o'chirish";
    }, 1000);
    bg.querySelector('[data-close]').onclick = () => { clearInterval(tick); bg.remove(); };
    btn.onclick = async () => {
      btn.disabled = true;
      const r = await api('POST', '/api/tree/delete', { confirm: 'delete' });
      if (!r.ok) { btn.disabled = false; bg.querySelector('[data-err]').textContent = r.message || 'Xatolik'; return; }
      notify('success');
      bg.remove();
      S.myTree = null;
      toast("Archa o'chirildi. Yangisini oching 🎄");
      load();
    };
  }

  // Archadagi ism: do'stlar ko'radigan nom (archa tepasida, ulashish rasmida)
  function renameSheet(done) {
    haptic();
    const t = S.myTree;
    const bg = sheet(`<h2 class="h2">Ismni o'zgartirish</h2>
      <p class="muted" style="margin:-4px 0 12px;font-size:13px">Do'stlaringiz archangiz tepasida shu ismni ko'radi</p>
      <input class="dark-input" data-title maxlength="40" value="${esc(t.title)}" placeholder="Ismingiz">
      <div class="err" data-err></div>
      <button class="btn gold" data-save>Saqlash</button>`);
    const inp = bg.querySelector('[data-title]');
    setTimeout(() => { inp.focus(); inp.select(); }, 250);
    const save = async () => {
      const v = inp.value.trim();
      if (!v) { bg.querySelector('[data-err]').textContent = 'Ismni yozing'; return; }
      if (v === t.title) { bg.remove(); return; }
      const btn = bg.querySelector('[data-save]');
      btn.disabled = true;
      const r = await api('POST', '/api/tree/title', { title: v });
      btn.disabled = false;
      if (!r.ok) { bg.querySelector('[data-err]').textContent = r.message || 'Xatolik'; return; }
      notify('success');
      S.myTree = r.tree;
      bg.remove();
      toast('Ism saqlandi ✅');
      (done || myTreeScreen)();
    };
    bg.querySelector('[data-save]').onclick = save;
    inp.onkeydown = (e) => { if (e.key === 'Enter') save(); };
  }

  // Til tanlash: bot bilan bitta (bot menyusidagi «🌐 Til» ham shu qiymatni o'zgartiradi)
  function langSheet() {
    haptic();
    const I = window.ArchaI18n;
    const bg = sheet(`<h2 class="h2">🌐 Til · Language</h2>
      <div class="menu" data-notr>${Object.entries(I.langs).map(([k, n]) => `<button class="menu-item" data-l="${k}"><span class="mt"><b>${n}</b></span>${k === I.lang ? '✓' : ''}</button>`).join('')}</div>`);
    bg.querySelectorAll('[data-l]').forEach((b) => (b.onclick = () => { if (b.dataset.l !== I.lang) I.set(b.dataset.l); else bg.remove(); }));
  }

  function readSubHtml(t) {
    return `<div class="glass gate-card" style="margin:0 0 12px">
      <div style="font-size:40px;text-align:center">🔒🎁</div>
      <h3 class="h2 center" style="margin:4px 0 6px">Tilaklaringiz ochildi!</h3>
      <p class="muted center" style="margin:0 0 12px">Ularni o'qish uchun quyidagi kanallarga obuna bo'ling — bu bir soniya 🎄</p>
      ${t.readSub.map((c) => `<a class="channel glass" data-url="${esc(c.url || '')}"><span>📢 ${esc(c.title)}</span><small>Obuna bo'lish</small></a>`).join('')}
      <button class="btn gold" data-checksub data-scope="read">✅ Obuna bo'ldim — tilaklarni ochish</button></div>`;
  }

  function readSubSheet(t) {
    const bg = sheet(readSubHtml(t));
    bindChannels(bg, () => { bg.remove(); load(); });
  }

  function openedListHtml(t) {
    if (t.readSub && t.readSub.length) return readSubHtml(t);
    const rank = (o) => ((o.perks || []).includes('top') ? 0 : o.premium ? 1 : 2);
    const open = t.ornaments.filter((o) => o.open).sort((a, b) => rank(a) - rank(b) || a.id - b.id);
    if (!open.length) return `<p class="muted center">Archangizga hali tilak osilmagan edi.</p>`;
    const groups = {};
    open.forEach((o) => { if (o.advice) (groups[o.advice.label] = groups[o.advice.label] || []).push(o); });
    return `<div class="section"><h3>Tilaklar · ${open.length}</h3>
      ${open.map((o) => `<button class="wish-row glass" data-wish="${o.id}"><img src="${IMG}ball-${o.kind}.png?v=3" alt="">
        <div><b>${o.mystery && !o.mystery.done ? "🕵️ Sirli do'st" : esc(o.author || 'Anonim')}${o.video ? ' 🎬' : ''}${o.group && o.group.length ? ' 👥' : ''}${o.audio ? ' 🎵' : ''}${o.photo ? ' 📸' : ''}${(o.perks || []).includes('fireworks') ? ' 🎆' : ''}${o.kind === 'yurak' ? ' ❤️' : ''}</b><p>${esc(o.text)}</p></div></button>`).join('')}
    </div>
    ${Object.keys(groups).length ? `<div class="section"><h3>2027 uchun tavsiyalar</h3>
      ${Object.entries(groups).map(([label, list]) => `<div class="adv-group glass"><b>${esc(label)}</b>
        ${list.map((o) => `<div>${esc(o.advice.text)} <span>— ${esc(o.author || 'Anonim')}</span></div>`).join('')}</div>`).join('')}
    </div>` : ''}`;
  }

  // O'z archasi: «Ulashish» oynasi (story / do'stlarga / havola); do'stniki — darhol yuborish
  function shareTree(t) {
    if (!t.isMine) return sendTree(t);
    haptic();
    const story = storyUrl(t);
    fetch(story).catch(() => {});   // rasm oldindan tayyorlanib turadi — Telegram tez oladi
    const SV = (p) => `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;
    const bg = sheet(`<div class="center eyebrow">Archangizni ulashing</div>
      <h2 class="h2 center" style="margin:6px 0 4px">Do'stlaringiz tilak yozsin</h2>
      <p class="muted center" style="margin:0 0 16px">Qancha ko'p odam ko'rsa, shuncha ko'p o'yinchoq osiladi</p>
      <button class="share-opt hi" data-so="story"><span class="so-ico story">${SV('<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1"/>')}</span>
        <span class="so-t"><b>Storyga joylash</b><small>Archangiz rasmi tayyor, bir bosishda</small></span><span class="so-new">YANGI</span></button>
      <button class="share-opt" data-so="card"><span class="so-ico pf">🎁</span>
        <span class="so-t"><b>Tabrik qutisi</b><small>Ochgan odamning ismi oltin harflarda chiqadi</small></span><span class="so-new">YANGI</span></button>
      <button class="share-opt" data-so="profile"><span class="so-ico pf">🎄</span>
        <span class="so-t"><b>Profilimni bezash</b><small>Telegram rasmingizga yangi yil ramkasi</small></span><span class="so-new">YANGI</span></button>
      <button class="share-opt" data-so="send"><span class="so-ico gold">${SV('<path d="M22 2 11 13M22 2l-7 20-4-9-9-4z"/>')}</span>
        <span class="so-t"><b>Do'stlarga yuborish</b><small>Rasm va «Tilak yozish» tugmasi bilan</small></span></button>
      <button class="share-opt" data-so="copy"><span class="so-ico">${SV('<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>')}</span>
        <span class="so-t"><b>Havolani nusxalash</b><small>Instagram, WhatsApp va boshqalar uchun</small></span></button>
      <button class="share-opt" data-so="channel"><span class="so-ico">${SV('<path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z"/><path d="M15 9a4 4 0 0 1 0 6M18 6a8 8 0 0 1 0 12"/>')}</span>
        <span class="so-t"><b>Kanalga joylash</b><small>Kanal yoki guruhingizga — bot o'zi joylaydi</small></span></button>
      <button class="link" style="width:100%" data-close>Yopish</button>`);
    const act = { card: () => cardCreateSheet(), profile: () => profileSheet(), story: () => storyShare(t, story), send: () => sendTree(t), copy: () => copyText(t.link), channel: channelPost };
    bg.querySelectorAll('[data-so]').forEach((b) => (b.onclick = () => { bg.remove(); act[b.dataset.so](); }));
    bg.querySelector('[data-close]').onclick = () => bg.remove();
  }

  function storyUrl(t) {
    return `${location.origin}/story/${t.owner}.jpg?v=${t.count}-${encodeURIComponent(t.title || '')}`;
  }

  function storyShare(t, url) {
    haptic();
    const text = "Archamga sirli tilak yozib ket 🎄 1-yanvar 00:00 da o'qiyman — kimligingni bilmasligim ham mumkin 😉\n" + t.link;
    if (tg && tg.shareToStory && tg.isVersionAtLeast && tg.isVersionAtLeast('7.8')) {
      const opts = { text: text.length <= 200 ? text : t.link };
      const u = tg.initDataUnsafe && tg.initDataUnsafe.user;
      if (u && u.is_premium) opts.widget_link = { url: t.link, name: 'Tilak yozish' };   // Telegram: faqat Premium'da
      try { tg.shareToStory(url, opts); api('POST', '/api/track', { event: 'story' }); return; } catch (_) {}
    }
    // Eski Telegram: rasmni saqlab beramiz, odam storyga o'zi joylaydi
    if (tg && tg.downloadFile && tg.isVersionAtLeast && tg.isVersionAtLeast('8.0')) {
      try { tg.downloadFile({ url, file_name: 'archa-story.jpg' }); toast("Rasm saqlandi — storyga o'zingiz joylang 📸"); return; } catch (_) {}
    }
    openLink(url);
  }

  async function sendTree(t) {
    haptic();
    const text = S.shareText || "🎄 Archamga sirli tilak yozib ket! 1-yanvar 00:00 da o'qiyman — kimligingni bilmasligim ham mumkin 😉";
    const plain = () => shareLink(t.link, text);
    // Yangi Telegram: archa rasmi + «Tilak yozish» tugmasi bilan; eski versiyada — oddiy havola
    if (t.isMine && tg && tg.shareMessage && tg.isVersionAtLeast && tg.isVersionAtLeast('8.0')) {
      const r = await api('POST', '/api/share');
      if (r.ok && r.id) {
        try { tg.shareMessage(r.id, (sent) => { if (sent) toast('Yuborildi 🎁'); }); return; } catch (_) {}
      }
    }
    plain();
  }

  // ------------------------------------------------------------ yangiliklar (bir marta, sahifalab)
  const NEW_KEY = 'archa-new-v5';
  const NEW_KINDS = ['news', 'ref', 'regions', 'letter', 'packs', 'decor'];
  const NEWS_HINT = 'Yilda bir marta aytiladigan gap';   // yangi yangilanishda: NEW_KEY va shu matnni almashtiring
  const newsUnseen = () => !localStorage.getItem(NEW_KEY);
  // Pastki paneldagi «Yangiliklar» tugmasi (tilaklar soni yonida): yangilanishdan keyin 14 kun turadi, ko'rilmagan bo'lsa nuqta yonadi
  const newsPill = () => (newsUnseen() || isNew('news')
    ? `<button class="news-pill" data-news aria-label="Yangiliklar: ${NEWS_HINT}"><span class="np-ic">${icon('spark')}</span>Yangiliklar${newsUnseen() ? '<i class="np-dot"></i>' : ''}</button>` : '');
  function isNew(k) {
    const at = +localStorage.getItem(NEW_KEY + '-at') || Date.now();
    return NEW_KINDS.includes(k) && Date.now() - at < 14 * 86400000;
  }
  const money = (n) => Number(n).toLocaleString('ru-RU').replace(/,/g, ' ');

  function romSheet() {
    const rom = (S.catalog.premium || []).filter((p) => isRom(p.kind));
    const bg = sheet(`<div class="center eyebrow">💞 Juftliklar uchun</div>
      <h2 class="h2 center">Romantik bezaklar</h2>
      <p class="muted center" style="margin:4px 0 12px">Sevganingizning archasiga oching va shu bezaklardan birini tanlang.</p>
      <div class="rom-list">${rom.map((p) => `<div class="rom-row"><img src="${IMG}ball-${p.kind}.png?v=3" alt=""><div><b>${esc(p.title)}</b><p>${esc(p.about)}</p></div><span>${S.me.free ? 'tekin' : kSom(p.uzs)}</span></div>`).join('')}</div>
      <button class="btn gold" data-close>Tushunarli</button>`);
    bg.querySelector('[data-close]').onclick = () => bg.remove();
  }

  function whatsNew() {
    localStorage.setItem(NEW_KEY, '1');
    document.querySelectorAll('.np-dot').forEach((d) => d.remove());
    if (!localStorage.getItem(NEW_KEY + '-at')) localStorage.setItem(NEW_KEY + '-at', String(Date.now()));
    const cat = S.catalog || {}, slides = [];
    const pay = cat.card && !S.me.free;
    const rom = (cat.premium || []).filter((p) => isRom(p.kind));
    const dove = rom.find((p) => p.kind === 'kaptar');
    const sug = suggestions();
    if (pay && sug.length && !S.opened) {
      slides.push({ vis: `<div class="wn-fan">${sug.map((x, i) => `<img src="${IMG}ball-${x.p.kind}.png?v=3" style="--i:${i - (sug.length - 1) / 2}" alt="">`).join('')}</div>`,
        title: 'Yilda bir marta — aytolmagan gapingizni ayting', text: "Sevganingizga, ota-onangizga, do'stingizga premium o'yinchoqda tilak yozing: <b>surat, ovoz va 00:00 dagi chiroyli ochilish.</b> Ismingizni yashirsangiz — sir bo'lib qoladi.",
        btn: "O'yinchoqlarni ko'rish", go: () => { shopFilter = 'love'; shopScreen(); } });
    }
    if (pay && cat.boxes && S.myTree && !S.opened) {
      slides.push({ vis: `<div class="wn-boxes">${['t3', 't5', 't1'].map((t) => `<img src="${boxImg(t)}" alt="">`).join('')}</div>`,
        title: "Yangi: sovg'a qutilari", text: "Do'stlaringiz archangiz tagiga <b>o'ralgan quti</b> qo'yadi — ichida smartfon, mashina, hatto yaxta! Nima borligini <b>1-yanvarda</b> qutini ochib bilasiz.",
        btn: "Do'stlarimga yuborish", go: () => shareTree(S.myTree) });
    }
    if (dove) {
      slides.push({ vis: `<div class="wn-dove"><img src="${IMG}ball-kaptar.png?v=3" alt=""></div>`,
        title: 'Yangi: «Ikki kabutar»', text: "Sevishganlar uchun. Uzun tilak va <b>ikki surat — «sen va men»</b>. Ochilganda ikki kabutar ikki chetdan uchib kelib uchrashadi.",
        price: S.me.free || !pay ? null : ['Ikki kabutar', dove.uzs, 0], btn: "Ko'rib chiqish", go: romSheet });
    }
    if (rom.length) {
      slides.push({ vis: `<div class="wn-fan">${rom.map((p, i) => `<img src="${IMG}ball-${p.kind}.png?v=3" style="--i:${i - (rom.length - 1) / 2}" alt="">`).join('')}</div>`,
        title: 'Juftliklar uchun bezaklar', text: "Atirgul, sevgi maktubi, medalyon, uzuk, «Ikkimiz» va «Ikki kabutar». <b>Archada yaltirab, qimirlab turadi</b> — sevganingizga eng chiroyli tilak.",
        btn: "Ko'rib chiqish", go: romSheet });
    }
    const bundles = (cat.bundles || []).filter((b) => b.full > b.uzs).sort((a, b) => a.uzs - b.uzs);
    if (pay && bundles.length) {
      const b = bundles[0], kinds = b.items.map((x) => x.kind).concat(['yurak', 'salyut']).filter((k, i, a) => a.indexOf(k) === i).slice(0, 5);
      slides.push({ vis: `<div class="wn-fan">${kinds.map((k, i) => `<img src="${IMG}ball-${k}.png?v=3" style="--i:${i - (kinds.length - 1) / 2}" alt="">`).join('')}</div>`,
        title: "O'yinchoq to'plamlari", text: "Bir nechta do'stingizga premium o'yinchoq osmoqchimisiz? <b>To'plamda olsangiz — arzon.</b>",
        price: [b.qty + ' ta o\'yinchoq', b.uzs, b.full], btn: "To'plamlarni ko'rish", go: packsSheet });
    }
    const tb = cat.themeBundles || {}, owned = new Set(S.me.themes || []);
    const rest = ['tree', 'bg'].flatMap((p) => ((cat.themes || {})[p] || []).filter((x) => x.premium && !owned.has(`${p}:${x.id}`)).map((x) => [p, x]));
    if (pay && tb.all != null && rest.length > 1) {
      const rf = rest.reduce((a, [, x]) => a + x.uzs, 0), price = Math.max(1000, Math.floor(rf * (100 - tb.all) / 100000 + 0.5) * 1000);
      const nt = rest.filter(([p]) => p === 'tree').length, nb = rest.length - nt;
      slides.push({ vis: `<div class="wn-thm">${rest.slice(0, 6).map(([p, x]) => `<img src="${thImg(p, x.id, true)}" alt="">`).join('')}</div>`,
        title: 'Barcha bezaklar birga', text: `${[nt ? nt + ' ta archa' : '', nb ? nb + ' ta fon' : ''].filter(Boolean).join(' va ')} — hammasi sizniki. <b>Xohlagan payt almashtirasiz.</b>`,
        price: [rest.length + ' ta bezak', price, rf], btn: 'Archamni bezash', go: themeSheet });
    }
    const R = S.me.ref;
    if (R) {
      const cur = R.count % R.goal;
      slides.push({ vis: `<div class="wn-ref"><div class="ref-dots">${Array.from({ length: R.goal }, (_, i) => `<span class="${i < cur ? 'on' : ''}"></span>`).join('')}</div>
          <div class="wn-gift"><img src="${IMG}ball-kristall.png?v=3" alt="">= bepul premium o'yinchoq</div></div>`,
        title: `${R.goal} do'st — 1 o'yinchoq bepul`, text: `Archangiz havolasini yuboring. <b>${R.goal} kishi u orqali kirib, o'z archasini ochsa</b> — premium o'yinchoq sizga sovg'a.`,
        btn: R.avail ? "Sovg'ani olish" : "Do'stlarga yuborish", go: () => (R.avail ? refSheet() : S.myTree && shareTree(S.myTree)) });
    }
    if (S.me.contest) {
      slides.push({ vis: `<div class="wn-pod"><div><span>2</span></div><div><img src="${IMG}ball-yulduz.png?v=3" alt=""><span>1</span></div><div><span>3</span></div></div>`,
        title: 'Yangi yil konkursi: kimning archasi yorqinroq?', text: "Archangizga osilgan <b>har bir o'yinchoq — sizga ochko</b>, qimmatrog'i ko'proq. G'oliblar 1-yanvar kechasi e'lon qilinadi.",
        btn: "Reytingni ko'rish", go: contestSheet });
    }
    if (S.myTree) {
      const u = storyUrl(S.myTree);
      slides.push({ vis: `<div class="wn-st"><img src="${u}" alt=""></div>`,
        title: 'Story va kanalga joylash', text: "Archangiz rasmi <b>o'zi tayyorlanadi.</b> Bir bosishda — storyga, kanalga yoki guruhga.",
        btn: 'Archamni ulashish', go: () => shareTree(S.myTree) });
    }
    if (!S.me.letter) {
      const at = new Date(S.me.letterAt);
      slides.push({ vis: `<div class="wn-env"><div class="env"><div class="seal">${initials(S.me.name)}</div></div><em>${at.getFullYear()}-yil 31-dekabr, 23:59</em></div>`,
        title: "O'zimga maktub", text: "Kelasi yilgi o'zingizga xat yozing. <b>Bot uni bir yildan keyin sizga yuboradi.</b> Bepul.",
        btn: 'Xat yozish', go: letterSheet });
    }
    if (!slides.length) return;
    let i = 0;
    const bg = h(`<div class="wn"><div class="wn-top"><span data-n></span><button data-skip>O'tkazib yuborish</button></div>
      <div class="wn-track" data-track>${slides.map((x) => `<section><div class="wn-vis">${x.vis}</div><h2>${x.title}</h2><p>${x.text}</p>
        ${x.price ? `<div class="wn-price"><small>${x.price[0]}</small><b>${money(x.price[1])}</b>${x.price[2] ? `<s>${money(x.price[2])}</s>` : ''}</div>` : ''}</section>`).join('')}</div>
      <div class="wn-dots">${slides.map(() => '<i></i>').join('')}</div>
      <button class="btn gold" data-go></button><button class="wn-next" data-next></button></div>`);
    document.body.appendChild(bg);
    const track = bg.querySelector('[data-track]'), go = bg.querySelector('[data-go]'), next = bg.querySelector('[data-next]');
    const show = (n) => {
      i = Math.max(0, Math.min(slides.length - 1, n));
      track.style.transform = `translateX(${-i * 100}%)`;
      bg.querySelector('[data-n]').textContent = `Yangilik · ${i + 1}/${slides.length}`;
      bg.querySelectorAll('.wn-dots i').forEach((d, j) => d.classList.toggle('on', j === i));
      go.textContent = slides[i].btn;
      next.textContent = i === slides.length - 1 ? 'Yopish' : 'Keyingisi →';
    };
    const close = () => bg.remove();
    bg.querySelector('[data-skip]').onclick = close;
    next.onclick = () => { haptic(); if (i === slides.length - 1) close(); else show(i + 1); };
    go.onclick = () => { haptic(); const f = slides[i].go; close(); f(); };
    let x0 = null;
    track.addEventListener('touchstart', (e) => { x0 = e.touches[0].clientX; }, { passive: true });
    track.addEventListener('touchend', (e) => {
      if (x0 == null) return;
      const dx = e.changedTouches[0].clientX - x0; x0 = null;
      if (Math.abs(dx) > 40) { haptic(); show(i + (dx < 0 ? 1 : -1)); }
    });
    show(0);
  }

  // ------------------------------------------------------------ kanalga joylash
  async function channelPost() {
    haptic();
    const r = await api('POST', '/api/channel');
    if (!r.ok) {
      if (r.code === 'start' && r.link) { toast('Avval botga /start bosing'); return openLink(r.link); }
      return toast(r.message || 'Xatolik');
    }
    toast('Bot chatida kanalni tanlang 📢');
    if (r.link) setTimeout(() => openLink(r.link), 500);
  }

  // ------------------------------------------------------------ do'st chaqirish
  const REF_IMG = { kristall: 'Kristall', naqsh: 'Naqshli', musiqa: 'Musiqali', salyut: 'Salyut' };
  const initials = (n) => esc(String(n || '?').trim().charAt(0).toUpperCase() || '?');
  async function refSheet() {
    haptic();
    const r = await api('GET', '/api/ref');
    if (!r.ok || !r.ref) return toast(r.message || "Hozircha o'chirilgan");
    const R = r.ref;
    S.me.ref = { ...S.me.ref, ...R };
    if (R.avail) return refRewardSheet(R);
    const cur = R.count % R.goal, left = R.goal - cur;
    const friends = R.friends || [];
    const bg = sheet(`<div class="center eyebrow">Do'st chaqiring</div>
      <h2 class="h2 center" style="margin:6px 0 4px">${R.goal} do'st — 1 premium o'yinchoq bepul</h2>
      <p class="muted center" style="margin:0 0 6px">Kimdir sizning havolangiz orqali kirib, o'z archasini ochsa — hisoblanadi</p>
      <div class="ref-dots">${Array.from({ length: R.goal }, (_, i) => i < cur
        ? `<span class="on">${initials((friends[cur - 1 - i] || {}).name)}</span>` : '<span></span>').join('')}</div>
      <p class="ref-left">${cur} / ${R.goal} · ${left === 1 ? 'yana bitta do\'st qoldi' : 'yana ' + left + " ta do'st qoldi"}</p>
      <div class="ref-bar"><i style="width:${Math.round(cur / R.goal * 100)}%"></i></div>
      <div class="ref-gift"><img src="${IMG}ball-kristall.png?v=3" alt=""><div><b>Sovg'a: istalgan premium o'yinchoq</b>
        <small>Kristall, Naqshli, Musiqali yoki Salyut — o'zingiz tanlaysiz. Xohlagan do'stingiz archasiga osasiz.</small></div></div>
      ${R.claimed ? `<p class="muted center" style="font-size:12.5px;margin:-4px 0 10px">Shu paytgacha ${R.claimed} ta o'yinchoq oldingiz · jami ${R.count} do'st</p>` : ''}
      <button class="btn gold" data-send>${icon('send')}Do'stlarga yuborish</button>
      <p class="muted center" style="font-size:12px;margin-top:10px">Archangiz havolasi — o'zi taklif havolasi, alohida kod shart emas</p>`);
    bg.querySelector('[data-send]').onclick = () => { bg.remove(); if (S.myTree) shareTree(S.myTree); };
  }

  function refRewardSheet(R) {
    let pick = R.kinds[0];
    const friends = (R.friends || []).slice(0, 3);
    const bg = sheet(`<div class="confetti-bg"></div><img class="ball-big" data-big src="${IMG}ball-${pick}.png?v=3" alt="">
      <div class="center eyebrow">Sovg'a tayyor</div>
      <h2 class="h2 center" style="margin:6px 0 4px">${R.count} ta do'stingiz qo'shildi!</h2>
      <p class="muted center" style="margin:0 0 12px">Bepul premium o'yinchoqni tanlang. U hisobingizga tushadi — xohlagan do'stingiz archasiga osasiz.</p>
      <div class="ref-pick">${R.kinds.map((k) => `<button data-k="${k}" class="${k === pick ? 'on' : ''}"><img src="${IMG}ball-${k}.png?v=3" alt=""><small>${REF_IMG[k] || k}</small></button>`).join('')}</div>
      ${friends.length ? `<div class="ref-list">${friends.map((f) => `<div><span>${initials(f.name)}</span><b>${esc(f.name)}</b><em>✓ archa ochdi</em></div>`).join('')}</div>` : ''}
      <button class="btn gold" data-claim>${esc(REF_IMG[pick] || '')} o'yinchoqni olish</button>`);
    const claim = bg.querySelector('[data-claim]');
    bg.querySelectorAll('[data-k]').forEach((b) => (b.onclick = () => {
      haptic(); pick = b.dataset.k;
      bg.querySelectorAll('[data-k]').forEach((x) => x.classList.toggle('on', x === b));
      bg.querySelector('[data-big]').src = `${IMG}ball-${pick}.png?v=3`;
      claim.textContent = (REF_IMG[pick] || '') + ' o\'yinchoqni olish';
    }));
    claim.onclick = async () => {
      claim.disabled = true;
      const r = await api('POST', '/api/ref/claim', { kind: pick });
      claim.disabled = false;
      if (!r.ok) return toast(r.message || 'Xatolik');
      if (tg && tg.HapticFeedback) tg.HapticFeedback.notificationOccurred('success');
      S.me.credits = r.credits; S.me.ref = { ...S.me.ref, ...r.ref };
      bg.remove();
      toast(`🎁 ${REF_IMG[pick]} o'yinchoq hisobingizda — do'stingiz archasiga osing`);
      if (S.myTree) myTreeScreen();
    };
  }

  // ------------------------------------------------------------ tabrik qutisi
  // Havola (startapp=q…): ochgan odam ismini yozadi → quti ochiladi, otashin, ismi oltin harflarda, tabrik matni.
  // Animatsiya — GSAP timeline (static/vendor/gsap.min.js, faqat shu ekranda yuklanadi)
  const CARD_TPL = { oila: 'Oilaga', sevgi: 'Sevgan insonga', dost: "Do'stlarga", hamkasb: 'Hamkasblarga', mijoz: 'Mijozlarga' };
  const CARD_TEXT = {
    oila: "Yangi yil uyingizga xotirjamlik va baraka olib kirsin. Dasturxoningiz to'kin, yaqinlaringiz doim yoningizda bo'lsin.",
    sevgi: "Bu yil ham sen bilan birga kutib olayotganimdan baxtliman. Har kuning kulgi bilan boshlansin, orzularing birin-ketin ushalsin.",
    dost: "Yangi yilda omad sendan bir qadam ham uzoqlashmasin. Birga kulgan kunlarimiz yana ko'p bo'lsin!",
    hamkasb: "Birga ishlagan bir yil uchun rahmat. Yangi yil yangi g'oyalar, katta natijalar va tinch dam olish kunlari olib kelsin.",
    mijoz: "Bizni tanlaganingiz uchun rahmat. Yangi yilda ishlaringiz rivoj topsin, xonadoningizdan baraka arimasin.",
  };
  const tr = (s) => (window.ArchaI18n && ArchaI18n.t ? ArchaI18n.t(s) : s);
  let gsapP = null;
  function loadGsap() {
    if (window.gsap) return Promise.resolve(true);
    if (!gsapP) gsapP = new Promise((res) => {
      const s = document.createElement('script');
      s.src = '/static/vendor/gsap.min.js?v=1';
      s.onload = () => res(true);
      s.onerror = () => res(false);
      document.head.appendChild(s);
    });
    return Promise.race([gsapP, new Promise((res) => setTimeout(() => res(false), 4000))]);
  }
  const snowHtml = () => Array.from({ length: 42 }, (_, i) => {
    const r = (k) => rand(i + 7, k);
    return `<i style="left:${(r(1) * 100).toFixed(1)}%;width:${(2 + r(2) * 3).toFixed(1)}px;height:${(2 + r(2) * 3).toFixed(1)}px;opacity:${(0.3 + r(3) * 0.6).toFixed(2)};animation-duration:${(7 + r(4) * 9).toFixed(1)}s;animation-delay:-${(r(5) * 16).toFixed(1)}s"></i>`;
  }).join('');
  const clockHtml = () => {
    const c = countdownParts();
    return `<div class="tq-clock" data-count>${[['d', 'kun'], ['h', 'soat'], ['m', 'daqiqa'], ['s', 'soniya']].map(([k, l]) =>
      `<span><b data-k="${k}">${pad(c[k])}</b><small>${l}</small></span>`).join('')}</div>`;
  };

  async function cardScreen(code) {
    const r = await api('GET', '/api/card?code=' + code);
    if (!r.ok) { toast(r.message || 'Xatolik'); return S.myTree ? myTreeScreen() : createScreen(); }
    const gs = await loadGsap();
    if (HANDS[r.box]) return handScreen(r, code, gs);
    const ask = !r.mine && !r.opened;
    const gift = GIFTS[r.box];
    const el = setMain(`<div class="tq${gift ? ` tq-x tq-${r.box}` : ''}" data-tq${gift ? ` style="background-image:url(${IMG}box/bg-${gift.bg}.webp${GIFTV})"` : ''}>
      <div class="tq-snow">${snowHtml()}</div>
      <div class="tq-glow" data-glow></div>
      <header class="tq-head" data-head>
        <div class="tq-eb">${esc(r.sender)}dan sizga</div>
        <h1 class="tq-title">Yangi yil sovg'asi</h1>
        ${clockHtml()}
      </header>
      ${gift ? `<canvas class="tq-fx" data-fx></canvas><div class="tq-flash" data-flash></div>` : ''}
      <div class="tq-stage" data-stage>${gift ? giftStage(r.box) : `
        <img class="tq-box" data-box src="${IMG}box/box-${r.box}.webp" alt="">
        <img class="tq-body" data-body src="${IMG}box/body-${r.box}.webp" alt="">
        <img class="tq-lid" data-lid src="${IMG}box/lid-${r.box}.webp" alt="">`}
      </div>
      <section class="tq-reveal" data-reveal>
        <div class="tq-eb">Yangi yil muborak</div>
        <div class="tq-name" data-name data-notr></div>
        <p class="tq-msg" data-msg data-notr></p>
        <div class="tq-from" data-from><span data-notr>— ${esc(r.sender)}</span></div>
        <div data-toy></div>
        ${r.photo || r.audio ? '<div class="tq-inside" data-inside></div>' : ''}
      </section>
      ${ask ? `<div class="tq-sheet" data-ask>
        ${r.mode === 'all' ? `<h2 class="tq-h">Ismingizni yozing</h2>
          <p class="tq-sub">Quti faqat siz uchun ochiladi</p>
          <input class="tq-in" data-nm maxlength="40" autocomplete="given-name" value="${esc((S.me && S.me.name) || '')}">
          <div class="err" data-err></div>`
          : `<h2 class="tq-h">${esc(r.to)}, sizga sovg'a bor</h2><p class="tq-sub">${gift ? gift.hint : 'Qutini oching'}</p><div class="err" data-err></div>`}
        <button class="btn gold" data-go>🎁 Sovg'ani ochish</button></div>` : ''}
      <div class="tq-sheet tq-acts" data-acts></div>
    </div>`);
    tickCountdown(el);
    const q = (k) => el.querySelector(k);
    const fill = (name) => {
      q('[data-name]').textContent = name;
      const text = r.tpl ? tr(r.text) : r.text;
      q('[data-msg]').innerHTML = text.split(/\s+/).filter(Boolean).map((w) => `<span class="w">${esc(w)}</span>`).join(' ');
      q('[data-toy]').innerHTML = toyHtml(r);
      if (q('[data-inside]')) cardInside(q('[data-inside]'), r, code);
      q('[data-acts]').innerHTML = actsHtml(r);
      bindActs(el, r, code);
    };
    if (!ask) { fill(r.opened || r.to || "Do'stim"); return reveal(el, gs, true); }
    const go = async () => {
      const btn = q('[data-go]'), nm = q('[data-nm]');
      const name = nm ? nm.value.trim() : r.to;
      if (!name) { q('[data-err]').textContent = 'Ismingizni yozing'; nm.focus(); return; }
      btn.disabled = true;
      const res = await api('POST', '/api/card/open', { code, name });
      btn.disabled = false;
      if (!res.ok) { q('[data-err]').textContent = res.message || 'Xatolik'; return; }
      if (nm) nm.blur();
      r.opened = res.name;
      fill(res.name);
      reveal(el, gs, false);
    };
    q('[data-go]').onclick = go;
    if (q('[data-nm]')) q('[data-nm]').onkeydown = (e) => { if (e.key === 'Enter') go(); };
    if (r.mode === 'one') q('[data-box]').onclick = go;
  }

  // Quti ichidagi surat va ovozli tabrik (faqat ochgan odam va egasiga beriladi)
  function cardInside(box, r, code) {
    box.innerHTML = `${r.photo ? '<div class="tq-photo" data-cph><span class="spinner"></span></div>' : ''}
      ${r.audio ? `<button class="tq-voice" data-cvo disabled><i>▶</i><span><b>Ovozli tabrik</b><small>${esc(r.sender)}ning ovozi</small></span><em class="tq-wave">${'<u></u>'.repeat(14)}</em></button>` : ''}`;
    const load = async (what) => {
      try {
        const res = await fetch(`/api/card/media/${what}?code=${encodeURIComponent(code)}`, { headers: { Authorization: authHeader() } });
        return res.ok ? URL.createObjectURL(await res.blob()) : null;
      } catch (_) { return null; }
    };
    if (r.photo) load('photo').then((u) => { const el = box.querySelector('[data-cph]'); if (!u) { el.remove(); return; } el.innerHTML = `<img src="${u}" alt="">`; el.onclick = () => el.classList.toggle('big'); refit(); });
    if (r.audio) load('audio').then((u) => {
      const b = box.querySelector('[data-cvo]');
      if (!u) { b.remove(); return; }
      const au = new Audio(u);
      b.disabled = false;
      const set = (on) => { b.classList.toggle('play', on); b.querySelector('i').textContent = on ? '❚❚' : '▶'; };
      au.onended = () => set(false);
      au.onpause = () => set(false);
      au.onplay = () => { set(true); if (music) music.pause(); };
      b.onclick = () => (au.paused ? au.play().catch(() => {}) : au.pause());
      const stop = new MutationObserver(() => { if (!box.isConnected) { stop.disconnect(); au.pause(); } });
      stop.observe(document.getElementById('app'), { childList: true });
    });
    // surat yuklangach plashka balandligi o'zgaradi — sovg'a joyini qayta hisoblash
    function refit() {
      const tq = box.closest('.tq-x.done');
      if (!tq) return;
      const f = giftFit(tq), sg = tq.querySelector('[data-stage]');
      sg.style.transform = `translateY(${f.y}px) scale(${f.scale})`; sg.style.opacity = f.hide ? 0 : '';
    }
  }

  function toyHtml(r) {
    if (!r.toy || r.mine || (!r.toyFree && !r.toyMine)) return '';
    const title = (S.catalog.premium.find((p) => p.kind === r.toy) || {}).title || r.toy;
    const sub = r.toyMine ? "Hisobingizda — do'stingiz archasiga osing" : r.tree ? '' : 'Archangizni yarating — hisobingizga tushadi';
    return `<div class="tq-gift"><img src="${IMG}ball-${r.toy}.png?v=3" alt=""><div><b>Quti ichida: ${esc(title)} 🎁</b>${sub ? `<small>${sub}</small>` : ''}</div>
      ${!r.toyMine && r.tree ? '<button class="btn gold small" data-toytake>Olish</button>' : ''}</div>`;
  }

  function actsHtml(r) {
    if (r.mine) {
      const st = r.stats || {};
      return `<div class="tq-mine"><b>Siz yaratgan quti</b><span>${st.opens || 0} kishi ochdi · ${st.trees || 0} archa ochdi · ${st.replies || 0} javob</span></div>
        <button class="btn gold" data-share>📤 Do'stlarga yuborish</button>
        <div class="tq-row"><button class="btn ghost" data-stats>📊 Kim ochdi</button><button class="btn ghost" data-home>🎄 Mening archam</button></div>`;
    }
    return `<div data-clockslot></div>
      <button class="btn gold" data-home>🎄 ${S.myTree ? 'Mening archam' : "O'z archamni ochish"}</button>
      <div class="tq-row"><button class="btn ghost" data-reply>💌 ${esc(r.sender)}ga javob</button><button class="btn ghost" data-make>🎁 Men ham quti yasayman</button></div>
      <p class="tq-note">Javobingiz ${esc(r.sender)}ning archasiga o'yinchoq bo'lib osiladi</p>`;
  }

  function bindActs(el, r, code) {
    const q = (k) => el.querySelector(k);
    const home = () => (S.myTree ? myTreeScreen() : createScreen());
    if (q('[data-home]')) q('[data-home]').onclick = () => { if (!S.myTree && r.toyFree && !r.mine) sessionStorage.setItem('archa-card-toy', code); home(); };
    if (q('[data-reply]')) q('[data-reply]').onclick = () => openTree(String(r.owner));
    if (q('[data-make]')) q('[data-make]').onclick = () => { if (S.myTree) return cardCreateSheet(); sessionStorage.setItem('archa-card-make', '1'); if (r.toyFree) sessionStorage.setItem('archa-card-toy', code); createScreen(); };
    if (q('[data-share]')) q('[data-share]').onclick = () => cardShare(r.link);
    if (q('[data-stats]')) q('[data-stats]').onclick = () => cardsSheet();
    if (q('[data-toytake]')) q('[data-toytake]').onclick = async (e) => {
      e.currentTarget.disabled = true;
      const res = await api('POST', '/api/card/toy', { code });
      if (!res.ok) { toast(res.message); return; }
      notify('success');
      S.me.credits = res.credits; r.toyMine = true; r.toyFree = false;
      q('[data-toy]').innerHTML = toyHtml(r);
      toast("🎁 O'yinchoq hisobingizda — do'stingiz archasiga osing");
    };
  }

  // Yangi yil sovg'alari: har birining o'z ochilish animatsiyasi (boxfx.js zarrachalari bilan)
  const GIFTV = '?v=1';
  const GIFTS = {
    konvert: { name: 'Konvert', bg: 'muz', hint: 'Konvertni oching' },
    quti: { name: "Sovg'a qutisi", bg: 'krem', hint: 'Qutini oching' },
    shar: { name: 'Archa shari', bg: 'krem', hint: 'Sharni oching' },
    raketa: { name: 'Salyut', bg: 'qizil', hint: 'Raketani uchiring' },
  };
  const giftSrc = (part, id) => `${IMG}box/${part}-${id}.webp${GIFTV}`;
  // «Kattalashtir» tabrik: qo'l barmoqlari orasida mitti xat — oluvchi ekranni kattalashtirib o'qiydi
  const HANDV = '?v=2';
  const HANDS = {   // x, y — mitti xat turadigan joy (rasm kengligiga nisbatan, %)
    ayiq: { name: 'Ayiqcha', x: 55.6, y: 57.4, bg: '#f3efe6' },
    qorbobo: { name: 'Qorbobo', x: 56.4, y: 50.8, bg: '#f7f3e8' },
    yeti: { name: 'Yeti', x: 58.2, y: 55.6, bg: '#f8f4e9' },
  };
  const HAND_CALLS = ["do'stim", 'jonim', "o'quvchim", 'onajon', 'dadajon', 'qizim', "o'g'lim", 'ustozim'];
  const HAND_BIGS = ['KATTALASHTIR!', 'YAQINROQ KEL!', "O'QIB KO'R!", 'DIQQAT!', 'SIR BOR!'];
  const bigFont = (t) => `font-size:min(8.3cqw, ${Math.round(1080 / Math.max(10, [...t].length)) / 10}cqw)`;
  const HAND_TINY = ["Ta'tilda uy vazifasi yo'q!", "Seni juda sog'indim", "Bu yil eng zo'r yil bo'ladi!", "Sendan zo'ri yo'q!", "Hammasi yaxshi bo'ladi"];
  const handSrc = (id) => `${IMG}hand/${id}.webp${HANDV}`;
  const cardBoxSrc = (b) => (HANDS[b] ? handSrc(b) : GIFTS[b] ? giftSrc('box', b) : `${IMG}box/box-${b}.webp`);

  function handScreen(r, code, gs) {
    const h = HANDS[r.box];
    const ask = !r.mine && !r.opened;
    const sign = r.sign || r.sender;
    const el = setMain(`<div class="tq tk" data-tq style="background:${h.bg}">
      <div class="tk-view" data-view>
        <div class="tk-stage" data-kst style="--x:${h.x}%;--y:${h.y}%">
          <img src="${handSrc(r.box)}" alt="" draggable="false">
          <div class="tk-call" data-notr>${esc(r.call || "do'stim")},</div>
          <div class="tk-big" data-notr style="${bigFont(r.big || 'KATTALASHTIR!')}">${esc(r.big || 'KATTALASHTIR!')}</div>
          <div class="tk-tiny pulse" data-tiny data-notr>${esc(r.tiny || '')}</div>
          <div class="tk-sign" data-notr>${esc(sign)}</div>
        </div>
      </div>
      <div class="tk-vig"></div>
      <canvas class="tk-fx" data-fx></canvas>
      <button class="tk-back" data-back>🤏 Kichraytiring — orqaga</button>
      <div class="tk-hint" data-hint><b>🤏 Ikki barmoq bilan kattalashtiring</b><small>yoki mitti xatni bosing</small></div>
      <div class="tk-panel" data-panel>
        ${ask && r.mode === 'all' ? `<div data-ask><h2 class="tq-h">Ismingizni yozing</h2>
          <p class="tq-sub">Xat faqat siz uchun ochiladi</p>
          <input class="tq-in" data-nm maxlength="40" autocomplete="given-name" value="${esc((S.me && S.me.name) || '')}">
          <div class="err" data-err></div><button class="btn gold" data-go>💌 Xatni ochish</button></div>` : ''}
        <div class="tk-body" data-body>
          <section class="tk-card"><div class="tk-to" data-name data-notr></div><p class="tk-msg" data-msg data-notr></p>
            <div class="tk-from" data-notr>— ${esc(sign)}</div></section>
          <div data-toy></div>
          ${r.photo || r.audio ? '<div class="tq-inside" data-inside></div>' : ''}
          <div class="tk-acts" data-acts></div>
        </div>
      </div>
    </div>`);
    const q = (k) => el.querySelector(k);
    const view = q('[data-view]'), stage = q('[data-kst]'), panel = q('[data-panel]'), tiny = q('[data-tiny]');
    const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    const hasG = gs && window.gsap && !reduce;
    const fx = window.BoxFX && !reduce ? BoxFX.create(q('[data-fx]')) : null;
    const leave = new MutationObserver(() => { if (!el.isConnected) { leave.disconnect(); if (fx) fx.stop(); } });
    leave.observe(document.getElementById('app'), { childList: true });
    // geometriya: mitti xat markazi ekranning yuqori uchdan biriga, eni ekranning ~86% iga keladi
    const geo = () => {
      const w = stage.offsetWidth, vw = view.clientWidth, vh = view.clientHeight;
      const ox = w * (h.x / 100 + 0.12), oy = w * (h.y / 100);
      const z = Math.min(4.4, (vw * 0.86) / (w * 0.24));
      return { z, dx: vw / 2 - (stage.offsetLeft + ox), dy: vh * 0.3 - (stage.offsetTop + oy) };
    };
    stage.style.transformOrigin = `${h.x + 12}% ${h.y}%`;
    let cur = 1, zoomed = false, opened = false, tw = null;
    // s — kattalik; chegaradan o'tsa rezinadek qarshilik qiladi. --p (0…1) bilan chuqurlik effektlari boshqariladi
    const apply = (s, raw) => {
      const g = geo();
      if (raw) s = s > g.z ? g.z + (s - g.z) * 0.22 : s < 1 ? 1 - (1 - s) * 0.35 : s;
      cur = s;
      const p = Math.max(0, Math.min(1, (s - 1) / (g.z - 1)));
      stage.style.transform = `translate(${g.dx * p}px, ${g.dy * p}px) scale(${s})`;
      el.style.setProperty('--p', p.toFixed(3));
      tiny.classList.toggle('pulse', p < 0.02 && !zoomed);
      return p;
    };
    const to = (s, dur, ease, done) => {
      if (tw) tw.kill();
      if (!hasG) { apply(s); if (done) done(); return; }
      const o = { s: cur };
      tw = gsap.to(o, { s, duration: dur, ease, onUpdate: () => apply(o.s), onComplete: () => { tw = null; if (done) done(); } });
    };
    const words = (t) => t.split(/\s+/).filter(Boolean).map((w) => `<span class="w">${esc(w)}</span>`).join(' ');
    const fill = (name) => {
      q('[data-name]').textContent = `${name} uchun ✨`;
      q('[data-msg]').innerHTML = words(r.tpl ? tr(r.text) : r.text);
      q('[data-toy]').innerHTML = toyHtml(r);
      if (q('[data-inside]')) cardInside(q('[data-inside]'), r, code);
      q('[data-acts]').innerHTML = actsHtml(r);
      bindActs(el, r, code);
    };
    const showBody = () => {
      const body = q('[data-body]');
      body.classList.add('on');
      if (!hasG) return;
      gsap.fromTo(body.querySelector('.tk-card'), { autoAlpha: 0, y: 14, rotation: -1.5 }, { autoAlpha: 1, y: 0, rotation: 0, duration: 0.6, ease: 'back.out(1.6)' });
      gsap.fromTo(body.querySelectorAll('.tk-msg .w'), { autoAlpha: 0, y: 6 }, { autoAlpha: 1, y: 0, duration: 0.4, stagger: { amount: 0.8 }, delay: 0.25 });
      gsap.fromTo(body.querySelectorAll('.tk-from, [data-toy], [data-inside], .tk-acts'), { autoAlpha: 0, y: 8 }, { autoAlpha: 1, y: 0, duration: 0.4, stagger: 0.08, delay: 0.9 });
    };
    const openPanel = () => {
      panel.classList.add('on');
      if (hasG) gsap.fromTo(panel, { yPercent: 105 }, { yPercent: 0, duration: 0.6, ease: 'power3.out' });
    };
    const closePanel = () => {
      if (!panel.classList.contains('on')) return;
      if (document.activeElement && panel.contains(document.activeElement)) document.activeElement.blur();
      if (!hasG) { panel.classList.remove('on'); return; }
      gsap.to(panel, { yPercent: 105, duration: 0.4, ease: 'power2.in', onComplete: () => panel.classList.remove('on') });
    };
    // birinchi ochilish: ism / ochildi deb yozish; keyingi safar faqat panel qaytadi
    const first = async () => {
      opened = true;
      if (!ask) { fill(r.opened || r.to || "Do'stim"); openPanel(); return showBody(); }
      if (r.mode === 'one') {
        const res = await api('POST', '/api/card/open', { code, name: r.to });
        r.opened = res.ok ? res.name : r.to;
        fill(r.opened); openPanel(); return showBody();
      }
      openPanel();
      const go = async () => {
        const btn = q('[data-go]'), nm = q('[data-nm]');
        const name = nm.value.trim();
        if (!name) { q('[data-err]').textContent = 'Ismingizni yozing'; nm.focus(); return; }
        btn.disabled = true;
        const res = await api('POST', '/api/card/open', { code, name });
        btn.disabled = false;
        if (!res.ok) { q('[data-err]').textContent = res.message || 'Xatolik'; return; }
        nm.blur(); r.opened = res.name;
        q('[data-ask]').remove();
        fill(res.name); showBody();
      };
      q('[data-go]').onclick = go;
      q('[data-nm]').onkeydown = (e) => { if (e.key === 'Enter') go(); };
    };
    // xat «yonadi»: oltin nur yugurib o'tadi, atrofga uchqunlar sochiladi
    const sparkle = () => {
      tiny.classList.remove('lit'); void tiny.offsetWidth; tiny.classList.add('lit');
      if (!fx) return;
      const b = tiny.getBoundingClientRect(), x = b.left + b.width / 2, y = b.top + b.height / 2;
      fx.burst(x, y, 34, { kind: 'spark', sp: [160, 380], k: 3, g: 60, life: 0.9, size: 2.2, col: ['#f1d391', '#e3b55a', '#fff3c9'] });
      fx.burst(x, y, 26, { kind: 'conf', sp: [180, 420], a0: -Math.PI / 2, spread: Math.PI * 1.4, k: 1.6, g: 300, life: 2, size: 4, col: ['#9e1b2a', '#1f5a3a', '#e3b55a', '#ffffff'] });
      for (let i = 0; i < 16; i++) fx.add({ kind: 'glit', x: x + (Math.random() - 0.5) * b.width * 1.2, y: y + (Math.random() - 0.5) * 60, vx: 0, vy: -10 - Math.random() * 20, k: 0.5, g: 0, life: 1.2 + Math.random(), size: 3 + Math.random() * 3, col: ['#f1d391', '#fff'], delay: Math.random() * 0.6 });
    };
    const zoomIn = () => {
      to(geo().z, 0.75 * (1 - Math.max(0, (cur - 1) / (geo().z - 1))) + 0.35, 'back.out(1.5)', () => {
        if (zoomed) return;
        zoomed = true; el.classList.add('zoomed');
        haptic('success'); sparkle();
        setTimeout(() => { if (!zoomed) return; if (!opened) first(); else openPanel(); }, 380);
      });
    };
    const zoomOut = () => {
      zoomed = false; el.classList.remove('zoomed');
      haptic(); closePanel();
      to(1, 1.1, 'elastic.out(1, 0.55)');
    };
    const toggle = () => (zoomed ? zoomOut() : zoomIn());
    // ikki barmoq: oldinga-orqaga erkin, qo'yib yuborilganda yaqin holatga «sakraydi»
    let d0 = 0, s0 = 1;
    const dist = (t) => Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY);
    el.addEventListener('touchstart', (e) => {
      if (e.touches.length !== 2) return;
      if (tw) { tw.kill(); tw = null; }
      d0 = dist(e.touches); s0 = cur;
    }, { passive: true });
    el.addEventListener('touchmove', (e) => {
      if (e.touches.length !== 2 || !d0) return;
      e.preventDefault();
      const p = apply(s0 * dist(e.touches) / d0, true);
      if (zoomed && p < 0.9) closePanel();
    }, { passive: false });
    el.addEventListener('touchend', (e) => {
      if (!d0 || e.touches.length >= 2) return;
      d0 = 0;
      const p = Math.max(0, Math.min(1, (cur - 1) / (geo().z - 1)));
      if (zoomed) { if (p < 0.75) zoomOut(); else { to(geo().z, 0.4, 'back.out(1.6)'); openPanel(); } } else if (p > 0.3) zoomIn(); else to(1, 0.6, 'elastic.out(1, 0.5)');
    });
    el.addEventListener('wheel', (e) => { if (!e.ctrlKey) return; e.preventDefault(); if (e.deltaY < 0 && !zoomed) zoomIn(); else if (e.deltaY > 0 && zoomed) zoomOut(); }, { passive: false });
    tiny.onclick = toggle;
    stage.ondblclick = toggle;
    q('[data-hint]').onclick = zoomIn;
    q('[data-back]').onclick = zoomOut;
  }

  function giftStage(id) {
    return `<img class="tq-box" data-box src="${giftSrc('box', id)}" alt="">`
      + (id === 'raketa' ? '<i class="tq-flame" data-flame></i>' : `<img class="tq-body" data-body src="${giftSrc('open', id)}" alt="">`)
      + (id === 'quti' ? `<img class="tq-lid" data-lid src="${giftSrc('lid', id)}" alt="">` : '')
      + '<i class="tq-seal" data-seal></i>';
  }

  // Ochilgan sovg'a matn plashkasi va pastki tugmalar oralig'iga sig'adigan joy (ekran balandligiga qarab)
  function giftFit(el) {
    const q = (k) => el.querySelector(k);
    const st = q('[data-stage]'), ac = q('[data-acts]');
    const clock = q('[data-head] .tq-clock');
    const extra = clock && q('[data-clockslot]') ? clock.offsetHeight + 14 : 0;
    const base = el.getBoundingClientRect().top;
    const top = q('[data-reveal]').getBoundingClientRect().bottom - base + 8;
    const bot = ac.getBoundingClientRect().top - base - extra - 4;
    const h = st.offsetHeight || 260;
    const scale = Math.max(0.2, Math.min(0.62, (bot - top) / h));
    return { y: Math.round((top + bot) / 2 - (st.offsetTop + h / 2)), scale, hide: scale < 0.3 };   // juda tor joyda sovg'a yashiriladi
  }

  function giftReveal(el, gs, instant, id) {
    const q = (k) => el.querySelector(k);
    el.classList.add('opened');
    const ask = q('[data-ask]');
    const words = el.querySelectorAll('.tq-msg .w');
    const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    const moveClock = () => { const slot = q('[data-clockslot]'), c = q('[data-head] .tq-clock'); if (slot && c) slot.appendChild(c); };
    if (!gs || !window.gsap || instant || reduce) {
      if (ask) ask.remove(); el.classList.add('done'); moveClock();
      const f = giftFit(el), sg = q('[data-stage]'); sg.style.transform = `translateY(${f.y}px) scale(${f.scale})`; sg.style.opacity = f.hide ? 0 : ''; return;
    }
    const stage = q('[data-stage]'), box = q('[data-box]'), body = q('[data-body]'), seal = q('[data-seal]');
    const fx = window.BoxFX ? BoxFX.create(q('[data-fx]')) : null;
    const leave = new MutationObserver(() => { if (!el.isConnected) { leave.disconnect(); if (fx) fx.stop(); } });
    leave.observe(document.getElementById('app'), { childList: true });
    const at = (fy = 0.5) => { const b = box.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height * fy]; };
    const GOLD = ['#fff3c9', '#f1d391', '#e3b55a'], CONF = ['#e2283b', '#f1c75a', '#2e9a52', '#ffffff', '#ff8fa3'];
    const fit = giftFit(el);
    const tl = gsap.timeline({ defaults: { ease: 'power3.out' }, paused: true });
    if (ask) tl.to(ask, { yPercent: 110, duration: 0.3, ease: 'power2.in', onComplete: () => ask.remove() }, 0);
    const T = ask ? 0.15 : 0;
    stage.classList.add('still');
    // tayyorgarlik (≈1.2s): har sovg'a o'zicha hayajonlanadi, ichidan nur yig'iladi
    tl.to(q('[data-head]'), { autoAlpha: 0, duration: 0.4, ease: 'power1.out' }, T + 0.1)
      .fromTo(q('[data-glow]'), { autoAlpha: 0, scale: 0.5 }, { autoAlpha: 0.8, scale: 0.9, duration: 1.2, ease: 'power1.in' }, T)
      .fromTo(seal, { autoAlpha: 0, scale: 0.4 }, { autoAlpha: 1, scale: 1.2, duration: 1.15, ease: 'power2.in' }, T);
    const pull = () => { if (!fx) return; const [x, y] = at(id === 'shar' ? 0.62 : 0.5); for (let i = 0; i < 26; i++) { const a = Math.random() * 6.283, r = 140 + Math.random() * 80; fx.add({ kind: 'dot', x: x + Math.cos(a) * r, y: y + Math.sin(a) * r, vx: -Math.cos(a) * r * 2.4, vy: -Math.sin(a) * r * 2.4, k: 0, g: 0, life: 0.4, size: 1.6 + Math.random() * 1.6, col: GOLD, delay: Math.random() * 0.8 }); } };
    tl.call(pull, null, T + 0.2);
    if (id === 'konvert') {
      tl.to(box, { keyframes: { rotation: [0, -3, 3, -5, 5, -7, 6, 0], scale: [1, 1.02, 1, 1.04, 1.02, 1.07, 1.05, 1.08] }, duration: 1.2, ease: 'none', transformOrigin: '50% 60%' }, T);
    } else if (id === 'shar') {
      tl.to(stage, { keyframes: { rotation: [0, -6, 7, -10, 11, -14, 12, -5, 0] }, duration: 1.2, ease: 'none', transformOrigin: '50% -60px' }, T);
    } else if (id === 'quti') {
      tl.to(box, { keyframes: [{ y: -18, scaleY: 1.04, scaleX: 0.97, duration: 0.15, ease: 'power2.out' }, { y: 0, scaleY: 0.93, scaleX: 1.06, duration: 0.12, ease: 'power2.in' },
        { y: 0, scaleY: 1, scaleX: 1, duration: 0.12 }, { y: -28, scaleY: 1.05, scaleX: 0.96, duration: 0.17, ease: 'power2.out' }, { y: 0, scaleY: 0.92, scaleX: 1.07, duration: 0.13, ease: 'power2.in' },
        { rotation: 2, scaleY: 1, scaleX: 1, duration: 0.06 }, { rotation: -2, duration: 0.06 }, { rotation: 2.5, duration: 0.06 }, { rotation: -2.5, duration: 0.06 }, { rotation: 0, scaleY: 0.9, scaleX: 1.08, duration: 0.15 }], transformOrigin: '50% 100%' }, T);
    } else {
      tl.to(stage, { keyframes: { x: [0, -1, 1.5, -2, 2, -2.5, 2.5, -3, 3, 0] }, duration: 1.2, ease: 'none' }, T)
        .fromTo(q('[data-flame]'), { autoAlpha: 0, scale: 0.3 }, { autoAlpha: 1, scale: 1, duration: 0.9, ease: 'power1.in' }, T + 0.3)
        .call(() => { if (!fx) return; const [x, y] = at(1); for (let i = 0; i < 18; i++) fx.add({ kind: 'smoke', x: x + (Math.random() - 0.5) * 40, y: y + 10, vx: (Math.random() - 0.5) * 80, vy: -10 - Math.random() * 30, k: 1.2, g: 0, life: 1.4, size: 16 + Math.random() * 10, col: 'rgba(255,255,255,.9)', delay: Math.random() * 0.8 }); fx.burst(x, y + 6, 30, { kind: 'spark', sp: [80, 220], a0: Math.PI / 2, spread: 1.6, k: 3, g: 200, life: 0.6, size: 1.8, col: GOLD }); }, null, T + 0.4);
    }
    // ochilish lahzasi
    const pop = T + 1.2;
    tl.addLabel('pop', pop)
      .fromTo(q('[data-flash]'), { autoAlpha: 0.85 }, { autoAlpha: 0, duration: 0.45, ease: 'power2.out', immediateRender: false }, 'pop')
      .to(seal, { autoAlpha: 0, scale: 2, duration: 0.35 }, 'pop')
      .to(q('[data-glow]'), { autoAlpha: 1, scale: 1.15, duration: 0.5 }, 'pop')
      .to(el, { keyframes: { x: [0, -7, 6, -4, 3, -1, 0], y: [0, 5, -4, 3, -2, 1, 0] }, duration: 0.45, ease: 'none' }, 'pop')
      .call(() => haptic('success'), null, 'pop');
    if (id === 'raketa') {
      const fly = -(stage.getBoundingClientRect().bottom + 40);
      let lastY = 0;
      tl.to(stage, { y: fly, duration: 0.85, ease: 'power2.in', onUpdate() { if (!fx) return; const [x, y] = at(1); if (Math.abs(y - lastY) > 4) { lastY = y; fx.add({ kind: 'spark', x, y, vx: (Math.random() - 0.5) * 60, vy: 120, k: 2, g: 120, life: 0.6, size: 2.2, col: GOLD }); fx.add({ kind: 'smoke', x, y: y + 8, vx: 0, vy: 20, k: 1, g: 0, life: 0.9, size: 9, col: 'rgba(255,240,220,.8)' }); } } }, 'pop')
        .call(() => fx && fx.peony(innerWidth / 2, innerHeight * 0.5, ['#ffffff', '#fff3c9', '#f1d391']), null, 'pop+=0.8')
        .call(() => fx && fx.peony(innerWidth * 0.26, innerHeight * 0.42, ['#c8f5d0', '#ffffff'], 46, 170), null, 'pop+=1.15')
        .call(() => fx && fx.peony(innerWidth * 0.75, innerHeight * 0.58, ['#ffffff', '#f1d391'], 46, 170), null, 'pop+=1.4');
    } else {
      tl.set(box, { autoAlpha: 0 }, 'pop')
        .fromTo(body, { autoAlpha: 1, scale: 0.82 }, { autoAlpha: 1, scale: 1, duration: 0.9, ease: 'elastic.out(1, 0.45)', transformOrigin: '50% 80%', immediateRender: false }, 'pop')
        .call(() => {
          if (!fx) return;
          const [x, y] = at(id === 'shar' ? 0.62 : 0.4);
          fx.burst(x, y, 44, { kind: 'spark', sp: [220, 460], k: 2.6, g: 120, life: 1.1, size: 2.4, col: GOLD });
          fx.burst(x, y, id === 'konvert' ? 50 : 80, { kind: 'conf', sp: [260, 560], a0: -Math.PI / 2, spread: Math.PI * (id === 'shar' ? 2 : 0.8), k: 1.5, g: 260, life: 2.6, size: 4, col: id === 'konvert' ? ['#e2283b', '#f1c75a', '#ffffff'] : CONF });
          if (id === 'quti') for (let i = 0; i < 7; i++) { const a = -Math.PI / 2 + (Math.random() - 0.5) * 1.2, sp = 420 + Math.random() * 220; fx.add({ kind: 'box', x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, k: 0.8, g: 700, life: 2.2, size: 8 + Math.random() * 6, vr: (Math.random() - 0.5) * 8, col: ['#2e8b57', '#d81f34', '#2a5bd7', '#c9a13a'][i % 4], delay: i * 0.05 }); }
        }, null, 'pop');
      if (id === 'quti') tl.set(q('[data-lid]'), { autoAlpha: 1 }, 'pop')
        .to(q('[data-lid]'), { keyframes: { x: [0, 110, 200, 280, 360], y: [0, -70, -95, -60, 40], rotation: [0, 30, 60, 95, 130], opacity: [1, 1, 1, 0.8, 0] }, duration: 1.3, ease: 'none' }, 'pop');
      tl.to(stage, { y: fit.y, scale: fit.scale, rotation: 0, autoAlpha: fit.hide ? 0 : 1, transformOrigin: '50% 50%', duration: 0.8, ease: 'power2.inOut' }, 'pop+=0.5');
    }
    tl.call(() => { if (fx) for (let i = 0; i < 60; i++) fx.add({ kind: 'glit', x: Math.random() * innerWidth, y: -10 - Math.random() * 60, vx: (Math.random() - 0.5) * 20, vy: 40 + Math.random() * 50, k: 0.3, g: 20, life: 2.6 + Math.random() * 1.4, size: 3 + Math.random() * 3, col: ['#f1d391', '#f1d391', '#fff'], delay: 0.3 + Math.random() * 2.6 }); }, null, 'pop');
    // matn: oltin ism → so'zlar → tugmalar (avvalgi ketma-ketlik)
    tl.fromTo(q('[data-reveal]'), { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.4 }, 'pop+=0.35')
      .fromTo(q('[data-name]'), { autoAlpha: 0, scale: 0.82, letterSpacing: '0.12em' }, { autoAlpha: 1, scale: 1, letterSpacing: '0em', duration: 0.9 }, 'pop+=0.4')
      .fromTo(words, { autoAlpha: 0, y: 8 }, { autoAlpha: 1, y: 0, duration: 0.5, stagger: { amount: 0.9, ease: 'power2.out' } }, 'pop+=0.9')
      .fromTo([q('[data-from]'), q('[data-toy]'), q('[data-inside]')].filter(Boolean), { autoAlpha: 0, y: 6 }, { autoAlpha: 1, y: 0, duration: 0.4 }, '>-0.25')
      .call(moveClock, null, 'pop+=1.5')
      .fromTo(q('[data-acts]'), { yPercent: 105, autoAlpha: 1 }, { yPercent: 0, autoAlpha: 1, duration: 0.55 }, 'pop+=1.5');
    tl.play();
  }

  // Ochilish lahzasi: silkinish → qopqoq uchadi (nur + otashin bilan birga) → oltin ism → so'zlar → tugmalar
  function reveal(el, gs, instant) {
    const q = (k) => el.querySelector(k);
    const gid = [...el.classList].map((c) => c.slice(3)).find((c) => GIFTS[c]);
    if (gid) return giftReveal(el, gs, instant, gid);
    el.classList.add('opened');
    const ask = q('[data-ask]');
    const words = el.querySelectorAll('.tq-msg .w');
    const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    const moveClock = () => { const slot = q('[data-clockslot]'), c = q('[data-head] .tq-clock'); if (slot && c) slot.appendChild(c); };
    if (!gs || !window.gsap) { if (ask) ask.remove(); el.classList.add('done'); moveClock(); return; }
    const drop = Math.round(window.innerHeight * 0.2);
    const tl = gsap.timeline({ defaults: { ease: 'power3.out' }, paused: true });
    if (ask) tl.to(ask, { yPercent: 110, duration: 0.3, ease: 'power2.in', onComplete: () => ask.remove() }, 0);
    tl.addLabel('shake', ask ? 0.15 : 0)
      .to(q('[data-box]'), { keyframes: { rotation: [0, -7, 6, -5, 3, 0] }, duration: 0.5, ease: 'none', transformOrigin: '50% 90%' }, 'shake')
      .addLabel('pop', 'shake+=0.45')
      .set(q('[data-box]'), { autoAlpha: 0 }, 'pop')
      .set([q('[data-body]'), q('[data-lid]')], { autoAlpha: 1 }, 'pop')
      .to(q('[data-lid]'), { y: -150, x: -70, rotation: -28, duration: 0.75, ease: 'power2.out' }, 'pop')
      .fromTo(q('[data-glow]'), { autoAlpha: 0, scale: 0.6 }, { autoAlpha: 1, scale: 1, duration: 0.6 }, 'pop')
      .call(() => { if (window.ArchaFX && !reduce) ArchaFX.play('salyut'); haptic('success'); }, null, 'pop+=0.05')
      .to(q('[data-head]'), { autoAlpha: 0, duration: 0.35, ease: 'power1.out' }, 'pop')
      .to(q('[data-stage]'), { y: drop, scale: 0.58, duration: 0.8, ease: 'power2.inOut' }, 'pop+=0.15')
      .fromTo(q('[data-reveal]'), { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.01 }, 'pop+=0.3')
      .fromTo(q('[data-name]'), { autoAlpha: 0, scale: 0.82, letterSpacing: '0.12em' }, { autoAlpha: 1, scale: 1, letterSpacing: '0em', duration: 0.9 }, 'pop+=0.3')
      .fromTo(words, { autoAlpha: 0, y: 8 }, { autoAlpha: 1, y: 0, duration: 0.5, stagger: { amount: 0.9, ease: 'power2.out' } }, 'pop+=0.8')
      .fromTo([q('[data-from]'), q('[data-toy]'), q('[data-inside]')].filter(Boolean), { autoAlpha: 0, y: 6 }, { autoAlpha: 1, y: 0, duration: 0.4 }, '>-0.25')
      .call(moveClock, null, 'pop+=1.4')
      .fromTo(q('[data-acts]'), { yPercent: 105, autoAlpha: 1 }, { yPercent: 0, autoAlpha: 1, duration: 0.55 }, 'pop+=1.4');
    if (instant || reduce) { tl.progress(1, true); moveClock(); } else tl.play();
  }

  function cardShare(link) {
    if (!link) return;
    shareLink(link, tr("Sizga Yangi yil sovg'asi bor 🎁 Qutini oching:"));
  }

  // Yaratish oynasi
  async function cardCreateSheet() {
    haptic();
    const bg = sheet('<div class="pf-load"><div class="spinner"></div></div>');
    bg.querySelector('.sheet').classList.add('tq-make');
    const r = await api('GET', '/api/cards');
    if (!r.ok) { bg.remove(); return toast(r.message || 'Xatolik'); }
    const st = { mode: 'all', to: '', tpl: 'oila', text: '', box: r.boxes[0], toy: '', audio: null, photo: null,
      call: tr("do'stim"), big: tr(HAND_BIGS[0]), tiny: tr(HAND_TINY[0]), sign: (S.myTree && S.myTree.title) || (S.me && S.me.name) || '' };
    const allBoxes = r.boxes.concat(r.hands || []);
    const credKinds = Object.keys(r.credits || {}).filter((k) => r.credits[k] > 0 && (S.catalog.premium || []).some((p) => p.kind === k));
    const render = () => {
      const locked = () => false;   // hamma sovg'a bir xil narxda
      bg.querySelector('.sheet').innerHTML = `<button class="pf-x" data-close>✕</button>
        <h2 class="h2 center">🎁 Tabrik qutisi</h2>
        <p class="muted center tq-lead">Havolani ochgan odam quti ochadi — otashin, ismi oltin harflarda, sizning tabrigingiz</p>
        <div class="tq-lbl">KIMGA</div>
        <div class="tq-seg"><button class="${st.mode === 'one' ? 'on' : ''}" data-mode="one">Bitta odamga</button><button class="${st.mode === 'all' ? 'on' : ''}" data-mode="all">Hammaga<small>kanal, guruh</small></button></div>
        ${st.mode === 'one' ? `<input class="dark-input tq-to" data-to maxlength="40" placeholder="Ismi" value="${esc(st.to)}">` : ''}
        <div class="tq-lbl">${HANDS[st.box] ? 'KATTALASHTIRGANDA OCHILADIGAN XAT' : 'TABRIK MATNI'}</div>
        <div class="tq-chips">${Object.entries(CARD_TPL).map(([k, l]) => `<button class="${st.tpl === k ? 'on' : ''}" data-tpl="${k}">${l}</button>`).join('')}<button class="${st.tpl === '' ? 'on' : ''}" data-tpl="">✍️ O'zim yozaman</button></div>
        ${st.tpl ? `<p class="tq-prev">${CARD_TEXT[st.tpl]}</p>` : `<textarea class="dark-input tq-ta" data-text maxlength="400" placeholder="Tabrigingiz…">${esc(st.text)}</textarea>`}
        <div class="tq-lbl">SOVG'A</div>
        <div class="tq-boxes">${allBoxes.map((b) => `<button class="${st.box === b ? 'on' : ''}${HANDS[b] ? ' hand' : ''}" data-bx="${b}"><img src="${cardBoxSrc(b)}" alt=""><small>${GIFTS[b] ? GIFTS[b].name : HANDS[b] ? '🤏 ' + HANDS[b].name : ''}</small>${locked(b) ? '<em>🔒</em>' : ''}</button>`).join('')}</div>
        ${HANDS[st.box] ? `<p class="tq-price" style="margin-top:10px">🤏 «Kattalashtir»: qo'l mitti xatni ushlab turadi — oluvchi ekranni kattalashtirib o'qiydi</p>
        <div class="tq-lbl">MUROJAAT</div>
        <div class="tq-chips">${HAND_CALLS.map(tr).map((c) => `<button class="${st.call === c ? 'on' : ''}" data-callp="${esc(c)}">${esc(c)}</button>`).join('')}</div>
        <input class="dark-input tq-to" data-call maxlength="20" placeholder="Murojaat" value="${esc(st.call)}">
        <div class="tq-lbl">SARLAVHA</div>
        <div class="tq-chips">${HAND_BIGS.map(tr).map((c) => `<button class="${st.big === c ? 'on' : ''}" data-bigp="${esc(c)}">${esc(c)}</button>`).join('')}</div>
        <input class="dark-input tq-to" data-big maxlength="18" placeholder="Sarlavha" value="${esc(st.big)}">
        <div class="tq-lbl">MITTI XAT · BARMOQLAR ORASIDA</div>
        <div class="tq-chips">${HAND_TINY.map(tr).map((c) => `<button class="${st.tiny === c ? 'on' : ''}" data-tinyp="${esc(c)}">${esc(c)}</button>`).join('')}</div>
        <input class="dark-input tq-to" data-tiny maxlength="60" placeholder="Qisqa xat" value="${esc(st.tiny)}">
        <div class="tq-lbl">IMZO</div>
        <input class="dark-input tq-to" data-sign maxlength="30" placeholder="Ismingiz" value="${esc(st.sign)}">` : ''}
        <div class="tq-lbl">QUTI ICHIGA</div>
        <div class="tq-chips">
          ${st.audio ? '' : '<button data-voice>🎙 Ovozli tabrik</button>'}
          ${st.photo ? '' : '<label class="tq-pick">📸 Surat<input type="file" accept="image/*" hidden data-photo></label>'}
          ${credKinds.length && st.mode === 'one' ? credKinds.map((k) => `<button class="${st.toy === k ? 'on' : ''}" data-toy="${k}"><img src="${IMG}ball-${k}.png?v=3" alt="">${esc((S.catalog.premium.find((p) => p.kind === k) || {}).title || k)}</button>`).join('')
            : `<button data-toyhint>🎁 Premium o'yinchoq</button>`}
        </div>
        ${st.audio || st.photo ? `<div class="tq-media">
          ${st.photo ? `<div class="tq-mph"><img src="${st.photo.url}" alt=""><button class="x" data-rmphoto>✕</button></div>` : ''}
          ${st.audio ? `<div class="tq-mau"><span>🎙 Ovozli tabrik</span><audio controls src="${st.audio.url}"></audio><button class="x" data-rmaudio>✕</button></div>` : ''}
        </div>` : ''}
        <div class="err" data-err></div>
        <button class="btn gold" data-make>${r.price ? `Havolani olish · ${sum(r.price)}` : r.firstFree ? 'Havolani olish · bepul' : 'Havolani olish'}</button>
        ${r.price ? '<p class="tq-price">Keyingi har bir quti ' + sum(r.price) + ": istalgan sovg'a, ovozli tabrik va surat shu narxda</p>"
          : r.firstFree ? "<p class=\"tq-price\">🎁 Birinchi qutingiz bepul — istalgan sovg'a, ovoz va surat bilan</p>" : ''}
        ${r.items.length ? `<button class="btn ghost small tq-minebtn" data-mine>Mening qutilarim · ${r.items.length}</button>` : ''}`;
      const q = (k) => bg.querySelector(k);
      q('[data-close]').onclick = () => bg.remove();
      bg.querySelectorAll('[data-mode]').forEach((b) => (b.onclick = () => { haptic(); st.mode = b.dataset.mode; if (st.mode === 'all') st.toy = ''; render(); }));
      bg.querySelectorAll('[data-tpl]').forEach((b) => (b.onclick = () => { haptic(); st.tpl = b.dataset.tpl; render(); }));
      bg.querySelectorAll('[data-bx]').forEach((b) => (b.onclick = () => {
        if (locked(b.dataset.bx)) return toast("🔒 Premium quti — istalgan pullik narsa olganlarga ochiladi");
        haptic(); st.box = b.dataset.bx; render();
      }));
      bg.querySelectorAll('[data-toy]').forEach((b) => (b.onclick = () => { haptic(); st.toy = st.toy === b.dataset.toy ? '' : b.dataset.toy; render(); }));
      bg.querySelectorAll('[data-callp]').forEach((b) => (b.onclick = () => { haptic(); st.call = b.dataset.callp; render(); }));
      bg.querySelectorAll('[data-tinyp]').forEach((b) => (b.onclick = () => { haptic(); st.tiny = b.dataset.tinyp; render(); }));
      bg.querySelectorAll('[data-bigp]').forEach((b) => (b.onclick = () => { haptic(); st.big = b.dataset.bigp; render(); }));
      if (q('[data-big]')) q('[data-big]').oninput = (e) => { st.big = e.target.value; };
      if (q('[data-call]')) q('[data-call]').oninput = (e) => { st.call = e.target.value; };
      if (q('[data-tiny]')) q('[data-tiny]').oninput = (e) => { st.tiny = e.target.value; };
      if (q('[data-sign]')) q('[data-sign]').oninput = (e) => { st.sign = e.target.value; };
      if (q('[data-rmphoto]')) q('[data-rmphoto]').onclick = () => { haptic(); st.photo = null; render(); };
      if (q('[data-rmaudio]')) q('[data-rmaudio]').onclick = () => { haptic(); st.audio = null; render(); };
      if (q('[data-voice]')) q('[data-voice]').onclick = (e) => {
        const err = (m) => { q('[data-err]').textContent = m; };
        recordAudio(e.currentTarget, err, (res, blob) => {
          if (res && res.ok) { st.audio = { id: res.id, url: URL.createObjectURL(blob) }; notify('success'); }
          render();
          if (res && !res.ok) q('[data-err]').textContent = res.message;
        });
      };
      if (q('[data-photo]')) q('[data-photo]').onchange = async (e) => {
        const f = e.target.files && e.target.files[0];
        if (!f) return;
        const lbl = e.target.parentElement;
        lbl.firstChild.textContent = '⏳ Yuklanmoqda…';
        const small = await shrink(f);
        const res = await uploadMedia('photo', small, 'surat.jpg');
        if (!res.ok) { lbl.firstChild.textContent = '📸 Surat'; q('[data-err]').textContent = res.message; notify('error'); return; }
        st.photo = { id: res.id, url: URL.createObjectURL(small) };
        notify('success'); render();
      };
      if (q('[data-toyhint]')) q('[data-toyhint]').onclick = () => toast(st.mode !== 'one' ? "O'yinchoq faqat «Bitta odamga» qutisiga solinadi"
        : "Hisobingizda premium o'yinchoq yo'q — do'kondan oling");
      if (q('[data-to]')) q('[data-to]').oninput = (e) => { st.to = e.target.value; };
      if (q('[data-text]')) q('[data-text]').oninput = (e) => { st.text = e.target.value; };
      if (q('[data-mine]')) q('[data-mine]').onclick = () => { bg.remove(); cardsSheet(); };
      q('[data-make]').onclick = async (e) => {
        const btn = e.currentTarget;
        btn.disabled = true;
        if (recorder) return toast("Avval ovoz yozishni to'xtating");
        const res = await api('POST', '/api/card', { ...st, audio: st.audio && st.audio.id, photo: st.photo && st.photo.id });
        btn.disabled = false;
        if (!res.ok) { q('[data-err]').textContent = res.message || 'Xatolik'; return; }
        bg.remove();
        if (res.order) return paySheet({ ...res, tq: true, box: false, tqBox: st.box });
        notify('success');
        S.me.credits = res.credits;
        cardReady(res, st.box);
      };
    };
    render();
  }

  function cardReady(res, box) {
    const bg = sheet(`<img class="tq-ready${HANDS[box] ? ' hand' : ''}" src="${cardBoxSrc(box)}" alt="">
      <h2 class="h2 center">Quti tayyor!</h2>
      <p class="muted center" style="margin:4px 0 12px">Havolani yuboring — ochgan har kim ismini yozib, qutini ochadi</p>
      <div class="tq-link" data-notr>${esc(res.link)}</div>
      <button class="btn gold" data-share>📤 Do'stlarga yuborish</button>
      <div class="tq-row"><button class="btn ghost" data-copy>📋 Nusxa olish</button><button class="btn ghost" data-view>👀 Ko'rib chiqish</button></div>`);
    bg.querySelector('[data-share]').onclick = () => cardShare(res.link);
    bg.querySelector('[data-copy]').onclick = () => copyText(res.link);
    bg.querySelector('[data-view]').onclick = () => { bg.remove(); cardScreen(res.code); };
  }

  // Yuborgan odam: kim ochdi, archa ochdi, javob yozdi
  async function cardsSheet() {
    haptic();
    const bg = sheet('<div class="pf-load"><div class="spinner"></div></div>');
    const r = await api('GET', '/api/cards');
    if (!r.ok) { bg.remove(); return toast(r.message || 'Xatolik'); }
    bg.querySelector('.sheet').innerHTML = `<h2 class="h2">Mening qutilarim</h2>
      ${r.items.length ? r.items.map((c) => `<div class="tq-card">
        <div class="tq-ch"><img src="${cardBoxSrc(c.box)}" alt=""><div><b>${c.mode === 'one' ? esc(c.to) : 'Hammaga'}</b><small>${c.opens} kishi ochdi</small></div>
          <button class="btn ghost small" data-sh="${esc(c.link)}">📤</button></div>
        ${c.people ? `<div class="tq-stat"><div><b>${c.opens}</b><small>kishi ochdi</small></div><div><b>${c.trees}</b><small>archa ochdi</small></div><div><b>${c.replies}</b><small>javob yozdi</small></div></div>
          <div class="tq-ppl">${c.people.map((p) => `<div><i>${initials(p.name)}</i><span data-notr>${esc(p.name)}</span><em>${p.replied ? '💌 javob yozdi' : p.tree ? '🎄 archa ochdi' : 'ochdi'}</em></div>`).join('')}</div>` : ''}
      </div>`).join('') : '<p class="muted">Hali quti yaratmagansiz.</p>'}
      <button class="btn gold" data-new>🎁 Yangi quti</button>`;
    bg.querySelectorAll('[data-sh]').forEach((b) => (b.onclick = () => cardShare(b.dataset.sh)));
    bg.querySelector('[data-new]').onclick = () => { bg.remove(); cardCreateSheet(); };
  }

  // Post sovg'asi: o'yinchoqni tanlab oladi (bir havoladan — bir marta)
  async function promoSheet() {
    const code = promoCode;
    promoCode = null;
    if (!code) return;
    const r = await api('GET', '/api/promo?code=' + code);
    if (!r.ok) return toast(r.message || 'Xatolik');
    if (r.status === 'taken') return toast("Bu sovg'ani allaqachon olgansiz 🎁");
    if (r.status === 'over') return toast('Afsus, bu sovg\'alar tugadi 🎄');
    if (r.status !== 'ok') return toast("Sovg'a havolasi topilmadi.");
    let pick = r.kinds[0];
    const bg = sheet(`<div class="confetti-bg"></div><img class="ball-big" data-big src="${IMG}ball-${pick}.png?v=3" alt="">
      <div class="center eyebrow">Kanaldan sovg'a</div>
      <h2 class="h2 center" style="margin:6px 0 4px">Premium o'yinchoq sizniki! 🎁</h2>
      <p class="muted center" style="margin:0 0 12px">Birini tanlang — u hisobingizga tushadi, xohlagan do'stingiz archasiga bepul osasiz.</p>
      <div class="ref-pick">${r.kinds.map((k) => `<button data-k="${k}" class="${k === pick ? 'on' : ''}"><img src="${IMG}ball-${k}.png?v=3" alt=""><small>${REF_IMG[k] || k}</small></button>`).join('')}</div>
      <button class="btn gold" data-claim>${esc(REF_IMG[pick] || '')} o'yinchoqni olish</button>`);
    const claim = bg.querySelector('[data-claim]');
    bg.querySelectorAll('[data-k]').forEach((b) => (b.onclick = () => {
      haptic(); pick = b.dataset.k;
      bg.querySelectorAll('[data-k]').forEach((x) => x.classList.toggle('on', x === b));
      bg.querySelector('[data-big]').src = `${IMG}ball-${pick}.png?v=3`;
      claim.textContent = (REF_IMG[pick] || '') + ' o\'yinchoqni olish';
    }));
    claim.onclick = async () => {
      claim.disabled = true;
      const res = await api('POST', '/api/promo', { code, kind: pick });
      claim.disabled = false;
      if (!res.ok) { bg.remove(); return toast(res.message || 'Xatolik'); }
      notify('success');
      S.me.credits = res.credits;
      bg.remove();
      toast(`🎁 ${REF_IMG[pick]} o'yinchoq hisobingizda — do'stingiz archasiga osing`);
      if (S.myTree) myTreeScreen();
    };
  }

  // ------------------------------------------------------------ viloyatlar bellashuvi
  const regionName = (id) => ((S.me.regions || []).find((r) => r.id === id) || {}).name || '';
  function regionPick(after) {
    localStorage.setItem('archa-region-asked', '1');
    let sel = S.me.region || '';
    const bg = sheet(`<div class="center eyebrow">Viloyatlar bellashuvi</div>
      <h2 class="h2 center" style="margin:6px 0 4px">Qaysi viloyatdansiz?</h2>
      <p class="muted center" style="margin:0 0 4px">Archangizga osilgan har bir o'yinchoq viloyatingizga ochko bo'ladi</p>
      <div class="reg-chips">${S.me.regions.map((r) => `<button data-r="${r.id}" class="${r.id === sel ? 'on' : ''}">${esc(r.name)}</button>`).join('')}</div>
      <button class="btn gold" data-ok>Davom etish</button>
      <button class="btn ghost small" style="margin-top:8px" data-later>Keyinroq</button>`);
    bg.querySelectorAll('[data-r]').forEach((b) => (b.onclick = () => {
      haptic(); sel = b.dataset.r;
      bg.querySelectorAll('[data-r]').forEach((x) => x.classList.toggle('on', x === b));
    }));
    bg.querySelector('[data-later]').onclick = () => bg.remove();
    bg.querySelector('[data-ok]').onclick = async () => {
      if (!sel) return toast('Viloyatni tanlang');
      const r = await api('POST', '/api/region', { region: sel });
      if (!r.ok) return toast(r.message || 'Xatolik');
      S.me.region = r.region;
      bg.remove();
      toast(sel === 'chet' ? 'Saqlandi 🌍' : `${regionName(sel)} jamoasidasiz! 🏆`);
      if (after) after();
    };
  }

  // Viloyatlar reytingi (Bellashuv sahifasida va alohida oynada)
  function regionsHtml(r) {
    const B = r.board, top = B.slice(0, 3), max = Math.max(1, B[0].points);
    // Ro'yxat qisqa: 4–8-o'rinlar va (pastroqda bo'lsa) o'z viloyati
    const mineRow = B.find((x) => x.id === r.region);
    const rest = B.slice(3, 8).concat(mineRow && mineRow.place > 8 ? [{ gap: true }, mineRow] : []);
    const fmt = (n) => Number(n).toLocaleString('ru-RU').replace(/,/g, ' ');
    const me = B.find((x) => x.id === r.region);
    const days = Math.max(0, Math.ceil((new Date(r.openAt) - Date.now() - clockSkew) / 86400000));
    const pod = (x, cls, h) => x ? `<div class="pod ${cls}">${cls === 'p1' ? `<img src="${IMG}ball-yulduz.png?v=3" alt="">` : ''}<b>${esc(x.name)}</b><small>${fmt(x.points)}</small><div class="blk" style="height:${h}px">${x.place}</div></div>` : '<div class="pod"></div>';
    let note = '';
    if (me) {
      const above = B[me.place - 2];
      note = `Siz <b>${esc(me.name)}</b> uchun <b>${fmt(r.mine)} ochko</b> keltirdingiz. ` +
        (above ? `${above.place}-o'ringa ${fmt(above.points - me.points + 1)} ochko yetmayapti.` : 'Viloyatingiz birinchi o\'rinda! 🥇');
    } else if (r.region === 'chet') note = "Siz chet eldasiz — istalgan viloyatni qo'llab-quvvatlash uchun uni tanlang.";
    return `<h2 class="h2 center" style="margin:6px 0 2px">Qaysi viloyat archalari yorqinroq?</h2>
      <p class="muted center" style="font-size:12.5px;margin:0">${days ? `G'olib 1-yanvar 00:00 da e'lon qilinadi · ${days} kun qoldi` : "G'olib aniqlandi 🎉"}</p>
      <div class="podium">${pod(top[1], 'p2', 70)}${pod(top[0], 'p1', 96)}${pod(top[2], 'p3', 54)}</div>
      <div class="lboard">${rest.map((x) => x.gap ? '<div class="gap">···</div>' : `<div class="${x.id === r.region ? 'me' : ''}"><span class="p">${x.place}</span><span class="nm">${esc(x.name)}</span><span class="bar"><i style="width:${Math.max(2, x.points / max * 100)}%"></i></span><span class="v">${fmt(x.points)}</span></div>`).join('')}</div>
      ${note ? `<div class="reg-you">${icon('trophy')}<div>${note}</div></div>` : ''}
      <p class="muted center" style="font-size:12px;margin:10px 0">Oddiy o'yinchoq — 1 ochko, premium o'yinchoq — ${r.premiumPts} ochko</p>`;
  }
  async function regionsSheet() {
    haptic();
    const r = await api('GET', '/api/regions');
    if (!r.ok) return toast(r.message || 'Xatolik');
    const bg = sheet(`<div class="center eyebrow">Viloyatlar bellashuvi</div>${regionsHtml(r)}
      <button class="btn gold" data-share>Archamni ulashib, ochko qo'shish</button>
      <button class="link" style="width:100%" data-change>Viloyatni o'zgartirish</button>`);
    bg.querySelector('[data-share]').onclick = () => { bg.remove(); if (S.myTree) shareTree(S.myTree); };
    bg.querySelector('[data-change]').onclick = () => { bg.remove(); regionPick(regionsSheet); };
  }

  // ------------------------------------------------------------ o'zimga maktub
  const daysLeft = (iso) => Math.max(0, Math.ceil((new Date(iso) - Date.now() - clockSkew) / 86400000));
  function letterSheet() {
    haptic();
    const L = S.me.letter;
    if (L) return letterSealed(L);
    const at = new Date(S.me.letterAt);
    const year = at.getFullYear(), next = year + 1;
    const tips = [['Bu yil nimaga erishdim', '\nBu yil erishganlarim: '], ['Kelasi yil maqsadim', '\nKelasi yil maqsadim: '], ["O'zimga maslahat", "\nO'zimga maslahatim: "]];
    const bg = sheet(`<div class="center eyebrow">O'zimga maktub <span class="free-tag">BEPUL</span></div>
      <h2 class="h2 center" style="margin:6px 0 4px">Bir yildan keyingi o'zingizga</h2>
      <p class="muted center" style="margin:0">Xat muhrlanadi va ${year}-yil 31-dekabr 23:59 da bot sizga yuboradi</p>
      <div class="paper"><div class="to">Hurmatli ${next}-yilgi ${esc(S.me.name || '')},</div>
        <textarea data-text maxlength="2000" rows="6" placeholder="Hozir qanday kunlar, nimalarni orzu qilyapsiz, kim bilan birgasiz…"></textarea></div>
      <div class="tips">${tips.map(([l], i) => `<button data-tip="${i}">+ ${l}</button>`).join('')}</div>
      <p class="muted" style="font-size:12px;margin:10px 2px 12px">Muhrlangach o'zgartirib bo'lmaydi. Xatni hech kim ko'rmaydi — faqat siz, faqat belgilangan kunda.</p>
      <button class="btn gold" data-seal>${icon('envelope')}Muhrlash</button>`);
    const ta = bg.querySelector('[data-text]');
    bg.querySelectorAll('[data-tip]').forEach((b) => (b.onclick = () => {
      ta.value = (ta.value.trimEnd() + tips[+b.dataset.tip][1]).replace(/^\n/, '');
      ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length);
    }));
    bg.querySelector('[data-seal]').onclick = async () => {
      const text = ta.value.trim();
      if (text.length < 10) return toast("Bir-ikki gap yozing ✍️");
      const r = await api('POST', '/api/letter', { text });
      if (!r.ok) {
        if (r.code === 'start' && r.link) { toast('Avval botga /start bosing — xatni bot yuboradi'); return openLink(r.link); }
        return toast(r.message || 'Xatolik');
      }
      if (tg && tg.HapticFeedback) tg.HapticFeedback.notificationOccurred('success');
      S.me.letter = r.letter;
      bg.remove();
      letterSealed(r.letter);
    };
  }

  function letterSealed(L) {
    const ms = Math.max(0, new Date(L.at) - Date.now() - clockSkew);
    const d = Math.floor(ms / 86400000), hh = Math.floor(ms / 3600000) % 24, mm = Math.floor(ms / 60000) % 60;
    const bg = sheet(`<div class="center eyebrow">${L.sent ? 'Yetib bordi' : 'Muhrlandi'}</div>
      <h2 class="h2 center" style="margin:6px 0 4px">${L.sent ? 'Xatingiz sizga yuborildi' : 'Xatingiz kelasi yilni kutyapti'}</h2>
      <p class="muted center" style="margin:0">${L.sent ? 'Bot chatini oching ✉️' : 'Uni sizga 31-dekabr kechasi, yangi yildan bir daqiqa oldin yuboramiz'}</p>
      <div class="env"><div class="seal">${initials(S.me.name)}</div></div>
      ${L.sent ? '' : `<div class="ltimer"><div><b>${d}</b><small>kun</small></div><div><b>${pad(hh)}</b><small>soat</small></div><div><b>${pad(mm)}</b><small>daqiqa</small></div></div>`}
      <div class="lock-note">${icon('lock')}<div>Xatni hech kim ko'rmaydi — archangizga kelgan do'stlar ham. Faqat siz, faqat belgilangan kunda.</div></div>
      <button class="btn gold" data-inv>Do'stlarga ham taklif qilish</button>
      <button class="btn ghost small" style="margin-top:8px" data-close>Archamga qaytish</button>`);
    bg.querySelector('[data-close]').onclick = () => bg.remove();
    bg.querySelector('[data-inv]').onclick = () => {
      const link = S.myTree ? S.myTree.link : (S.bot ? `https://t.me/${S.bot}` : location.origin);
      shareLink(link, "Men kelasi yilgi o'zimga xat yozdim ✉️ Bot uni bir yildan keyin yuboradi. Sen ham yoz:");
    };
  }

  async function copyText(text, msg) {
    try { await navigator.clipboard.writeText(text); toast(msg || 'Havola nusxalandi ✅'); }
    catch (_) { toast(text); }
  }

  // ------------------------------------------------------------------ o'yinchoq bosilganda (egasi)
  function sheet(html) {
    const bg = h(`<div class="sheet-bg"><div class="sheet">${html}</div></div>`);
    bg.onclick = (e) => { if (e.target === bg) bg.remove(); };
    document.body.appendChild(bg);
    return bg;
  }

  // «Profilimni bezash»: Telegram profil rasmiga yangi yil ramkasi + bio havolasi
  async function profileSheet() {
    haptic();
    const bg = sheet('<div class="pf-load"><div class="spinner"></div></div>');
    bg.querySelector('.sheet').classList.add('pf-sheet');
    const r = await api('GET', '/api/profile');
    if (!r.ok) { bg.remove(); toast(r.message || 'Xatolik'); return; }
    let photo = null, sel = (r.frames.find((f) => r.open || f.free) || r.frames[0]).id;
    const loadPhoto = async () => {
      photo = null;
      if (!r.photo) return;
      try {
        const res = await fetch('/api/profile/photo?t=' + Date.now(), { headers: { Authorization: authHeader() } });
        if (res.ok) photo = URL.createObjectURL(await res.blob());
      } catch (_) {}
    };
    await loadPhoto();
    const locked = (f) => !f.free && !r.open;
    const render = () => {
      const f = r.frames.find((x) => x.id === sel);
      bg.querySelector('.sheet').innerHTML = `<button class="pf-x" data-close>✕</button>
        <h2 class="h2 center">Profilimni bezash ✨</h2>
        <p class="muted center" style="margin:6px 0 14px;font-size:13px">Do'stlaringiz profilingizni ochganda archangiz borligini ko'rsin</p>
        <div class="pf-prev">${photo ? `<img class="pf-ph" src="${photo}" alt="">` : `<div class="pf-ph none">${icon('users')}<small>Rasm yo'q</small></div>`}
          <img class="pf-fr" src="/static/img/frames/f${String(sel).padStart(2, '0')}.webp" alt="">${locked(f) ? '<span class="pf-lock">🔒 Premium</span>' : ''}</div>
        <div class="pf-name">${esc(f.title)}</div>
        <div class="pf-grid">${r.frames.map((x) => `<button class="${x.id === sel ? 'on' : ''}" data-f="${x.id}">
          <img src="/static/img/frames/t${String(x.id).padStart(2, '0')}.webp" alt="" loading="lazy">${locked(x) ? '<i>🔒</i>' : x.free ? '<em>Bepul</em>' : ''}</button>`).join('')}</div>
        ${locked(f) ? `<div class="pf-note"><b>🔒 Premium ramka</b><span>Istalgan pullik narsa — premium o'yinchoq, archa bezagi yoki sovg'a qutisi olganlarga barcha ${r.frames.length} ta ramka ochiladi.</span>
          <button class="btn gold small" data-buy>Bezaklarni ko'rish</button></div>`
          : `<button class="btn gold" data-save ${photo ? '' : 'disabled'}>📥 Rasmni saqlash</button>
          <div class="pf-steps"><span><i>1</i>Telegram → Sozlamalar → <b>Rasm qo'yish</b></span><span><i>2</i>Saqlangan rasmni tanlang — tayyor ✨</span></div>`}
        <div class="pf-row"><button class="btn ghost small" data-up>🖼 ${r.uploaded ? 'Boshqa rasm' : 'Boshqa rasm yuklash'}</button>
          ${r.uploaded ? '<button class="btn ghost small" data-tg>Telegram rasmim</button>' : ''}</div>
        <div class="pf-bio"><small>BIO UCHUN MATN</small><p data-notr>${esc(r.bio)}</p>
          <span>Telegram → Sozlamalar → Bio'ga qo'ying: profilingizni ochgan har kim archangizga tilak yozadi</span>
          <button class="btn ghost small" data-bio>📋 Nusxa olish</button></div>
        ${r.count > 9 ? `<p class="muted center" style="font-size:12px;margin:12px 0 0">${r.count} kishi profilini bezadi 🎄</p>` : ''}
        <input type="file" accept="image/*" data-file hidden>`;
      const q = (k) => bg.querySelector(k);
      q('[data-close]').onclick = () => bg.remove();
      bg.querySelectorAll('[data-f]').forEach((b) => (b.onclick = () => { haptic(); sel = Number(b.dataset.f); render(); bg.querySelector('.sheet').scrollTo({ top: 0, behavior: 'smooth' }); }));
      q('[data-bio]').onclick = () => copyText(r.bio, "Nusxalandi — endi Bio'ga qo'ying ✅");
      q('[data-up]').onclick = () => q('[data-file]').click();
      q('[data-file]').onchange = (e) => upload(e.target.files[0]);
      if (q('[data-tg]')) q('[data-tg]').onclick = async () => { await api('POST', '/api/profile/photo', { data: '' }); r.uploaded = false; await refresh(); };
      if (q('[data-buy]')) q('[data-buy]').onclick = () => { bg.remove(); themeSheet(); };
      if (q('[data-save]')) q('[data-save]').onclick = save;
    };
    const refresh = async () => {
      const s2 = await api('GET', '/api/profile');
      if (s2.ok) Object.assign(r, s2);
      await loadPhoto(); render();
    };
    const upload = (file) => {
      if (!file) return;
      const img = new Image();
      img.onload = async () => {
        const side = Math.min(img.width, img.height), c = document.createElement('canvas');
        c.width = c.height = 800;
        c.getContext('2d').drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, 800, 800);
        URL.revokeObjectURL(img.src);
        const res = await api('POST', '/api/profile/photo', { data: c.toDataURL('image/jpeg', 0.9) });
        if (!res.ok) { toast(res.message); return; }
        await refresh();
      };
      img.onerror = () => toast("Rasmni o'qib bo'lmadi");
      img.src = URL.createObjectURL(file);
    };
    const save = async () => {
      const btn = bg.querySelector('[data-save]');
      btn.disabled = true;
      const res = await api('POST', '/api/profile/frame', { frame: sel });
      btn.disabled = false;
      if (!res.ok) { toast(res.message); return; }
      haptic('success');
      if (tg && tg.downloadFile && tg.isVersionAtLeast && tg.isVersionAtLeast('8.0')) {
        try { tg.downloadFile({ url: res.url, file_name: 'archa-profil.jpg' }); toast("Saqlandi — endi profil rasmi qilib qo'ying ✨"); return; } catch (_) {}
      }
      openLink(res.url);
    };
    render();
  }

  // Do'stlarim archalari: ko'rgan yoki tilak qoldirgan archalar — bir bosishda qayta ochiladi
  function friendsChip() {
    const f = S.friends || [];
    if (!f.length) return '';
    return `<button class="fr-chip" data-friends><span class="fr-av">${f.slice(0, 3).map((x) => `<i>${initials(x.title)}</i>`).join('')}</span>Do'stlar <b>${f.length}</b></button>`;
  }
  function friendsSheet() {
    haptic();
    const f = S.friends || [];
    const bg = sheet(`<h2 class="h2">Do'stlarim archalari</h2><p class="muted" style="margin:-4px 0 0;font-size:13px">Ko'rgan archalaringiz shu yerda saqlanadi — bir bosishda qayta oching</p>
      <div class="fr-list">${f.map((x) => `<button data-open="${x.id}"><span class="fr-a">${initials(x.title)}</span>
        <span class="fr-t"><b>${esc(x.title)}</b><small>${x.n} tilak${x.mine ? ' · <em>✓ tilagingiz bor</em>' : ''}</small></span>
        ${x.mine ? icon('chev') : '<span class="fr-go">Tilak yozish</span>'}</button>`).join('')}</div>`);
    bg.querySelector('.sheet').classList.add('warm');
    bg.querySelectorAll('[data-open]').forEach((b) => (b.onclick = () => openTree(b.dataset.open)));
  }

  function ornamentTap(t, id) {
    const o = t.ornaments.find((x) => x.id === id);
    if (!o || !t.isMine) return;
    haptic();
    if (o.open) return (o.perks || []).includes('shake') ? shakeSheet(t, o) : wishSheet(t, o);
    if (o.subLock) return readSubSheet(t);
    if (o.openOn && S.opened) return toast(`⏳ Vaqt kapsulasi — ${fmtDay(o.openOn)} kuni ochiladi`);
    if (o.openOn) return toast(`⏳ Vaqt kapsulasi — 1-yanvarda emas, ${fmtDay(o.openOn)} kuni ochiladi`);
    if (o.riddleQ && o.triesLeft > 0) return riddleSheet(t, o);
    if (o.riddleQ) return toast("Urinishlar tugadi — 1-yanvarda ochiladi 🔒");
    toast('Bu o\'yinchoq 1-yanvar 00:00 da ochiladi ❄️');
  }

  const MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];
  const fmtDay = (d) => { const [y, m, dd] = String(d).split('-').map(Number); return `${y}-yil ${dd}-${MONTHS[m - 1]}`; };

  // Qorli o'yinchoq: ochish uchun telefonni silkitish (silkitib bo'lmasa — 5 marta bosish)
  function shakeSheet(t, o) {
    const bg = sheet(`<div class="ball-big-wrap shake-ball"><img class="ball-big" src="${IMG}ball-${o.kind}.png?v=3" alt=""></div>
      <div class="center eyebrow">Qorli o'yinchoq</div>
      <h2 class="h2 center">Telefonni silkiting! ❄️</h2>
      <p class="muted center" style="margin:6px 0 12px">Yoki o'yinchoqni 5 marta bosing</p>
      <div class="shake-bar"><i data-bar></i></div>`);
    let power = 0, done = false, last = null;
    const bar = bg.querySelector('[data-bar]');
    const ball = bg.querySelector('.shake-ball');
    const bump = (v) => {
      if (done) return;
      power = Math.min(1, power + v);
      bar.style.width = Math.round(power * 100) + '%';
      ball.classList.remove('jiggle'); void ball.offsetWidth; ball.classList.add('jiggle');
      haptic();
      if (power >= 1) {
        done = true;
        window.removeEventListener('devicemotion', onMotion);
        setTimeout(() => { bg.remove(); wishSheet(t, o); }, 250);
      }
    };
    const onMotion = (e) => {
      const a = e.accelerationIncludingGravity || e.acceleration;
      if (!a || a.x == null) return;
      if (last) {
        const d = Math.abs(a.x - last.x) + Math.abs(a.y - last.y) + Math.abs(a.z - last.z);
        if (d > 14) bump(0.12);
      }
      last = { x: a.x, y: a.y, z: a.z };
    };
    const listen = () => window.addEventListener('devicemotion', onMotion);
    if (window.DeviceMotionEvent && typeof DeviceMotionEvent.requestPermission === 'function') {
      ball.addEventListener('click', () => DeviceMotionEvent.requestPermission().then((r) => { if (r === 'granted') listen(); }).catch(() => {}), { once: true });
    } else listen();
    ball.addEventListener('click', () => bump(0.2));
    const close = () => { window.removeEventListener('devicemotion', onMotion); bg.remove(); };
    bg.onclick = (e) => { if (e.target === bg) close(); };
  }

  function mysteryHtml(o) {
    const m = o.mystery;
    if (!m || m.done) return '';
    return `<div class="mystery" data-mystery><b>🕵️ Kim yozganini toping!</b><small>Urinish: <span data-mleft>${m.triesLeft}</span></small>
      <div class="chips">${m.options.map((n) => `<button class="chip" data-guess="${esc(n)}">${esc(n)}</button>`).join('')}</div></div>`;
  }

  function wishSheet(t, o) {
    const perks = o.perks || [];
    const story = o.story || null;
    const nph = o.photos || (o.photo ? 1 : 0);
    const card = perks.includes('card');
    const duoName = o.kind === 'ikkimiz' && o.group && o.group.length ? ' & ' + esc(o.group[0].name) : '';
    const fmtD = (d) => { const [y, m, dd] = (d || '').split('-').map(Number); return y ? `${dd}-${MONTHS[m - 1]}, ${y}` : ''; };
    const pair = o.kind === 'kaptar' && nph;
    const bg = sheet(`${pair ? `<div class="pair-wrap"><img class="pair-dove" src="${IMG}ball-kaptar.png?v=3" alt=""><div class="pair">${Array.from({ length: Math.min(nph, 2) }, (_, i) => `<div class="pair-ph" style="--d:${i}"><img data-ph="${i}" alt=""><span>${i ? 'men' : 'sen'}</span></div>`).join('<i class="pair-hrt">♥</i>')}</div><div class="pair-cap">sen va men</div></div>`
      : nph && !story ? `<div class="album">${Array.from({ length: nph }, (_, i) => `<div class="wish-photo"><img data-ph="${i}" alt=""></div>`).join('')}</div>${nph > 1 ? `<div class="album-dots">${'<i></i>'.repeat(nph)}</div>` : ''}` : `<img class="ball-big" src="${IMG}ball-${o.kind}.png?v=3" alt="">`}
      <div class="center eyebrow" data-author>${o.isReply ? '💌 Javob maktubi · ' : ''}${o.mystery && !o.mystery.done ? "🕵️ Sirli do'st" : esc(o.author || 'Anonim')}${duoName}${o.premium && !o.isReply ? ' · premium' : ''}</div>
      ${mysteryHtml(o)}
      ${card ? `<div class="naqsh-card"><p class="wish-text center">${esc(o.text)}</p></div>` : o.kind === 'maktub' ? `<div class="letter-paper"><p class="wish-text">${esc(o.text)}</p></div>` : `<p class="wish-text center">${esc(o.text)}</p>`}
      ${story ? `<div class="tl">${story.map((x, i) => `<div class="tl-item" style="animation-delay:${0.4 + i * 0.5}s">${x.d ? `<b>${fmtD(x.d)}</b>` : ''}<img data-ph="${i}" alt="">${x.c ? `<p>${esc(x.c)}</p>` : ''}</div>`).join('')}</div>` : ''}
      ${o.ask ? `<div class="ask-box"><small>💍 Savol</small><p>${esc(o.ask.q)}</p><div class="ask-opts">${o.ask.a.map((a, i) => `<button data-pick="${i + 1}" class="${o.ask.pick === i + 1 ? 'on' : ''}" ${o.ask.pick ? 'disabled' : ''}>${esc(a)}</button>`).join('')}</div></div>` : ''}
      ${o.reply ? `<div class="reply-box"><small>Sizning javobingiz</small><p>${esc(o.reply)}</p></div>`
        : o.canReply ? `<div class="reply-box" data-replybox><small>💌 Javob yozing — bir marta</small><textarea maxlength="600" data-reply placeholder="${esc(o.author || "Do'stingiz")}ga javobingiz…"></textarea></div><div class="err" data-rerr></div><button class="btn ruby" data-sendreply>💌 Javobni yuborish</button>` : ''}
      ${o.group && o.group.length ? `<div class="group-lines">${o.group.map((g) => `<div><p>${esc(g.text)}</p><span>— ${esc(g.name)}</span></div>`).join('')}</div>` : ''}
      ${o.video ? '<video class="wish-video" data-vid controls playsinline preload="metadata"></video>' : ''}
      ${o.audio ? '<audio class="wish-audio" data-au controls></audio>' : ''}
      ${o.fortune ? `<div class="fortune"><small>🔮 2027 uchun bashorat</small>${esc(o.fortune)}</div>` : ''}
      ${o.advice ? `<div class="advice"><small>${esc(o.advice.label)}</small>${esc(o.advice.text)}</div>` : ''}
      <div class="gap"></div>
      <button class="btn ghost small" data-close>Yopish</button>
      <button class="link" style="width:100%;color:var(--muted);font-weight:600" data-hide>Archadan olib tashlash</button>`);
    const stopFw = window.ArchaFX && o.premium ? ArchaFX.play(o.kind) : null;
    if (o.video) mediaUrl(o.id, 'video').then((u) => {
      const vd = bg.querySelector('[data-vid]');
      if (!u || !vd) return;
      vd.src = u;
      vd.onplay = () => { if (music) music.pause(); };
    });
    bg.querySelectorAll('[data-guess]').forEach((b) => (b.onclick = async () => {
      bg.querySelectorAll('[data-guess]').forEach((x) => (x.disabled = true));
      const r = await api('POST', `/api/wish/${o.id}/guess`, { name: b.dataset.guess });
      if (!r.ok) { toast(r.message); return; }
      if (r.correct) { notify('success'); toast('🎉 Topdingiz!'); }
      else { notify('error'); b.classList.add('wrong'); }
      if (r.author) {
        o.author = r.author;
        o.mystery = { done: true, guessed: r.correct };
        bg.querySelector('[data-author]').textContent = r.author + (o.premium ? ' · premium' : '');
        bg.querySelector('[data-mystery]').remove();
        if (!r.correct) toast(`Bu ${r.author} edi 🙂`);
        return;
      }
      o.mystery.triesLeft = r.triesLeft;
      bg.querySelector('[data-mleft]').textContent = r.triesLeft;
      bg.querySelectorAll('[data-guess]').forEach((x) => (x.disabled = x.classList.contains('wrong')));
    }));
    bg.querySelectorAll('[data-pick]').forEach((b) => (b.onclick = async () => {
      bg.querySelectorAll('[data-pick]').forEach((x) => (x.disabled = true));
      const r = await api('POST', `/api/wish/${o.id}/pick`, { n: Number(b.dataset.pick) });
      if (!r.ok) { toast(r.message); bg.querySelectorAll('[data-pick]').forEach((x) => (x.disabled = !!o.ask.pick)); return; }
      o.ask.pick = r.pick;
      b.classList.add('on');
      notify('success');
      toast(`💍 Javobingiz ${o.author || "do'stingiz"}ga yuborildi`);
    }));
    const sr = bg.querySelector('[data-sendreply]');
    if (sr) sr.onclick = async () => {
      const ta = bg.querySelector('[data-reply]'), er = bg.querySelector('[data-rerr]');
      if (ta.value.trim().length < 3) { er.textContent = 'Javobingizni yozing ✍️'; return; }
      sr.disabled = true;
      const r = await api('POST', `/api/wish/${o.id}/reply`, { text: ta.value });
      sr.disabled = false;
      if (!r.ok) { er.textContent = r.message; notify('error'); return; }
      o.reply = r.reply; o.canReply = false;
      notify('success');
      bg.querySelector('[data-replybox]').innerHTML = `<small>Sizning javobingiz</small><p>${esc(r.reply)}</p>`;
      er.remove(); sr.remove();
      toast(r.hung ? "💌 Javobingiz uning archasiga maktub bo'lib osildi" : '💌 Javobingiz botga xat bo\'lib yuborildi');
    };
    for (let i = 0; i < nph; i++) mediaUrl(o.id, 'photo', i).then((u) => { const im = bg.querySelector(`[data-ph="${i}"]`); if (u && im) im.src = u; });
    if (o.audio) mediaUrl(o.id, 'audio').then((u) => {
      const au = bg.querySelector('[data-au]');
      if (!u || !au) return;
      au.src = u;
      if (music) music.pause();
      au.play().catch(() => {});
    });
    const close = () => { const au = bg.querySelector('[data-au]'); if (au) au.pause(); const vd = bg.querySelector('[data-vid]'); if (vd) vd.pause(); if (stopFw) stopFw(); bg.remove(); };
    bg.onclick = (e) => { if (e.target === bg) close(); };
    bg.querySelector('[data-close]').onclick = close;
    bg.querySelector('[data-hide]').onclick = async () => {
      const r = await api('POST', `/api/wish/${o.id}/hide`, { hidden: true });
      if (!r.ok) return toast(r.message);
      bg.remove();
      t.ornaments = t.ornaments.filter((x) => x.id !== o.id);
      t.count = t.ornaments.length;
      myTreeScreen();
    };
  }

  function riddleSheet(t, o) {
    const bg = sheet(`<div class="ball-big-wrap"><img class="ball-big" src="${IMG}ball-${o.kind}.png?v=3" alt="">
        <span class="charm big"><i></i><img src="${IMG}lock.png?v=7" alt=""></span></div>
      <div class="center eyebrow">Topishmoqli o'yinchoq</div>
      <p class="wish-text center">${esc(o.riddleQ)}</p>
      <p class="muted center" style="margin:0 0 12px;font-size:13px">To'g'ri topsangiz, tilakni hoziroq o'qiysiz. Urinish: <b data-left>${o.triesLeft}</b></p>
      <input class="dark-input" data-ans maxlength="40" placeholder="Javobingiz" autocomplete="off">
      <div class="err" data-err></div>
      <button class="btn gold" data-try>Tekshirish</button>`);
    const input = bg.querySelector('[data-ans]');
    setTimeout(() => input.focus(), 250);
    bg.querySelector('[data-try]').onclick = async (e) => {
      if (!input.value.trim()) return;
      const btn = e.currentTarget;
      btn.disabled = true;
      const r = await api('POST', `/api/wish/${o.id}/riddle`, { answer: input.value });
      btn.disabled = false;
      if (!r.ok) { bg.querySelector('[data-err]').textContent = r.message; return; }
      if (r.solved) {
        notify('success');
        bg.remove();
        await load();
        const fresh = S.myTree && S.myTree.ornaments.find((x) => x.id === o.id);
        if (fresh && fresh.open) wishSheet(S.myTree, fresh);
        return;
      }
      notify('error');
      o.triesLeft = r.triesLeft;
      bg.querySelector('[data-left]').textContent = r.triesLeft;
      input.value = '';
      if (r.triesLeft <= 0) { bg.remove(); toast("Urinishlar tugadi — 1-yanvarda ochiladi 🔒"); }
      else bg.querySelector('[data-err]').textContent = "Noto'g'ri. Yana urinib ko'ring.";
    };
  }

  // ------------------------------------------------------------------ do'st archasi
  // Do'st archasida: kimga yozayotganiga qarab tayyor taklif — bossa, shu o'yinchoq tanlangan holda forma ochiladi
  const SUGGEST = [['❤️', 'Sevgiliga', ['kaptar', 'atirgul', 'maktub']], ['🤲', 'Ota-onaga', ['medalyon', 'surat', 'musiqa']], ['🤫', "Do'stga", ['sirli', 'bashorat', 'salyut']]];
  function suggestions() {
    const prem = (S.catalog && S.catalog.premium) || [];
    if (!S.catalog || !S.catalog.card) return [];
    return SUGGEST.map(([ic, who, kinds]) => ({ ic, who, p: kinds.map((k) => prem.find((x) => x.kind === k)).find(Boolean) })).filter((x) => x.p);
  }
  function suggestHtml() {
    const list = suggestions();
    return list.length ? `<div class="sug-row">${list.map((x) => `<button class="sug" data-sug="${x.p.kind}"><img src="${IMG}ball-${x.p.kind}.png?v=3" alt="">
      <span><small>${x.ic} ${esc(x.who)}</small><b>${esc(x.p.title)}</b></span></button>`).join('')}</div>` : '';
  }

  function friendScreen() {
    const v = S.view;
    const mine = v.ornaments.some((o) => o.mine);
    const shelf = premShelf(v);
    const el = setMain(`<div class="screen home">
      ${sceneHtml(v, S.opened, "Do'stingiz archasi", `
        ${(shelf && !mine && !S.opened) || (mine && !S.opened) ? '' : `<p class="dock-note">${S.opened ? "Archalar ochildi — yangi tilaklar qabul qilinmaydi. Yangi yil muborak!"
          : `<b>${esc(v.title)}ga yilda bir marta aytiladigan gapingizni yozing.</b> U faqat 1-yanvar 00:00 da ochiladi — unga qadar bu sir.`}</p>`}
        ${!S.opened && !mine && !wantOf(v) && !shelf ? suggestHtml() : ''}
        ${!S.opened && wantOf(v) ? `<button class="want-card" data-wantpick><img src="${IMG}ball-${wantOf(v).kind}.png?v=3" alt="">
          <span><small>${esc(v.title)} xohlaydi</small><b>${esc(wantOf(v).title)}</b></span><i>${salePct() ? `<s>${kSom(wantOf(v).uzs)}</s> ` : ''}${kSom(salePrice(wantOf(v).uzs))}</i></button>` : ''}
        ${(v.reviewing || []).length && !S.opened ? `<div class="review-note"><i></i><span><b>${v.reviewing.length > 1 ? v.reviewing.length + ' ta o\'yinchog\'ingiz' : esc(v.reviewing[0])}</b> to'lovi tekshirilmoqda — tez orada archaga osiladi</span></div>` : ''}
        ${shelf || `<div class="dock-stats"><span><b>${v.count}</b>tilak osilgan</span>${v.proof ? `<span><b>${v.proof.premium}</b>premium o'yinchoq</span>` : ''}</div>
`}
        ${S.opened ? `<button class="btn prime" data-mine>${S.myTree ? 'Mening archam' : "O'z archamni yaratish"}</button>` : `<div class="dock-row"><button class="btn prime" data-wish>${icon('pen')}Tilak yozish</button>${quizFriendChip(v)}${boxCat() ? `<button class="decor-btn" data-boxsend>${icon('gift')}<span>Quti</span>${localStorage.getItem('archa-box-seen') ? '' : '<i>YANGI</i>'}</button>` : ''}</div>`}`, '', backBar())}
    </div>`);
    sceneFit(el, v);
    const bb = el.querySelector('[data-back]');
    if (bb) bb.onclick = () => { haptic(); goMine(); };
    if (mine && !S.opened && !localStorage.getItem('archa-mine-tip')) {
      localStorage.setItem('archa-mine-tip', '1');
      setTimeout(() => toast("Yorqin porlayotgan — sizning o'yinchog'ingiz. Bosib, tilakni ko'rish mumkin"), 700);
    }
    layoutTree(el, v);
    tickCountdown(el);
    bindBoxes(el, v);
    bindZoom(el);
    const bs = el.querySelector('[data-boxsend]');
    if (bs) bs.onclick = () => { haptic(); localStorage.setItem('archa-box-seen', '1'); boxSheet(v); };
    el.querySelectorAll('.orn').forEach((b) => (b.onclick = () => {
      const o = v.ornaments.find((x) => x.id === Number(b.dataset.id));
      if (!o) return;
      haptic();
      if (o.mine && !S.opened) return myWishSheet(o);
      const pk = o.premium && !o.mine && premOf(o.kind);
      if (pk) return premSheet(v, pk, go);
      toast(o.mine ? 'Bu sizning o\'yinchog\'ingiz' : 'Bu tilakni faqat ' + v.title + ' o\'qiydi');
    }));
    const w = el.querySelector('[data-wish]');
    const go = async (kind) => {
      w.disabled = true;
      const can = await ensureWrite(v.owner);
      w.disabled = false;
      if (kind) form.kind = kind;
      if (can) wishForm();
    };
    if (w) w.onclick = () => go();
    el.querySelectorAll('[data-prem]').forEach((b) => (b.onclick = () => { const p = premOf(b.dataset.prem); if (p) premSheet(v, p, go); }));
    el.querySelectorAll('[data-sug]').forEach((b) => (b.onclick = () => { if (!w) return; haptic(); track('pick', b.dataset.sug); go(b.dataset.sug); }));
    const wp = el.querySelector('[data-wantpick]');
    if (wp && w) wp.onclick = () => { haptic(); go(wantOf(v).kind); };
    const mineBtn = el.querySelector('[data-mine]');
    if (mineBtn) mineBtn.onclick = goMine;
    el.querySelectorAll('[data-quizplay]').forEach((b) => (b.onclick = () => { haptic(); quizPlay(v.owner); }));
    garlandTags(el, v);
    bindNav(el);
    if (qzWish) { qzWish = false; if (w) go(); }
  }

  // Do'st archasidagi premium o'yinchoqlar «tokchasi»: nima osilganini ko'rsatadi (kim osgani va matn — sir)
  const premOf = (k) => ((S.catalog && S.catalog.premium) || []).find((p) => p.kind === k) || null;
  function premCounts(v) {
    const n = {};
    v.ornaments.forEach((o) => { if (o.premium && !o.ghost && !o.mine && premOf(o.kind)) n[o.kind] = (n[o.kind] || 0) + 1; });
    return n;
  }
  function premShelf(v) {
    const n = premCounts(v), ks = Object.keys(n).sort((a, b) => n[b] - n[a]);
    if (!ks.length) return '';
    const tot = ks.reduce((x, k) => x + n[k], 0);
    return `<div class="shelf"><div class="shelf-h"><span>✨ Bu archada <b>${tot}</b> ta premium o'yinchoq</span><em><b>${v.count}</b> tilak</em></div>
      <div class="shelf-row">${ks.map((k) => `<button class="chip" data-prem="${k}"><img src="${IMG}ball-${k}.png?v=3" alt=""><span><small>Premium${n[k] > 1 ? ' ×' + n[k] : ''}</small><b>${esc(premOf(k).title)}</b></span></button>`).join('')}</div></div>`;
  }
  function premSheet(v, p, go) {
    haptic();
    track('shelf', p.kind);
    const cnt = premCounts(v)[p.kind] || 0;
    const own = (S.me.credits || {})[p.kind];
    const cost = S.me.free ? 'tekin' : own ? `sizda bor ×${own}` : money(salePrice(p.uzs)) + " so'm";
    const bg = sheet(`<img class="ball-big" src="${IMG}ball-${p.kind}.png?v=3" alt="">
      <div class="center eyebrow">Premium · bu archada${cnt > 1 ? ' ×' + cnt : ''}</div>
      <h2 class="h2 center" style="margin:4px 0 6px">${esc(p.title)}</h2>
      <p class="muted center" style="margin:0 0 12px">${esc(p.about)}</p>
      <p class="shelf-priv">🔒 Kim osgani va tilak matni — sir. ${S.opened ? `Uni faqat ${esc(v.title)} o'qiy oladi.` : `Faqat 1-yanvar 00:00 da ${esc(v.title)} o'qiydi.`}</p>
      ${window.ArchaFX ? `<button class="btn ghost small" data-fx>▶ Qanday ochilishini ko'rish</button>` : ''}
      ${S.opened ? '' : `<button class="btn gold" style="margin-top:8px" data-hang>Men ham shuni osaman · ${cost}</button>`}`);
    const fx = bg.querySelector('[data-fx]');
    // oyna yopiladi — animatsiya matn ustidan emas, archaning o'zida ko'rinadi
    if (fx) fx.onclick = () => { track('preview', p.kind); bg.remove(); const stop = ArchaFX.play(p.kind); if (stop) setTimeout(stop, 7000); };
    const hb = bg.querySelector('[data-hang]');
    if (hb) hb.onclick = () => { bg.remove(); track('pick', p.kind); go(p.kind); };
  }
  // «⤢» — archani yaqindan ko'rish: panel va menyu yashirinadi, archa butun ekranni egallaydi
  function bindZoom(el) {
    const sc = el.querySelector('[data-scene]');
    if (!sc) return;
    const b = h('<button class="zoom-btn" aria-label="Yaqindan ko\'rish">⤢</button>');
    sc.appendChild(b);
    b.onclick = () => {
      haptic();
      const on = sc.classList.toggle('full');
      b.textContent = on ? '✕' : '⤢';
      if (on) track('zoom');
    };
  }

  function wantOf(v) {
    return v && v.want ? (S.catalog.premium || []).find((p) => p.kind === v.want) || null : null;
  }

  // Egasi: do'stlaridan qanday o'yinchoq xohlashini tanlaydi — do'stlar archada shuni ko'radi
  function wantSheet(t, after) {
    localStorage.setItem('archa-want-asked', '1');
    const list = S.catalog.premium || [];   // hamma premium o'yinchoqlar, arzonidan qimmatiga
    const bg = sheet(`<div class="center eyebrow">Do'stlaringizga ko'rinadi</div>
      <h2 class="h2 center" style="margin:4px 0 6px">Qanday o'yinchoq xohlaysiz?</h2>
      <p class="muted center" style="margin:0 0 14px">Do'stlaringiz archangizda «${esc(t.title)} shuni xohlaydi» deb ko'radi.</p>
      <div class="want-grid">${list.map((p) => `<button class="want-opt ${t.want === p.kind ? 'sel' : ''}" data-w="${p.kind}"><img src="${IMG}ball-${p.kind}.png?v=3" alt=""><b>${esc(p.title)}</b></button>`).join('')}
        <button class="want-opt any ${!t.want ? 'sel' : ''}" data-w=""><span>✦</span><b>Farqi yo'q</b></button></div>`);
    bg.querySelectorAll('[data-w]').forEach((b) => (b.onclick = async () => {
      haptic();
      const kind = b.dataset.w;
      const r = await api('POST', '/api/tree/want', { kind });
      if (!r.ok) return toast(r.message || 'Xatolik');
      t.want = r.want;
      bg.remove();
      toast(kind ? 'Saqlandi — do\'stlaringiz ko\'radi' : 'Saqlandi');
      if (after) after();
    }));
  }

  // Muallif: o'z tilagini ko'radi va o'chira oladi (premium — pul qaytarilmaydi)
  function myWishSheet(o) {
    const bg = sheet(`<img class="ball-big" src="${IMG}ball-${o.kind}.png?v=3" alt="">
      <div class="center eyebrow">Sizning tilagingiz${o.premium ? ' · premium' : ''}</div>
      <p class="wish-text center">${esc(o.text || '')}</p>
      ${o.openOn ? `<p class="muted center">⏳ ${fmtDay(o.openOn)} kuni ochiladi</p>` : ''}
      ${o.groupLink && o.kind === 'ikkimiz' ? `<div class="premium-note">💞 ${o.groupCount ? "Juftingiz o'z qatorini qo'shdi ✅" : "Juftingiz hali qo'shilmadi — havolani unga yuboring."}
        ${o.groupCount ? '' : `<button class="btn gold small" style="margin-top:8px" data-gshare>💌 Juftimga yuborish</button>`}</div>`
        : o.groupLink ? `<div class="premium-note">👥 Jamoaviy tilak: <b>${o.groupCount || 0}/10</b> do'st qo'shildi. Havolani guruhga tashlang — har kim bir-ikki og'iz qo'shadi.
        <button class="btn gold small" style="margin-top:8px" data-gshare>📨 Do'stlarni chaqirish</button></div>` : ''}
      ${o.picked ? `<div class="premium-note">💍 Do'stingiz javob berdi: <b>${esc(o.picked)}</b></div>` : ''}
      <div class="gap"></div>
      <button class="btn ghost small" data-close>Yopish</button>
      <button class="link" style="width:100%;color:#e87979;font-weight:700" data-del>🗑 Tilakni o'chirish</button>`);
    bg.querySelector('[data-close]').onclick = () => bg.remove();
    const gs = bg.querySelector('[data-gshare]');
    if (gs) gs.onclick = () => groupShare(o.groupLink, S.view ? S.view.title : '', o.kind === 'ikkimiz');
    bg.querySelector('[data-del]').onclick = () => {
      bg.remove();
      const cf = sheet(`<div class="center" style="font-size:40px">🗑</div>
        <h2 class="h2 center">Tilakni o'chirasizmi?</h2>
        <p class="muted center">${o.premium
          ? `<b style="color:#f3c76b">Diqqat:</b> bu premium o'yinchoq. O'chirilsa, u uchun to'langan pul <b style="color:var(--ink)">qaytarilmaydi</b>. O'yinchoq, tilak${(o.perks || []).some((p) => p === 'audio' || p === 'photo') ? ", qo'shiq va surat" : ''} butunlay o'chadi.`
          : "O'yinchoq archadan olinadi. Keyin bu archaga yangi bepul tilak yozishingiz mumkin."}</p>
        <div class="err" data-err></div>
        <button class="btn ruby" data-yes>${o.premium ? "Ha, pul qaytmasligini bilaman — o'chirish" : "Ha, o'chirish"}</button>
        <button class="link" style="width:100%" data-no>Yo'q, qolsin</button>`);
      cf.querySelector('[data-no]').onclick = () => cf.remove();
      cf.querySelector('[data-yes]').onclick = async (e) => {
        const btn = e.currentTarget;
        btn.disabled = true;
        const r = await api('POST', `/api/wish/${o.id}/delete`);
        btn.disabled = false;
        if (!r.ok) { cf.querySelector('[data-err]').textContent = r.message; notify('error'); return; }
        notify('success');
        cf.remove();
        await load();
        toast("Tilak o'chirildi");
      };
    };
  }

  // ------------------------------------------------------------------ jamoaviy tilak
  function groupShare(link, to, duo) {
    const text = duo ? `💞 ${to ? to + 'ga ' : ''}ikkimiz birga Yangi yil tilagi yozamiz — sen ham o'z qatoringni qo'sh 🎄`
      : `👥 ${to ? to + 'ga ' : ''}birgalikda Yangi yil tilagi yozyapmiz! Sen ham bir-ikki og'iz qo'sh 🎄`;
    shareLink(link, text);
  }

  function groupScreen() {
    const g = S.group;
    const el = setMain(`<div class="screen">
      <div class="grow"></div>
      <img class="ball-big" src="${IMG}ball-${g.kind}.png?v=3" alt="">
      <div class="center eyebrow">${g.duo ? '💞 Ikkimiz' : '👥 Jamoaviy tilak'}</div>
      <h2 class="h2 center">${esc(g.to)}ga birgalikda tilak</h2>
      ${g.duo ? `<p class="muted center" style="margin:4px 0 14px"><b style="color:var(--ink)">${esc(g.author)}</b> sizni o'zi bilan birga tilak yozishga chaqirdi. 1-yanvar 00:00 da ${esc(g.to)} ikkingizning tilagingizni birga o'qiydi.</p>`
        : `<p class="muted center" style="margin:4px 0 14px"><b style="color:var(--ink)">${esc(g.author)}</b> boshlagan tilakka do'stlar o'z qatorini qo'shyapti. 1-yanvar 00:00 da ${esc(g.to)} hammasini birga o'qiydi. Qo'shilganlar: <b style="color:var(--ink)">${g.count}/${g.max}</b></p>`}
      ${g.mine ? `<div class="paper"><div class="lbl">Siz yozdingiz ✅</div><p class="wish-text" style="color:#3a2a12">${esc(g.mine)}</p></div>`
        : g.isOwner ? `<p class="muted center">Bu tilak sizga atalgan — 1-yanvargacha sabr qiling 🙂</p>`
        : g.isAuthor ? (g.duo && g.count ? `<p class="muted center">Juftingiz o'z qatorini qo'shdi ✅</p>` : `<p class="muted center">Siz bu tilakning muallifisiz — havolani ${g.duo ? 'juftingizga' : "do'stlaringizga"} yuboring.</p><button class="btn gold" data-gshare>${g.duo ? '💌 Juftimga yuborish' : "📨 Do'stlarni chaqirish"}</button>`)
        : g.closed ? `<p class="muted center">${g.duo ? "Bu tilakka juftingiz allaqachon qo'shilgan." : "Bu tilakka endi qo'shib bo'lmaydi."}</p>`
        : `<div class="paper"><div class="lbl">Sizning qatoringiz <span data-glen>0/200</span></div>
            <textarea rows="3" maxlength="200" data-gtext placeholder="Yangi yilda senga…"></textarea></div>
           <div class="err" data-err></div>
           <button class="btn ruby" data-join>✍️ Qo'shilish</button>`}
      <div class="grow"></div>
      <button class="link" data-mine>${S.myTree ? '🎄 Mening archam' : "🎄 O'z archamni yaratish"}</button>
    </div>`);
    const leave = () => { groupCode = ''; S.group = null; goMine(); };
    el.querySelector('[data-mine]').onclick = leave;
    const gs = el.querySelector('[data-gshare]');
    if (gs) gs.onclick = () => groupShare(g.link, g.to, g.duo);
    const ta = el.querySelector('[data-gtext]');
    if (ta) ta.oninput = () => (el.querySelector('[data-glen]').textContent = ta.value.length + '/200');
    const join = el.querySelector('[data-join]');
    if (join) join.onclick = async () => {
      const err = el.querySelector('[data-err]');
      if (ta.value.trim().length < 3) { err.textContent = "Bir-ikki og'iz yozing ✍️"; return; }
      join.disabled = true;
      const r = await api('POST', '/api/group/join', { code: g.code, text: ta.value });
      join.disabled = false;
      if (!r.ok) { err.textContent = r.message; notify('error'); return; }
      notify('success');
      S.group = r.group;
      groupScreen();
      toast("Qo'shildingiz! 1-yanvarda birga ochiladi 🎄");
    };
  }

  // ------------------------------------------------------------------ sovg'a tilak (botda yo'q do'stga)
  async function startGift() {
    haptic();
    if (!(await ensureWrite(0))) return;
    giftMode = true;
    if (!S.catalog.free.includes(form.kind) && !S.me.free && !((S.me.credits || {})[form.kind])) form.kind = S.catalog.free[0];
    wishForm();
  }

  function giftShare(link) {
    const text = "🎁 Senga Yangi yil tilagi yozdim! Ochish uchun archangni yarat — 1-yanvar 00:00 da o'qiysan 🎄";
    shareLink(link, text);
  }

  function giftReadySheet(link) {
    const bg = sheet(`<div class="center" style="font-size:44px">🎁</div>
      <h2 class="h2 center">Sovg'a tilak tayyor!</h2>
      <p class="muted center">Havolani do'stingizga yuboring. U ochib archa yaratishi bilan tilagingiz osiladi — sizga xabar keladi.</p>
      <button class="btn gold" data-send>📨 Do'stga yuborish</button>
      <button class="btn ghost small" style="margin-top:8px" data-copy>🔗 Havolani nusxalash</button>
      <button class="link" style="width:100%" data-close>Yopish</button>`);
    bg.querySelector('[data-send]').onclick = () => giftShare(link);
    bg.querySelector('[data-copy]').onclick = () => copyText(link);
    bg.querySelector('[data-close]').onclick = () => bg.remove();
  }

  function giftsSheet() {
    haptic();
    const bg = sheet(`<div class="center eyebrow">Sovg'a tilaklarim</div>
      <p class="muted center" style="margin:6px 0 12px">Do'stingiz havolani ochib archa yaratguncha tilakni o'chirishingiz mumkin.</p>
      <div data-list></div>
      <button class="link" style="width:100%" data-close>Yopish</button>`);
    const list = bg.querySelector('[data-list]');
    const render = () => {
      list.innerHTML = (S.gifts || []).map((g) => `<div class="wish-row glass" style="cursor:default">
        <img src="${IMG}ball-${g.kind}.png?v=3" alt="">
        <div style="flex:1;min-width:0"><b>${g.claimed ? '✅ ' + esc(g.to || "Do'stingiz") + ' oldi' : '⏳ Kutmoqda'}</b><p>${esc(g.text)}</p>
          ${g.claimed ? '' : `<div class="row" style="margin-top:6px"><button class="btn ghost small" data-share="${g.code}">📨 Yuborish</button><button class="btn ghost small" data-del="${g.code}">🗑 O'chirish</button></div>`}
        </div></div>`).join('') || '<p class="muted center">Hali sovg\'a tilak yo\'q.</p>';
      list.querySelectorAll('[data-share]').forEach((b) => (b.onclick = () => giftShare(S.gifts.find((g) => g.code === b.dataset.share).link)));
      list.querySelectorAll('[data-del]').forEach((b) => (b.onclick = async () => {
        b.disabled = true;
        const r = await api('POST', '/api/gift/delete', { code: b.dataset.del });
        if (!r.ok) { b.disabled = false; return toast(r.message); }
        S.gifts = r.gifts;
        if (r.credits) S.me.credits = r.credits;
        toast("Sovg'a tilak o'chirildi");
        render();
      }));
    };
    render();
    bg.querySelector('[data-close]').onclick = () => { bg.remove(); if (S.myTree) myTreeScreen(); };
  }

  async function claimGift() {
    const code = giftCode;
    giftCode = '';
    const r = await api('POST', '/api/gift/claim', { code });
    S.gift = null;
    await load();
    if (!r.ok) return toast(r.message);
    notify('success');
    sheet(`<div class="center" style="font-size:44px">🎁</div>
      <h2 class="h2 center">Sizga tilak osildi!</h2>
      <p class="muted center"><b>${esc(r.from)}</b> yozgan tilak archangizda — u 1-yanvar 00:00 da ochiladi. Endi havolani boshqa do'stlaringizga ham yuboring!</p>
      <button class="btn gold" data-close>🎄 Archamni ko'rish</button>`).querySelector('[data-close]').onclick = (e) => e.currentTarget.closest('.sheet-bg').remove();
  }

  function goMine() {
    target = null;
    history.replaceState(null, '', location.pathname + (qs.get('dev') ? '?dev=' + qs.get('dev') + '&name=' + encodeURIComponent(qs.get('name') || '') : ''));
    qs.delete('t');
    if (tg && tg.initDataUnsafe) tg.initDataUnsafe.start_param = '';
    load();
  }

  // ------------------------------------------------------------------ «Meni qanchalik bilasan?» (bepul test)
  // Archada — 10 chiroqli girlyanda: do'stlar topgan har savol bitta chiroqni yoqadi (sharlar joyini egallamaydi)
  const QZ_THEMES = [
    ['dostlar', "Do'stlar", "Eng yaqin do'stim kim?", 'gold'],
    ['sevgilim', 'Sevgilim', 'Yuragimni qancha biladi?', 'yurak'],
    ['oila', 'Oila', 'Uydagilar meni taniydimi?', 'naqsh'],
    ['hamkasblar', 'Hamkasblar', 'Ishdagi men va asl men', 'kristall'],
    ['sinfdoshlar', 'Sinfdoshlar', 'Maktabdan beri bilasizmi?', 'qor'],
    ['aralash', 'Aralash', 'Hammasidan bittadan', 'sirli'],
  ];
  const QN = 10;
  let qzBank = null, qzWish = false;
  const qzFill = (s, name) => esc(String(s || '').replace(/\{ism\}/g, name || ''));
  function quizParam() {
    const fromQuery = qs.get('m');
    if (fromQuery && /^\d+$/.test(fromQuery)) return fromQuery;
    const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    return sp && /^m\d+$/.test(sp) ? sp.slice(1) : null;
  }
  let quizOwner = quizParam();
  // Girlyanda: archa shakliga mos 3 qator «osilma» sim; har do'st (testni yechgan) — bitta chiroq
  const QZ_SWAGS = [[30, 37, 50, 47, 70, 40], [22, 54, 50, 68, 78, 56], [15, 72, 50, 88, 86, 74]];
  const QZ_MAX = 18;
  const qzAt = (sw, t) => { const [x0, y0, cx, cy, x1, y1] = sw, u = 1 - t; return [u * u * x0 + 2 * u * t * cx + t * t * x1, u * u * y0 + 2 * u * t * cy + t * t * y1]; };
  const QZ_LEN = QZ_SWAGS.map((sw) => { let p = qzAt(sw, 0), l = 0; for (let k = 1; k <= 40; k++) { const q = qzAt(sw, k / 40); l += Math.hypot(q[0] - p[0], q[1] - p[1]); p = q; } return l; });
  function qzSpots(n) {   // chiroqlar butun sim bo'ylab teng taqsimlanadi
    const tot = QZ_LEN.reduce((a, b) => a + b, 0), out = [];
    for (let k = 0; k < n; k++) {
      let d = ((k + 0.5) / n) * tot, i = 0;
      while (i < QZ_LEN.length - 1 && d > QZ_LEN[i]) { d -= QZ_LEN[i]; i++; }
      out.push(qzAt(QZ_SWAGS[i], Math.min(1, d / QZ_LEN[i])));
    }
    return out;
  }
  const qzTier = (score, n) => (score >= n * 0.9 ? 'g' : score >= n * 0.6 ? 'r' : 'b');   // oltin · pushti · muzrang
  function garlandHtml(view) {
    const q = view.quiz;
    if (!q) return '';
    const pl = q.players || [], shown = pl.slice(-QZ_MAX), extra = pl.length - shown.length;
    const sp = qzSpots(Math.max(1, shown.length));
    const wire = QZ_SWAGS.map(([x0, y0, cx, cy, x1, y1]) => { const d = `M${x0} ${y0} Q${cx} ${cy} ${x1} ${y1}`;
      return pl.length ? `<path d="${d}" vector-effect="non-scaling-stroke"/><path class="hl" d="${d}" vector-effect="non-scaling-stroke"/>` : `<path class="ghost" d="${d}" vector-effect="non-scaling-stroke"/>`; }).join('');
    const last = qzAt(QZ_SWAGS[2], 1);
    return `<div class="garland" data-garland>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none">${wire}</svg>
      ${shown.length ? shown.map((p, i) => `<i class="gb ${qzTier(p.score, q.n)}${p.me ? ' me' : ''}" data-gi="${pl.length - shown.length + i}" style="left:${sp[i][0].toFixed(1)}%;top:${sp[i][1].toFixed(1)}%;--d:${(rand(i + 3, 5) * 3).toFixed(2)}s"></i>`).join('')
        : `<i class="gb off" data-gi="-1" style="left:${sp[0][0].toFixed(1)}%;top:${sp[0][1].toFixed(1)}%"></i>`}
      ${extra > 0 ? `<b class="gb-more" style="left:${last[0]}%;top:${last[1]}%">+${extra}</b>` : ''}
      <div class="gb-tag" data-gtag></div>
    </div>`;
  }
  // pufakcha: navbat bilan har chiroqda kim yoqqani (bo'sh bo'lsa — «Birinchi chiroqni kim yoqadi?»)
  let qzTagTimer = null;
  function garlandTags(root, view) {
    clearInterval(qzTagTimer);
    const g = root.querySelector('[data-garland]');
    if (!g || !view.quiz) return;
    const tag = g.querySelector('[data-gtag]'), pl = view.quiz.players || [];
    const bulbs = [...g.querySelectorAll('.gb')];
    const show = (b) => {
      const i = Number(b.dataset.gi), p = pl[i];
      tag.innerHTML = p ? `<span class="av">${esc((p.me ? 'S' : p.name || '?').slice(0, 1).toUpperCase())}</span><span><b>${esc(p.me ? 'Siz' : p.name)}</b> · <em>${p.score}/${view.quiz.n}</em><small><span>${esc(p.badge)}</span> · <span>${agoText(p.at)}</span></small></span>`
        : `<span>💡</span><span><b>${view.isMine ? 'Birinchi chiroqni kim yoqadi?' : 'Birinchi chiroqni siz yoqing!'}</b><small>${view.isMine ? "Test havolasini do'stlaringizga yuboring" : `${esc(view.title)}ning testini yeching`}</small></span>`;
      tag.style.left = b.style.left; tag.style.top = b.style.top; tag.style.setProperty('--sx', '0px');
      tag.classList.add('show');
      requestAnimationFrame(() => {   // pufakcha ekrandan chiqib ketmasin
        const r = tag.getBoundingClientRect(), W = document.documentElement.clientWidth;
        const dx = r.left < 8 ? 8 - r.left : r.right > W - 8 ? W - 8 - r.right : 0;
        tag.style.setProperty('--sx', dx + 'px');
      });
      bulbs.forEach((x) => x.classList.toggle('sel', x === b));
    };
    let k = bulbs.length - 1;   // eng oxirgi yoqilgan chiroqdan boshlaymiz
    const step = () => {
      if (!g.isConnected) return clearInterval(qzTagTimer);
      tag.classList.remove('show');
      setTimeout(() => { if (g.isConnected) show(bulbs[k]); k = (k + 1) % bulbs.length; }, 260);
    };
    setTimeout(step, 1200);
    if (bulbs.length > 1) qzTagTimer = setInterval(step, 3600);
    g.onclick = (e) => {
      const b = e.target.closest('.gb, .gb-tag, .gb-more');
      if (!b) return;
      haptic();
      garlandSheet(view);
    };
  }
  // chiroq bosilganda: girlyanda ro'yxati
  function garlandSheet(view) {
    const q = view.quiz, pl = q.players || [];
    const order = pl.slice().sort((a, b) => b.score - a.score);
    const avg = pl.length ? Math.round((pl.reduce((a, p) => a + p.score, 0) / pl.length) * 10) / 10 : 0;
    const strip = pl.slice(-8);
    const mine = q.mine && q.mine.done;
    const bg = sheet(`<div class="center eyebrow">${view.isMine ? 'Girlyandangiz' : esc(view.title) + 'ning girlyandasi'}</div>
      <h2 class="h2 center" style="margin:6px 0 4px">${pl.length ? `${pl.length} do'st — ${pl.length} ta chiroq` : 'Hali chiroq yonmagan'}</h2>
      <p class="muted center" style="margin:0 0 12px;font-size:13px">${pl.length ? `O'rtacha ${avg}/${q.n} · har yangi do'st — yangi chiroq` : view.isMine ? "Testni yechgan har do'stingiz bitta chiroq yoqadi" : 'Testni yechsangiz — birinchi chiroq sizniki'}</p>
      ${pl.length ? `<div class="gs-strip"><svg viewBox="0 0 100 20" preserveAspectRatio="none"><path vector-effect="non-scaling-stroke" d="M0 4 Q25 18 50 8 T100 4"/></svg>${strip.map((p, i) => `<i class="gb ${qzTier(p.score, q.n)}" style="left:${(100 / (strip.length + 1)) * (i + 1)}%;top:${i % 2 ? 40 : 28}%"></i>`).join('')}</div>
      <div class="qz-board gs-list">${order.map((p) => `<div class="qz-br${p.me ? ' me' : ''}"><i class="gb ${qzTier(p.score, q.n)}"></i><span class="av">${esc((p.me ? 'S' : p.name || '?').slice(0, 1).toUpperCase())}</span>
        <b>${esc(p.me ? 'Siz' : p.name)}<small><span>${esc(p.badge)}</span> · <span>${agoText(p.at)}</span></small></b><em>${p.score}/${q.n}</em></div>`).join('')}</div>` : ''}
      ${view.isMine ? `<button class="btn gold" style="margin-top:14px" data-gs="share">${icon('send')}${pl.length ? 'Yana chiroq yoqish — havolani yuborish' : 'Havolani yuborish'}</button>
        <button class="link" style="width:100%" data-gs="res">Savollar va natijalar</button>`
        : `<button class="btn gold" style="margin-top:14px" data-gs="play">${mine ? `Natijam: ${q.mine.score}/${q.n}` : q.mine ? 'Testni davom ettirish' : '🎯 Men ham chiroq yoqaman'}</button>
        <button class="link" style="width:100%" data-gs="close">Yopish</button>`}`);
    const act = {
      share: () => shareLink(q.link, tr(`🎯 Meni qanchalik bilasan? ${q.n} ta savol — qani, sinab ko'r!`)),
      res: () => quizOwnerScreen(), play: () => quizPlay(view.owner), close: () => {},
    };
    bg.querySelectorAll('[data-gs]').forEach((b) => (b.onclick = () => { bg.remove(); haptic(); act[b.dataset.gs](); }));
  }
  // bosh sahifa paneli: «Bezash» yonidagi ixcham tugma (archa joyini kamaytirmaydi)
  function quizChip(t) {
    const q = t.quiz;
    const tag = q ? (q.plays ? `<i class="qz-n">${q.plays}</i>` : '') : '<i>YANGI</i>';
    return `<button class="decor-btn qz-btn" data-quiz aria-label="Meni qanchalik bilasan?"><span class="qz-em">🎯</span><span>Test</span>${tag}</button>`;
  }
  function quizFriendChip(v) {
    const q = v.quiz;
    if (!q) return '';
    const done = q.mine && q.mine.done;
    return `<button class="decor-btn qz-btn" data-quizplay aria-label="${esc(v.title)}ni qanchalik bilasiz?"><span class="qz-em">🎯</span><span>${done ? q.mine.score + '/' + q.n : 'Test'}</span>${done ? '' : '<i>YANGI</i>'}</button>`;
  }
  async function qzLoadBank() {
    if (qzBank) return qzBank;
    const r = await api('GET', '/api/quiz/bank?lang=' + ((window.ArchaI18n && ArchaI18n.lang) || 'uz'));
    if (r.ok) qzBank = r.themes;
    return qzBank;
  }
  const qzShuffle = (a) => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  function qzPool(theme) {
    if (theme === 'aralash' || theme === 'own') return qzShuffle(qzBank.flatMap((t) => t.questions));
    const t = qzBank.find((x) => x.key === theme);
    return qzShuffle(t ? t.questions : []);
  }
  // chiroqlar qatori (progress): on — topilgan/belgilangan, bad — adashgan, cur — hozirgi savol
  const qzRow = (states) => `<div class="qz-row"><svg viewBox="0 0 100 10" preserveAspectRatio="none"><path d="M0 3 Q12 9 25 4 T50 4 T75 4 T100 3" vector-effect="non-scaling-stroke"/></svg>
    ${states.map((s, i) => `<i class="gb ${s}" data-b="${i}"></i>`).join('')}</div>`;
  const qzBack = () => `<button class="qz-back" data-qback aria-label="Orqaga"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg></button>`;

  // 1) mavzu tanlash
  async function quizThemes() {
    haptic();
    if (!await qzLoadBank()) return toast("Savollar yuklanmadi — qayta urinib ko'ring");
    let pick = 'dostlar';
    const el = setMain(`<div class="screen qz">
      ${qzBack()}
      <div class="eyebrow">Meni qanchalik bilasan?</div>
      <h1 class="qz-h">Test kimlar uchun?</h1>
      <p class="qz-p">${QN} ta savolga o'zingiz javob berasiz. Testni yechgan har do'stingiz archangizdagi girlyandada bitta chiroq yoqadi.</p>
      <div class="qz-grid">${QZ_THEMES.map(([k, t, s, b]) => `<button class="qz-th th-${k}${k === pick ? ' on' : ''}" data-th="${k}">
        <img src="${IMG}ball-${b}.png?v=3" alt=""><b>${t}</b><small>${s}</small></button>`).join('')}</div>
      <button class="qz-own${pick === 'own' ? ' on' : ''}" data-th="own"><span>✍️</span><span><b>Savollarni o'zim yozaman</b><small>Har savolni o'zingiz tuzasiz yoki to'plamdan tanlaysiz</small></span></button>
      <div class="qz-meta"><span>⏱ 2 daqiqa</span><span>${QN} savol</span><span>Bepul</span></div>
      <button class="btn gold" data-go>Boshlash</button>
    </div>`);
    el.querySelectorAll('[data-th]').forEach((b) => (b.onclick = () => {
      haptic(); pick = b.dataset.th;
      el.querySelectorAll('[data-th]').forEach((x) => x.classList.toggle('on', x === b));
    }));
    el.querySelector('[data-qback]').onclick = () => myTreeScreen();
    el.querySelector('[data-go]').onclick = () => quizBuild(pick);
  }

  // 2) egasi har savolga o'z javobini belgilaydi
  function quizBuild(theme) {
    const name = S.myTree.title;
    const pool = qzPool(theme);
    const take = () => { const q = pool.shift(); return q ? { tag: q.tag, q: q.q, a: q.a.map((x) => ({ ...x })), ans: -1 } : null; };
    const items = Array.from({ length: QN }, () => (theme === 'own' ? null : take()));
    let i = 0;
    const el = setMain(`<div class="screen qz qz-build"><div data-body></div></div>`);
    const draw = () => {
      const it = items[i];
      el.querySelector('[data-body]').innerHTML = `
        <div class="qz-top">${qzBack()}<span class="eyebrow">Savol ${i + 1} / ${QN}</span><span class="qz-pill">${theme === 'own' ? '✍️' : `<img src="${IMG}ball-${(QZ_THEMES.find((x) => x[0] === theme) || [])[3]}.png?v=3" alt="">`} ${esc(theme === 'own' ? "O'z savollarim" : (QZ_THEMES.find((x) => x[0] === theme) || [])[1])}</span></div>
        ${qzRow(items.map((x, k) => (k === i ? 'cur' : x && x.ans >= 0 ? 'on' : '')))}
        ${it ? `<div class="qz-card">${it.tag ? `<span class="qz-tag">${esc(it.tag)}</span>` : ''}<h2>${qzFill(it.q, name)}</h2></div>
          <div class="qz-ans">${it.a.map((a, k) => `<button class="qz-a${it.ans === k ? ' mine' : ''}" data-a="${k}">${it.ans === k ? '<em>Mening javobim</em>' : ''}<span class="qz-e">${esc(a.e || '•')}</span><span>${qzFill(a.t, name)}</span></button>`).join('')}</div>
          <p class="qz-hint">${it.ans >= 0 ? "Do'stlaringiz shu javobni topishi kerak" : 'Qaysi biri siz haqingizda rost? Belgilang'}</p>`
        : `<div class="qz-card empty"><h2>Savolingizni yozing</h2><p>Do'stlaringiz siz haqingizda nimani bilishi kerak? Savol va 4 ta javob yozing.</p></div>`}
        <div class="qz-tools"><button data-swap>↻ ${it ? 'Boshqa savol' : "To'plamdan olish"}</button><button data-edit>✎ ${it ? "O'zim yozaman" : 'Savol yozish'}</button></div>
        <button class="btn prime qz-next" data-next ${it && it.ans >= 0 ? '' : 'disabled'}>${i === QN - 1 ? 'Testni saqlash' : 'Keyingisi'}</button>`;
      const body = el.querySelector('[data-body]');
      body.querySelectorAll('[data-a]').forEach((b) => (b.onclick = () => { haptic(); items[i].ans = Number(b.dataset.a); draw(); }));
      body.querySelector('[data-swap]').onclick = () => {
        haptic();
        const q = take();
        if (!q) return toast("To'plamda savol qolmadi");
        if (items[i] && items[i].ans < 0 && !items[i].own) pool.push({ tag: items[i].tag, q: items[i].q, a: items[i].a });
        items[i] = q; draw();
      };
      body.querySelector('[data-edit]').onclick = () => qzEditor(items[i], name, (it2) => { items[i] = it2; draw(); });
      body.querySelector('[data-qback]').onclick = () => { if (i) { i--; draw(); } else quizThemes(); };
      body.querySelector('[data-next]').onclick = async (e) => {
        if (i < QN - 1) { haptic(); i++; return draw(); }
        e.currentTarget.disabled = true;
        const r = await api('POST', '/api/quiz', { theme, items: items.map((x) => ({ tag: x.tag, q: String(x.q).replace(/\{ism\}/g, name), a: x.a.map((a) => ({ e: a.e, t: String(a.t).replace(/\{ism\}/g, name) })), ans: x.ans })) });
        if (!r.ok) { e.currentTarget.disabled = false; return toast(r.message || 'Xatolik'); }
        notify('success');
        S.myTree.quiz = { n: QN, plays: 0, lit: Array(QN).fill(false), best: null };
        quizOwnerScreen(true);
      };
    };
    draw();
  }
  // savol va javoblarni o'zi yozadi (to'plamdagini tahrirlash ham shu yerda)
  function qzEditor(it, name, done) {
    const cur = it ? { q: String(it.q).replace(/\{ism\}/g, name), a: it.a.map((a) => ({ e: a.e, t: String(a.t).replace(/\{ism\}/g, name) })), ans: it.ans } : { q: '', a: [0, 1, 2, 3].map(() => ({ e: '', t: '' })), ans: -1 };
    const bg = sheet(`<div class="center eyebrow">O'z savolingiz</div>
      <h2 class="h2 center" style="margin:6px 0 14px">Savol va javoblar</h2>
      <textarea class="qz-in" data-q maxlength="140" rows="2" placeholder="Masalan: ${esc(name)} qaysi taomni yaxshi ko'radi?">${esc(cur.q)}</textarea>
      <div class="qz-ed">${cur.a.map((a, k) => `<label class="qz-opt${cur.ans === k ? ' on' : ''}"><button type="button" data-mark="${k}" aria-label="Mening javobim"></button><input data-t="${k}" maxlength="70" value="${esc(a.t)}" placeholder="${k + 1}-javob"></label>`).join('')}</div>
      <p class="muted center" style="font-size:12.5px;margin:8px 0 14px">Doirachani bosib, o'z javobingizni belgilang</p>
      <button class="btn gold" data-save>Saqlash</button>
      <button class="link" style="width:100%" data-close>Bekor qilish</button>`);
    let ans = cur.ans;
    bg.querySelectorAll('[data-mark]').forEach((b) => (b.onclick = () => {
      ans = Number(b.dataset.mark); haptic();
      bg.querySelectorAll('.qz-opt').forEach((x, k) => x.classList.toggle('on', k === ans));
    }));
    bg.querySelector('[data-close]').onclick = () => bg.remove();
    bg.querySelector('[data-save]').onclick = () => {
      const q = bg.querySelector('[data-q]').value.trim();
      const a = [0, 1, 2, 3].map((k) => ({ e: cur.a[k].e || '', t: bg.querySelector(`[data-t="${k}"]`).value.trim() }));
      if (q.length < 5) return toast('Savolni yozing');
      if (a.some((x) => !x.t)) return toast("Hamma 4 ta javobni yozing");
      if (new Set(a.map((x) => x.t.toLowerCase())).size < 4) return toast('Javoblar takrorlanmasin');
      if (ans < 0) return toast("O'z javobingizni belgilang");
      bg.remove();
      done({ tag: it && it.q === q ? it.tag : "O'zim yozdim", q, a, ans, own: true });
    };
  }

  // 3) egasi: natijalar, girlyanda va ulashish
  async function quizOwnerScreen(fresh) {
    const r = await api('GET', '/api/quiz');
    if (!r.ok) return toast(r.message || 'Xatolik');
    if (!r.quiz) return quizThemes();
    const name = r.title, items = r.quiz.items;
    const el = setMain(`<div class="screen qz">
      ${qzBack()}
      <div class="eyebrow">Meni qanchalik bilasan?</div>
      <h1 class="qz-h">${fresh ? 'Test tayyor!' : 'Natijalar'}</h1>
      <p class="qz-p">${r.board.length ? `${r.board.length} do'st yechdi · o'rtacha ${r.avg}/${items.length}. Har do'st archangizda bitta chiroq yoqdi.`
        : "Havolani do'stlaringizga yuboring. Testni yechgan har do'stingiz archangizdagi girlyandada bitta chiroq yoqadi."}</p>
      <button class="btn gold" data-share>${icon('send')}Do'stlarga yuborish</button>
      ${r.board.length ? `<div class="qz-sec">Reyting</div>${qzBoard(r.board)}` : ''}
      <div class="qz-sec">Savollar va javoblaringiz</div>
      <div class="qz-list">${items.map((it, k) => `<div class="qz-li"><i class="qz-num">${k + 1}</i><div><b>${qzFill(it.q, name)}</b>
        <small>${esc(it.a[it.ans].e || '')} ${qzFill(it.a[it.ans].t, name)}${r.board.length ? ` · <em>${r.hits[k]}/${r.board.length} topdi</em>` : ''}</small></div></div>`).join('')}</div>
      <div class="qz-tools"><button data-new>↻ Yangi test</button><button data-del>Testni o'chirish</button></div>
    </div>`);
    const share = () => shareLink(r.link, tr(`🎯 Meni qanchalik bilasan? ${items.length} ta savol — qani, sinab ko'r!`));
    el.querySelector('[data-share]').onclick = () => { haptic(); share(); };
    el.querySelector('[data-qback]').onclick = () => load();
    el.querySelector('[data-new]').onclick = () => {
      if (!r.board.length) return quizThemes();
      const bg = sheet(`<h2 class="h2 center" style="margin:4px 0 8px">Yangi test yaratasizmi?</h2>
        <p class="muted center" style="margin:0 0 16px">${r.board.length} do'stingiz natijasi va girlyanda chiroqlari o'chadi.</p>
        <button class="btn gold" data-ok>Ha, yangisini yarataman</button><button class="link" style="width:100%" data-close>Bekor qilish</button>`);
      bg.querySelector('[data-close]').onclick = () => bg.remove();
      bg.querySelector('[data-ok]').onclick = () => { bg.remove(); quizThemes(); };
    };
    el.querySelector('[data-del]').onclick = () => {
      const bg = sheet(`<h2 class="h2 center" style="margin:4px 0 8px">Testni o'chirasizmi?</h2>
        <p class="muted center" style="margin:0 0 16px">Girlyanda archadan olinadi, havola ishlamay qoladi.</p>
        <button class="btn gold" data-ok>O'chirish</button><button class="link" style="width:100%" data-close>Bekor qilish</button>`);
      bg.querySelector('[data-close]').onclick = () => bg.remove();
      bg.querySelector('[data-ok]').onclick = async () => { bg.remove(); await api('POST', '/api/quiz/delete'); toast("Test o'chirildi"); load(); };
    };
    if (fresh) setTimeout(share, 500);
  }
  const qzBoard = (rows) => `<div class="qz-board">${rows.map((b) => `<div class="qz-br${b.me ? ' me' : ''}"><span class="n">${b.rank}</span>
    <span class="av">${esc((b.me ? 'Siz' : b.name || '?').slice(0, 1).toUpperCase())}</span><b>${b.me ? 'Siz' : esc(b.name)}</b><em>${b.score}</em></div>`).join('')}</div>`;

  // 4) do'st havola orqali o'ynaydi
  async function quizPlay(owner) {
    const r = await api('GET', '/api/quiz?o=' + owner);
    if (!r.ok) { toast(r.message || 'Xatolik'); return load(); }
    if (r.mine) return quizOwnerScreen();
    if (r.done) return quizResult(r, r.result);
    const name = r.title, n = r.items.length;
    let i = r.items.findIndex((x) => x.pick === undefined);
    const states = () => r.items.map((x, k) => (x.pick !== undefined ? (x.pick === x.ans ? 'on' : 'bad') : k === i ? 'cur' : ''));
    const el = setMain(`<div class="screen qz qz-play"><div data-body></div></div>`);
    const body = el.querySelector('[data-body]');
    const intro = () => {
      body.innerHTML = `${qzBack()}<div class="qz-intro">
        <div class="eyebrow">${esc(name)} sizni test qildi</div>
        <h1 class="qz-h">${esc(name)}ni qanchalik bilasiz?</h1>
        <p class="qz-p">${n} ta savol. Yechib bo'lsangiz, ${esc(name)}ning archasidagi girlyandada sizning chirog'ingiz yonadi.</p>
        ${qzRow(states().map(() => ''))}
        <div class="qz-meta"><span>⏱ 2 daqiqa</span><span>${esc(r.themeTitle)}</span>${r.plays ? `<span>${r.plays} kishi yechdi</span>` : ''}</div>
        <button class="btn gold" data-start>Boshlash</button></div>`;
      body.querySelector('[data-start]').onclick = () => { haptic(); askWriteAccess(); draw(); };   // natija botdan keladi
      body.querySelector('[data-qback]').onclick = () => openOwnerTree(owner);
    };
    const draw = () => {
      const it = r.items[i];
      const answered = r.items.filter((x) => x.pick !== undefined);
      body.innerHTML = `<div class="qz-top">${qzBack()}<span class="eyebrow">${esc(name)}ni qanchalik bilasiz?</span><span></span></div>
        ${qzRow(states())}
        <div class="qz-card">${it.tag ? `<span class="qz-tag">${esc(it.tag)}</span>` : ''}<h2>${qzFill(it.q, name)}</h2></div>
        <div class="qz-ans">${it.a.map((a, k) => `<button class="qz-a" data-a="${k}"><span class="qz-e">${esc(a.e || '•')}</span><span>${qzFill(a.t, name)}</span></button>`).join('')}</div>
        <div class="qz-foot"><span class="qz-score" data-score>${answered.length ? `✨ Chiroq yondi · ${r.score} / ${answered.length}` : ''}</span>
          <small>${r.plays ? `${r.plays} do'st yechdi · o'rtacha ${r.avg}/${n}` : 'Birinchi bo\'lib yeching!'}</small>
          <button class="btn prime" data-next hidden>${i === n - 1 ? 'Natijani ko\'rish' : 'Keyingi savol'}</button></div>`;
      body.querySelector('[data-qback]').onclick = () => openOwnerTree(owner);
      let busy = false;
      body.querySelectorAll('[data-a]').forEach((b) => (b.onclick = async () => {
        if (busy) return;
        busy = true;
        const pick = Number(b.dataset.a);
        b.classList.add('wait');
        const a = await api('POST', '/api/quiz/answer', { o: owner, i, pick });
        b.classList.remove('wait');
        if (!a.ok) { busy = false; return toast(a.message || 'Xatolik'); }
        it.pick = a.again ? it.pick ?? pick : pick; it.ans = a.ans; r.score = a.score;
        const right = it.pick === a.ans;
        body.querySelectorAll('[data-a]').forEach((x, k) => {
          x.disabled = true;
          if (k === a.ans) { x.classList.add('right'); x.insertAdjacentHTML('afterbegin', `<em>${right ? 'Topdingiz' : "To'g'ri javob"}</em>`); }
          else if (k === it.pick) x.classList.add('wrong');
          else x.classList.add('dim');
        });
        notify(right ? 'success' : 'error');
        const bulb = body.querySelector(`[data-b="${i}"]`);
        bulb.className = 'gb pop ' + (right ? 'on' : 'bad');
        const done = r.items.filter((x) => x.pick !== undefined).length;
        body.querySelector('[data-score]').textContent = `✨ Chiroq yondi · ${r.score} / ${done}`;
        const next = body.querySelector('[data-next]');
        next.hidden = false;
        next.onclick = () => {
          haptic();
          if (a.done || done === n) return quizResult(r, a.result);
          i = r.items.findIndex((x) => x.pick === undefined);
          draw();
        };
      }));
    };
    if (i <= 0) intro(); else draw();
  }
  function openOwnerTree(owner, wish) {
    qzWish = !!wish;
    quizOwner = null;
    qs.delete('m');
    qs.set('t', String(owner));
    if (tg && tg.initDataUnsafe) tg.initDataUnsafe.start_param = '';
    load();
  }

  // 5) natija: chiroqlar halqasi, nishon, reyting va tilak yozish
  async function quizResult(r, res) {
    if (!res) { const x = await api('GET', '/api/quiz?o=' + r.owner); res = x.result; if (!res) return load(); }
    const name = r.title, n = res.n;
    const ring = Array.from({ length: n }, (_, k) => {
      const a = (k / n) * Math.PI * 2 - Math.PI / 2;
      return `<i class="gb${k < res.score ? ' on lightup' : ''}" style="left:${(50 + 44 * Math.cos(a)).toFixed(2)}%;top:${(50 + 44 * Math.sin(a)).toFixed(2)}%;--k:${k}"></i>`;
    }).join('');
    const line = res.total < 2 ? `Siz ${esc(name)}ning testini birinchi bo'lib yechdingiz!`
      : res.rank === 1 ? `${esc(name)}ni ${res.total} kishi ichida hammadan yaxshi bilasiz!` : `${res.total} kishi ichida ${res.rank}-o'rindasiz.`;
    const more = res.ahead ? ` ${esc(res.ahead.name)}ga ${res.ahead.gap} ball yetmadi!` : '';
    const el = setMain(`<div class="screen qz qz-res">
      ${qzBack()}
      <div class="eyebrow center">Natijangiz</div>
      <div class="qz-ring">${ring}<div class="qz-big"><b data-cnt>0</b><span>/${n}</span><small>To'g'ri</small></div></div>
      <div class="qz-badge">🏅 <span>${esc(res.badge)}</span></div>
      <p class="qz-lit">✨ ${esc(name)}ning archasida chirog'ingiz yondi</p>
      <p class="qz-p center">${line}${more}</p>
      ${qzBoard(res.board)}
      <div class="qz-cta">${S.opened ? '' : `<button class="btn gold" data-wish>✨ ${esc(name)}ga tilak yozish</button>`}
        <button class="btn qz-ghost" data-mine>🎯 O'z testimni yarataman</button></div>
    </div>`);
    const cnt = el.querySelector('[data-cnt]');
    for (let k = 1; k <= res.score; k++) setTimeout(() => { cnt.textContent = k; if (k === res.score) haptic('medium'); }, 250 + k * 90);
    el.querySelector('[data-qback]').onclick = () => openOwnerTree(r.owner);
    const w = el.querySelector('[data-wish]');
    if (w) w.onclick = () => { haptic(); openOwnerTree(r.owner, true); };
    el.querySelector('[data-mine]').onclick = () => {
      haptic();
      quizOwner = null; qs.delete('m');
      if (tg && tg.initDataUnsafe) tg.initDataUnsafe.start_param = '';
      if (!S.myTree) { toast('Avval archangizni yarating — keyin testni tuzasiz'); return goMine(); }
      if (S.myTree.quiz) return quizOwnerScreen();
      quizThemes();
    };
  }

  // ------------------------------------------------------------------ tilak formasi
  const form = { kind: 'red', text: '', adviceKind: '', adviceText: '', showName: true, riddle: false, riddleQ: '', riddleA: '', pay: 'card', audio: null, photos: [], video: null, openOn: '', timeline: [], askQ: '', askA: ['', ''] };
  const maxPhotos = (kind) => (perk(kind, 'album') ? 3 : perk(kind, 'pair') ? 2 : perk(kind, 'photo') ? 1 : 0);
  const perk = (kind, p) => { const x = S.catalog.premium.find((q) => q.kind === kind); return !!x && x.perks.includes(p); };
  const limitOf = (kind) => (perk(kind, 'long') ? 600 : 300);
  // Bepul o'yinchoqni tanlaganda — hazil aralash premiumga undash

  // «▶ Malika qanday ko'radi» — 1-yanvarda ochilish animatsiyasi
  function previewBtn(p) {
    if (!window.ArchaFX) return '';
    const who = giftMode ? "Do'stingiz" : (S.view ? S.view.title : "Do'stingiz");
    return `<button class="preview-btn" data-fxprev>▶ ${esc(who)} qanday ko'radi</button>`;
  }
  function bindPreview(box, p) {
    const b = box.querySelector('[data-fxprev]');
    if (b) b.onclick = (e) => { e.preventDefault(); haptic(); track('preview', p.kind); try { ArchaFX.play(p.kind); } catch (_) {} };
  }
  let formSeen = 0, wantApplied = 0;
  function wishForm(channels) {
    const v = giftMode ? { owner: 0, title: "Do'stingiz" } : S.view;
    if (formSeen !== (v.owner || -1)) { formSeen = v.owner || -1; track('form'); }
    if (!giftMode && wantOf(v) && wantApplied !== v.owner && form.kind === 'red') { wantApplied = v.owner; form.kind = wantOf(v).kind; }
    const cat = S.catalog;
    const freeUsed = !giftMode && S.freeUsed;
    if (freeUsed && !cat.premium.some((p) => p.kind === form.kind)) form.kind = cat.premium[0].kind;
    const isPremium = () => cat.premium.some((p) => p.kind === form.kind);
    const el = setMain(`<div class="screen">
      <div class="row" style="align-items:center;flex:0 0 auto;margin-bottom:12px">
        <button class="link" style="flex:0 0 auto;white-space:nowrap;padding:6px 0;text-align:left" data-back>← Orqaga</button>
        <div style="flex:1;text-align:right" class="eyebrow">${giftMode ? "🎁 Sovg'a tilak" : esc(v.title) + ' archasi'}</div>
      </div>
      <h2 class="h2">${giftMode ? "Botda yo'q do'stga tilak" : 'Tilagingizni yozing'}</h2>
      <p class="muted" style="margin:4px 0 14px">${giftMode ? "Tilakni yozing — havola olasiz. Do'stingiz uni ochib archa yaratishi bilan tilak archasiga osiladi va 1-yanvar 00:00 da ochiladi." : `Faqat ${esc(v.title)} o'qiydi — 1-yanvar 00:00 da.`}</p>
      ${salePct() && !S.me.free ? `<div class="sale-bar"><b>−${salePct()}%</b><span>${S.sale.first ? 'Birinchi premium o\'yinchoqqa chegirma' : 'Premium o\'yinchoqlarga chegirma'}</span>${S.sale.until ? `<i data-saleleft>${saleLeft()}</i>` : ''}</div>` : ''}
      <div class="paper">
        <div class="lbl">O'yinchoq <span data-ballnote></span></div>
        <div class="picker">
          ${cat.free.map((k) => `<button class="pick" data-kind="${k}" ${freeUsed ? 'disabled' : ''}><img src="${IMG}ball-${k}.png?v=3" alt=""></button>`).join('')}
          ${cat.premium.map((p) => `<button class="pick" data-kind="${p.kind}"><img src="${IMG}ball-${p.kind}.png?v=3" alt="">${(S.me.credits || {})[p.kind] ? `<span class="price own">×${S.me.credits[p.kind]}</span>` : `<span class="price ${salePct() && !S.me.free ? 'sale' : ''}">${S.me.free ? 'tekin' : salePct() ? `<s>${kSom(p.uzs)}</s>${kSom(salePrice(p.uzs))}` : kSom(p.uzs)}</span>`}${wantOf(v) && wantOf(v).kind === p.kind ? '<span class="want-dot">♥</span>' : ''}</button>`).join('')}
        </div>
        <div data-premium></div>

        <div data-media></div>
        <div data-extra></div>

        <div class="lbl">Tilak <span data-len>0/300</span></div>
        <textarea rows="4" maxlength="600" data-text placeholder="2027-yilda senga…">${esc(form.text)}</textarea>

        <div class="lbl">2027 uchun tavsiya <span>ixtiyoriy</span></div>
        <div class="chips">${cat.advice.map((a) => `<button class="chip" data-adv="${a.kind}">${esc(a.label)}</button>`).join('')}</div>
        <input class="input" data-advtext maxlength="120" placeholder="Masalan: «Interstellar» filmini ko'r" value="${esc(form.adviceText)}">

        <button class="tog" data-tog="showName" data-namebox><span class="sw"></span><div>Ismim ko'rinsin<small>O'chirsangiz — «Anonim»</small></div></button>
        <button class="tog" data-tog="riddle" data-riddlebox><span class="sw"></span><div>Topishmoq qo'shish<small>Topsa — 1-yanvardan oldin o'qiy oladi (3 urinish)</small></div></button>
        <div class="riddle-box" data-riddle>
          <input class="input" data-rq maxlength="120" placeholder="Savol: Biz qayerda tanishganmiz?" value="${esc(form.riddleQ)}">
          <input class="input" data-ra maxlength="40" placeholder="Javob: maktabda" value="${esc(form.riddleA)}">
        </div>
      </div>
      ${channels ? channelsHtml(channels) : ''}
      <div class="err" data-err></div>
      <div class="gap"></div>
      <button class="btn ruby" data-send>✍️ Tilakni yuborish</button>
    </div>`);
    document.body.classList.add('quiet');   // musiqa tugmasi forma ustiga chiqmasin

    bindChannels(el, () => wishForm());
    el.querySelector('[data-back]').onclick = giftMode ? () => { giftMode = false; load(); } : friendScreen;
    const $text = el.querySelector('[data-text]');
    const $len = el.querySelector('[data-len]');
    const $send = el.querySelector('[data-send]');

    const sync = () => {
      el.querySelectorAll('[data-kind]').forEach((b) => b.classList.toggle('sel', b.dataset.kind === form.kind));
      el.querySelectorAll('[data-adv]').forEach((b) => b.classList.toggle('sel', b.dataset.adv === form.adviceKind));
      el.querySelectorAll('[data-tog]').forEach((b) => b.querySelector('.sw').classList.toggle('on', !!form[b.dataset.tog]));
      const capsule = perk(form.kind, 'capsule'), mystery = perk(form.kind, 'mystery');
      el.querySelector('[data-riddlebox]').style.display = capsule ? 'none' : '';
      el.querySelector('[data-namebox]').style.display = mystery ? 'none' : '';
      el.querySelector('[data-riddle]').style.display = form.riddle && !capsule ? '' : 'none';
      extraBox(el.querySelector('[data-extra]'));
      const lim = limitOf(form.kind);
      if (form.text.length > lim) { form.text = form.text.slice(0, lim); $text.value = form.text; }
      $text.maxLength = lim;
      $len.textContent = form.text.length + '/' + lim;
      const p = cat.premium.find((x) => x.kind === form.kind);
      mediaBox(el.querySelector('[data-media]'));
      el.querySelector('[data-ballnote]').textContent = p ? p.title : (freeUsed ? 'bepul o\'yinchoq ishlatilgan' : 'bepul');
      const box = el.querySelector('[data-premium]');
      const have = p ? ((S.me.credits || {})[p.kind] || 0) : 0;
      const pack = p && (cat.packs || []).find((x) => x.kind === p.kind);
      if (p && have) {
        form.pay = 'credit';
        box.innerHTML = `<div class="premium-note">🎁 Paketingizda <b>${have} ta ${esc(p.title.toLowerCase())}</b> bor — to'lovsiz, darhol osiladi.${previewBtn(p)}</div>`;
        bindPreview(box, p);
        $send.textContent = `🎁 Paketdan osish (${have} ta)`;
      } else if (p) {
        form.pay = 'card';
        if (giftMode && !S.me.free) {
          box.innerHTML = `<div class="premium-note">✨ <b>${esc(p.title)}</b> — ${esc(p.about)}.${previewBtn(p)}<div style="margin-top:6px;font-weight:800">Sovg'a tilakda premium o'yinchoq faqat paketdan osiladi.</div></div>`;
          bindPreview(box, p);
          if (pack) {
            box.firstElementChild.insertAdjacentHTML('beforeend', `<button class="pack-offer" data-buypack="${pack.id}">
              <b>🎁 Paket: ${pack.qty} ta — ${sum(pack.uzs)}</b><span>${sum(pack.full - pack.uzs)} tejaysiz</span></button>`);
            box.querySelector('[data-buypack]').onclick = () => buyPack(pack.id);
          }
          $send.textContent = '🎁 Avval paket oling';
          return;
        }
        if (S.me.free) {
          box.innerHTML = `<div class="premium-note">✨ <b>${esc(p.title)}</b> — ${esc(p.about)}.${previewBtn(p)}<div style="margin-top:6px;font-weight:800">👑 Admin: tekin, darhol osiladi</div></div>`;
          bindPreview(box, p);
          $send.textContent = '👑 Tekin osish';
          return;
        }
        const price = salePrice(p.uzs);
        box.innerHTML = `<div class="premium-note">${wantOf(v) && wantOf(v).kind === p.kind ? `<div class="want-note">♥ ${esc(v.title)} aynan shuni xohlaydi</div>` : ''}✨ <b>${esc(p.title)}</b> — ${esc(p.about)}. ${esc(v.title)}ga maxsus xabar ham boradi.
          ${previewBtn(p)}
          <div style="margin-top:6px;font-weight:800">${price < p.uzs ? `<s class="old">${sum(p.uzs)}</s> ` : ''}${sum(price)} · karta orqali</div></div>`;
        bindPreview(box, p);
        if (pack) {
          box.firstElementChild.insertAdjacentHTML('beforeend', `<button class="pack-offer" data-buypack="${pack.id}">
            <b>🎁 Paket: ${pack.qty} ta — ${sum(pack.uzs)}</b>
            <span>${sum(pack.full - pack.uzs)} tejaysiz · istalgan do'stlaringiz archasiga osasiz</span></button>`);
          box.querySelector('[data-buypack]').onclick = () => buyPack(pack.id);
        }
        $send.innerHTML = price < p.uzs ? `💳 ${sum(price)} — to'lash<small class="save">${sum(p.uzs)} o'rniga · ${sum(p.uzs - price)} tejaysiz</small>` : `💳 ${sum(price)} — to'lash`;
      } else {
        const best = cat.premium.find((x) => x.kind === 'atirgul') || cat.premium[0];
        box.innerHTML = `<div class="nudge free-nudge"><span><b>Bepul tilak — faqat matn.</b> Premiumda surat, ovoz va chiroyli ochilish bor — ${esc(v.title)} 00:00 da aynan shuni ko'radi. Yilda bir marta-ku 🙂</span>
          <div class="fn-row"><button class="fn-play" data-fnplay>▶ Qanday ochilishini ko'rish</button><button class="fn-go" data-upsell>Premium tanlash →</button></div></div>`;
        box.querySelector('[data-upsell]').onclick = () => { form.kind = best.kind; haptic(); track('pick', best.kind); sync(); };
        box.querySelector('[data-fnplay]').onclick = (e) => { e.preventDefault(); haptic(); track('preview', best.kind); try { ArchaFX.play(best.kind); } catch (_) {} };
        $send.textContent = '✍️ Tilakni yuborish';
      }
    };

    el.querySelectorAll('[data-kind]').forEach((b) => (b.onclick = () => {
      form.kind = b.dataset.kind; haptic(); sync();
      if (isPremium()) track('pick', form.kind);
    }));
    const left = el.querySelector('[data-saleleft]');
    if (left) {
      const tick = () => { if (!document.body.contains(left)) return clearInterval(iv); const t = saleLeft(); if (!t) { clearInterval(iv); left.parentNode.remove(); return; } left.textContent = t; };
      const iv = setInterval(tick, 1000);
    }
    el.querySelectorAll('[data-adv]').forEach((b) => (b.onclick = () => { form.adviceKind = form.adviceKind === b.dataset.adv ? '' : b.dataset.adv; haptic(); sync(); }));
    el.querySelectorAll('[data-tog]').forEach((b) => (b.onclick = () => { form[b.dataset.tog] = !form[b.dataset.tog]; haptic(); sync(); }));
    $text.oninput = () => { form.text = $text.value; $len.textContent = form.text.length + '/' + limitOf(form.kind); };
    el.querySelector('[data-advtext]').oninput = (e) => (form.adviceText = e.target.value);
    el.querySelector('[data-rq]').oninput = (e) => (form.riddleQ = e.target.value);
    el.querySelector('[data-ra]').oninput = (e) => (form.riddleA = e.target.value);
    sync();

    $send.onclick = async () => {
      const err = el.querySelector('[data-err]');
      err.textContent = '';
      if (form.text.trim().length < 3) { err.textContent = 'Tilakni yozing ✍️'; return; }
      if (form.adviceText.trim() && !form.adviceKind) { err.textContent = 'Tavsiya turini tanlang'; return; }
      if (form.riddle && (!form.riddleQ.trim() || !form.riddleA.trim())) { err.textContent = 'Topishmoq savoli va javobini yozing'; return; }
      if (form.kind === 'musiqa' && !form.audio) { err.textContent = "Qo'shiq yuklang yoki ovozli tabrik yozing 🎵"; return; }
      if (form.kind === 'surat' && !form.photos.length) { err.textContent = 'Kamida bitta surat tanlang 📸'; return; }
      if (form.kind === 'video' && !form.video) { err.textContent = 'Video tabrik yuklang 🎬'; return; }
      if (perk(form.kind, 'capsule') && !form.openOn) { err.textContent = 'Kapsula ochiladigan sanani tanlang ⏳'; return; }
      if (perk(form.kind, 'timeline') && !form.timeline.length) { err.textContent = "Kamida bitta surat qo'shing 📸"; return; }
      if (perk(form.kind, 'question') && (form.askQ.trim().length < 3 || !form.askA[0].trim() || !form.askA[1].trim())) { err.textContent = 'Savolni va ikkita javobni yozing 💍'; return; }
      if (giftMode && isPremium() && !S.me.free && !((S.me.credits || {})[form.kind])) { err.textContent = "Bepul o'yinchoq tanlang yoki paket oling"; return; }
      $send.disabled = true;
      const r = await api('POST', giftMode ? '/api/gift' : '/api/wish', {
        owner: v.owner, kind: form.kind, text: form.text, showName: form.showName,
        adviceKind: form.adviceKind, adviceText: form.adviceText,
        riddleQ: form.riddle && !perk(form.kind, 'capsule') ? form.riddleQ : '', riddleA: form.riddle && !perk(form.kind, 'capsule') ? form.riddleA : '',
        video: perk(form.kind, 'video') && form.video ? form.video.id : undefined,
        openOn: perk(form.kind, 'capsule') ? form.openOn : undefined,
        pay: isPremium() ? form.pay : undefined,
        audio: perk(form.kind, 'audio') && form.audio ? form.audio.id : undefined,
        photos: form.photos.slice(0, maxPhotos(form.kind)).map((x) => x.id),
        timeline: perk(form.kind, 'timeline') ? form.timeline.map((x) => ({ photo: x.id, date: x.date, caption: x.caption })) : undefined,
        askQ: perk(form.kind, 'question') ? form.askQ : undefined, askA: perk(form.kind, 'question') ? form.askA : undefined,
      });
      $send.disabled = false;
      if (r.code === 'sub') return wishForm(r.channels);
      if (r.code === 'start') return startSheet(v.owner, r.link);
      if (giftMode && r.ok) {
        notify('success');
        resetForm();
        giftMode = false;
        S.gifts = r.gifts;
        if (r.credits) S.me.credits = r.credits;
        if (S.myTree) myTreeScreen(); else createScreen();
        return giftReadySheet(r.link);
      }
      if (r.code === 'free_used') { S.freeUsed = true; form.kind = cat.premium[0].kind; toast(r.message); return wishForm(); }
      if (!r.ok) { err.textContent = r.message; notify('error'); return; }
      if (r.code === 'credit') { S.me.credits = {}; toast(r.message); return wishForm(); }
      if (r.credits) S.me.credits = r.credits;
      if (r.wish) return hung(r.wish, r.group);
      if (r.method === 'card') return paySheet(r);
    };
  }

  function resetForm() {
    Object.assign(form, { text: '', adviceKind: '', adviceText: '', riddle: false, riddleQ: '', riddleA: '', audio: null, photos: [], video: null, openOn: '', timeline: [], askQ: '', askA: ['', ''] });
  }

  // ------------------------------------------------------------------ premium media (qo'shiq, ovoz, surat)
  async function uploadMedia(type, blob, filename) {
    const fd = new FormData();
    fd.append('type', type);
    fd.append('file', blob, filename);
    try {
      return await (await fetch('/api/media', { method: 'POST', headers: { Authorization: authHeader() }, body: fd })).json();
    } catch (_) { return { ok: false, message: "Tarmoq xatosi. Qayta urinib ko'ring." }; }
  }

  // Yangi o'yinchoqlar: kapsula sanasi, sirli/jamoa/pochta/bashorat izohi
  function extraBox(box) {
    const k = form.kind;
    if (perk(k, 'capsule')) {
      const [lo, hi] = S.capsule || ['', ''];
      box.innerHTML = `<div class="lbl">Kapsula qachon ochilsin?</div>
        <input class="input" type="date" data-day min="${lo}" max="${hi}" value="${esc(form.openOn)}">
        <small class="muted" style="display:block;margin:-4px 0 8px">Tug'ilgan kun, to'y, imtihon kuni… (${fmtDay(lo)} — ${fmtDay(hi)})</small>`;
      box.querySelector('[data-day]').onchange = (e) => (form.openOn = e.target.value);
    } else if (perk(k, 'mystery') && !perk(k, 'group')) {
      box.innerHTML = `<div class="premium-note">🕵️ Ismingiz yashirin bo'ladi — do'stingiz uni 4 ta ism orasidan topishi kerak.</div>`;
    } else if (perk(k, 'group')) {
      box.innerHTML = `<div class="premium-note">👥 Yuborgandan keyin havola olasiz — do'stlaringiz unga o'z qatorini qo'shadi (10 kishigacha).</div>`;
    } else if (perk(k, 'duo')) {
      box.innerHTML = `<div class="premium-note">💞 Yuborgandan keyin havola olasiz — uni juftingizga yuboring, u ham o'z qatorini qo'shadi. Tilak ikkingiz nomidan ochiladi.</div>`;
    } else if (perk(k, 'timeline')) timelineBox(box);
    else if (perk(k, 'question')) {
      box.innerHTML = `<div class="ask-edit"><div class="lbl">Savolingiz</div>
        <input class="input" data-askq maxlength="120" placeholder="Masalan: Yozda qayerga boramiz?" value="${esc(form.askQ)}">
        <div class="two"><input class="input" data-aska="0" maxlength="40" placeholder="1-javob: Samarqand" value="${esc(form.askA[0])}">
        <input class="input" data-aska="1" maxlength="40" placeholder="2-javob: Dengizga" value="${esc(form.askA[1])}"></div>
        <small style="display:block;margin:-2px 0 10px;color:#8a7350">💍 Do'stingiz bittasini tanlaydi — javobini botda darhol bilasiz</small></div>`;
      box.querySelector('[data-askq]').oninput = (e) => (form.askQ = e.target.value);
      box.querySelectorAll('[data-aska]').forEach((x) => (x.oninput = (e) => (form.askA[Number(x.dataset.aska)] = e.target.value)));
    } else box.innerHTML = '';
  }

  // Medalyon: 5 tagacha surat — har biriga sana va izoh
  function timelineBox(box) {
    const T = form.timeline;
    box.innerHTML = `<div class="lbl">Ikkingizning tarixingiz <span>${T.length}/5</span></div>
      <div class="tl-edit">${T.map((x, i) => `<div class="tl-row"><img src="${x.url}" alt="">
        <div><input class="input" type="date" data-tld="${i}" value="${esc(x.date)}"><input class="input" data-tlc="${i}" maxlength="80" placeholder="Izoh: Birinchi uchrashuv" value="${esc(x.caption)}"></div>
        <button class="x" data-tlx="${i}">✕</button></div>`).join('')}</div>
      ${T.length < 5 ? `<div class="row media-btns"><label class="mpick">📷 Surat qo'shish<input type="file" accept="image/*" hidden data-tlfile></label></div>` : ''}
      <small class="muted" style="display:block;margin:2px 0 10px">Ochilganda suratlar sana bo'yicha birin-ketin chiqadi</small><div class="err" data-tlerr></div>`;
    box.querySelectorAll('[data-tld]').forEach((x) => (x.onchange = (e) => (T[Number(x.dataset.tld)].date = e.target.value)));
    box.querySelectorAll('[data-tlc]').forEach((x) => (x.oninput = (e) => (T[Number(x.dataset.tlc)].caption = e.target.value)));
    box.querySelectorAll('[data-tlx]').forEach((x) => (x.onclick = () => { T.splice(Number(x.dataset.tlx), 1); timelineBox(box); }));
    const f = box.querySelector('[data-tlfile]');
    if (f) f.onchange = async (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      f.parentElement.firstChild.textContent = '⏳ Yuklanmoqda…';
      const small = await shrink(file);
      const r = await uploadMedia('photo', small, 'surat.jpg');
      if (!r.ok) { box.querySelector('[data-tlerr]').textContent = r.message; notify('error'); f.parentElement.firstChild.textContent = "📷 Surat qo'shish"; return; }
      T.push({ id: r.id, url: URL.createObjectURL(small), date: '', caption: '' });
      notify('success'); timelineBox(box);
    };
  }

  let recorder = null;
  function mediaBox(box) {
    const wantA = perk(form.kind, 'audio'), wantP = perk(form.kind, 'photo'), wantV = perk(form.kind, 'video');
    if (!wantA && !wantP && !wantV) { box.innerHTML = ''; return; }
    const vd = form.video;
    const a = form.audio, most = maxPhotos(form.kind);
    if (form.photos.length > most) form.photos = form.photos.slice(0, most);
    box.innerHTML = `<div class="media-box">
      ${wantV ? `<div class="lbl">Video tabrik ${form.kind === 'video' ? '' : '<span>ixtiyoriy</span>'}</div>
        ${vd ? `<div class="media-row"><video class="media-video" src="${vd.url}" controls playsinline></video><button class="x" data-rm="video">✕</button></div>`
          : `<div class="row media-btns"><label class="mpick">🎬 Video tanlash<input type="file" accept="video/*" hidden data-vfile></label></div>
             <small class="muted">1 daqiqagacha, 20 MB gacha</small>`}` : ''}
      ${wantA ? `<div class="lbl">Qo'shiq yoki ovozli tabrik ${form.kind === 'musiqa' ? '' : '<span>ixtiyoriy</span>'}</div>
        ${a ? `<div class="media-row"><audio controls src="${a.url}"></audio><button class="x" data-rm="audio">✕</button></div>
              <small class="muted">${a.voice ? '🎙 Ovozli tabrik' : '🎵 ' + esc(a.name)} — 1-yanvarda ochilganda yangraydi</small>`
            : `<div class="row media-btns">
                <label class="mpick">🎵 Qo'shiq yuklash<input type="file" accept="audio/*,.mp3,.m4a" hidden data-afile></label>
                <button class="mpick" data-rec>🎙 Ovoz yozish</button></div>`}` : ''}
      ${wantP ? `<div class="lbl">${most > 1 ? `Suratlar · ${form.photos.length}/${most}` : 'Surat'} ${form.kind === 'surat' ? '' : '<span>ixtiyoriy</span>'}</div>
        <div class="photo-row">${form.photos.map((ph, i) => `<div class="media-row"><img class="media-photo" src="${ph.url}" alt=""><button class="x" data-rmp="${i}">✕</button></div>`).join('')}
        ${form.photos.length < most ? `<label class="mpick">📷 ${form.photos.length ? "Yana qo'shish" : 'Surat tanlash'}<input type="file" accept="image/*" hidden data-pfile></label>` : ''}</div>` : ''}
      <div class="err" data-merr></div>
    </div>`;
    const merr = box.querySelector('[data-merr]');
    const busy = (lbl, on, text) => { if (lbl) { lbl.classList.toggle('busy', on); if (text) lbl.firstChild.textContent = text; } };
    box.querySelectorAll('[data-rm]').forEach((b) => (b.onclick = () => { form[b.dataset.rm] = null; haptic(); mediaBox(box); }));
    box.querySelectorAll('[data-rmp]').forEach((b) => (b.onclick = () => { form.photos.splice(Number(b.dataset.rmp), 1); haptic(); mediaBox(box); }));
    const af = box.querySelector('[data-afile]');
    if (af) af.onchange = async (e) => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      if (f.size > 10 * 1024 * 1024) { merr.textContent = "Fayl katta — 10 MB gacha qo'shiq tanlang."; return; }
      busy(af.parentElement, true, '⏳ Yuklanmoqda…');
      const r = await uploadMedia('audio', f, f.name);
      if (!r.ok) { busy(af.parentElement, false, "🎵 Qo'shiq yuklash"); merr.textContent = r.message; notify('error'); return; }
      form.audio = { id: r.id, url: URL.createObjectURL(f), name: f.name.slice(0, 40) };
      notify('success'); mediaBox(box);
    };
    const pf = box.querySelector('[data-pfile]');
    if (pf) pf.onchange = async (e) => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      busy(pf.parentElement, true, '⏳ Yuklanmoqda…');
      const small = await shrink(f);
      const r = await uploadMedia('photo', small, 'surat.jpg');
      if (!r.ok) { busy(pf.parentElement, false, '📷 Surat tanlash'); merr.textContent = r.message; notify('error'); return; }
      form.photos.push({ id: r.id, url: URL.createObjectURL(small) });
      notify('success'); mediaBox(box);
    };
    const vf = box.querySelector('[data-vfile]');
    if (vf) vf.onchange = async (e) => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      if (f.size > 20 * 1024 * 1024) { merr.textContent = 'Video katta — 20 MB gacha (1 daqiqagacha) tanlang.'; return; }
      const url = URL.createObjectURL(f);
      const dur = await new Promise((ok) => { const v = document.createElement('video'); v.preload = 'metadata'; v.onloadedmetadata = () => ok(v.duration); v.onerror = () => ok(0); v.src = url; });
      if (dur > 65) { merr.textContent = 'Video 1 daqiqadan uzun — qisqaroq tanlang.'; return; }
      busy(vf.parentElement, true, '⏳ Yuklanmoqda…');
      const r = await uploadMedia('video', f, f.name || 'video.mp4');
      if (!r.ok) { busy(vf.parentElement, false, '🎬 Video tanlash'); merr.textContent = r.message; notify('error'); return; }
      form.video = { id: r.id, url };
      notify('success'); mediaBox(box);
    };
    const rec = box.querySelector('[data-rec]');
    if (rec) rec.onclick = () => recordVoice(rec, merr, box);
  }

  function recordVoice(btn, merr, box) {
    return recordAudio(btn, (m) => { merr.textContent = m; }, (r, blob) => {
      if (!r) { mediaBox(box); return; }
      if (!r.ok) { mediaBox(box); box.querySelector('[data-merr]').textContent = r.message; return; }
      form.audio = { id: r.id, url: URL.createObjectURL(blob), voice: true };
      notify('success'); mediaBox(box);
    });
  }

  // Ovoz yozish (60 soniyagacha) va yuklash: onDone(javob, blob) yoki onDone(null) — juda qisqa bo'lsa
  async function recordAudio(btn, onErr, onDone) {
    if (recorder) { recorder.stop(); return; }
    if (!navigator.mediaDevices || !window.MediaRecorder) { onErr("Bu qurilmada ovoz yozib bo'lmaydi."); return; }
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch (_) { onErr('Mikrofonga ruxsat bering.'); return; }
    const type = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', 'audio/ogg'].find((t) => MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(t)) || '';
    const chunks = [];
    recorder = new MediaRecorder(stream, type ? { mimeType: type } : undefined);
    recorder.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
    let left = 60;
    const tick = setInterval(() => { left -= 1; btn.textContent = `⏹ To'xtatish · ${left}s`; if (left <= 0 && recorder) recorder.stop(); }, 1000);
    btn.textContent = `⏹ To'xtatish · ${left}s`;
    btn.classList.add('rec');
    if (music) music.pause();
    recorder.onstop = async () => {
      clearInterval(tick);
      stream.getTracks().forEach((t) => t.stop());
      recorder = null;
      const blob = new Blob(chunks, { type: (chunks[0] && chunks[0].type) || type || 'audio/webm' });
      if (blob.size < 2000) { onDone(null); return; }
      btn.textContent = '⏳ Saqlanmoqda…';
      const ext = blob.type.includes('mp4') ? 'm4a' : blob.type.includes('ogg') ? 'ogg' : 'webm';
      onDone(await uploadMedia('audio', blob, 'ovoz.' + ext), blob);
    };
    recorder.start(250);
    haptic('medium');
  }

  // Egasi uchun: premium media (fetch + Authorization, keyin blob URL)
  async function mediaUrl(id, what, i) {
    try {
      const r = await fetch(`/api/wish/${id}/media/${what}${i ? '?i=' + i : ''}`, { headers: { Authorization: authHeader() } });
      return r.ok ? URL.createObjectURL(await r.blob()) : null;
    } catch (_) { return null; }
  }

  async function hung(wishId, group) {
    const wasFree = !S.catalog.premium.some((p) => p.kind === form.kind);
    const duo = perk(form.kind, 'duo');
    notify('success');
    resetForm();
    justHung = wishId;
    await load();
    if (!group) return successSheet(null, wasFree);
    const to = S.view ? S.view.title : '';
    if (duo) {
      const d = sheet(`<img class="ball-big" src="${IMG}ball-ikkimiz.png?v=3" alt="">
        <h2 class="h2 center">«Ikkimiz» osildi!</h2>
        <p class="muted center">Endi havolani juftingizga yuboring — u o'z qatorini qo'shadi. 1-yanvarda ${esc(to)} ikkingizning tilagingizni birga o'qiydi.</p>
        <button class="btn gold" data-send>💌 Juftimga yuborish</button>
        <button class="btn ghost small" style="margin-top:8px" data-copy>🔗 Havolani nusxalash</button>
        <button class="link" style="width:100%" data-close>Yopish</button>`);
      d.querySelector('[data-send]').onclick = () => groupShare(group, to, true);
      d.querySelector('[data-copy]').onclick = () => copyText(group);
      d.querySelector('[data-close]').onclick = () => d.remove();
      return;
    }
    const bg = sheet(`<div class="center" style="font-size:44px">👥</div>
      <h2 class="h2 center">Jamoaviy tilak osildi!</h2>
      <p class="muted center">Endi havolani do'stlaringizga yoki guruhga yuboring — har biri ${esc(to)}ga bir-ikki og'iz qo'shadi. 1-yanvarda hammasi birga ochiladi.</p>
      <button class="btn gold" data-send>📨 Do'stlarni chaqirish</button>
      <button class="btn ghost small" style="margin-top:8px" data-copy>🔗 Havolani nusxalash</button>
      <button class="link" style="width:100%" data-close>Yopish</button>`);
    bg.querySelector('[data-send]').onclick = () => groupShare(group, to);
    bg.querySelector('[data-copy]').onclick = () => copyText(group);
    bg.querySelector('[data-close]').onclick = () => bg.remove();
  }

  function successSheet(extra, wasFree) {
    const bg = sheet(`<div class="center" style="font-size:44px;margin-top:-4px">🎄</div>
      <h2 class="h2 center">Tilagingiz osildi!</h2>
      <p class="muted center">${extra || `${esc(S.view ? S.view.title : '')} uni 1-yanvar 00:00 da o'qiydi.`} Endi o'z archangizni yarating — do'stlaringiz sizga ham tilak qoldirsin.</p>
      ${wasFree && !S.me.free && S.view && !S.opened ? `<button class="nudge" data-upsell><span>🎈 Bepul o'yinchog'ingiz osildi! Endi tasavvur qiling: 1-yanvar, ${esc(S.view.title)} archani ochadi — va <b>sizning ovozingiz</b> yangraydi, ekranda salyut otiladi 🎆</span><i class="cta">⭐ Premium o'yinchoq qo'shish →</i></button>` : ''}
      <button class="btn gold" data-mine>${S.myTree ? '🎄 Mening archam' : "🎄 O'z archamni yaratish"}</button>
      <button class="link" style="width:100%" data-close>Yopish</button>`);
    const up = bg.querySelector('[data-upsell]');
    if (up) up.onclick = () => { bg.remove(); form.kind = 'yulduz'; wishForm(); };
    bg.querySelector('[data-mine]').onclick = () => { bg.remove(); goMine(); };
    bg.querySelector('[data-close]').onclick = () => bg.remove();
  }

  // ------------------------------------------------------------------ bezash (fon va archa)
  // Archani bezash — to'liq ekran: archa jonli almashadi (o'yinchoqlari bilan), pastda archa / fon tanlash.
  // Archalar sig'imi har xil: qimmatrog'i — kattaroq (catalog.themes.tree[].cap).
  function themeSheet(tab0) {
    haptic();
    document.querySelectorAll('.sheet-bg').forEach((x) => x.remove());
    const cat = S.catalog.themes;
    const owned = new Set(S.me.themes || []);
    const t = S.myTree;
    const cur = themeOf(t);
    const pick = { ...cur };
    let tab = tab0 === 'bg' ? 'bg' : 'tree';
    const has = (part, it) => !it.premium || S.me.free || owned.has(`${part}:${it.id}`);
    const kfmt = (n) => (n >= 1000 ? String(Math.round(n / 100) / 10).replace(/\.0$/, '') + 'K' : String(n));
    const n = t.ornaments.length;
    const view = () => ({ ...t, theme: { ...pick }, ghosts: !t.count && !S.opened });
    const el = setMain(`<div class="screen home decor-mode">${sceneHtml(view(), S.opened, '', '<div data-panel></div>')}</div>`);
    const scene = el.querySelector('[data-scene]');
    scene.querySelector('.scene-top').innerHTML = `<div class="dm-top"><button class="dm-x" data-x aria-label="Yopish">✕</button>
        <div class="dm-t"><h2>Archani bezash</h2><span class="dm-pv" data-pv hidden><i></i>Ko'rinish — hali saqlanmagan</span></div><i></i></div>`;
    const panel = scene.querySelector('footer.dock');
    panel.classList.add('dm-panel');
    scene.querySelector('[data-x]').onclick = () => { haptic(); myTreeScreen(); };
    let scrollTo = true;
    const paintTree = () => {
      const v = view();
      scene.querySelector('.scene-bg').src = thImg('bg', pick.bg);
      scene.querySelector('.scene-tree').innerHTML = treeHtml(v, S.opened);
      sceneFit(el, v);
      layoutTree(el, v);
      scene.querySelector('[data-pv]').hidden = pick.bg === cur.bg && pick.tree === cur.tree;
    };
    const render = () => {
      const items = cat[tab];
      const it = items.find((x) => x.id === pick[tab]) || items[0];
      const capNow = capOf(cur.tree), capNew = capOf(pick.tree);
      const tag = (part, x) => (has(part, x) ? (x.premium ? '<span class="dm-pr own">✓</span>' : '<span class="dm-pr free">bepul</span>') : `<span class="dm-pr">${kfmt(x.uzs)}</span>`);
      const cards = items.map((x) => `<button class="dm-card${x.id === pick[tab] ? ' on' : ''}" data-id="${x.id}">
          <span class="dm-th"><img src="${thImg('bg', tab === 'bg' ? x.id : pick.bg, 1)}" alt=""><img src="${thImg('tree', tab === 'tree' ? x.id : pick.tree, 1)}" alt="">
          ${tag(tab, x)}${tab === 'tree' ? `<span class="dm-cap">${capOf(x.id)} joy</span>` : ''}</span><b>${esc(x.title.replace(/ archa$/, ''))}</b></button>`).join('');
      let info;
      if (tab === 'tree') {
        const d = capNew - capNow, wait = Math.max(0, n - capNew);
        info = `<div class="r1"><h3>${esc(it.title)}</h3>${d ? `<span class="${d > 0 ? 'up' : 'down'}">${d > 0 ? '+' : '−'}${Math.abs(d)} joy</span>` : ''}</div>
          <p>${capNew} ta o'yinchoq sig'adi · ${n ? `sizda ${n} ta` : "hali o'yinchoq yo'q"}${wait ? ` · <b>${wait} tasi joy kutadi</b>` : ''}</p>
          <div class="dm-meter"><s style="width:${Math.min(100, d > 0 ? 100 : capNew / Math.max(capNow, 1) * 100)}%"></s><b style="width:${Math.min(100, n / capNew * 100)}%"></b></div>
          <div class="dm-leg"><span>${Math.min(n, capNew)} osilgan</span><span>${pick.tree === cur.tree ? 'Hozirgi archangiz' : `${esc(cat.tree.find((x) => x.id === cur.tree)?.title.replace(/ archa$/, '') || '')}: ${capNow} → ${capNew}`}</span></div>`;
      } else {
        info = `<div class="r1"><h3>${esc(it.title)}</h3><span class="${has('bg', it) ? 'own' : 'up'}">${has('bg', it) ? (it.premium ? '✓ sizniki' : 'bepul') : sum(it.uzs)}</span></div>
          <p>Do'stlaringiz ham archangizni shu xonada ko'radi</p>`;
      }
      const need = ['tree', 'bg'].map((part) => [part, cat[part].find((x) => x.id === pick[part])]).filter(([part, x]) => x && !has(part, x));
      const same = pick.bg === cur.bg && pick.tree === cur.tree;
      const tb = S.catalog.themeBundles || {};
      const rest = ['tree', 'bg'].flatMap((p) => cat[p].filter((x) => x.premium && !owned.has(`${p}:${x.id}`)));
      const rf = rest.reduce((a, x) => a + x.uzs, 0);
      const allPrice = Math.max(1000, Math.floor(rf * (100 - (tb.all || 0)) / 100000 + 0.5) * 1000);
      const promo = S.catalog.card && !S.me.free && tb.all != null && rest.length > 1 && need.length;
      let cta;
      if (need.length) {
        const total = need[0][1].uzs;
        cta = S.catalog.card ? `<button class="btn gold" data-buy>💳 To'lash · ${sum(total)}</button>
            ${promo ? `<button class="dm-promo" data-all>⭐ <span><b>Hammasi birga — ${rest.length} ta bezak</b><small><s>${money(rf)}</s> ${money(allPrice)} so'm</small></span><em>−${Math.round((1 - allPrice / rf) * 100)}%</em></button>` : ''}
            <div class="dm-sub">Bir marta to'laysiz — doim sizniki · tilaklar joyida qoladi</div>`
          : '<p class="muted center">To\'lov hozircha yoqilmagan.</p>';
      } else {
        cta = `<button class="btn gold" data-apply ${same ? 'disabled' : ''}>${same ? '✓ Archangizda shu turibdi' : "✅ Archaga qo'yish"}</button>
          <div class="dm-sub">Do'stlaringiz ham archangizni shu ko'rinishda ko'radi</div>`;
      }
      const keep = panel.querySelector('[data-car]');
      const left = keep ? keep.scrollLeft : 0;
      panel.innerHTML = `<div class="dm-seg">${[['tree', '🎄 Archa'], ['bg', '🌌 Fon'], ['box', "🎁 Qutilar"]].map(([k, l]) =>
          `<button class="${k === tab ? 'on' : ''}" data-tab="${k}">${l}</button>`).join('')}</div>
        <div class="dm-car" data-car>${cards}</div>
        <div class="dm-info">${info}</div>
        <div class="err" data-err></div>
        <div class="dm-cta">${cta}</div>`;
      const car = panel.querySelector('[data-car]');
      const on = car.querySelector('.on');
      if (scrollTo && on) car.scrollLeft = on.offsetLeft - (car.clientWidth - on.offsetWidth) / 2;
      else car.scrollLeft = left;
      scrollTo = false;
      car.querySelectorAll('[data-id]').forEach((b) => (b.onclick = () => {
        if (pick[tab] === b.dataset.id) return;
        haptic(); pick[tab] = b.dataset.id; paintTree(); render();
      }));
      panel.querySelectorAll('[data-tab]').forEach((b) => (b.onclick = () => {
        if (b.dataset.tab === 'box') { haptic(); return shelfSheet(S.myTree); }
        if (b.dataset.tab === tab) return;
        haptic(); tab = b.dataset.tab; scrollTo = true; render();
      }));
      const err = (m) => { panel.querySelector('[data-err]').textContent = m; notify('error'); };
      const pay = async (item, apply, btn) => {
        btn.disabled = true;
        const r = await api('POST', '/api/theme', { item, pay: 'card', apply });
        btn.disabled = false;
        if (!r.ok) return err(r.message);
        if (r.tree) { S.myTree = r.tree; myTreeScreen(); toast('Archangiz yangilandi 🎨'); return; }
        paySheet({ ...r, theme: true });
      };
      const buy = panel.querySelector('[data-buy]');
      if (buy) buy.onclick = () => { haptic(); const [p, x] = need[0]; pay(`${p}:${x.id}`, undefined, buy); };
      const all = panel.querySelector('[data-all]');
      if (all) all.onclick = () => { haptic(); pay('all:all', need.map(([q, y]) => `${q}:${y.id}`), all); };
      const ap = panel.querySelector('[data-apply]');
      if (ap) ap.onclick = async () => {
        ap.disabled = true;
        for (const part of ['bg', 'tree']) {
          if (pick[part] === cur[part]) continue;
          const r = await api('POST', '/api/theme', { item: `${part}:${pick[part]}` });
          if (!r.ok) { ap.disabled = false; return err(r.message); }
          S.myTree = r.tree;
        }
        notify('success');
        myTreeScreen();
        toast('Archangiz yangilandi 🎨');
      };
    };
    paintTree();
    render();
  }

  // To'lov: Click / Payme (avtomatik, admin kutilmaydi) va/yoki karta (chek rasmi → admin tasdiqlaydi)
  // ------------------------------------------------------------------ sovg'a qutilari
  // Do'st archa tagiga o'ralgan quti qo'yadi: rangi narxiga qarab, ichidagi sovg'a 1-yanvarda ochiladi
  const BOXV = '?v=2';
  const boxImg = (t, part) => `${IMG}box/${part || 'box'}-${t}.webp${BOXV}`;
  const giftImg = (id) => `${IMG}box/g${id}.webp${BOXV}`;
  // archa etagidagi joylar: chap%, past%, eni% — qimmat qutilar oldinroqda
  const BOX_SLOTS = [[33, 1.2, 17], [52, 1.8, 15.5], [17, 3.6, 14], [67, 4, 13.5], [43, -1.2, 14.5], [7, 6.5, 12], [79, 6.8, 11.5]];
  const TIER_N = (t) => Number(String(t).slice(1)) || 1;
  const boxCat = () => (S.catalog && S.catalog.boxes) || null;
  const giftOf = (id) => ((boxCat() || { gifts: [] }).gifts.find((g) => g.id === id) || { title: "Sovg'a" });
  const tierOf = (t) => ((boxCat() || { tiers: [] }).tiers.find((x) => x.id === t) || { uzs: 0, look: '' });
  function boxChip(t, opened) {
    const list = t.boxes || [];
    if (!list.length) return '';
    const ready = list.filter((b) => b.canOpen && !b.opened).length;
    const top = sortedBoxes(t)[0];
    return `<button class="box-chip${ready ? ' ready' : ''}" data-boxchip><img src="${boxImg(top.tier)}" alt="">
      <span><b>${ready ? `${ready} ta qutini ochish` : `${list.length} ta sovg'a qutisi`}</b><small>${ready ? 'Ichida nima bor — hozir bilasiz!' : opened ? "Sovg'alarim javoni" : "1-yanvar 00:00 da ochasiz"}</small></span>${icon('chev')}</button>`;
  }
  function sortedBoxes(view) {
    return (view.boxes || []).slice().sort((a, b) => TIER_N(b.tier) - TIER_N(a.tier) || a.id - b.id);
  }
  function boxesHtml(view) {
    const list = sortedBoxes(view);
    if (!list.length) return '';
    const shown = list.slice(0, BOX_SLOTS.length);
    const more = list.length - shown.length;
    return `<div class="gboxes">${shown.map((b, i) => {
      const [l, bt, w] = BOX_SLOTS[i];
      const tag = b.mine ? 'Sizdan' : view.isMine && b.from && list.length <= 3 ? b.from.split(' ')[0] + 'dan' : '';
      const img = b.opened && b.gift != null ? `<img class="gx" src="${giftImg(b.gift)}" alt="">` : `<img src="${boxImg(b.tier)}" alt="">`;
      return `<button class="gbox t${TIER_N(b.tier)}${b.opened ? ' opened' : ''}${b.mine ? ' mine' : ''}${b.canOpen ? ' ready' : ''}" data-box="${b.id}"
        style="left:${l}%;bottom:${bt}%;width:${w}%;z-index:${20 - i};animation-delay:-${(i * 0.7).toFixed(1)}s">${img}${tag ? `<span class="tag">${esc(tag)}</span>` : ''}</button>`;
    }).join('')}${more > 0 ? `<span class="gbox-more">+${more}</span>` : ''}</div>`;
  }
  function bindBoxes(el, view) {
    el.querySelectorAll('[data-box]').forEach((b) => (b.onclick = (e) => {
      e.stopPropagation();
      haptic();
      const box = (view.boxes || []).find((x) => x.id === Number(b.dataset.box));
      if (!box) return;
      if (!view.isMine) {
        if (box.mine) return toast(`Sizning qutingiz: ${box.title} · 1-yanvarda ochiladi 🎁`);
        return toast(`Sovg'a qutisi — ichida nima borligini faqat ${view.title} 1-yanvarda biladi`);
      }
      if (box.opened) return giftCard(view, box);
      if (box.canOpen) return openBox(view, box);
      toast(`🎁 ${box.from || "Do'stingiz"}dan quti · 1-yanvar 00:00 da ochasiz`);
    }));
  }

  // Do'st tomoni: daraja (quti rangi) → sovg'a → tabrik → to'lov
  function boxSheet(v, tier) {
    const cat = boxCat();
    if (!cat) return toast("To'lov hozircha yoqilmagan");
    let t = tier || 't2', sel = null, note = '';
    const bg = sheet(`<div class="eyebrow">${esc(v.title)}ga sovg'a</div>
      <h2 class="h2" style="margin:4px 0 6px">Archa tagiga quti qo'ying</h2>
      <p class="muted bx-lead">Sovg'a o'ralgan qutida turadi. ${esc(v.title)} uni faqat <b>1-yanvarda</b> ochadi va kimdan ekanini ko'radi.</p>
      <div class="bx-tiers" data-tiers></div>
      <div class="bx-grid" data-grid></div>
      <textarea class="dark-input bx-note" data-note maxlength="200" rows="2" placeholder="Qisqa tabrik (ixtiyoriy) — sovg'a bilan birga ochiladi"></textarea>
      <div class="bx-prev" data-prev></div>
      <div class="err" data-err></div>
      <button class="btn gold" data-buy disabled>Sovg'ani tanlang</button>
      <p class="muted center bx-pts" data-pts></p>`);
    bg.querySelector('.sheet').classList.add('bx-sheet');
    const paint = () => {
      const ti = tierOf(t);
      bg.querySelector('[data-tiers]').innerHTML = cat.tiers.map((x) => `<button class="${x.id === t ? 'on' : ''}" data-t="${x.id}"><img src="${boxImg(x.id)}" alt=""><b>${money(x.uzs)}</b></button>`).join('');
      bg.querySelector('[data-grid]').innerHTML = cat.gifts.filter((g) => g.tier === t).map((g) => g.ok
        ? `<button class="bx-g${sel === g.id ? ' on' : ''}" data-g="${g.id}"><img src="${giftImg(g.id)}" alt="" loading="lazy"><b>${esc(g.title)}</b></button>`
        : `<div class="bx-g soon"><span>🎁</span><b>${esc(g.title)}</b><em>tez kunda</em></div>`).join('');
      bg.querySelector('[data-prev]').innerHTML = `<img src="${boxImg(t)}" alt=""><span><b>${esc(ti.look)}</b>Qutining rangi narxga qarab — qimmatini darhol bilishadi 😉</span>`;
      const g = sel != null ? giftOf(sel) : null;
      const buy = bg.querySelector('[data-buy]');
      buy.disabled = !g;
      buy.textContent = g ? `Qutiga solib yuborish · ${money(ti.uzs)} so'm` : "Sovg'ani tanlang";
      bg.querySelector('[data-pts]').textContent = S.me.contest ? `Konkursda ${v.title}ga +${ti.pts} ochko` : '';
      bg.querySelectorAll('[data-t]').forEach((b) => (b.onclick = () => { if (b.dataset.t === t) return; haptic(); t = b.dataset.t; sel = null; paint(); }));
      bg.querySelectorAll('[data-g]').forEach((b) => (b.onclick = () => { haptic(); sel = Number(b.dataset.g); paint(); }));
    };
    paint();
    bg.querySelector('[data-note]').oninput = (e) => { note = e.target.value; };
    bg.querySelector('[data-buy]').onclick = async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      const r = await api('POST', '/api/box', { owner: v.owner, gift: sel, note });
      btn.disabled = false;
      if (!r.ok) { bg.querySelector('[data-err]').textContent = r.message; notify('error'); return; }
      bg.remove();
      if (r.tree) { S.view = r.tree; notify('success'); friendScreen(); toast("🎁 Quti archa tagiga qo'yildi (admin — tekin)"); return; }
      paySheet({ ...r, box: true });
    };
  }

  // 1-yanvar: quti ochilishi — titraydi → qopqoq uchadi → nur → sovg'a ko'tariladi
  async function openBox(view, box) {
    const ov = h(`<div class="bx-open t${TIER_N(box.tier)}">
      <div class="bx-rays"></div><div class="bx-glow"></div>
      <div class="bx-stage">
        <img class="bx-gift" alt="">
        <img class="bx-body" src="${boxImg(box.tier, 'body')}" alt="">
        <img class="bx-lid" src="${boxImg(box.tier, 'lid')}" alt="">
      </div>
      <div class="bx-hint">Qutini bosing</div>
      <div class="bx-info" hidden></div>
    </div>`);
    document.body.appendChild(ov);
    requestAnimationFrame(() => ov.classList.add('in'));
    const prev = sessionStorage.getItem('archa-preview') === '1' ? '?preview=1' : '';
    const req = api('POST', `/api/box/${box.id}/open${prev}`);
    const stage = ov.querySelector('.bx-stage');
    let step = 0;
    const go = async () => {
      if (step) return;
      step = 1;
      haptic();
      ov.querySelector('.bx-hint').hidden = true;
      stage.classList.add('shake');
      const r = await req;
      if (!r.ok) { ov.remove(); return toast(r.message || 'Xatolik'); }
      Object.assign(box, r.box);
      ov.querySelector('.bx-gift').src = giftImg(r.box.gift);
      await new Promise((ok) => setTimeout(ok, 1100));
      stage.classList.remove('shake');
      notify('success');
      ov.classList.add('pop');
      sparks(ov);
      setTimeout(() => {
        ov.classList.add('done');
        const info = ov.querySelector('.bx-info');
        const next = (view.boxes || []).filter((x) => x.canOpen && !x.opened && x.id !== box.id);
        info.innerHTML = `<div class="eyebrow">${esc(box.from || "Do'stingiz")}dan sovg'a</div>
          <h2 class="bx-title">${esc(r.box.title)}</h2>
          ${r.box.note ? `<p class="bx-msg">«${esc(r.box.note)}»</p>` : ''}
          <div class="bx-btns">${next.length ? `<button class="btn gold" data-next>🎁 Keyingi quti (${next.length})</button>` : ''}
          <button class="btn ${next.length ? 'ghost' : 'gold'}" data-close>${next.length ? 'Yopish' : '🎄 Archaga qaytish'}</button></div>`;
        info.hidden = false;
        info.querySelector('[data-close]').onclick = () => { ov.remove(); myTreeScreen(); };
        const n = info.querySelector('[data-next]');
        if (n) n.onclick = () => { ov.remove(); openBox(view, next[0]); };
      }, 900);
    };
    stage.onclick = go;
    ov.querySelector('.bx-hint').onclick = go;
  }
  function sparks(root) {
    for (let i = 0; i < 26; i++) {
      const s = document.createElement('i');
      s.className = 'bx-spark';
      const a = Math.random() * Math.PI * 2, d = 90 + Math.random() * 160;
      s.style.cssText = `--x:${Math.cos(a) * d}px;--y:${Math.sin(a) * d - 40}px;animation-delay:${(Math.random() * 0.25).toFixed(2)}s`;
      root.appendChild(s);
      setTimeout(() => s.remove(), 1800);
    }
  }
  function giftCard(view, box) {
    const bg = sheet(`<div class="bx-card"><img src="${giftImg(box.gift)}" alt=""></div>
      <div class="center eyebrow">${esc(box.from || "Do'stingiz")}dan sovg'a</div>
      <h2 class="h2 center" style="margin:4px 0 6px">${esc(box.title)}</h2>
      ${box.note ? `<p class="muted center">«${esc(box.note)}»</p>` : ''}
      <button class="btn gold" data-shelf>🎁 Sovg'alarim javoni</button>`);
    bg.querySelector('[data-shelf]').onclick = () => { bg.remove(); shelfSheet(view); };
  }
  // Kolleksiya: ochilgan sovg'alar javoni
  function shelfSheet(view) {
    const cat = boxCat();
    const list = sortedBoxes(view);
    const opened = list.filter((b) => b.opened);
    const total = opened.reduce((a, b) => a + tierOf(b.tier).uzs, 0);
    const all = cat ? cat.gifts.length : 30;
    const pts = list.reduce((a, b) => a + tierOf(b.tier).pts, 0);
    const bg = sheet(`<div class="eyebrow">Kolleksiya</div><h2 class="h2" style="margin:4px 0">Sovg'alarim</h2>
      <p class="muted" style="margin:0">${list.length ? `${list.length} ta quti${opened.length ? ` · ochilgani ${opened.length} ta, jami ${money(total)} so'mlik` : ' · 1-yanvarda ochiladi'}` : "Hali quti yo'q — do'stlaringiz archangiz tagiga quti qo'yishi mumkin"}</p>
      <div class="bx-bar"><i style="width:${Math.min(100, opened.length / all * 100).toFixed(1)}%"></i></div>
      <div class="bx-shelf">${list.map((b) => b.opened
        ? `<div class="sl"><small>${esc((b.from || '').split(' ')[0])}dan</small><img src="${giftImg(b.gift)}" alt=""></div>`
        : `<div class="sl wrap"><small>${esc((b.from || '').split(' ')[0])}dan</small><img src="${boxImg(b.tier)}" alt=""></div>`).join('')}
        ${Array.from({ length: Math.max(0, 6 - list.length) }, () => '<div class="sl lock">🔒</div>').join('')}</div>
      ${pts && S.me.contest ? `<div class="bx-pts-card">🏆<span><b>Konkursda +${pts} ochko</b><small>Qimmat quti — ko'p ochko</small></span></div>` : ''}
      <button class="btn gold" data-ask>🎁 Do'stlarim quti qo'ysin</button>`);
    bg.querySelector('[data-ask]').onclick = () => { bg.remove(); shareTree(S.myTree); };
  }

  function paySheet(r) {
    const c = r.card;
    const links = r.links || {};
    const title = r.title || (c && c.title) || '';
    const amount = r.amount || (c && c.amount) || 0;
    const what = r.tq ? 'tabrik qutingiz havolasi tayyor bo\'ladi' : r.theme ? "bezak archangizga qo'yiladi" : r.pack ? 'paketingiz faollashadi' : r.box ? "quti archa tagiga qo'yiladi" : "o'yinchoq archaga osiladi";
    const online = Object.keys(links).length > 0;
    const brand = { click: ['Click', 'pay-click'], payme: ['Payme', 'pay-payme'] };
    const cb = c && c.brand;
    const CPY = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>';
    const steps = (n) => `<div class="pay-steps2"><span class="${n > 1 ? 'done' : 'on'}"><i>${n > 1 ? '✓' : '1'}</i>O'tkazish</span><em></em><span class="${n > 1 ? 'on' : ''}"><i>2</i>Chek</span></div>`;
    const cardHtml = c ? `${online ? '<div class="pay-or"><span>yoki kartaga o\'tkazma</span></div>' : ''}
      <div data-step="1">${steps(1)}
        <button class="bank ${cb || ''}" data-copycard>
          <span class="bank-chip"><i></i><b></b></span>
          ${cb ? `<img class="bank-logo ${cb}" src="${IMG}card-${cb}.png?v=1" alt="${cb === 'humo' ? 'Humo' : 'Uzcard'}">` : ''}
          <span class="bank-num">${esc(c.number)}<span class="bank-cpy">${CPY}</span></span>
          ${c.holder ? `<span class="bank-hold"><small>Karta egasi</small>${esc(c.holder)}</span>` : ''}
        </button>
        <div class="amt-box"><div><small>O'tkaziladigan summa</small><b>${sum(amount)}</b></div><button class="amt-cpy" data-copyamt>${CPY}Nusxa</button></div>
        <div class="pay-warn"><i>!</i><span>Payme, Click yoki bank ilovasida <b>karta raqamiga</b> o'tkazing, telefon raqamiga emas. Summani aniq yozing.</span></div>
        <button class="btn ${online ? 'ghost' : 'gold'}" style="margin-top:12px" data-sent>✓ O'tkazdim</button>
      </div>
      <div data-step="2" hidden>${steps(2)}
        <div class="bank-mini ${cb || ''}">${cb ? `<img src="${IMG}card-${cb}.png?v=1" alt="">` : '💳'}<span><small>${esc(c.holder || 'Karta')}</small>•••• ${esc(c.number.replace(/\D/g, '').slice(-4))}</span><b>${sum(amount)}</b></div>
        <div class="receipt-hint">
          <div class="receipt-sample"><b>✓ To'lov bajarildi</b><i></i><span>${sum(amount)}</span><i></i><i class="s"></i><i class="s"></i></div>
          <div><b>Faqat to'lov chekini yuklang</b><small>Bank ilovasidagi o'tkazma skrinshoti: summa, sana va karta ko'rinsin. Boshqa rasm yuborilsa, buyurtma bekor qilinadi.</small></div>
        </div>
        <label class="btn gold" style="margin-top:12px" data-pick>📷 Chekni yuklash<input type="file" accept="image/*" hidden data-file></label>
        <button class="link" style="width:100%;margin-top:4px" data-back>← Karta raqamini qayta ko'rish</button>
      </div>` : '';
    const bg = sheet(`<div class="center eyebrow">Buyurtma #${r.order} · ${esc(title)}</div>
      ${c && !online ? '<div style="height:10px"></div>' : `<h2 class="h2 center" style="margin:6px 0 4px">${sum(amount)}</h2>
      <p class="muted center" style="margin:0 0 14px">${online ? `To'lov o'tishi bilan ${what} — avtomatik, kutmasdan.` : `Tekshirilgach, ${what}.`}</p>`}
      ${Object.entries(links).map(([m, url]) => `<button class="btn pay-btn ${brand[m][1]}" data-go="${esc(url)}">${brand[m][0]} orqali to'lash</button>`).join('')}
      <div class="pay-wait muted center" data-wait hidden>⏳ To'lov kutilmoqda… To'lagach, shu yerga qayting.</div>
      ${cardHtml}
      <div class="err" data-err></div>
      <button class="link" style="width:100%;color:var(--muted);font-weight:600" data-cancel>Bekor qilish</button>`);
    bg.onclick = null;   // tasodifan yopilib qolmasin
    let poll = null;
    const stop = () => { if (poll) clearInterval(poll); poll = null; };
    const finish = async (paid) => {
      stop();
      bg.remove();
      if (!r.pack && !r.theme && !r.tq) resetForm();
      if (paid) notify('success');
      if (r.tq && paid) { await load(); return cardReady({ code: r.cardCode, link: r.cardLink }, r.tqBox); }
      await load();   // yangi o'yinchoq / bezak / paket yoki «tekshirilmoqda» belgisi darhol ko'rinadi
      const last = r.tq ? 'Tabrik qutisi havolasi botga keladi' : r.theme ? "Bezak archangizga qo'yiladi" : r.pack ? 'Paketingiz faollashadi' : r.box ? "Quti archa tagiga qo'yiladi" : "O'yinchoq archaga osiladi";
      const done = sheet(`${paid ? `<div class="center" style="font-size:44px">🎉</div>
        <h2 class="h2 center">To'lov o'tdi!</h2>
        <p class="muted center">${r.theme ? "Yangi bezak archangizga qo'yildi." : r.pack ? "Paketingiz faollashdi — o'yinchoqlarni istalgan do'stingiz archasiga to'lovsiz osasiz." : r.box ? "Qutingiz archa tagiga qo'yildi 🎁 U 1-yanvarda ochiladi." : 'Sharingiz archaga osildi 🎄'}</p>`
        : `<div class="center" style="font-size:44px">⏳</div>
        <h2 class="h2 center">To'lov tez orada tasdiqlanadi</h2>
        <div class="pay-steps">
          <div class="done"><i>✓</i><span>Chek yuborildi</span></div>
          <div class="now"><i></i><span>Admin to'lovni tekshiryapti</span></div>
          <div><i>🎄</i><span>${last}</span></div>
        </div>
        <p class="muted center">Odatda bir necha daqiqa, ba'zan biroz ko'proq. Tasdiqlangach botga xabar keladi — ilovani yopib qo'yishingiz mumkin.</p>`}
        <button class="btn gold" data-mine>${S.myTree ? '🎄 Mening archam' : "🎄 O'z archamni yaratish"}</button>
        <button class="link" style="width:100%" data-close>Yopish</button>`);
      done.querySelector('[data-mine]').onclick = () => { done.remove(); goMine(); };
      done.querySelector('[data-close]').onclick = () => done.remove();
    };
    const check = async () => {
      if (!document.body.contains(bg)) return stop();
      const s = await api('GET', `/api/order/${r.order}`);
      if (s.ok && s.status === 'paid' && poll) finish(true);
    };
    bg.querySelectorAll('[data-go]').forEach((b) => (b.onclick = () => {
      haptic();
      openLink(b.dataset.go);
      bg.querySelector('[data-wait]').hidden = false;
      if (!poll) poll = setInterval(check, 3000);
    }));
    document.addEventListener('visibilitychange', () => { if (!document.hidden && poll) check(); });
    if (c) {
      bg.querySelector('[data-copycard]').onclick = () => copyText(c.number.replace(/\s+/g, ''), 'Karta raqami nusxalandi ✅');
      bg.querySelector('[data-copyamt]').onclick = () => copyText(String(amount), 'Summa nusxalandi ✅');
      const step = (n) => { haptic(); bg.querySelectorAll('[data-step]').forEach((x) => (x.hidden = x.dataset.step !== String(n))); };
      bg.querySelector('[data-sent]').onclick = () => step(2);
      bg.querySelector('[data-back]').onclick = () => step(1);
    }
    bg.querySelector('[data-cancel]').onclick = async () => {
      stop();
      const s = await api('GET', `/api/order/${r.order}`);
      if (s.ok && s.status === 'paid') return finish(true);
      await api('POST', `/api/order/${r.order}/cancel`);
      bg.remove();
    };
    const pick = bg.querySelector('[data-pick]');
    if (!pick) return;
    pick.addEventListener('click', askWriteAccess);
    bg.querySelector('[data-file]').onchange = async (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const err = bg.querySelector('[data-err]');
      err.textContent = '';
      pick.classList.add('busy');
      pick.firstChild.textContent = '⏳ Yuklanmoqda…';
      const fd = new FormData();
      fd.append('file', await shrink(file), 'chek.jpg');
      let res = {};
      try {
        res = await (await fetch(`/api/order/${r.order}/receipt`, { method: 'POST', headers: { Authorization: authHeader() }, body: fd })).json();
      } catch (_) { res = { ok: false, message: 'Tarmoq xatosi. Qayta urinib ko\'ring.' }; }
      pick.classList.remove('busy');
      pick.firstChild.textContent = '📷 Chekni yuklash';
      e.target.value = '';
      if (!res.ok) { err.textContent = res.message; notify('error'); return; }
      finish(false);
    };
  }

  async function buyPack(id) {
    haptic();
    const r = await api('POST', '/api/pack', { pack: id });
    if (!r.ok) return toast(r.message);
    document.querySelectorAll('.sheet-bg').forEach((x) => x.remove());
    paySheet({ ...r, pack: true });
  }

  function packsSheet() {
    const cat = S.catalog;
    const cr = S.me.credits || {};
    const owned = Object.entries(cr).filter(([, n]) => n > 0);
    const titleOf = (k) => (cat.premium.find((p) => p.kind === k) || { title: k }).title;
    const priceOf = (k) => (cat.premium.find((p) => p.kind === k) || { uzs: 0 }).uzs;
    const n = (v) => sum(v).replace(/\s*so'm$/, '');
    // Bitta turdagi paketlar va aralash to'plamlar bitta ro'yxatda
    const rows = [
      ...(cat.bundles || []).map((b) => ({ id: 'b-' + b.id, title: b.title, uzs: b.uzs, full: b.full,
        sub: b.items.every((x) => x.qty === 1) && b.items.length > 3 ? b.qty + ' xil o\'yinchoq, har biridan 1 tadan'
          : b.items.map((x) => x.qty + ' ' + x.title.toLowerCase().replace(/ o'yinchoq(i)?$/, '')).join(', '),
        balls: b.items.slice().sort((x, y) => priceOf(y.kind) - priceOf(x.kind)).map((x) => x.kind) })),
      ...(cat.packs || []).map((p) => ({ id: p.id, title: p.qty + ' ta ' + p.title.toLowerCase(), uzs: p.uzs, full: p.full,
        sub: 'Bitta turdagi paket', balls: [p.kind, p.kind, p.kind] })),
    ];
    if (!rows.length) return toast("Hozircha paket yo'q");
    const pct = (r) => (r.full > r.uzs ? Math.round((1 - r.uzs / r.full) * 100) : 0);
    const best = rows.reduce((m, r) => (pct(r) > pct(m) ? r : m), rows[0]);
    let sel = best.id;
    const balls = (ks) => `<span class="pk-balls">${ks.slice(0, 3).map((k, i) => `<img src="${IMG}ball-${k}.png?v=3" alt="" style="left:${i * 12}px;top:${i % 2 ? 0 : 7}px">`).join('')}</span>`;
    const bg = sheet(`<div class="center eyebrow">O'yinchoq to'plamlari</div>
      <h2 class="h2 center" style="margin:6px 0 4px">Ko'proq do'st, kam to'lov</h2>
      <p class="muted center" style="margin:0 0 16px">Bir marta oling, istalgan do'stingiz archasiga osing: har safar to'lovsiz.</p>
      ${owned.length ? `<div class="premium-note" style="margin:0 0 14px">🎁 Sizda bor: ${owned.map(([k, n]) => `<b>${n} ta ${esc(titleOf(k).toLowerCase())}</b>`).join(', ')}</div>` : ''}
      ${rows.map((r) => `<button class="pk${r.id === sel ? ' on' : ''}" data-pk="${esc(r.id)}">
        ${r === best && pct(r) ? '<span class="pk-badge">Eng foydali</span>' : ''}
        <span class="pk-rad"></span>${balls(r.balls)}
        <span class="pk-t"><b>${esc(r.title)}</b><small>${esc(r.sub)}</small></span>
        <span class="pk-p">${r.full > r.uzs ? `<s>${n(r.full)}</s>` : ''}${n(r.uzs)}<small>so'm</small>${pct(r) ? `<em>−${pct(r)}%</em>` : ''}</span></button>`).join('')}
      <button class="btn gold" style="margin-top:6px" data-buy></button>
      <p class="muted center" style="margin:10px 0 0;font-size:12px">O'yinchoqlar hisobingizda turadi, muddati yo'q</p>
      <button class="link" style="width:100%" data-close>Yopish</button>`);
    const paint = () => {
      bg.querySelectorAll('[data-pk]').forEach((x) => x.classList.toggle('on', x.dataset.pk === sel));
      bg.querySelector('[data-buy]').textContent = "💳 To'lash · " + sum(rows.find((r) => r.id === sel).uzs);
    };
    bg.querySelectorAll('[data-pk]').forEach((x) => (x.onclick = () => { haptic(); sel = x.dataset.pk; paint(); }));
    bg.querySelector('[data-buy]').onclick = () => buyPack(sel);
    bg.querySelector('[data-close]').onclick = () => bg.remove();
    paint();
  }

  // Katta foto → ~1600px JPEG (tezroq yuklanadi)
  function shrink(file) {
    return new Promise((res) => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        const k = Math.min(1, 1600 / Math.max(img.width, img.height));
        const c = document.createElement('canvas');
        c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
        c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        c.toBlob((b) => res(b || file), 'image/jpeg', 0.85);
      };
      img.onerror = () => { URL.revokeObjectURL(url); res(file); };
      img.src = url;
    });
  }

  // ------------------------------------------------------------------ admin
  // ------------------------------------------------------------------ obuna
  function channelsHtml(channels) {
    return `<div class="channels"><p class="muted center" style="margin:0">Davom etish uchun kanalga obuna bo'ling:</p>
      ${channels.map((c) => `<a class="channel glass" data-url="${esc(c.url || '')}">📢 ${esc(c.title)}</a>`).join('')}
      <button class="btn ghost small" data-checksub>✅ Obuna bo'ldim</button></div>`;
  }

  // Obuna bo'lmaguncha butun ilova yopiq: do'st havolasi bilan kelsa — kimning archasi kutayotgani yoziladi
  function gateScreen(sub) {
    const who = sub.tree;
    const el = setMain(`<div class="screen gate">
      <div class="gate-top"><div class="gate-tree">${treeHtml({ ornaments: [], isMine: false }, false)}</div><span class="gate-lock">🔒</span></div>
      <div class="glass gate-card">
        <div class="eyebrow center">Yangi yil · 2027</div>
        <h1 class="h2 center" style="margin:6px 0 8px">${who ? `<b>${esc(who)}</b> archasi sizni kutyapti` : 'Archangiz sizni kutyapti'}</h1>
        <p class="muted center" style="margin:0 0 14px">${who
          ? `Archani ochib, ${esc(who)}ga tilak osish uchun kanalimizga obuna bo'ling — bu bir soniya 🎄`
          : "Archangizni yaratib, do'stlardan tilak yig'ish uchun kanalimizga obuna bo'ling — bu bir soniya 🎄"}</p>
        ${sub.channels.map((c) => `<a class="channel glass" data-url="${esc(c.url || '')}"><span>📢 ${esc(c.title)}</span><small>Obuna bo'lish</small></a>`).join('')}
        <button class="btn gold" data-checksub>✅ Obuna bo'ldim</button>
      </div>
    </div>`);
    bindChannels(el, load);
  }

  function bindChannels(el, onDone) {
    el.querySelectorAll('[data-url]').forEach((a) => (a.onclick = () => a.dataset.url && openLink(a.dataset.url)));
    const btn = el.querySelector('[data-checksub]');
    if (!btn) return;
    btn.onclick = async () => {
      btn.disabled = true;
      const r = await api('POST', '/api/check-sub', btn.dataset.scope ? { scope: btn.dataset.scope } : undefined);
      btn.disabled = false;
      if (r.ok && !r.channels.length) { notify('success'); toast('Rahmat! ✅'); onDone(); }
      else toast("Hali obuna bo'lmadingiz");
    };
  }

  // ------------------------------------------------------------------ qor
  // ------------------------------------------------------------------ musiqa
  let music = null;
  function startMusic(m) {
    const tracks = (m && (m.tracks || (m.url ? [m.url] : []))) || [];
    if (!tracks.length || music) return;
    // Qayerda to'xtagan bo'lsa — shu qo'shiqning shu joyidan davom etadi; tugasa — navbatdagi qo'shiq
    const KEY = 'archa-music';
    let saved = {};
    try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (_) { saved = {}; }
    let current = tracks.includes(saved.t) ? saved.t : tracks[0];
    const save = () => {
      if (!music || !isFinite(music.currentTime)) return;
      try { localStorage.setItem(KEY, JSON.stringify({ t: current, p: Math.floor(music.currentTime) })); } catch (_) {}
    };
    music = new Audio();
    music.preload = 'none';   // qo'shiq faqat ijro boshlanganda yuklanadi — sahifa ochilishini sekinlashtirmaydi
    music.src = current;
    music.loop = tracks.length === 1;
    music.volume = Math.min(1, (m.volume || 40) / 100);
    if (current === saved.t && saved.p > 0) {
      music.addEventListener('loadedmetadata', () => {
        if (isFinite(music.duration) && saved.p < music.duration - 2) music.currentTime = saved.p;
      }, { once: true });
    }
    let lastSave = 0;
    music.addEventListener('timeupdate', () => {
      const now = Date.now();
      if (now - lastSave > 1500) { lastSave = now; save(); }
    });
    music.addEventListener('pause', save);
    window.addEventListener('pagehide', save);
    music.addEventListener('ended', () => {
      if (tracks.length === 1) return;
      current = tracks[(tracks.indexOf(current) + 1) % tracks.length];
      music.src = current;
      save();
      if (localStorage.getItem('archa-muted') !== '1') music.play().catch(() => {});
    });
    let muted = localStorage.getItem('archa-muted') === '1';
    const btn = document.createElement('button');
    btn.className = 'music-btn';
    btn.setAttribute('aria-label', 'Musiqa');
    const paint = () => { btn.classList.toggle('off', muted); btn.innerHTML = muted ? '♪̸' : '♪'; };
    const play = () => { if (!muted && document.visibilityState === 'visible') music.play().catch(() => {}); };
    btn.onclick = (e) => {
      e.stopPropagation();
      muted = !muted;
      localStorage.setItem('archa-muted', muted ? '1' : '0');
      paint();
      if (muted) music.pause(); else play();
    };
    paint();
    document.body.appendChild(btn);
    // Telefonlar ovozni faqat foydalanuvchi ekranga tekkandan keyin yoqishga ruxsat beradi
    const unlock = () => { play(); window.removeEventListener('pointerdown', unlock, true); };
    window.addEventListener('pointerdown', unlock, true);
    document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') play(); else { save(); music.pause(); } });
    play();
  }

  function snow() {
    const c = document.getElementById('snow');
    const ctx = c.getContext('2d');
    let W, H;
    const flakes = Array.from({ length: 55 }, () => ({ x: Math.random(), y: Math.random(), r: Math.random() * 1.8 + 0.6, s: Math.random() * 0.4 + 0.25, d: Math.random() * 6.28 }));
    const size = () => { const dpr = Math.min(2, window.devicePixelRatio || 1); W = c.width = innerWidth * dpr; H = c.height = innerHeight * dpr; };
    size();
    window.addEventListener('resize', size);
    const frame = () => {
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = 'rgba(255,255,255,.75)';
      for (const f of flakes) {
        f.y += f.s / 600; f.d += 0.01;
        if (f.y > 1.02) { f.y = -0.02; f.x = Math.random(); }
        ctx.beginPath();
        ctx.arc((f.x + Math.sin(f.d) * 0.01) * W, f.y * H, f.r * (W / innerWidth), 0, 6.283);
        ctx.fill();
      }
      requestAnimationFrame(frame);
    };
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) frame();
  }

  // ------------------------------------------------------------------ Secret Santa
  // Davra: guruh ochiladi → do'stlar qo'shiladi → taqdir tanlaydi → qorni artib, kimning Santasi ekanini bilasiz →
  // premium o'yinchoq yoki quti archasiga «🎅 Secret Santa» nomi bilan tushadi → 1-yanvarda niqob tushadi.
  // Notanish Santa: sovg'a oldindan qopga solinadi, tarqatish kuni notanish odamga uchadi.
  const SS_WREATH = IMG + 'frames/f01.webp';
  const SS_COLORS = ['#e9c98a', '#9fd3b4', '#f2a7a0', '#b9c6f0', '#f3d9a2', '#c9b0ec', '#a9dce6', '#f0b98a'];
  const ssColor = (id) => SS_COLORS[Math.abs(Number(id) || 0) % SS_COLORS.length];
  const ssInitial = (name) => esc((String(name || '?').trim()[0] || '?').toUpperCase());
  function santaParam() {
    const q = qs.get('s');
    if (q && /^[0-9a-f]{10}$/.test(q)) return q;
    const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    return sp && /^s[0-9a-f]{10}$/.test(sp) ? sp.slice(1) : null;
  }
  let santaCode = santaParam();
  const ssWreath = (inner, cls = '', style = '') => `<div class="ss-wr ${cls}" style="${style}"><div class="in">${inner}</div><img src="${SS_WREATH}" alt=""></div>`;
  const ssFace = (name, id, gold) => `<div class="ss-face${gold ? ' gold' : ''}" style="${gold ? '' : `--c:${ssColor(id)}`}"><b>${ssInitial(name)}</b><span>${esc(name || '')}</span></div>`;
  // Santadan istak: o'yinchoq / quti / «farqi yo'q» + izoh. Belgilanmagan bo'lsa — archadagi «xohlayman» o'yinchog'i
  const ssWishOf = (t) => (t && (t.wish || (t.want ? { type: 'toy', kind: t.want, title: t.wantTitle, note: '' } : null))) || null;
  const ssWishLine = (w) => (!w ? '' : [w.type === 'box' ? `🎁 Sovg'a qutisi: ${esc(w.title)}` : w.type === 'toy' ? `✨ ${esc(w.title)}` : '',
    w.note ? `«${esc(w.note)}»` : ''].filter(Boolean).join(' · '));
  function ssMyWishCard(g) {
    const w = g.myWish;
    return `<button class="ss-wish${w ? ' set' : ''}" data-mywish><span class="ss-wish-ic">⭐</span><span class="mt"><b>Santamdan xohlayman</b>
      <small>${w ? ssWishLine(w) : "Belgilang — Santangiz nima yoqishini bilib oladi"}</small></span>${icon('chev')}</button>`;
  }
  const ssAv = (m, extra = '') => `<span class="ss-av" style="background:${ssColor(m.id)}${extra}">${ssInitial(m.name)}</span>`;

  function ssShell(html, back, onBack) {
    const el = setMain(`<div class="screen tabscreen ss-screen">${html}
      <nav class="tabbar back-bar fixed"><button class="tb" data-ssback><svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg><em>${esc(back)}</em></button></nav></div>`);
    document.body.classList.add('tabs-on');
    el.querySelector('[data-ssback]').onclick = () => { haptic(); onBack(); };
    window.scrollTo(0, 0);
    return el;
  }

  async function santaHub() {
    haptic();
    localStorage.setItem('archa-santa-seen', '1');
    const r = await api('GET', '/api/santa');
    if (!r.ok) return toast(r.message || 'Xatolik');
    const groups = r.groups.map((g) => {
      const sub = r.opened && g.drawn ? 'Niqob tushdi — kim kimning Santasi edi?'
        : !g.drawn ? `${g.n} Santa · ${r.groupDrawDay || r.drawDay} taqdir tanlaydi`
        : g.sent ? `Siz ${esc(g.target || '')}ning Santasisiz · sovg'a qo'yildi ✓` : `Siz ${esc(g.target || '')}ning Santasisiz · sovg'a kutilmoqda`;
      return `<button class="menu-item" data-g="${g.code}"><span class="mi ss-mi">🎄</span><span class="mt"><b>${esc(g.title)}</b><small>${sub}</small></span>${icon('chev')}</button>`;
    }).join('');
    const w = r.world;
    const wsub = w.sentTo ? `Sovg'angiz ${esc(w.sentTo.title)} archasiga uchdi` : w.mine ? `Sovg'angiz qopda · ${r.drawDay} kechasi ochiladi`
      : w.done ? 'Bu yilgi qop ochildi' : w.count >= 10 ? `Butun O'zbekiston · ${w.count} Santa yozildi` : "Butun O'zbekiston bo'ylab sovg'a almashish";
    const el = tabScreen('santa', `<div class="eyebrow center">Yangi yil o'yini</div><h1 class="h1 center">Secret Santa</h1>
      ${ssWreath('<span class="ss-q">?</span>', 'hero')}
      <p class="ss-lead center">Kimga sovg'a berishingizni <b>taqdir tanlaydi</b>. Siz uning Santasisiz — u esa 1-yanvargacha kimligingizni bilmaydi.</p>
      ${r.hasTree ? '' : '<div class="nudge" style="margin:10px 0">🎄 Avval archangizni yarating — Santangizning sovg\'asi unga tushadi.</div>'}
      <div class="menu more-list">
        ${r.opened ? '' : `<button class="menu-item" data-new><span class="mi ss-mi">👨‍👩‍👧</span><span class="mt"><b>Do'stlar bilan</b><small>Davra oching: do'stlar, ofis, sinf</small></span>${icon('chev')}</button>`}
        <button class="menu-item" data-world><span class="mi ss-mi">🌍</span><span class="mt"><b>Notanish bilan</b><small>${wsub}</small></span>${icon('chev')}</button>
      </div>
      ${groups ? `<div class="ss-h">Mening davralarim</div><div class="menu more-list">${groups}</div>` : ''}`);
    window.scrollTo(0, 0);
    const nb = el.querySelector('[data-new]');
    if (nb) nb.onclick = () => (r.hasTree ? santaCreateSheet() : goMine());
    el.querySelector('[data-world]').onclick = () => santaWorld(r);
    el.querySelectorAll('[data-g]').forEach((b) => (b.onclick = () => santaGroup(b.dataset.g)));
  }

  function santaCreateSheet() {
    haptic();
    const bg = sheet(`<div class="eyebrow">Secret Santa</div><h2 class="h2" style="margin:4px 0 6px">Davraga nom bering</h2>
      <p class="muted" style="margin:0 0 12px">Masalan: «Ofis», «Sinfdoshlar», «Oila». Keyin havolani do'stlaringizga yuborasiz.</p>
      <input class="dark-input" data-title maxlength="30" placeholder="Davra nomi">
      <div class="err" data-err></div>
      <button class="btn gold" style="margin-top:12px" data-go>🎅 Davra ochish</button>`);
    const inp = bg.querySelector('[data-title]');
    setTimeout(() => inp.focus(), 250);
    bg.querySelector('[data-go]').onclick = async (e) => {
      const btn = e.currentTarget;
      if (!(await ensureWrite(0, () => btn.click(), SANTA_WHY))) return;
      btn.disabled = true;
      const r = await api('POST', '/api/santa/group', { title: inp.value });
      btn.disabled = false;
      if (!r.ok) { bg.querySelector('[data-err]').textContent = r.message; notify('error'); return; }
      bg.remove();
      notify('success');
      santaGroup(r.code, true);
    };
  }

  async function santaGroup(code, fresh) {
    const r = await api('GET', '/api/santa/g/' + code);
    if (!r.ok) { toast(r.message || 'Davra topilmadi'); return santaHub(); }
    const g = r.group;
    if (!g.joined) return santaInvite(g);
    if (!g.drawn) return santaCircle(g, fresh);
    if (g.target && !g.opened && !localStorage.getItem('archa-ss-scr-' + code)) return santaScratch(g, r.toys);
    return santaPanel(g, r.toys);
  }

  function ssRing(g, center) {
    const n = g.members.length, R = n > 10 ? 132 : 126;
    const shown = g.members.slice(0, 16);
    const avs = shown.map((m, i) => {
      const a = -Math.PI / 2 + i / shown.length * Math.PI * 2;
      return `<span class="ss-av ring" style="background:${ssColor(m.id)};left:calc(50% + ${(Math.cos(a) * R).toFixed(1)}px - 20px);top:calc(50% + ${(Math.sin(a) * R).toFixed(1)}px - 20px)">${ssInitial(m.name)}</span>`;
    }).join('');
    return `<div class="ss-ring">${avs}${ssWreath(center, 'small')}</div>`;
  }

  function santaInvite(g) {
    const el = ssShell(`<div class="eyebrow center">Secret Santa davrasi</div><h1 class="h1 center">${esc(g.title)}</h1>
      ${ssRing(g, `<span class="ss-q sm">${g.members.length}</span>`)}
      <p class="ss-lead center">Sizni <b>${esc(g.members[0] ? g.members[0].name : '')}</b> davraga chaqirdi. Qo'shiling — taqdir sizga kimni tanlashini bilib oling.</p>
      ${g.drawn ? '<div class="nudge">Bu davrada taqdir allaqachon tanlagan — yangi odam qo\'shilmaydi.</div>' : ''}
      <div class="ss-foot">${g.drawn ? '' : '<button class="btn gold" data-join>🎅 Davraga qo\'shilish</button>'}
      <div class="ss-small">${g.members.length} Santa · ${esc(g.groupDrawDay || g.drawDay)} taqdir tanlaydi</div></div>`, S.myTree ? 'Secret Santa' : "O'z archamni yaratish", () => (S.myTree ? santaHub() : goMine()));
    const jb = el.querySelector('[data-join]');
    if (jb) jb.onclick = async () => {
      haptic();
      if (!(await ensureWrite(0, () => jb.click(), SANTA_WHY))) return;
      jb.disabled = true;
      const r = await api('POST', '/api/santa/join', { code: g.code });
      jb.disabled = false;
      if (!r.ok) {
        notify('error');
        toast(r.message);
        if (r.code === 'tree') setTimeout(goMine, 900);
        return;
      }
      notify('success');
      toast("Siz davradasiz! Taqdir tanlaganda bot xabar beradi 🎅");
      santaCircle(r.group);
    };
  }

  function santaCircle(g, fresh) {
    const few = g.members.length < g.min;
    const el = ssShell(`<div class="eyebrow">Secret Santa · davra</div><h1 class="h1">${esc(g.title)}</h1>
      ${ssRing(g, `<span class="ss-q sm">${g.members.length}</span>`)}
      <p class="ss-lead center"><b>${g.members.length} Santa</b> davra qurdi. Taqdir <b>${esc(g.groupDrawDay || g.drawDay)}</b>${g.isOwner ? ' yoki siz «Taqdirni aylantirish»ni bosganingizda' : ''} tanlaydi.</p>
      ${ssMyWishCard(g)}
      <div class="menu more-list ss-list">${g.members.map((m) => `<div class="menu-item">${ssAv(m)}<span class="mt"><b>${esc(m.name)}</b>${m.me ? '<small>Siz</small>' : ''}</span></div>`).join('')}</div>
      <div class="ss-foot">
        <button class="btn ${g.isOwner && !few ? 'ghost' : 'gold'}" data-share>🔗 Do'stlarni davraga chaqirish</button>
        ${g.isOwner ? `<button class="btn ${few ? 'ghost' : 'gold'}" data-draw ${few ? 'disabled' : ''}>🎲 Taqdirni aylantirish</button>` : ''}
        <div class="ss-small">${few ? `Kamida ${g.min} kishi kerak · ` : ''}Hech kimga o'zi tushmaydi · tanlangach davra yopiladi</div>
        <button class="ss-link" data-leave>${g.isOwner ? "Davrani o'chirish" : 'Davradan chiqish'}</button>
      </div>`, 'Secret Santa', santaHub);
    const share = () => shareLink(g.link, `🎅 «${g.title}» Secret Santa davrasiga qo'shiling! Taqdir har kimga bitta odamni tanlaydi — kimning Santasi bo'lishingizni bilib oling 🎁`);
    el.querySelector('[data-share]').onclick = () => { haptic(); share(); };
    if (fresh) setTimeout(share, 500);
    el.querySelector('[data-mywish]').onclick = () => { haptic(); santaWish(g.code); };
    const db = el.querySelector('[data-draw]');
    if (db) db.onclick = () => santaDrawConfirm(g);
    el.querySelector('[data-leave]').onclick = () => {
      const bg = sheet(`<h2 class="h2" style="margin:0 0 8px">${g.isOwner ? "Davrani o'chirasizmi?" : 'Davradan chiqasizmi?'}</h2>
        <p class="muted" style="margin:0 0 14px">${g.isOwner ? "Davra butunlay o'chadi, a'zolar ham chiqib ketadi." : "Keyin havola orqali qayta qo'shilishingiz mumkin."}</p>
        <button class="btn danger" data-yes>${g.isOwner ? "O'chirish" : 'Chiqish'}</button>`);
      bg.querySelector('[data-yes]').onclick = async () => {
        const r = await api('POST', '/api/santa/leave', { code: g.code });
        bg.remove();
        if (!r.ok) return toast(r.message);
        santaHub();
      };
    };
  }

  function santaDrawConfirm(g) {
    haptic('medium');
    const bg = sheet(`<div class="eyebrow center">${esc(g.title)}</div><h2 class="h2 center" style="margin:4px 0 6px">Taqdirni aylantiramizmi?</h2>
      <p class="muted center" style="margin:0 0 14px">${g.members.length} kishiga bittadan odam tanlanadi. Shundan keyin davraga yangi odam qo'shilmaydi.</p>
      <button class="btn gold" data-yes>🎲 Aylantirish</button>`);
    bg.querySelector('[data-yes]').onclick = async (e) => {
      e.currentTarget.disabled = true;
      const r = await api('POST', '/api/santa/draw', { code: g.code });
      bg.remove();
      if (!r.ok) { notify('error'); return toast(r.message); }
      notify('success');
      santaGroup(g.code);
    };
  }

  // Qorni artish: gulchambar ichi qirov bilan qoplangan, barmoq bilan artiladi — ostidan ism chiqadi
  function santaScratch(g, toys) {
    const t = g.target;
    const el = ssShell(`<div class="eyebrow center">${esc(g.title)} · taqdir tanladi</div><h1 class="h1 center">Siz kimning Santasisiz?</h1>
      <div class="ss-scr-wrap">${ssWreath(`${ssFace(t.name, t.id)}<canvas class="ss-frost"></canvas>`, 'big')}<span class="ss-finger">☝️</span></div>
      <p class="ss-lead center">Gulchambar ichidagi <b>qorni barmog'ingiz bilan arting</b> — ism ostida yashiringan.</p>
      <div class="ss-foot"><div class="ss-small">Bu sir faqat sizda. Hech kimga aytmang 🤫</div>
      <button class="ss-link" data-skip>Artmasdan ochish</button></div>`, g.title, santaHub);
    const cv = el.querySelector('.ss-frost'), box = cv.parentElement;
    const size = box.offsetWidth || 150, dpr = Math.min(2, window.devicePixelRatio || 1);
    cv.width = cv.height = Math.round(size * dpr);
    const c = cv.getContext('2d');
    c.scale(dpr, dpr);
    const gr = c.createRadialGradient(size * .35, size * .3, 4, size / 2, size / 2, size * .7);
    gr.addColorStop(0, '#ffffff'); gr.addColorStop(.55, '#e4eef4'); gr.addColorStop(1, '#bcd3e2');
    c.fillStyle = gr; c.fillRect(0, 0, size, size);
    for (let i = 0; i < 160; i++) {   // qor uchqunlari va qirov naqshi
      c.fillStyle = `rgba(255,255,255,${0.4 + Math.random() * 0.6})`;
      c.beginPath(); c.arc(Math.random() * size, Math.random() * size, Math.random() * 1.8 + 0.3, 0, 6.283); c.fill();
    }
    c.strokeStyle = 'rgba(150,180,200,.35)'; c.lineWidth = 1;
    for (let i = 0; i < 7; i++) {
      const a = i / 7 * 6.283; c.beginPath(); c.moveTo(size / 2, size / 2); c.lineTo(size / 2 + Math.cos(a) * size * .45, size / 2 + Math.sin(a) * size * .45); c.stroke();
    }
    c.globalCompositeOperation = 'destination-out';
    let done = false, moves = 0;
    const finish = () => {
      if (done) return;
      done = true;
      localStorage.setItem('archa-ss-scr-' + g.code, '1');
      cv.classList.add('gone');
      el.querySelector('.ss-finger').remove();
      notify('success');
      setTimeout(() => santaRevealSheet(g, toys), 650);
    };
    const cleared = () => {
      const d = c.getImageData(0, 0, cv.width, cv.height).data;
      let n = 0, all = 0;
      for (let i = 3; i < d.length; i += 64) { all++; if (d[i] < 40) n++; }
      return n / all;
    };
    const rub = (e) => {
      if (done) return;
      e.preventDefault();
      const rc = cv.getBoundingClientRect();
      const p = e.touches ? e.touches[0] : e;
      const x = (p.clientX - rc.left) * size / rc.width, y = (p.clientY - rc.top) * size / rc.height;
      c.beginPath(); c.arc(x, y, size * 0.11, 0, 6.283); c.fill();
      el.querySelector('.ss-finger') && (el.querySelector('.ss-finger').style.opacity = '0');
      if (++moves % 6 === 0) { haptic(); if (cleared() > 0.55) finish(); }
    };
    let down = false;
    cv.addEventListener('pointerdown', (e) => { down = true; cv.setPointerCapture && cv.setPointerCapture(e.pointerId); rub(e); });
    cv.addEventListener('pointermove', (e) => { if (down) rub(e); });
    cv.addEventListener('pointerup', () => { down = false; });
    cv.addEventListener('touchmove', (e) => e.preventDefault(), { passive: false });
    el.querySelector('[data-skip]').onclick = finish;
  }

  function santaRevealSheet(g, toys) {
    const t = g.target;
    const bg = sheet(`${ssWreath(ssFace(t.name, t.id), 'mid')}
      <h2 class="h2 center" style="margin:6px 0 4px">Siz ${esc(t.name)}ning Santasisiz!</h2>
      <p class="muted center" style="margin:0 0 14px">${ssWishOf(t) ? `⭐ Xohlagani: <b style="color:var(--gold)">${ssWishLine(ssWishOf(t))}</b><br>` : ''}${esc(t.name)} buni bilmaydi 🤫</p>
      <button class="btn gold" data-gift>🎁 Sovg'a tanlash</button><div style="height:10px"></div>
      <button class="btn ghost" data-ok>Davraga qaytish</button>`);
    bg.querySelector('[data-gift]').onclick = () => { bg.remove(); santaGift(g, toys); };
    bg.querySelector('[data-ok]').onclick = () => { bg.remove(); santaPanel(g, toys); };
    bg.addEventListener('click', (e) => { if (e.target === bg) santaPanel(g, toys); });
  }

  function santaPanel(g, toys) {
    const t = g.target, me = g.me, opened = g.opened;
    const sentLine = g.sent ? (g.sent.bot ? "⏰ Ulgurmadingiz — bot o'rningizga tilak osdi" : `🎁 ${esc(g.sent.title)} — qo'yildi ✓`) : '';
    let top = '';
    if (opened && me && me.santa) {
      top = `${ssWreath(ssFace(me.santa.name, me.santa.id, true), 'mid')}
        <div class="eyebrow center" style="margin-top:6px">1-yanvar · niqob tushdi</div>
        <h2 class="h2 center" style="margin:4px 0 6px">Santangiz — ${esc(me.santa.name)}!</h2>
        ${me.santa.gift ? `<div class="ss-gift"><span class="ss-gift-ic">🎁</span><div><b>${esc(me.santa.gift)}</b><span>Archangizda ochib ko'ring</span></div></div>` : ''}
        ${me.found ? '<p class="ss-small" style="margin-top:8px">🕵️ Siz uni topgan edingiz — «Sherlok» nishoni sizniki!</p>' : ''}`;
    } else if (t) {
      top = `<div class="ss-target">${ssWreath(ssFace(t.name, t.id), 'tiny')}<div><small>Siz Santasiz:</small><b>${esc(t.name)}</b>
        <span>${ssWishOf(t) ? `⭐ ${ssWishLine(ssWishOf(t))}` : "Istak belgilamagan — archasiga qarab toping yoki xat yozib so'rang"}</span></div></div>
        ${sentLine ? `<div class="ss-sent">${sentLine}</div>` : ''}`;
    }
    const sentN = g.members.filter((m) => m.sent).length;
    const statusList = `<div class="ss-h">${opened ? 'Davra' : `Sovg'alar: ${sentN} / ${g.members.length}`}</div>
      ${opened ? '' : `<div class="ss-prog"><i style="width:${Math.round(sentN / Math.max(1, g.members.length) * 100)}%"></i></div>`}
      <div class="menu more-list ss-list">${g.members.map((m) => `<div class="menu-item">${ssAv(m)}<span class="mt"><b>${esc(m.name)}</b>${m.me ? '<small>Siz</small>' : ''}</span>
        ${opened ? '' : `<span class="ss-st${m.sent ? ' ok' : ''}">${m.sent ? "Qo'ydi ✓" : 'Kutilmoqda'}</span>`}</div>`).join('')}</div>
      ${opened ? '' : '<div class="ss-gift" style="margin-top:10px"><span class="ss-gift-ic">🤖</span><div><b>Hech kim sovg\'asiz qolmaydi</b><span>Santa muddatgacha ulgurmasa, bot o\'sha odamga tilak o\'yinchog\'ini osib qo\'yadi</span></div></div>'}`;
    const pairs = opened && g.pairs ? `<div class="ss-h">Kim kimning Santasi edi</div><div class="menu more-list ss-list">${g.pairs.map((p) =>
      `<div class="menu-item"><span class="mt"><b>🎅 ${esc(p.santa)} → ${esc(p.target)}</b></span></div>`).join('')}</div>` : '';
    const actions = opened ? '' : `
      ${t && !g.sent ? '<button class="btn gold" data-gift>🎁 Sovg\'a tanlash</button>' : ''}
      ${t ? `<button class="btn ghost" data-mailout>✉️ ${esc(t.name)}ga anonim xat${g.mailOut && g.mailOut.length ? ` · ${g.mailOut.length}` : ''}</button>` : ''}
      <div class="ss-h" style="margin-top:4px">Sizning Santangiz</div>${ssMyWishCard(g)}
      ${me ? `<div class="ss-me">
        <p class="ss-small" style="text-align:left;margin:2px 2px 8px">${me.got ? '🎅 Santangiz sovg\'asini qo\'ydi — 1-yanvarda ochasiz!' : 'Santangiz hali sovg\'a tanlayapti…'}</p>
        <div class="ss-row2"><button class="btn ghost" data-guess>🕵️ Santangiz kim?${me.found ? ' ✓' : ` · ${me.left}`}</button>
        <button class="btn ghost" data-mailin>✉️ Santaga xat</button></div></div>` : ''}`;
    const el = ssShell(`<div class="eyebrow">Secret Santa · davra</div><h1 class="h1">${esc(g.title)}</h1>
      ${top}<div class="ss-actions">${actions}</div>${pairs}${statusList}`, 'Secret Santa', santaHub);
    const on = (sel, fn) => { const b = el.querySelector(sel); if (b) b.onclick = () => { haptic(); fn(); }; };
    on('[data-gift]', () => santaGift(g, toys));
    on('[data-mailout]', () => santaMail(g, 'target'));
    on('[data-mailin]', () => santaMail(g, 'santa'));
    on('[data-guess]', () => santaGuess(g, toys));
    on('[data-mywish]', () => santaWish(g.code));
  }

  // Sovg'a tanlash: premium o'yinchoq (tilak bilan) yoki sovg'a qutisi. world=true — Notanish Santa qopi
  function santaGift(g, toys, world) {
    const cat = boxCat();
    const name = world ? 'notanish do\'stingiz' : g.target.name;
    const wish = world ? null : ssWishOf(g.target);
    const cat0 = boxCat();
    const wishBox = wish && wish.type === 'box' && cat0 && cat0.gifts.find((x) => x.id === wish.gift && x.ok);
    let mode = wishBox ? 'box' : 'toy', kind = (wish && wish.type === 'toy' && toys.some((x) => x.kind === wish.kind)) ? wish.kind : (toys[0] || {}).kind;
    let tier = wishBox ? wishBox.tier : 't1', gift = wishBox ? wishBox.id : null, text = '', note = '';
    const back = () => (world ? santaHub() : santaGroup(g.code));
    const el = ssShell(`<div class="eyebrow">🎅 Secret Santa · ${world ? 'Santa qopi' : esc(name) + 'ga'}</div><h1 class="h1">Sovg'a tanlang</h1>
      <p class="ss-lead">${world ? `Sovg'angiz qopga solinadi va <b>${esc(g.drawDay)}</b> kechasi notanish odamning archasiga <b>«🎅 Secret Santa»</b> nomi bilan uchadi.`
        : `Sovg'angiz ${esc(name)}ning archasiga <b>«🎅 Secret Santa»</b> nomi bilan tushadi. Kimligingiz 1-yanvarda ochiladi.`}</p>
      <div class="ss-seg"><button data-mode="toy">✨ Premium o'yinchoq</button>${cat ? '<button data-mode="box">🎁 Sovg\'a qutisi</button>' : ''}</div>
      <div data-body></div><div class="err" data-err></div>
      <div class="ss-foot"><button class="btn gold" data-buy></button><div class="ss-small" data-hint></div></div>`, world ? 'Secret Santa' : g.title, back);
    const body = el.querySelector('[data-body]'), buy = el.querySelector('[data-buy]'), hint = el.querySelector('[data-hint]');
    const credit = () => (S.me.credits || {})[kind] || 0;
    const paint = () => {
      el.querySelectorAll('[data-mode]').forEach((b) => b.classList.toggle('on', b.dataset.mode === mode));
      if (mode === 'toy') {
        body.innerHTML = `<div class="toy-grid ss-toys">${toys.map((p) => `<button class="toy${p.kind === kind ? ' sel' : ''}${wish && wish.type === 'toy' && wish.kind === p.kind ? ' ss-wanted' : ''}" data-k="${p.kind}">
          <span class="ti"><img src="${IMG}ball-${p.kind}.png?v=3" alt=""></span><b>${esc(p.title)}</b>
          <em${(S.me.credits || {})[p.kind] ? ' class="own"' : ''}>${(S.me.credits || {})[p.kind] ? 'Paketda bor' : money(p.uzs) + " so'm"}</em></button>`).join('')}</div>
          <textarea class="dark-input" data-text rows="3" maxlength="700" placeholder="${world ? 'Notanish do\'stingizga tilak — 1-yanvarda o\'qiydi' : esc(name) + 'ga tilak — 1-yanvarda ochiladi'}">${esc(text)}</textarea>
          ${wish ? `<p class="ss-small" style="margin-top:8px">⭐ ${esc(name)} xohlagani: <b>${ssWishLine(wish)}</b></p>` : ''}`;
        const p = toys.find((x) => x.kind === kind) || { uzs: 0 };
        buy.textContent = credit() && !world ? `Paketdan osish · qolgan ${credit()} ta` : `${world ? 'Qopga solish' : 'Osib qo\'yish'} · ${money(p.uzs)} so'm`;
        hint.textContent = '';
        body.querySelectorAll('[data-k]').forEach((b) => (b.onclick = () => { haptic(); kind = b.dataset.k; paint(); }));
        body.querySelector('[data-text]').oninput = (e) => { text = e.target.value; };
      } else {
        const ti = cat.tiers.find((x) => x.id === tier) || cat.tiers[0];
        body.innerHTML = `<div class="bx-tiers">${cat.tiers.map((x) => `<button class="${x.id === tier ? 'on' : ''}" data-t="${x.id}"><img src="${boxImg(x.id)}" alt=""><b>${money(x.uzs)}</b></button>`).join('')}</div>
          <div class="bx-grid">${cat.gifts.filter((x) => x.tier === tier).map((x) => x.ok
            ? `<button class="bx-g${gift === x.id ? ' on' : ''}${wishBox && wishBox.id === x.id ? ' ss-wanted' : ''}" data-gg="${x.id}"><img src="${giftImg(x.id)}" alt="" loading="lazy"><b>${esc(x.title)}</b></button>`
            : `<div class="bx-g soon"><span>🎁</span><b>${esc(x.title)}</b><em>tez kunda</em></div>`).join('')}</div>
          <textarea class="dark-input bx-note" data-note maxlength="200" rows="2" placeholder="Qisqa tabrik (ixtiyoriy) — sovg'a bilan birga ochiladi">${esc(note)}</textarea>`;
        buy.textContent = gift == null ? "Sovg'ani tanlang" : `${world ? 'Qopga solish' : 'Qutini qo\'yish'} · ${money(ti.uzs)} so'm`;
        hint.textContent = ti.look || '';
        body.querySelectorAll('[data-t]').forEach((b) => (b.onclick = () => { haptic(); tier = b.dataset.t; gift = null; paint(); }));
        body.querySelectorAll('[data-gg]').forEach((b) => (b.onclick = () => { haptic(); gift = Number(b.dataset.gg); paint(); }));
        body.querySelector('[data-note]').oninput = (e) => { note = e.target.value; };
      }
      buy.disabled = mode === 'box' && gift == null;
    };
    el.querySelectorAll('[data-mode]').forEach((b) => (b.onclick = () => { if (b.dataset.mode === mode) return; haptic(); mode = b.dataset.mode; paint(); }));
    paint();
    buy.onclick = async () => {
      const err = el.querySelector('[data-err]');
      err.textContent = '';
      const payload = mode === 'toy' ? { type: 'toy', kind, text } : { type: 'box', gift, note };
      if (!world) { payload.code = g.code; if (mode === 'toy' && credit()) payload.pay = 'credit'; }
      if (world && !(await ensureWrite(0, () => buy.click(), SANTA_WHY))) return;
      buy.disabled = true;
      const r = await api('POST', world ? '/api/santa/world' : '/api/santa/gift', payload);
      buy.disabled = false;
      if (!r.ok) { err.textContent = r.message; notify('error'); return; }
      notify('success');
      if (r.credits) S.me.credits = r.credits;
      if (r.done) { toast(world ? "Sovg'angiz qopda 🛷" : `🎁 Sovg'a ${name}ning archasida!`); return back(); }
      paySheet({ ...r, box: mode === 'box' });
    };
  }

  // «Santamdan xohlayman»: o'yinchoq, sovg'a qutisi yoki «farqi yo'q» + izoh (rangi, o'lchami, sevimli narsasi)
  async function santaWish(code) {
    const r = await api('GET', '/api/santa/g/' + code);
    if (!r.ok) return toast(r.message || 'Xatolik');
    const g = r.group, toys = r.toys, cat = boxCat(), w = g.myWish || {};
    let mode = w.type === 'box' && cat ? 'box' : w.type === 'toy' ? 'toy' : 'any';
    let kind = w.type === 'toy' ? w.kind : null, gift = w.type === 'box' ? w.gift : null;
    let tier = (cat && gift != null && (cat.gifts.find((x) => x.id === gift) || {}).tier) || 't1';
    let note = w.note || '';
    const el = ssShell(`<div class="eyebrow">⭐ ${esc(g.title)}</div><h1 class="h1">Santamdan xohlayman</h1>
      <p class="ss-lead">Santangiz buni ko'radi, lekin siz uning kimligini bilmaysiz. ${g.drawn ? "O'zgartirsangiz, bot unga xabar beradi." : 'Taqdir tanlagach, Santangiz birinchi bo\'lib shuni ko\'radi.'}</p>
      <div class="ss-seg"><button data-mode="toy">✨ O'yinchoq</button>${cat ? '<button data-mode="box">🎁 Quti</button>' : ''}<button data-mode="any">🤷 Farqi yo'q</button></div>
      <div data-body></div>
      <input class="dark-input" data-note maxlength="120" placeholder="Izoh: sevimli rangim, nima yoqadi… (ixtiyoriy)" value="${esc(note)}" style="margin-top:12px;width:100%">
      <div class="err" data-err></div>
      <div class="ss-foot"><button class="btn gold" data-save>⭐ Saqlash</button>${g.myWish ? '<button class="ss-link" data-clear>Istakni olib tashlash</button>' : ''}</div>`, g.title, () => santaGroup(code));
    const body = el.querySelector('[data-body]');
    const paint = () => {
      el.querySelectorAll('[data-mode]').forEach((b) => b.classList.toggle('on', b.dataset.mode === mode));
      if (mode === 'toy') {
        body.innerHTML = `<div class="toy-grid ss-toys">${toys.map((p) => `<button class="toy${p.kind === kind ? ' sel' : ''}" data-k="${p.kind}">
          <span class="ti"><img src="${IMG}ball-${p.kind}.png?v=3" alt=""></span><b>${esc(p.title)}</b><em>${money(p.uzs)} so'm</em></button>`).join('')}</div>`;
        body.querySelectorAll('[data-k]').forEach((b) => (b.onclick = () => { haptic(); kind = b.dataset.k; paint(); }));
      } else if (mode === 'box') {
        body.innerHTML = `<div class="bx-tiers">${cat.tiers.map((x) => `<button class="${x.id === tier ? 'on' : ''}" data-t="${x.id}"><img src="${boxImg(x.id)}" alt=""><b>${money(x.uzs)}</b></button>`).join('')}</div>
          <div class="bx-grid">${cat.gifts.filter((x) => x.tier === tier && x.ok).map((x) => `<button class="bx-g${gift === x.id ? ' on' : ''}" data-gg="${x.id}"><img src="${giftImg(x.id)}" alt="" loading="lazy"><b>${esc(x.title)}</b></button>`).join('')}</div>`;
        body.querySelectorAll('[data-t]').forEach((b) => (b.onclick = () => { haptic(); tier = b.dataset.t; paint(); }));
        body.querySelectorAll('[data-gg]').forEach((b) => (b.onclick = () => { haptic(); gift = Number(b.dataset.gg); paint(); }));
      } else {
        body.innerHTML = `<div class="ss-gift"><span class="ss-gift-ic">🎄</span><div><b>Santam o'zi tanlasin</b><span>Pastda izoh qoldiring: nima yoqishini yozing — Santangiz shunga qarab tanlaydi</span></div></div>`;
      }
    };
    el.querySelectorAll('[data-mode]').forEach((b) => (b.onclick = () => { haptic(); mode = b.dataset.mode; paint(); }));
    paint();
    const send = async (payload) => {
      const err = el.querySelector('[data-err]');
      err.textContent = '';
      const res = await api('POST', '/api/santa/wish', { code, ...payload });
      if (!res.ok) { err.textContent = res.message; notify('error'); return; }
      notify('success');
      toast(payload.type || payload.note ? '⭐ Istagingiz saqlandi — Santangiz ko\'radi' : 'Istak olib tashlandi');
      santaGroup(code);
    };
    el.querySelector('[data-save]').onclick = () => {
      note = el.querySelector('[data-note]').value.trim();
      if (mode === 'toy' && !kind) return (el.querySelector('[data-err]').textContent = "O'yinchoqni tanlang");
      if (mode === 'box' && gift == null) return (el.querySelector('[data-err]').textContent = "Sovg'ani tanlang");
      if (mode === 'any' && !note) return (el.querySelector('[data-err]').textContent = 'Izohda nima yoqishini yozing');
      send(mode === 'toy' ? { type: 'toy', kind, note } : mode === 'box' ? { type: 'box', gift, note } : { type: 'any', note });
    };
    const cl = el.querySelector('[data-clear]');
    if (cl) cl.onclick = () => send({ type: 'none', note: '' });
  }

  // Santa pochtasi: bot xatni yetkazadi; target Santani faqat «🎅 Santa» deb ko'radi
  function santaMail(g, to) {
    const outgoing = to === 'target';
    const list = (outgoing ? g.mailOut : g.mailIn) || [];
    const other = outgoing ? g.target.name : '🎅 Santangiz';
    const el = ssShell(`<div class="eyebrow">Santa pochtasi</div><h1 class="h1">${outgoing ? `🎅 → ${esc(g.target.name)}` : `${esc(S.me.name || 'Siz')} → 🎅`}</h1>
      <p class="ss-lead">${outgoing ? `Bot xatni yetkazadi — ${esc(g.target.name)} sizni ko'rmaydi, faqat <b>🎅 Santa</b> deb biladi.` : 'Santangizga yozing: u kimligini aytmaydi, lekin nima yoqishini bilib oladi 😉'}</p>
      <div class="ss-chat">${list.length ? list.map((m) => `<div class="ss-bub ${m.mine ? 'me' : 'sa'}"><small>${m.mine ? 'Siz' : esc(other)}</small>${esc(m.text)}</div>`).join('')
        : `<div class="ss-small" style="margin:20px 0">${outgoing ? 'Masalan: «Qaysi rangni yaxshi ko\'rasiz?»' : 'Masalan: «Menga nima sovg\'a qilasan?» 😄'}</div>`}</div>
      <div class="ss-foot"><textarea class="dark-input" data-text rows="2" maxlength="300" placeholder="${outgoing ? esc(g.target.name) + 'ga yozing…' : 'Santaga yozing…'}"></textarea>
      <button class="btn gold" data-send>Yuborish</button></div>`, g.title, () => santaGroup(g.code));
    const ta = el.querySelector('[data-text]');
    el.querySelector('[data-send]').onclick = async (e) => {
      const btn = e.currentTarget;
      if (!ta.value.trim()) return;
      btn.disabled = true;
      const r = await api('POST', '/api/santa/mail', { code: g.code, to, text: ta.value });
      btn.disabled = false;
      if (!r.ok) { notify('error'); return toast(r.message); }
      notify('success');
      santaMail(r.group, to);
    };
  }

  function santaGuess(g, toys) {
    const me = g.me;
    const pool = g.members.filter((m) => !m.me);
    const bg = sheet(`<div class="eyebrow center">Archangizda 🎅 Secret Santa sovg'asi</div><h2 class="h2 center" style="margin:4px 0 4px">Santangiz kim?</h2>
      <p class="muted center" style="margin:0">${me.found ? 'Siz uni topdingiz! 1-yanvarda «Sherlok» 🕵️ nishoni bilan ochiladi.' : `${me.left} ta urinish. Topsangiz — 1-yanvarda <b style="color:var(--gold)">«Sherlok»</b> nishoni 🕵️`}</p>
      <div class="ss-guess">${pool.map((m) => `<button data-who="${m.id}" class="${me.wrong.includes(m.id) ? 'x' : ''}" ${me.found || !me.left || me.wrong.includes(m.id) ? 'disabled' : ''}>${ssAv(m)}<span>${esc(m.name)}</span></button>`).join('')}</div>
      <div class="ss-tries">${Array.from({ length: 3 }, (_, i) => (me.found && i === me.tries - 1 ? '✅' : i < me.wrong.length ? '❌' : '🎄')).join(' ')}</div>`);
    bg.querySelectorAll('[data-who]').forEach((b) => (b.onclick = async () => {
      haptic();
      const r = await api('POST', '/api/santa/guess', { code: g.code, who: Number(b.dataset.who) });
      if (!r.ok) return toast(r.message);
      bg.remove();
      if (r.right) { notify('success'); toast('🕵️ Topdingiz! 1-yanvargacha sir saqlang 😉'); }
      else { notify('error'); toast(r.group.me.left ? `Yo'q, u emas! Yana ${r.group.me.left} ta urinish` : 'Urinishlar tugadi — 1-yanvarni kuting 🎅'); }
      santaPanel(r.group, toys);
    }));
  }

  // Notanish Santa: qop
  function santaWorld(hub) {
    haptic();
    const w = hub.world;
    if (!w.mine && !w.done && !hub.opened) {
      const el0 = ssShell(`<div class="eyebrow center">Butun O'zbekiston bo'ylab</div><h1 class="h1 center">Notanish Santa</h1>
        <div class="ss-sack"><img src="${IMG}box/box-shar.webp${BOXV}" alt=""><img class="b" src="${IMG}box/box-quti.webp${BOXV}" alt=""><img src="${IMG}box/box-konvert.webp${BOXV}" alt=""></div>
        <p class="ss-lead center">Sovg'angizni Santa qopiga solasiz. <b>${esc(hub.drawDay)}</b> kechasi qop ochiladi: sovg'angiz notanish odamga uchadi, sizga esa boshqa Santaning sovg'asi keladi.</p>
        <div class="ss-count">${w.count >= 10 ? `<div><b>${w.count}</b><span>Santa</span></div>` : ""}<div><b data-dd>–</b><span>kun</span></div><div><b data-hh>–</b><span>soat</span></div></div>
        <div class="ss-rules"><div>Qopga sovg'a solgan har kim albatta sovg'a oladi</div><div>O'yinchoq ham, quti ham bo'ladi — narxi yaqinlar almashadi</div><div>Kimga ketganini ko'rasiz, kimdan kelgani 1-yanvarda ochiladi</div></div>
        <div class="ss-foot"><button class="btn gold" data-join>🎅 Qopga sovg'a solish</button></div>`, 'Secret Santa', santaHub);
      const ms = Math.max(0, new Date(hub.drawAt).getTime() - Date.now() - clockSkew);
      el0.querySelector('[data-dd]').textContent = Math.floor(ms / 86400000);
      el0.querySelector('[data-hh]').textContent = Math.floor(ms / 3600000) % 24;
      el0.querySelector('[data-join]').onclick = () => { haptic(); if (hub.hasTree) santaGift(hub, hub.toys, true); else goMine(); };
      return;
    }
    const mineImg = w.mine && w.mine.type === 'box' ? boxImg('t2') : w.mine ? `${IMG}ball-${w.mine.kind}.png?v=3` : '';
    const el = ssShell(`<div class="eyebrow">${w.done ? 'Qop ochildi' : 'Santa qopi'}</div><h1 class="h1">${w.sentTo ? "Sovg'angiz yo'lga chiqdi" : w.mine ? "Sovg'angiz qopda 🛷" : 'Notanish Santa'}</h1>
      ${w.mine ? `<div class="ss-h">Siz yubordingiz</div><div class="ss-gift"><img src="${mineImg}" alt=""><div><b>${w.sentTo ? esc(w.sentTo.title) : esc(w.mine.title)}</b>
        <span>${w.sentTo ? 'Sovg\'angiz uning archasida turibdi' : `${esc(hub.drawDay)} kechasi notanish odamga uchadi`}</span></div></div>` : ''}
      ${w.got ? `<div class="ss-h">Sizga keldi</div><div class="ss-gift"><span class="ss-gift-ic">🎁</span><div><b>${w.gotFrom ? '🎅 ' + esc(w.gotFrom) : '🎅 Secret Santa'}</b>
        <span>${w.gotFrom ? 'Sizning notanish Santangiz' : 'Archangizda · 1-yanvarda ochasiz'}</span></div></div>` : ''}
      ${!w.mine && !w.got ? '<p class="ss-lead">Bu yilgi qop ochilib bo\'ldi. Keyingi yil albatta qatnashing! 🎄</p>' : ''}
      <div class="ss-foot">${w.sentTo ? '<button class="btn ghost" data-tree>🎄 Archasini ko\'rish</button>' : ''}<button class="btn gold" data-mine>Archamga qaytish</button></div>`, 'Secret Santa', santaHub);
    const tb = el.querySelector('[data-tree]');
    if (tb) tb.onclick = () => openTree(w.sentTo.id);
    el.querySelector('[data-mine]').onclick = goMine;
  }

  // ------------------------------------------------------------------ start
  async function boot() {
    if (tg) {
      tg.ready();
      tg.expand();
      try { tg.setHeaderColor(BASE_COLOR); tg.setBackgroundColor(BASE_COLOR); } catch (_) {}
    }
    snow();
    startMotion();
    try {
      themeMeta = await (await fetch(`${TH}themes.json?v=${THEME_V}`)).json();
    } catch (_) { themeMeta = { trees: {} }; }
    load();
  }
  boot();
})();
