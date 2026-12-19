"""What is on the Leinwand, as plain files. `leinwand show` writes them, the server only reads them.

    <dir>/items/<id>/index.html ...   everything shown lately, one folder each
    <dir>/page.json                   {"id": ...}                      the page
    <dir>/overlay.json                {"id": ..., "expires", "size"}   the window above it, if any
    <dir>/server.json                 {"url": ...}                     where the server was started

The JSON files are replaced atomically, so a display never sees half a page.
"""

import json
import os
import re
import secrets
import shutil
import time
from pathlib import Path

KEEP = 8  # folders in items/ that stay after a new one was added
_ID = re.compile(r"[0-9]+-[0-9a-f]+")


def default_dir() -> Path:
    if os.environ.get("LEINWAND_DIR"):
        return Path(os.environ["LEINWAND_DIR"]).expanduser()
    return Path(os.environ.get("XDG_STATE_HOME") or "~/.local/state").expanduser() / "leinwand"


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)

    def read(self, name: str) -> dict:
        try:
            data = json.loads((self.root / f"{name}.json").read_text("utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def write(self, name: str, data: dict):
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)  # pages may be private
        tmp = self.root / f".{name}.{secrets.token_hex(4)}"
        tmp.write_text(json.dumps(data), "utf-8")
        os.replace(tmp, self.root / f"{name}.json")

    def remove(self, name: str) -> bool:
        try:
            (self.root / f"{name}.json").unlink()
            return True
        except FileNotFoundError:
            return False

    def folder(self, item: dict):
        """The folder of a page or overlay, None when there is none."""
        ident = item.get("id")
        if not isinstance(ident, str) or not _ID.fullmatch(ident):
            return None
        folder = self.root / "items" / ident
        return folder if (folder / "index.html").is_file() else None

    def page(self) -> dict:
        item = self.read("page")
        return item if self.folder(item) else {}

    def overlay(self, now=None) -> dict:
        """The overlay, {} when there is none or its time is up."""
        item = self.read("overlay")
        expires = item.get("expires") or 0
        if not self.folder(item) or (expires and (time.time() if now is None else now) >= expires):
            return {}
        return item

    def add(self, source) -> str:
        """Copies HTML (str), a file or a folder with an index.html into items/ and returns its id."""
        ident = f"{time.time_ns()}-{secrets.token_hex(3)}"
        items = self.root / "items"
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        items.mkdir(exist_ok=True)
        tmp = items / f".{ident}"
        try:
            if isinstance(source, str):
                tmp.mkdir()
                (tmp / "index.html").write_text(source, "utf-8")
            elif source.is_dir():
                shutil.copytree(source, tmp, ignore=shutil.ignore_patterns(".*"))
            else:
                tmp.mkdir()
                shutil.copy2(source, tmp / "index.html")
            os.replace(tmp, items / ident)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        return ident

    def show(self, source):
        self.write("page", {"id": self.add(source)})
        self.prune()

    def show_overlay(self, source, seconds=0, size="full"):
        ident = self.add(source)
        self.write("overlay", {"id": ident, "expires": time.time() + seconds if seconds else 0, "size": size})
        self.prune()

    def prune(self):
        used = {self.read("page").get("id"), self.read("overlay").get("id")}
        old = sorted((d for d in (self.root / "items").iterdir() if _ID.fullmatch(d.name)), key=lambda d: d.name)
        for d in old[:-KEEP]:
            if d.name not in used:
                shutil.rmtree(d, ignore_errors=True)
