# Gloss pass — Pokebot (T-231)

Source: `connortrue/revvl`, branch `t218` at `bd48e9b`. The app is hand-built Java, no Gradle:
`pokebot-client/src/com/connortrue/pokebot/app/MainActivity.java` (317 lines) and
`pokebot-client/src/com/connortrue/pokebot/core/Render.java` (129 lines). Screen text is built in `Render`, not in the layout.
Read only. I changed nothing.

What I looked at: the order the screen prints its lines, the sizes, what a thumb has to reach, and what happens on the Moto G in portrait.

Would a person reading this cold do the right thing without asking? **No.** The first line is one long sentence of numbers, and the line that says why the picture is old sits under the picture.

## Findings

### P-01 The run line is one long sentence of numbers
- File and line: `pokebot-client/src/com/connortrue/pokebot/core/Render.java:60-73` (`runLine`). One string carries turns, lead name, level, timestamp, age, state and reason. Printed at 16 sp at `MainActivity.java:129`, added with `MATCH_PARENT` width at `MainActivity.java:135` and wrapping enabled, so on a 360 dp phone it becomes four or five dense lines with no break between facts.
- The change I would make: split it into three lines of one fact each, 15 sp:
  `turns 4027 · lead CHARMANDER L12`, then `last turn 09:07:20, 1200 s ago`, then `state MOVING: walking north`.
  This is wording and layout only. `Render` already has every value; no new read and no new rule.
- Owner: Poke lane builds it. Connor agrees the three-line shape, because it changes what he sees.

### P-02 The fault line is under the picture
- File and line: `MainActivity.java:129-148`. Order is source, run, frame age, the frame `ImageView` (`setMinimumHeight` 220 dp at line 132), then Voters, decision, memory, Faults. `Render.java:29-34` puts the fault lines last in its own list as well.
- The change I would make: draw the Faults section, and the source line, above the frame. When the app is broken the fault is the only thing worth reading, and today it needs a scroll past a 220 dp black box to find.
- Owner: Poke lane.

### P-03 The only refresh control is at the bottom of a long scroll
- File and line: `MainActivity.java:158-176` (`baseEdit`, the Save button, the Fetch now button) at the end of the scrolling column built at `MainActivity.java:179-186`.
- The change I would make: move the "Fetch now" button up next to the source line, and leave the address field where it is. A person who wants a fresh frame should not have to scroll past every section to ask for one.
- Owner: Poke lane. Connor agrees, since the address block is the dev part.

### P-04 Small type on the two labels that matter when it fails
- File and line: `MainActivity.java:120` (source line, 13 sp) and `MainActivity.java:201-203` (`section`, 12 sp, used for Voters, Latest decision, Battle memory, Faults).
- The change I would make: 15 sp for the source line and 14 sp for the section titles. Body rows stay at 14 sp.
- Owner: Poke lane.

## What I did not touch
- No number, no state word and no threshold. `Render` decides what a fault says, and I did not change a word of it.
- The app asks for nothing at launch (`pokebot-client/app/AndroidManifest.xml:8-10`), which reads well and I left it.
- Not seen on the Moto G. The sizes above are `sp` values in the source, converted by nothing but the device.
