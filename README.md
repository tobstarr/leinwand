# Leinwand

**Talk to your coding agent. See the answer on the wall.**

When you talk to Claude Code instead of typing, you can step away from the keyboard. But some things you need to see,
not hear: a chart, a draft, a list of what is waiting for you. Leinwand is the screen for that. Say “show me”, and it is
there, on every display in the room.

![What is said, and what the screen shows: a board of running agents, the draft of a mail, the same draft with the changed words highlighted, the weather](docs/demo.gif)

You talk, the agent works, Leinwand shows it. The agent writes a plain HTML page for what you asked, so there are no
widgets or templates to choose from: it can be a table, a map of the garden, your custom agent board or whatever you like.

*Leinwand* is German for canvas, and for the screen in a cinema.

## Quick start

You need [Claude Code](https://code.claude.com/docs) and Python 3.9 or newer, on Linux or macOS. Install with
[uv](https://docs.astral.sh/uv/) or pipx:

```bash
uv tool install git+https://github.com/tobstarr/leinwand     # or: pipx install git+https://…
leinwand install-skills                                      # teaches Claude Code to use it
leinwand serve --open                                        # the screen: a page in your browser
```

Put that browser window on the big screen. Then start a new Claude Code session and talk to it:

- **Claude desktop app:** click *Talk to Claude* in the Code tab. This is a real
  [conversation](https://code.claude.com/docs/en/desktop#talk-to-claude-in-a-voice-call): Claude answers out loud, you
  need no keyboard. Voice calls are a beta and not in every plan.
- **Terminal and VS Code:** turn on [dictation](https://code.claude.com/docs/en/voice-dictation) with `/voice tap`. Tap
  the space bar, speak, tap again. Claude answers in writing.

Say: *“Show me the ten highest mountains on the wall.”*

Permission prompts have to be answered on the computer. So that none comes up while you stand in front of the screen, use
the mode *Accept edits*, start the session in a folder of its own, and allow the commands in `~/.claude/settings.json`:

```json
{ "permissions": { "allow": ["Bash(leinwand show *)", "Bash(leinwand draft *)", "Bash(leinwand close)",
                             "Bash(leinwand status)", "Bash(leinwand screenshot *)"] } }
```

## The skills

Two [skills](https://code.claude.com/docs/en/skills) come with Leinwand. They are what makes it work by voice: they tell
Claude to put the details on the screen and say only one short sentence, to make pages that can be read from across the
room, to check its work before you see it, and to expect that some words were misheard.

### `leinwand`: show me

| You say | What happens |
|---|---|
| “Show me what my agents are doing.” | A page with that on every display. |
| “Bigger. And leave out the finished ones.” | The same page, changed in place. |
| “Next page.” | The rest of a long list. |
| “Tell me more about number three.” | Items are numbered, so you can point at them by voice. |
| “Put the draft contract on top, just quickly.” | A window above the page, which stays below it. |
| “Close it.” | Back to the page. |
| “Keep that up to date.” | A small script renews the page; only what changed is touched. |

### `leinwand-draft`: write that for me

Dictating a mail works best when you can see it.

![The draft of a mail on the screen: recipient, subject and attachment on top, numbered paragraphs, the changed words highlighted](docs/draft.png)

| You say | What happens |
|---|---|
| “Write to Robin that Saturday at ten is fine.” | The draft appears, with numbered paragraphs. |
| “Point two: eleven, not ten.” | The change is made and highlighted. A red bar marks words that went. |
| “Friendlier. And take out the last sentence.” | The same again, compared with what you saw last. |
| “Good.” | Claude asks whether it should be sent. |
| “Send it.” | Claude sends it with the mail tool you gave it, and closes the window. |

**Leinwand only displays the draft. It cannot send mail and knows no accounts or passwords.** Sending is up to the mail
program or connector your agent uses. The skill tells Claude to do it only after a clear yes to the version on the
screen. That is an instruction, not a lock: if your mail tool can ask before it sends, leave that switched on.

The skills are two text files, [`leinwand`](leinwand/skills/leinwand/SKILL.md) and
[`leinwand-draft`](leinwand/skills/leinwand-draft/SKILL.md). Change them to your taste; `leinwand install-skills` does
not overwrite a changed one unless you add `--force`.

### Typing, and other agents

All of this works with typed prompts too, and with any agent that can run a command: give it the text of the skills. Or
leave out the agent and use `leinwand show` in your own scripts. Leinwand is an independent project, not made or endorsed
by Anthropic.

## Try it without installing

A clone is enough, there is nothing to build and nothing to download:

```bash
git clone https://github.com/tobstarr/leinwand && cd leinwand
python3 -m leinwand serve --open
```

And from a second terminal in the same folder:

```bash
python3 -m leinwand show examples/agents.html
python3 -m leinwand draft examples/mail.txt
python3 -m leinwand close
python3 -m leinwand show examples/weekend.html
```

## Commands

| | |
|---|---|
| `leinwand serve` | Run the server on `http://127.0.0.1:8765/`. `--open` opens the browser, `--listen HOST:PORT` changes the address. |
| `leinwand show page.html` | Show a file on every display. |
| `leinwand show folder/` | Show the `index.html` in a folder, with the images, styles and fonts next to it. |
| `… \| leinwand show -` | Show HTML from stdin. |
| `leinwand show https://…` | Show a web site in full screen. Some sites forbid being embedded, then it says so. |
| `leinwand show --overlay …` | Open it in a window above the page. It closes by itself after 30 minutes, or after `--for 90s`, `10m`, `2h`; `--for 0` keeps it. `--size modal` makes it a small window, as high as its content. |
| `leinwand draft mail.txt` | Show the draft of a mail with the changes since the last time. Takes `--for` and `--size` too; `--fresh` marks nothing, `--print` only prints the HTML. |
| `leinwand close` | Close the overlay. |
| `leinwand status` | What is shown, and how many displays are connected. |
| `leinwand screenshot [page.html]` | Render to a PNG, with a page as a preview that no display shows. Takes `--overlay`, `--size`, `--window 1920x1080` and `-o file.png`. Needs Chrome or Chromium. |

Pages are copied to `~/.local/state/leinwand` (`LEINWAND_DIR` or `leinwand --dir` for another place); the last few are
kept. A second folder and port give you a second, independent Leinwand.

`leinwand screenshot` uses the first installed browser that starts, `LEINWAND_BROWSER` picks another. Newer versions of
Ubuntu stop Chromium builds they do not know from using their sandbox, then it says so; Google Chrome works there.

A draft is a text file with a few header lines, an empty line and the text, one line per paragraph, see
[`examples/mail.txt`](examples/mail.txt).

### Writing pages

Any HTML works. Three things are there to help:

- `<meta name="leinwand-fit" content="1600">` lays out the page 1600 pixels wide and zooms it to the width of each
  screen. A page that is too tall shrinks, to 80 % at most; `content="1600 0.5"` allows 50 %. In such a page,
  `var(--leinwand-height, 100vh)` is the height of the screen.
- Elements with an `id` are recognized when they move, so a list can be reordered without being rebuilt.
- A page with JavaScript of its own is reloaded when it changes. Mark a script `data-leinwand-keep` if it only has to
  run once, like a clock: then the page is still updated in place.

## More screens

Every browser that has the page open is a display, and all of them show the same. To reach the server from other
devices it has to listen on your network:

```bash
leinwand serve --listen 0.0.0.0:8765     # read “Security” first
```

Then open `http://<address of that machine>:8765/` on the other devices.

The server only reads local files, so `leinwand show` runs on the machine that serves. From somewhere else, ssh does it:

```bash
ssh server .local/bin/leinwand show - < page.html
```

[`contrib/leinwand.service`](contrib/leinwand.service) keeps the server running on Linux with systemd.

### Raspberry Pi as a display

A Pi behind the TV can boot straight into the Leinwand, without a desktop. On Raspberry Pi OS Lite:

```bash
git clone https://github.com/tobstarr/leinwand && cd leinwand
sudo pi/install.sh http://192.168.1.10:8765/     # the address of your server
```

This installs [cage](https://github.com/cage-kiosk/cage), which shows a single application in full screen, and
[cog](https://github.com/Igalia/cog), a small WebKit browser, plus a systemd service that starts them on the console.
The screen waits until the server answers and reconnects after an outage. Run it again to change the address, or with
`--uninstall` to get the console back.

The server can also run on the Pi itself. Install `leinwand` there (`sudo apt install pipx git`, then the `pipx`
command above), set up [`contrib/leinwand.service`](contrib/leinwand.service), and use
`sudo pi/install.sh http://127.0.0.1:8765/`.

**What is tested:** cage and cog with this kind of service run on a Pi 3B+ with Raspbian 12 (bookworm), showing a
server on another machine. The install script here is a generalized version of that setup. So far it has only been
tried in a Debian 12 container, not on a real Pi. Other models, other releases and the server on the Pi itself are
untested. Reports are welcome.

It turns out to be great for indoor cycling: a Pi on the TV in front of the trainer, both hands on the bars, and you
just say what you want to see.

## How it works

`leinwand show` copies your page into a folder and then replaces one small JSON file that points to it. The server looks
at that file and tells every open browser about a change over
[Server-Sent Events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events). The browser fetches the new
page and merges it into the old one with [idiomorph](https://github.com/bigskysoftware/idiomorph), so whatever stayed
the same is not touched. Images and styles are loaded again only if the file changed. The overlay is an iframe above
the page and is updated in the same way.

It is a few hundred lines of Python from the standard library and some JavaScript, without a build step or a database.

## Security

- **There is no login.** Whoever can open the address sees what you show. The default is `127.0.0.1`, which only your
  own machine can reach.
- With `--listen 0.0.0.0:8765` everyone in your network can look. Do this only in a network you trust, such as your
  home or a VPN, and never directly on the internet. For anything else, leave the server on localhost and put a
  reverse proxy with HTTPS and a login in front of it, with `leinwand serve --allow-host wall.example.com`.
- Displays can only look. The server accepts no changes over HTTP; that takes a shell on the machine.
- On localhost, requests for other host names are refused, so a web site you visit cannot read the page through DNS
  rebinding.
- Pages are ordinary web pages and their scripts run in the browsers of your displays. Show only what you trust, and
  think about who else can see the screen.

## Development

```bash
uvx ruff check .
python3 -m unittest discover -s tests -t .
uv run --no-project --with playwright python -m unittest tests.test_browser     # in Chromium and WebKit
```

The last one needs the browsers once: `uvx playwright install chromium webkit`. Without playwright those tests are
skipped.

## License

[MIT](LICENSE). Includes idiomorph, under the [Zero-Clause BSD license](leinwand/static/idiomorph.LICENSE).
