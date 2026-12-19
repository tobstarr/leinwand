"""The `leinwand` command."""

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from . import __version__, draft
from .server import Server, is_loopback
from .store import Store, default_dir

LISTEN = "127.0.0.1:8765"
URL = re.compile(r"https?://\S+", re.IGNORECASE)


def fail(message):
    print(f"leinwand: {message}", file=sys.stderr)
    raise SystemExit(1)


def seconds(text: str) -> int:
    m = re.fullmatch(r"(\d+)([smh]?)", text)
    if not m:
        raise argparse.ArgumentTypeError(f"{text!r} is not a time like 90s, 20m, 2h or 0")
    return int(m[1]) * {"": 1, "s": 1, "m": 60, "h": 3600}[m[2]]


def address(text: str):
    host, _, port = text.rpartition(":")
    if not port.isdigit() or int(port) > 65535:
        raise argparse.ArgumentTypeError(f"{text!r} is not HOST:PORT")
    return host.strip("[]") or "0.0.0.0", int(port)


def framing(url: str) -> str:
    """Whether a site lets itself be shown inside another page: "no", "yes", or "maybe" when it cannot be told."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (leinwand)"})
        with urllib.request.urlopen(req, timeout=8) as r:
            headers = r.headers
    except urllib.error.HTTPError as e:
        headers = e.headers
    except (OSError, ValueError):
        return "maybe"
    for policy in headers.get_all("Content-Security-Policy") or []:
        m = re.search(r"frame-ancestors([^;,]*)", policy, re.IGNORECASE)
        if m:  # wins over X-Frame-Options
            allowed = m[1].split()
            return "yes" if "*" in allowed else "no" if set(allowed) <= {"'none'", "'self'"} else "maybe"
    return "no" if headers.get("X-Frame-Options", "").strip().lower() in ("deny", "sameorigin") else "yes"


def url_page(url: str) -> str:
    u = html.escape(url, quote=True)
    return (f'<!doctype html><meta charset="utf-8"><title>{u}</title><style>html,body{{margin:0;height:100%;overflow:'
            f'hidden;background:#000}}iframe{{display:block;border:0;width:100vw;height:100vh;background:#fff}}</style>'
            f'<iframe src="{u}" allow="autoplay; fullscreen"></iframe>')


def load(source: str):
    """What the user wants shown, as Store.add takes it."""
    if source == "-":
        text = sys.stdin.read()
        if not text.strip():
            fail("nothing on stdin")
        return text
    if URL.fullmatch(source):
        answer = framing(source)
        if answer == "no":
            fail(f"{source} does not allow being shown inside another page")
        if answer == "maybe":
            print(f"leinwand: could not tell whether {source} allows being shown inside another page", file=sys.stderr)
        return url_page(source)
    path = Path(source).expanduser()
    if path.is_dir():
        if not (path / "index.html").is_file():
            fail(f"no index.html in {source}")
    elif not path.is_file():
        fail(f"no such file: {source}")
    return path


def running(store: Store):
    """(url, health) of the server of this store, None when it does not answer."""
    url = store.read("server").get("url")
    if not url:
        return None
    try:
        with urllib.request.urlopen(url + "_leinwand/health", timeout=2) as r:
            return url, json.load(r)
    except (OSError, ValueError):
        return None


def where(store: Store) -> str:
    server = running(store)
    if not server:
        return "No server is running, start it with: leinwand serve"
    n = server[1]["displays"]
    return f"{server[0]} ({n} display{'' if n == 1 else 's'} connected)"


def put(store: Store, args):
    source = load(args.source)
    if args.overlay:
        store.show_overlay(source, args.time, args.size)
    else:
        store.show(source)


def cmd_serve(store: Store, args):
    host, port = args.listen
    try:
        server = Server((host, port), store, args.allow_host)
    except OSError as e:
        fail(f"cannot listen on {host}:{port}: {e.strerror or e}")
    port = server.server_address[1]
    local = host if host not in ("0.0.0.0", "::") else "127.0.0.1" if host == "0.0.0.0" else "::1"
    url = f"http://[{local}]:{port}/" if ":" in local else f"http://{local}:{port}/"
    store.write("server", {"url": url})
    print(f"Leinwand on {url}", flush=True)
    if not is_loopback(host):
        print("Everyone who can reach this address sees what you show: there is no login.", flush=True)
    if args.open:
        threading.Timer(0.3, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    server.stopping = True


def cmd_show(store: Store, args):
    if args.time is None:
        args.time = 1800
    elif not args.overlay:
        fail("--for only goes with --overlay")
    put(store, args)
    print(f"shown: {where(store)}")


def cmd_draft(store: Store, args):
    if args.source == "-":
        name, text = "-", sys.stdin.read()
    else:
        path = Path(args.source).expanduser().resolve()
        name = str(path)
        try:
            text = path.read_text("utf-8")
        except (OSError, ValueError) as e:
            fail(f"cannot read {args.source}: {e}")
    memory = draft.Memory(store.root / "drafts", name)
    try:
        page = draft.page(text, None if args.fresh else memory.read())
    except ValueError as e:
        fail(str(e))
    if args.print:
        print(page)
        return
    store.show_overlay(page, args.time, args.size)
    memory.write(text)
    print(f"draft shown: {where(store)}")


def cmd_close(store: Store, args):
    print("overlay closed" if store.remove("overlay") else "no overlay open")


def cmd_status(store: Store, args):
    print(where(store))
    for name, item in ("page", store.page()), ("overlay", store.overlay()):
        print(f"{name}: {store.folder(item) / 'index.html' if item else 'none'}")


def find_browsers():
    if os.environ.get("LEINWAND_BROWSER"):
        found = shutil.which(os.environ["LEINWAND_BROWSER"])
        return [found] if found else []
    names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "brave-browser",
             "microsoft-edge"]
    apps = ["Google Chrome", "Chromium", "Brave Browser", "Microsoft Edge"]
    found = map(shutil.which, [*names, *(f"/Applications/{a}.app/Contents/MacOS/{a}" for a in apps)])
    return list(dict.fromkeys(f for f in found if f))


def render(browser, url, shot, window, wait, profile) -> str:
    """Takes the screenshot; returns what went wrong, "" when `shot` is there."""
    try:
        p = subprocess.run(
            [browser, "--headless", f"--screenshot={shot}", f"--window-size={window[0]},{window[1]}", "--hide-scrollbars",
             "--no-first-run", "--disable-gpu", "--force-device-scale-factor=1", f"--user-data-dir={profile}",
             f"--virtual-time-budget={int(wait * 1000)}", url],
            capture_output=True, text=True, timeout=60, check=False)
    except subprocess.TimeoutExpired:
        return "did not finish within a minute"
    except OSError as e:
        return str(e)
    if shot.is_file():
        return ""
    lines = [line for line in p.stderr.splitlines() if line.strip()]
    fatal = [line for line in lines if "FATAL" in line]  # the reason, before a long stack trace
    return (fatal or lines[-1:] or [f"exit code {p.returncode}"])[0][:500]


def cmd_screenshot(store: Store, args):
    """Renders in a headless browser of its own: with a source, on a copy, so no display shows it."""
    browsers = find_browsers()
    if not browsers:
        fail("needs Chrome or Chromium (set LEINWAND_BROWSER to its path)")
    out = Path(args.output).expanduser().resolve()
    if not out.parent.is_dir():
        fail(f"no such folder: {out.parent}")
    tmp = tempfile.mkdtemp(prefix="leinwand-")
    try:
        if args.source:
            copy = Store(Path(tmp) / "store")
            page = store.folder(store.page())
            if args.overlay and page:
                copy.show(page)
            args.time = 0
            put(copy, args)
            store = copy
        server = Server(("127.0.0.1", 0), store)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        shot = Path(tmp) / "shot.png"
        url = f"http://127.0.0.1:{server.server_address[1]}/?still"
        errors = []
        for i, browser in enumerate(browsers):  # one that is installed may still be unable to start, so try the next
            error = render(browser, url, shot, args.window, args.wait, f"{tmp}/profile{i}")
            if not error:
                break
            errors.append(f"{browser}: {error}")
        server.shutdown()
        server.server_close()
        if not shot.is_file():
            if "sandbox" in " ".join(errors).lower():
                errors.append("The system does not let this browser use its sandbox. Ubuntu does that to browsers it does "
                              "not know; Google Chrome from google.com/chrome works (LEINWAND_BROWSER picks one).")
            fail("no screenshot\n" + "\n".join(errors))
        shutil.copyfile(shot, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)  # the browser may still be writing to its profile
    print(out)


def cmd_install_skills(store: Store, args):
    target = Path(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude").expanduser() / "skills"
    skills = {target / f.parent.name / "SKILL.md": f.read_text("utf-8")
              for f in sorted((Path(__file__).resolve().parent / "skills").glob("*/SKILL.md"))}
    different = [str(f) for f, text in skills.items() if f.is_file() and f.read_text("utf-8") != text]
    if different and not args.force:
        fail(f"replace this with --force, it is there already and different: {', '.join(different)}")
    for f, text in skills.items():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, "utf-8")
        print(f"installed: {f}")


def window(text: str):
    m = re.fullmatch(r"(\d+)x(\d+)", text)
    if not m:
        raise argparse.ArgumentTypeError(f"{text!r} is not WIDTHxHEIGHT")
    return int(m[1]), int(m[2])


def parser():
    p = argparse.ArgumentParser(prog="leinwand", description="Shows a web page on all your screens, for you and your coding agent.")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--dir", type=Path, default=default_dir(), help="where pages are kept (or LEINWAND_DIR; %(default)s)")
    sub = p.add_subparsers(dest="command", required=True, metavar="command")

    c = sub.add_parser("serve", help="run the server")
    c.add_argument("--listen", type=address, default=address(LISTEN), metavar="HOST:PORT",
                   help=f"default {LISTEN}, this machine only; 0.0.0.0:8765 for your network")
    c.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                   help="host name a reverse proxy passes on (repeatable)")
    c.add_argument("--open", action="store_true", help="open it in the browser")
    c.set_defaults(run=cmd_serve)

    def size_option(c):
        c.add_argument("--size", choices=("full", "modal"), default="full",
                       help="overlay: nearly the whole screen (default) or a small window as high as its content")

    def overlay_options(c):
        c.add_argument("--overlay", action="store_true", help="in a window above the page")
        size_option(c)

    c = sub.add_parser("show", help="show a page on every display")
    c.add_argument("source", help="HTML file, folder with an index.html, URL, or - for stdin")
    overlay_options(c)
    c.add_argument("--for", dest="time", type=seconds, metavar="TIME",
                   help="overlay: closes by itself after 90s, 20m, 2h (default 30m), 0 = stays")
    c.set_defaults(run=cmd_show)

    c = sub.add_parser("draft", help="show the draft of a mail in an overlay, with what changed since the last time")
    c.add_argument("source", help="text file: To:, Subject: and Attachment: lines, an empty line, the text; - for stdin")
    size_option(c)
    c.add_argument("--for", dest="time", type=seconds, default=1800, metavar="TIME",
                   help="closes by itself after 90s, 20m, 2h (default 30m), 0 = stays")
    c.add_argument("--fresh", action="store_true", help="mark nothing, as if it was never shown")
    c.add_argument("--print", action="store_true", help="print the HTML, show and remember nothing")
    c.set_defaults(run=cmd_draft)

    c = sub.add_parser("close", help="close the overlay")
    c.set_defaults(run=cmd_close)

    c = sub.add_parser("status", help="print what is shown and how many displays are connected")
    c.set_defaults(run=cmd_status)

    c = sub.add_parser("screenshot", help="render to a PNG (needs Chrome or Chromium)")
    c.add_argument("source", nargs="?", help="preview this without showing it; without it: what is shown now")
    overlay_options(c)
    c.add_argument("-o", "--output", default="leinwand.png", help="default %(default)s")
    c.add_argument("--window", type=window, default=(1920, 1080), metavar="WxH", help="default 1920x1080")
    c.add_argument("--wait", type=float, default=2, metavar="SECONDS", help="time for scripts in the page (default 2)")
    c.set_defaults(run=cmd_screenshot)

    c = sub.add_parser("install-skills", help="install the skills for Claude Code (in ~/.claude/skills), or update them")
    c.add_argument("--force", action="store_true", help="replace different skills of these names")
    c.set_defaults(run=cmd_install_skills)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    args.run(Store(args.dir.expanduser()), args)
    return 0
