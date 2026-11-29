# Survey: free-games and cloud-gaming compatibility tools and sites

Researched 27 Nov 2026. Every claim below cites a URL that was actually opened
or returned by a search, or a live probe run from this machine. Anything not
verified is marked as such. Nothing here is copied code: this file records what
exists, what it covers, and what its license allows, so the tool can be built
from public sources without silently relicensing anyone's work.

## Sites that list free Epic games against cloud services

| Site | Stores | Cloud services | Free vs paid | Local play |
|---|---|---|---|---|
| gfn-epic.com | Epic only | GFN only | Free Epic games only (all-time, 698 games; 290 GFN-supported) | No |
| cloudplay.now | Epic, Steam, GOG, MS Store | GFN, Xbox Cloud, PS Plus, Luna, Boosteroid | Both; dedicated free-games list | Only via Steam-library matcher |
| clouddosage.com | Epic only (free-games feature) | GFN, Xbox Cloud, PS Cloud, Boosteroid, Blacknut, Shadow, airgpu, CloudDeck | Free games + free F2P bundles | Passing mention only |
| cloudbase.gg | Per-game store shown | GFN, Xbox Cloud, PS, Luna, Boosteroid, Blacknut, Shadow, airgpu, CloudDeck | General catalogue (paid + F2P), 11,013 games | No |
| cloudgames.gg | Steam/IGDB facts; not store-specific | GFN, Boosteroid, Shadow, airgpu, Xbox Cloud, PS Cloud, Luna, Blacknut | General catalogue; F2P flag per game | No |

- **gfn-epic.com** (https://www.gfn-epic.com/): every game ever given away free
  on Epic, chronological back to Dec 2018. A second view,
  https://www.gfn-epic.com/gfn-only, shows only the GFN-supported ones (290).
  Current as of this week (Strange Antiquities, Dec 3-10, already listed).
  No owner, about page, API, code repo or license found; it is a website, not
  code. GFN only, Epic only, free games only.
- **cloudplay.now** (https://cloudplay.now/services/geforce-now/epic-games): 558
  Epic Store games playable on GFN (the Epic version specifically). A "Free on
  the Epic Games Store this week" box gives per-game GFN verdicts with the
  store-version nuance this tool needs ("Firestone: GFN has it, but not the
  Epic version"; "Bread and Fred: Not on GeForce NOW"), each with a claim link.
  Lists updated daily (page showed "Lists updated 27 Nov 2026, 14:27 UTC").
  Methodology at https://cloudplay.now/methodology: reads each service's own
  catalogue daily, records which stores a service accepts, how the game starts,
  and on GFN the cheapest plan that runs it. No public API; changelog RSS only.
  No owner named. Covers GFN, Xbox Cloud, PS Plus, Luna, Boosteroid.
- **clouddosage.com**: WordPress cloud-gaming news site. Weekly article "Epic
  Games Store Free Games: [dates] and Where to Play in the Cloud" (e.g.
  https://clouddosage.com/epic-games-store-free-games-november-26-december-03-2026-and-where-to-play-in-the-cloud/),
  archive back to at least Dec 2025. Per game it lists GFN, Xbox Cloud, PS
  Cloud, Boosteroid, Blacknut, airgpu, CloudDeck, Shadow PC, sometimes with the
  store-version nuance. Two caveats: Shadow/airgpu/CloudDeck are full cloud
  PCs, so "playable" there is trivially true for any PC game and is not a real
  compatibility signal; and it also covers free in-game bundles for free-to-play
  games, not just full free games. No API, no license; news site only.
- **cloudbase.gg** (https://cloudbase.gg/games/): 11,013 games across 9 services.
  Each game page shows which services carry it, the plan needed, and which store
  to buy from. Per https://cloudbase.gg/partner/ it updates daily and gets data
  via JSON feeds supplied by the services themselves (a partnership route, not
  scraping); how non-partner services are covered is unstated. **No public API
  found.** No owner named. This tool reads its per-service list pages
  (cloudbase.gg/luna-games/, cloudbase.gg/boosteroid-games/) as HTML, because
  there is no API to use.
- **cloudgames.gg** (https://cloudgames.gg/): 11,014 games, per-game pages say
  "available on N out of 7 cloud gaming platforms we monitor daily" with a
  per-service table (the prose says 7 platforms but the table shows 8 rows;
  unresolved). Data credits IGDB and Steam; no methodology page for how service
  availability itself is checked. No API, no license. Owner per Scamadviser
  WHOIS only (OVR Engineering UG), not the site's own statement.

The gap none of them fill: a tool that starts from **this week's Epic freebies**
and checks them against **multiple** cloud services with store-version precision.
Cloud Dosage does the editorial version weekly; nobody does it as a reusable
checker. That is what this repo builds.

## Open-source repos in this scope

| Repo | What it does | License |
|---|---|---|
| claabs/epicgames-freegames-node (https://github.com/claabs/epicgames-freegames-node) | Finds Epic's weekly free games, device-code login, hands you a checkout link to complete by hand; multi-account, Docker, notifiers. ~1,929 stars, active. Since v5 it deliberately does **not** complete checkout. | **MIT — freely relicensable** |
| vogler/free-games-claimer (https://github.com/vogler/free-games-claimer) | Auto-claims free games/DLC on Epic, Prime Gaming, GOG, Steam, Unreal assets; Playwright/Firefox, Docker. ~4,299 stars, active 2026. | **AGPL-3.0 — usable with conditions** (copyleft; network use triggers source-sharing) |
| feldorn/free-games-claimer (https://github.com/feldorn/free-games-claimer) | Fork of vogler with control panel, scheduler, captcha pause, claim-history stats; claimers for Epic/Steam/GOG/Prime/FAB plus notify-only watchers. ~159 stars. | **AGPL-3.0 — usable with conditions** (inherited) |
| spin311/epic-free-games-claim (https://github.com/spin311/epic-free-games-claim) | Browser extension auto-claiming free games from Epic, Steam, GOG, IndieGala, Prime Gaming. ~94 stars. | **GPL-3.0 — usable with conditions** |
| OpenCloudGaming/OpenNOW (https://github.com/OpenCloudGaming/OpenNOW) | Open-source GFN client (Qt + Rust core); its core does GFN catalogue/account/session requests — the closest thing to a reusable GFN catalogue client. ~3,676 stars, active. | **MIT — freely relicensable** |
| mistertest/cloud-choice (https://github.com/mistertest/cloud-choice) | Instant-search PWA over catalogues from GFN, Xcloud, Boosteroid, Luna, PS Now, Pleio, Blacknut. ~19 stars; README still lists dead Stadia and PS Now as live, so possibly stale. The only repo found mapping games across multiple cloud services. | **GPL-3.0 — usable with conditions** |
| darklinkpower/PlayniteExtensionsCollection (https://github.com/darklinkpower/PlayniteExtensionsCollection) | Playnite extensions incl. "NVIDIA GeForce NOW Library" plugin: checks which of your library games are GFN-enabled. ~580 stars, active. | **MIT — freely relicensable** |
| hacs11/games-library (https://github.com/hacs11/games-library) | Personal game library app; design doc says GFN support belongs to an *entitlement*, not a game; documents undocumented endpoints incl. Pentanet's GFN list. | **No license found — do not adapt its code.** Endpoints/ADRs are still useful reading. |
| Shushuda/GeForce-NOW-generator (https://github.com/Shushuda/GeForce-NOW-generator) | Tiny Python script: Steam games vs NVIDIA's public static GFN list (`https://static.nvidiagrid.net/supported-public-game-list/gfnpc.json`). Looks unmaintained. | **README claims MIT but no LICENSE file exists — unverified; do not adapt without confirming.** The NVIDIA static JSON URL is itself useful and public. |

Most reusable freely licensed code: **claabs/epicgames-freegames-node (MIT)** for
the Epic freebies/auth side, **OpenNOW (MIT)** for GFN catalogue interaction,
**darklinkpower's Playnite GFN plugin (MIT)** for GFN matching logic. The
multi-service mapper (cloud-choice) is GPL-3.0 and possibly stale — a reference,
not a data source to depend on.

This repo does **not** auto-claim, so it does not need any of the claimers'
checkout code. It keeps the stance documented in the README: Epic has no bulk
claim endpoint and its ToS prohibits bot automation of the store; the tool
reports verdicts and prints claim links only.

## Catalog sources per service (verified live 27 Nov 2026)

| Service | Verdict | Source used by this tool | Notes |
|---|---|---|---|
| GeForce NOW | USABLE | gfndb.info sitemap + per-game pages | Live change feed dated 27 Nov 2026; per-game availability, tier, stores, last-verified date. Update cadence unstated; daily-or-better in practice. |
| Amazon Luna | PARTIAL (aggregator HTML) | cloudbase.gg/luna-games/ | No public Luna API (confirmed by an API-directory search and a GitHub research issue). The cloudbase list is 90 titles on a live load (site claims 101); clouddosage lists 97. Per-game plan (Standard vs Premium) is on the per-game page, not the list, so this tool checks membership only. |
| Xbox Cloud Gaming | PARTIAL (Game Pass subset) | catalog.gamepass.com sigls v2 + displaycatalog | Both endpoints answer without auth, verified live (515 titles resolved). This is the PC Game Pass list, **not** the full 1,300+ "stream your own games" xCloud list, and cloud play needs Game Pass Ultimate. The sigls v3 master UUID and exact query were not verified. |
| Boosteroid | PARTIAL (aggregator HTML) | cloudbase.gg/boosteroid-games/ | No official API. The cloudbase list is 1,801 titles on a live load (site claims 1,822), paginated 30 per page. The per-game datum that matters is which store version works; the list page gives titles only, so the tool checks membership and tells you to confirm the store version on the game's page. |
| Blacknut | PARTIAL (aggregator HTML) | clouddosage.com gamelists | No public catalog API; Blacknut's own API is a B2B/partner integration, not public. The clouddosage list is 1,058 titles on a live load (site claims 1,052), offset-paginated. Title only, no store concept (subscription catalog). |
| Shadow / airgpu / CloudDeck | N/A (cloud PCs) | Rule, no catalog | Confirmed from the vendors' own pages: full cloud PCs, install any game you own from any store. The tool treats these as "any PC game works, own copy required, a few anti-cheat titles block VMs". |
| Epic off-rotation 100%-off | PARTIAL (undocumented GraphQL) | store.epicgames.com/graphql, Catalog.searchStore | Verified live: `price(country: "US")` is required (a bare `price` field 400s), `onSale: true` + `category: "games/edition/base"` returns 1,059 base games, and the endpoint caps a page at 40 elements regardless of the count asked for. It has returned 403s behind Cloudflare bot protection in the past (LootScraper switched away from it for that reason), so a failure marks the deals section UNKNOWN. EpicDB's sales page (https://www.epicdb.org/sales) is the free HTML fallback. |

## What was verified live, and what was not

Verified on 27 Nov 2026 from the Chromebook (plain urllib, no auth):

- The Epic GraphQL endpoint answers, and `Contractor: The Clean Up Part II`
  returns discount 0 / original 399 with an active window 17 Nov - 2 Dec 2026.
- The deals scan pages the full on-sale base-game list (1,059 titles, 27 pages
  at the 40-per-page cap) and finds exactly two live 100%-off base games:
  Contractor: The Clean Up Part II and Bread and Fred.
- The Xbox sigls v2 PC Game Pass list returns product ids, and displaycatalog
  v7 resolves them to titles with no auth (tested on 3 ids, then 515 titles in
  the live run).
- The CloudBase Luna and Boosteroid list pages parse to 90 and 1,801 titles;
  the Cloud Dosage Blacknut list parses to 1,058 slugs. Counts are within a few
  percent of the sites' own claims, which is the sanity check the loaders use.
- gfndb.info is live with a change feed dated 27 Nov 2026.

Not verified:

- Luna's undocumented backend endpoint URL (an n8n workflow template mentions
  one but does not show it); do not build on it without inspecting the workflow.
- The Xbox sigls v3 master UUID and exact query string; the v2 "ALL" gallery
  UUID in the docs is marked historical.
- Whether displaycatalog needs auth in some contexts (one write-up says it
  does; the live probe needed none).
- gfndb.info's sitemap URL and stated update cadence (the sitemap is used by
  watchlist.py and works; no cadence statement was found).
- Luna Premium's price ($9.99 vs $14.99 in different sources).
- Contractor's normal price ($3.99 vs $4.99 in different trackers; the GraphQL
  endpoint says $3.99).
- Who runs gfn-epic.com, cloudplay.now, cloudbase.gg, or clouddosage.com; no
  owner/about information was found on any of them.
