import contextlib
import io
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from leinwand import cli, server
from leinwand.store import KEEP, Store


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.store = Store(self.tmp / "store")

    def serve(self, address="127.0.0.1", **options):
        srv = server.Server((address, 0), self.store, **options)
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def stop():
            srv.stopping = True
            srv.shutdown()
            srv.server_close()
        self.addCleanup(stop)
        return f"http://127.0.0.1:{srv.server_address[1]}"

    def folder(self, **files):
        d = self.tmp / "folder"
        d.mkdir(exist_ok=True)
        for name, text in files.items():
            (d / name.replace("_", ".")).write_text(text)
        return d

    def run_cli(self, *args, stdin=""):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), mock.patch("sys.stdin", io.StringIO(stdin)):
            try:
                code = cli.main(["--dir", str(self.store.root), *args])
            except SystemExit as e:
                code = e.code
        return code, out.getvalue()


def get(url, **headers):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=5) as r:
        return r.read().decode()


class StoreTest(Base):
    def test_page_and_overlay(self):
        self.assertEqual((self.store.page(), self.store.overlay()), ({}, {}))
        self.store.show("<h1>A</h1>")
        first = self.store.page()["id"]
        self.store.show_overlay("<p>note</p>", 60, "modal")
        self.store.show("<h1>B</h1>")
        self.assertNotEqual(self.store.page()["id"], first)
        self.assertEqual(self.store.overlay()["size"], "modal")  # a new page leaves the overlay open
        self.assertEqual(self.store.overlay(now=time.time() + 61), {})
        self.assertTrue(self.store.remove("overlay"))
        self.assertFalse(self.store.remove("overlay"))

    def test_folder_is_copied_without_hidden_files(self):
        d = self.folder(index_html="x", a_css="y")
        (d / ".env").write_text("secret")
        self.store.show(d)
        names = sorted(f.name for f in self.store.folder(self.store.page()).iterdir())
        self.assertEqual(names, ["a.css", "index.html"])

    def test_old_ones_go_but_never_what_is_shown(self):
        self.store.show("page")
        for i in range(KEEP + 5):
            self.store.show_overlay(str(i))
        self.assertTrue(self.store.page())
        self.assertEqual(len(list((self.store.root / "items").iterdir())), KEEP + 1)

    def test_broken_files_are_nothing(self):
        self.store.root.mkdir()
        for text in "{", "[]", '{"id": "../../x"}', '{"id": 5}':
            (self.store.root / "page.json").write_text(text)
            self.assertEqual(self.store.page(), {})


class ServerTest(Base):
    def test_serves_page_files_and_nothing_else(self):
        d = self.folder(index_html='<h1>A</h1><img src="a.svg"><img src="gone.svg">', a_svg="<svg/>")
        self.store.show(d)
        url = self.serve()
        page = get(url + "/")
        self.assertTrue(page.startswith("<!doctype html><h1>A</h1>"))
        self.assertRegex(page, r'<img src="a\.svg\?v=[0-9a-f]+-6">')
        self.assertIn('<img src="gone.svg">', page)
        self.assertIn("/_leinwand/client.js", page)
        self.assertEqual(get(url + "/a.svg?v=1"), "<svg/>")
        for path in "/b.svg", "/../page.json", "/%2e%2e/%2e%2e/page.json", "/.x", "/_leinwand/overlay/", "/_leinwand/x":
            with self.assertRaises(urllib.error.HTTPError, msg=path) as e:
                get(url + path)
            self.assertEqual(e.exception.code, 404)
            e.exception.close()

    def test_empty(self):
        self.assertIn("Nothing on it yet", get(self.serve() + "/"))

    def test_scripts_go_before_the_end_of_body(self):
        self.assertEqual(server.prepare("<!DOCTYPE html><p>x</BODY>", self.tmp, "S"), "<!DOCTYPE html><p>xS</BODY>")

    def test_changes_are_pushed(self):
        self.store.show("A")
        url = self.serve()
        with urllib.request.urlopen(url + "/_leinwand/events", timeout=5) as r:
            def event():
                while True:
                    line = r.readline().decode()
                    if line.startswith("data:"):
                        return json.loads(line[5:])
            first = event()
            self.assertEqual(first["overlay"], "")
            self.assertEqual(json.loads(get(url + "/_leinwand/health"))["displays"], 1)
            start = time.monotonic()
            self.store.show("B")
            self.assertNotEqual(event()["page"], first["page"])
            self.assertLess(time.monotonic() - start, 1)
            self.store.show_overlay("<p>note</p>", 1)
            self.assertNotEqual(event()["overlay"], "")
            self.assertIn("note", get(url + "/_leinwand/overlay/"))
            self.assertEqual(event()["overlay"], "")  # its second is over

    def test_unknown_host_names_are_refused_on_localhost(self):
        def status(url, host):
            try:
                get(url + "/", Host=host)
                return 200
            except urllib.error.HTTPError as e:
                e.close()
                return e.code
        local = self.serve(allow_hosts=["wall.example"])
        for host, want in (("localhost:1", 200), ("127.0.0.1", 200), ("[::1]:80", 200), ("wall.example", 200),
                           ("evil.example", 403), ("localhost.evil.example", 403), ("[", 403)):
            self.assertEqual(status(local, host), want, host)
        self.assertEqual(status(self.serve("0.0.0.0"), "tv.lan"), 200)


class CliTest(Base):
    def test_show_close_status(self):
        code, out = self.run_cli("show", "-", stdin="<h1>Hi</h1>")
        self.assertEqual(code, 0)
        self.assertIn("leinwand serve", out)  # nobody sees it yet
        self.store.write("server", {"url": self.serve() + "/"})
        self.assertIn("0 displays", self.run_cli("show", "--overlay", "--for", "10m", "-", stdin="x")[1])
        self.assertAlmostEqual(self.store.overlay()["expires"], time.time() + 600, delta=5)
        self.assertNotIn("none", self.run_cli("status")[1])
        self.assertIn("closed", self.run_cli("close")[1])
        self.assertIn("overlay: none", self.run_cli("status")[1])

    def test_mistakes(self):
        (self.tmp / "nothing").mkdir()
        for args in (["show", "missing.html"], ["show", str(self.tmp / "nothing")], ["show", "-"],
                     ["show", "--for", "5m", "-"], ["show", "--overlay", "--for", "soon", "-"]):
            self.assertTrue(self.run_cli(*args)[0], args)
        self.assertEqual(self.store.page(), {})

    def test_framing(self):
        class Headers(dict):
            def get_all(self, name):
                return [self[name]] if name in self else None
        csp, xfo = "Content-Security-Policy", "X-Frame-Options"
        for headers, want in (({}, "yes"), ({xfo: "DENY"}, "no"), ({xfo: "SameOrigin"}, "no"),
                              ({csp: "default-src 'self'; frame-ancestors 'none'"}, "no"),
                              ({csp: "frame-ancestors *", xfo: "DENY"}, "yes"),
                              ({csp: "frame-ancestors https://a.example"}, "maybe"), ({csp: "default-src *"}, "yes")):
            answer = mock.MagicMock()
            answer.__enter__.return_value.headers = Headers(headers)
            with mock.patch("urllib.request.urlopen", return_value=answer):
                self.assertEqual(cli.framing("https://x.example/"), want, headers)
        with mock.patch("urllib.request.urlopen", side_effect=OSError):
            self.assertEqual(cli.framing("https://x.example/"), "maybe")
        self.assertIn('src="https://x/?a=&quot;&amp;b"', cli.url_page('https://x/?a="&b'))

    def test_install_skills(self):
        with mock.patch.dict(os.environ, CLAUDE_CONFIG_DIR=str(self.tmp)):
            self.assertEqual(self.run_cli("install-skills")[0], 0)
            for name in "leinwand", "leinwand-draft":
                text = (self.tmp / "skills" / name / "SKILL.md").read_text()
                self.assertTrue(text.startswith(f"---\nname: {name}\ndescription: "))
                description = text.split("description: ")[1].split("\n")[0]
                self.assertLess(len(description), 1024)
                self.assertNotIn(": ", description)  # would be broken YAML
            skill = self.tmp / "skills" / "leinwand" / "SKILL.md"
            skill.write_text("my own")
            self.assertEqual(self.run_cli("install-skills")[0], 1)
            self.assertEqual(skill.read_text(), "my own")
            self.assertEqual(self.run_cli("install-skills", "--force")[0], 0)

    @unittest.skipUnless(cli.find_browsers(), "no Chrome or Chromium")
    def test_screenshot_leaves_the_displays_alone(self):
        out = self.tmp / "a.png"
        code, text = self.run_cli("screenshot", "-", "-o", str(out), "--window", "400x300", stdin="<h1>Hi</h1>")
        self.assertEqual(code, 0, text)
        self.assertEqual(out.read_bytes()[:4], b"\x89PNG")
        self.assertEqual(self.store.page(), {})

    def test_screenshot_tries_the_next_browser(self):
        def browser(name, body):
            f = self.tmp / name
            f.write_text(f"#!/bin/sh\n{body}\n")
            f.chmod(0o755)
            return str(f)
        broken = browser("broken", "echo 'x:FATAL:zygote.cc No usable sandbox!' >&2; echo '#1 stack' >&2; exit 1")
        works = browser("works", 'for a; do case $a in --screenshot=*) echo png >"${a#*=}";; esac; done')
        out = self.tmp / "b.png"
        with mock.patch.object(cli, "find_browsers", return_value=[broken, works]):
            self.assertEqual(self.run_cli("screenshot", "-", "-o", str(out), stdin="x")[0], 0)
        self.assertEqual(out.read_text(), "png\n")
        with mock.patch.object(cli, "find_browsers", return_value=[broken]):
            code, text = self.run_cli("screenshot", "-", "-o", str(out), stdin="x")
        self.assertEqual(code, 1)
        self.assertIn("No usable sandbox", text)
        self.assertIn("Google Chrome", text)
        self.assertNotIn("#1 stack", text)


if __name__ == "__main__":
    unittest.main()
