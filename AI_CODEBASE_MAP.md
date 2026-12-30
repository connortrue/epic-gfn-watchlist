# AI codebase map: epic-gfn-watchlist

Read this file first in a fresh chat. Rebuild it from disk after each merge to main.

## Snapshot

- Branch: `main`
- Commit: `a3b1ab5` (2026-12-25T11:35:28-06:00)

## Tech stack

- Python 3.8+ standard library only; no API keys, no third-party packages
- `unittest` offline tests in `epic-gfn-watchlist/`
- Optional cron or systemd user timer via `install_cron.sh`

## Build and test commands

- `cd epic-gfn-watchlist && python3 watchlist.py` — Epic freebies vs GeForce NOW catalog
- `cd epic-gfn-watchlist && python3 weekly.py` — one combined Epic and GOG weekly digest
- `cd epic-gfn-watchlist && python3 cloud_watchlist.py` — freebies vs all cloud services
- `cd epic-gfn-watchlist && python3 weekly_cloud.py` — weekly multi-service digest
- `cd epic-gfn-watchlist && python3 -m unittest -v test_toolkit` — toolkit tests
- `cd epic-gfn-watchlist && python3 -m unittest -v test_cloud` — cloud parser and paging tests
- `cd epic-gfn-watchlist && ./install_cron.sh` — install daily plus boot schedule; `--show`, `--remove`
- `cd epic-gfn-watchlist && ./run_weekly.sh` — run weekly digest only if a rotation is unhandled

## Directory tree

```text
├── AGENTS.md
├── AI_CODEBASE_MAP.md
├── LICENSE
├── epic-gfn-watchlist/
│   ├── README.md
│   ├── SURVEY.md
│   ├── audit_epic_library.py
│   ├── cloud_watchlist.py
│   ├── clouds.py
│   ├── epic_deals.py
│   ├── gog_watchlist.py
│   ├── install_cron.sh
│   ├── owned.example.txt
│   ├── parse_receipts.py
│   ├── run_weekly.sh
│   ├── run_weekly_cloud.sh
│   ├── test_cloud.py
│   ├── test_toolkit.py
│   ├── toolkit_core.py
│   ├── watchlist.py
│   ├── weekly.py
│   └── weekly_cloud.py
└── tools/
    └── ai_codebase_map.py
```

## Entry points and routes

- `epic-gfn-watchlist/watchlist.py` — Epic freebies vs GFN (CLAIM/OWNED/NOT FOR GFN/SKIP)
- `epic-gfn-watchlist/weekly.py` — combined Epic and GOG digest, `--if-due` scheduler
- `epic-gfn-watchlist/cloud_watchlist.py` — multi-service cloud compatibility check
- `epic-gfn-watchlist/weekly_cloud.py` — weekly multi-service digest
- `epic-gfn-watchlist/gog_watchlist.py` — GOG giveaways and free-to-keep
- `epic-gfn-watchlist/epic_deals.py` — off-rotation 100%-off Epic deals via GraphQL
- `epic-gfn-watchlist/parse_receipts.py` — Epic receipt emails to owned list
- `epic-gfn-watchlist/audit_epic_library.py` — audit an existing Epic library export
- `epic-gfn-watchlist/run_weekly.sh` — shell wrapper for cron/systemd
- `epic-gfn-watchlist/install_cron.sh` — schedule installer

## Key files: imports and users

- `epic-gfn-watchlist/toolkit_core.py` — shared catalog fetch, cache, slug match and verdict logic. imports: `epic-gfn-watchlist/watchlist.py`. used by: `epic-gfn-watchlist/audit_epic_library.py`, `epic-gfn-watchlist/cloud_watchlist.py`, `epic-gfn-watchlist/clouds.py`, `epic-gfn-watchlist/epic_deals.py`, `epic-gfn-watchlist/gog_watchlist.py`, `epic-gfn-watchlist/test_toolkit.py`, `epic-gfn-watchlist/watchlist.py`, `epic-gfn-watchlist/weekly.py`.
- `epic-gfn-watchlist/clouds.py` — cloud service catalog loaders and parsers. imports: `epic-gfn-watchlist/toolkit_core.py`, `epic-gfn-watchlist/watchlist.py`. used by: `epic-gfn-watchlist/cloud_watchlist.py`, `epic-gfn-watchlist/test_cloud.py`.
- `epic-gfn-watchlist/watchlist.py` — Epic feed and GFN verdicts. imports: `epic-gfn-watchlist/toolkit_core.py`. used by: `epic-gfn-watchlist/audit_epic_library.py`, `epic-gfn-watchlist/cloud_watchlist.py`, `epic-gfn-watchlist/clouds.py`, `epic-gfn-watchlist/epic_deals.py`, `epic-gfn-watchlist/gog_watchlist.py`, `epic-gfn-watchlist/test_toolkit.py`, `epic-gfn-watchlist/toolkit_core.py`, `epic-gfn-watchlist/weekly.py`.
- `epic-gfn-watchlist/gog_watchlist.py` — GOG giveaway detection. imports: `epic-gfn-watchlist/toolkit_core.py`, `epic-gfn-watchlist/watchlist.py`. used by: `epic-gfn-watchlist/cloud_watchlist.py`, `epic-gfn-watchlist/test_toolkit.py`, `epic-gfn-watchlist/weekly.py`.
- `epic-gfn-watchlist/epic_deals.py` — off-rotation Epic 100%-off deals. imports: `epic-gfn-watchlist/toolkit_core.py`, `epic-gfn-watchlist/watchlist.py`. used by: `epic-gfn-watchlist/cloud_watchlist.py`, `epic-gfn-watchlist/test_cloud.py`.
- `epic-gfn-watchlist/cloud_watchlist.py` — all-service matrix and buckets. imports: `epic-gfn-watchlist/clouds.py`, `epic-gfn-watchlist/epic_deals.py`, `epic-gfn-watchlist/gog_watchlist.py`, `epic-gfn-watchlist/toolkit_core.py`, `epic-gfn-watchlist/watchlist.py`. used by: `epic-gfn-watchlist/test_cloud.py`, `epic-gfn-watchlist/weekly_cloud.py`.
- `epic-gfn-watchlist/weekly.py` — Epic and GOG combined digest. imports: `epic-gfn-watchlist/gog_watchlist.py`, `epic-gfn-watchlist/toolkit_core.py`, `epic-gfn-watchlist/watchlist.py`. used by: `epic-gfn-watchlist/test_toolkit.py`.
- `epic-gfn-watchlist/weekly_cloud.py` — multi-service weekly digest. imports: `epic-gfn-watchlist/cloud_watchlist.py`, `epic-gfn-watchlist/toolkit_core.py`. used by: `epic-gfn-watchlist/README.md`, `epic-gfn-watchlist/install_cron.sh`, `epic-gfn-watchlist/run_weekly_cloud.sh`, `epic-gfn-watchlist/test_cloud.py`.
- `epic-gfn-watchlist/parse_receipts.py` — receipt parser. imports: none. used by: `epic-gfn-watchlist/test_toolkit.py`.
- `epic-gfn-watchlist/test_toolkit.py` — offline toolkit tests. imports: `epic-gfn-watchlist/gog_watchlist.py`, `epic-gfn-watchlist/parse_receipts.py`, `epic-gfn-watchlist/toolkit_core.py`, `epic-gfn-watchlist/watchlist.py`, `epic-gfn-watchlist/weekly.py`. used by: `epic-gfn-watchlist/test_cloud.py`.
- `epic-gfn-watchlist/test_cloud.py` — offline cloud tests. imports: `epic-gfn-watchlist/cloud_watchlist.py`, `epic-gfn-watchlist/clouds.py`, `epic-gfn-watchlist/epic_deals.py`. used by: nothing else found.
- `epic-gfn-watchlist/install_cron.sh` — cron/systemd installer. imports: none. used by: `epic-gfn-watchlist/README.md`, `epic-gfn-watchlist/test_cloud.py`.
- `epic-gfn-watchlist/run_weekly.sh` — weekly run wrapper. imports: none. used by: `epic-gfn-watchlist/README.md`, `epic-gfn-watchlist/install_cron.sh`.
- `epic-gfn-watchlist/README.md` — run modes, verdicts and data sources. imports: none. used by: nothing else found.
- `epic-gfn-watchlist/SURVEY.md` — source and licence survey. imports: none. used by: `epic-gfn-watchlist/README.md`.

## Recent git context

Latest 12 commits on `main`:

```text
a3b1ab5 2026-12-25 Merge T-216 weekly cloud digest schedule (Monday 08:15 Central)
1f806cb 2026-12-24 Add generated AI codebase map and start-here agent note
3402914 2026-12-24 Add AI codebase map script
0e6ed21 2026-12-24 Schedule the weekly cloud digest for Monday 08:15 Central
f994fc1 2026-12-20 Merge T-216 fixes: GFN page parse, no-library crash, Blacknut paging, CloudBase pages
8dc7102 2026-12-16 Allow duplicate titles across CloudBase pages
d1ca372 2026-12-16 Add tests for duplicate CloudBase pagination pages
2f075c3 2026-12-14 Fix the live GFN page parse, the no-library crash and Blacknut paging
a4efb03 2026-12-14 Add tests for the live GFN layout, the no-library path and Blacknut paging
4ce9e0b 2026-12-19 Add the MIT License and licence notes
b048d11 2026-12-06 Merge PR #1: stop calling a freebie new when no library was loaded
ceacc95 2026-12-06 Merge main: verdict logic moved into toolkit_core
```
