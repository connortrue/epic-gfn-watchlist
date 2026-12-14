# Gloss pass — Wreckyard (T-231)

Source: `connortrue/revvl`, branch `car-combat-0.2` at `ec6230f`. Code: `wreckyard/src/*.gd`, 12 scripts, 640x480 canvas (`wreckyard/src/touch.gd:11`).
Read only. I changed nothing. No build, no phone, no cron, no push to main.

**This pass describes the screen as 0.6.7 will look, not as 0.6.6 looks.** Connor's answer on W-01: the shop rows stay in the band, the purchase line becomes the last row inside the plate, and BUY and CLOSE sit on the plate's bottom edge. His photo at 06:36 proves the band from y 224 to y 396 covers no HUD number.

So the shop is read like this: a plate from y 224 to y 396. Inside it, three item rows and then the purchase line as the fourth. The two buttons on the bottom edge of the plate, under the words.

Would a person reading this cold do the right thing without asking? **Yes for the reading. No for the pressing**, and the arithmetic below says why.

## Findings

### W-01 The rows get the full band height (kept, rewritten)
- File and line: `wreckyard/src/touch.gd:29-35` (`SHOP_ITEM_POINTS` y 98/118/138 and `SHOP_ROW_RECTS` y 88/108/128, each 430x20) against the band at y 224 to 396.
- The change I would make: reflow the rows into the band at 430 wide and let each row take the band's full height. 44 px is the floor for one row. Four lines in 172 px is 43 px each, so either the band grows 4 px or the purchase line takes the plate's lower edge outside the row column. Wreck sets one, and the 44 px floor holds.
- Owner: Wreck. Connor already agreed the band.

### W-02 The plate no longer covers the hull and the hit line (withdrawn)
- Was: `wreckyard/src/main.gd:262-266` (plate from y 40) drew over `main.gd:203-208` (`HULL n`, y 42) and `main.gd:355-360` (`HIT -n`, y 66).
- With the plate at y 224 to 396 there is no overlap, so this finding is withdrawn. It is kept here so the line count matches the last pass.

### W-03 The buttons go under the band, at y 424 (decided)
- File and line: `wreckyard/src/touch.gd:36-37` (`SHOP_BUY_POINT`, `SHOP_CLOSE_POINT`) and `touch.gd:26` (radius 27). The band is y 224 to 396 (`main.gd:262-266`).
- The change, decided: BUY at (392, 424) and CLOSE at (496, 424), under the band, not inside the plate. The reason in one line: if the buttons share the plate's lowest 54 px a thumb aiming at BUY lands on a row that buys something else, and those two actions cost coins and cannot be undone; under the band a miss hits empty space.
- One thing Wreck must fix in the same build: at y 424 the CLOSE circle (496, 424, radius 27) overlaps the FIRE circle (`touch.gd:18`, 546, 382, radius 46) by about 8 px, and FIRE is still drawn and still pressable while the shop is open (`touch.gd:110-125`). Move CLOSE to x 470, or the pair to y 432, so the two circles do not share a point.
- Owner: Wreck builds it. The decision is Connor's and it is made.

### W-04 The purchase line will look like a fourth item row (new)
- File and line: `wreckyard/src/main.gd:969-973` (`_refresh_shop` appends the purchase or refusal line as a row in the same column as the three items).
- The change I would make: keep the purchase line inside the plate as he asked, and set it apart: start it at the plate's left edge instead of the row column, and print it in the plate's warning colour. A thumb that taps it should get nothing, and a person should not read it as a fourth thing to buy.
- Owner: Wreck builds. Connor agrees the look.

### W-05 The generator row now sits inside the shop band (kept, changed)
- File and line: `wreckyard/src/touch.gd:28-31` (GEN+/GEN-/SHOP at y 276, radius 27, so 249 to 303) against the plate at y 224 to 396.
- The change I would make: move the three buttons out of the band, to y 424, or hide them while the shop is open. As 0.6.7 stands they are drawn inside the plate, under the rows, and a thumb can press them through the shop.
- Owner: Wreck.

### W-06 Stats are still drawn under the shop, at 13 px (kept, half withdrawn)
- File and line: `wreckyard/src/main.gd:231-238` (`stats_label`, font 13, y 118 to 208) and `main.gd:1006-1013` (`_show_shop_panel` hides the shop words and not the stats).
- The overlap with the plate is gone, because the plate now starts at y 224. The font stays 13 and the panel stays visible while the shop is open, so the four readings are still the smallest text on the screen.
- The change I would make: hide the stats panel while the shop is open, and raise the font from 13 to 15.
- Owner: Wreck.

### W-07 The one hint under the shop is 13 px (kept, moved)
- File and line: `wreckyard/src/main.gd:270-275` (`shop_hint`, font 13), text "Tap a row, then BUY" at `main.gd:1000`.
- The change I would make: font 15, and the hint moves down with the plate into the band.
- Owner: Wreck.

## What I did not touch
- Prices, coin rate, wave sizes, heal rate and the upgrade list are data. Nothing said about them.
- `TAP_MS` and `TAP_SLOP` at `main.gd:20-21` decide behaviour, so they are not mine.
- Nothing was run and nothing was drawn on a phone. Every coordinate above comes from the source, and the band comes from Connor's photo and his answer, not from a screen I saw.
