// Runs in every page shown. Listens for changes and puts them into the live page with idiomorph: what stayed the same
// is not touched, so nothing flickers or reloads. A page with scripts of its own is reloaded instead (a script marked
// data-leinwand-keep does not count: it is started once and then left alone). The overlay is an iframe above the page
// and is updated the same way.
(function () {
  var me = document.currentScript;
  var shown = JSON.parse(me.getAttribute('data-state'));  // what this page was served with
  var want = shown, busy = false;
  var over = { id: '', size: '', frame: null, box: null, busy: false };

  // Reload, but only once the server answers: a display must not end up on the browser's error page.
  function reload() {
    fetch('/_leinwand/health', { cache: 'no-store' }).then(function (r) {
      if (r.ok) location.reload(); else setTimeout(reload, 2000);
    }).catch(function () { setTimeout(reload, 2000); });
  }

  function get(url) {
    return fetch(url, { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.text();
    }).then(function (text) { return new DOMParser().parseFromString(text, 'text/html'); });
  }

  function hasScripts(doc) {
    return !!doc.querySelector('script:not([data-leinwand]):not([data-leinwand-keep])');
  }

  function attributes(from, to) {
    var i, a;
    for (i = to.attributes.length - 1; i >= 0; i--) {
      a = to.attributes[i].name;
      if (!from.hasAttribute(a)) to.removeAttribute(a);
    }
    for (i = 0; i < from.attributes.length; i++) {
      a = from.attributes[i];
      if (to.getAttribute(a.name) !== a.value) to.setAttribute(a.name, a.value);
    }
  }

  function ours(node) { return node.nodeType === 1 && node.hasAttribute('data-leinwand'); }

  function morph(doc, next) {
    var win = doc.defaultView;
    if (doc.head.innerHTML !== next.head.innerHTML) {
      Idiomorph.morph(doc.head, Array.from(next.head.childNodes), { morphStyle: 'innerHTML' });
    }
    attributes(next.documentElement, doc.documentElement);
    attributes(next.body, doc.body);
    Idiomorph.morph(doc.body, Array.from(next.body.childNodes), {
      morphStyle: 'innerHTML',
      callbacks: {
        beforeNodeAdded: function (n) { return !ours(n); },
        beforeNodeMorphed: function (n) { return !ours(n); },
        beforeNodeRemoved: function (n) { return !ours(n); }
      }
    });
    if (win.leinwandFit) win.leinwandFit();
  }

  function updatePage() {
    if (busy || want.page === shown.page) return;
    busy = true;
    get('/').then(function (next) {
      busy = false;
      if (hasScripts(next) || hasScripts(document)) return reload();
      var state = JSON.parse(next.querySelector('script[data-state]').getAttribute('data-state'));
      morph(document, next);
      shown = state;
      updatePage();  // another change may have come in meanwhile
    }).catch(function () { busy = false; reload(); });
  }

  function closeOverlay() {
    if (over.box) over.box.remove();
    over.box = over.frame = null;
  }

  function height() {  // the small window is as high as its content
    if (!over.frame || over.size !== 'modal') return;
    try {
      var doc = over.frame.contentDocument;
      over.frame.style.height = '0';
      over.frame.style.height = Math.min(doc.documentElement.scrollHeight, innerHeight * 0.88) + 'px';
    } catch (e) { /* a frame that navigated elsewhere keeps its height */ }
  }

  function openOverlay() {
    closeOverlay();
    var modal = over.size === 'modal';
    var box = document.createElement('div'), frame = document.createElement('iframe');
    box.setAttribute('data-leinwand', '');
    box.style.cssText = 'position:fixed;inset:0;z-index:2147483647;display:flex;align-items:center;justify-content:center;' +
      'background:rgba(0,0,0,' + (modal ? '.45' : '.7') + ')';
    frame.style.cssText = 'border:0;border-radius:14px;background:#fff;box-shadow:0 24px 80px rgba(0,0,0,.55);' +
      (modal ? 'width:min(1200px,72vw);height:40vh' : 'width:calc(100vw - 4vmin);height:calc(100vh - 4vmin)');
    frame.onload = height;
    frame.src = '/_leinwand/overlay/?id=' + over.id + '&size=' + over.size;
    box.appendChild(frame);
    over.box = box;
    over.frame = frame;
    // Outside <body>, so that a zoomed or transformed body does not move it.
    document.documentElement.appendChild(box);
  }

  function updateOverlay() {
    if (over.busy || (want.overlay === over.id && (!over.id || want.size === over.size))) return;
    var same = over.frame && want.overlay && want.size === over.size;
    over.id = want.overlay;
    over.size = want.size;
    if (!over.id) return closeOverlay();
    if (!same) return openOverlay();
    over.busy = true;
    get('/_leinwand/overlay/?id=' + over.id).then(function (next) {
      var doc = over.frame.contentDocument;
      if (!doc || !doc.body || hasScripts(next) || hasScripts(doc)) throw new Error('new frame');
      morph(doc, next);
      height();
    }).catch(openOverlay).then(function () { over.busy = false; updateOverlay(); });
  }

  function update() {
    if (want.server !== shown.server) return reload();
    updatePage();
    updateOverlay();
  }

  function listen() {
    var events = new EventSource('/_leinwand/events');
    events.onmessage = function (e) { want = JSON.parse(e.data); update(); };
    // EventSource reconnects by itself, except after an error status (a proxy without its server).
    events.onerror = function () { if (events.readyState === 2) setTimeout(listen, 3000); };
  }

  update();
  if (!/[?&]still\b/.test(location.search)) listen();  // ?still: for screenshots
  addEventListener('resize', height);
})();
