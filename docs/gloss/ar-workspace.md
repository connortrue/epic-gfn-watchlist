# Gloss pass — AR workspace and dashboard (T-231)

Two things are read on the Revvl under this name, and I pass both:

1. the XR workroom, stage 0: `connortrue/revvl`, branch `forge` at `451dc30`, `xr/scripts/main.gd` (288 lines), `xr/scripts/room_view.gd` (166 lines).
2. the mesh page the dashboard reads: `connortrue/revvl` `revvl-web.py` (559 lines), on `main` and on `forge`.

Read only. I changed nothing. I did not install the build 184 APK and did not look at a screen.

Would a person reading this cold do the right thing without asking? **Partly.** In the workroom, tapping the floor adds an object and the labels say so. What is missing is room for the words: the panel is a fixed 560 px wide, and the names of the objects pile on each other in the view.

## Findings

### A-01 The workroom panel is a fixed 560 px, so it crowds a phone
- File and line: `xr/scripts/main.gd:232-236` (`panel.position` 24,24 and `custom_minimum_size` 560 wide) and `xr/scripts/main.gd:245-247` (`name_label`, font 30).
- The change I would make: anchor the panel left and right at 24 px instead of fixing its width, and drop the name to 26. A long object name then wraps in the space that exists rather than pushing the panel across the screen.
- Owner: XR lane.

### A-02 The status line runs past the right edge
- File and line: `xr/scripts/main.gd:278-283` (`status_label`, `offset_right = 720`). The workroom canvas is 640 wide in the same style as the other two apps, so 720 is 80 px off the screen, and the "Saved room.json at …" line is cut when it is long.
- The change I would make: `offset_right = -24` with the bottom-left preset, and `autowrap_mode` on, the way `note_label` already has it at `main.gd:254`.
- Owner: XR lane.

### A-03 Object names pile up on top of each other
- File and line: `xr/scripts/room_view.gd:98-105` (a `Label3D` per marker, `font_size` 48, `pixel_size` 0.0025, so 12 cm tall, billboarded, always on).
- The change I would make: draw the name only for the selected marker, and keep the dot for the rest. Two objects 30 cm apart today print two names in the same 12 cm of air.
- Owner: XR lane. Connor agrees the look, because it changes what he sees in the room.

### A-04 The note panel grows until it meets the Save button
- File and line: `xr/scripts/main.gd:249-257` (`note_label`, autowrap, 520 px minimum) inside the panel at `main.gd:232-243`, against the Save button at `main.gd:259-268` (bottom right, 200x72, 24 px from the edges).
- The change I would make: cap the panel at 180 px tall and clip the note. A long note today walks the panel down to the button.
- Owner: XR lane.

### A-05 On the mesh page the two smallest lines carry the meaning
- File and line: `revvl-web.py:87` and `revvl-web.py:323` (`font-size:0.9em`, colour `#666`), which print "Answers are saved in full on the phone…" and the timestamp and model line under every answer.
- The change I would make: 1em and `#444`. Nothing else on that page needs a change: it has a viewport meta at line 66 and images are capped at 100 percent at line 330, so it already fits a phone.
- Owner: mesh page lane. This one is wording and colour only.

## What I did not touch
- `TAP_MS` 700 and `TAP_SLOP` 16 at `main.gd:20-21` decide behaviour: a slow tap adds an object. That is a rule, not a badly written line, so I named it and changed nothing.
- Room data, object ids, the save path and the FloorSense seam are not mine.
- The dashboard app (`connortrue/mesh-dashboard`) draws what the page gives it. I read its three screens and left them alone: its labels are already 12-17 sp on a dark ground, and its only fault is the one the roster already records, that the paths are guesses.
