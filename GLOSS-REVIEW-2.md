# Gloss review 2 — free game tracker page

Commit `7e8e21f`, branch `freebuff/5bb459135b1058e429f2d8c8`.

Read at 390px wide, dark, one column, no JavaScript. Also measured in a browser
at 390, 561, 600, 736 and 1024px, because the question about width needs
numbers, not an opinion. Screenshots checked: `phone-390.png`,
`phone-390-noend.png`. Data checked: `data/free-games.json` (142 rows, 11 with a
deadline, 131 with none).

**The slip, first.** Review 1 sat at commit `6be09ae` in a local checkout and was
never pushed, so the build chat could not read it and worked from the ticket
text. Every finding from that review that still applies is named again below.
This review is pushed before I stop.

---

## 1. Did the three fixes land?

Yes, all three, and the page is much better for it.

| Fix | Landed? | Evidence |
|---|---|---|
| Deadlines above the fold | Yes | First card starts at y=305. The first screen at 390 holds four dated cards. Page total 4,079px, about 4.8 screens, for 142 rows. |
| One true line per deadline, with year, days left, cost | Yes | `leaves 15 Dec 2026, 3 days left, included with Prime`. Year in every date. "3 days left", not "3 days". Cost on every dated card. `days_phrase` added so gone rows say "9 days ago". |
| 131 no-end games in one compact block | Yes | `No end date — 131 games`, two paragraphs, no cards. The 123 Xbox titles take 2,587 characters in 53 lines, about 1.3 screens, against 123 cards before. |
| No "unknown", no build timestamp, no per-row apologies | Yes | "unknown" appears 0 times (was 266). No timestamp. 0 note paragraphs (was 19 notes and 161 "why" lines). Visible text is 1,114 words, down from 5,085. |

Also fixed, and worth saying: the count chips are gone, the 7-day row no longer
says "under a week" (the flag stops at six days), the three Steam DLC packs and
the unnamed Epic placeholder are gone, and ISO dates are gone from prose.

What is true now in three seconds: what is free, and what stops soonest. Row 1
is the soonest real deadline on the page. What already went is not in three
seconds: "Also leaving" starts at y=1103, on the second screen, and the three
gone cards sit at the end of it.

---

## 2. What review 1 named that the ticket version did not do

**The third-party tag still reads as builder language.** `third party · your CSV
record` appears on 7 cards. It names a file, not a publisher. The date in the
CSV came from a GameScriptions article dated 1 Dec 2026; that name and date are
in the data (`promise.source`) and no longer on the page. So the only
provenance on the row credits the wrong thing. A person cannot judge whether the
date is stale.

**The tag is the widest thing in the card and looks like a button.** Measured:
219px wide, on its own line, in a 347px card at 390px. That is 63% of the card
width and a whole extra line under 7 of the 11 cards. At 736px it is 219px of a
693px card (33%). It is not clickable. It sits in the same amber as "under a
week", so colour still does two jobs: "act now" and "someone else said this".

**`gone` still repeats `9 days ago`.** Every gone card reads `left 3 Dec 2026, 9
days ago, included with Prime · Amazon Luna gone`.

**`leaves` is still one word for four deadlines.** See section 3: this got worse,
because the notes that explained it were deleted.

**The play order header is still a fraction with no meaning:** `7 of 7 games on
your list`. The hint is unchanged: `Top row first: it runs out soonest.` "It"
has no noun.

**The week box still repeats the top row word for word**, now naming one game:
`Play this week: Time on Frog Island (Amazon Luna, 3 days left).` That is card 1.

**The page title still overclaims.** `Free game tracker` over rows that say
`included with Prime` and `included with Plus`. The cost line helps; the title
still sets the wrong expectation.

**The footer is unchanged:** `Built from public sources, no login and no keys.`
and `Claiming and playing are your own clicks.` The one useful sentence is
still last, and it now reads `A date that is not published is left out, never
guessed.`

**The source table is still five lines per source under a "one line per source"
promise.** It is also the one place a row is narrow: at 561px wide each cell is
130px (23% of the page, under a third), the reliability row is 155px tall, and
the reliability essay runs in that 130px column. At 600px it is 139px. Below
544px the table stacks and reads well. No card row is narrow: every card is
347px at 390px and 693px at 736px.

**Two committed screenshots are now stale.** `phone-390-counts.png` and
`phone-390-luna.png` were not updated in `7e8e21f`. They show the count chips
and the per-service Luna section, which no longer exist. Anyone reading the
screenshots sees a page that is gone.

---

## 3. What the fix introduced

**The word `leaves` is now the page's biggest false statement.** Every dated
card says the game leaves on a date. For two of the three services that is not
true:

- `Skull and Bones Deluxe Edition · leaves 17 Dec 2026, 5 days left, free to
  keep · Epic` — the giveaway ends on 17 Dec. A claimed copy does not leave.
- `Amnesia: The Bunker · leaves 4 Jan 2027, 23 days left, included with Plus` —
  if he claims it, it stays in the library while he subscribes. The old page
  said so in a note. The note is gone, so the page now says the opposite.

The deleted notes carried the one thing a deadline needs: what happens to the
game after the date. Removing 131 apologies was right. Removing these three
sentences was not. This is a line that lost its meaning.

**The separator breaks in the wrong place at every width.** Measured with client
rects: the service name splits from its `·` on 7 of the 8 dated cards at 390px
(content width 318px) — all except Trepang2. Row 1 line 2 ends `included with
Prime ·` and line 3 begins `Amazon Luna`. At 736px six cards break the same way,
and at 1024px four. A line that ends with a separator and nothing after it is a
visible defect.

**`under a week` can split between "under a" and "week".** At 736 and 1024px the
flag on Skull and Bones measures two client rects. The pill has
`white-space: nowrap`; the flag does not. At 390px the flag stays whole but
lands at x=133 on line 3, straight after `Amazon Luna`, so row 1 reads `Amazon
Luna under a week` as if Luna itself is under a week.

**"Also leaving" now holds games that already left.** The section holds 4 cards:
one live (5 days) and three that say `left ... 9 days ago`. The heading is
present tense and the rows are past tense. "What already went" has no heading of
its own and no place on the first screen.

**The no-end block is a name dump, and it overcounts.** `131 games` includes at
least these, from the data:

- 2 demos: `HITMAN WOA Free Demo ft. Bawma`, `Pollito and Xiang Xiang:
  Adventure in the Forest Demo`.
- 2 trials: `FINAL FANTASY XIV Online - Free Trial`, `Little Nightmares III -
  Free Trial & Friend's Pass`.
- 2 passes, a starter pack, a bundle and a free access item: `LEGO® Voyagers
  Friend's Pass`, `007 First Light - Free Starter Pack`, `Once Human — Ocean
  Expansion: Isles of Abyss Bundle`, `Tom Clancy's Rainbow Six® Siege - Free
  Access`.
- The same game more than once: the Fortnite family takes six entries, `DC
  Universe Online` two (Xbox One, Xbox Series X|S), `Enlisted` two.

So the count is not 131 games. The Steam data fix was applied to Steam only;
Xbox kept its packs, demos and duplicates, and the dump now shows them all in
one grey paragraph.

**The block's hint sentence does not parse.** `These never expire, so there is
nothing to play before a deadline. Listed for completeness.` The first clause
has no clear meaning and the second is filler.

**Steam is listed as a source with nothing behind it.** `Steam — read this run`
sits in the source table, and Steam has 0 rows. The old page said why
(`1 discounted title was just a discount`). Now the reader sees an empty service
with no explanation, and 4 rows (3 Steam, 1 Epic) disappeared without a word.

**Four rows vanished and the summary does not say so.** `11 with a deadline, 131
with no end date` adds to 142. The data holds 142 rows. Nothing tells the reader
that the other 4 were dropped, or why.

**The week box costs a block of space for one sentence.** 103px of card, 47px of
text, for one line that repeats card 1.

---

## 4. Top three things still worth fixing

1. **Copy: say what actually ends.** `claim by 17 Dec 2026` for Epic, `claim by 4
   Jan 2027` for PlayStation Plus with one clause that a claimed copy stays, and
   keep `leaves` for Luna only. One sentence per service, written once, is
   enough; it does not need to be on every row. This also repairs the false
   claim the deleted notes used to prevent.
2. **Layout: give the card a fixed second line.** Put the service name at the
   start of its own line, drop the mid-dot, and set the tag and the flag to the
   same line with `white-space: nowrap`. That removes the dangling `·` on 7
   cards at 390px, the split `under a week` at 736 and 1024px, and the 219px
   pill that looks like a button.
3. **Data: clean the 131 before publishing the number.** Drop the 2 demos, 2
   trials, 2 passes, starter pack, bundle and free access item; fold the
   Fortnite six, the DCUO two and the Enlisted two into one entry each; then
   print the real count. Say what happened to the Steam rows, or drop Steam from
   the source table.

Small copy items to take with fix 1: rename `Also leaving` and split it into
`Left already` and `Also leaving this week`; delete the `gone` flag; replace
`your CSV record` with `GameScriptions, 1 Dec 2026 — not Amazon`; cut `Listed for
completeness`; delete the footer's first and third sentences.

**Ready for bed?** Yes for the top of the page: he can read the first four cards
in one look and know what to play. Not finished: `leaves` says something false
on two of the three dated services, and the tag is still in builder language. Fix
1 and fix 2 and it is done.
