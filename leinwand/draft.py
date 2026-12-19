"""Shows the draft of a mail, with what changed since it was last shown. It only displays: nothing here can send.

A draft is a text file: header lines, an empty line, the text. A paragraph is one line, with an empty line after it.

    To: Robin Example <robin@example.com>
    Subject: Saturday
    Attachment: plan.pdf

    Hello Robin,

    Saturday at ten works for me.

The paragraphs are numbered, so that one can say "make number 2 shorter".
"""

import difflib
import hashlib
import html
import re
from pathlib import Path

KEEP = 20  # drafts whose last version is remembered
SAME_DRAFT = 0.3  # less in common than this share of words: another mail in the same file, nothing is marked

STYLE = """
body { margin: 0; background: #fffdf8; color: #24211c; padding: 48px 64px; font: 32px/1.45 "Iowan Old Style", Palatino, Georgia, serif }
dl { margin: 0 0 34px; padding-bottom: 26px; border-bottom: 2px solid #ddd6c8; display: grid; grid-template-columns: auto 1fr;
  gap: 6px 28px; font: 27px/1.35 system-ui, sans-serif }
dt { color: #857c6c } dd { margin: 0; overflow-wrap: anywhere }
ol { margin: 0; padding: 0; list-style: none; counter-reset: n }
li { counter-increment: n; position: relative; padding-left: 76px; margin: 0 0 .75em; white-space: pre-line; overflow-wrap: break-word }
li::before { content: counter(n); position: absolute; left: 0; color: #9a6a1f; font: 600 27px/1.72 system-ui, sans-serif }
li:last-child { margin: 0 }
mark { background: #ffe08a; color: inherit; border-radius: 4px; padding: 0 .12em; margin: 0 -.12em }
.cut { display: inline-block; width: 5px; height: .95em; margin: 0 .1em; vertical-align: -.12em; background: #d9480f }
"""
HEAD = '<meta name="leinwand-fit" content="1300 0.5">'


def parse(text: str):
    """([(header, value)], body). ValueError when the file does not start with header lines."""
    top, _, body = text.replace("\r\n", "\n").lstrip("\ufeff\n").partition("\n\n")
    headers = []
    for line in top.split("\n"):
        m = re.fullmatch(r"([A-Za-z][A-Za-z-]*):[ \t]*(.*)", line)
        if m:
            headers.append((m[1].capitalize(), m[2].strip()))
        elif line[:1] in (" ", "\t") and headers:  # goes on from the line before
            headers[-1] = (headers[-1][0], f"{headers[-1][1]} {line.strip()}".strip())
        else:
            raise ValueError(f"not a header line: {line[:60]!r} (To: and Subject: first, then an empty line, then the text)")
    if not {"To", "Subject"} & {name for name, _ in headers}:
        raise ValueError("no To: or Subject: line")
    return headers, re.sub(r"[ \t]*\n(?:[ \t]*\n)+", "\n\n", body.strip())


def tokens(text: str):
    return re.findall(r"\n\n|\n|[^\s]+", text)


def marked(new: str, old=None):
    """The paragraphs of `new` as HTML. Words that are not in `old` are in <mark>, a <i class="cut"> is where some went."""
    words = tokens(new)
    changed, cut = [False] * len(words), [False] * (len(words) + 1)
    if old is not None:
        for op, _, _, i, j in difflib.SequenceMatcher(None, tokens(old), words, autojunk=False).get_opcodes():
            if op == "delete":
                cut[i] = True
            elif op != "equal":
                changed[i:j] = [True] * (j - i)
    paragraphs, out, open_, space = [], "", False, ""
    for i, word in enumerate(words):
        is_break = word.isspace()
        if open_ and (is_break or not changed[i]):
            out, open_ = out + "</mark>", False
        out += space
        space = ""
        if cut[i]:
            out += '<i class="cut"></i>'
        if word == "\n\n":
            paragraphs.append(out)
            out = ""
        elif word == "\n":
            out += "\n"
        else:
            if changed[i] and not open_:
                out, open_ = out + "<mark>", True
            out += html.escape(word)
            space = " " if i + 1 < len(words) and not words[i + 1].isspace() else ""
    if words:
        paragraphs.append(out + ("</mark>" if open_ else "") + ('<i class="cut"></i>' if cut[-1] else ""))
    return paragraphs


def page(text: str, last=None, style=STYLE, head=HEAD, foot="", labels=None) -> str:
    """The draft as a page. `last`: the version shown before, None marks nothing."""
    headers, body = parse(text)
    old_headers, old_body = {}, None
    if last is not None and difflib.SequenceMatcher(None, tokens(last), tokens(text), autojunk=False).ratio() >= SAME_DRAFT:
        old, old_body = parse(last)
        for name, value in old:
            old_headers.setdefault(name, []).append(value)
    rows, seen = "", {}
    for name, value in headers:
        before = None
        if old_body is not None:  # the n-th To: is compared with the n-th To:
            values, n = old_headers.get(name, []), seen.get(name, 0)
            before, seen[name] = values[n] if n < len(values) else "", n + 1
        rows += f"<dt>{html.escape((labels or {}).get(name, name))}<dd>{''.join(marked(value, before)) or '–'}"
    items = "".join(f"<li>{p}</li>" for p in marked(body, old_body))
    return (f'<!doctype html><html><head><meta charset="utf-8">{head}<title>Draft</title><style>{style}</style></head>'
            f"<body><dl>{rows}</dl><ol>{items}</ol>{foot}</body></html>")


class Memory:
    """The version of each draft that was shown last, one file per draft."""

    def __init__(self, folder: Path, draft: str):
        self.folder = Path(folder)
        self.file = self.folder / f"{hashlib.sha256(draft.encode()).hexdigest()[:16]}.txt"

    def read(self):
        try:
            text = self.file.read_text("utf-8")
            parse(text)
            return text
        except (OSError, ValueError):
            return None

    def write(self, text: str):
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)  # mails are private
        self.file.write_text(text, "utf-8")
        for f in sorted(self.folder.glob("*.txt"), key=lambda f: f.stat().st_mtime)[:-KEEP]:
            f.unlink()
