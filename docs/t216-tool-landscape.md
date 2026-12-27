# T-216: what other tools already do

Checked 27 December 2026. Free tools first. "Own email" means a user can type
an email address into the tool; a registered account email is marked as such.

| Tool | What it covers | Email? Own email? | Where it falls short for Connor |
|---|---|---|---|
| [Epic Games Store free games](https://store.epicgames.com/free-games) | Epic's weekly free game; holiday daily giveaways. | Launcher alerts. No freebie email found. | Epic only. No all-store list, no codes, no daily new-only email. |
| [Prime Gaming / Luna claims](https://luna.amazon.com/claims/home) | Games included with Amazon Prime, at least one new game most weeks; claim or code depends on the title. | No freebie-specific email found. | Needs paid Prime. Manual claim. No daily digest. |
| [epicfree.games](https://epicfree.games/about) | Epic free games. | Yes. Own email. Thursday mail plus a 24-hour expiry reminder. Free, no account. | Epic only; repeats expiry reminders; not one email only on new items. |
| [Epic Free Games Mail](https://epicfreegamesmail.com/) | Epic weekly giveaway, current and next. | Yes. Own email with confirmation. Free newsletter with ads. | Epic only; Thursday mail; no holiday daily guarantee found. |
| [Monitoring Buddy](https://monitoringbuddy.com/monitors/epic-games-free-weekly-games) | Epic `freeGamesPromotions` feed. | Yes. Own email or Telegram. Free plan, hourly checks. | Epic only; alerts on current or upcoming list changes, not only new claimables. |
| [FreeGG](https://freegg.gg/alerts) | Free-to-keep games on Epic, Steam, GOG, itch.io and other stores. | Yes. Own email with confirmation. One morning email plus monthly recap. | Includes top deals, not claimables only. Whether silent days are skipped and whether Prime is covered are unverified. |
| [Free To Keep](https://freetokeep.gg/alerts) | Steam, Epic PC/Android/iOS, GOG, Prime Gaming, Stove, Ubisoft; free-to-keep only. | No email. Browser push, Discord and RSS. Free, no account. | No email; no claiming. |
| [IsThereAnyDeal](https://isthereanydeal.com/shops) | About 36 authorised PC shops, including Steam, Epic and GOG. No Prime Gaming. | Email waitlist alerts. Account email only. Free account. | Alerts are for titles on your Waitlist; no site-wide free-game alert; no Prime; no claiming. Whether a 100%-off deal triggers a Waitlist email is unverified. |
| [gg.deals](https://gg.deals/alerts) | Official stores and key shops; freebies news covers Epic, GOG and Prime Gaming. | Email price and freebie alerts; registered account required (Steam sign-in). Free; daily email grouping exists. | Alerts are per title; no site-wide all-freebies alert; no claiming. Staff workaround is the freebies RSS feed through an RSS-to-email service. |
| [r/FreeGameFindings](https://www.reddit.com/r/FreeGameFindings/wiki/index), r/GameDealsFree, r/EpicGamesPC | Community posts for freebies. | No email. Reddit RSS was discontinued in November 2026; wiki points to Discord and Bluesky feeds. | Noisy, community-driven, no personal watch list, no claiming. |
| Discord bots (e.g. [LootScraper](https://github.com/eikowagenknecht/lootscraper), [Free To Keep](https://discord.com/servers/free-to-keep-game-deals-1248711782713790544)) | Store freebies and loot. | Discord or Telegram only; email needs an RSS-to-email bridge. | No native email, no one daily new-only digest, no redemption. |
| [LootScraper](https://github.com/eikowagenknecht/lootscraper) (MIT, open source) | Prime games and loot, Epic PC/Android/iOS, GOG, Steam games and loot, Fab, Humble, app stores. | No native email. Public Atom/RSS feed, Telegram and Discord. Free hosted feed or self-host. | Notification only; broad feed includes mobile and loot; no claim; no email; no personal watch list. |
| [free-games-claimer](https://github.com/vogler/free-games-claimer) (AGPL, open source) | Auto-claims Epic, Prime Gaming, GOG and Unreal assets. | Yes, through Apprise notifications; you supply SMTP. | Self-hosted Docker; needs store sessions and captcha handling; emails per claim or error, not one daily "new item" digest. |
| [epicgames-freegames-node](https://github.com/claabs/epicgames-freegames-node) (MIT, open source) | Epic only; device-code login; checkout links; multiple accounts; cron. | Yes, SMTP email plus Discord/Telegram. | Epic only; self-hosted; no cross-store watch list. |

## Bottom line

No free tool found does the exact job: every redeemable PC game across Epic,
Prime Gaming and GOG, checked daily, with one email only when something new is
claimable or a code is ready. The closest pieces are LootScraper's public feed
(with an RSS-to-email bridge) and free-games-claimer (auto-claim plus email),
but both add noise or infrastructure Connor does not need. There is a real gap
for a small watcher-to-email tool with a user-owned list.

## Licence and terms check: Redeem Watch sources

Checked 27 December 2026 for the sources `epic-gfn-watchlist/redeem_watch.py`
reads. The old scripts still call GOG directly and stay as they are until
Connor retires them.

| Source | What the watcher calls | Free to use? | Automated access, terms and credit | Result |
|---|---|---|---|---|
| Epic Games Store | `freeGamesPromotions` JSON and the public `store.epicgames.com/graphql` deals search, with no login or key. | Yes, no fee or key. | The [Epic Games Store EULA](https://legal.epicgames.com/store/eula) (15 Jan 2025) gives a personal, non-commercial licence and bars commercial use and uses not expressly authorised. It has no explicit scraping or robot clause. Epic's general ToS bot rule covers games and says it does not apply to the Store ([general ToS](https://legal.epicgames.com/epicgames/tos)). No official public catalogue API. No credit required for factual data; give a courtesy credit and the [Fan Content](https://legal.epicgames.com/epicgames/fan-art-policy) disclaimer. | Keep, personal non-commercial use, one daily check. |
| GOG.com direct catalogue | `catalog.gog.com/v1/catalog`, before this change. | No fee, but automated use is not allowed. | [GOG User Agreement](https://support.gog.com/hc/en-us/articles/16034990432541-GOG-User-Agreement-effective-from-9-March-2026) (effective 9 Mar 2026) §11.1(e) bans automation software, robots, bots, spiders, scripts, extraction tools and other software that interact with or collect information from GOG services. GOG has no public API. No credit requirement. | **Drop the direct GOG call.** A direct fetch of GOG's public store page hits the same clause. GOG entries are accepted only when they arrive through LootScraper's public feed. |
| LootScraper public Atom feed | `https://feed.eikowagenknecht.com/lootscraper.xml`, filtered to Prime Gaming and GOG PC games. | Yes. | Code is [MIT](https://github.com/eikowagenknecht/lootscraper/blob/main/LICENSE) (Copyright (c) 2025 Eiko Wagenknecht). The [README](https://github.com/eikowagenknecht/lootscraper#rss-feeds) invites RSS-feed subscriptions. No published feed terms, rate limit or credit requirement was found. `robots.txt` allows normal and reference use, but disallows AI training. No credit required; give a courtesy credit. | Keep. The watcher uses its own Atom parser and never follows claim links. The GOG feed was empty on 27 Dec 2026. |
| Prime Gaming / Amazon Luna | Not called directly. Only titles and claim links inside the LootScraper feed. | Feed is free; Prime itself needs a paid Prime membership to claim. | [Amazon Conditions of Use](https://www.amazon.com/gp/help/customer/display.html?nodeId=GLSBYFE9MGKKQXXM) bar collection of product listings, data mining, robots and extraction tools. [Luna Terms](https://www.amazon.com/gp/help/customer/display.html?nodeId=G5FYRVVJK7KFGQQN) bar commercial or illegal use. The watcher never fetches Amazon pages or claim links. No credit requirement found; give a courtesy credit. | Keep via LootScraper only; no direct Amazon access. |

**Result:** one source was dropped, the direct GOG catalogue call, because GOG's
terms ban automated extraction tools. No paid source and no source key is
needed to read the remaining feeds. Credit lines are in `CREDITS.md`.
