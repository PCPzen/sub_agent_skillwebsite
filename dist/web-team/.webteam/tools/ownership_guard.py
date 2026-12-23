#!/usr/bin/env python3
"""
PreToolUse hook: stops agents writing outside their lane and blocks a few destructive actions.

Works as a hook for Google Antigravity (.agents/hooks.json) and Claude Code (.claude/settings.json).
Reads the hook JSON on stdin, writes the decision on stdout. It FAILS OPEN: if anything inside the
guard breaks, the call is allowed and the error is logged, so a bug here can never freeze the project.

Who is acting?  (first match wins)
  1. an agent name in the hook payload (agent_type / agentName / ...), if the harness provides one
  2. env WEBTEAM_AGENT
  3. .webteam/state/current-agent.json written by `webteam.py activate <gate> <agent...>`
     - one agent  -> strict check for that agent
     - several    -> a path is allowed if ANY active agent may write it (cross-lane writes between
                     parallel agents are then caught by ownership_audit.py at merge/gate time)
     - none       -> only the global rules below apply (the orchestrator is working)
Global rules (always): never write .git, real .env files, node_modules, agent/harness config, the
.webteam tooling; never write outside the workspace (tmp dirs and the harness artifact dir excepted).
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Ownership, load_json, now_iso, root_from_script  # noqa: E402

AG_WRITE = {"write_file", "edit_file", "write_to_file", "replace_file_content", "multi_replace_file_content"}
CC_WRITE = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
AG_SHELL = {"run_command"}
CC_SHELL = {"Bash"}
PATH_KEYS = ["Path", "TargetFile", "AbsolutePath", "FilePath", "file_path", "path", "target_file", "notebook_path"]
AGENT_KEYS = ["agent_type", "agentType", "agentName", "agent_name", "subagent_type", "subagentType", "agent"]

DANGEROUS_SHELL = [
    (r"\bgit\s+push\b.*(--force|-f\b)", "force-push is not allowed"),
    (r"\bgit\s+reset\s+--hard\b", "git reset --hard is not allowed"),
    (r"\bgit\s+clean\s+-[a-z]*f", "git clean -f is not allowed"),
    (r"\brm\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*r[a-zA-Z]*\s+(/|~|\.\.|\.git\b|\$HOME)", "recursive delete of a protected location"),
    (r"\bsudo\b", "sudo is not allowed"),
    (r"(curl|wget)[^|;]*\|\s*(sudo\s+)?(sh|bash|zsh)", "piping a download into a shell is not allowed"),
    (r"(?i)\bDROP\s+DATABASE\b", "destructive DDL: DROP DATABASE is blocked"),
    (r"(?i)\bDROP\s+SCHEMA\b", "destructive DDL: DROP SCHEMA is blocked"),
    (r"(?i)\bTRUNCATE\s+TABLE\b", "destructive DDL: TRUNCATE TABLE is blocked in ad-hoc shell commands"),
]
PROTECTED_SHELL = [r"\.webteam/(tools|ownership\.json|gates\.json)", r"(^|[\s/])\.agents?/", r"(^|[\s/])\.claude/",
                   r"(^|[\s/])\.env(\.(?!example)[\w.-]+)?(\s|$|['\"])"]
WRITE_VERBS = r"(>>?|\btee\b|\bsed\s+-i|\brm\b|\bmv\b|\bcp\b|\bchmod\b|\btruncate\b|\bdd\b|\bln\b)"


def log(root, rec):
    try:
        d = Path(root) / ".webteam" / "state"
        d.mkdir(parents=True, exist_ok=True)
        with (d / "guard.log").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": now_iso(), **rec}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def parse_payload(data):
    if "toolCall" in data:
        tc = data.get("toolCall") or {}
        roots = data.get("workspacePaths") or []
        return ("ag", tc.get("name", ""), tc.get("args") or {}, roots[0] if roots else None,
                data.get("artifactDirectoryPath"))
    return ("cc", data.get("tool_name", ""), data.get("tool_input") or {}, data.get("cwd"), None)


def pick_path(args):
    for k in PATH_KEYS:
        v = args.get(k)
        if isinstance(v, str) and v:
            return v
    return None


def active_agents(data, root):
    for k in AGENT_KEYS:
        v = data.get(k)
        if isinstance(v, str) and v:
            return [v], "payload"
    env = os.environ.get("WEBTEAM_AGENT")
    if env:
        return [env], "env"
    st = load_json(Path(root) / ".webteam" / "state" / "current-agent.json", {}) or {}
    agents = [a for a in st.get("agents", []) if isinstance(a, str)]
    return agents, "state"


def evaluate(data):
    fmt, tool, args, ws, artifact_dir = parse_payload(data)
    root = Path(ws) if ws and Path(ws).is_dir() and (Path(ws) / ".webteam").is_dir() else root_from_script(__file__)
    own = Ownership.load(root)
    write_tools, shell_tools = (AG_WRITE, AG_SHELL) if fmt == "ag" else (CC_WRITE, CC_SHELL)
    agents, src = active_agents(data, root)

    if tool in shell_tools:
        cmd = args.get("CommandLine") or args.get("command") or args.get("Command") or ""
        for pat, why in DANGEROUS_SHELL:
            if re.search(pat, cmd):
                return fmt, "deny", f"Blocked command: {why}.", tool, cmd[:120], agents
        if re.search(WRITE_VERBS, cmd) and any(re.search(p, cmd) for p in PROTECTED_SHELL):
            return fmt, "deny", ("Blocked: the command would modify a protected location (.agents/, .claude/, "
                                 ".webteam/tools, real .env). Ask the orchestrator."), tool, cmd[:120], agents
        return fmt, "allow", "", tool, cmd[:120], agents

    if tool not in write_tools:
        return fmt, "allow", "", tool, "", agents

    raw = pick_path(args)
    if not raw:
        return fmt, "allow", "", tool, "", agents
    p = Path(raw)
    p = p if p.is_absolute() else (root / p)
    try:
        resolved = p.resolve()
    except OSError:
        resolved = p
    rel = None
    try:
        rel = resolved.relative_to(root.resolve()).as_posix()
    except ValueError:
        pass

    if rel is None:
        allowed_outside = [Path(tempfile.gettempdir()).resolve()]
        if artifact_dir:
            allowed_outside.append(Path(artifact_dir).resolve())
        if any(str(resolved).startswith(str(a)) for a in allowed_outside):
            return fmt, "allow", "", tool, str(resolved), agents
        return fmt, "deny", f"Blocked: {raw} is outside the workspace.", tool, str(resolved), agents

    hit = own.global_deny(rel)
    if hit:
        return fmt, "deny", (f"Blocked: {rel} is protected ({hit}). Agents never edit agent/harness config, "
                              "tooling, .git or real .env files; ask the orchestrator."), tool, rel, agents

    if not agents:
        return fmt, "allow", "", tool, rel, agents
    unknown = [a for a in agents if a not in own.agents() and a != "orchestrator"]
    if unknown and len(agents) == 1:   # unrecognised caller name: do not guess
        return fmt, "allow", "", tool, rel, agents
    if any(own.allowed(rel, a) for a in agents):
        return fmt, "allow", "", tool, rel, agents
    owners = [o for o in own.owners(rel)] or ["(no one: ask the orchestrator to add an ownership rule)"]
    who = agents[0] if len(agents) == 1 else "the active agents (" + ", ".join(agents) + ")"
    return fmt, "deny", (f"Ownership: {rel} is not in the lane of {who}. Owner: {', '.join(owners)}. "
                          "Write a Change Request in your handoff instead of editing it."), tool, rel, agents


def emit(fmt, decision, reason):
    if fmt == "ag":
        out = {"decision": decision}
        if reason:
            out["reason"] = reason
        print(json.dumps(out, ensure_ascii=False))
    elif decision == "deny":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}, ensure_ascii=False))


def main():
    fmt, decision, reason = "ag", "allow", ""
    root = root_from_script(__file__)
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        fmt, decision, reason, tool, target, agents = evaluate(data)
        if decision == "deny" or os.environ.get("WEBTEAM_GUARD_VERBOSE"):
            log(root, {"tool": tool, "target": target, "agents": agents, "decision": decision, "reason": reason})
    except Exception as e:  # fail open, but leave a trace
        log(root, {"error": repr(e)})
        decision, reason = "allow", ""
    emit(fmt, decision, reason)
    sys.exit(0)


if __name__ == "__main__":
    main()
