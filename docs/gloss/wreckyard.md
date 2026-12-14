# Gloss pass — Wreckyard (T-231)

Source: `connortrue/revvl`, branch `car-combat-0.2` at `ec6230f` ("Add the Wreckyard 0.6.6 debug APK").
APK: `releases/car-combat-0.6.6-debug.apk`. Code: `wreckyard/src/*.gd`, 12 scripts, 640x480 canvas (`wreckyard/src/touch.gd:11`).
Read only. I changed nothing. No build, no phone, no push to main.

What I looked at: the shop as it will read once the panel sits in its own band (T-230 already moved it to the top band), the driving screen under it, and the two other panels that share the screen (stats, result).

Would a person reading this cold do the right thing without asking? **Mostly no.** They would find SHOP, read three rows, and then have to reach into the top corner of the screen to pick one. Three findings below are layout, one is text size.

## Findings

### W-01 Two rows share one band and one thumb cannot reach them
- File and line: `wreckyard/src/touch.gd:29-35` (`SHOP_ITEM_POINTS` y 98/118/138, `SHOP_ROW_RECTS` y 88/108/128, each row 430x20) against `wreckyard/src/main.gd:262-266` (`shop_panel` at (72,40), 496x208).
- The change I would make: move the three rows down to y 150/198/246 and grow each row to 430x44, then put BUY at (392,306) and CLOSE at (496,306). Grow the plate to 300 tall. The top band still holds the words and nothing lands on a button; the rows move out of the top fifth of the screen and into thumb reach, and a row becomes a 44 px target instead of 20 px.
- Owner: Wreck builds the touch geometry. Connor agrees the new band, because it changes what he sees when he plays 0.6.6 tonight.

### W-02 The shop plate covers the hull line and the hit line
- File and line: `wreckyard/src/main.gd:262-266` (plate from y 40) against `wreckyard/src/main.gd:203-208` (`health_label` at y 42, "HULL n") and `wreckyard/src/main.gd:355-360` (`hit_label` at y 66, "HIT -n"). `shop_panel` is added after both labels (`main.gd:172-180`), so the 95 percent plate draws over them.
- The change I would make: start the plate at y 64 instead of y 40. The hull line and the hit line then read above the panel. Nothing else moves.
- Owner: Wreck. Connor agrees the look.

### W-03 The generator row touches the panel with one pixel to spare
- File and line: `wreckyard/src/main.gd:262-266` (plate bottom 40+208 = 248) against `wreckyard/src/touch.gd:28-31` (GEN+/GEN-/SHOP at y 276, `BUTTON_RADIUS` 27, so the top rim is 249).
- The change I would make: move the three buttons to y 296. That gives 21 px of clearance, and it stays clear if W-01 grows the plate by one line.
- Owner: Wreck.

### W-04 The stats panel is drawn under the shop and its numbers are 13 px
- File and line: `wreckyard/src/main.gd:231-238` (`stats_label`, font 13, four rows from y 118) and `wreckyard/src/main.gd:1006-1013` (`_show_shop_panel` hides `shop_panel`, `shop_label`, `shop_hint` and the front button layer, and does not hide the stats).
- The change I would make: hide `stats_label` and `stats_back` in `_show_shop_panel` the same way the shop words are hidden, and raise the stats font from 13 to 15. Battery, FPS, CPU and memory stay one line each.
- Owner: Wreck.

### W-05 The one hint under the shop is 13 px
- File and line: `wreckyard/src/main.gd:270-275` (`shop_hint`, font 13) and `wreckyard/src/main.gd:1000` (the text "Tap a row, then BUY").
- The change I would make: font 15, and `shop_hint` moves down with the plate in W-01.
- Owner: Wreck.

## What I did not touch
- Shop prices, coin rate, wave sizes, heal rate and the upgrade list are data. I said nothing about them.
- The `TAP` guard and the `TAP_MS`/`TAP_SLOP` limits in `main.gd:20-21` decide behaviour, so they are not mine. One note for whoever owns the rule: a slow tap of 700 ms on empty floor adds an object in the XR workroom; in Wreckyard the same slow press on the floor does nothing, so the two apps read differently under one thumb. That is a rule, and I changed nothing.
- Nothing was drawn on a phone and nothing was run. Every coordinate above comes from the source, not from a screenshot.
