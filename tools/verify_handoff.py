#!/usr/bin/env python3
"""
Handoff validation + independent re-run of the evidence an agent claims.

  verify_handoff.py [--rerun] [--timeout N] [files...]     (default: every file in docs/handoffs/)

Static checks: front matter fields, status, sections, evidence block present.
--rerun: executes each `$ command` from the Evidence section (allow-listed commands only) and compares the
exit code with the claimed `exit: N`. Commands outside the allow-list are reported as UNVERIFIABLE, not run.
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import clean_list, parse_frontmatter, read_text, root_from_script  # noqa: E402

REQUIRED = ["agent", "gate", "date", "status", "next_recommended_agent"]
STATUSES = {"COMPLETED", "BLOCKED", "NEEDS_CR"}
NPX_OK = {"tsc", "vitest", "jest", "playwright", "eslint", "prettier", "impeccable", "next", "vite", "astro", "tsx",
          "prisma", "stylelint", "@stoplight/spectral-cli", "openapi-typescript", "@mermaid-js/mermaid-cli",
          "@lhci/cli", "lhci", "mmdc", "pa11y", "serve", "http-server"}
PM = {"npm", "pnpm", "yarn", "bun"}
PM_SUB_OK = {"run", "test", "t", "audit", "ls", "view", "outdated", "run-script"}
GIT_SUB_OK = {"status", "diff", "log", "show", "rev-parse", "ls-files"}
META = re.compile(r"[;&|<>`]|\$\(")
ENV_ASSIGN = re.compile(r"^[A-Z_][A-Z0-9_]*=\S*$")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "[::1]")


def split_sections(body):
    parts = re.split(r"(?m)^##\s+", body)
    return {p.split("\n", 1)[0].strip().lower(): p.split("\n", 1)[1] if "\n" in p else "" for p in parts[1:]}


def evidence_section(body):
    for title, text in split_sections(body).items():
        if "evidence" in title:
            return text
    return None


def extract_evidence(body):
    """[(command, claimed_exit or None, has_exit_line)] from fenced blocks of the Evidence section."""
    sec = evidence_section(body)
    items = []
    if not sec:
        return items
    for block in re.findall(r"```[^\n]*\n(.*?)```", sec, re.S):
        lines = block.split("\n")
        i = 0
        while i < len(lines):
            m = re.match(r"^\s*\$\s+(.+?)\s*$", lines[i])
            if m:
                cmd, claimed = m.group(1), None
                j = i + 1
                while j < len(lines) and not re.match(r"^\s*\$\s+", lines[j]):
                    mm = re.match(r"^\s*exit:\s*(-?\d+)", lines[j])
                    if mm:
                        claimed = int(mm.group(1))
                        break
                    j += 1
                items.append((cmd, claimed))
            i += 1
    return items


def validate_text(text, name="handoff"):
    errors, warnings = [], []
    fm, body = parse_frontmatter(text)
    if not fm:
        return ["no YAML front matter (--- ... ---)"], [], {}, body
    for k in REQUIRED:
        if fm.get(k) in (None, "", []):
            errors.append(f"front matter '{k}' is missing/empty")
    st = fm.get("status")
    if st and st not in STATUSES:
        errors.append(f"status '{st}' not one of {sorted(STATUSES)}")
    for k in ("files_created", "files_modified"):
        if k not in fm:
            errors.append(f"front matter '{k}' missing (use an empty list if none)")
    ev = extract_evidence(body)
    if st == "COMPLETED":
        if evidence_section(body) is None:
            errors.append("no '## ... Evidence' section")
        elif not ev:
            errors.append("Evidence section has no `$ command` lines (format: `$ cmd` then `exit: 0`)")
        for cmd, claimed in ev:
            if claimed is None:
                warnings.append(f"evidence '{cmd}' has no 'exit:' line")
    crs = [c for c in fm.get("change_requests", []) if isinstance(c, dict) and any(c.values())] \
        if isinstance(fm.get("change_requests"), list) else []
    if crs:
        warnings.append(f"{len(crs)} Change Request(s) must be routed by the orchestrator")
    n_ass = len(re.findall(r"(?m)^\s*[-*|]?\s*\**ASSUMPTION-\d+", body))
    if isinstance(fm.get("assumptions_count"), int) and fm["assumptions_count"] != n_ass:
        warnings.append(f"assumptions_count={fm['assumptions_count']} but {n_ass} ASSUMPTION-nn lines in the body")
    return errors, warnings, fm, body


def allowed_command(cmd, root):
    """Return (ok, reason). Conservative allow-list: re-running must not execute arbitrary code."""
    if META.search(cmd):
        return False, "shell metacharacters (; & | < > ` $()) are not re-run"
    try:
        toks = shlex.split(cmd)
    except ValueError:
        return False, "unparseable"
    while toks and ENV_ASSIGN.match(toks[0]):
        toks = toks[1:]
    if not toks:
        return False, "empty"
    exe, args = toks[0], toks[1:]
    if exe in PM:
        sub = next((a for a in args if not a.startswith("-")), "")
        return (sub in PM_SUB_OK, f"{exe} {sub}: only {sorted(PM_SUB_OK)} are re-run")
    if exe == "npx":
        pkg = next((a for a in args if not a.startswith("-")), "")
        base = re.sub(r"@[\d^~.x*-]+[\w.-]*$", "", pkg) if pkg.startswith("@") and pkg.count("@") > 1 else \
            (pkg.rsplit("@", 1)[0] if "@" in pkg[1:] else pkg)
        return (base in NPX_OK, f"npx {pkg}: package not in the re-run allow-list")
    if exe in ("tsc", "vitest", "jest", "eslint", "prettier", "pytest", "playwright"):
        return True, ""
    if exe in ("node", "python", "python3"):
        script = next((a for a in args if not a.startswith("-")), "")
        if any(a in ("-e", "-c", "-p", "--eval", "--print") for a in args):
            return False, "inline code (-e/-c) is not re-run"
        sp = (Path(root) / script).resolve()
        try:
            sp.relative_to(Path(root).resolve())
        except ValueError:
            return False, "script outside the project"
        return (sp.exists(), "script not found" if not sp.exists() else "")
    if exe == "git":
        sub = next((a for a in args if not a.startswith("-")), "")
        return (sub in GIT_SUB_OK, f"git {sub}: only read-only subcommands are re-run")
    if exe == "curl":
        urls = [a for a in args if a.startswith("http")]
        ok = bool(urls) and all(re.match(r"https?://(%s)(:\d+)?(/|$)" % "|".join(re.escape(h) for h in LOCAL_HOSTS), u) for u in urls)
        return ok, "curl is only re-run against localhost"
    return False, f"'{exe}' is not in the re-run allow-list"


def rerun(root, evidence, timeout):
    results = []
    for cmd, claimed in evidence:
        ok, why = allowed_command(cmd, root)
        if not ok:
            results.append({"command": cmd, "claimed": claimed, "status": "UNVERIFIABLE", "detail": why})
            continue
        try:
            p = subprocess.run(cmd, shell=True, cwd=str(root), capture_output=True, text=True, timeout=timeout)
            actual = p.returncode
            out = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()[-6:]
        except subprocess.TimeoutExpired:
            results.append({"command": cmd, "claimed": claimed, "status": "FAIL", "detail": f"timeout {timeout}s"})
            continue
        want = 0 if claimed is None else claimed
        status = "PASS" if actual == want else "FAIL"
        results.append({"command": cmd, "claimed": want, "actual": actual, "status": status,
                        "detail": "" if status == "PASS" else "\n".join(out)})
    return results


def verify_files(root, files, do_rerun, timeout):
    report = []
    for f in files:
        text = read_text(f)
        name = Path(f).name
        if text is None:
            report.append({"file": name, "errors": ["unreadable"], "warnings": [], "rerun": []})
            continue
        errors, warnings, fm, body = validate_text(text, name)
        rr = rerun(root, extract_evidence(body), timeout) if do_rerun and fm.get("status") == "COMPLETED" else []
        for r in rr:
            if r["status"] == "FAIL":
                errors.append(f"evidence re-run FAILED: `{r['command']}` claimed exit {r['claimed']}, got {r.get('actual')}")
        report.append({"file": name, "agent": fm.get("agent"), "gate": fm.get("gate"), "errors": errors,
                       "warnings": warnings, "rerun": rr})
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--rerun", action="store_true")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    root = root_from_script(__file__)
    files = a.files or sorted(str(p) for p in (root / "docs" / "handoffs").glob("*.md"))
    rep = verify_files(root, files, a.rerun, a.timeout)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        for r in rep:
            tag = "FAIL" if r["errors"] else "ok"
            print(f"[{tag}] {r['file']}")
            for e in r["errors"]:
                print("   error:", e)
            for w in r["warnings"]:
                print("   warn:", w)
            for x in r["rerun"]:
                print(f"   {x['status']:<12} {x['command']}" + (f"  ({x['detail']})" if x["status"] == "UNVERIFIABLE" else ""))
    sys.exit(1 if any(r["errors"] for r in rep) else 0)


if __name__ == "__main__":
    main()
