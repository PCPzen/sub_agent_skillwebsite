#!/usr/bin/env python3
"""
Executable quality gates.  python3 .webteam/tools/webteam.py gate G4 [--mode full|lean|bugfix] [--checkpoint]

Gate definitions live in .webteam/gates.json; project commands in webteam.config.json.
Result per check: PASS | FAIL | WARN | SKIP.  Exit 0 only when no FAIL.  A JSON record is written to
docs/gates/<gate>.json (audit trail the code-reviewer and gate-verifier read instead of prose).
"""
import concurrent.futures
import hashlib
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ownership_audit  # noqa: E402
import verify_handoff  # noqa: E402
from common import (Ownership, clean_list, git, has_commits, is_git, load_config, load_json, matches_any,  # noqa: E402
                    now_iso, parse_frontmatter, read_text, run_shell, save_json, tail, walk_files)

ADVISORY = {"advisory", "info", "hint"}
BUG_OPEN = {"OPEN", "IN_PROGRESS", "RESOLVED"}
_CACHE_LOCK = threading.Lock()


def _workspace_fingerprint(root):
    """Fast, non-mutating fingerprint of the workspace for evidence caching."""
    h = hashlib.sha256()
    if is_git(root) and has_commits(root):
        rc, head = git(root, "rev-parse", "HEAD")
        if rc == 0:
            h.update(head.strip().encode())
        rc, st = git(root, "status", "--porcelain")
        if rc == 0:
            for line in sorted(st.splitlines()):
                relp = line[3:].strip().strip('"').replace("\\", "/")
                if " -> " in relp:
                    relp = relp.split(" -> ")[-1].strip('"')
                if relp.startswith((".webteam/state/", "docs/gates/", "docs/context/")):
                    continue
                h.update(line.encode("utf-8", errors="replace"))
                fp = root / relp
                if fp.is_file():
                    try:
                        s = fp.stat()
                        h.update(f"{relp}:{s.st_mtime_ns}:{s.st_size}".encode())
                    except OSError:
                        pass
            return h.hexdigest()[:24]
    for rp, fp in walk_files(root, ["src/**", "prisma/**", "package.json", "docs/contracts/**"]):
        try:
            s = fp.stat()
            h.update(f"{rp}:{s.st_mtime_ns}:{s.st_size}".encode())
        except OSError:
            pass
    return h.hexdigest()[:24]


def _cache_get(root, cfg, ctx, cache_key):
    cc = cfg.get("cache") or {}
    if ctx.get("no_cache") or cc.get("enabled") is False:
        return None
    ttl = int(cc.get("ttl_seconds", 1800))
    fp = ctx.get("fingerprint")
    if not fp:
        return None
    with _CACHE_LOCK:
        data = load_json(root / ".webteam" / "state" / "gate-cache.json", {}) or {}
        entry = data.get(cache_key)
        if entry and entry.get("fp") == fp and (time.time() - entry.get("ts", 0)) <= ttl:
            return entry.get("detail", "")
    return None


def _cache_set(root, cfg, ctx, cache_key, detail):
    cc = cfg.get("cache") or {}
    if ctx.get("no_cache") or cc.get("enabled") is False:
        return
    fp = ctx.get("fingerprint")
    if not fp:
        return
    with _CACHE_LOCK:
        path = root / ".webteam" / "state" / "gate-cache.json"
        data = load_json(path, {}) or {}
        data[cache_key] = {"fp": fp, "ts": time.time(), "detail": detail}
        # Prune to latest 64 entries
        if len(data) > 64:
            keys = sorted(data, key=lambda k: data[k].get("ts", 0))
            for k in keys[:-64]:
                data.pop(k, None)
        save_json(path, data)


class R:
    def __init__(self, name, status, detail=""):
        self.name, self.status, self.detail = name, status, detail

    def d(self):
        return {"check": self.name, "status": self.status, "detail": self.detail}


def _glob_list(root, globs):
    return sorted({rp for rp, _ in walk_files(root, globs)})


# ----------------------------------------------------------------------------- handlers
def c_files(root, cfg, ck, ctx):
    missing, thin = [], []
    if ck.get("any_of"):
        for pat in ck["paths"]:
            found = _glob_list(root, [pat])
            if found and any((root / f).stat().st_size >= ck.get("min_bytes", 20) for f in found):
                return R(ck["name"], "PASS", f"found {pat}")
        return R(ck["name"], "FAIL", "none of: " + ", ".join(ck["paths"]))
    for pat in ck["paths"]:
        found = _glob_list(root, [pat])
        if not found:
            missing.append(pat)
            continue
        if all((root / f).stat().st_size < ck.get("min_bytes", 20) for f in found):
            thin.append(pat)
    if missing or thin:
        return R(ck["name"], "FAIL", "missing: " + ", ".join(missing) + ("; empty: " + ", ".join(thin) if thin else ""))
    return R(ck["name"], "PASS", f"{len(ck['paths'])} path(s) present")


def c_handoffs(root, cfg, ck, ctx):
    errs, warns = [], []
    for agent in ck["agents"]:
        files = sorted((root / "docs" / "handoffs").glob(f"*-{agent}.md"))
        if not files:
            if ck.get("optional_agents") and agent in ck["optional_agents"]:
                continue
            errs.append(f"{agent}: no handoff")
            continue
        e, w, fm, _ = verify_handoff.validate_text(files[-1].read_text(encoding="utf-8", errors="replace"))
        if fm.get("status") != "COMPLETED":
            errs.append(f"{agent}: status={fm.get('status')}")
        errs += [f"{agent}: {x}" for x in e]
        warns += [f"{agent}: {x}" for x in w]
    if errs:
        return R(ck["name"], "FAIL", "; ".join(errs[:8]))
    return R(ck["name"], "WARN" if warns else "PASS", "; ".join(warns[:5]))


def c_cmd(root, cfg, ck, ctx):
    key = ck["key"]
    cmd = cfg.get("commands", {}).get(key)
    if not cmd:
        return R(ck["name"], "SKIP" if ck.get("optional") else "FAIL",
                 f"commands.{key} is not set in webteam.config.json (solution-architect/devops must define it)")
    cache_key = f"cmd:{key}:{cmd}"
    cached = _cache_get(root, cfg, ctx, cache_key)
    if cached is not None:
        return R(ck["name"], "PASS", f"{cached} (cached)")
    rc, out = run_shell(cmd, root, timeout=ck.get("timeout", 900))
    if rc == 0:
        detail = f"`{cmd}` -> exit 0"
        _cache_set(root, cfg, ctx, cache_key, detail)
        return R(ck["name"], "PASS", detail)
    return R(ck["name"], "FAIL", f"`{cmd}` -> exit {rc}\n" + tail(out))


def c_forbid(root, cfg, ck, ctx):
    rx = re.compile(ck["regex"], re.I if ck.get("ignore_case") else 0)
    allow = ck.get("allow_globs", [])
    skip_line = re.compile(ck["ignore_line"]) if ck.get("ignore_line") else None
    hits = []
    for rp, fp in walk_files(root, ck["globs"]):
        if allow and matches_any(rp, allow):
            continue
        text = read_text(fp) or ""
        for i, line in enumerate(text.splitlines(), 1):
            if rx.search(line) and not (skip_line and skip_line.search(line)):
                hits.append(f"{rp}:{i}")
                if len(hits) > 40:
                    break
    if hits:
        return R(ck["name"], ck.get("severity", "FAIL"), f"{ck.get('message', 'forbidden pattern')}: " + ", ".join(hits[:10]) +
                 (f" (+{len(hits) - 10} more)" if len(hits) > 10 else ""))
    return R(ck["name"], "PASS", "none found")


def _flatten(d, prefix=""):
    out = set()
    if isinstance(d, dict):
        for k, v in d.items():
            out |= _flatten(v, f"{prefix}{k}.")
    else:
        out.add(prefix[:-1])
    return out


def c_i18n(root, cfg, ck, ctx):
    ic = cfg.get("i18n") or {}
    if ic.get("enabled") is False:
        return R(ck["name"], "SKIP", "i18n disabled in webteam.config.json")
    mglob = ic.get("messages_glob", "i18n/messages/*.json")
    msgs = {}
    for rp, fp in walk_files(root, [mglob]):
        data = load_json(fp)
        if data is None:
            return R(ck["name"], "FAIL", f"{rp}: invalid JSON")
        msgs[Path(rp).stem] = _flatten(data)
    if not msgs:
        return R(ck["name"], "FAIL", f"no message files match {mglob}")
    errs, warns = [], []
    if len(msgs) > 1:
        union = set().union(*msgs.values())
        for loc, keys in msgs.items():
            miss = sorted(union - keys)
            if miss:
                errs.append(f"{loc} lacks {len(miss)} key(s), e.g. {', '.join(miss[:4])}")
    if ck.get("mode") == "coverage":
        rx = re.compile(ic.get("key_regex", r"""\b(?:t|\$t|i18n\.t|translate)\(\s*['"]([A-Za-z0-9_.\-]+)['"]"""))
        used = set()
        for rp, fp in walk_files(root, ic.get("code_globs", ["src/**/*.{ts,tsx,js,jsx,vue,svelte,astro,html}"])):
            used |= set(rx.findall(read_text(fp) or ""))
        union = set().union(*msgs.values())
        missing = sorted(used - union)
        if missing:
            errs.append(f"{len(missing)} key(s) used in code but missing from messages, e.g. {', '.join(missing[:5])}")
        unused = sorted(union - used)
        if unused and used:
            warns.append(f"{len(unused)} message key(s) never referenced statically, e.g. {', '.join(unused[:4])}")
        if not used:
            warns.append("no i18n key usage detected: check i18n.key_regex in webteam.config.json")
    if errs:
        return R(ck["name"], "FAIL", "; ".join(errs))
    return R(ck["name"], "WARN" if warns else "PASS", "; ".join(warns) or f"{len(msgs)} locale(s) consistent")


def c_impeccable(root, cfg, ck, ctx):
    ic = cfg.get("impeccable") or {}
    if ic.get("enabled") is False or ctx.get("skip_impeccable"):
        return R(ck["name"], "SKIP", "disabled")
    dirs = []
    for key in ck.get("dirs_keys", ["ui_dirs"]):
        dirs += [d for d in cfg.get(key, []) if (root / d).exists()]
    if not dirs:
        return R(ck["name"], "SKIP" if ck.get("optional") else "FAIL", f"no existing directory in {ck.get('dirs_keys')}")
    ver = ic.get("version", "4.8.2")
    cmd = f"npx --yes impeccable@{ver} detect --json " + " ".join(f'"{d}"' for d in dirs)
    cache_key = f"impeccable:{cmd}"
    cached = _cache_get(root, cfg, ctx, cache_key)
    if cached is not None:
        return R(ck["name"], "PASS", f"{cached} (cached)")
    rc, out = run_shell(cmd, root, timeout=300, env={"DO_NOT_TRACK": "1"})
    m = re.search(r"(\[\s*[\s\S]*\])\s*$", out)
    if not m:
        sev = "FAIL" if ic.get("required", False) else "WARN"
        return R(ck["name"], sev, "detector did not run (offline or npx unavailable?): " + tail(out, 3))
    try:
        findings = json.loads(m.group(1))
    except ValueError:
        return R(ck["name"], "WARN", "could not parse detector output")
    seen, uniq = set(), []
    for f in findings:
        k = (f.get("antipattern"), f.get("file"), f.get("snippet"))
        if k not in seen:
            seen.add(k)
            uniq.append(f)
    hard = [f for f in uniq if str(f.get("severity", "")).lower() not in ADVISORY]
    if len(hard) > ck.get("max", 0):
        by = {}
        for f in hard:
            by.setdefault(f.get("antipattern"), set()).add(os.path.relpath(f.get("file", ""), root))
        summary = "; ".join(f"{k} ({', '.join(sorted(v)[:2])})" for k, v in sorted(by.items())[:8])
        return R(ck["name"], "FAIL", f"{len(hard)} AI-slop finding(s): {summary}. Fix the design (see impeccable craft-floor) "
                                     "or record a justified ignore via `npx impeccable ignores`.")
    detail = f"0 blocking findings ({len(uniq) - len(hard)} advisory) in {', '.join(dirs)}"
    _cache_set(root, cfg, ctx, cache_key, detail)
    return R(ck["name"], "PASS", detail)


def c_ownership(root, cfg, ck, ctx):
    own = Ownership.load(root)
    res = ownership_audit.audit(root, own, strict=ck.get("strict", True),
                                undeclared=(cfg.get("audit") or {}).get("undeclared", "warn"))
    if res["violations"]:
        return R(ck["name"], "FAIL", "; ".join(res["violations"][:6]) + (f" (+{len(res['violations']) - 6})" if len(res["violations"]) > 6 else ""))
    return R(ck["name"], "WARN" if res["warnings"] else "PASS", "; ".join(res["warnings"][:3]) or f"{len(res['changed'])} changed file(s) all attributed")


def _tickets(root):
    out = []
    for f in sorted((root / "docs" / "05-qa" / "bugs").glob("BUG-*.md")):
        fm, _ = parse_frontmatter(read_text(f) or "")
        fm.setdefault("id", f.stem)
        out.append((f, fm))
    return out


def c_bugs(root, cfg, ck, ctx):
    bad, no_lesson = [], []
    lessons = read_text(root / "docs" / "LESSONS.md") or ""
    for f, fm in _tickets(root):
        sev, st = str(fm.get("severity", "")).upper(), str(fm.get("status", "")).upper()
        if sev in ck.get("severities", ["S1", "S2"]) and st in BUG_OPEN:
            bad.append(f"{fm['id']} ({sev}, {st})")
        if st in ("VERIFIED", "CLOSED") and ck.get("lessons") and not (str(fm.get("lesson", "")).strip() or fm["id"] in lessons):
            no_lesson.append(fm["id"])
    if bad:
        return R(ck["name"], "FAIL", "unresolved: " + ", ".join(bad[:10]))
    if no_lesson:
        return R(ck["name"], "FAIL", "closed bug(s) without a lesson: " + ", ".join(no_lesson[:10]))
    return R(ck["name"], "PASS", "no unresolved blocker/major bugs")


def c_frontmatter(root, cfg, ck, ctx):
    f = root / ck["file"]
    text = read_text(f)
    if text is None:
        return R(ck["name"], "FAIL", f"{ck['file']} missing")
    fm, _ = parse_frontmatter(text)
    errs = []
    for k, v in (ck.get("eq") or {}).items():
        if str(fm.get(k)) != str(v):
            errs.append(f"{k}={fm.get(k)!r} (need {v!r})")
    for k, v in (ck.get("max") or {}).items():
        try:
            if float(fm.get(k, 10 ** 9)) > float(v):
                errs.append(f"{k}={fm.get(k)} (max {v})")
        except (TypeError, ValueError):
            errs.append(f"{k} missing/not numeric")
    for k, v in (ck.get("min") or {}).items():
        try:
            if float(fm.get(k, -10 ** 9)) < float(v):
                errs.append(f"{k}={fm.get(k)} (min {v})")
        except (TypeError, ValueError):
            errs.append(f"{k} missing/not numeric")
    return R(ck["name"], "FAIL" if errs else "PASS", "; ".join(errs) or "report front matter OK")


def c_contract_log(root, cfg, ck, ctx):
    text = read_text(root / "docs" / "contracts" / "CHANGELOG.md")
    if text is None:
        return R(ck["name"], "SKIP", "no contract changelog yet")
    per = {}
    for g in re.findall(r"(?m)^\s*[-*]\s*\[(G\d)\]", text):
        per[g] = per.get(g, 0) + 1
    limit = ck.get("max_per_gate", 2)
    over = {g: n for g, n in per.items() if n > limit}
    if over:
        return R(ck["name"], "FAIL", f"too many contract amendments in one gate: {over} (max {limit}); escalate to solution-architect review")
    return R(ck["name"], "PASS", f"amendments per gate: {per or 'none'}")


def c_typegen(root, cfg, ck, ctx):
    if cfg.get("stack") == "nextjs-app-router" and not (root / "docs" / "contracts" / "api.yaml").exists():
        return R(ck["name"], "SKIP", "nextjs-app-router stack: Prisma/TS types used instead of OpenAPI")
    cmd, out_file = cfg.get("commands", {}).get("typegen"), cfg.get("typegen_output")
    if not cmd or not out_file:
        return R(ck["name"], "SKIP", "commands.typegen / typegen_output not configured")
    fp = root / out_file
    before = fp.read_bytes() if fp.exists() else None
    rc, out = run_shell(cmd, root, timeout=300)
    after = fp.read_bytes() if fp.exists() else None
    if before is None:
        if after is not None:
            fp.unlink()
        return R(ck["name"], "FAIL", f"{out_file} does not exist: generate and commit it")
    if rc != 0:
        fp.write_bytes(before)
        return R(ck["name"], "FAIL", "type generation failed: " + tail(out, 4))
    if after != before:
        fp.write_bytes(before)   # the checker never changes files; it reports drift
        return R(ck["name"], "FAIL", f"{out_file} is stale vs docs/contracts/api.yaml: regenerate it (contract drift)")
    return R(ck["name"], "PASS", "generated types match the OpenAPI contract")


def c_config_keys(root, cfg, ck, ctx):
    missing = [k for k in ck["keys"] if not cfg.get("commands", {}).get(k)]
    if missing:
        return R(ck["name"], "FAIL", "webteam.config.json commands missing: " + ", ".join(missing))
    return R(ck["name"], "PASS", "commands: " + ", ".join(ck["keys"]))


def c_lessons_size(root, cfg, ck, ctx):
    text = read_text(root / "docs" / "LESSONS.md") or ""
    n = len([l for l in text.splitlines() if l.strip().startswith("- [")])
    lim = ck.get("max", 40)
    return R(ck["name"], "WARN" if n > lim else "PASS", f"{n} lessons" + (f" > {lim}: orchestrator should merge duplicates at retro" if n > lim else ""))


def c_db_schema_lint(root, cfg, ck, ctx):
    globs = ck.get("globs", ["docs/contracts/db.*", "prisma/**", "drizzle/**", "db/**", "migrations/**"])
    files = list(walk_files(root, globs))
    if not files:
        return R(ck["name"], "SKIP", "no DB schema files found")
    rx_is_del = re.compile(r"\bis_deleted\b.*\b(bool|boolean|tinyint\s*\(\s*1\s*\))", re.I)
    rx_money_float = re.compile(r"\b\w*(?:price|amount|salary|total|cost|balance)\w*\b[^\n,;]*\b(float|double|real)\b", re.I)
    rx_str_int = re.compile(r"\b\w*(?:phone|tel|mobile|zip|postal)\w*\b[^\n,;]*\b(int|integer|bigint|smallint|number)\b", re.I)
    rx_naive_ts = re.compile(r"\bTIMESTAMP\b(?!\s*WITH\s+TIME\s+ZONE|\s*TZ)", re.I)
    rx_rand_uuid = re.compile(r"\b(uuid_generate_v4|gen_random_uuid)\s*\(", re.I)
    fails, warns = [], []
    for rp, fp in files:
        text = read_text(fp) or ""
        for i, line in enumerate(text.splitlines(), 1):
            if "schema-ok" in line:
                continue
            if rx_is_del.search(line):
                fails.append(f"{rp}:{i} boolean is_deleted (use deleted_at TIMESTAMPTZ)")
            if rx_money_float.search(line):
                fails.append(f"{rp}:{i} float/double for money (use DECIMAL/NUMERIC)")
            if rx_str_int.search(line):
                fails.append(f"{rp}:{i} integer for phone/postal (use VARCHAR/TEXT)")
            if rx_naive_ts.search(line) and "timestamptz" not in line.lower():
                warns.append(f"{rp}:{i} timezone-naive TIMESTAMP (prefer TIMESTAMPTZ)")
            if rx_rand_uuid.search(line):
                warns.append(f"{rp}:{i} random UUIDv4 default (prefer UUIDv7 or surrogate PK)")
        if fp.suffix.lower() == ".sql":
            for m in re.finditer(r"(?is)CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([^\s(]+)\s*\((.*?)\);", text):
                tname, body = m.group(1), m.group(2)
                if "primary key" not in body.lower() and "schema-ok" not in body.lower():
                    warns.append(f"{rp}: table {tname} has no PRIMARY KEY")
    if fails:
        return R(ck["name"], "FAIL", "; ".join(fails[:6]) + (f" (+{len(fails) - 6})" if len(fails) > 6 else ""))
    if warns:
        return R(ck["name"], "WARN", "; ".join(warns[:6]) + (f" (+{len(warns) - 6})" if len(warns) > 6 else ""))
    return R(ck["name"], "PASS", f"{len(files)} schema file(s) clean")


def c_sql_safety(root, cfg, ck, ctx):
    globs = ck.get("globs", ["docs/contracts/db.*", "src/server/**", "src/api/**", "src/app/api/**", "src/db/**", "db/**", "migrations/**"])
    files = list(walk_files(root, globs))
    if not files:
        return R(ck["name"], "SKIP", "no SQL/backend files found")
    rx_neq_null = re.compile(r"(?:!=|<>)\s*NULL\b", re.I)
    rx_eq_null = re.compile(r"\b(?:WHERE|AND|OR|HAVING|ON|WHEN|IF)\b[^\n;]*?(?<![!=<>])=\s*NULL\b", re.I)
    hits = []
    for rp, fp in files:
        text = read_text(fp) or ""
        for i, line in enumerate(text.splitlines(), 1):
            if "sql-ok" in line:
                continue
            if rx_neq_null.search(line) or rx_eq_null.search(line):
                hits.append(f"{rp}:{i}")
    if hits:
        return R(ck["name"], "FAIL", "NULL comparison using =/!= (use IS NULL / IS NOT NULL): " + ", ".join(hits[:8]))
    return R(ck["name"], "PASS", f"{len(files)} file(s) clean")


def c_vague_requirements(root, cfg, ck, ctx):
    globs = ck.get("globs", ["docs/01-requirements/PRD.md", "docs/01-requirements/user-stories.md"])
    files = list(walk_files(root, globs))
    if not files:
        return R(ck["name"], "SKIP", "no requirement docs found")
    rx_vague = re.compile(r"(เร็ว\s*ๆ|ใช้ง่าย|สวยงาม|เสถียร|\bfast\b|\beasy to use\b|\buser-friendly\b|\bquickly\b)", re.I)
    rx_metric = re.compile(r"(NFR-\d+|WCAG|[<>≤≥]=?\s*\d|\d+(?:\.\d+)?\s*(?:ms|s\b|sec|วินาที|%|คน|users|rps|req|MB|KB|GB|px|ครั้ง|นาที|ชั่วโมง|วัน))", re.I)
    hits = []
    for rp, fp in files:
        for i, line in enumerate((read_text(fp) or "").splitlines(), 1):
            if rx_vague.search(line) and not rx_metric.search(line):
                hits.append(f"{rp}:{i}")
    if hits:
        return R(ck["name"], ck.get("severity", "WARN"),
                 "vague requirement without measurable metric (use 4-block Actor+Action+Outcome+Metric): " + ", ".join(hits[:8]))
    return R(ck["name"], "PASS", "requirements use measurable criteria")


def c_traceability(root, cfg, ck, ctx):
    src_files = list(walk_files(root, ck.get("source_globs", ["docs/01-requirements/PRD.md", "docs/01-requirements/user-stories.md"])))
    tgt_files = list(walk_files(root, ck.get("target_globs", ["docs/01-requirements/pages.md", "docs/diagrams/*.mmd"])))
    if not src_files or not tgt_files:
        return R(ck["name"], "SKIP", "source or target traceability files not present yet")
    req_ids = set()
    for _, fp in src_files:
        req_ids |= set(re.findall(r"\b(?:REQ|US)-\d+\b", read_text(fp) or ""))
    if not req_ids:
        return R(ck["name"], "WARN", "no REQ-nnn or US-nnn IDs found to trace")
    tgt_blob = "\n".join(read_text(fp) or "" for _, fp in tgt_files)
    orphans = sorted(i for i in req_ids if i not in tgt_blob)
    if orphans:
        return R(ck["name"], ck.get("severity", "WARN"),
                 f"{len(orphans)}/{len(req_ids)} requirement(s) missing Golden Thread link in pages/diagrams: {', '.join(orphans[:8])}")
    return R(ck["name"], "PASS", f"all {len(req_ids)} requirement ID(s) traced to pages/diagrams")


def c_observability(root, cfg, ck, ctx):
    globs = ck.get("globs", ["src/server/**/*.{ts,tsx,js,jsx,py}", "src/api/**/*.{ts,tsx,js,jsx,py}", "src/app/api/**/*.{ts,tsx,js,jsx,py}"])
    files = list(walk_files(root, globs))
    if not files:
        return R(ck["name"], "SKIP", "no backend source files found")
    rx_pii_log = re.compile(r"(?:console|logger|log)\.\w+\s*\([^\n]*\b(password|passwd|secret|api_?key|access_?token|refresh_?token|credit_?card|ssn)\b", re.I)
    rx_console = re.compile(r"\bconsole\.log\s*\(")
    fails, warns = [], []
    for rp, fp in files:
        for i, line in enumerate((read_text(fp) or "").splitlines(), 1):
            if "mask-ok" not in line and "redacted" not in line.lower() and rx_pii_log.search(line):
                fails.append(f"{rp}:{i}")
            elif "log-ok" not in line and rx_console.search(line):
                warns.append(f"{rp}:{i}")
    if fails:
        return R(ck["name"], "FAIL", "possible PII/secret logged without Data Masking: " + ", ".join(fails[:8]))
    if warns:
        return R(ck["name"], "WARN", "raw console.log in backend (prefer structured JSON logger): " + ", ".join(warns[:8]))
    return R(ck["name"], "PASS", f"{len(files)} backend file(s) clean")


def c_diff_size(root, cfg, ck, ctx):
    if not is_git(root) or not has_commits(root):
        return R(ck["name"], "SKIP", "not a git repo with commits")
    rc, tags = git(root, "tag", "--list", "webteam/*-pass", "--sort=-creatordate")
    base = tags.splitlines()[0].strip() if rc == 0 and tags.strip() else "HEAD"
    rc, out = git(root, "diff", "--numstat", base)
    if rc != 0:
        return R(ck["name"], "SKIP", "git diff unavailable")
    ignore = ck.get("ignore_globs", ["docs/**", ".webteam/**", ".agents/**", ".claude/**", "src/types/**", "**/package-lock.json", "**/*.lock"])
    total = 0
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 3 or parts[0] == "-":
            continue
        rp = parts[2]
        if matches_any(rp, ignore):
            continue
        total += int(parts[0]) + int(parts[1])
    lim = ck.get("max_loc", 400)
    if total > lim:
        return R(ck["name"], ck.get("severity", "WARN"),
                 f"{total} LOC changed since {base} (guideline < {lim} LOC per task/PR for effective review)")
    return R(ck["name"], "PASS", f"{total} LOC changed since {base} (<= {lim})")


HANDLERS = {"files": c_files, "handoffs": c_handoffs, "cmd": c_cmd, "forbid": c_forbid, "i18n": c_i18n,
            "impeccable": c_impeccable, "ownership": c_ownership, "bugs": c_bugs, "frontmatter": c_frontmatter,
            "contract_log": c_contract_log, "typegen": c_typegen, "lessons_size": c_lessons_size,
            "config_keys": c_config_keys, "db_schema_lint": c_db_schema_lint, "sql_safety": c_sql_safety,
            "vague_requirements": c_vague_requirements, "traceability": c_traceability,
            "observability": c_observability, "diff_size": c_diff_size}


# ----------------------------------------------------------------------------- driver
def _run_one_check(root, cfg, ck, ctx):
    try:
        return HANDLERS[ck["type"]](root, cfg, ck, ctx)
    except Exception as e:
        return R(ck["name"], "FAIL", f"checker crashed: {e!r}")


def run_gate(root, gate, mode, skip_impeccable=False, no_cache=False):
    gates = load_json(root / ".webteam" / "gates.json")
    if not gates or gate not in gates.get("gates", {}):
        raise SystemExit(f"unknown gate {gate}; known: {', '.join((gates or {}).get('gates', {}))}")
    cfg = load_config(root)
    fp = _workspace_fingerprint(root)
    ctx = {"skip_impeccable": skip_impeccable, "mode": mode, "no_cache": no_cache, "fingerprint": fp}
    g = gates["gates"][gate]
    active = []
    for ck in g["checks"]:
        if ck.get("modes") and mode not in ck["modes"]:
            continue
        active.append({**ck, "name": ck.get("name") or ck["type"]})

    pg = cfg.get("parallel_gates") or {}
    use_parallel = pg.get("enabled", True) and len(active) > 1
    if not use_parallel:
        results = [_run_one_check(root, cfg, ck, ctx) for ck in active]
        return g, results, cfg

    max_workers = max(1, min(int(pg.get("max_workers", 4)), len(active)))
    results = [None] * len(active)
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = {pool.submit(_run_one_check, root, cfg, ck, ctx): i for i, ck in enumerate(active)}
        for fut in concurrent.futures.as_completed(futs):
            results[futs[fut]] = fut.result()
    return g, results, cfg


def main_gate(root, gate, mode, as_json=False, checkpoint=False, skip_impeccable=False, no_cache=False):
    g, results, cfg = run_gate(root, gate, mode, skip_impeccable, no_cache)
    failed = [r for r in results if r.status == "FAIL"]
    sha = git(root, "rev-parse", "--short", "HEAD")[1].strip() if is_git(root) and has_commits(root) else None
    rec = {"gate": gate, "title": g.get("title"), "mode": mode, "time": now_iso(), "git_head": sha,
           "passed": not failed, "results": [r.d() for r in results]}
    save_json(root / "docs" / "gates" / f"{gate}.json", rec)
    if as_json:
        print(json.dumps(rec, ensure_ascii=False, indent=2))
    else:
        print(f"== {gate}: {g.get('title', '')}  [mode: {mode}] ==")
        for r in results:
            print(f"  {r.status:<5} {r.name}" + (f"\n         {r.detail}" if r.detail and r.status != 'PASS' else ""))
        print("RESULT:", "PASSED" if not failed else f"FAILED ({len(failed)} check(s))")
    if checkpoint and not failed and is_git(root):
        git(root, "add", "-A")
        git(root, "-c", "user.name=webteam", "-c", "user.email=webteam@local", "commit", "-q", "--allow-empty",
            "-m", f"webteam: {gate} pass ({mode})")
        git(root, "tag", "-f", f"webteam/{gate}-pass")
        print(f"checkpoint: committed and tagged webteam/{gate}-pass")
    return 0 if not failed else 1
