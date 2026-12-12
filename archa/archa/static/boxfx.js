// Tabrik qutisi sovg'alarining zarracha effektlari: uchqun, konfetti, yaltiroq, tutun, mini qutilar, salyut.
// Bitta to'liq ekranli canvas; zarracha bo'lmasa kadr chizilmaydi.
(function () {
  const TAU = Math.PI * 2;
  function star(g, x, y, r) {
    g.beginPath();
    for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4, rr = i % 2 ? r * 0.28 : r; g.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); }
    g.closePath(); g.fill();
  }
  function create(cv) {
    const g = cv.getContext('2d');
    const P = [];
    let raf = 0, last = 0, w = 0, h = 0, dead = false;
    const fit = () => {
      const d = Math.min(2, window.devicePixelRatio || 1);
      w = cv.clientWidth; h = cv.clientHeight;
      cv.width = Math.round(w * d); cv.height = Math.round(h * d);
      g.setTransform(d, 0, 0, d, 0, 0);
    };
    fit();
    window.addEventListener('resize', fit);
    const pick = (c) => (Array.isArray(c) ? c[(Math.random() * c.length) | 0] : c);
    function add(p) {
      P.push(Object.assign({ age: 0, k: 1, g: 0, size: 3, rot: Math.random() * TAU, vr: (Math.random() - 0.5) * 10, seed: Math.random() }, p, { col: pick(p.col) }));
      if (!raf && !dead) { last = performance.now(); raf = requestAnimationFrame(tick); }
    }
    // n ta zarracha nuqtadan: a0 — markaziy burchak, spread — yoyilish
    function burst(x, y, n, o) {
      const a0 = o.a0 == null ? -Math.PI / 2 : o.a0, spread = o.spread == null ? TAU : o.spread;
      for (let i = 0; i < n; i++) {
        const a = a0 + (Math.random() - 0.5) * spread, sp = o.sp[0] + Math.random() * (o.sp[1] - o.sp[0]);
        add(Object.assign({}, o, { x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life: o.life * (0.75 + Math.random() * 0.5), size: o.size * (0.6 + Math.random() * 0.8) }));
      }
    }
    // salyut: yumaloq "pion" — teng taqsimlangan yo'nalishlar
    function peony(x, y, cols, n = 70, r = 260) {
      for (let i = 0; i < n; i++) {
        const a = (i / n) * TAU + Math.random() * 0.06, sp = r * (0.85 + Math.random() * 0.3);
        add({ kind: 'spark', x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, k: 1.6, g: 70, life: 1.5 + Math.random() * 0.5, size: 2.4, col: cols });
      }
      add({ kind: 'flash', x, y, life: 0.35, size: r * 0.9, col: cols[0] });
      for (let i = 0; i < 26; i++) add({ kind: 'glit', x: x + (Math.random() - 0.5) * r * 1.4, y: y + (Math.random() - 0.3) * r, vx: 0, vy: 30 + Math.random() * 40, k: 0.5, g: 15, life: 1.2 + Math.random(), size: 2.5 + Math.random() * 2.5, col: cols, delay: 0.5 + Math.random() * 0.6 });
    }
    function draw(p, lf) {
      const { x, y } = p;
      g.save();
      if (p.kind === 'spark') {
        g.globalCompositeOperation = 'lighter';
        g.globalAlpha = 1 - lf * lf;
        g.strokeStyle = p.col; g.lineWidth = p.size; g.lineCap = 'round';
        g.shadowColor = p.col; g.shadowBlur = 8;
        g.beginPath(); g.moveTo(x, y); g.lineTo(x - p.vx * 0.045, y - p.vy * 0.045); g.stroke();
      } else if (p.kind === 'dot') {
        g.globalCompositeOperation = 'lighter'; g.globalAlpha = (1 - lf) * 0.9;
        g.fillStyle = p.col; g.shadowColor = p.col; g.shadowBlur = 10;
        g.beginPath(); g.arc(x, y, p.size, 0, TAU); g.fill();
      } else if (p.kind === 'glit') {
        g.globalCompositeOperation = 'lighter';
        const tw = 0.5 + 0.5 * Math.sin(p.age * (8 + p.seed * 10) + p.seed * 20);
        g.globalAlpha = Math.min(1, lf * 6) * (1 - lf) * tw;
        g.fillStyle = p.col; g.shadowColor = p.col; g.shadowBlur = 8;
        star(g, x + Math.sin(p.age * 2 + p.seed * 6) * 8, y, p.size * (0.6 + 0.4 * tw));
      } else if (p.kind === 'conf') {
        g.globalAlpha = lf > 0.75 ? (1 - lf) / 0.25 : 1;
        g.translate(x + Math.sin(p.age * 6 + p.seed * 9) * 5, y); g.rotate(p.rot + p.vr * p.age);
        g.scale(1, Math.abs(Math.cos(p.age * 9 + p.seed * 7)));
        g.fillStyle = p.col; g.fillRect(-p.size, -p.size * 0.45, p.size * 2, p.size * 0.9);
      } else if (p.kind === 'smoke') {
        g.globalAlpha = (1 - lf) * 0.35;
        const r = p.size * (1 + lf * 2.5);
        const gr = g.createRadialGradient(x, y, 0, x, y, r);
        gr.addColorStop(0, p.col); gr.addColorStop(1, 'rgba(255,255,255,0)');
        g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
      } else if (p.kind === 'box') {
        g.globalAlpha = lf > 0.8 ? (1 - lf) / 0.2 : 1;
        g.translate(x, y); g.rotate(p.rot + p.vr * 0.25 * p.age);
        const r = p.size;
        g.fillStyle = p.col; g.fillRect(-r, -r * 0.8, r * 2, r * 1.8);
        g.fillStyle = 'rgba(255,255,255,.18)'; g.fillRect(-r, -r * 0.8, r, r * 1.8);
        g.fillStyle = '#f3cd63'; g.fillRect(-r * 0.18, -r * 0.8, r * 0.36, r * 1.8); g.fillRect(-r, -r * 0.05, r * 2, r * 0.3);
        g.beginPath(); g.ellipse(-r * 0.32, -r * 0.92, r * 0.36, r * 0.2, -0.5, 0, TAU); g.ellipse(r * 0.32, -r * 0.92, r * 0.36, r * 0.2, 0.5, 0, TAU); g.fill();
      } else if (p.kind === 'flash') {
        g.globalCompositeOperation = 'lighter'; g.globalAlpha = (1 - lf) * 0.55;
        const gr = g.createRadialGradient(x, y, 0, x, y, p.size);
        gr.addColorStop(0, p.col); gr.addColorStop(1, 'rgba(0,0,0,0)');
        g.fillStyle = gr; g.beginPath(); g.arc(x, y, p.size, 0, TAU); g.fill();
      }
      g.restore();
    }
    function tick(now) {
      const dt = Math.min(0.05, (now - last) / 1000); last = now;
      g.clearRect(0, 0, w, h);
      for (let i = P.length - 1; i >= 0; i--) {
        const p = P[i];
        if (p.delay > 0) { p.delay -= dt; continue; }
        p.age += dt;
        const lf = p.age / p.life;
        if (lf >= 1) { P.splice(i, 1); continue; }
        if (p.vx != null) {
          const d = Math.exp(-p.k * dt);
          p.vx *= d; p.vy = p.vy * d + p.g * dt;
          p.x += p.vx * dt; p.y += p.vy * dt;
        }
        draw(p, lf);
      }
      raf = P.length && !dead ? requestAnimationFrame(tick) : 0;
    }
    return {
      add, burst, peony,
      stop() { dead = true; cancelAnimationFrame(raf); window.removeEventListener('resize', fit); P.length = 0; },
    };
  }
  window.BoxFX = { create };
})();
