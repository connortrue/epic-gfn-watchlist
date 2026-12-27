# T-216 product: Redeem Watch

## One small product

A watcher-to-email script. A user gives one email address and one watch list of
games: a title, the store, the store page, and an optional redemption code.
The script checks the list daily. It sends one plain-text email a day, and only
when there is something new to claim or redeem. No accounts. Nothing is public
until Connor says yes.

## What the daily check does

The watch list is a CSV with `title,store,url,code`. Store pages are the links
the email tells the user to open, and Epic/GOG page slugs help identify a game.
A row with a code is sent once as "ready to redeem"; remove the row or blank
the code after use.

The check reads free, public sources:

- Epic's weekly free-game feed and off-rotation 100%-off base games.
- Prime Gaming PC games and GOG PC games from LootScraper's public Atom feed.
  The watcher does not call GOG or Amazon directly.

It matches offers to the user's titles and store pages. It stores seen items
and the last send date in a local state file. It does not email when nothing is
new. If a source fails, it notes the failure in the email and still reports
working sources. It does not log in, auto-claim, check whether a code was
already used, or scrape arbitrary store pages. See `CREDITS.md` for source
credit and `docs/t216-tool-landscape.md` for the terms check.

## How the send works, and the free limits

The script uses Python's standard library to talk to an SMTP mail server over
TLS. Preview is the default. `--send` is the switch; it needs login details in
project settings, never in the repository.

**Brevo is the preferred route.** It uses:

- `WATCHER_BREVO_LOGIN`: the SMTP login from Brevo's SMTP & API page.
- `WATCHER_BREVO_KEY`: the Brevo SMTP key, not the API key.
- `WATCHER_EMAIL_FROM`: the verified sender address (defaults to the login).
- `WATCHER_EMAIL_TO` or `--to`: the recipient.

The Brevo route uses `smtp-relay.brevo.com` on port 587 with STARTTLS. The old
SMTP route still works when Brevo settings are absent, using
`WATCHER_SMTP_HOST`, `WATCHER_SMTP_PORT`, `WATCHER_SMTP_USER` and
`WATCHER_SMTP_PASSWORD`. If both routes are set, Brevo wins.

**Connor's one step:** Make a free Brevo account, verify his sender address, and save the Brevo login and key in the project secrets.

Use the SMTP login from Brevo's SMTP & API page as `WATCHER_BREVO_LOGIN`, and
the SMTP key (not the API key) as `WATCHER_BREVO_KEY`. Do not paste the key in
chat or write it in the repo. If the verified sender is not the login, also set
`WATCHER_EMAIL_FROM`.

| Free route | Limits | Notes |
|---|---|---|
| Brevo free | 300 emails/day; SMTP and API. | No credit card. Verify the sender address and, for good delivery, the sending domain. Use the SMTP key, not the API key. |
| Gmail SMTP with an app password | 500 messages/day for a personal account; SMTP allows 100 recipients in one message. | Needs 2-Step Verification. App passwords are not available for work/school accounts or some security-key-only accounts. |
| Resend free | 100 emails/day; 3,000/month. | Needs a verified domain to send to anyone other than the account owner. |
| MailerSend free | 500 emails/month; 100/day. | Verified domain; card details on file on the free plan. Not chosen. |
| SendGrid | No permanent free plan. | 60-day trial only. Not suitable. |

**Choice for Connor now:** Brevo free SMTP for one recipient. **Choice for
strangers later:** Brevo free (300/day) or Resend free (100/day, 3,000/month)
with a verified domain. The script takes SMTP settings from the environment, so
switching provider does not change the code.

## What must be true before strangers sign up

1. Connor says yes to a public signup page.
2. The page has a privacy note, a double opt-in confirmation email, and an
   unsubscribe link in every email.
3. Each user's email, list, seen state and last send date are stored separately;
   a user's codes are never logged or shown to anyone else.
4. The sender uses a verified sender and domain with SPF, DKIM and DMARC, on
   Brevo free (300/day) or Resend free (100/day, 3,000/month).
5. There are limits per email address and per IP, a cap on total daily sends,
   and a way to remove a user's data.
6. The list and send jobs run on a small free/cloud schedule, with failures
   visible and no site-wide outage if one store feed breaks.

## What is built now

`epic-gfn-watchlist/redeem_watch.py` checks Epic, Epic deals, and Prime/GOG
entries from the LootScraper feed, matches the watch list, keeps
one-email-per-day state, and sends through Brevo SMTP or the old SMTP route when
switched on. `redeem-watch.example.csv` is the list template. The 08:00 daily
run and its 08:35 ticket-row email are untouched; they can stay on while this
is tried.

## What Connor must hand over

1. A free Brevo account with a verified sender address, and the Brevo SMTP
   login and SMTP key saved in Freebuff project secrets as
   `WATCHER_BREVO_LOGIN` and `WATCHER_BREVO_KEY`. Set `WATCHER_EMAIL_FROM` if the
   verified sender is different from the login.
2. Confirmation of the first recipient address (`WATCHER_EMAIL_TO`, or `--to`)
   and a real watch list with the games, store pages and any redemption codes
   he wants watched. The example list is enough for a dry run.
