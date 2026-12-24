# Agent instructions

## Start here

Read `AI_CODEBASE_MAP.md` first in a fresh chat. It gives the snapshot, tech stack, real build and test commands, directory tree, entry points, key files and recent git context.

After each merge to main, rebuild the map and commit it:

```
python3 tools/ai_codebase_map.py
```

The script uses only the Python standard library and reads the repo from disk. Do not edit `AI_CODEBASE_MAP.md` by hand.

The code lives in `epic-gfn-watchlist/`. Run the two `unittest` commands listed in the map before you commit a code change. Sources and licences are in `epic-gfn-watchlist/README.md` and `SURVEY.md`.
