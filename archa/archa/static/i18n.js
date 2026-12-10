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
        if (LANGS[srv] && srv !== lang) { remember(srv); location.reload(); }
        else if (!srv) ofetch('/api/lang', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: auth() },
          body: JSON.stringify({ lang: lang, auto: true }) }).catch(function () {});
      }).catch(function () {});
    }
    return p;
  };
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
