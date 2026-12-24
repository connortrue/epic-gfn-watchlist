#!/usr/bin/env python3
"""Build AI_CODEBASE_MAP.md for epic-gfn-watchlist from disk. Stdlib only, deterministic."""
import os, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".git", ".cache", "__pycache__", "node_modules", "work"}
TEXT = {".py", ".sh", ".md", ".txt", ".json"}

COMMANDS = [
    ("cd epic-gfn-watchlist && python3 watchlist.py", "Epic freebies vs GeForce NOW catalog"),
    ("cd epic-gfn-watchlist && python3 weekly.py", "one combined Epic and GOG weekly digest"),
    ("cd epic-gfn-watchlist && python3 cloud_watchlist.py", "freebies vs all cloud services"),
    ("cd epic-gfn-watchlist && python3 weekly_cloud.py", "weekly multi-service digest"),
    ("cd epic-gfn-watchlist && python3 -m unittest -v test_toolkit", "toolkit tests"),
    ("cd epic-gfn-watchlist && python3 -m unittest -v test_cloud", "cloud parser and paging tests"),
    ("cd epic-gfn-watchlist && ./install_cron.sh", "install daily plus boot schedule; `--show`, `--remove`"),
    ("cd epic-gfn-watchlist && ./run_weekly.sh", "run weekly digest only if a rotation is unhandled"),
]
ENTRY = [
    ("epic-gfn-watchlist/watchlist.py", "Epic freebies vs GFN (CLAIM/OWNED/NOT FOR GFN/SKIP)"),
    ("epic-gfn-watchlist/weekly.py", "combined Epic and GOG digest, `--if-due` scheduler"),
    ("epic-gfn-watchlist/cloud_watchlist.py", "multi-service cloud compatibility check"),
    ("epic-gfn-watchlist/weekly_cloud.py", "weekly multi-service digest"),
    ("epic-gfn-watchlist/gog_watchlist.py", "GOG giveaways and free-to-keep"),
    ("epic-gfn-watchlist/epic_deals.py", "off-rotation 100%-off Epic deals via GraphQL"),
    ("epic-gfn-watchlist/parse_receipts.py", "Epic receipt emails to owned list"),
    ("epic-gfn-watchlist/audit_epic_library.py", "audit an existing Epic library export"),
    ("epic-gfn-watchlist/run_weekly.sh", "shell wrapper for cron/systemd"),
    ("epic-gfn-watchlist/install_cron.sh", "schedule installer"),
]
KEY = [
    ("epic-gfn-watchlist/toolkit_core.py", "shared catalog fetch, cache, slug match and verdict logic"),
    ("epic-gfn-watchlist/clouds.py", "cloud service catalog loaders and parsers"),
    ("epic-gfn-watchlist/watchlist.py", "Epic feed and GFN verdicts"),
    ("epic-gfn-watchlist/gog_watchlist.py", "GOG giveaway detection"),
    ("epic-gfn-watchlist/epic_deals.py", "off-rotation Epic 100%-off deals"),
    ("epic-gfn-watchlist/cloud_watchlist.py", "all-service matrix and buckets"),
    ("epic-gfn-watchlist/weekly.py", "Epic and GOG combined digest"),
    ("epic-gfn-watchlist/weekly_cloud.py", "multi-service weekly digest"),
    ("epic-gfn-watchlist/parse_receipts.py", "receipt parser"),
    ("epic-gfn-watchlist/test_toolkit.py", "offline toolkit tests"),
    ("epic-gfn-watchlist/test_cloud.py", "offline cloud tests"),
    ("epic-gfn-watchlist/install_cron.sh", "cron/systemd installer"),
    ("epic-gfn-watchlist/run_weekly.sh", "weekly run wrapper"),
    ("epic-gfn-watchlist/README.md", "run modes, verdicts and data sources"),
    ("epic-gfn-watchlist/SURVEY.md", "source and licence survey"),
]


def git(*a):
    p = subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else ""


def walk():
    out = []
    for d, dirs, names in os.walk(ROOT):
        dirs[:] = sorted(x for x in dirs if x not in SKIP and not (x.startswith(".") and x != ".github"))
        for n in sorted(names):
            if n.startswith("."):
                continue
            out.append(Path(d) / n)
    return sorted(out, key=lambda p: p.relative_to(ROOT).as_posix())


def tree(files, max_depth=4, max_lines=170):
    root = {}
    for p in files:
        parts = p.relative_to(ROOT).parts
        if len(parts) > max_depth:
            parts = parts[:max_depth] + ("…",)
        node = root
        for i, part in enumerate(parts):
            if part == "…":
                node.setdefault("…", None); break
            if i == len(parts) - 1:
                node[part] = None
            else:
                node = node.setdefault(part, {})
    lines = []

    def render(node, pre):
        items = sorted(node.items(), key=lambda kv: (isinstance(kv[1], dict) and bool(kv[1]), kv[0]))
        for i, (name, child) in enumerate(items):
            last = i == len(items) - 1
            lines.append(pre + ("└── " if last else "├── ") + name + ("/" if isinstance(child, dict) else ""))
            if isinstance(child, dict) and child and name != "…":
                render(child, pre + ("    " if last else "│   "))

    render(root, "")
    if len(lines) > max_lines:
        extra = len(lines) - max_lines
        lines = lines[:max_lines] + [f"└── … ({extra} more lines; see git tree)"]
    return lines


def main():
    files = walk()
    py = [p for p in files if p.suffix == ".py"]
    stems = {}
    for p in py:
        stems[p.stem] = p.relative_to(ROOT).as_posix()
        if p.name == "__init__.py":
            stems[p.parent.name] = p.relative_to(ROOT).as_posix()
    imports = {p.relative_to(ROOT).as_posix(): set() for p in py}
    used = {k: set() for k in imports}
    for p in py:
        rel = p.relative_to(ROOT).as_posix()
        for line in p.read_text(errors="replace").splitlines():
            m = re.match(r"\s*from\s+([A-Za-z_][\w\.]*)\s+import\b", line) or re.match(r"\s*import\s+([A-Za-z_][\w\.]*)", line)
            if m:
                t = stems.get(m.group(1).split(".")[0])
                if t and t != rel:
                    imports[rel].add(t)
    for s, ts in imports.items():
        for t in ts:
            used[t].add(s)
    branch = git("rev-parse", "--abbrev-ref", "HEAD") or "unknown"
    commit = git("rev-parse", "--short", "HEAD") or "unknown"
    date = git("log", "-1", "--format=%cI") or "unknown"
    recent = [x for x in git("log", "-12", "--format=%h %ad %s", "--date=short").splitlines() if x]
    out = [
        "# AI codebase map: epic-gfn-watchlist", "",
        "Read this file first in a fresh chat. Rebuild it from disk after each merge to main.", "",
        "## Snapshot", "", f"- Branch: `{branch}`", f"- Commit: `{commit}` ({date})", "",
        "## Tech stack", "",
        "- Python 3.8+ standard library only; no API keys, no third-party packages",
        "- `unittest` offline tests in `epic-gfn-watchlist/`",
        "- Optional cron or systemd user timer via `install_cron.sh`", "",
        "## Build and test commands", "",
    ]
    out += [f"- `{c}` — {n}" for c, n in COMMANDS]
    out += ["", "## Directory tree", "", "```text", *tree(files), "```", "",
            "## Entry points and routes", ""]
    out += [f"- `{e}` — {n}" for e, n in ENTRY]
    out += ["", "## Key files: imports and users", ""]
    for rel, note in KEY:
        if not (ROOT / rel).exists():
            continue
        imps = ", ".join(f"`{x}`" for x in sorted(imports.get(rel, set()))) or "none"
        users = [x for x in sorted(used.get(rel, set()))]
        if not users:
            base = Path(rel).name
            for p in files:
                if p.suffix not in TEXT:
                    continue
                pr = p.relative_to(ROOT).as_posix()
                if pr == rel or p.name in {"AI_CODEBASE_MAP.md", "AGENTS.md", "ai_codebase_map.py"}:
                    continue
                if base in p.read_text(errors="replace"):
                    users.append(pr)
        u = ", ".join(f"`{x}`" for x in sorted(users)[:8]) or "nothing else found"
        out.append(f"- `{rel}` — {note}. imports: {imps}. used by: {u}.")
    out += ["", "## Recent git context", "", f"Latest {len(recent)} commits on `{branch}`:", "", "```text", *recent, "```", ""]
    target = ROOT / "AI_CODEBASE_MAP.md"
    target.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {target.relative_to(ROOT)} ({target.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
