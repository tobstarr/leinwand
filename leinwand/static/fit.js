// Scales a page to the screen when it asks for it:
//   <meta name="leinwand-fit" content="1200">       lay out at 1200 px width, zoom that to the screen's width
//   <meta name="leinwand-fit" content="1200 0.6">   second number: how far a page that is too tall may shrink (0.8)
// A page that is still too tall then scrolls. 100vh does not fit a zoomed page, var(--leinwand-height) is the height of
// the screen in the page's own pixels. In the small overlay window the page is never enlarged.
(function () {
  var on = false;
  function fit() {
    var body = document.body, html = document.documentElement;
    if (!body) return;
    var meta = document.querySelector('meta[name="leinwand-fit"]');
    if (!meta) {
      if (on) {
        ['--leinwand-height', 'overflow-x'].forEach(function (p) { html.style.removeProperty(p); });
        ['zoom', 'width', 'box-sizing', 'margin'].forEach(function (p) { body.style.removeProperty(p); });
      }
      on = false;
      return;
    }
    on = true;
    var want = meta.content.trim().split(/[\s,]+/).map(Number);
    var full = innerWidth / (want[0] || 1200), least = full * (want[1] || 0.8);
    body.style.margin = '0';
    body.style.boxSizing = 'border-box';
    html.style.overflowX = 'hidden';
    function height(zoom) {  // of the page on the screen at this zoom, at least the screen's
      body.style.zoom = zoom;  // not on <html>: the overlay is in there too and must not grow with the page
      html.style.setProperty('--leinwand-height', Math.floor(innerHeight / zoom) + 'px');
      body.style.width = innerWidth / zoom + 'px';
      return html.scrollHeight;
    }
    if (/[?&]size=modal\b/.test(location.search)) { height(Math.min(full, 1)); return; }
    var zoom = full, h = height(zoom);
    for (var i = 0; i < 5 && zoom > least && h > innerHeight + 1; i++) {
      zoom = Math.max(least, Math.min(zoom * 0.97, zoom * innerHeight / h));
      h = height(zoom);
    }
  }
  window.leinwandFit = fit;
  fit();
  addEventListener('load', fit);
  addEventListener('resize', fit);
  document.addEventListener('load', function (e) { if (e.target.tagName === 'IMG') fit(); }, true);
})();
