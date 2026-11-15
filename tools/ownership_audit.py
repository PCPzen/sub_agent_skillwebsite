#!/usr/bin/env python3
"""
Deterministic ownership audit. Unlike the hook (which needs to know who is acting) this works from git:

  --agent A --base REF [--head REF]   every file changed by A (in a branch/worktree) must be A's.
  (no --agent)                        manifest mode: each handoff's declared files must be in the
                                      declarer's lane; with --strict, any changed file nobody declared
                                      is also a violation.

Base defaults to the latest `webteam/G*-pass` tag, else HEAD, else "everything is new".
Exit 0 = clean, 1 = violations.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (Ownership, changed_files, clean_list, diff_between, load_config, parse_frontmatter,  # noqa: E402
                    read_text, root_from_script)


def handoffs(root):
    out = {}
    for f in sorted((Path(root) / "docs" / "handoffs").glob("*.md")):
        fm, _ = parse_frontmatter(read_text(f) or "")
        agent = fm.get("agent")
        if not agent:
            continue
        declared = set(clean_list(fm.get("files_created")) + clean_list(fm.get("files_modified")))
        out.setdefault(agent, set()).update(d.replace("\\", "/") for d in declared)
    return out


def audit(root, own, agent=None, base=None, head=None, strict=False, undeclared="warn"):
    violations, warnings = [], []
    if head:
        changed = diff_between(root, base or "HEAD", head)
    else:
        changed = changed_files(root, base)
    changed = [f for f in changed if not own.audit_ignored(f)]
    declared_by = handoffs(root)

    def check_lane(f, a):
        hit = own.global_deny(f)
        if hit:
            return f"{f}: protected file ({hit}) changed"
        if not own.allowed(f, a):
            return f"{f}: changed by {a} but owned by {', '.join(own.owners(f)) or 'nobody'}"
        return None

    if agent:
        for f in changed:
            v = check_lane(f, agent)
            if v:
                violations.append(v)
        declared = declared_by.get(agent)
        if declared is not None:
            for f in changed:
                if f not in declared:
                    (violations if undeclared == "error" else warnings).append(
                        f"{f}: changed but not listed in {agent}'s handoff files_created/files_modified")
    else:
        union = set()
        for a, files in declared_by.items():
            union |= files
            if a != "orchestrator" and a not in own.agents():
                violations.append(f"handoff agent '{a}' is not a known agent")
                continue
            for f in files:
                if own.audit_ignored(f):
                    continue
                v = check_lane(f, a)
                if v:
                    violations.append(v.replace("changed by", "declared by"))
        for f in changed:
            hit = own.global_deny(f)
            if hit:
                violations.append(f"{f}: protected file ({hit}) changed")
            elif f not in union:
                msg = f"{f}: changed but declared in no handoff (owner: {', '.join(own.owners(f)) or 'nobody'})"
                (violations if strict else warnings).append(msg)
    return {"changed": changed, "violations": sorted(set(violations)), "warnings": sorted(set(warnings))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent")
    ap.add_argument("--base")
    ap.add_argument("--head")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    root = root_from_script(__file__)
    own = Ownership.load(root)
    cfg = load_config(root)
    res = audit(root, own, a.agent, a.base, a.head, a.strict, (cfg.get("audit") or {}).get("undeclared", "warn"))
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"changed files considered: {len(res['changed'])}")
        for v in res["violations"]:
            print("VIOLATION:", v)
        for w in res["warnings"]:
            print("warn:", w)
        print("OK" if not res["violations"] else f"{len(res['violations'])} violation(s)")
    sys.exit(1 if res["violations"] else 0)


if __name__ == "__main__":
    main()
