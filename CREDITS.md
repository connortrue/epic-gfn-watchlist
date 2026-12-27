# Credits and sources

Checked 27 December 2026 for Redeem Watch (`epic-gfn-watchlist/redeem_watch.py`).

## Sources the watcher reads

### Epic Games Store

- **Used for:** Epic weekly free-game offers and off-rotation 100%-off base
  games.
- **Licence and terms:** Store offer data belongs to Epic Games, Inc. and its
  licensors; it is not open source. The watcher reads public, unauthenticated
  endpoints for personal, non-commercial use. The Epic Games Store EULA allows
  a personal, non-commercial licence and bars commercial or promotional use.
  There is no official public storefront catalogue API. See
  <https://legal.epicgames.com/store/eula> and
  <https://legal.epicgames.com/epicgames/tos>.
- **Credit line:** Offer data from the Epic Games Store
  (<https://store.epicgames.com/>). Portions of the materials used are
  trademarks and/or copyrighted works of Epic Games, Inc. All rights reserved
  by Epic. This material is not official and is not endorsed by Epic.

### LootScraper

- **Used for:** Public Atom feed at
  <https://feed.eikowagenknecht.com/lootscraper.xml>, for Prime Gaming and GOG
  PC-game entries. The watcher parses the feed with its own code and does not
  follow the claim links in the email.
- **Licence and terms:** MIT License, Copyright (c) 2025 Eiko Wagenknecht
  (<https://github.com/eikowagenknecht/lootscraper/blob/main/LICENSE>). The
  README invites RSS-feed subscriptions. No published feed terms, rate limit or
  credit requirement was found. The feed's `robots.txt` allows normal and
  reference use, but disallows AI training. No LootScraper code is copied into
  this repo.
- **Credit line:** Offer feed by LootScraper, Copyright (c) 2025 Eiko
  Wagenknecht, MIT License —
  <https://github.com/eikowagenknecht/lootscraper>.

### Prime Gaming / Amazon Luna

- **Used for:** Offer titles and claim links that arrive through LootScraper's
  public feed. The watcher does not call Amazon or Luna pages directly.
- **Licence and terms:** Prime Gaming and Luna names and offer links belong to
  Amazon.com, Inc. or its affiliates. [Amazon's Conditions of
  Use](https://www.amazon.com/gp/help/customer/display.html?nodeId=GLSBYFE9MGKKQXXM)
  restrict data mining, robots and extraction tools, so the watcher never
  fetches these pages itself.
- **Credit line:** Prime Gaming and Amazon Luna names and offer links belong to
  Amazon.com, Inc. or its affiliates. This project is not affiliated with or
  endorsed by Amazon.

### GOG.com

- **Used for:** GOG PC-game entries that arrive through LootScraper's public
  feed. The direct GOG catalogue call was removed.
- **Licence and terms:** GOG names, game titles and offer links belong to
  GOG.com and their respective owners. [GOG's User
  Agreement](https://support.gog.com/hc/en-us/articles/16034990432541-GOG-User-Agreement-effective-from-9-March-2026)
  §11.1(e) bans automation software, robots, spiders and extraction tools; GOG
  has no public API for this use. The watcher does not call GOG directly.
- **Credit line:** GOG offer links and game names belong to GOG.com and their
  respective owners. This project is not affiliated with or endorsed by GOG.

## Services and runtime

### Brevo

- **Used for:** SMTP email delivery when `--send` is switched on. Brevo is not a
  content source. The free plan allows 300 email sends per day; the SMTP key is
  not the API key. See
  <https://help.brevo.com/hc/en-us/articles/7924908994450-Send-transactional-emails-using-Brevo-SMTP>.
- **Credit line:** Email delivery uses Brevo (<https://www.brevo.com/>) when
  enabled.

### Python standard library

- Python 3 standard library only, under the Python Software Foundation
  License. No third-party Python packages are used by Redeem Watch.

### This project

- Project code is under the MIT License in `LICENSE`. Text in `README.md` and
  `SURVEY.md` is CC BY 4.0 as stated there.

## Rebuilt or replaced source

The direct GOG catalogue fetch was removed; GOG PC offers now come only from
LootScraper's public Atom feed, parsed by our own code. No third-party code was
copied.
