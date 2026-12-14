# Gloss pass — Wreckyard (T-231)

Source: `connortrue/revvl`, branch `car-combat-0.2` at `ec6230f`. Code: `wreckyard/src/*.gd`, 12 scripts, 640x480 canvas (`wreckyard/src/touch.gd:11`).
Read only. I changed nothing. No build, no phone, no cron, no push to main.

**This pass describes the screen as 0.6.7 will look, not as 0.6.6 looks.** Connor's answer on W-01: the shop rows stay in the band, the purchase line becomes the last row inside the plate, and BUY and CLOSE sit on the plate's bottom edge. His photo at 06:36 proves the band from y 224 to y 396 covers no HUD number.

So the shop is read like this: a plate from y 224 to y 396. Inside it, three item rows and then the purchase line as the fourth. The two buttons on the bottom edge of the plate, under the words.

Would a person reading this cold do the right thing without asking? **Yes for the reading. No for the pressing**, and the arithmetic below says why.

## Findings

### W-01 The rows are 20 px tall and must fill the band (kept, rewritten)
- File and line: `wreckyard/src/touch.gd:29-35` (`SHOP_ITEM_POINTS` y 98/118/138 and `SHOP_ROW_RECTS` y 88/108/128, each 430x20) against the band at y 224 to 396.
- The change I would make: reflow the rows into the band and make each row as tall as the band allows, 430 wide. The 20 px height and the top-of-screen position are both gone with 0.6.7; only the height is still a fault.
- Owner: Wreck. Connor already agreed the band.

### W-02 The plate no longer covers the hull and the hit line (withdrawn)
- Was: `wreckyard/src/main.gd:262-266` (plate from y 40) drew over `main.gd:203-208` (`HULL n`, y 42) and `main.gd:355-360` (`HIT -n`, y 66).
- With the plate at y 224 to 396 there is no overlap, so this finding is withdrawn. It is kept here so the line count matches the last pass.

### W-03 The four rows and the two buttons do not fit in 172 px at a thumb size (kept, sharpened — this is the loudest one now)
- File and line: `wreckyard/src/touch.gd:29-35` (rows) and `wreckyard/src/touch.gd:36-37` (`SHOP_BUY_POINT`, `SHOP_CLOSE_POINT`, radius 27 at `touch.gd:26`). The band is 172 px (`main.gd:262-266`, plate y 224 to 396).
- The arithmetic: four rows at the 44 px a thumb needs is 176 px, before a button. Two buttons of radius 27 need 54 px of their own. So the band cannot hold four rows plus two buttons at a usable size.
- The change I would make, two options, and Connor picks one: (a) four rows inside the band at 43 px each and the two buttons under the band at y 424, clear of the plate; or (b) three item rows and the purchase line inside the band at 44 px, and BUY and CLOSE on the plate's bottom edge, so the buttons and the last row share the band's lowest 54 px. Either keeps his rule that the words and the buttons never land on each other. (a) is the one a thumb likes better, because the buttons then sit lower.
- Owner: Connor picks (a) or (b) before 0.6.7 is installed tonight. Wreck builds it. This is the one finding that changes what he sees tonight.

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
