"""Shared helpers for the web-team tools. Standard library only."""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", ".nuxt", ".svelte-kit", ".turbo",
                     ".cache", "coverage", "__pycache__", ".venv", "venv", "out", ".webteam/state",
                     ".webteam/screens", "playwright-report", "test-results"}


# ----------------------------------------------------------------------------- paths
def root_from_script(script_file):
    """Project root when the script lives in <root>/.webteam/tools/."""
    p = Path(script_file).resolve()
    if p.parent.name == "tools" and p.parent.parent.name == ".webteam":
        return p.parent.parent.parent
    return find_root()


def find_root(start=None):
    p = Path(start or os.getcwd()).resolve()
    for d in [p, *p.parents]:
        if (d / ".webteam").is_dir():
            return d
    for d in [p, *p.parents]:
        if (d / ".git").exists():
            return d
    return p


def rel(root, path):
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return None


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------- globs
def _brace_expand(p):
    m = re.search(r"\{([^{}]*)\}", p)
    if not m:
        return [p]
    out = []
    for alt in m.group(1).split(","):
        out += _brace_expand(p[:m.start()] + alt + p[m.end():])
    return out


def _glob_one(p):
    i, res = 0, ""
    while i < len(p):
        c = p[i]
        if c == "*":
            if p[i:i + 2] == "**":
                if p[i:i + 3] == "**/":
                    res += "(?:.*/)?"
                    i += 3
                    continue
                res += ".*"
                i += 2
                continue
            res += "[^/]*"
        elif c == "?":
            res += "[^/]"
        else:
            res += re.escape(c)
        i += 1
    return res


_glob_cache = {}


def glob_re(pat):
    if pat not in _glob_cache:
        norm = pat.replace("\\", "/")
        if norm.startswith("./"):
            norm = norm[2:]
        _glob_cache[pat] = re.compile("^(?:" + "|".join(_glob_one(a) for a in _brace_expand(norm)) + ")$")
    return _glob_cache[pat]


def match(path, pat):
    return bool(glob_re(pat).match(path.replace("\\", "/")))


def matches_any(path, pats):
    return any(match(path, p) for p in pats)


def walk_files(root, globs, skip_dirs=None, max_bytes=1_000_000):
    """Yield (relpath, Path) for files under root matching any glob; skips heavy dirs."""
    skip = set(skip_dirs or DEFAULT_SKIP_DIRS)
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        reldir = Path(dirpath).relative_to(root).as_posix()
        reldir = "" if reldir == "." else reldir
        dirnames[:] = [d for d in dirnames
                       if d not in skip and (f"{reldir}/{d}".lstrip("/") not in skip)]
        for fn in filenames:
            rp = f"{reldir}/{fn}".lstrip("/")
            if not matches_any(rp, globs):
                continue
            fp = Path(dirpath) / fn
            try:
                if fp.stat().st_size > max_bytes:
                    continue
            except OSError:
                continue
            yield rp, fp


# ----------------------------------------------------------------------------- front matter (YAML subset)
def _scalar(v):
    v = v.strip()
    if v == "":
        return ""
    if v[0] in "\"'":
        q = v[0]
        end = v.find(q, 1)
        return v[1:end] if end != -1 else v[1:]
    v = re.sub(r"\s+#.*$", "", v).strip()
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [] if not inner else [_scalar(x) for x in inner.split(",")]
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    lo = v.lower()
    if lo in ("true", "false"):
        return lo == "true"
    if lo in ("null", "~"):
        return None
    return v


def parse_frontmatter(text):
    """Return (dict, body). Supports scalars, inline lists, '- item' lists, '- k: v' dict lists, one-level maps."""
    text = text.lstrip("﻿")
    if not text.startswith("---"):
        return {}, text
    lines = text.split("\n")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, text
    data, key, cur = {}, None, None
    for ln in lines[1:end]:
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        indent = len(ln) - len(ln.lstrip())
        s = ln.strip()
        if indent == 0:
            m = re.match(r"^([\w.-]+)\s*:\s*(.*)$", s)
            if not m:
                continue
            key, val, cur = m.group(1), m.group(2), None
            data[key] = [] if val.strip() == "" else _scalar(val)
            continue
        if key is None:
            continue
        if s.startswith("- "):
            item = s[2:].strip()
            if not isinstance(data[key], list):
                data[key] = []
            m = re.match(r"^([\w.-]+)\s*:\s*(.*)$", item)
            if m and not item.startswith(('"', "'")):
                cur = {m.group(1): _scalar(m.group(2))}
                data[key].append(cur)
            else:
                cur = None
                data[key].append(_scalar(item))
        else:
            m = re.match(r"^([\w.-]+)\s*:\s*(.*)$", s)
            if not m:
                continue
            if cur is not None:
                cur[m.group(1)] = _scalar(m.group(2))
            else:
                if isinstance(data[key], list) and not data[key]:
                    data[key] = {}
                if isinstance(data[key], dict):
                    data[key][m.group(1)] = _scalar(m.group(2))
    return data, "\n".join(lines[end + 1:])


def clean_list(v):
    if not isinstance(v, list):
        return []
    return [x for x in v if isinstance(x, str) and x.strip()]


# ----------------------------------------------------------------------------- git
def git(root, *args):
    try:
        p = subprocess.run(["git", "-C", str(root), *args], stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=120)
        return p.returncode, p.stdout
    except Exception as e:  # git missing, timeout...
        return 127, str(e)


def is_git(root):
    return git(root, "rev-parse", "--is-inside-work-tree")[0] == 0


def has_commits(root):
    return git(root, "rev-parse", "--verify", "-q", "HEAD")[0] == 0


def last_pass_tag(root):
    rc, out = git(root, "tag", "--list", "webteam/*-pass", "--sort=-creatordate")
    tags = [t for t in out.splitlines() if t.strip()] if rc == 0 else []
    return tags[0] if tags else None


def changed_files(root, base=None):
    """Files changed in the working tree vs base (tracked) plus untracked, minus ignored."""
    files = set()
    if base is None and has_commits(root):
        base = last_pass_tag(root) or "HEAD"
    if base and has_commits(root):
        rc, out = git(root, "diff", "--name-only", base)
        if rc == 0:
            files |= {l.strip() for l in out.splitlines() if l.strip()}
        rc, out = git(root, "ls-files", "--others", "--exclude-standard")
        if rc == 0:
            files |= {l.strip() for l in out.splitlines() if l.strip()}
    else:  # no commits yet: everything not ignored is new
        rc, out = git(root, "ls-files", "--cached", "--others", "--exclude-standard")
        if rc == 0:
            files |= {l.strip() for l in out.splitlines() if l.strip()}
    return sorted(files)


def diff_between(root, base, head):
    rc, out = git(root, "diff", "--name-only", base, head)
    return sorted({l.strip() for l in out.splitlines() if l.strip()}) if rc == 0 else []


# ----------------------------------------------------------------------------- ownership model
class Ownership:
    def __init__(self, data):
        self.d = data

    @classmethod
    def load(cls, root):
        data = load_json(Path(root) / ".webteam" / "ownership.json")
        if data is None:
            raise FileNotFoundError(".webteam/ownership.json not found (run build.py for this project)")
        return cls(data)

    def agents(self):
        return list(self.d.get("agents", {}))

    def _agent_globs(self, agent):
        g = list(self.d.get("agents", {}).get(agent, []))
        if agent == "orchestrator" or agent not in self.d.get("agents", {}):
            g += self.d.get("orchestrator", [])
        for sh in self.d.get("shared", []):
            if agent in sh.get("agents", []):
                g += sh.get("globs", [])
        g.append(f"docs/handoffs/*-{agent}.md")
        return g

    def allowed(self, path, agent):
        path = path.replace("\\", "/")
        for ex in self.d.get("exclusive", []):
            if matches_any(path, ex.get("globs", [])) and agent not in ex.get("only", []):
                return False
        if agent == "orchestrator":
            return matches_any(path, self._agent_globs("orchestrator")) or matches_any(path, self.d.get("orchestrator", []))
        return matches_any(path, self._agent_globs(agent))

    def owners(self, path):
        path = path.replace("\\", "/")
        return [a for a in self.agents() + ["orchestrator"] if self.allowed(path, a)]

    def global_deny(self, path):
        path = path.replace("\\", "/")
        for ex in self.d.get("global_deny_except", []):
            if match(path, ex):
                return None
        for pat in self.d.get("global_deny", []):
            if match(path, pat):
                return pat
        return None

    def audit_ignored(self, path):
        return matches_any(path.replace("\\", "/"), self.d.get("audit_ignore", []))


def render_ownership_table(own):
    rows = ["| Agent | May edit (enforced by hook + audit) |", "|---|---|"]
    for a, g in own.d.get("agents", {}).items():
        rows.append(f"| `{a}` | " + ", ".join(f"`{x}`" for x in g) + " |")
    rows.append("| `orchestrator` (main session) | " + ", ".join(f"`{x}`" for x in own.d.get("orchestrator", [])) + " |")
    out = "\n".join(rows) + "\n\n**Shared files** (the listed agents may edit; everyone else must file a Change Request):\n\n"
    for sh in own.d.get("shared", []):
        out += f"- {', '.join('`'+x+'`' for x in sh['globs'])} -> {', '.join('`'+a+'`' for a in sh['agents'])}\n"
    out += "\n**Never writable by any agent:** " + ", ".join(f"`{x}`" for x in own.d.get("global_deny", [])) + \
           (" (except " + ", ".join(f"`{x}`" for x in own.d.get("global_deny_except", [])) + ")" if own.d.get("global_deny_except") else "") + "\n"
    return out


# ----------------------------------------------------------------------------- misc
def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def load_config(root):
    cfg = load_json(Path(root) / "webteam.config.json", {}) or {}
    cfg.setdefault("commands", {})
    return cfg


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def tail(text, n=12):
    lines = [l for l in (text or "").splitlines() if l.strip()]
    return "\n".join(lines[-n:])


def run_shell(cmd, cwd, timeout=900, env=None):
    """Run a configured command string (from webteam.config.json, i.e. trusted project config)."""
    try:
        p = subprocess.run(cmd, shell=True, cwd=str(cwd), stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           env={**os.environ, "CI": "true", **(env or {})})
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout}s"
    except Exception as e:
        return 127, str(e)
