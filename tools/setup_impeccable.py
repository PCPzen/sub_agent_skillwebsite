#!/usr/bin/env python3
"""
Install the Impeccable design skill for this project and set safe defaults.

  python3 .webteam/tools/setup_impeccable.py [--providers antigravity,claude] [--hooks] [--dry-run]

What it does
  1. runs `npx impeccable@<pinned> install --yes --providers=... --project [--no-hooks]`
  2. writes .impeccable/config.json with "telemetry": false (merged, never overwritten)
  3. checks the skill landed where the harness reads it

Things you should know before running (also printed):
  * the installer downloads the skill bundle from impeccable.style, so the machine needs normal internet access
  * the skill itself fetches a catalogue of visual directions from impeccable.style when a new design starts;
    telemetry=false only stops the anonymous "which direction was shown/picked" record, not that request
  * --hooks (Claude Code etc.) installs a command hook that runs outside model approval; Antigravity has no
    Impeccable hook, which is why this project runs `impeccable detect` as an explicit gate instead
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_config, load_json, root_from_script, save_json  # noqa: E402

SKILL_DIRS = {"antigravity": [".agent/skills/impeccable", ".agents/skills/impeccable"],
              "claude": [".claude/skills/impeccable"], "codex": [".agents/skills/impeccable"],
              "cursor": [".cursor/skills/impeccable"], "gemini": [".gemini/skills/impeccable"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--providers", default="antigravity")
    ap.add_argument("--hooks", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    root = root_from_script(__file__)
    ver = (load_config(root).get("impeccable") or {}).get("version", "4.8.2")
    cmd = ["npx", "--yes", f"impeccable@{ver}", "install", "--yes", f"--providers={a.providers}", "--project"]
    if not a.hooks:
        cmd.append("--no-hooks")
    cfg_path = root / ".impeccable" / "config.json"
    cfg = load_json(cfg_path, {}) or {}
    cfg["telemetry"] = False
    print("command:", " ".join(cmd))
    if a.dry_run:
        print("dry-run: would also write", cfg_path.relative_to(root), json.dumps(cfg))
        return 0
    save_json(cfg_path, cfg)
    print("wrote .impeccable/config.json (telemetry off). Also set DO_NOT_TRACK=1 in your shell profile.")
    try:
        rc = subprocess.call(cmd, cwd=str(root), env={**os.environ, "DO_NOT_TRACK": "1"})
    except FileNotFoundError:
        print("npx not found: install Node.js 18+ first")
        return 1
    if rc != 0:
        print("installer failed (offline, blocked network, or old Node). Fallback: git submodule add "
              "https://github.com/pbakaus/impeccable vendor/impeccable && npx impeccable link --source=vendor/impeccable "
              f"--providers={a.providers}")
        return rc
    ok = []
    for prov in a.providers.split(","):
        found = [d for d in SKILL_DIRS.get(prov, []) if (root / d / "SKILL.md").exists()]
        ok.append((prov, found))
        print(f"  {prov}: " + (f"skill found at {found[0]}" if found else "SKILL.md NOT found: check `npx impeccable install` output"))
    return 0 if all(f for _, f in ok) else 1


if __name__ == "__main__":
    sys.exit(main())
