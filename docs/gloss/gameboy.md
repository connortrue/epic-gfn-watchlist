# Gloss pass — Gameboy project (T-231)

Source: `connortrue/revvl`, `main` at `992bf8f`. The Game Boy is a phone node in the mesh: its agent data sits at `data/agents/gameboy/moves.jsonl`, the bridge and the run write its turns, and the roster lists its SSH key and the double press test.

**Nothing of its own a person looks at.** The two screens a person actually sees on that handheld are the Pokebot app (passed separately, `docs/gloss/pokebot.md`) and the mesh page (passed under `docs/gloss/ar-workspace.md`, finding A-05). This project is the node behind them.

Where I looked: the `main` tree of `revvl`, the `docs/` folder in it (`menu-navigation.md`, `tomorrow-run.md`), and the roster's Part 3 line about the double press. No screen, page or APK belongs to this name alone.

If it should have a screen of its own, that is new work. The one thing worth naming today is a rule, not a layout: the double press has three possible causes and one test to run first, and the roster already says so.
