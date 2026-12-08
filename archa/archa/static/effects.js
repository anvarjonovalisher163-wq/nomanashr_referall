/* Har bir premium o'yinchoqning ochilish animatsiyasi. Ilova (app.js) va admin panel (namoyish) birga ishlatadi.
   ArchaFX.play(kind) -> stop() — kind: PREMIUM_KINDS (logic.py) */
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

  // ------------------------------------------------------------ sirli: binafsha tuman va so'roq belgilari
  function mysteryLayer({ ctx, W, H, dpr }) {
    const fog = Array.from({ length: 14 }, () => ({ x: rnd(0, W), y: rnd(0.3, 1) * H, r: rnd(80, 180) * dpr, vx: rnd(-20, 20) * dpr, ph: rnd(0, 6) }));
    const qs = Array.from({ length: 22 }, (_, i) => ({ x: rnd(0.08, 0.92) * W, y: H + rnd(0, H * 0.6), vy: -H * rnd(0.1, 0.2),
      s: rnd(18, 42) * dpr, ph: rnd(0, 6), at: i * 0.12, col: ['#c9a7ff', '#ffd27a', '#ffffff', '#9d7bff'][i % 4] }));
    return (dt, age) => {
      const k = fadeOut(age, 4.6, 1.2);
      for (const f of fog) {
        f.x += f.vx * dt;
        const g = ctx.createRadialGradient(f.x, f.y, 0, f.x, f.y, f.r);
        g.addColorStop(0, `rgba(120,70,200,${0.22 * k * (0.7 + 0.3 * Math.sin(age + f.ph))})`); g.addColorStop(1, 'rgba(60,20,110,0)');
        ctx.fillStyle = g; ctx.fillRect(f.x - f.r, f.y - f.r, f.r * 2, f.r * 2);
      }
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      for (const q of qs) {
        if (age < q.at) continue;
        q.y += q.vy * dt;
        ctx.save();
        ctx.globalAlpha = k * Math.min(1, (age - q.at) * 2) * 0.9;
        ctx.translate(q.x + Math.sin(age * 1.4 + q.ph) * 14 * dpr, q.y); ctx.rotate(Math.sin(age + q.ph) * 0.3);
        ctx.font = `800 ${q.s}px Georgia, serif`; ctx.fillStyle = q.col; ctx.shadowColor = q.col; ctx.shadowBlur = 12 * dpr;
        ctx.fillText('?', 0, 0);
        ctx.restore();
      }
      return age < 5.8;
    };
  }

  // ------------------------------------------------------------ jamoa: konfetti
  function confettiLayer({ ctx, W, H, dpr }) {
    const COLS = ['#ff595e', '#ffca3a', '#8ac926', '#1982c4', '#6a4c93', '#ff8fa3', '#ffffff'];
    const items = Array.from({ length: 140 }, (_, i) => {
      const left = i % 2 === 0, a = left ? rnd(-1.35, -0.75) : rnd(-2.4, -1.8), v = rnd(0.55, 1.05) * H;
      return { x: left ? 0 : W, y: H * 0.85, vx: Math.cos(a) * v, vy: Math.sin(a) * v, w: rnd(6, 11) * dpr, h: rnd(3, 6) * dpr,
        rot: rnd(0, 6), vr: rnd(-12, 12), col: COLS[i % COLS.length], at: (i % 5) * 0.08 };
    });
    return (dt, age) => {
      let alive = false;
      for (const p of items) {
        if (age < p.at) { alive = true; continue; }
        p.vx *= Math.pow(0.45, dt); p.vy = p.vy * Math.pow(0.45, dt) + H * 0.35 * dt;
        p.x += p.vx * dt; p.y += p.vy * dt; p.rot += p.vr * dt;
        if (p.y > H + 20) continue;
        alive = true;
        ctx.save(); ctx.globalAlpha = fadeOut(age, 4.8, 1);
        ctx.translate(p.x, p.y); ctx.rotate(p.rot); ctx.scale(1, Math.abs(Math.cos(p.rot * 1.7)) + 0.15);
        ctx.fillStyle = p.col; ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
        ctx.restore();
      }
      return alive && age < 6;
    };
  }

  // ------------------------------------------------------------ kapsula: qum soati va oltin qum
  function sandLayer({ ctx, W, H, dpr }) {
    const cx = W / 2, cy = H * 0.42, s = Math.min(W, H) * 0.16;
    const grains = [];
    return (dt, age) => {
      const k = fadeOut(age, 4.4, 1.2);
      const spin = Math.min(1, age / 1.2);
      ctx.save();
      ctx.globalAlpha = k;
      ctx.translate(cx, cy); ctx.rotate(Math.PI * (1 - (1 - spin) ** 3));
      ctx.strokeStyle = '#f2c45a'; ctx.lineWidth = 3 * dpr; ctx.shadowColor = '#ffd27a'; ctx.shadowBlur = 14 * dpr;
      ctx.beginPath();
      ctx.moveTo(-s * 0.6, -s); ctx.lineTo(s * 0.6, -s); ctx.lineTo(s * 0.08, 0); ctx.lineTo(s * 0.6, s); ctx.lineTo(-s * 0.6, s); ctx.lineTo(-s * 0.08, 0); ctx.closePath();
      ctx.stroke();
      ctx.lineWidth = 6 * dpr; ctx.beginPath(); ctx.moveTo(-s * 0.75, -s); ctx.lineTo(s * 0.75, -s); ctx.moveTo(-s * 0.75, s); ctx.lineTo(s * 0.75, s); ctx.stroke();
      ctx.restore();
      if (age > 1 && age < 4.2) for (let i = 0; i < 6; i++) {
        grains.push({ x: cx + rnd(-2, 2) * dpr, y: cy, vx: rnd(-0.25, 0.25) * W, vy: rnd(-0.1, 0.25) * H, life: 1, r: rnd(1, 2.6) * dpr });
      }
      ctx.globalCompositeOperation = 'lighter';
      for (let i = grains.length - 1; i >= 0; i--) {
        const g = grains[i];
        g.vy += H * 0.5 * dt; g.x += g.vx * dt; g.y += g.vy * dt; g.life -= 0.5 * dt;
        if (g.life <= 0 || g.y > H) { grains.splice(i, 1); continue; }
        ctx.globalAlpha = g.life * k; ctx.fillStyle = i % 3 ? '#ffd27a' : '#fff1c9';
        ctx.beginPath(); ctx.arc(g.x, g.y, g.r, 0, Math.PI * 2); ctx.fill();
      }
      return age < 5.6;
    };
  }

  // ------------------------------------------------------------ qor: qalin qor bo'roni
  function blizzardLayer({ ctx, W, H, dpr }) {
    const flakes = Array.from({ length: 260 }, () => ({ x: rnd(-0.2, 1) * W, y: rnd(-1, 1) * H, r: rnd(1, 4.5) * dpr,
      vx: rnd(0.08, 0.3) * W, vy: rnd(0.15, 0.45) * H, ph: rnd(0, 6) }));
    return (dt, age) => {
      const k = fadeOut(age, 4.6, 1.3) * Math.min(1, age * 2);
      ctx.fillStyle = `rgba(230,240,255,${0.1 * k})`; ctx.fillRect(0, 0, W, H);
      ctx.fillStyle = '#ffffff'; ctx.shadowColor = '#cfe8ff'; ctx.shadowBlur = 4 * dpr;
      for (const f of flakes) {
        f.x += (f.vx + Math.sin(age * 2 + f.ph) * 30 * dpr) * dt; f.y += f.vy * dt;
        if (f.y > H) { f.y = -10; f.x = rnd(-0.2, 1) * W; }
        if (f.x > W) f.x -= W * 1.2;
        ctx.globalAlpha = 0.85 * k;
        ctx.beginPath(); ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2); ctx.fill();
      }
      return age < 6;
    };
  }

  // ------------------------------------------------------------ pochta: konvertlar uchib keladi
  function mailLayer({ ctx, W, H, dpr }) {
    const items = Array.from({ length: 16 }, (_, i) => ({ x: -60 * dpr - rnd(0, W * 0.6), y: rnd(0.08, 0.85) * H, vx: rnd(0.25, 0.45) * W,
      s: rnd(26, 46) * dpr, ph: rnd(0, 6), at: i * 0.18 }));
    return (dt, age) => {
      let alive = false;
      for (const e of items) {
        if (age < e.at) { alive = true; continue; }
        e.x += e.vx * dt;
        if (e.x > W + 80 * dpr) continue;
        alive = true;
        const w = e.s, h = e.s * 0.66;
        ctx.save(); ctx.globalAlpha = fadeOut(age, 5, 1);
        ctx.translate(e.x, e.y + Math.sin(age * 3 + e.ph) * 16 * dpr); ctx.rotate(Math.sin(age * 2 + e.ph) * 0.18);
        ctx.shadowColor = 'rgba(0,0,0,.35)'; ctx.shadowBlur = 8 * dpr;
        ctx.fillStyle = '#f6ecd8'; ctx.fillRect(-w / 2, -h / 2, w, h);
        ctx.shadowBlur = 0; ctx.strokeStyle = '#c9b48f'; ctx.lineWidth = 1.2 * dpr;
        ctx.beginPath(); ctx.moveTo(-w / 2, -h / 2); ctx.lineTo(0, h * 0.08); ctx.lineTo(w / 2, -h / 2); ctx.stroke();
        ctx.fillStyle = '#c1121f'; ctx.beginPath(); ctx.arc(0, h * 0.08, h * 0.16, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      }
      return alive && age < 6.2;
    };
  }

  // ------------------------------------------------------------ bashorat: kosmik spiral
  function cosmosLayer({ ctx, W, H, dpr }) {
    const cx = W / 2, cy = H * 0.45, R = Math.max(W, H) * 0.55;
    const COLS = ['#c9a7ff', '#7fd8ff', '#ffffff', '#ff9ef5', '#ffd27a'];
    const stars = Array.from({ length: 220 }, (_, i) => ({ arm: i % 3, t: Math.random(), off: rnd(-0.25, 0.25), r: rnd(0.8, 2.6) * dpr, col: COLS[i % 5] }));
    return (dt, age) => {
      const k = fadeOut(age, 4.8, 1.2) * Math.min(1, age * 1.5);
      const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, R * 0.5);
      g.addColorStop(0, `rgba(160,110,255,${0.35 * k})`); g.addColorStop(1, 'rgba(40,10,90,0)');
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      ctx.globalCompositeOperation = 'lighter';
      for (const s of stars) {
        const d = s.t * R * Math.min(1, age / 1.5), a = s.arm * (Math.PI * 2 / 3) + s.t * 5 + s.off + age * 0.9;
        ctx.globalAlpha = k * (1 - s.t * 0.6) * (0.6 + 0.4 * Math.sin(age * 6 + s.t * 40));
        ctx.fillStyle = s.col;
        ctx.beginPath(); ctx.arc(cx + Math.cos(a) * d, cy + Math.sin(a) * d * 0.75, s.r, 0, Math.PI * 2); ctx.fill();
      }
      return age < 6;
    };
  }

  // ------------------------------------------------------------ video: kino lentasi va projektor nuri
  function filmLayer({ ctx, W, H, dpr }) {
    const bh = Math.min(W, H) * 0.14, fw = bh * 1.25;
    return (dt, age) => {
      const k = fadeOut(age, 4.4, 1.1);
      ctx.globalAlpha = k;
      const g = ctx.createLinearGradient(W / 2, 0, W / 2, H);   // projektor nuri tepadan
      g.addColorStop(0, `rgba(255,240,200,${0.32 * Math.min(1, age)})`); g.addColorStop(1, 'rgba(255,240,200,0)');
      ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(W / 2 - 20 * dpr, 0); ctx.lineTo(W / 2 + 20 * dpr, 0); ctx.lineTo(W * 0.95, H); ctx.lineTo(W * 0.05, H); ctx.fill();
      [[H * 0.1, 1], [H * 0.3, -1]].forEach(([y, dir]) => {
        const off = ((age * W * 0.35 * dir) % fw + fw) % fw;
        ctx.save(); ctx.translate(0, y); ctx.rotate(dir * -0.06);
        ctx.fillStyle = '#16191d'; ctx.fillRect(-W * 0.1, -bh / 2, W * 1.2, bh);
        for (let x = -fw * 2 + off; x < W * 1.1; x += fw) {
          ctx.fillStyle = 'rgba(120,200,220,.35)'; ctx.fillRect(x + fw * 0.08, -bh * 0.3, fw * 0.84, bh * 0.6);
          ctx.fillStyle = '#f2e9d8';
          for (let j = 0; j < 4; j++) {
            ctx.fillRect(x + j * fw / 4 + fw * 0.06, -bh / 2 + bh * 0.05, fw * 0.12, bh * 0.1);
            ctx.fillRect(x + j * fw / 4 + fw * 0.06, bh / 2 - bh * 0.15, fw * 0.12, bh * 0.1);
          }
        }
        ctx.restore();
      });
      if (age < 0.9) {   // 3-2-1 hisob
        ctx.fillStyle = '#ffffff'; ctx.font = `800 ${bh * 0.9}px system-ui, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(String(3 - Math.floor(age / 0.3)), W / 2, H * 0.2);
      }
      return age < 5.6;
    };
  }


  // ------------------------------------------------------------ romantik: atirgul gulbarglari
  function petalsLayer({ ctx, W, H, dpr }) {
    const COLS = ['#d7263d', '#ff4d6d', '#b3123a', '#ff8fa3', '#e63950'];
    const items = Array.from({ length: 54 }, (_, i) => ({
      x: Math.random() * W, y: -Math.random() * H - 20 * dpr, s: rnd(10, 22) * dpr, vy: H * rnd(0.1, 0.18),
      sway: rnd(0.8, 1.8), ph: rnd(0, 6.3), spin: rnd(-3, 3), flip: rnd(1.5, 3.5), col: COLS[i % COLS.length],
    }));
    return (dt, age) => {
      let alive = false;
      for (const p of items) {
        p.y += p.vy * dt;
        if (p.y > H + 30 * dpr) continue;
        alive = true;
        ctx.save();
        ctx.globalAlpha = 0.95 * fadeOut(age, 5.2, 1.2);
        ctx.translate(p.x + Math.sin(age * p.sway + p.ph) * 30 * dpr, p.y);
        ctx.rotate(p.ph + age * p.spin);
        ctx.scale(1, Math.abs(Math.sin(age * p.flip + p.ph)) * 0.7 + 0.3);   // gulbarg aylanib tushadi
        const g = ctx.createLinearGradient(-p.s, -p.s, p.s, p.s);
        g.addColorStop(0, '#ffd1da'); g.addColorStop(0.35, p.col); g.addColorStop(1, '#7a0c22');
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.moveTo(0, -p.s * 0.6);
        ctx.bezierCurveTo(p.s * 0.7, -p.s * 0.6, p.s * 0.6, p.s * 0.4, 0, p.s * 0.6);
        ctx.bezierCurveTo(-p.s * 0.6, p.s * 0.4, -p.s * 0.7, -p.s * 0.6, 0, -p.s * 0.6);
        ctx.fill();
        ctx.restore();
      }
      return alive && age < 6.6;
    };
  }

  // ------------------------------------------------------------ romantik: pastdan ko'tariladigan yuraklar
  function riseLayer({ ctx, W, H, dpr }) {
    const COLS = ['#ff4d6d', '#ff8fa3', '#e63946', '#ffb3c1', '#f3c76b'];
    const items = Array.from({ length: 38 }, (_, i) => ({
      x: rnd(0.08, 0.92) * W, y: H + rnd(0, H * 0.7), s: rnd(10, 26) * dpr, vy: H * rnd(0.14, 0.24),
      ph: rnd(0, 6.3), col: COLS[i % COLS.length],
    }));
    return (dt, age) => {
      let alive = false;
      for (const p of items) {
        p.y -= p.vy * dt;
        if (p.y < -30 * dpr) continue;
        alive = true;
        ctx.save();
        ctx.globalAlpha = 0.9 * fadeOut(age, 4.8, 1.2) * Math.min(1, (H - p.y) / (H * 0.15));
        ctx.translate(p.x + Math.sin(age * 1.6 + p.ph) * 16 * dpr, p.y);
        ctx.scale(p.s / 16, p.s / 16);
        heartPath(ctx);
        ctx.fillStyle = p.col; ctx.shadowColor = p.col; ctx.shadowBlur = 10; ctx.fill();
        ctx.restore();
      }
      return alive && age < 6.2;
    };
  }

  // ------------------------------------------------------------ ikkimiz: ikki yurak yaqinlashib birlashadi
  function twoHeartsLayer({ ctx, W, H, dpr }) {
    const cy = H * 0.4, S = Math.min(W, H) * 0.09;
    const sparks = [];
    let merged = false;
    return (dt, age) => {
      const t = Math.min(1, age / 1.6), e = 1 - Math.pow(1 - t, 3);
      const k = fadeOut(age, 4.6, 1.2);
      if (!merged && t >= 1) {
        merged = true;
        for (let i = 0; i < 60; i++) {
          const a = (i / 60) * Math.PI * 2, v = Math.min(W, H) * rnd(0.2, 0.45);
          sparks.push({ x: W / 2, y: cy, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 1, col: i % 2 ? '#ffd6a5' : '#ff8fa3' });
        }
        if (FX.haptic) FX.haptic();
      }
      const draw = (x, sc, col) => {
        ctx.save(); ctx.globalAlpha = k; ctx.translate(x, cy + Math.sin(age * 3) * 4 * dpr); ctx.scale(sc, sc);
        heartPath(ctx); ctx.fillStyle = col; ctx.shadowColor = col; ctx.shadowBlur = 18; ctx.fill(); ctx.restore();
      };
      if (!merged) {
        draw(W / 2 - (1 - e) * W * 0.38 - S * 0.35, S / 16, '#ff4d6d');
        draw(W / 2 + (1 - e) * W * 0.38 + S * 0.35, S / 16, '#ffb3c1');
      } else {
        draw(W / 2, (S / 16) * (1.5 + Math.sin(Math.min(age - 1.6, 1) * Math.PI) * 0.35 + Math.sin(age * 6) * 0.05), '#ff2e57');
      }
      ctx.globalCompositeOperation = 'lighter';
      for (let i = sparks.length - 1; i >= 0; i--) {
        const p = sparks[i];
        p.vx *= Math.pow(0.2, dt); p.vy = p.vy * Math.pow(0.2, dt) + H * 0.05 * dt;
        p.x += p.vx * dt; p.y += p.vy * dt; p.life -= 0.6 * dt;
        if (p.life <= 0) { sparks.splice(i, 1); continue; }
        ctx.globalAlpha = p.life * k; ctx.fillStyle = p.col;
        ctx.beginPath(); ctx.arc(p.x, p.y, 2.2 * dpr, 0, Math.PI * 2); ctx.fill();
      }
      return age < 6;
    };
  }


  // ------------------------------------------------------------ kaptar: ikki kabutar ikki chetdan uchib kelib uchrashadi
  function dovePath(ctx, flap) {
    // tana
    ctx.beginPath(); ctx.ellipse(0, 0, 22, 11, -0.08, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(20, -9, 8, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.moveTo(-18, -2); ctx.lineTo(-38, -10); ctx.lineTo(-36, 6); ctx.closePath(); ctx.fill();
    // qanot (yuqoriga-pastga qoqiladi)
    ctx.save(); ctx.translate(-2, -6); ctx.rotate(-0.4 - flap * 0.9);
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.quadraticCurveTo(-6, -30, -30, -44); ctx.quadraticCurveTo(-16, -22, -22, -10); ctx.quadraticCurveTo(-10, -6, 0, 0); ctx.fill();
    ctx.restore();
  }
  function doveLayer({ ctx, W, H, dpr }) {
    const cy = H * 0.24, S = Math.min(W, H) / 300;
    const sparks = [];
    let met = false;
    return (dt, age) => {
      const t = Math.min(1, age / 1.9), e = 1 - Math.pow(1 - t, 3);
      const k = fadeOut(age, 4.8, 1.2);
      if (!met && t >= 1) {
        met = true;
        for (let i = 0; i < 50; i++) {
          const a = (i / 50) * Math.PI * 2, v = Math.min(W, H) * rnd(0.15, 0.4);
          sparks.push({ x: W / 2, y: cy - 30 * S * dpr, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 1, col: i % 2 ? '#ffffff' : '#ff8fa3' });
        }
        if (FX.haptic) FX.haptic();
      }
      const flap = met ? 0.5 + Math.sin(age * 4) * 0.2 : (Math.sin(age * 16) + 1) / 2;
      const gap = 40 * S * dpr;
      const bob = Math.sin(age * 3) * 5 * dpr;
      const draw = (side) => {
        const x = W / 2 + side * ((1 - e) * W * 0.55 + gap);
        const y = cy - (1 - e) * H * 0.1 + bob + Math.sin(age * 8 + side) * (1 - e) * 10 * dpr;
        ctx.save(); ctx.globalAlpha = k; ctx.translate(x, y); ctx.scale(-side * 1.6 * S * dpr, 1.6 * S * dpr);
        ctx.fillStyle = '#ffffff'; ctx.shadowColor = 'rgba(255,220,235,.9)'; ctx.shadowBlur = 16;
        dovePath(ctx, flap);
        ctx.fillStyle = '#e8a33d'; ctx.shadowBlur = 0; ctx.beginPath(); ctx.moveTo(27, -10); ctx.lineTo(34, -8); ctx.lineTo(27, -6); ctx.fill();
        ctx.fillStyle = '#2b2b2b'; ctx.beginPath(); ctx.arc(22, -11, 1.4, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      };
      draw(-1); draw(1);
      if (met) {
        const p = Math.min(1, (age - 1.9) / 0.6), sc = (S * dpr * 1.8) * (0.4 + p * 0.6 + Math.sin(age * 6) * 0.04);
        ctx.save(); ctx.globalAlpha = k * p; ctx.translate(W / 2, cy - 52 * S * dpr); ctx.scale(sc, sc);
        heartPath(ctx); ctx.fillStyle = '#ff2e57'; ctx.shadowColor = '#ff8fa3'; ctx.shadowBlur = 20; ctx.fill(); ctx.restore();
      }
      ctx.globalCompositeOperation = 'lighter';
      for (let i = sparks.length - 1; i >= 0; i--) {
        const p = sparks[i];
        p.vx *= Math.pow(0.2, dt); p.vy = p.vy * Math.pow(0.2, dt) + H * 0.04 * dt;
        p.x += p.vx * dt; p.y += p.vy * dt; p.life -= 0.6 * dt;
        if (p.life <= 0) { sparks.splice(i, 1); continue; }
        ctx.globalAlpha = p.life * k; ctx.fillStyle = p.col;
        ctx.beginPath(); ctx.arc(p.x, p.y, 2 * dpr, 0, Math.PI * 2); ctx.fill();
      }
      ctx.globalCompositeOperation = 'source-over';
      return age < 6.2;
    };
  }
  function featherLayer({ ctx, W, H, dpr }) {
    const fs = [];
    for (let i = 0; i < 26; i++) fs.push({ x: rnd(0, W), y: -rnd(20, H * 0.9), s: rnd(0.7, 1.4) * dpr, v: rnd(0.07, 0.13) * H, ph: rnd(0, 6.3), r: rnd(-0.6, 0.6) });
    return (dt, age) => {
      if (age < 1.6) return true;
      const k = fadeOut(age, 5.2, 1.2);
      for (const f of fs) {
        f.y += f.v * dt; f.ph += dt * 2.2;
        const x = f.x + Math.sin(f.ph) * 24 * dpr;
        ctx.save(); ctx.globalAlpha = k * 0.95; ctx.translate(x, f.y); ctx.rotate(f.r + Math.sin(f.ph) * 0.5); ctx.scale(f.s, f.s);
        ctx.fillStyle = '#ffffff'; ctx.shadowColor = 'rgba(255,255,255,.8)'; ctx.shadowBlur = 6;
        ctx.beginPath(); ctx.moveTo(0, -14); ctx.quadraticCurveTo(7, -4, 2, 12); ctx.lineTo(-2, 12); ctx.quadraticCurveTo(-7, -4, 0, -14); ctx.fill();
        ctx.strokeStyle = 'rgba(170,180,200,.9)'; ctx.lineWidth = 0.8; ctx.shadowBlur = 0; ctx.beginPath(); ctx.moveTo(0, -12); ctx.lineTo(0, 16); ctx.stroke();
        ctx.restore();
      }
      return age < 6.6;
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
    sirli: () => run([mysteryLayer], 6),
    jamoa: () => run([confettiLayer], 6.2),
    kapsula: () => run([sandLayer], 6),
    qor: () => run([blizzardLayer], 6.2),
    pochta: () => run([mailLayer], 6.4),
    bashorat: () => run([cosmosLayer], 6.2),
    video: () => run([filmLayer], 6),
    atirgul: () => run([petalsLayer], 7),
    maktub: () => run([riseLayer], 6.4),
    medalyon: () => run([goldLayer, riseLayer], 6.4),
    uzuk: () => run([kristallLayer, fireworksLayer(GOLD, 1)], 6.4),
    ikkimiz: () => run([twoHeartsLayer, riseLayer], 6.4),
    kaptar: () => run([doveLayer, featherLayer], 6.8),
  };

  const FX = {
    haptic: null,
    backdrop: false,
    has: (kind) => !!EFFECTS[kind],
    play: (kind) => (EFFECTS[kind] ? EFFECTS[kind]() : null),
  };
  window.ArchaFX = FX;
})();
