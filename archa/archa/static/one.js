/* Bitta oyna: Telegram har bir tugma/havola bosilganda ilovaning yangi nusxasini ochadi va yig'ilgan
   (minimize) oynalar ustma-ust ko'payib ketadi. Yangi ochilgan yoki qayta faollashgan nusxa o'zini
   «asosiy» deb e'lon qiladi, qolgan nusxalar xabarni olib o'zini yopadi (BroadcastChannel + localStorage). */
(function () {
  var tg = window.Telegram && window.Telegram.WebApp;
  if (!tg || !tg.initData) return;   // brauzerda (sinov) ishlamaydi
  var K = 'archa_win';
  var me = Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  var bc = null;
  function bye() { try { tg.close(); } catch (_) {} }
  function claim() {
    try { localStorage.setItem(K, me); } catch (_) {}
    try { if (bc) bc.postMessage(me); } catch (_) {}
  }
  try {
    bc = new BroadcastChannel(K);
    bc.onmessage = function (e) { if (e.data && e.data !== me) bye(); };
  } catch (_) {}
  window.addEventListener('storage', function (e) {
    if (e.key === K && e.newValue && e.newValue !== me) bye();
  });
  try { if (tg.onEvent) tg.onEvent('activated', claim); } catch (_) {}
  claim();
})();
