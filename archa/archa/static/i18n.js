/* Ilova tili: o'zbek (asosiy), rus, qozoq, qirg'iz, qoraqalpoq.
   app.js o'zbekcha yozilgan; bu qatlam ekranga chiqqan matnni lug'at (/static/i18n/<til>.js) bo'yicha
   almashtiradi — app.js'ni qayta yozish shart emas. Til bot bilan bitta (users.lang): /api/state me.lang. */
(function () {
  var LANGS = { uz: "O'zbekcha", ru: 'Русский', kk: 'Қазақша', ky: 'Кыргызча', kaa: 'Qaraqalpaqsha' };
  var LS = 'archa_lang';
  var tg = window.Telegram && window.Telegram.WebApp;
  function detect(c) {
    c = String(c || '').toLowerCase().split('-')[0];
    if (LANGS[c]) return c;
    return c === 'uk' || c === 'be' ? 'ru' : 'uz';
  }
  var saved = null;
  try { saved = localStorage.getItem(LS); } catch (e) { /* maxfiy rejim */ }
  var tgCode = tg && tg.initDataUnsafe && tg.initDataUnsafe.user && tg.initDataUnsafe.user.language_code;
  var lang = LANGS[saved] ? saved : detect(tgCode);
  var I = (window.ArchaI18n = { lang: lang, langs: LANGS, dict: null });
  document.documentElement.lang = lang;
  if (lang !== 'uz') document.write('<script src="/static/i18n/' + lang + '.js?v=1"><\/script>');

  function remember(l) { try { localStorage.setItem(LS, l); } catch (e) { /* */ } }
  function auth() {
    var qs = new URLSearchParams(location.search), dev = qs.get('dev');
    return dev ? 'dev ' + dev + ':' + (qs.get('name') || 'Mehmon') : 'tma ' + ((tg && tg.initData) || '');
  }
  // Tilni almashtirish (ilova sozlamasidan): serverga yozib, sahifani qayta ochamiz
  I.set = function (l) {
    if (!LANGS[l]) return;
    remember(l);
    fetch('/api/lang', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: auth() },
      body: JSON.stringify({ lang: l }) }).catch(function () {}).then(function () { location.reload(); });
  };

  // /api/state javobidan serverdagi tilni olamiz: bot'da tanlangan bo'lsa — o'sha; hali yo'q bo'lsa — biznikini yozamiz
  var synced = false, ofetch = window.fetch;
  window.fetch = function (url, opts) {
    var p = ofetch.apply(this, arguments);
    if (!synced && typeof url === 'string' && url.indexOf('/api/state') === 0) {
      p.then(function (r) { return r.clone().json(); }).then(function (d) {
        if (synced || !d || !d.me) return;
        synced = true;
        var srv = d.me.lang;
        if (LANGS[srv] && srv !== lang) { remember(srv); location.reload(); return; }
        if (!srv) ofetch('/api/lang', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: auth() },
          body: JSON.stringify({ lang: lang, auto: true }) }).catch(function () {});
        if (!d.me.langAsked) ask();
      }).catch(function () {});
    }
    return p;
  };
  // Birinchi kirishda bir marta: «Tilni tanlang» (tanlov serverga yoziladi — keyin so'ralmaydi)
  var FLAG = { uz: '🇺🇿', ru: '🇷🇺', kk: '🇰🇿', ky: '🇰🇬', kaa: '🇺🇿' };
  function ask() {
    if (document.getElementById('lang-ask')) return;
    var bg = document.createElement('div');
    bg.id = 'lang-ask';
    bg.setAttribute('data-notr', '');
    bg.style.cssText = 'position:fixed;inset:0;z-index:2147483000;display:flex;align-items:flex-end;justify-content:center;' +
      'background:rgba(4,12,10,.72);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px)';
    var box = '<div style="width:100%;max-width:440px;background:linear-gradient(#173a31,#0f2620);border-radius:26px 26px 0 0;' +
      'padding:26px 20px calc(22px + env(safe-area-inset-bottom));box-shadow:0 -10px 40px rgba(0,0,0,.4);font-family:Manrope,system-ui,sans-serif">' +
      '<div style="text-align:center;font:600 28px/1.15 Fraunces,Georgia,serif;color:#E9CC88">Tilni tanlang</div>' +
      '<div style="text-align:center;margin:6px 0 18px;font-size:14px;color:#c9d6cf">Выберите язык · Тілді таңдаңыз · Тилди тандаңыз · Tildi tańlań</div>';
    Object.keys(LANGS).forEach(function (k) {
      var on = k === lang;
      box += '<button data-al="' + k + '" style="display:flex;align-items:center;gap:14px;width:100%;margin:0 0 10px;padding:15px 18px;' +
        'border-radius:16px;border:1.5px solid ' + (on ? '#E9CC88' : 'rgba(233,204,136,.22)') + ';background:' + (on ? 'rgba(233,204,136,.14)' : 'rgba(255,255,255,.04)') +
        ';color:#f3e9dc;font:700 17px Manrope,system-ui,sans-serif;text-align:left;cursor:pointer">' +
        '<span style="font-size:24px">' + FLAG[k] + '</span><span style="flex:1">' + LANGS[k] + '</span>' + (on ? '<span style="color:#E9CC88">✓</span>' : '') + '</button>';
    });
    bg.innerHTML = box + '</div>';
    bg.addEventListener('click', function (e) {
      var b = e.target.closest && e.target.closest('[data-al]');
      if (!b) return;
      var l = b.getAttribute('data-al');
      try { tg && tg.HapticFeedback && tg.HapticFeedback.selectionChanged(); } catch (_) { /* */ }
      if (l !== lang) return I.set(l);   // yozadi va qayta ochadi
      remember(l);
      ofetch('/api/lang', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: auth() },
        body: JSON.stringify({ lang: l }) }).catch(function () {});
      bg.remove();
    });
    (document.body || document.documentElement).appendChild(bg);
  }

  if (lang === 'uz') { I.t = function (s) { return s; }; return; }

  // ---------------------------------------------------------------- tarjima
  var D = {}, PAT = [];
  function esc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  function build() {
    D = window.ARCHA_DICT || {};
    I.dict = D;
    PAT = [];
    Object.keys(D).forEach(function (k) {   // «# ta tilak»: # — istalgan qiymat (raqam, ism)
      if (k.indexOf('#') < 0 || /##/.test(k) || k.replace(/[#\s·—,.:!?]/g, '').length < 3) return;
      PAT.push([new RegExp('^' + esc(k).replace(/#/g, '(.+?)') + '$'), D[k]]);
    });
    PAT.sort(function (a, b) { return b[0].source.length - a[0].source.length; });   // uzunrog'i aniqroq
  }
  var NUM = /\d[\d  ]*\d|\d/g;
  function fill(v, vals) { var i = 0; return v.replace(/#/g, function () { return vals[i++] != null ? vals[i - 1] : '#'; }); }
  function tr(s) {
    var k = s.replace(/\s+/g, ' ').trim();
    if (!k || !/[A-Za-z]/.test(k)) return null;
    var v = D[k], nums;
    if (v == null) {
      nums = [];
      var k2 = k.replace(NUM, function (m) { nums.push(m); return '#'; });
      if (k2 !== k && D[k2] != null) v = fill(D[k2], nums);
    }
    if (v == null) {
      for (var i = 0; i < PAT.length; i++) {
        var m = k.match(PAT[i][0]);
        if (m) { v = fill(PAT[i][1], m.slice(1).map(function (x) { var t = D[x]; return t != null ? t : x; })); break; }
      }
    }
    if (v == null || v === k) return null;
    var lead = s.match(/^\s*/)[0], tail = s.match(/\s*$/)[0];
    return lead + v + tail;
  }
  I.t = function (s) { return tr(String(s)) || s; };

  var done = new WeakMap();   // tugun -> biz qo'ygan matn (o'zimizni qayta tarjima qilmaymiz)
  var SKIP = { SCRIPT: 1, STYLE: 1, TEXTAREA: 1, NOSCRIPT: 1 };
  function text(n) {
    if (done.get(n) === n.data) return;
    var p = n.parentNode;
    if (!p || SKIP[p.nodeName] || (p.closest && p.closest('[data-notr],[contenteditable]'))) return;
    var v = tr(n.data);
    if (v != null) { n.data = v; }
    done.set(n, n.data);
  }
  var ATTRS = ['placeholder', 'aria-label', 'title'];
  function attrs(el) {
    for (var i = 0; i < ATTRS.length; i++) {
      var a = el.getAttribute && el.getAttribute(ATTRS[i]);
      if (a) { var v = tr(a); if (v != null) el.setAttribute(ATTRS[i], v); }
    }
  }
  function walk(root) {
    if (root.nodeType === 3) return text(root);
    if (root.nodeType !== 1 || SKIP[root.nodeName]) return;
    attrs(root);
    var w = document.createTreeWalker(root, 5, null), n;   // elementlar + matn
    while ((n = w.nextNode())) { if (n.nodeType === 3) text(n); else attrs(n); }
  }
  function start() {
    build();
    walk(document.body);
    new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) {
        var m = list[i];
        if (m.type === 'characterData') text(m.target);
        else if (m.type === 'attributes') attrs(m.target);
        else for (var j = 0; j < m.addedNodes.length; j++) walk(m.addedNodes[j]);
      }
    }).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
    document.title = I.t(document.title);
  }
  // Telegram oynalari (alert/confirm/popup) matni ham
  if (tg) ['showAlert', 'showConfirm'].forEach(function (f) {
    var o = tg[f];
    if (o) tg[f] = function (msg) { var a = [].slice.call(arguments); a[0] = I.t(msg); return o.apply(tg, a); };
  });
  if (tg && tg.showPopup) {
    var op = tg.showPopup;
    tg.showPopup = function (p, cb) {
      p = Object.assign({}, p, { title: p.title && I.t(p.title), message: p.message && I.t(p.message),
        buttons: (p.buttons || []).map(function (b) { return Object.assign({}, b, b.text ? { text: I.t(b.text) } : {}); }) });
      return op.call(tg, p, cb);
    };
  }
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
})();
