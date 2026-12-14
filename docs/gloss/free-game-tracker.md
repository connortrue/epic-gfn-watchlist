# Gloss pass — free game tracker (T-231), third read

Source: `connortrue/epic-gfn-watchlist`, branch `freebuff/5bb459135b1058e429f2d8c8` at `23f5da6`
("Say what ends, fix the label line, and count only games"). The page is built by
`epic-gfn-watchlist/build_site.py` (151 lines) from `epic-gfn-watchlist/freetracker/render.py` (410 lines).
`main` does not carry these files; the page lives only on that branch.
Read only. I changed nothing.

What I looked at: the page at 390 px, its type sizes, its two colour signals, and its tap targets. My two earlier passes fixed the words; this one is about the screen.

Would a person reading this cold do the right thing without asking? **Yes, in the words. No, in two places on a phone.**

## Findings

### T-01 The label line under each game is 13.8 px
- File and line: `freetracker/render.py:83-87` (`.meta` at `font-size: 0.86rem`) and `freetracker/render.py:90` (`.src`, the third-party label, at `0.76rem`).
- The change I would make: `.meta` to `0.95rem` and `.src` to `0.85rem`. The label line carries the service, the "under a week" flag and the third-party note, so it is not decoration and it should not be the smallest thing on the card.
- Owner: Tracker lane. Wording and size only.

### T-02 One 4 px border carries two meanings, and the second one wins
- File and line: `freetracker/render.py:62-66`: `.row.urgent` (warn), `.row.gone` (bad), `.row.ranked` (accent), then `.row.urgent.ranked` (warn again). A ranked row that is urgent shows warn, so the rank colour is lost; a gone ranked row keeps the accent border of `.ranked`, because `.gone` is written before it and the later rule wins on equal weight.
- The change I would make: keep the number badge as the rank signal (`.rank` already has its own colour at `render.py:75-82`) and let the border mean only urgent or gone. One signal per channel, and then no row can show two answers.
- Owner: Tracker lane.

### T-03 The tap target is the title text only
- File and line: `freetracker/render.py:126-131` (`row_html`: the `a.title` inside the deadline sentence) and `freetracker/render.py:56-62` (`.row`, padding 10/12, margin-bottom 6).
- The change I would make: make the whole row a link (`<a>` around the `li` content) or give `.title` `display:inline-block; padding:6px 0`. A thumb aiming at a two-word title inside a 1rem sentence misses, and there is nothing else to press.
- Owner: Tracker lane.

### T-04 The footer is 12.8 px
- File and line: `freetracker/render.py:110-111` (`footer`, `0.8rem`, muted) and `render.py:31` (`.hint` at `0.86rem`).
- The change I would make: `0.9rem` for both. The footer says the dates are never guessed, which is the page's promise, and it is the smallest line on the page.
- Owner: Tracker lane.

## What I did not touch
- No date, no ordering rule and no verdict changes. `promises.py` decides what is true; I only touched how it is printed.
- The stacked sources table at 34rem (`render.py:103-116`) is right as it is and I left it.
- Not seen in a browser this pass. Sizes come from the stylesheet, not from a screenshot.
