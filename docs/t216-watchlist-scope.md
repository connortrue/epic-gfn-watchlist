# T-216 scope: the four watchlist scripts

Checked 27 December 2026. This note covers `watchlist.py`, `weekly.py`,
`cloud_watchlist.py` and `weekly_cloud.py` in `epic-gfn-watchlist/`.

The old four scripts stay as they are until Connor retires them, and the new
watcher runs beside them.

## The scope problem in one line

All four scripts answer: "Can I play this free game on a cloud service?"
Connor now wants: "Can I claim or redeem this game to my accounts?" Those are
different questions. A game can be free to keep on Epic and still fail every
GFN check.

## What each script does

| Script | What it does | Where it overlaps | Dead weight for the new goal |
|---|---|---|---|
| `watchlist.py` | Reads Epic's current and upcoming PC free games. Checks each title against the GeForce NOW (GFN) catalog and an optional owned list. Prints `CLAIM`, `OWNED`, `NOT FOR GFN` or `SKIP`. `--links` prints claim links without the GFN check. | Epic free-game parsing and GFN verdicts are used by `weekly.py` and `cloud_watchlist.py`. | The GFN-only verdict and default hiding of non-GFN games. The file stays as a shared library because other modules import it. |
| `weekly.py` | One weekly digest for Epic and GOG freebies, checked only against GFN. Buckets: `CLAIM NOW`, `WORTH GRABBING`, `ALREADY YOURS`, `COULD NOT CHECK`, `IGNORED`. Has its own weekly `--if-due` stamp and grace period. | Repeats Epic and GOG collection and GFN checks already in `cloud_watchlist.py`. | The weekly cadence, second scheduler and GFN-only bucket order. |
| `cloud_watchlist.py` | Checks Epic weekly freebies, off-rotation Epic 100%-off deals and GOG freebies against GFN, Luna, Xbox Cloud Gaming, Boosteroid, Blacknut and a cloud-PC rule. Buckets: `CLAIM NOW`, `WORTH CLAIMING`, `ON A SUBSCRIPTION`, `ALREADY YOURS`, `CHECK SUPPORT`, `UPCOMING`, `NOWHERE`. | Contains all earlier checks and adds Epic deals and other cloud services. | The cloud compatibility matrix, `--have`, `--services`, and `NOWHERE`. The Epic, Epic-deals and GOG collectors are still useful. |
| `weekly_cloud.py` | A thin wrapper around `cloud_watchlist.py` that adds `--wait`, `--if-due` and its own `.last_cloud_run` stamp. The repo schedule runs it Monday at 08:15 Central. | Duplicates the scheduler pattern in `weekly.py`; adds no store source or new check. | The entire script as a separate command. |

`gog_watchlist.py` and `epic_deals.py` are supporting collectors, not separate
daily commands. `parse_receipts.py` and `audit_epic_library.py` build an owned
list; they do not watch offers.

## What `SKIP` means

In `watchlist.py`, `SKIP` is the GFN-only rejection bucket. It means the GFN
check did not find a claimable game: no GFN catalog entry, GFN status is not
`Available`, or the game is an unrevealed "Mystery Game" with no title to look
up. It does not mean the game is paid, already owned, or not redeemable.

That is why the 27 December run called UNBEATABLE a `SKIP`: the GFN page lookup
failed, so it did not pass the GFN filter. The game was still free to claim.
A GFN page that cannot be read is not evidence that a game is absent; the newer
code path reports that as `UNKNOWN`.

## What `CHECK SUPPORT` means

In `cloud_watchlist.py`, `CHECK SUPPORT` means the evidence is incomplete. It
is not a "no" and it is not a claim bucket. It covers cases such as:

- GFN support or membership tier could not be read.
- Boosteroid lists the title, but the claiming store version is not verified.
- Xbox lists the title in PC Game Pass, but cloud streaming is not verified.
- A selected cloud catalog failed to load, or the cloud-PC rule is conditional.

## What I would retire, not delete yet

1. **Retire `weekly.py` and `weekly_cloud.py`** as separate commands and
   schedules. Both repeat work; `weekly_cloud.py` adds only a wrapper.
2. **Retire the GFN-only default view of `watchlist.py`.** Keep its reusable
   functions and claim-link helper because other modules import them.
3. **Retire `cloud_watchlist.py`'s cloud matrix as the main view** after the
   new watcher is live. Keep `gog_watchlist.py` and `epic_deals.py` as source
   modules, and keep the cloud check as an optional diagnostic if Connor still
   wants a "where can I play it" view.

Do not delete any old script in this change. The daily run and the 08:35 email
stay on until the replacement is tested and Connor says to switch.
