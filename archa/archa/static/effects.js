/* Har bir premium sharning ochilish animatsiyasi. Ilova (app.js) va admin panel (namoyish) birga ishlatadi.
   ArchaFX.play(kind) -> stop() — kind: naqsh | kristall | musiqa | surat | yurak | salyut | yulduz */
(function () {
  'use strict';

  function canvasLayer() {
    const c = document.createElement('canvas');
    c.className = 'fireworks';
    c.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;z-index:9999;pointer-events:none';
    document.body.appendChild(c);
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    c.width = innerWidth * dpr; c.height = innerHeight * dpr;
    return { c, ctx: c.getContext('2d'), dpr, W: c.width, H: c.height };
  }

  // Umumiy sikl: step(dt, age) false qaytarsa yoki max soniya o'tsa — tugaydi
  function run(layers, max) {
    let last = performance.now(), age = 0, stopped = false;
    // och fonli sahifada (admin namoyishi) — orqaga qorong'i parda, effekt ilovadagidek ko'rinsin
    const dim = FX.backdrop ? document.createElement('div') : null;
    if (dim) {
      dim.style.cssText = 'position:fixed;inset:0;z-index:9998;pointer-events:none;background:rgba(7,21,26,.82);transition:opacity .5s';
      document.body.appendChild(dim);
    }
    const L = canvasLayer();
    const end = () => { L.c.remove(); if (dim) { dim.style.opacity = '0'; setTimeout(() => dim.remove(), 500); } };
    const steps = layers.map((make) => make(L));
    const frame = (now) => {
      if (stopped) return;
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now; age += dt;
      L.ctx.clearRect(0, 0, L.W, L.H);
      let alive = false;
      for (const s of steps) {
        L.ctx.save();
        if (s(dt, age) !== false) alive = true;
        L.ctx.restore();
      }
      if (!alive || age > max) { end(); return; }
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
    return () => { stopped = true; end(); };
  }

  const rnd = (a, b) => a + Math.random() * (b - a);
  const fadeOut = (age, from, len) => (age < from ? 1 : Math.max(0, 1 - (age - from) / len));

  // ------------------------------------------------------------ salyut
  function fireworksLayer(palettes, delay) {
    return ({ ctx, W, H, dpr }) => {
      const shells = [0, 0.45, 0.9, 1.5, 2.1].map((t, i) => ({
        at: t + (delay || 0), x: W * (0.2 + ((i * 0.37) % 0.6)), y: H * 0.42, ty: H * (0.1 + (i % 3) * 0.07),
        vy: -H * 0.6, done: false, pal: palettes[i % palettes.length],
      }));
      const sparks = [];
      const burst = (sh) => {
        const n = 46, sp = Math.min(W, H) * 0.32;
        for (let i = 0; i < n; i++) {
          const a = (i / n) * Math.PI * 2 + Math.random() * 0.15, v = sp * (0.5 + Math.random() * 0.5);
          sparks.push({ x: sh.x, y: sh.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 1,
            decay: 0.55 + Math.random() * 0.25, col: sh.pal[i % sh.pal.length], tw: Math.random() < 0.35 });
        }
        if (FX.haptic) FX.haptic();
      };
      return (dt, age) => {
        ctx.globalCompositeOperation = 'lighter';
        ctx.lineCap = 'round';
        for (const sh of shells) {
          if (sh.done || age < sh.at) continue;
          sh.y += sh.vy * dt;
          ctx.strokeStyle = 'rgba(255,230,180,.55)'; ctx.lineWidth = 1.4 * dpr;
          ctx.beginPath(); ctx.moveTo(sh.x, sh.y); ctx.lineTo(sh.x, sh.y + 26 * dpr); ctx.stroke();
          if (sh.y <= sh.ty) { sh.done = true; burst(sh); }
        }
        for (let i = sparks.length - 1; i >= 0; i--) {
          const p = sparks[i];
          p.vx *= Math.pow(0.18, dt); p.vy = p.vy * Math.pow(0.18, dt) + H * 0.09 * dt;
          p.x += p.vx * dt; p.y += p.vy * dt; p.life -= p.decay * dt;
          if (p.life <= 0) { sparks.splice(i, 1); continue; }
          let al = Math.pow(p.life, 1.6) * 0.85;
          if (p.tw && p.life < 0.5) al *= 0.4 + 0.6 * Math.abs(Math.sin(age * 22 + i));
          ctx.globalAlpha = al; ctx.strokeStyle = p.col; ctx.lineWidth = 2 * dpr; ctx.shadowColor = p.col; ctx.shadowBlur = 6 * dpr;
          ctx.beginPath(); ctx.moveTo(p.x - p.vx * 0.035, p.y - p.vy * 0.035); ctx.lineTo(p.x, p.y); ctx.stroke();
        }
        return !(shells.every((s) => s.done) && !sparks.length);
      };
    };
  }

  // ------------------------------------------------------------ yuraklar
  function heartPath(ctx) {
    ctx.beginPath();
    ctx.moveTo(0, 5);
    ctx.bezierCurveTo(-1, 3, -9, -1, -9, -6); ctx.bezierCurveTo(-9, -11, -3, -12, 0, -7);
    ctx.bezierCurveTo(3, -12, 9, -11, 9, -6); ctx.bezierCurveTo(9, -1, 1, 3, 0, 5);
  }
  function heartsLayer({ ctx, W, H, dpr }) {
    const COLS = ['#ff4d6d', '#ff8fa3', '#e63946', '#ffb3c1', '#ffd6a5'];
    const items = Array.from({ length: 46 }, (_, i) => ({
      x: Math.random() * W, y: -Math.random() * H * 0.9 - 20 * dpr, s: rnd(9, 24) * dpr,
      vy: H * rnd(0.12, 0.22), sway: rnd(0.6, 2), ph: rnd(0, 6.3), rot: rnd(-0.3, 0.3), col: COLS[i % COLS.length],
    }));
    return (dt, age) => {
      let alive = false;
      for (const p of items) {
        p.y += p.vy * dt;
        if (p.y > H + 30 * dpr) continue;
        alive = true;
        ctx.save();
        ctx.globalAlpha = 0.9 * fadeOut(age, 5, 1.2);
        ctx.translate(p.x + Math.sin(age * p.sway + p.ph) * 18 * dpr, p.y);
        ctx.rotate(p.rot + Math.sin(age * 1.3 + p.ph) * 0.25);
        ctx.scale(p.s / 16, p.s / 16);
        heartPath(ctx);
        ctx.fillStyle = p.col; ctx.shadowColor = p.col; ctx.shadowBlur = 8; ctx.fill();
        ctx.restore();
      }
      return alive && age < 6.4;
    };
  }

  // ------------------------------------------------------------ naqsh: o'zbekona girih yulduzlari gullaydi
  function rosette(ctx, r, col, col2) {
    const n = 8;
    ctx.beginPath();
    for (let i = 0; i <= n * 2; i++) {
      const a = (i / (n * 2)) * Math.PI * 2, rr = i % 2 ? r * 0.55 : r;
      ctx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr);
    }
    ctx.closePath();
    ctx.fillStyle = col; ctx.fill();
    ctx.lineWidth = r * 0.08; ctx.strokeStyle = col2; ctx.stroke();
    ctx.beginPath(); ctx.arc(0, 0, r * 0.28, 0, Math.PI * 2); ctx.fillStyle = col2; ctx.fill();
    ctx.beginPath(); ctx.arc(0, 0, r * 0.14, 0, Math.PI * 2); ctx.fillStyle = col; ctx.fill();
  }
  function naqshLayer({ ctx, W, H, dpr }) {
    const PAL = [['#1a7f86', '#f2c45a'], ['#b8322f', '#f2c45a'], ['#f2c45a', '#1b3a6b'], ['#2b5fa8', '#ffe7a8']];
    const items = Array.from({ length: 18 }, (_, i) => ({
      x: rnd(0.08, 0.92) * W, y: rnd(0.06, 0.94) * H, r: rnd(22, 48) * dpr, at: i * 0.12,
      spin: rnd(-0.8, 0.8), pal: PAL[i % PAL.length],
    }));
    return (dt, age) => {
      for (const p of items) {
        const t = age - p.at;
        if (t < 0) continue;
        const grow = Math.min(1, t / 0.7), ease = 1 - Math.pow(1 - grow, 3);
        ctx.save();
        ctx.globalAlpha = 0.92 * fadeOut(age, 3.6, 1.1);
        ctx.translate(p.x, p.y); ctx.rotate(t * p.spin + (1 - ease) * 2);
        ctx.shadowColor = 'rgba(242,196,90,.6)'; ctx.shadowBlur = 10 * dpr;
        rosette(ctx, p.r * ease, p.pal[0], p.pal[1]);
        ctx.restore();
      }
      return age < 4.8;
    };
  }

  // ------------------------------------------------------------ kristall: muzdek uchqunlar va nur chizig'i
  function sparkle(ctx, x, y, r, col) {
    ctx.beginPath();
    ctx.moveTo(x, y - r); ctx.quadraticCurveTo(x, y, x + r, y); ctx.quadraticCurveTo(x, y, x, y + r);
    ctx.quadraticCurveTo(x, y, x - r, y); ctx.quadraticCurveTo(x, y, x, y - r);
    ctx.fillStyle = col; ctx.fill();
  }
  function kristallLayer({ ctx, W, H, dpr }) {
    const COLS = ['#ffffff', '#d6f3ff', '#b8e6ff', '#e8dcff'];
    const items = Array.from({ length: 70 }, (_, i) => ({
      x: Math.random() * W, y: Math.random() * H, r: rnd(5, 16) * dpr, at: rnd(0, 2.6), life: rnd(0.7, 1.3), col: COLS[i % 4],
    }));
    return (dt, age) => {
      ctx.globalCompositeOperation = 'lighter';
      // diagonal nur
      const sx = ((age / 1.6) % 1.6) * (W + H) - H;
      const g = ctx.createLinearGradient(sx, 0, sx + H * 0.5, H);
      g.addColorStop(0, 'rgba(255,255,255,0)'); g.addColorStop(0.5, 'rgba(200,235,255,.16)'); g.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.globalAlpha = fadeOut(age, 3.2, 0.8);
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      for (const p of items) {
        const t = (age - p.at) / p.life;
        if (t < 0 || t > 1) continue;
        ctx.globalAlpha = Math.sin(t * Math.PI);
        ctx.shadowColor = p.col; ctx.shadowBlur = 12 * dpr;
        sparkle(ctx, p.x, p.y, p.r * (0.6 + 0.4 * Math.sin(t * Math.PI)), p.col);
      }
      return age < 4;
    };
  }

  // ------------------------------------------------------------ musiqa: notalar uchadi
  function notesLayer({ ctx, W, H, dpr }) {
    const GL = ['♪', '♫', '♬', '♩'];
    const COLS = ['#c9a7ff', '#f2c45a', '#ffffff', '#9f7aea'];
    const items = Array.from({ length: 34 }, (_, i) => ({
      x: Math.random() * W, y: H + rnd(0, H * 0.8), s: rnd(22, 46) * dpr, vy: H * rnd(0.16, 0.28),
      sway: rnd(1, 2.4), ph: rnd(0, 6.3), g: GL[i % 4], col: COLS[i % 4],
    }));
    return (dt, age) => {
      let alive = false;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      for (const p of items) {
        p.y -= p.vy * dt;
        if (p.y < -60 * dpr) continue;
        alive = true;
        ctx.save();
        ctx.globalAlpha = 0.9 * fadeOut(age, 4.6, 1);
        ctx.translate(p.x + Math.sin(age * p.sway + p.ph) * 22 * dpr, p.y);
        ctx.rotate(Math.sin(age * 2 + p.ph) * 0.3);
        ctx.font = `700 ${p.s}px serif`;
        ctx.shadowColor = p.col; ctx.shadowBlur = 10 * dpr; ctx.fillStyle = p.col;
        ctx.fillText(p.g, 0, 0);
        ctx.restore();
      }
      return alive && age < 5.8;
    };
  }

  // ------------------------------------------------------------ surat: fotoapparat chirog'i va polaroidlar
  function flashLayer({ ctx, W, H, dpr }) {
    const TINTS = ['#f6bd60', '#84a59d', '#f28482', '#8ecae6', '#cdb4db'];
    const items = Array.from({ length: 16 }, (_, i) => ({
      x: Math.random() * W, y: rnd(-0.35, 0.25) * H, s: rnd(34, 58) * dpr, vy: H * rnd(0.16, 0.26),
      rot: rnd(-0.6, 0.6), vr: rnd(-1, 1), tint: TINTS[i % TINTS.length],
    }));
    return (dt, age) => {
      if (age < 0.5) {   // chaqnash
        ctx.globalAlpha = Math.max(0, 1 - age / 0.5) * 0.9;
        ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, W, H);
        ctx.globalAlpha = 1;
      }
      let alive = false;
      for (const p of items) {
        if (age < 0.25) continue;
        p.y += p.vy * dt; p.rot += p.vr * dt;
        if (p.y > H + 80 * dpr) continue;
        alive = true;
        ctx.save();
        ctx.globalAlpha = fadeOut(age, 4.6, 1);
        ctx.translate(p.x, p.y); ctx.rotate(p.rot);
        ctx.shadowColor = 'rgba(0,0,0,.35)'; ctx.shadowBlur = 8 * dpr;
        ctx.fillStyle = '#fbf7ee'; ctx.fillRect(-p.s / 2, -p.s / 2, p.s, p.s * 1.18);
        ctx.shadowBlur = 0;
        ctx.fillStyle = p.tint; ctx.fillRect(-p.s * 0.42, -p.s * 0.42, p.s * 0.84, p.s * 0.8);
        ctx.restore();
      }
      return age < 0.6 || (alive && age < 5.8);
    };
  }

  // ------------------------------------------------------------ yulduz: oltin nurlar va yulduz yomg'iri
  function star5(ctx, r) {
    ctx.beginPath();
    for (let i = 0; i < 10; i++) {
      const a = -Math.PI / 2 + (i * Math.PI) / 5, rr = i % 2 ? r * 0.45 : r;
      ctx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr);
    }
    ctx.closePath();
  }
  function goldLayer({ ctx, W, H, dpr }) {
    const stars = Array.from({ length: 40 }, () => ({
      x: Math.random() * W, y: -rnd(0, H) - 20 * dpr, r: rnd(6, 15) * dpr, vy: H * rnd(0.14, 0.26),
      rot: rnd(0, 6.3), vr: rnd(-2, 2),
    }));
    return (dt, age) => {
      const k = fadeOut(age, 4.8, 1.2);
      // nurlar — archa tepasidan
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      ctx.translate(W / 2, H * 0.16);
      ctx.rotate(age * 0.25);
      const R = Math.max(W, H) * 1.1;
      for (let i = 0; i < 14; i++) {
        ctx.rotate((Math.PI * 2) / 14);
        const g = ctx.createLinearGradient(0, 0, R, 0);
        g.addColorStop(0, `rgba(255,214,120,${0.35 * k * Math.min(1, age / 0.6)})`); g.addColorStop(1, 'rgba(255,214,120,0)');
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(R, -R * 0.06); ctx.lineTo(R, R * 0.06); ctx.closePath(); ctx.fill();
      }
      ctx.restore();
      for (const p of stars) {
        p.y += p.vy * dt; p.rot += p.vr * dt;
        if (p.y > H + 30 * dpr) continue;
        ctx.save();
        ctx.globalAlpha = 0.95 * k;
        ctx.translate(p.x, p.y); ctx.rotate(p.rot);
        star5(ctx, p.r);
        ctx.fillStyle = '#f6c453'; ctx.shadowColor = '#ffd27a'; ctx.shadowBlur = 10 * dpr; ctx.fill();
        ctx.restore();
      }
      return age < 6;
    };
  }

  const MULTI = [['#ffe3a3', '#fff6e0'], ['#ff8fa3', '#8ecae6'], ['#b8f2e6', '#f6bd60'], ['#cdb4db', '#ffffff']];
  const PINK = [['#ff8fa3', '#ffd6e0'], ['#ff4d6d', '#ffe3a3']];
  const GOLD = [['#ffe3a3', '#fff6e0'], ['#ffd27a', '#ffb347'], ['#fff1c9', '#e9c46a']];

  const EFFECTS = {
    naqsh: () => run([naqshLayer], 5),
    kristall: () => run([kristallLayer], 4.2),
    musiqa: () => run([notesLayer], 6),
    surat: () => run([flashLayer], 6),
    yurak: () => run([heartsLayer, fireworksLayer(PINK, 1.2)], 7),
    salyut: () => run([fireworksLayer(MULTI)], 6),
    yulduz: () => run([goldLayer, fireworksLayer(GOLD, 1.4)], 7),
  };

  const FX = {
    haptic: null,
    backdrop: false,
    has: (kind) => !!EFFECTS[kind],
    play: (kind) => (EFFECTS[kind] ? EFFECTS[kind]() : null),
  };
  window.ArchaFX = FX;
})();
