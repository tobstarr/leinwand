"""The server: hands the page to every browser and tells all of them when it changed (Server-Sent Events).

It only reads. There is no way to change the Leinwand over HTTP; that takes `leinwand show` on the same machine.
Everything of its own lives below /_leinwand/, all other paths are files of the page shown.
"""

import ipaddress
import json
import re
import socket
import socketserver
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__
from .store import Store

CHECK_EVERY = 0.2  # seconds between looks at the store, per connected display
PING_EVERY = 15  # seconds between keep-alive comments, so proxies leave the stream open
STATIC = Path(__file__).resolve().parent / "static"
OWN = ("idiomorph.js", "fit.js", "client.js")

PING_GIF = bytes.fromhex("47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b")

TYPES = {
    ".html": "text/html; charset=utf-8", ".htm": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json", ".txt": "text/plain; charset=utf-8", ".svg": "image/svg+xml",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
    ".avif": "image/avif", ".ico": "image/x-icon", ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
    ".mp4": "video/mp4", ".webm": "video/webm", ".mp3": "audio/mpeg", ".pdf": "application/pdf",
}


def state(store: Store) -> dict:
    """What a display has to show. The ids change with every `leinwand show`."""
    overlay = store.overlay()
    return {"page": store.page().get("id", ""), "overlay": overlay.get("id", ""),
            "size": "modal" if overlay.get("size") == "modal" else "full", "server": __version__}


def resolve(folder: Path, path: str):
    """The file a request path means inside `folder`; None when it leaves it or names a hidden file."""
    parts = [p for p in urllib.parse.unquote(path).split("/") if p]
    if any(p.startswith(".") or "\\" in p or "\0" in p for p in parts):
        return None
    f = folder.joinpath(*parts)
    return f / "index.html" if f.is_dir() else f


_TAG = re.compile(r"<(?:img|script|link|source|video|audio|iframe|embed|image)\b[^>]*>", re.IGNORECASE)
_REF = re.compile(r"(\s(?:src|href|poster)\s*=\s*)([\"'])([^\"'?#]+)\2", re.IGNORECASE)


def stamp_assets(text: str, folder: Path) -> str:
    """Adds ?v=<time>-<size> to references to files of the page. A display then loads a file again only if it changed."""
    def ref(m):
        f = None if ":" in m[3] or m[3].startswith("//") else resolve(folder, m[3])
        if f is None or not f.is_file():
            return m[0]
        s = f.stat()
        return f"{m[1]}{m[2]}{m[3]}?v={s.st_mtime_ns:x}-{s.st_size:x}{m[2]}"
    return _TAG.sub(lambda tag: _REF.sub(ref, tag[0]), text)


def prepare(text: str, folder: Path, scripts: str) -> str:
    """The page as served: with a doctype, stamped file references and our scripts before </body>."""
    text = stamp_assets(text, folder)
    if not re.search(r"<!doctype", text[:2000], re.IGNORECASE):
        text = "<!doctype html>" + text
    i = text.lower().rfind("</body>")
    return text[:i] + scripts + text[i:] if i >= 0 else text + scripts


def script(name: str, extra="") -> str:
    return f'<script data-leinwand src="/_leinwand/{name}?v={__version__}"{extra}></script>'


def is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


class Handler(BaseHTTPRequestHandler):
    server_version = "leinwand"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        pass

    def send(self, status, ctype, body: bytes):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def not_found(self):
        self.send(404, "text/plain", b"not found\n")

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            if not self.host_allowed():
                return self.send(403, "text/plain", b"unknown host name, see leinwand serve --allow-host\n")
            self.route(self.path.split("?", 1)[0])
        except ConnectionError:
            self.close_connection = True
        except Exception:  # noqa: BLE001
            print(f"leinwand: {self.path}\n{traceback.format_exc()}", file=sys.stderr, flush=True)
            self.close_connection = True

    def host_allowed(self) -> bool:
        """On localhost, only answer to local names: a web site could otherwise read the page by DNS rebinding."""
        if self.server.any_host:
            return True
        try:
            host = urllib.parse.urlsplit("//" + self.headers.get("Host", "")).hostname or ""
        except ValueError:
            return False
        return is_loopback(host) or host in self.server.allow_hosts

    def route(self, path):
        store = self.server.store
        if path.startswith("/_leinwand/overlay/"):
            folder = store.folder(store.overlay())
            return self.file(folder, path[len("/_leinwand/overlay"):], script("fit.js"))
        if path.startswith("/_leinwand/"):
            return self.own(path[len("/_leinwand/"):])
        now = state(store)
        folder = store.folder({"id": now["page"]})
        attr = json.dumps(now).replace("&", "&amp;").replace("'", "&#39;")
        scripts = script("idiomorph.js") + script("fit.js") + script("client.js", f" data-state='{attr}'")
        if folder is None and path == "/":
            folder = STATIC / "empty"
        self.file(folder, path, scripts)

    def file(self, folder, path, scripts):
        f = resolve(folder, path) if folder else None
        if f is None or not f.is_file():
            return self.not_found()
        ctype, body = TYPES.get(f.suffix.lower(), "application/octet-stream"), f.read_bytes()
        if ctype.startswith("text/html"):
            body = prepare(body.decode("utf-8", "replace"), folder, scripts).encode()
        self.send(200, ctype, body)

    def own(self, name):
        if name in OWN:
            return self.send(200, TYPES[".js"], (STATIC / name).read_bytes())
        if name == "ping.gif":  # an <img> can ask from anywhere whether the server is up, see pi/boot.html
            return self.send(200, "image/gif", PING_GIF)
        if name == "health":
            body = {"ok": True, "displays": self.server.displays, **state(self.server.store)}
            return self.send(200, "application/json", json.dumps(body).encode())
        if name == "events" and self.command == "GET":
            return self.events()
        self.not_found()

    def events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        self.close_connection = True
        with self.server.lock:
            self.server.displays += 1
        try:
            last, sent = None, 0.0
            while not self.server.stopping:
                now = state(self.server.store)
                if now != last:
                    self.wfile.write(f"data: {json.dumps(now)}\n\n".encode())
                    last, sent = now, time.monotonic()
                elif time.monotonic() - sent >= PING_EVERY:
                    self.wfile.write(b": ping\n\n")
                    sent = time.monotonic()
                time.sleep(CHECK_EVERY)
        except OSError:
            pass
        finally:
            with self.server.lock:
                self.server.displays -= 1


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, store: Store, allow_hosts=()):
        if ":" in address[0]:
            self.address_family = socket.AF_INET6
        super().__init__(address, Handler)
        self.store, self.allow_hosts = store, {h.lower() for h in allow_hosts}
        self.any_host = not allow_hosts and not is_loopback(address[0])
        self.displays, self.lock, self.stopping = 0, threading.Lock(), False

    def server_bind(self):
        # HTTPServer.server_bind looks up the host's full name, which can take seconds and is not needed here.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)
