/* Mening Yangi yil archam — Mini App */
(() => {
  'use strict';
  const tg = window.Telegram && window.Telegram.WebApp;
  const qs = new URLSearchParams(location.search);
  const $app = document.getElementById('app');
  const IMG = '/static/img/';
  const TREE_RATIO = 1240 / 1080;
  const TUFT_W = [133, 135, 91, 105];   // tuft-N.png kengligi (px)

  let S = null;          // /api/state javobi
  let slots = [];        // archadagi joylar
  let target = null;     // kimning archasi ochilgan (t=...)
  let timer = null;
  let justHung = null;   // yangi osilgan tilak (animatsiya uchun)

  // ------------------------------------------------------------------ yordamchilar
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const h = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
  const haptic = (kind = 'light') => { try { tg.HapticFeedback.impactOccurred(kind); } catch (_) {} };
  const notify = (kind) => { try { tg.HapticFeedback.notificationOccurred(kind); } catch (_) {} };
  const sum = (n) => Number(n).toLocaleString('ru-RU').replace(/,/g, ' ') + " so'm";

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

  async function api(method, path, body) {
    try {
      const res = await fetch(path, {
        method,
        headers: { 'Content-Type': 'application/json', Authorization: authHeader() },
        body: body ? JSON.stringify(body) : undefined,
      });
      return await res.json();
    } catch (_) {
      return { ok: false, code: 'net', message: "Internet bilan aloqa yo'q. Qayta urinib ko'ring." };
    }
  }

  function startParam() {
    const fromQuery = qs.get('t');
    if (fromQuery && /^\d+$/.test(fromQuery)) return fromQuery;
    const sp = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    if (sp && /^t\d+$/.test(sp)) return sp.slice(1);
    return null;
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

  function openLink(url) {
    if (tg && /^https:\/\/t\.me\//.test(url)) tg.openTelegramLink(url);
    else if (tg) tg.openLink(url);
    else window.open(url, '_blank');
  }

  function setMain(html) {
    clearInterval(timer);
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
  // Muzlagan shar: rangi ko'rinadi, ustida qirov qatlami (matn baribir yopiq)
  const frosted = (o, opened) => !o.premium && !opened && !o.open && !o.mine;

  // slots.json tartibi — to'ldirish tartibi: har qanday sonda sharlar archaga tekis tarqaladi.
  // Yulduz shar eng yuqoridagi bo'sh joyni oladi.
  function assignSlots(ornaments) {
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

  // Har bir shar: archa shoxiga ip bilan osilgan (shox — haqiqiy 3D render), ip tepasidan tebranadi.
  const rand = (id, k) => { const x = Math.sin(id * 9301 + k * 49297) * 233280; return x - Math.floor(x); };

  function treeHtml(view, opened) {
    const placed = assignSlots(view.ornaments);
    const extra = view.ornaments.length - placed.length;
    const tufts = [];
    const balls = placed.map(({ o, slot }, i) => {
        const tuft = rand(o.id, 1) < 0.5 ? 2 : 3;   // oldinga qaragan shox uchi
        const flip = rand(o.id, 6) < 0.5 ? ' flip' : '';
        const amp = (1.6 + rand(o.id, 2) * 1.6).toFixed(2);
        const dur = (3.2 + rand(o.id, 3) * 2.2).toFixed(2);
        const ice = frosted(o, opened);
        tufts.push(`<img class="tuft${flip}" data-i="${i}" data-tuft="${tuft}" src="${IMG}tuft-${tuft}.png" alt="">`);
        return `<button class="orn ${o.mine ? 'mine' : ''} ${justHung === o.id ? 'new' : ''} ${o.kind === 'yulduz' ? 'star' : ''}" data-i="${i}" data-id="${o.id}">
          <span class="hang" style="--m:${(0.8 + rand(o.id, 7) * 0.4).toFixed(2)}"><span class="swing" style="--a:${amp}deg;animation-duration:${dur}s;animation-delay:-${(rand(o.id, 4) * 4).toFixed(2)}s">
            <i class="thread"></i>
            <span class="ball ${ice ? 'ice' : ''}"><img src="${IMG}ball-${o.kind}.png" alt="">${ice ? `<img class="frost" src="${IMG}ball-frost.png" alt="">` : ''}
            ${o.riddle && view.isMine && !o.open ? `<span class="charm"><i></i><img src="${IMG}lock.png?v=7" alt=""></span>` : ''}</span>
          </span></span>
        </button>`;
    });
    return `<div class="tree ${opened ? 'open' : ''}" data-tree>
      <div class="glow"></div>
      ${balls.join('')}
      <div class="tufts">${tufts.join('')}</div>
      ${extra > 0 ? `<div class="more">+${extra} ta shar</div>` : ''}
    </div>`;
  }

  function layoutTree(root, view) {
    const tree = root.querySelector('[data-tree]');
    if (!tree) return;
    const placed = assignSlots(view.ornaments);
    const place = () => {
      const W = tree.clientWidth;
      const H = W * TREE_RATIO;
      tree.querySelectorAll('.orn').forEach((btn) => {
        const { o, slot } = placed[Number(btn.dataset.i)];
        const star = o.kind === 'yulduz';
        const w = Math.max(22, slot.r * H * 2 * (star ? 1.3 : 1.0));
        const hgt = w * (star ? 1 : 175 / 150);
        // ip tepasi (ilmoq) archa konturi ichida bo'lsin — chekkada ip havoda osilib qolmasin
        let thread = w * (0.45 + rand(o.id, 5) * 0.3);
        const capY = slot.y * H - (star ? hgt / 2 : hgt - w / 2);
        while (thread > w * 0.22 && maskAt(slot.x, (capY - thread) / H) < 0.75) thread -= w * 0.05;
        const top = capY - thread;   // ilmoq (shoxdagi nuqta)
        btn.style.cssText = `left:${slot.x * W - w / 2}px;top:${top}px;width:${w}px;height:${thread + hgt}px;--t:${thread}px`;
        const tuft = tree.querySelector(`.tuft[data-i="${btn.dataset.i}"]`);
        tuft.style.left = slot.x * W + 'px';
        tuft.style.top = top + 'px';
        tuft.style.width = (TUFT_W[tuft.dataset.tuft] * 0.66 / 1080) * W + 'px';   // archa ignalari bilan bir masshtab
      });
    };
    place();
    window.onresize = place;

    // Tegilsa yoki barmoq ustidan o'tsa — shar chayqaladi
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
  // Sharlar doim yerga qarab osiladi: telefon qiyshaysa, ekranda chayqalib, prujinadek joyiga keladi.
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

  // Archa konturi niqobi (shoxlar va iplar faqat archa ichida)
  let maskData = null;
  function loadMask() {
    return new Promise((res) => {
      const img = new Image();
      img.onload = () => {
        const c = document.createElement('canvas');
        c.width = img.width; c.height = img.height;
        const ctx = c.getContext('2d');
        ctx.drawImage(img, 0, 0);
        maskData = { w: c.width, h: c.height, d: ctx.getImageData(0, 0, c.width, c.height).data };
        res();
      };
      img.onerror = () => res();
      img.src = IMG + 'tree-mask.png?v=7';
    });
  }
  function maskAt(x, y) {
    if (!maskData) return 1;
    const px = Math.max(0, Math.min(maskData.w - 1, Math.round(x * maskData.w)));
    const py = Math.max(0, Math.min(maskData.h - 1, Math.round(y * maskData.h)));
    return maskData.d[(py * maskData.w + px) * 4 + 3] / 255;
  }

  // ------------------------------------------------------------------ ekranlar
  async function load() {
    target = startParam();
    const data = await api('GET', '/api/state' + (target ? '?t=' + target : ''));
    if (!data.ok) return errorScreen(data.message || 'Xatolik yuz berdi');
    S = data;
    clockSkew = new Date(S.now).getTime() - Date.now();
    if (wantAdmin() && S.me.admin) return adminScreen();
    if (S.view) return friendScreen();
    if (target && String(S.me.id) !== target) toast("Bu archa topilmadi — o'zingiznikini oching");
    if (!S.myTree) return createScreen();
    return myTreeScreen();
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
      ${treeHtml({ ornaments: [], isMine: true }, false)}
      <div class="glass" style="padding:16px;margin-top:-8px">
        <p class="muted" style="margin:0 0 12px">Do'stlaringiz archangizga shisha sharlarda tilak osadi. Tilaklar <b style="color:var(--ink)">1-yanvar 00:00</b> da ochiladi — unga qadar hech kim o'qiy olmaydi.</p>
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
      myTreeScreen(true);
    };
  }

  function myTreeScreen(fresh) {
    const t = S.myTree;
    const opened = S.opened;
    const premium = t.ornaments.filter((o) => o.premium).length;
    const el = setMain(`<div class="screen">
      <div class="center hero-title"><div class="eyebrow">${opened ? 'Yangi yil muborak!' : 'Mening archam'}</div><h1 class="h1">${esc(t.title)}</h1></div>
      ${treeHtml(t, opened)}
      ${opened ? '' : countdownHtml()}
      <div class="gap"></div>
      <div class="stats">
        <div class="stat glass"><img src="${IMG}ball-red.png" alt=""><div><b>${t.count}</b><small>tilak</small></div></div>
        <div class="stat glass"><img src="${IMG}ball-kristall.png" alt=""><div><b>${premium}</b><small>premium shar</small></div></div>
      </div>
      <div class="gap"></div>
      ${opened ? openedListHtml(t) : `
        <button class="btn gold" data-share>📨 Do'stlarga yuborish</button>
        <div class="row" style="margin-top:8px"><button class="btn ghost small" data-copy>🔗 Havolani nusxalash</button></div>
        ${(S.catalog.packs || []).length ? `<button class="btn ghost small" style="margin-top:8px" data-packs>🎁 Shar paketlari${Object.values(S.me.credits || {}).some((n) => n > 0) ? ' · sizda ' + Object.values(S.me.credits).reduce((a, b) => a + b, 0) + ' ta' : ''}</button>` : ''}
        ${S.me.admin ? '<button class="link" style="width:100%" data-admin>⚙️ Admin: cheklar va statistika</button>' : ''}
        <p class="muted center" style="font-size:13px;margin-top:14px">${t.count ? "Sharlar muzlagan 🧊 — 1-yanvar 00:00 da eriydi. Qulfcha osilgan sharning topishmog'ini yechsangiz, oldinroq o'qiysiz." : "Hali tilak yo'q. Havolani guruh va do'stlaringizga yuboring!"}</p>`}
    </div>`);
    layoutTree(el, t);
    tickCountdown(el);
    const share = el.querySelector('[data-share]');
    if (share) share.onclick = () => shareTree(t);
    const copy = el.querySelector('[data-copy]');
    if (copy) copy.onclick = () => copyText(t.link);
    const packsBtn = el.querySelector('[data-packs]');
    if (packsBtn) packsBtn.onclick = packsSheet;
    const adm = el.querySelector('[data-admin]');
    if (adm) adm.onclick = adminScreen;
    el.querySelectorAll('.orn').forEach((b) => (b.onclick = () => ornamentTap(t, Number(b.dataset.id))));
    el.querySelectorAll('[data-wish]').forEach((b) => (b.onclick = () => ornamentTap(t, Number(b.dataset.wish))));
    if (fresh) setTimeout(() => toast('Archa tayyor! Endi havolani yuboring 🎁'), 300);
    justHung = null;
  }

  function openedListHtml(t) {
    const open = t.ornaments.filter((o) => o.open);
    if (!open.length) return `<p class="muted center">Archangizga hali tilak osilmagan edi.</p>`;
    const groups = {};
    open.forEach((o) => { if (o.advice) (groups[o.advice.label] = groups[o.advice.label] || []).push(o); });
    return `<div class="section"><h3>Tilaklar · ${open.length}</h3>
      ${open.map((o) => `<button class="wish-row glass" data-wish="${o.id}"><img src="${IMG}ball-${o.kind}.png" alt="">
        <div><b>${esc(o.author || 'Anonim')}</b><p>${esc(o.text)}</p></div></button>`).join('')}
    </div>
    ${Object.keys(groups).length ? `<div class="section"><h3>2027 uchun tavsiyalar</h3>
      ${Object.entries(groups).map(([label, list]) => `<div class="adv-group glass"><b>${esc(label)}</b>
        ${list.map((o) => `<div>${esc(o.advice.text)} <span>— ${esc(o.author || 'Anonim')}</span></div>`).join('')}</div>`).join('')}
    </div>` : ''}`;
  }

  function shareTree(t) {
    haptic();
    const text = "🎄 Archamga tilak osib keting! 1-yanvar 00:00 da o'qiyman ✨";
    openLink('https://t.me/share/url?url=' + encodeURIComponent(t.link) + '&text=' + encodeURIComponent(text));
  }

  async function copyText(text, msg) {
    try { await navigator.clipboard.writeText(text); toast(msg || 'Havola nusxalandi ✅'); }
    catch (_) { toast(text); }
  }

  // ------------------------------------------------------------------ shar bosilganda (egasi)
  function sheet(html) {
    const bg = h(`<div class="sheet-bg"><div class="sheet">${html}</div></div>`);
    bg.onclick = (e) => { if (e.target === bg) bg.remove(); };
    document.body.appendChild(bg);
    return bg;
  }

  function ornamentTap(t, id) {
    const o = t.ornaments.find((x) => x.id === id);
    if (!o || !t.isMine) return;
    haptic();
    if (o.open) return wishSheet(t, o);
    if (o.riddleQ && o.triesLeft > 0) return riddleSheet(t, o);
    if (o.riddleQ) return toast("Urinishlar tugadi — 1-yanvarda ochiladi 🔒");
    toast('Bu shar 1-yanvar 00:00 da ochiladi ❄️');
  }

  function wishSheet(t, o) {
    const bg = sheet(`<img class="ball-big" src="${IMG}ball-${o.kind}.png" alt="">
      <div class="center eyebrow">${esc(o.author || 'Anonim')}${o.premium ? ' · premium' : ''}</div>
      <p class="wish-text center">${esc(o.text)}</p>
      ${o.advice ? `<div class="advice"><small>${esc(o.advice.label)}</small>${esc(o.advice.text)}</div>` : ''}
      <div class="gap"></div>
      <button class="btn ghost small" data-close>Yopish</button>
      <button class="link" style="width:100%;color:var(--muted);font-weight:600" data-hide>Archadan olib tashlash</button>`);
    bg.querySelector('[data-close]').onclick = () => bg.remove();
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
    const bg = sheet(`<div class="ball-big-wrap"><img class="ball-big" src="${IMG}ball-${o.kind}.png" alt="">
        <span class="charm big"><i></i><img src="${IMG}lock.png?v=7" alt=""></span></div>
      <div class="center eyebrow">Topishmoqli shar</div>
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
  function friendScreen() {
    const v = S.view;
    const el = setMain(`<div class="screen">
      <div class="center hero-title"><div class="eyebrow">Archaga tilak osing</div><h1 class="h1">${esc(v.title)}</h1></div>
      ${treeHtml(v, false)}
      ${S.opened ? '' : countdownHtml()}
      <div class="gap"></div>
      ${S.opened
        ? `<p class="muted center">Archalar ochildi — yangi tilaklar qabul qilinmaydi. Yangi yil muborak! 🎆</p>`
        : `<p class="muted center" style="margin:0 0 12px">Shisha sharni tanlang, tilak yozing — ${esc(v.title)} uni 1-yanvar 00:00 da o'qiydi. Allaqachon <b style="color:var(--ink)">${v.count}</b> ta tilak osilgan.</p>
           <button class="btn ruby" data-wish>🎁 Tilak osish</button>`}
      <button class="link" data-mine>${S.myTree ? '🎄 Mening archam' : "🎄 O'z archamni yaratish"}</button>
    </div>`);
    layoutTree(el, v);
    tickCountdown(el);
    const w = el.querySelector('[data-wish]');
    if (w) w.onclick = () => wishForm();
    el.querySelector('[data-mine]').onclick = goMine;
  }

  function goMine() {
    target = null;
    history.replaceState(null, '', location.pathname + (qs.get('dev') ? '?dev=' + qs.get('dev') + '&name=' + encodeURIComponent(qs.get('name') || '') : ''));
    qs.delete('t');
    if (tg && tg.initDataUnsafe) tg.initDataUnsafe.start_param = '';
    load();
  }

  // ------------------------------------------------------------------ tilak formasi
  const form = { kind: 'red', text: '', adviceKind: '', adviceText: '', showName: true, riddle: false, riddleQ: '', riddleA: '', pay: 'stars' };

  function wishForm(channels) {
    const v = S.view;
    const cat = S.catalog;
    if (S.freeUsed && !cat.premium.some((p) => p.kind === form.kind)) form.kind = cat.premium[0].kind;
    const isPremium = () => cat.premium.some((p) => p.kind === form.kind);
    const el = setMain(`<div class="screen">
      <div class="row" style="align-items:center;flex:0 0 auto;margin-bottom:12px">
        <button class="link" style="flex:0 0 auto;white-space:nowrap;padding:6px 0;text-align:left" data-back>← Orqaga</button>
        <div style="flex:1;text-align:right" class="eyebrow">${esc(v.title)} archasi</div>
      </div>
      <h2 class="h2">Tilagingizni yozing</h2>
      <p class="muted" style="margin:4px 0 14px">Faqat ${esc(v.title)} o'qiydi — 1-yanvar 00:00 da.</p>
      <div class="paper">
        <div class="lbl">Shar <span data-ballnote></span></div>
        <div class="picker">
          ${cat.free.map((k) => `<button class="pick" data-kind="${k}" ${S.freeUsed ? 'disabled' : ''}><img src="${IMG}ball-${k}.png" alt=""></button>`).join('')}
          ${cat.premium.map((p) => `<button class="pick" data-kind="${p.kind}"><img src="${IMG}ball-${p.kind}.png" alt="">${(S.me.credits || {})[p.kind] ? `<span class="price own">×${S.me.credits[p.kind]}</span>` : `<span class="price">${cat.stars ? p.stars + ' ⭐' : (p.uzs / 1000) + 'K'}</span>`}</button>`).join('')}
        </div>
        <div data-premium></div>

        <div class="lbl">Tilak <span data-len>0/300</span></div>
        <textarea rows="4" maxlength="300" data-text placeholder="2027-yilda senga…">${esc(form.text)}</textarea>

        <div class="lbl">2027 uchun tavsiya <span>ixtiyoriy</span></div>
        <div class="chips">${cat.advice.map((a) => `<button class="chip" data-adv="${a.kind}">${esc(a.label)}</button>`).join('')}</div>
        <input class="input" data-advtext maxlength="120" placeholder="Masalan: «Interstellar» filmini ko'r" value="${esc(form.adviceText)}">

        <button class="tog" data-tog="showName"><span class="sw"></span><div>Ismim ko'rinsin<small>O'chirsangiz — «Anonim»</small></div></button>
        <button class="tog" data-tog="riddle"><span class="sw"></span><div>Topishmoq qo'shish<small>Topsa — 1-yanvardan oldin o'qiy oladi (3 urinish)</small></div></button>
        <div class="riddle-box" data-riddle>
          <input class="input" data-rq maxlength="120" placeholder="Savol: Biz qayerda tanishganmiz?" value="${esc(form.riddleQ)}">
          <input class="input" data-ra maxlength="40" placeholder="Javob: maktabda" value="${esc(form.riddleA)}">
        </div>
      </div>
      ${channels ? channelsHtml(channels) : ''}
      <div class="err" data-err></div>
      <div class="gap"></div>
      <button class="btn ruby" data-send>🎄 Archaga osish</button>
    </div>`);

    bindChannels(el, () => wishForm());
    el.querySelector('[data-back]').onclick = friendScreen;
    const $text = el.querySelector('[data-text]');
    const $len = el.querySelector('[data-len]');
    const $send = el.querySelector('[data-send]');

    const sync = () => {
      el.querySelectorAll('[data-kind]').forEach((b) => b.classList.toggle('sel', b.dataset.kind === form.kind));
      el.querySelectorAll('[data-adv]').forEach((b) => b.classList.toggle('sel', b.dataset.adv === form.adviceKind));
      el.querySelectorAll('[data-tog]').forEach((b) => b.querySelector('.sw').classList.toggle('on', !!form[b.dataset.tog]));
      el.querySelector('[data-riddle]').style.display = form.riddle ? '' : 'none';
      $len.textContent = form.text.length + '/300';
      const p = cat.premium.find((x) => x.kind === form.kind);
      el.querySelector('[data-ballnote]').textContent = p ? p.title : (S.freeUsed ? 'bepul shar ishlatilgan' : 'bepul');
      const box = el.querySelector('[data-premium]');
      const have = p ? ((S.me.credits || {})[p.kind] || 0) : 0;
      const pack = p && (cat.packs || []).find((x) => x.kind === p.kind);
      if (p && have) {
        form.pay = 'credit';
        box.innerHTML = `<div class="premium-note">🎁 Paketingizda <b>${have} ta ${esc(p.title.toLowerCase())}</b> bor — to'lovsiz, darhol osiladi.</div>`;
        $send.textContent = `🎁 Paketdan osish (${have} ta)`;
      } else if (p) {
        if (!cat.card) form.pay = 'stars';
        if (!cat.stars) form.pay = 'card';
        box.innerHTML = `<div class="premium-note">✨ <b>${esc(p.title)}</b> archada alohida porlaydi va ${esc(v.title)}ga maxsus xabar boradi.
          ${!cat.stars ? `<div style="margin-top:6px;font-weight:800">${sum(p.uzs)} · karta orqali</div>` : ''}
          ${cat.card && cat.stars ? `<div class="chips" style="margin:9px 0 0">
            <button class="chip ${form.pay === 'stars' ? 'sel' : ''}" data-pay="stars">${p.stars} ⭐ Stars</button>
            <button class="chip ${form.pay === 'card' ? 'sel' : ''}" data-pay="card">💳 Karta · ${sum(p.uzs)}</button></div>` : ''}</div>`;
        if (pack) {
          box.firstElementChild.insertAdjacentHTML('beforeend', `<button class="pack-offer" data-buypack="${pack.id}">
            <b>🎁 Paket: ${pack.qty} ta — ${sum(pack.uzs)}</b>
            <span>${sum(pack.full - pack.uzs)} tejaysiz · istalgan do'stlaringiz archasiga osasiz</span></button>`);
          box.querySelector('[data-buypack]').onclick = () => buyPack(pack.id);
        }
        box.querySelectorAll('[data-pay]').forEach((b) => (b.onclick = () => { form.pay = b.dataset.pay; haptic(); sync(); }));
        $send.textContent = form.pay === 'card' ? `💳 ${sum(p.uzs)} — to'lash` : `⭐ ${p.stars} — to'lab osish`;
      } else {
        box.innerHTML = '';
        $send.textContent = '🎄 Archaga osish';
      }
    };

    el.querySelectorAll('[data-kind]').forEach((b) => (b.onclick = () => { form.kind = b.dataset.kind; haptic(); sync(); }));
    el.querySelectorAll('[data-adv]').forEach((b) => (b.onclick = () => { form.adviceKind = form.adviceKind === b.dataset.adv ? '' : b.dataset.adv; haptic(); sync(); }));
    el.querySelectorAll('[data-tog]').forEach((b) => (b.onclick = () => { form[b.dataset.tog] = !form[b.dataset.tog]; haptic(); sync(); }));
    $text.oninput = () => { form.text = $text.value; $len.textContent = form.text.length + '/300'; };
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
      $send.disabled = true;
      const r = await api('POST', '/api/wish', {
        owner: v.owner, kind: form.kind, text: form.text, showName: form.showName,
        adviceKind: form.adviceKind, adviceText: form.adviceText,
        riddleQ: form.riddle ? form.riddleQ : '', riddleA: form.riddle ? form.riddleA : '',
        pay: isPremium() ? form.pay : undefined,
      });
      $send.disabled = false;
      if (r.code === 'sub') return wishForm(r.channels);
      if (r.code === 'free_used') { S.freeUsed = true; form.kind = cat.premium[0].kind; toast(r.message); return wishForm(); }
      if (!r.ok) { err.textContent = r.message; notify('error'); return; }
      if (r.code === 'credit') { S.me.credits = {}; toast(r.message); return wishForm(); }
      if (r.credits) S.me.credits = r.credits;
      if (r.wish) return hung(r.wish);
      if (r.method === 'stars') return payStars(r);
      if (r.method === 'card') return paySheet(r);
    };
  }

  function resetForm() {
    Object.assign(form, { text: '', adviceKind: '', adviceText: '', riddle: false, riddleQ: '', riddleA: '' });
  }

  async function hung(wishId) {
    notify('success');
    resetForm();
    justHung = wishId;
    await load();
    successSheet();
  }

  function successSheet(extra) {
    const bg = sheet(`<div class="center" style="font-size:44px;margin-top:-4px">🎄</div>
      <h2 class="h2 center">Tilagingiz osildi!</h2>
      <p class="muted center">${extra || `${esc(S.view ? S.view.title : '')} uni 1-yanvar 00:00 da o'qiydi.`} Endi o'z archangizni yarating — do'stlaringiz sizga ham tilak qoldirsin.</p>
      <button class="btn gold" data-mine>${S.myTree ? '🎄 Mening archam' : "🎄 O'z archamni yaratish"}</button>
      <button class="link" style="width:100%" data-close>Yopish</button>`);
    bg.querySelector('[data-mine]').onclick = () => { bg.remove(); goMine(); };
    bg.querySelector('[data-close]').onclick = () => bg.remove();
  }

  function payStars(r) {
    if (!r.invoice) { toast("DEV: to'lov oynasi yo'q"); return; }
    if (!tg || !tg.openInvoice) { openLink(r.invoice); return; }
    tg.openInvoice(r.invoice, async (status) => {
      if (status === 'paid') {
        toast("To'lov qabul qilindi ⏳");
        for (let i = 0; i < 10; i++) {
          const o = await api('GET', '/api/order/' + r.order);
          if (o.status === 'paid') break;
          await new Promise((res) => setTimeout(res, 1000));
        }
        hung(null);
      } else if (status === 'failed') {
        toast("To'lov amalga oshmadi");
      }
    });
  }

  // Karta: rekvizitlar shu yerda, chek rasmi ilova ichida yuklanadi → adminlar tasdiqlaydi
  function paySheet(r) {
    const c = r.card;
    const bg = sheet(`<div class="center eyebrow">Buyurtma #${r.order} · ${esc(c.title)}</div>
      <h2 class="h2 center" style="margin:6px 0 4px">${sum(c.amount)}</h2>
      <p class="muted center" style="margin:0 0 14px">Quyidagi kartaga o'tkazing va chek rasmini yuklang. Tekshirilgach, shar archaga osiladi.</p>
      <button class="cardbox glass" data-copycard><small>Karta raqami · nusxalash uchun bosing</small><b>${esc(c.number)}</b>${c.holder ? `<span>${esc(c.holder)}</span>` : ''}</button>
      <label class="btn gold" style="margin-top:14px" data-pick>📷 Chek rasmini yuklash<input type="file" accept="image/*" hidden data-file></label>
      <div class="err" data-err></div>
      <button class="link" style="width:100%;color:var(--muted);font-weight:600" data-cancel>Bekor qilish</button>`);
    bg.onclick = null;   // tasodifan yopilib qolmasin
    bg.querySelector('[data-copycard]').onclick = () => copyText(c.number.replace(/\s+/g, ''), 'Karta raqami nusxalandi ✅');
    bg.querySelector('[data-cancel]').onclick = async () => {
      await api('POST', `/api/order/${r.order}/cancel`);
      bg.remove();
    };
    const pick = bg.querySelector('[data-pick]');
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
      pick.firstChild.textContent = '📷 Chek rasmini yuklash';
      e.target.value = '';
      if (!res.ok) { err.textContent = res.message; notify('error'); return; }
      notify('success');
      bg.remove();
      if (!r.pack) resetForm();
      if (S.view) friendScreen(); else if (S.myTree) myTreeScreen();
      const done = sheet(`<div class="center" style="font-size:44px">🧾</div>
        <h2 class="h2 center">Chek yuborildi!</h2>
        <p class="muted center">${r.pack ? "Admin tekshirgach, paketingiz faollashadi va sizga xabar keladi. Keyin sharlarni istalgan do'stingiz archasiga to'lovsiz osasiz." : "Admin tekshirgach, sharingiz archaga osiladi va sizga xabar keladi."} Odatda bu ko'p vaqt olmaydi.</p>
        <button class="btn gold" data-mine>${S.myTree ? '🎄 Mening archam' : "🎄 O'z archamni yaratish"}</button>
        <button class="link" style="width:100%" data-close>Yopish</button>`);
      done.querySelector('[data-mine]').onclick = () => { done.remove(); goMine(); };
      done.querySelector('[data-close]').onclick = () => done.remove();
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
    const bg = sheet(`<div class="center eyebrow">Shar paketlari</div>
      <h2 class="h2 center" style="margin:6px 0 4px">Ko'proq do'st — kamroq to'lov</h2>
      <p class="muted center" style="margin:0 0 14px">Paketni bir marta oling va sharlarni istalgan do'stlaringiz archalariga, istalgan paytda osing — har safar to'lovsiz.</p>
      ${owned.length ? `<div class="premium-note" style="margin:0 0 12px">🎁 Sizda bor: ${owned.map(([k, n]) => `<b>${n} ta ${esc((cat.premium.find((p) => p.kind === k) || { title: k }).title.toLowerCase())}</b>`).join(', ')}</div>` : ''}
      ${(cat.packs || []).map((p) => `<button class="pack-row glass" data-buypack="${p.id}">
        <img src="${IMG}ball-${p.kind}.png" alt="">
        <div><b>${p.qty} ta ${esc(p.title.toLowerCase())}</b><small>${sum(p.full - p.uzs)} tejaysiz</small></div>
        <span><s>${sum(p.full)}</s>${sum(p.uzs)}</span></button>`).join('')}
      <button class="link" style="width:100%" data-close>Yopish</button>`);
    bg.querySelectorAll('[data-buypack]').forEach((b) => (b.onclick = () => buyPack(b.dataset.buypack)));
    bg.querySelector('[data-close]').onclick = () => bg.remove();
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
  async function adminScreen() {
    const el = setMain(`<div class="screen">
      <div class="row" style="align-items:center;flex:0 0 auto;margin-bottom:8px">
        <button class="link" style="flex:0 0 auto;white-space:nowrap;padding:6px 0;text-align:left" data-back>← Archa</button>
        <div style="flex:1;text-align:right" class="eyebrow">Admin</div>
      </div>
      <div data-body><div class="boot" style="min-height:40vh"><div class="spinner"></div></div></div>
    </div>`);
    el.querySelector('[data-back]').onclick = () => { qs.delete('admin'); if (tg && tg.initDataUnsafe) tg.initDataUnsafe.start_param = ''; load(); };
    const r = await api('GET', '/api/admin');
    const body = el.querySelector('[data-body]');
    if (!r.ok) { body.innerHTML = `<p class="muted center">${esc(r.message)}</p>`; return; }
    const st = r.stats;
    const n = (x) => Number(x || 0).toLocaleString('ru-RU').replace(/,/g, ' ');
    body.innerHTML = `
      <div class="admin-grid">
        ${[['Foydalanuvchi', st.users], ['Obuna bo\'lgan', st.subscribed], ['Archa', st.trees], ['Tilak', st.wishes], ['Premium', st.premium], ['Paket', st.packs], ['Daromad', n(st.uzs) + " so'm"]]
          .map(([l, v]) => `<div class="glass"><b>${typeof v === 'number' ? n(v) : v}</b><small>${l}</small></div>`).join('')}
      </div>
      <div class="section"><h3>Tekshiruvdagi cheklar · ${r.orders.length}</h3>
        ${r.orders.length ? r.orders.map((o) => `<div class="order glass" data-order="${o.id}">
          <div class="order-head"><b>#${o.id} · ${esc(o.title)}</b><span>${sum(o.amount)}</span></div>
          <div class="muted" style="font-size:13px">${esc(o.buyer)}${o.username ? ' · @' + esc(o.username) : ''} ${o.pack ? ' · paket' : ` → «${esc(o.tree || '')}» archasi`}</div>
          <img class="receipt" alt="chek" data-receipt="${o.id}">
          <div class="row"><button class="btn small ghost" data-no="${o.id}">❌ Rad etish</button><button class="btn small gold" data-ok="${o.id}">✅ Tasdiqlash</button></div>
        </div>`).join('') : '<p class="muted">Hozircha yangi chek yo\'q.</p>'}
      </div>
      <div class="section"><h3>To'lov va obuna sozlamalari</h3>
        <label class="muted" style="font-size:13px">Karta raqami (bo'sh = karta to'lovi o'chiq)</label>
        <input class="dark-input" data-s-card inputmode="numeric" maxlength="23" placeholder="8600 0000 0000 0000" value="${esc(r.settings.card)}">
        <label class="muted" style="font-size:13px">Karta egasi</label>
        <input class="dark-input" data-s-holder maxlength="64" placeholder="Ism Familiya" value="${esc(r.settings.holder)}">
        <label class="muted" style="font-size:13px">Majburiy obuna kanallari (vergul bilan, bo'sh = yo'q)</label>
        <input class="dark-input" data-s-channels placeholder="@kanal" value="${esc(r.settings.channels)}">
        <p class="muted" style="font-size:12px;margin:6px 0">Bot kanalda admin bo'lishi kerak, aks holda obuna tekshirilmaydi.</p>
        <button class="btn small gold" data-s-save>💾 Saqlash</button>
      </div>
      <div class="section"><h3>Tilakni yashirish (shikoyat bo'lsa)</h3>
        <div class="row"><input class="dark-input" data-hideid inputmode="numeric" placeholder="Tilak raqami"><button class="btn small ghost" style="flex:0 0 120px" data-hide>Yashirish</button></div>
      </div>
      <div class="section"><h3>Eng ko'p odam olib kelganlar</h3>
        ${r.top.length ? r.top.map((t, i) => `<div class="top-row"><span>${i + 1}. ${esc(t.name)}${t.username ? ' · @' + esc(t.username) : ''}</span><b>${t.n}</b></div>`).join('') : '<p class="muted">Hali yo\'q.</p>'}
      </div>`;
    body.querySelectorAll('[data-receipt]').forEach(async (img) => {
      try {
        const res = await fetch('/api/admin/receipt/' + img.dataset.receipt, { headers: { Authorization: authHeader() } });
        if (res.ok) img.src = URL.createObjectURL(await res.blob());
      } catch (_) {}
      img.onclick = () => img.src && window.open(img.src, '_blank');
    });
    const decide = async (id, decision, btn) => {
      btn.disabled = true;
      const x = await api('POST', '/api/admin/order/' + id, { decision });
      if (!x.ok) { toast(x.message); btn.disabled = false; return; }
      notify('success');
      toast(decision === 'ok' ? 'Tasdiqlandi — shar osildi ✅' : 'Rad etildi');
      adminScreen();
    };
    body.querySelectorAll('[data-ok]').forEach((b) => (b.onclick = () => decide(b.dataset.ok, 'ok', b)));
    body.querySelectorAll('[data-no]').forEach((b) => (b.onclick = () => decide(b.dataset.no, 'no', b)));
    body.querySelector('[data-s-card]').oninput = (e) => {
      const d = e.target.value.replace(/\D/g, '').slice(0, 19);
      e.target.value = d.replace(/(\d{4})(?=\d)/g, '$1 ');
    };
    body.querySelector('[data-s-save]').onclick = async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      const x = await api('POST', '/api/admin/settings', {
        card: body.querySelector('[data-s-card]').value,
        holder: body.querySelector('[data-s-holder]').value,
        channels: body.querySelector('[data-s-channels]').value,
      });
      btn.disabled = false;
      if (!x.ok) return toast(x.message);
      notify('success');
      toast('Saqlandi ✅');
      body.querySelector('[data-s-card]').value = x.settings.card;
      body.querySelector('[data-s-channels]').value = x.settings.channels;
    };
    body.querySelector('[data-hide]').onclick = async () => {
      const id = body.querySelector('[data-hideid]').value.trim();
      if (!/^\d+$/.test(id)) return toast('Tilak raqamini yozing');
      const x = await api('POST', `/api/admin/wish/${id}/hide`, { hidden: true });
      toast(x.ok ? `Tilak #${id} yashirildi` : x.message);
    };
  }

  // ------------------------------------------------------------------ obuna
  function channelsHtml(channels) {
    return `<div class="channels"><p class="muted center" style="margin:0">Davom etish uchun kanalga obuna bo'ling:</p>
      ${channels.map((c) => `<a class="channel glass" data-url="${esc(c.url || '')}">📢 ${esc(c.title)}</a>`).join('')}
      <button class="btn ghost small" data-checksub>✅ Obuna bo'ldim</button></div>`;
  }

  function bindChannels(el, onDone) {
    el.querySelectorAll('[data-url]').forEach((a) => (a.onclick = () => a.dataset.url && openLink(a.dataset.url)));
    const btn = el.querySelector('[data-checksub]');
    if (!btn) return;
    btn.onclick = async () => {
      btn.disabled = true;
      const r = await api('POST', '/api/check-sub');
      btn.disabled = false;
      if (r.ok && !r.channels.length) { notify('success'); toast('Rahmat! ✅'); onDone(); }
      else toast("Hali obuna bo'lmadingiz");
    };
  }

  // ------------------------------------------------------------------ qor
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

  // ------------------------------------------------------------------ start
  async function boot() {
    if (tg) {
      tg.ready();
      tg.expand();
      try { tg.setHeaderColor('#07151a'); tg.setBackgroundColor('#07151a'); } catch (_) {}
    }
    snow();
    startMotion();
    try {
      slots = await (await fetch(IMG + 'slots.json?v=7')).json();
    } catch (_) { slots = []; }
    await loadMask();
    load();
  }
  boot();
})();
