# Epic freebie → cloud gaming watchlist

Every Thursday Epic gives away one or two games. Most of them are useless on
GeForce NOW, because **GFN support is per-title *and* per-store**: a game can be
fully supported but listed Steam-only, in which case claiming it on Epic does
nothing at all.

This script answers one question each week: *which freebies will actually show
up in my GFN library?*

It now also answers the wider question, because GeForce NOW is not the only way
to play: *where can I actually play this freebie?* See **Multi-service check**
below. `watchlist.py` and `weekly.py` are unchanged; the multi-service check
is new code (`cloud_watchlist.py`, `clouds.py`, `epic_deals.py`,
`weekly_cloud.py`) on top of them.

## Run it

```bash
python3 watchlist.py
```

No dependencies, no API keys. Python 3.8+.

Output looks like (the `COMING UP` block is trimmed; a real run lists every current and
upcoming freebie):

```
Epic freebie watchlist -- 2026-12-04
GFN catalog: 6,424 titles
Owned library: not loaded (pass --owned PATH, or drop epic-games.csv here)

*** PLAYABLE ON GFN: Eternal Threads, Ghostrunner 2 (pass --owned to confirm which are new)

FREE RIGHT NOW
----------------------------------------------------------------------------------------------------
Strange Antiquities                    2026-12-10              NOT FOR GFN GFN lists Steam only -- Epic claim won't appear
    store: Steam | tier: Premium required | verified: 4 Dec 2026

COMING UP
----------------------------------------------------------------------------------------------------
Eternal Threads                        2026-12-10 -> 2027-01-07 CLAIM       streams on GFN via Epic; pass --owned to confirm it is new
    store: Epic, Steam | tier: Free tier | verified: 4 Dec 2026
Mystery Game 1 - Holiday Sale 2026     2026-12-10 -> 2026-12-17 SKIP        title not revealed yet -- no title to compare
    store: - | tier: - | verified: -
```

Other modes:

```bash
python3 watchlist.py --json    # feed it to something else
python3 watchlist.py --all     # don't hide the SKIP rows
```

## Check what you already own

Once you have an Epic export (see `audit_epic_library.py`, or `legendary list-games --csv`), pass it in and the watchlist stops recommending games you already have:

```bash
python3 watchlist.py --owned epic-games.csv
```

It also auto-detects `owned.txt`, `epic-games.csv`, `legendary.csv` or `library.csv` sitting next to the script, so the flag is optional once the file exists. Plain text (one title per line) works as well as CSV — `owned.example.txt` shows the format.

Ownership is matched on the same normalised slugs used for the catalog, so `Ghostrunner 2`, `Ghostrunner 2: Standard Edition` and an apostrophe-heavy title like `Sorry We're Closed` all resolve correctly.

An owned freebie still gets checked against GFN, because the useful question changes from *should I claim this* to *can I play the copy I already have*:

```
Ghostrunner 2              2026-12-10 -> 2027-01-07 OWNED       already yours and playable on GFN
    store: Epic, Steam | tier: Free tier | verified: 3 Nov 2026
```

### Where the owned list comes from

Epic emails a "Your Epic Games Receipt" for every redemption, free ones included,
with `TOTAL: $0.00 USD` and a line per game. So the mailbox already holds the
record — no Epic login or library export needed.

Two ways to use it:

**One title at a time (fastest).** Search your mail for a receipt containing the
title. A hit means you already own it. This is how the Ghostrunner 2 entry above
was caught: a 26 Dec 2024 receipt mentions the game, so it is already in the
library even though it is advertised as an upcoming freebie.

**The whole list (durable).** Open a receipt's "view in browser" link, save it
(Google Takeout's `.eml` exports work too), and parse the pile:

```bash
python3 parse_receipts.py --dir ~/epic-receipts > owned.txt
python3 watchlist.py            # picked up automatically
```

Name it `owned.txt` and no flag is needed — it is one of the auto-detected
filenames. Both list formats accept `#` comment lines, so a file can record
where each title came from:

`owned.txt` is in `.gitignore` and stays on your machine. It is your library, so
it has no business in a public repository; `owned.example.txt` is the committed
template that shows the format.

The parser keeps `$0.00` receipts, drops paid ones unless you pass
`--include-paid`, reads either rendered text or raw HTML, and collapses the
duplicate rows Epic writes when a game has several editions (`Home - A Unique
Horror Adventure` appears three times in one receipt). Files with no order block
are reported and skipped rather than guessed at.

## What the verdicts mean

| Verdict | Meaning |
|---|---|
| `CLAIM` | On GFN, **and** Epic is a listed store. Claim it and it appears in your library. With `--owned`, also known to be new to you; without a library it asks for one rather than guessing. |
| `OWNED` | Already in your Epic library. Nothing to claim; the note says whether that copy streams. |
| `NOT FOR GFN` | On GFN, but Steam/other-store only. An Epic claim is dead weight. |
| `SKIP` | Not in the GFN catalog at all (and not owned), or an unannounced giveaway whose title Epic has not revealed yet. |

Epic hides its holiday giveaways behind placeholder titles (`Mystery Game 1 - Holiday Sale 2026`).
Those rows read `title not revealed yet -- no title to compare`, not `no GFN entry`, because there
is nothing to look up until Epic names the game.

## Claim without Reddit

Waiting for someone to comment a link is a race you don't have to run — the store URLs come from Epic's own feed:

```bash
python3 watchlist.py --links
```

About 0.2s, no GFN lookup. It prints the direct `/p/...` page for each current and upcoming freebie, falling back to a store search for the titles whose API slug is a bare hash (`Sorry We're Closed` is one).

To have it fire at the rotation rather than whenever you remember:

```bash
python3 watchlist.py --wait --links
```

That sleeps until the next Thursday 11:00 US Eastern plus a 90-second grace period, then prints. The time is resolved through `America/New_York` rather than hardcoded, because 11:00 ET is 15:00 UTC under daylight time and 16:00 UTC in winter — picking one constant is wrong for half the year. (10am Central is the faithful conversion of 11am Eastern year-round, so your current habit is already at the right hour.)

Cron alternative for a machine that stays on:

```bash
# Thursdays, just after the switch and again that evening (times are your
# machine's local zone -- cron does not know about Eastern)
5 11,17 * * 4  cd ~/epic-gfn-watchlist && python3 watchlist.py --links
```

Scope worth knowing: this feed carries **PC** freebies only. Epic's Android and iOS free games are separate claim items and don't appear in `freeGamesPromotions`, which is why third-party "everything at once" links sometimes list more rows than this does.

## Free game tracker page

One page for free and included games across five services, built for a phone:

```bash
python3 fetch_free_games.py     # network: writes data/free-games.json
python3 build_site.py           # no network: writes site/index.html
```

Two steps on purpose. A schedule runs only the first one; the second never
fetches, so a build is repeatable and a failed source still produces a page.
The output is one static HTML file with inline CSS and no JavaScript, no login
and no keys.

What the page shows, top to bottom. The cut is structural: everything with a
deadline first, then one compact block for everything that never expires.

1. **What to play this week**, one sentence built from the play order.
2. **Your play order**, from `data/my-list.txt`, soonest first.
3. **Also leaving**, every other game with a deadline, soonest first, with the
   ones that already left at the end.
4. **No end date**, every game that never expires, as one compact line per
   service (name and count, then the titles). It is a list, not a card each.
5. **Where these dates come from**, one line per source.

A game with a deadline gets a sentence, then one line of labels under it. The
sentence holds the year, how many days are left and what it costs:

```
Time on Frog Island · leaves 15 Dec 2026, 3 days left, included with Prime
Amazon Luna   under a week   third party · GameScriptions, 1 Dec 2026
```

**What ends is not always the game.** Luna removes a game from its catalogue, so
it `leaves`. Epic and PlayStation Plus only close the window to claim a game,
and a copy already claimed stays, so those rows read `claim by 4 Jan 2027` and
the label line says `yours once claimed` or `stays while you subscribe`. A claim
window that has closed reads `claim closed 1 Dec 2026`, never `left`.

The label line is fixed. The service name comes first, with no separator after
it, and every label is one unbroken unit: the publisher and date of a
third-party source, and the under-a-week flag. A long label moves to the next
row as a whole, so a line never ends with a separator and a flag never splits
between its words. A game that is not free yet reads
`free from 18 Dec 2026, starts in 6 days`, never "leaves". There is no build
timestamp on the page, and the page never says "unknown": a game with no end
date is in the no-end list, and the reasons live in the sources table.

### Sources, and how much to trust each date

| Service | Read from | The date is |
|---|---|---|
| Amazon Luna | the monthly Luna post on amazongamestudios.com, plus **two third-party sources** for leaving dates: `data/luna-leaving.csv` (hand-recorded) and the GameScriptions Luna Standard catalogue | **additions only** from Amazon: it states which games join Prime and never states when one leaves. Every Luna end date is therefore third-party, ranked lowest, and labelled with which third party said it |
| Xbox Cloud | xbox.com/play/free-to-play, then Microsoft's displaycatalog for the titles | **no end date exists**: free-to-play games have none, so they sit in the no-end list by design |
| PlayStation Plus | the PlayStation.Blog PS Plus feed | **published** by Sony: first day to last day of the monthly window |
| Epic | Epic's `freeGamesPromotions` feed | **published** by Epic, per giveaway |
| Steam | Steam store search, then each store page | **published** by Steam: "Free to keep when you get it before <date>" |

The rule is the same everywhere: a date that no source states is left out, and
the game moves to the no-end list, never given a guessed date.

### Luna leaving dates: two third parties, both labelled

Amazon publishes no leaving date for Luna Standard, so every Luna end date
comes from a third party. There are two sources:

1. **`data/luna-leaving.csv`** — a hand record. Edit it when you see a leaving
date in the Luna app or in a tracker you trust, and put where you saw it in the
`source` column. The `leaving` column takes `2026-12-20` for a day, or
`2027-01` when only the month is known, which the page shows as a month promise.
2. **The GameScriptions tracker** (`gamescriptions.com/subscription/service/luna_standard`)
— read on every fetch. It dates only the games it lists as leaving, and in the
build shown here that was 4 titles, all of which agreed with the CSV.

Every promise carries `origin: "third-party"` and a `label` naming which third
party it was. On the page each such row shows a `third party · <name>` tag, so
nobody can mistake it for a date Amazon published.

**When the two disagree, nothing is chosen quietly.** Both dates are kept: the
provider's date sits on the promise, the other sits under `others`, and the row
shows a box naming each source and its date. The earlier date sets the play
order, and the page says so: a game that leaves sooner is the one that can be
missed.

A game the tracker lists with no date stays in the no-end list, and the data
records why in its own words: `The GameScriptions tracker lists this game with
no leaving date either.` That is how the 8 December arrivals read. The tracker
cannot date them because it has no date for them, and the page never fills the
gap with a guess. If the tracker later lists one of them as leaving, the date
arrives on its own and the CSV needs no edit.

### What is not a free game

These are dropped before a row is built, because none is a game to play:

- an Epic `Mystery Game` slot, a placeholder for a title Epic has not named;
- any Steam free-to-keep **pack** (DLC, a costume, a starter pack);
- an Xbox demo, free trial, friend's pass, starter pack or edition, bundle,
  expansion, free access item or add-on pack;
- a second Xbox entry for the same game (a console edition each), and the
  Fortnite, DC Universe Online and Enlisted families, which Microsoft lists
  more than once.

The count in the no-end block is printed after this cleaning, so it counts
games, not catalogue entries. The Xbox source line records how many were left
out and how many were the same game twice. Steam is
empty most weeks for that reason: the free-to-keep promotions that appear are
usually packs, and the page says so in the sources table.

### Your list, and the order

`data/my-list.txt` is one title per line, `#` for comments. Matching ignores
case, punctuation and a leading "The", so a store's spelling of a game joins to
your spelling. Rows sort by what runs out first, then by month-only promises,
then by unknown. An empty list is not an error: the section says so.

### When a source fails, or needs a key

A failed fetch keeps the last good rows from `data/free-games.json`, and those
rows are marked stale with the date of the last good read. A source that would
need a token declares `token_env` in `freetracker/sources.py`; when the variable
is missing the source is skipped and the same stale rule applies. No source
needs a key today.

### Tests

```bash
python3 -m unittest -v test_freetracker
```

78 offline tests: date and month parsing including the year rollover, the
under-a-week boundary (six days, not seven), the sort order, the week sentence,
the Luna and PlayStation parsers, the Xbox edition collapse, the Steam search
parser, the placeholder and pack rules, the cleaning of the Xbox list (a demo,
a trial, a pass, a pack and a bundle are not games; one game listed twice is one
line; a sequel is not folded), and the page itself: one sentence per deadline
with year, days and cost, the fixed label line (service first, no separator,
nowrap labels, publisher and date of a third-party source), `claim by` for Epic
and Plus with the clause that a claimed copy stays, `leaves` for Luna only, the
compact no-end block, no "unknown" and no timestamp, the not-yet-free wording,
a source with no rows saying why, escape, stale marker).

14 of them cover the third-party Luna path: the tracker parser (a dated card
and an undated one), the edition join that stops one game becoming two, a
tracker date filling an unknown row, two sources agreeing, **two sources
disagreeing with both dates and both labels kept**, a tracker entry with no
date, and the `third party · <name>` tag on the page.

## Tests

```bash
python3 -m unittest -v test_toolkit
python3 -m unittest -v test_cloud
```

63 offline tests in total (30 in `test_toolkit`, 33 in `test_cloud`), stdlib
`unittest` only — no network, no fixture files, runs in under a second. The
toolkit tests cover the three places a manual run cannot reach:

- **The GOG giveaway branch.** It only fires while a 100%-off promotion is live, so in practice it had never executed.
- **Slug matching.** The `SOLAS 128` → `2` and `Dungeon Drafters` → `raft` false positives that forced strict matching in the first place.
- **Store parsing**, including `NVIDIA Bundle` titles, which used to report as "no store listed" when they are simply not claimable via Epic or GOG.

The cloud tests cover the new code: the CloudBase and Cloud Dosage list parsers
(game cards only, section headings excluded), the displaycatalog title lookup,
the Epic 100%-off deals filter (live base games only, never editions, add-ons
or expired windows), the GraphQL pagination rule (the endpoint caps a page at
40 no matter what count is asked for, so the scan advances by the batch
actually returned), the deal dedupe (a game in both the rotation feed and the
deals list is shown once), the bucketing, and the cloud-PC rule.

One known limitation is documented rather than tested: status is matched against flattened page text, so a title that itself contains a status word can win over the real badge. That is harmless because only the exact value `Available` can enable a `CLAIM` — every misparse resolves to a not-playable status.

## One combined weekly run

Both stores, one command, one digest:

```bash
python3 weekly.py
```

```
WEEKLY DIGEST -- Wednesday 04 November 2026
GFN catalog: 6,247 titles | owned library: 4 titles

CLAIM NOW -- free and streams on the Chromebook (0)
  nothing today

WORTH GRABBING, NO DEADLINE (0)
  nothing today

ALREADY YOURS (1)
  [Epic] Ghostrunner 2   OWNED   ends 2026-11-05
```

It sorts into four buckets, in the order that matters: **claim now** (free and expiring), **worth grabbing** (free with no deadline), **already yours**, and **ignored** (on a store GFN doesn't list for that title, hidden unless `--all`).

Both feeds are checked against one catalog load, and if one store's endpoint is down the other still prints — you get a `PARTIAL RUN` banner instead of a traceback. Flags: `--links`, `--json`, `--all`, `--owned`, `--refresh`, `--include-demos`, `--wait` (sleep until the Thursday rotation).

### Making it run itself

One command installs the schedule:

```bash
./install_cron.sh
```

It deliberately does **not** schedule "Thursday at 11:00". A laptop asleep at
11am would simply miss the week, and a fixed local hour drifts against Eastern
time at every daylight-saving change. Instead it schedules a daily check plus one
at boot, and `weekly.py --if-due` decides whether anything is actually due: once
per Epic rotation, never twice for the same week, and never before the feed has
caught up (there is a 15-minute grace after 11:00 Eastern, otherwise an 11:01 run
logs last week's games and marks the week done).

Each run appends to `weekly.log` with a timestamp and its exit status, so
`tail -n 40 weekly.log` shows you Thursday's digest whenever you look. A failed
or `PARTIAL RUN` week is not marked done, so the next day retries it.

```bash
./run_weekly.sh              # run only if a rotation is unhandled
./run_weekly.sh --force      # run now anyway
./install_cron.sh --show     # what is scheduled
./install_cron.sh --remove   # undo it
```

The installer prefers `crontab`, falls back to a systemd user timer (which
survives sleep via `Persistent=true`), and tells you the one-line `apt install
cron` if a ChromeOS container has neither. Re-running it replaces the entries
rather than duplicating them.

## Multi-service check

GeForce NOW is not the only way to play, and a GFN-only lens says "nothing
today" in weeks when free games are still worth claiming. `cloud_watchlist.py`
checks each week's Epic freebies, the off-rotation 100%-off Epic deals, and the
GOG giveaways against every cloud service the tool can load real data for:

```bash
python3 cloud_watchlist.py
```

```
Free games vs every way to play -- 2026-11-27
You have: gfn-free
  Amazon Luna: 90 titles (cloudbase.gg/luna-games/)
  Boosteroid: 1801 titles (cloudbase.gg/boosteroid-games/)
  Blacknut: 1058 titles (clouddosage.com gamelists)
  Xbox Cloud Gaming: 515 titles (catalog.gamepass.com (Game Pass list))

CLAIM NOW -- streams on a service you have
  [Epic] Eternal Threads      GFN:CLAIM(free) | Luna:- | Xbox:- | Boost:- | Blacknut:-

WORTH CLAIMING -- streams on a service you don't have yet
  [Epic] Bread and Fred       GFN:SKIP | Luna:- | Xbox:- | Boost:YES | Blacknut:-
```

Buckets, in order: **CLAIM NOW** (the claim unlocks play on a service you
already have), **WORTH CLAIMING** (the claim unlocks play on a service you
don't have yet, GFN Premium or Boosteroid), **ON A SUBSCRIPTION** (already
playable on Luna / Xbox Cloud / Blacknut, so the claim is optional), **ALREADY
YOURS**, and **NOWHERE** (not playable on any tracked service). Every row
carries a per-service matrix, and `--json` carries the whole thing
machine-readable. Flags: `--all`, `--links`, `--json`, `--owned`, `--refresh`,
`--include-demos`, plus `--have` and `--services` (below).

### Services and where their data comes from

| Service | Source | What the tool knows | Cost to play |
|---|---|---|---|
| GeForce NOW | gfndb.info (sitemap + per-game pages) | Per-title and per-store, tier, verified date | Free tier or Premium |
| Amazon Luna | cloudbase.gg list pages | Membership only (per-game plan is on the game's page, not the list) | Standard included with Prime; Premium extra |
| Xbox Cloud Gaming | catalog.gamepass.com sigls v2 + displaycatalog, no auth | Game Pass list only (515 titles), **not** the full "stream your own games" list | Needs Game Pass Ultimate for cloud streaming |
| Boosteroid | cloudbase.gg list pages | Membership only; confirm which store version on the game's page | Paid plans |
| Blacknut | clouddosage.com gamelists | Membership only | Paid subscription |
| Shadow / airgpu / CloudDeck | Rule, no catalog | Any PC game you own works, a few anti-cheat titles aside | Paid plans |

No service has a public API except the Xbox Game Pass catalog, so Luna,
Boosteroid and Blacknut are read from aggregator list pages (see `SURVEY.md`
for the full survey, including licenses). A service whose catalog cannot be
loaded is marked **UNKNOWN** for the run, never guessed at, and the digest says
so. All catalogs are cached 12 hours in `.cache/`, like the GFN catalog.

Two store rules carry over. Boosteroid does not carry GOG games, so a GOG claim
never counts for Boosteroid (it shows `n/a`). And on a subscription service
the claiming store is irrelevant: the game is already in the catalog, claim or
no claim, which is why those land in ON A SUBSCRIPTION instead of CLAIM NOW.

### Tell it what you have

```bash
python3 cloud_watchlist.py --have gfn-free,luna
```

`--have` is the set of services you already have access to; it decides which
claims land in CLAIM NOW. The default is `gfn-free` only. Values: `gfn-free`,
`gfn-premium`, `luna`, `xbox`, `boosteroid`, `blacknut`. `--services` limits
which services are checked at all, e.g. `--services gfn,luna,xbox` skips the
heavier Boosteroid and Blacknut loads.

Local play, stated plainly: a Chromebook cannot run PC games locally, and a
PS4 is a different platform, so these freebies only help if they stream
somewhere or you have a PC. The digest prints that, and the cloud-PC note,
every run.

### Off-rotation 100%-off Epic deals

The weekly `freeGamesPromotions` feed only lists the rotating giveaways. It
misses 100%-off store discounts that run on their own schedule. The case that
exposed this: `Contractor: The Clean Up Part II`, free until 2 Dec 2026, which
never appears in the rotation feed. `epic_deals.py` closes the gap with Epic's
own GraphQL endpoint (`store.epicgames.com/graphql`, `Catalog.searchStore`,
undocumented but public and unauthenticated): it pages the on-sale base-game
catalog and keeps only live 100%-off base games. Deals are deduped against the
rotation feed, so a game in both lists (Bread and Fred this week) is shown
once. The endpoint caps a page at 40 elements no matter what count is asked
for, so the scan advances by the batch actually returned. It has returned 403s
behind Cloudflare bot protection in the past, so a failure marks the deals
section UNKNOWN instead of crashing the run.

### Weekly multi-service digest

```bash
python3 weekly_cloud.py
```

Same buckets as `cloud_watchlist.py`, in one digest with its own rotation
stamp (`.last_cloud_run`), so it can be cron'd independently of `weekly.py`.
`--if-due` runs only if a rotation is unhandled; `--wait` sleeps until the
Thursday rotation first. It is **not** wired into the existing cron schedule —
that is a decision for the owner, not this change.

## GOG freebies

GOG is covered too, by a separate script that reuses the same catalog and the same strict matching:

```bash
python3 gog_watchlist.py
```

GOG gives away two different things and the difference matters:

| Kind | How it is detected | Expires? |
|---|---|---|
| **Limited-time giveaway** | base price above zero, final price zero | Yes, usually 48–72 hours |
| **Free to keep** | base price is already zero | No |

Both are claimable, but only the first disappears if you wait, so giveaways are listed first and tagged `[GIVEAWAY]`.

Two practical notes. The GOG free catalog is mostly noise — on 4 Nov 2026 there were 434 free products and 307 were demos, prologues or soundtracks — so those are filtered by title unless you pass `--include-demos`. And GOG's public API no longer honours its own price and discount filters, so the script pages the whole free catalog and classifies locally rather than trusting the query.

Flags mirror the Epic script: `--all` (show titles that aren't useful on GFN), `--links` (store URLs), `--json`, `--owned`, `--refresh`.

Remember the store rule still applies: a GOG freebie only streams if GFN lists **GOG** for that title. A game on GFN via Steam alone will say `NOT FOR GFN` even though it is free on GOG.

Prime Gaming is deliberately not included.

## Fully automatic claiming

Two honest points before the options. Epic publishes no bulk claim-all endpoint — every claim is an authenticated web checkout — and its Terms of Service prohibits using bot software to automate use of the store. No maintained project reports a confirmed ban, but the real failure mode is captcha lockout and Epic trust-loss over your IP, not quiet success forever. A claimer also needs your Epic session sitting on a machine that stays on.

If you still want zero clicks, the two that are actually maintained (as of Nov 2026):

| Tool | Status | Claims |
|---|---|---|
| [claabs/epicgames-freegames-node](https://github.com/claabs/epicgames-freegames-node) | v6.0.0, 25 Oct 2026 — Docker, built-in cron, device-code login, Discord/Telegram/ntfy alerts | PC only |
| [P-Adamiec/Free-Games-Claimer-Remaster](https://github.com/P-Adamiec/Free-Games-Claimer-Remaster) | v1.18, 21 Oct 2026 — Docker, built-in scheduler, `EG_OTP_KEY` handles 2FA | PC + Android + iOS |

Avoid `Revadike/epicgames-freebies-claimer` (openly captcha-broken) and note that `legendary` cannot claim free games at all — it only lists, installs and launches what you already own. Run either tool about once a day, not hourly; hammering the checkout is the fastest way to get challenged.

The script also prints membership tier (`Free tier` vs `Premium required`) and
the catalog's `last verified` date, so a stale entry is visible rather than
assumed correct.

## Run it every Thursday

Epic rotates on Thursdays at 11:00 US Eastern, which is 10:00 Central year-round
because both zones shift together. Rather than hand-write a crontab line -- and
get either the daylight-saving arithmetic or the sleeping-laptop case wrong --
run `./install_cron.sh`, described under **Making it run itself** above. It
schedules the combined `weekly.py` digest, not this script alone.

The per-store variant, if you want it on its own clock:

```
5 12 * * 4 cd /path/to/epic-gfn-watchlist && /usr/bin/python3 watchlist.py >> watchlist.log 2>&1
```

That 12:05 is local noon -- fine on a Central-time box, skewed anywhere else, and
still skipped entirely by a closed lid. If you would rather not do that
arithmetic, let the script wait for the real rotation instead:

```bash
python3 watchlist.py --wait --links >> claim-links.log 2>&1
```

To have the full comparison land in your inbox:

```
5 12 * * 4 cd /path/to/epic-gfn-watchlist && /usr/bin/python3 watchlist.py | mail -s "Epic freebies vs GFN" you@example.com
```

## Notes and caveats

- **Catalog source.** `gfndb.info` — a GeForce NOW-only catalog (~6,200 titles)
  with per-game availability, stores and a verification date. It is fetched from
  the site's sitemap and cached for 12 hours in `.cache/`.
- **Multi-service sources.** Luna and Boosteroid come from cloudbase.gg list
  pages, Blacknut from clouddosage.com gamelists, Xbox Cloud Gaming from the
  public Game Pass catalog API (Game Pass list only, not the full xCloud list),
  and the off-rotation Epic deals from Epic's own GraphQL endpoint. All are
  cached 12 hours. A service that cannot be loaded is marked UNKNOWN, never
  guessed. Full survey, with licenses, in `SURVEY.md`.
- **Matching is strict on purpose.** Exact slug plus a few conservative variants
  only. Loose substring matching previously produced false positives
  (`SOLAS 128` matched a slug called `2`, `Dungeon Drafters` matched `raft`).
  If a title is genuinely on GFN under an odd slug, the script will say
  `not in catalog` — check by hand before trusting a SKIP.
- **Epic's API returns only what is currently promoted**, not your owned
  library. This checks freebies, not purchases.
- Being on this list does not mean a title is playable on your hardware beyond
  the normal GFN limits; Chromebooks cap at 1080p60 unless you're on Ultimate.
