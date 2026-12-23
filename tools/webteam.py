#!/usr/bin/env python3
"""
webteam.py - the orchestrator's control panel (v4).  python3 .webteam/tools/webteam.py <command> ...

  mode <lean|full|feature|bugfix>              set the project mode (stored in .webteam/state/mode.json)
  activate <gate> <agent> [agent...]           tell the ownership guard who is working (before dispatch)
  deactivate                                   clear it (orchestrator is working again)
  context <agent> --gate G4 --inputs a,b --outputs c,d --acceptance "..." [--notes "..."]
                                               write the agent's inline clean-start task pack docs/context/<agent>.md
  gate <G0..G9|F1|BF> [--mode m] [--checkpoint] [--skip-impeccable] [--no-cache] [--json]
  route-failures <gate>                        auto-generate fix task packs from docs/gates/<gate>.json failures
  audit [--agent A] [--base REF] [--head REF] [--strict]
  verify [--rerun] [files...]                  validate handoffs, optionally re-run their evidence
  own show | own add <agent> <glob> | own remove <agent> <glob>
  status                                       current mode, active agents, last gate results
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import (Ownership, load_json, now_iso, read_text, render_ownership_table, root_from_script, save_json)  # noqa: E402

ROOT = root_from_script(__file__)
STATE = ROOT / ".webteam" / "state"


def get_mode(default="full"):
    return (load_json(STATE / "mode.json", {}) or {}).get("mode", default)


def arg_after(args, flag, default=None):
    if flag in args:
        i = args.index(flag)
        if i + 1 < len(args):
            return args[i + 1]
    return default


def cmd_mode(a):
    if not a or a[0] not in ("lean", "full", "feature", "bugfix"):
        sys.exit("usage: mode <lean|full|feature|bugfix>")
    save_json(STATE / "mode.json", {"mode": a[0], "set": now_iso()})
    print("mode =", a[0])


def cmd_activate(a):
    if len(a) < 2:
        sys.exit("usage: activate <gate> <agent> [agent...]")
    own = Ownership.load(ROOT)
    bad = [x for x in a[1:] if x not in own.agents()]
    if bad:
        sys.exit(f"unknown agent(s): {', '.join(bad)}; known: {', '.join(own.agents())}")
    save_json(STATE / "current-agent.json", {"gate": a[0], "agents": a[1:], "since": now_iso()})
    print(f"active: {', '.join(a[1:])} (gate {a[0]})")


def cmd_deactivate(a):
    save_json(STATE / "current-agent.json", {"gate": None, "agents": [], "since": now_iso()})
    print("no active agents")


def _relevant_lessons(agent):
    text = read_text(ROOT / "docs" / "LESSONS.md") or ""
    role_short = agent.split("-")[0]
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("- "):
            continue
        tags = re.findall(r"\[([a-z0-9_-]+)\]", s.lower())
        # Include if tagged with agent, role prefix, 'all', or has no agent-specific tag (e.g. only date/bug id)
        agent_tags = [t for t in tags if t in ("all", "frontend", "backend", "security", "qa", "design", "devops", "architect", "debugger", "prisma", "ui", agent)]
        if not agent_tags or "all" in agent_tags or agent in agent_tags or role_short in agent_tags:
            out.append(s)
    return out[:15]


def cmd_context(a):
    if not a:
        sys.exit("usage: context <agent> --gate G --inputs a,b --outputs c,d --acceptance '...'")
    agent = a[0]
    own = Ownership.load(ROOT)
    if agent not in own.agents():
        sys.exit(f"unknown agent {agent}")
    inputs = [x for x in (arg_after(a, "--inputs", "") or "").split(",") if x.strip()]
    outputs = [x for x in (arg_after(a, "--outputs", "") or "").split(",") if x.strip()]
    missing = [i for i in inputs if not list(ROOT.glob(i.strip()))]
    lessons = _relevant_lessons(agent)
    lines = [f"# Task pack: {agent}", "",
             f"- Gate: {arg_after(a, '--gate', '?')}   Mode: {get_mode()}   Written: {now_iso()}",
             "- You start with NO memory. This inline pack contains your briefing, core rules, and relevant lessons.", "",
             "## Core rules (inlined from PROTOCOL.md)",
             "- Stay strictly inside your owned file lane; file a Change Request (CR) for out-of-lane edits.",
             "- Evidence is mandatory: run commands and record `$ <cmd>` + `exit: <N>` in your handoff.",
             "- Missing input or blocked >1 attempt -> stop with `status: BLOCKED`.",
             "- Minimal diffs, no invented facts, no secrets in code.", "",
             "## Relevant lessons (inlined from docs/LESSONS.md)"] + (lessons or ["- (none yet)"]) + [
             "", "## Goal", arg_after(a, "--goal", "(see acceptance)"), "",
             "## Read first (inputs)"] + [f"- `{i.strip()}`" + ("  (MISSING: report BLOCKED)" if i in missing else "") for i in inputs] + \
            ["", "## Deliver (outputs)"] + [f"- `{o.strip()}`" for o in outputs] + \
            ["", "## Acceptance (checkable)", arg_after(a, "--acceptance", "(none given: ask via BLOCKED)"), "",
             "## Notes / constraints / ASSUMPTIONs in force", arg_after(a, "--notes", "(none)"), "",
             "## Your lane (enforced)"] + [f"- `{g}`" for g in own.d["agents"][agent]] + ["",
             f"Finish with `docs/handoffs/<NN>-{agent}.md`."]
    p = ROOT / "docs" / "context" / f"{agent}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", p.relative_to(ROOT).as_posix(), ("(WARNING missing inputs: " + ", ".join(missing) + ")") if missing else "")


def cmd_gate(a):
    import gate_check
    if not a:
        sys.exit("usage: gate <G>")
    mode = arg_after(a, "--mode", get_mode())
    sys.exit(gate_check.main_gate(ROOT, a[0], mode, "--json" in a, "--checkpoint" in a,
                                  "--skip-impeccable" in a, "--no-cache" in a))


def _infer_owner(check_name, detail, own):
    # 1. Try matching explicit file paths mentioned in detail (e.g., src/components/A.tsx:12)
    for m in re.findall(r"([A-Za-z0-9_./-]+\.[A-Za-z0-9]+)(?::\d+)?", detail or ""):
        p = m.lstrip("./")
        for agent in own.agents():
            if agent == "debugger":
                continue
            if own.allowed(p, agent):
                return agent
    # 2. Fallback to check name / detail keywords
    blob = f"{check_name} {detail}".lower()
    if any(k in blob for k in ("security", "secret", "owasp")):
        return "security-reviewer"
    if any(k in blob for k in ("critique", "design", "prototype")):
        return "ux-ui-designer"
    if any(k in blob for k in ("raw color", "colour", "impeccable", "slop", "i18n", "frontend")):
        return "frontend-dev"
    if any(k in blob for k in ("prisma", "backend", "api/", "actions/", "migration")):
        return "backend-dev"
    if any(k in blob for k in ("typegen", "contract", "openapi")):
        return "solution-architect"
    if any(k in blob for k in ("e2e", "qa", "test", "smoke")):
        return "qa-tester"
    if any(k in blob for k in ("ci ", "workflow", "docker", "runbook", "deploy")):
        return "devops-engineer"
    if any(k in blob for k in ("a11y", "perf", "audit")):
        return "a11y-perf-auditor"
    return "debugger"


def cmd_route_failures(a):
    if not a:
        sys.exit("usage: route-failures <gate>")
    gate = a[0]
    rec = load_json(ROOT / "docs" / "gates" / f"{gate}.json")
    if not rec:
        sys.exit(f"no gate report at docs/gates/{gate}.json (run `webteam.py gate {gate}` first)")
    fails = [r for r in rec.get("results", []) if r.get("status") == "FAIL"]
    if not fails:
        print(f"{gate}: 0 failures to route")
        return
    own = Ownership.load(ROOT)
    grouped = {}
    for r in fails:
        owner = _infer_owner(r.get("check", ""), r.get("detail", ""), own)
        grouped.setdefault(owner, []).append(r)
    for agent, items in sorted(grouped.items()):
        bullets = "\n".join(f"- **{it['check']}**: {it.get('detail', '')}" for it in items)
        cmd_context([
            agent,
            "--gate", gate,
            "--goal", f"Fix {len(items)} failing check(s) from gate {gate}",
            "--inputs", f"docs/gates/{gate}.json",
            "--outputs", "(fix files in your lane so gate passes)",
            "--acceptance", f"All routed {gate} checks pass when re-running `webteam.py gate {gate}`",
            "--notes", bullets,
        ])
    print(f"routed {len(fails)} failure(s) from {gate} to: {', '.join(sorted(grouped))}")


def passthrough(script, a):
    sys.exit(subprocess.call([sys.executable, os.path.join(HERE, script), *a]))


def cmd_own(a):
    own = Ownership.load(ROOT)
    path = ROOT / ".webteam" / "ownership.json"
    if not a or a[0] == "show":
        print(render_ownership_table(own))
        return
    if a[0] in ("add", "remove") and len(a) == 3:
        agent, glob = a[1], a[2]
        if agent not in own.d["agents"] and agent != "orchestrator":
            sys.exit(f"unknown agent {agent}")
        lst = own.d["orchestrator"] if agent == "orchestrator" else own.d["agents"][agent]
        if a[0] == "add" and glob not in lst:
            lst.append(glob)
        if a[0] == "remove" and glob in lst:
            lst.remove(glob)
        save_json(path, own.d)
        proto = ROOT / "docs" / "PROTOCOL.md"
        if proto.exists():
            t = proto.read_text(encoding="utf-8")
            s, e = "<!-- OWNERSHIP_TABLE_START -->", "<!-- OWNERSHIP_TABLE_END -->"
            if s in t and e in t:
                t = t[:t.index(s) + len(s)] + "\n" + render_ownership_table(own) + t[t.index(e):]
                proto.write_text(t, encoding="utf-8")
        print(f"{a[0]} {glob} for {agent}: ok (PROTOCOL.md table refreshed)")
        return
    sys.exit("usage: own show | own add <agent> <glob> | own remove <agent> <glob>")


def cmd_status(a):
    print("mode:", get_mode())
    cur = load_json(STATE / "current-agent.json", {}) or {}
    print("active agents:", ", ".join(cur.get("agents", [])) or "none")
    gd = ROOT / "docs" / "gates"
    if gd.exists():
        for f in sorted(gd.glob("*.json")):
            r = load_json(f, {})
            print(f"  {r.get('gate')}: {'PASSED' if r.get('passed') else 'FAILED'}  ({r.get('time')}, mode {r.get('mode')})")


COMMANDS = {"mode": cmd_mode, "activate": cmd_activate, "deactivate": cmd_deactivate, "context": cmd_context,
            "gate": cmd_gate, "route-failures": cmd_route_failures, "own": cmd_own, "status": cmd_status,
            "audit": lambda a: passthrough("ownership_audit.py", a), "verify": lambda a: passthrough("verify_handoff.py", a)}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(2)
    COMMANDS[sys.argv[1]](sys.argv[2:])
