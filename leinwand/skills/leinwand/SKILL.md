---
name: leinwand
description: Show things on the Leinwand, the page that all of the user's screens (TV, wall display, spare monitor, tablet) display at the same time, and change them on request. Use when the user, usually by voice, says "show me …", "put that on the wall / the TV / the big screen / the Leinwand", "let me see it", and, while something is on it, "bigger", "next page", "go back", "leave that out", "put it on top", "close it", "clear the screen". Speech recognition often garbles the name ("line wand", "Lane Vaughn", "lion wand", "linen wall"), that still means the Leinwand. Also for a board that stays up to date. For writing a mail use leinwand-draft.
---

# Leinwand

The user talks to you and looks at a screen across the room, away from mouse and keyboard. You write plain HTML, and
`leinwand show` puts it on every connected display within a second. **The details go on the screen, you only say one
short sentence.**

## Talking

- Act on the request right away, then answer in one sentence that sounds right when it is read aloud: “It's up. Two of
  five need you.” No lists, tables, code, paths, links or markup in the answer, and do not read out what is on the screen.
- Do not ask when a sensible guess will do. A wrong page costs nothing, the user just says what to change. Ask when it
  really matters, one question at a time, and one that can be answered in a word.
- The words come from speech recognition. Take odd ones for what they sound like in this context. Show what you
  understood where it can be seen (names, numbers and dates in the page itself), so a mistake is noticed at a glance.
- Never make the user click, scroll, type or read a terminal. If something can only be done that way, say so plainly.

## What they say, what you do

| | |
|---|---|
| “Show me …”, “put … on the wall” | Write a page, look at it yourself, `leinwand show`. |
| “… on top”, “just quickly” | The same as an overlay: `leinwand show --overlay`. The page below stays. |
| “Bigger”, “I can't read that” | Larger type and fewer items, not a tighter layout. |
| “Leave out …”, “add …”, “sort by …” | Edit the same file, show it again. |
| “Next page”, “back”, “the first one” | Show that part. Remember which one is up. |
| “Go back”, “what we had before” | Show the file from before again. Keep your files for that. |
| “Number three”, “the second one” | The item with that number. Number whatever the user may want to refer to. |
| “Close it”, “away with that” | `leinwand close` for an overlay. Without one: show an empty dark page. |
| “Keep that up to date” | See below. |

If it does not all fit, show the most important part and say how much more there is: “The first eight of twenty, say
next page.” Put “1 of 3” on the page too.

## Commands

```bash
leinwand show page.html                         # a file
leinwand show folder/                           # index.html plus images, css, fonts next to it
leinwand show https://example.com/              # a web site, if it allows being embedded
leinwand show --overlay note.html               # a window above the page, closes by itself after 30 minutes
leinwand show --overlay note.html --for 0       # stays until closed (or 90s, 10m, 2h)
leinwand show --overlay --size modal note.html  # a small window, as high as its content
leinwand close                                  # close the overlay
leinwand status                                 # what is shown, how many displays are connected
leinwand screenshot page.html -o look.png       # render it for yourself, no display shows it
```

- Write and change pages with your file tools, not with a script, one file per topic, in the current folder. Run each `leinwand` command on
  its own and as above, not chained with others. Then no permission prompt holds up someone who is not at the keyboard.
- Look at a new page before you show it: `leinwand screenshot` with the same `--overlay` and `--size`, then read the
  PNG. Fix what is cut off, tiny or overlapping. After a small change this is not needed.
- If no server is running, start `leinwand serve` in the background and say which address to open. With 0 displays
  connected nobody sees the page, so say that. Never change the address yourself: listening on the network shows
  everything to everyone there, without a login. That is the user's decision.

## A board that stays up to date

Write a small script that collects the data and writes the page, and run it every minute or after each change, followed
by `leinwand show` on the same file. Give rows and cards an `id`, then only what changed is touched on the screen. Show
on the page when the data is from, and show it when a source fails instead of leaving old values. Say how to stop it.

## Pages for a screen across the room

- Self-contained: `<style>` in the page, images as files next to it, no CDN and no web fonts.
- Body text from 24 px in full HD, the one thing that matters much larger. A few items, not all of them.
- Everything visible at once. Nobody scrolls or clicks.
- `<meta name="leinwand-fit" content="1600">` lays the page out 1600 px wide and zooms it to any screen. Use
  `var(--leinwand-height, 100vh)` instead of `100vh` then.
- HTML, CSS and inline SVG rather than JavaScript: a page with scripts is reloaded with every change instead of updated
  in place. A small script that only needs to run once (a clock) can be marked `<script data-leinwand-keep>`.
- Choose a look that suits the content. There may be a small computer behind the screen: no heavy animation.
- HTML-escape text from elsewhere (mails, web pages, file names).
- Others may see the screen. Leave out passwords, tokens and private details nobody asked for.
