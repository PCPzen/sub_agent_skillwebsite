#!/usr/bin/env python3
"""
build.py - generate the team for both harnesses from ONE source (src/).

  python3 build.py [--out dist/web-team] [--harness both|antigravity|claude] [--python python3]
                   [--profile default|economy|max] [--no-claude-hooks]

Output is a folder you copy into the root of your web project (merge, do not replace):
  .agents/agents/*.md  .agents/skills/web-orchestrator/  .agents/hooks.json      (Google Antigravity)
  .claude/agents/*.md  .claude/skills/web-orchestrator/  .claude/settings.json   (Claude Code)
  .webteam/{tools,ownership.json,gates.json,webteam.config.example.json}
  docs/{PROTOCOL.md,LESSONS.md,STATUS.md,TASKS.md,templates/...}  webteam.config.json  .impeccable/config.json
Standard library only.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
sys.path.insert(0, str(HERE / "tools"))
from common import Ownership, parse_frontmatter, render_ownership_table  # noqa: E402

AG_TOOLS = {
    "read": ["read_file", "view_file", "list_dir", "find_by_name", "grep_search"],
    "write": ["write_file", "edit_file", "write_to_file", "replace_file_content", "multi_replace_file_content"],
    "shell": ["run_command"],
    "web": ["search_web", "read_url_content"],
    "image": ["generate_image"],
}
CC_TOOLS = {
    "read": ["Read", "Glob", "Grep"],
    "write": ["Write", "Edit", "MultiEdit"],
    "shell": ["Bash"],
    "web": ["WebSearch", "WebFetch"],
    "image": [],
}
# Antigravity documents: inherit | flash | pro.  Claude Code: inherit | sonnet | opus | haiku.
# v4: 3-tier smart model routing (critical | deep | fast)
PROFILES = {
    "default": {
        "ag": {"critical": "pro", "deep": "inherit", "fast": "flash"},
        "cc": {"critical": "opus", "deep": "inherit", "fast": "sonnet"},
    },
    "economy": {
        "ag": {"critical": "inherit", "deep": "flash", "fast": "flash"},
        "cc": {"critical": "sonnet", "deep": "sonnet", "fast": "haiku"},
    },
    "max": {
        "ag": {"critical": "pro", "deep": "pro", "fast": "inherit"},
        "cc": {"critical": "opus", "deep": "opus", "fast": "inherit"},
    },
}
POLICIES = {"off", "auto", "eager", "sandbox"}

PREAMBLE = ("Before anything else read your inline task pack `docs/context/{name}.md` "
            "(it already embeds core protocol rules and your relevant lessons; read `docs/PROTOCOL.md` only if you need extra detail). "
            "You start with no memory; if the pack is missing, stop with status BLOCKED. "
            "End by writing your handoff to `docs/handoffs/NN-{name}.md` (template `docs/templates/handoff.md`).\n\n")


def split_agent(path):
    text = path.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    return fm, body.lstrip("\n")


def yaml_list(items, indent=""):
    return "".join(f"{indent}  - {i}\n" for i in items)


def one_line(s):
    return re.sub(r"\s+", " ", s).strip().replace('"', "'")


def render_agent(fm, body, harness, profile):
    name = fm["name"]
    caps = fm.get("caps") or []
    tier = fm.get("tier", "deep")
    if harness == "antigravity":
        tools = [t for c in caps for t in AG_TOOLS[c]]
        policy = fm.get("policy", "off")
        if policy not in POLICIES:
            raise SystemExit(f"{name}: bad policy {policy}")
        if "shell" not in caps:
            policy = "off"
        head = ["---", f"name: {name}", f'description: "{one_line(fm["description"])}"', "tools:"]
        head += [f"  - {t}" for t in tools]
        head += ["mainAgent: false", "subagent: true",
                 f"model: {PROFILES[profile]['ag'][tier]}", f"commandExecutionPolicy: {policy}", "---"]
    else:
        tools = [t for c in caps for t in CC_TOOLS[c]]
        head = ["---", f"name: {name}", f'description: "{one_line(fm["description"])}"',
                f"tools: {', '.join(tools)}", f"model: {PROFILES[profile]['cc'][tier]}", "---"]
    return "\n".join(head) + "\n" + PREAMBLE.format(name=name) + body.rstrip() + "\n"


def merge_json(path, patch_fn):
    cur = {}
    if path.exists():
        try:
            cur = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            cur = {}
    patch_fn(cur)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cur, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "dist" / "web-team"))
    ap.add_argument("--harness", default="both", choices=["both", "antigravity", "claude"])
    ap.add_argument("--python", default="auto", help="Python executable for hooks ('auto' picks python on Windows, python3 elsewhere)")
    ap.add_argument("--profile", default="default", choices=sorted(PROFILES))
    ap.add_argument("--no-claude-hooks", action="store_true")
    a = ap.parse_args()
    if a.python == "auto":
        a.python = "python" if sys.platform == "win32" else "python3"

    out = Path(a.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    own = Ownership(json.loads((SRC / "ownership.json").read_text(encoding="utf-8")))
    agents = sorted((SRC / "agents").glob("*.md"))
    names = []
    for p in agents:
        fm, body = split_agent(p)
        if fm.get("name") != p.stem:
            raise SystemExit(f"{p.name}: name '{fm.get('name')}' must equal file name")
        if fm["name"] not in own.d["agents"]:
            raise SystemExit(f"{p.name}: agent has no entry in ownership.json")
        names.append(fm["name"])
        for harness, root in (("antigravity", ".agents"), ("claude", ".claude")):
            if a.harness not in ("both", harness):
                continue
            dest = out / root / "agents" / p.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(render_agent(fm, body, harness, a.profile), encoding="utf-8")
    missing = set(own.d["agents"]) - set(names)
    if missing:
        raise SystemExit("ownership.json agents without a source file: " + ", ".join(sorted(missing)))

    # skills
    for harness, root in (("antigravity", ".agents"), ("claude", ".claude")):
        if a.harness in ("both", harness):
            shutil.copytree(SRC / "skills", out / root / "skills")

    # hooks
    guard = f"{a.python} .webteam/tools/ownership_guard.py"
    if a.harness in ("both", "antigravity"):
        def ag(cur):
            cur["webteam-ownership-guard"] = {"enabled": True, "PreToolUse": [
                {"matcher": "*", "hooks": [{"type": "command", "command": guard, "timeout": 10}]}]}
        merge_json(out / ".agents" / "hooks.json", ag)
    if a.harness in ("both", "claude") and not a.no_claude_hooks:
        def cc(cur):
            cur.setdefault("hooks", {})["PreToolUse"] = [
                {"matcher": "Write|Edit|MultiEdit|NotebookEdit|Bash", "hooks": [
                    {"type": "command", "command": f'{a.python} "$CLAUDE_PROJECT_DIR/.webteam/tools/ownership_guard.py"',
                     "timeout": 10}]}]
        merge_json(out / ".claude" / "settings.json", cc)

    # tooling + data
    wt = out / ".webteam"
    shutil.copytree(HERE / "tools", wt / "tools", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for f in ("ownership.json", "gates.json"):
        shutil.copy(SRC / f, wt / f)
    shutil.copy(SRC / "webteam.config.example.json", wt / "webteam.config.example.json")
    shutil.copy(SRC / "webteam.config.example.json", out / "webteam.config.json")

    # docs skeleton
    docs = out / "docs"
    (docs / "templates").mkdir(parents=True)
    for f in ("handoff.md", "bug.md", "data-dictionary.md", "normalization-proof.md", "review.md"):
        shutil.copy(SRC / "templates" / f, docs / "templates" / f)
    for f in ("LESSONS.md", "STATUS.md", "TASKS.md"):
        shutil.copy(SRC / "templates" / f, docs / f)
    proto = (SRC / "protocol" / "PROTOCOL.md.tmpl").read_text(encoding="utf-8")
    proto = proto.replace("{{OWNERSHIP_TABLE}}", render_ownership_table(own).rstrip())
    (docs / "PROTOCOL.md").write_text(proto, encoding="utf-8")
    for d in ("handoffs", "context", "gates", "contracts", "02-architecture", "03-design/prototypes",
              "05-qa/bugs", "08-reviews", "10-design-review", "11-verification"):
        (docs / d).mkdir(parents=True, exist_ok=True)
        (docs / d / ".gitkeep").write_text("", encoding="utf-8")
    (docs / "contracts" / "CHANGELOG.md").write_text("# Contract changelog\n\n"
                                                      "One line per amendment: `- [G4] api.yaml: what changed and why`\n",
                                                      encoding="utf-8")

    # impeccable defaults (telemetry off) and gitignore hints
    (out / ".impeccable").mkdir()
    (out / ".impeccable" / "config.json").write_text(json.dumps({"telemetry": False}, indent=2) + "\n", encoding="utf-8")
    (out / ".gitignore.webteam").write_text(".webteam/state/\n.webteam/screens/\n", encoding="utf-8")

    print(f"built {len(names)} agents -> {out}  (harness={a.harness}, profile={a.profile})")


if __name__ == "__main__":
    main()
