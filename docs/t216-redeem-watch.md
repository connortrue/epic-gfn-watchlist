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
- GOG's public free catalog (limited giveaways and free-to-keep titles).
- Prime Gaming PC games from LootScraper's public Atom feed.

It matches offers to the user's titles and store pages. It stores seen items
and the last send date in a local state file. It does not email when nothing is
new. If a source fails, it notes the failure in the email and still reports
working sources. It does not log in, auto-claim, check whether a code was
already used, or scrape arbitrary store pages. Other stores and a Prime source
not tied to a third-party feed are later work.

## How the send works, and the free limits

The script uses Python's standard library to talk to an SMTP mail server over
TLS. Preview is the default. `--send` is the switch; it needs SMTP login
details in environment settings, never in the repository.

| Free route | Limits | Notes |
|---|---|---|
| Gmail SMTP with an app password | 500 messages/day for a personal account; SMTP allows 100 recipients in one message. | Needs 2-Step Verification. App passwords are not available for work/school accounts or some security-key-only accounts. Sends to any recipient, with no domain to verify. |
| Brevo free | 300 emails/day; SMTP and API. | No credit card. A verified sending domain is recommended and effectively needed for good inbox delivery; unverified senders are restricted. |
| Resend free | 100 emails/day; 3,000/month. | Needs a verified domain to send to anyone other than the account owner. |
| MailerSend free | 500 emails/month; 100/day. | Verified domain; card details on file on the free plan. Not chosen. |
| SendGrid | No permanent free plan. | 60-day trial only. Not suitable. |

**Choice for Connor now:** Gmail SMTP with an app password for one recipient.
**Choice for strangers later:** Brevo free (300/day) or Resend free (100/day,
3,000/month) with a verified domain. The script takes SMTP host and port from
settings, so switching provider does not change the code.

## What must be true before strangers sign up

1. Connor says yes to a public signup page.
2. The page has a privacy note, a double opt-in confirmation email, and an
   unsubscribe link in every email.
3. Each user's email, list, seen state and last send date are stored separately;
   a user's codes are never logged or shown to anyone else.
4. The sender uses a verified domain with SPF, DKIM and DMARC, on a free tier
   with enough daily sends (Brevo 300/day or Resend 100/day).
5. There are limits per email address and per IP, a cap on total daily sends,
   and a way to remove a user's data.
6. The list and send jobs run on a small free/cloud schedule, with failures
   visible and no site-wide outage if one store feed breaks.

## What is built now

`epic-gfn-watchlist/redeem_watch.py` checks Epic, Epic deals, GOG and Prime
(LootScraper feed), matches the watch list, keeps one-email-per-day state, and
sends through SMTP when switched on. `redeem-watch.example.csv` is the list
template. The 08:00 daily run and its 08:35 ticket-row email are untouched;
they can stay on while this is tried.

## What Connor must hand over

1. A sender SMTP login and password/app password, saved in Freebuff project
   secrets as `WATCHER_SMTP_USER` and `WATCHER_SMTP_PASSWORD`. For Gmail this is
   a Gmail address plus an app password (2-Step Verification on). If the
   business account blocks app passwords, use a free Brevo SMTP login and key,
   plus `WATCHER_SMTP_HOST`, `WATCHER_SMTP_PORT` and `WATCHER_EMAIL_FROM`.
2. Confirmation of the first recipient address (`WATCHER_EMAIL_TO`, or `--to`)
   and a real watch list with the games, store pages and any redemption codes
   he wants watched. The example list is enough for a dry run.
