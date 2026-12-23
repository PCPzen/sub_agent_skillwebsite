#!/usr/bin/env python3
"""Self-test: builds the team, creates a mock project and exercises guard, audit, gates, verify, detector.
   python3 tests/selftest.py [--no-impeccable]      exit 0 = all passed"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "tools"))
from common import parse_frontmatter  # noqa: E402

PASS, FAIL, SKIP = [], [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))


def sh(cmd, cwd, env=None, inp=None):
    e = dict(os.environ)
    e["PYTHONUTF8"] = "1"
    e.update(env or {})
    return subprocess.run(cmd, cwd=cwd, shell=isinstance(cmd, str), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", input=inp, env=e)


def guard(proj, payload, env=None):
    r = sh([sys.executable, str(proj / ".webteam/tools/ownership_guard.py")], proj, env, json.dumps(payload))
    out = r.stdout.strip()
    if not out:
        return "allow", r
    try:
        j = json.loads(out)
    except ValueError:
        return "?", r
    d = j.get("decision") or (j.get("hookSpecificOutput") or {}).get("permissionDecision") or "allow"
    return d, r


def ag(tool, args, proj):
    return {"toolCall": {"name": tool, "args": args}, "workspacePaths": [str(proj)]}


def cc(tool, args, proj):
    return {"tool_name": tool, "tool_input": args, "cwd": str(proj)}


def main():
    no_imp = "--no-impeccable" in sys.argv
    tmp = Path(tempfile.mkdtemp(prefix="wt-selftest-"))
    try:
        print("== build")
        r = sh([sys.executable, str(HERE / "build.py"), "--out", str(tmp / "dist")], HERE)
        check("build succeeds", r.returncode == 0, r.stderr[-300:])
        dist = tmp / "dist"
        agents = sorted((dist / ".agents/agents").glob("*.md"))
        check("17 agents built for antigravity", len(agents) == 17, str(len(agents)))
        check("17 agents built for claude", len(list((dist / ".claude/agents").glob("*.md"))) == 17)
        check("all 5 templates copied", all((dist / "docs/templates" / t).exists() for t in
              ("handoff.md", "bug.md", "data-dictionary.md", "normalization-proof.md", "review.md")))
        bad = []
        valid_ag = {"read_file", "view_file", "list_dir", "find_by_name", "grep_search",
                    "write_file", "edit_file", "write_to_file", "replace_file_content",
                    "multi_replace_file_content", "run_command", "search_web", "read_url_content", "generate_image"}
        for p in agents:
            fm, _ = parse_frontmatter(p.read_text(encoding="utf-8"))
            if not isinstance(fm.get("tools"), list) or not set(fm["tools"]) <= valid_ag:
                bad.append(p.name + ":tools")
            if fm.get("model") not in ("inherit", "flash", "pro"):
                bad.append(p.name + ":model")
            if fm.get("commandExecutionPolicy") not in ("off", "auto", "eager", "sandbox"):
                bad.append(p.name + ":policy")
            if fm.get("name") != p.stem:
                bad.append(p.name + ":name")
        check("antigravity frontmatter valid (tools list, model, policy)", not bad, ",".join(bad))
        bad = []
        for p in (dist / ".claude/agents").glob("*.md"):
            fm, _ = parse_frontmatter(p.read_text(encoding="utf-8"))
            if not isinstance(fm.get("tools"), str) or any(t.strip() in valid_ag for t in fm["tools"].split(",")):
                bad.append(p.name)
        check("claude agents use Claude tool names", not bad, ",".join(bad))
        check("protocol ownership table rendered", "{{OWNERSHIP_TABLE}}" not in (dist / "docs/PROTOCOL.md").read_text(encoding="utf-8")
              and "frontend-dev" in (dist / "docs/PROTOCOL.md").read_text(encoding="utf-8"))
        ux = (dist / ".agents/agents/ux-ui-designer.md").read_text(encoding="utf-8")
        check("ux-ui-designer wired to impeccable", "impeccable" in ux and "detect" in ux and "PRODUCT.md" in ux)
        dba = (dist / ".agents/agents/database-architect.md").read_text(encoding="utf-8")
        check("database-architect wired to normalization + resilient schema",
              "normalization-proof.md" in dba and "data-dictionary.md" in dba and "UUIDv7" in dba and "TIMESTAMPTZ" in dba)

        print("== mock project + git")
        proj = tmp / "proj"
        shutil.copytree(dist, proj)
        sh("git init -q && git config user.email t@t && git config user.name t && git add -A && git commit -qm init", proj)
        (proj / "package.json").write_text('{"name":"m","scripts":{"build":"node -e \\"process.exit(0)\\"","test":"node -e \\"process.exit(0)\\""}}')

        print("== ownership guard")
        env = {"WEBTEAM_AGENT": "frontend-dev"}
        d, _ = guard(proj, ag("write_to_file", {"TargetFile": str(proj / "src/components/A.tsx")}, proj), env)
        check("frontend-dev may write src/components (antigravity payload)", d == "allow", d)
        d, _ = guard(proj, ag("write_to_file", {"TargetFile": str(proj / "src/server/x.ts")}, proj), env)
        check("frontend-dev denied src/server", d == "deny", d)
        d, _ = guard(proj, ag("write_file", {"Path": str(proj / "src/actions/auth.ts")}, proj), env)
        check("v4: frontend-dev denied src/actions (new AG write_file + Path)", d == "deny", d)
        d, _ = guard(proj, ag("edit_file", {"Path": str(proj / "src/actions/auth.ts")}, proj), {"WEBTEAM_AGENT": "backend-dev"})
        check("v4: backend-dev allowed src/actions (new AG edit_file + Path)", d == "allow", d)
        d, _ = guard(proj, cc("Write", {"file_path": str(proj / "src/server/x.ts")}, proj), env)
        check("frontend-dev denied src/server (claude payload)", d == "deny", d)
        d, _ = guard(proj, cc("Edit", {"file_path": str(proj / ".agents/agents/x.md")}, proj), env)
        check("agents cannot edit .agents/", d == "deny", d)
        d, _ = guard(proj, cc("Write", {"file_path": str(proj / ".env")}, proj), env)
        check(".env denied", d == "deny", d)
        d, _ = guard(proj, cc("Write", {"file_path": str(proj / ".env.example")}, proj), {"WEBTEAM_AGENT": "devops-engineer"})
        check(".env.example allowed for owner", d != "deny", d)
        d, _ = guard(proj, cc("Write", {"file_path": "/etc/passwd"}, proj), env)
        check("outside workspace denied", d == "deny", d)
        d, _ = guard(proj, cc("Bash", {"command": "git push --force origin main"}, proj), env)
        check("force push denied", d == "deny", d)
        d, _ = guard(proj, cc("Bash", {"command": "echo hi > .webteam/tools/common.py"}, proj), env)
        check("shell write to tools denied", d == "deny", d)
        d, _ = guard(proj, cc("Bash", {"command": "npm run build"}, proj), env)
        check("normal shell allowed", d == "allow", d)
        d, _ = guard(proj, cc("Bash", {"command": "psql -c 'DROP DATABASE prod;'"}, proj), {"WEBTEAM_AGENT": "backend-dev"})
        check("DROP DATABASE denied by guard", d == "deny", d)
        d, _ = guard(proj, cc("Bash", {"command": "mysql -e 'TRUNCATE TABLE users;'"}, proj), {"WEBTEAM_AGENT": "backend-dev"})
        check("TRUNCATE TABLE denied by guard", d == "deny", d)
        d, _ = guard(proj, cc("Write", {"file_path": str(proj / "docs/contracts/db.sql")}, proj), {"WEBTEAM_AGENT": "database-architect"})
        check("database-architect allowed docs/contracts/db.sql", d == "allow", d)
        d, _ = guard(proj, cc("Write", {"file_path": str(proj / "src/components/Btn.tsx")}, proj), {"WEBTEAM_AGENT": "database-architect"})
        check("database-architect denied src/components", d == "deny", d)
        d, _ = guard(proj, cc("Write", {"file_path": str(proj / "docs/03-design/brief.md")}, proj), {"WEBTEAM_AGENT": "ux-ui-designer"})
        check("designer writes brief", d == "allow", d)
        d, _ = guard(proj, cc("Write", {"file_path": str(proj / "src/components/Hero.tsx")}, proj), {"WEBTEAM_AGENT": "ux-ui-designer"})
        check("designer denied src/", d == "deny", d)
        d, _ = guard(proj, cc("Write", {"file_path": str(proj / "src/x.ts")}, proj), {})
        check("no active agent => lane check skipped (orchestrator), no crash", d in ("allow", "deny"))

        print("== state activate (hook uses state file)")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "activate", "G4", "frontend-dev"], proj)
        check("activate ok", r.returncode == 0, r.stderr[-200:] + r.stdout[-200:])
        d, _ = guard(proj, cc("Write", {"file_path": str(proj / "src/server/y.ts")}, proj))
        check("state-based identity enforced", d == "deny", d)
        sh([sys.executable, ".webteam/tools/webteam.py", "deactivate"], proj)

        print("== ownership audit (git)")
        sh([sys.executable, ".webteam/tools/webteam.py", "mode", "full"], proj)
        (proj / "src/components").mkdir(parents=True)
        (proj / "src/components/A.tsx").write_text("export const A = () => null\n")
        (proj / "src/server").mkdir(parents=True)
        (proj / "src/server/leak.ts").write_text("export {}\n")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "audit", "--agent", "frontend-dev", "--base", "HEAD"], proj)
        check("audit flags out-of-lane change", r.returncode != 0 and "src/server/leak.ts" in (r.stdout + r.stderr), r.stdout[-300:])
        os.remove(proj / "src/server/leak.ts")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "audit", "--agent", "frontend-dev", "--base", "HEAD"], proj)
        check("audit passes when in lane", r.returncode == 0, r.stdout[-300:] + r.stderr[-300:])

        print("== handoff verification")
        ho = proj / "docs/handoffs/01-frontend-dev.md"
        good = (HERE / "tests/fixtures/handoff_good.md").read_text(encoding="utf-8")
        ho.write_text(good)
        r = sh([sys.executable, ".webteam/tools/webteam.py", "verify", "--rerun", str(ho)], proj)
        check("good handoff verifies and re-runs", r.returncode == 0, r.stdout[-400:] + r.stderr[-300:])
        ho.write_text(good.replace("exit: 0", "exit: 1", 1))
        r = sh([sys.executable, ".webteam/tools/webteam.py", "verify", "--rerun", str(ho)], proj)
        check("lying exit code caught on re-run", r.returncode != 0, r.stdout[-300:])
        ho.write_text("# no front matter\nall done trust me\n")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "verify", str(ho)], proj)
        check("handoff without front matter/evidence rejected", r.returncode != 0)
        os.remove(ho)

        print("== gates")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G0"], proj)
        check("G0 fails without PRODUCT.md", r.returncode != 0, r.stdout[-200:])
        (proj / "PRODUCT.md").write_text("# Product\n" + "Users, jobs, tone, platform. " * 20)
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G0"], proj)
        check("G0 passes with PRODUCT.md + status files", r.returncode == 0, r.stdout[-400:])
        check("gate JSON written", (proj / "docs/gates/G0.json").exists())

        # forbid / raw colour check at G4 through gate_check on a tiny project
        cfg_p = proj / "webteam.config.json"
        cfg_d = json.loads(cfg_p.read_text(encoding="utf-8"))
        cfg_d["commands"]["typecheck"] = ""
        cfg_d["commands"]["lint"] = "node -e \"process.exit(0)\""
        cfg_p.write_text(json.dumps(cfg_d, indent=2), encoding="utf-8")
        (proj / "src/components/A.tsx").write_text("export const A = () => <p style={{color:'#ff00aa'}}>x</p>\n")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G4", "--skip-impeccable", "--json"], proj)
        txt = r.stdout
        check("G4 reports raw colour", "raw" in txt.lower() and r.returncode != 0, txt[-300:])

        # frontmatter gate: critique
        crit = proj / "docs/10-design-review/critique.md"
        crit.write_text("---\ngate: G3\np0: 0\np1: 2\nscore_pct: 80\n---\nx\n")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G3", "--skip-impeccable", "--json"], proj)
        check("G3 fails on P1 critique", r.returncode != 0 and "p1" in r.stdout.lower(), r.stdout[-300:])

        print("== v4 engineering & DB rigor gates")
        # disable npx network commands in offline mock project so G2 runs locally
        cfg_p = proj / "webteam.config.json"
        cfg_d = json.loads(cfg_p.read_text(encoding="utf-8"))
        cfg_d["commands"]["contract_lint"] = ""
        cfg_d["commands"]["typegen"] = ""
        cfg_p.write_text(json.dumps(cfg_d, indent=2), encoding="utf-8")
        # 1. db_schema_lint (G2)
        bad_sql = proj / "docs/contracts/db.sql"
        bad_sql.write_text("CREATE TABLE users (id INT PRIMARY KEY, is_deleted BOOLEAN, price FLOAT, phone INT);\n")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G2", "--json"], proj)
        j = json.loads(r.stdout)
        db_res = next(x for x in j["results"] if x["check"] == "Resilient DB schema lint")
        check("db_schema_lint fails fragile schema (is_deleted/FLOAT/phone INT)",
              db_res["status"] == "FAIL" and "is_deleted" in db_res["detail"] and "DECIMAL" in db_res["detail"], db_res["detail"])

        good_sql = (
            "CREATE TABLE users (\n"
            "  id UUID PRIMARY KEY,\n"
            "  phone VARCHAR(20) NOT NULL,\n"
            "  price DECIMAL(10,2) NOT NULL,\n"
            "  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),\n"
            "  deleted_at TIMESTAMPTZ NULL\n"
            ");\n"
        )
        bad_sql.write_text(good_sql)
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G2", "--json"], proj)
        j = json.loads(r.stdout)
        db_res = next(x for x in j["results"] if x["check"] == "Resilient DB schema lint")
        check("db_schema_lint passes resilient schema", db_res["status"] == "PASS", db_res["detail"])

        # 2. sql_safety & observability (G4)
        (proj / "src/server").mkdir(parents=True, exist_ok=True)
        srv = proj / "src/server/users.ts"
        srv.write_text("export const q = 'SELECT * FROM users WHERE deleted_at = NULL';\nlogger.info({ password: req.body.password });\n")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G4", "--skip-impeccable", "--json"], proj)
        j = json.loads(r.stdout)
        sql_res = next(x for x in j["results"] if "SQL NULL safety" in x["check"])
        obs_res = next(x for x in j["results"] if "observability" in x["check"].lower())
        check("sql_safety catches WHERE = NULL", sql_res["status"] == "FAIL", sql_res["detail"])
        check("observability catches PII/password in logs", obs_res["status"] == "FAIL", obs_res["detail"])

        srv.write_text("export const q = 'UPDATE users SET deleted_at = NULL WHERE id = $1 AND deleted_at IS NOT NULL';\nlogger.info({ userId: id });\n")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G4", "--skip-impeccable", "--json"], proj)
        j = json.loads(r.stdout)
        sql_res = next(x for x in j["results"] if "SQL NULL safety" in x["check"])
        obs_res = next(x for x in j["results"] if "observability" in x["check"].lower())
        check("sql_safety allows SET = NULL and IS NOT NULL", sql_res["status"] == "PASS", sql_res["detail"])
        check("observability passes structured logger without PII", obs_res["status"] == "PASS", obs_res["detail"])

        # 3. vague_requirements & traceability (G1)
        req_dir = proj / "docs/01-requirements"
        req_dir.mkdir(parents=True, exist_ok=True)
        (req_dir / "PRD.md").write_text("# PRD\n- REQ-001: ระบบต้องค้นหาได้เร็วๆ และใช้ง่าย\n- REQ-002: แสดงผลภายใน 1.5 วินาที\n" + "x" * 150, encoding="utf-8")
        (req_dir / "user-stories.md").write_text("# Stories\n- US-001: As a user...\n" + "x" * 150, encoding="utf-8")
        (req_dir / "pages.md").write_text("# Pages\n- /search (REQ-001, US-001)\n" + "x" * 150, encoding="utf-8")
        (req_dir / "glossary.md").write_text("# Glossary\n- User: ...\n" + "x" * 150, encoding="utf-8")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G1", "--json"], proj)
        j = json.loads(r.stdout)
        vq = next(x for x in j["results"] if "measurable" in x["check"].lower())
        tr = next(x for x in j["results"] if "golden thread" in x["check"].lower())
        check("vague_requirements warns on unmeasurable Thai adjectives", vq["status"] == "WARN", vq["detail"])
        check("traceability warns on orphan REQ-002", tr["status"] == "WARN" and "REQ-002" in tr["detail"], tr["detail"])

        (req_dir / "PRD.md").write_text("# PRD\n- REQ-001: เมื่อผู้ใช้กดค้นหา ระบบแสดงผลภายใน 1.5 วินาที (NFR-001)\n" + "x" * 150, encoding="utf-8")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G1", "--json"], proj)
        j = json.loads(r.stdout)
        vq = next(x for x in j["results"] if "measurable" in x["check"].lower())
        tr = next(x for x in j["results"] if "golden thread" in x["check"].lower())
        check("vague_requirements passes measurable 4-block requirement", vq["status"] == "PASS", vq["detail"])
        check("traceability passes when all IDs linked", tr["status"] == "PASS", tr["detail"])

        # 4. G7 4-domain review matrix frontmatter
        rev = proj / "docs/08-reviews/review.md"
        rev.write_text("---\ngate: G7\nverdict: APPROVE\nfunctionality: PASS\nsecurity: PASS\nperformance: FAIL\nstandards: PASS\nmust_fix: 1\nblockers: 0\nmajors: 0\n---\n")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G7", "--json"], proj)
        j = json.loads(r.stdout)
        rv = next(x for x in j["results"] if "4-domain" in x["check"].lower())
        check("G7 fails when performance=FAIL or must_fix>0", rv["status"] == "FAIL", rv["detail"])

        rev.write_text("---\ngate: G7\nverdict: APPROVE\nfunctionality: PASS\nsecurity: PASS\nperformance: PASS\nstandards: PASS\nmust_fix: 0\nblockers: 0\nmajors: 0\n---\n")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G7", "--json"], proj)
        j = json.loads(r.stdout)
        rv = next(x for x in j["results"] if "4-domain" in x["check"].lower())
        check("G7 passes when all 4 domains PASS and must_fix=0", rv["status"] == "PASS", rv["detail"])

        # v4: feature mode, inline tagged lessons, route-failures, and gate cache
        print("== v4 upgrades (feature mode, inline lessons, route-failures, cache)")
        r = sh([sys.executable, ".webteam/tools/webteam.py", "mode", "feature"], proj)
        check("v4: feature mode supported", r.returncode == 0)
        (proj / "docs/context").mkdir(parents=True, exist_ok=True)
        (proj / "docs/context/feature-spec.md").write_text("# Feature Spec\n" + "Add tenant billing export. " * 10)
        r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "F1"], proj)
        check("v4: F1 gate passes in feature mode", r.returncode == 0, r.stdout[-300:])

        (proj / "docs/LESSONS.md").write_text(
            "# Lessons\n- [frontend] Always use var(--token)\n- [backend] Validate server action auth\n- [all] Run build before handoff\n",
            encoding="utf-8",
        )
        r = sh([sys.executable, ".webteam/tools/webteam.py", "context", "frontend-dev", "--gate", "G4",
                "--inputs", "docs/context/feature-spec.md", "--outputs", "src/components/A.tsx", "--acceptance", "ok"], proj)
        pack_txt = (proj / "docs/context/frontend-dev.md").read_text(encoding="utf-8")
        check("v4: inline task pack filters lessons by tag",
              "var(--token)" in pack_txt and "Run build before handoff" in pack_txt and "Validate server action auth" not in pack_txt)

        r = sh([sys.executable, ".webteam/tools/webteam.py", "route-failures", "G4"], proj)
        check("v4: route-failures auto-generates frontend-dev fix pack",
              r.returncode == 0 and "frontend-dev" in r.stdout and (proj / "docs/context/frontend-dev.md").exists(), r.stdout[-300:])

        # Cache test using a fast custom build/test config
        cfg_p = proj / "webteam.config.json"
        cfg_d = json.loads(cfg_p.read_text(encoding="utf-8"))
        cfg_d["stack"] = "nextjs-app-router"
        cfg_d["i18n"]["enabled"] = False
        cfg_d["commands"]["lint"] = "node -e \"process.exit(0)\""
        cfg_d["commands"]["typecheck"] = "node -e \"process.exit(0)\""
        cfg_d["commands"]["test"] = "node -e \"process.exit(0)\""
        cfg_d["commands"]["build"] = "node -e \"process.exit(0)\""
        cfg_p.write_text(json.dumps(cfg_d, indent=2), encoding="utf-8")
        sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G4", "--skip-impeccable"], proj)
        r2 = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G4", "--skip-impeccable", "--json"], proj)
        check("v4: parallel gate + git-tree cache hits on 2nd run", "(cached)" in r2.stdout, r2.stdout[-400:])

        print("== impeccable detector")
        if no_imp:
            SKIP.append("detector")
            print("  skip (--no-impeccable)")
        else:
            slop = proj / "docs/03-design/prototypes/slop.html"
            slop.write_text(SLOP)
            r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G3", "--json"], proj,
                   {"DO_NOT_TRACK": "1"})
            out = r.stdout
            if "could not run" in out.lower() or "unavailable" in out.lower():
                SKIP.append("detector (npm/impeccable unreachable)")
                print("  skip detector: impeccable could not run here")
            else:
                check("detector flags slop prototype in G3", "impeccable" in out.lower() and r.returncode != 0, out[-500:])
                slop.write_text(CLEAN)
                crit.write_text("---\ngate: G3\np0: 0\np1: 0\nscore_pct: 80\n---\nx\n")
                r = sh([sys.executable, ".webteam/tools/webteam.py", "gate", "G3", "--json"], proj, {"DO_NOT_TRACK": "1"})
                bad_imp = [l for l in r.stdout.splitlines() if "impeccable" in l.lower() and "fail" in l.lower()]
                check("clean prototype passes detector check", not bad_imp, "\n".join(bad_imp)[:400])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n{len(PASS)} passed, {len(FAIL)} failed, {len(SKIP)} skipped {SKIP}")
    sys.exit(1 if FAIL else 0)


SLOP = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>x</title><style>
body{font-family:Inter,sans-serif;background:#fff;color:#000}
.hero{background:linear-gradient(135deg,#6366f1,#a855f7,#ec4899);padding:96px 24px;text-align:center}
.hero h1{background:linear-gradient(90deg,#6366f1,#ec4899);-webkit-background-clip:text;-webkit-text-fill-color:transparent;font-size:64px}
.card{backdrop-filter:blur(12px);background:rgba(255,255,255,.2);border-radius:24px;box-shadow:0 0 40px rgba(99,102,241,.6);padding:24px;border-left:4px solid #6366f1}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:24px}
</style></head><body><section class="hero"><h1>Revolutionize your workflow</h1><p>Seamless. Powerful. Beautiful.</p></section>
<section class="grid"><div class="card">&#9889; Fast</div><div class="card">&#128274; Secure</div><div class="card">&#127775; Simple</div></section></body></html>"""

CLEAN = """<!doctype html><html lang="th"><head><meta charset="utf-8"><title>ร้านกาแฟบ้านสวน</title><style>
:root{--ink:oklch(24% .02 60);--paper:oklch(97% .012 215);--accent:oklch(52% .14 45)}
body{margin:0;font-family:'Noto Sans Thai','Sarabun',sans-serif;line-height:1.75;background:var(--paper);color:var(--ink)}
main{max-width:62ch;margin:0 auto;padding:4rem 1.25rem}
h1{font-size:2.25rem;line-height:1.25;margin:0 0 1rem;font-weight:700}
a{color:var(--accent)}a:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
</style></head><body><main><h1>กาแฟคั่วสดจากสวนเชียงราย</h1>
<p>คั่วทุกวันอังคารและศุกร์ ส่งถึงมือภายในสองวัน</p><p><a href="#order">สั่งซื้อรอบถัดไป</a></p></main></body></html>"""

if __name__ == "__main__":
    main()
