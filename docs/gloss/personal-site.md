# Gloss pass — personal site (T-231)

Source: `connortrue/connortrue.github.io`, `main` at `654a063`. Files read: `index.html` (211 lines),
`projects/index.html` (164 lines), `assets/styles-DrYCatp7.css` (built, 2 lines, so no line can be named inside it).
Read only. I changed nothing. Not opened in a browser.

Would a person reading this cold do the right thing without asking? **Yes.** The pages say what they are in the first two lines, and every list is a plain list. Two layout faults on a phone.

## Findings

### S-01 The top navigation scrolls sideways with no sign that it does
- File and line: `index.html:55` (`overflow-x-auto` on the header row) with five links at `index.html:62-73` at `text-[13.5px]`.
- The change I would make: drop `overflow-x-auto` and let the row wrap to two lines, as the nav already does (`flex-wrap` at `index.html:62`). At 390 px the last item, "Shipped", sits off the edge today and nothing on screen says so.
- Owner: Site lane.

### S-02 The only link on a project card is 12 px
- File and line: `projects/index.html:93-97` (the "Repo" and "Results" links inside `font-mono text-[12px]`) and `projects/index.html:75` (the same row on every card).
- The change I would make: 14 px for those links and `padding-block: 8px` so the row is a 44 px target, the same way the home page link rows were given `padding-block: 6px` at `index.html:44-47`.
- Owner: Site lane.

### S-03 The home page headline wraps to four lines on a phone
- File and line: `index.html:80-82` (`text-[32px] leading-[1.1]` under 640 px, `sm:text-[46px]` above).
- The change I would make: 28 px under 640. The sentence "I rebuild dead hardware, run local AI on spare phones, and build games." is 82 characters, and at 32 px it takes four lines before a person sees the first section.
- Owner: Site lane. This is a taste call and it belongs with T-50's two open questions, so Connor may answer it with them.

## What I did not touch
- The words. That page was written and signed already, and nothing in it is unclear.
- The two taste questions the roster still lists as open (whether the full email address comes back, whether the rows stay 35 px tall). They are Connor's, and S-03 should go with them rather than be decided here.
- The stylesheet is a built file with two lines, so any colour or spacing change has to be made in its source, not in `assets/`.
