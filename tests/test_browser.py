"""What a display does, in real browsers. Needs `pip install playwright && playwright install chromium webkit`."""

import tempfile
import threading
import unittest
from pathlib import Path

from leinwand import server
from leinwand.store import Store

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class Display:
    browser_name = ""

    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        cls.browser = getattr(cls.playwright, cls.browser_name).launch()
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.store = Store(self.tmp / "store")
        self.srv = server.Server(("127.0.0.1", 0), self.store)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.addCleanup(setattr, self.srv, "stopping", True)

    def open(self):
        page = self.browser.new_page(viewport={"width": 1600, "height": 900})
        self.addCleanup(page.close)
        page.set_default_timeout(8000)
        page.goto(f"http://127.0.0.1:{self.srv.server_address[1]}/")
        page.evaluate("window.notReloaded = true")
        return page

    def test_update_in_place_on_every_display(self):
        self.store.show('<p id="a">one</p><p id="b">same</p>')
        pages = [self.open(), self.open()]
        for p in pages:
            p.evaluate("document.getElementById('b').mine = 1")
        self.store.show('<html lang="de"><body class="x"><p id="new">new</p><p id="b">same</p><p id="a">two</p>')
        for p in pages:
            p.wait_for_selector("#a:text('two')")
            self.assertTrue(p.evaluate("notReloaded && document.getElementById('b').mine === 1"))
            self.assertEqual(p.evaluate("document.documentElement.lang + document.body.className"), "dex")
            self.assertEqual(p.locator("script[data-leinwand]").count(), 3)

    def test_first_page_after_the_empty_one(self):
        p = self.open()
        self.store.show("<style>body{color:rgb(1,2,3)}</style><h1>Hi</h1>")
        p.wait_for_selector("h1:text('Hi')")
        self.assertEqual(p.evaluate("getComputedStyle(document.body).color"), "rgb(1, 2, 3)")
        self.assertEqual(p.locator("style").count(), 1)

    def test_changed_files_are_loaded_again(self):
        d = self.tmp / "d"
        d.mkdir()
        (d / "index.html").write_text('<link rel="stylesheet" href="a.css"><p>x</p>')
        (d / "a.css").write_text("p{color:rgb(1,1,1)}")
        self.store.show(d)
        p = self.open()
        (d / "a.css").write_text("p{color:rgb(22,22,22)}")
        self.store.show(d)
        p.wait_for_function("getComputedStyle(document.querySelector('p')).color === 'rgb(22, 22, 22)'")
        self.assertTrue(p.evaluate("notReloaded"))

    def test_pages_with_scripts_are_reloaded(self):
        self.store.show("<p>static</p>")
        p = self.open()
        self.store.show("<p></p><script>document.querySelector('p').textContent = 'ran'</script>")
        p.wait_for_selector("p:text('ran')")
        self.assertIsNone(p.evaluate("window.notReloaded || null"))

    def test_kept_script_runs_once(self):
        html = "<b>%s</b><i></i><script data-leinwand-keep>window.runs = (window.runs || 0) + 1</script>"
        self.store.show(html % 1)
        p = self.open()
        self.store.show(html % 2)
        p.wait_for_selector("b:text('2')")
        self.assertEqual(p.evaluate("[notReloaded, runs]"), [True, 1])

    def test_overlay(self):
        self.store.show("<p>below</p>")
        p = self.open()
        self.store.show_overlay("<h2>first</h2>")
        frame = p.frame_locator("iframe")
        frame.locator("h2:text('first')").wait_for()
        box = p.locator("iframe").bounding_box()
        self.assertEqual((box["x"], box["y"]), (18, 18))
        p.evaluate("document.querySelector('iframe').mine = 1")
        self.store.show_overlay("<h2>second</h2>")
        frame.locator("h2:text('second')").wait_for()
        self.store.show("<p>changed</p>")  # the page below changes, the overlay stays
        p.wait_for_selector("p:text('changed')")
        self.assertEqual(p.evaluate("[notReloaded, document.querySelector('iframe').mine]"), [True, 1])
        self.store.show_overlay("<div style='height:300px'>small</div>", size="modal")
        frame.locator("div:text('small')").wait_for()
        p.wait_for_function("Math.abs(document.querySelector('iframe').offsetHeight - 316) < 3")
        self.store.remove("overlay")
        p.wait_for_selector("iframe", state="detached")

    def test_fit(self):
        def tall(height):
            return f'<meta name="leinwand-fit" content="800 0.5"><div style="width:800px;height:{height}px"></div>'
        rect = "(r => [Math.round(r.width), Math.round(r.height)])(document.querySelector('div').getBoundingClientRect())"
        scroll = "document.scrollingElement.scrollHeight <= innerHeight + 1"
        self.store.show(tall(300))
        p = self.open()
        zoom = "parseFloat(document.body.style.zoom)"
        self.assertAlmostEqual(p.evaluate(zoom), 2)
        self.store.show(tall(600))  # too tall at 2, fits at 1.5
        p.wait_for_function("parseFloat(document.body.style.zoom) < 1.9")
        self.assertAlmostEqual(p.evaluate(zoom), 1.5, delta=0.05)
        self.assertTrue(p.evaluate(scroll), p.evaluate(rect))
        self.store.show(tall(3000))
        p.wait_for_function("parseFloat(document.body.style.zoom) === 1")
        self.store.show("<p>plain</p>")
        p.wait_for_function("!document.body.style.zoom && !document.body.style.width")
        self.assertTrue(p.evaluate("notReloaded"))

    def test_overlay_does_not_grow_with_the_page_below(self):
        self.store.show('<meta name="leinwand-fit" content="800"><p>zoomed twice</p>')
        p = self.open()
        self.store.show_overlay("<h2>note</h2>")
        p.frame_locator("iframe").locator("h2").wait_for()
        box = p.locator("iframe").bounding_box()
        self.assertEqual([round(box[k]) for k in ("x", "y", "width", "height")], [18, 18, 1564, 864])

    def test_fit_in_the_small_overlay(self):
        self.store.show_overlay('<meta name="leinwand-fit" content="2304"><div style="height:400px">x</div>', size="modal")
        p = self.open()  # 1152 px wide, so at half size
        p.wait_for_function("Math.abs(document.querySelector('iframe').offsetHeight - 200) < 3")

    def test_screen_height_variable(self):
        self.store.show('<meta name="leinwand-fit" content="800"><body style="min-height:var(--leinwand-height)">')
        p = self.open()
        self.assertAlmostEqual(p.evaluate("parseFloat(document.body.style.zoom)"), 2)
        self.assertTrue(p.evaluate("document.scrollingElement.scrollHeight <= innerHeight + 1"))


@unittest.skipUnless(sync_playwright, "playwright is not installed")
class Chromium(Display, unittest.TestCase):
    browser_name = "chromium"


@unittest.skipUnless(sync_playwright, "playwright is not installed")
class WebKit(Display, unittest.TestCase):
    browser_name = "webkit"


if __name__ == "__main__":
    unittest.main()
