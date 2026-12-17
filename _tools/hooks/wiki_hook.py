#!/usr/bin/env python3
"""Harness-neutral hook adapter for the llm-wiki lint and git sync.

Usage: wiki_hook.py <event>   event: session-start | pre-invocation | pre-write | post-write | stop
Reads the hook payload (Claude Code or Antigravity JSON) from stdin, runs _tools/wiki_lint.py
(and optionally _tools/git_sync.py), and answers in the calling harness's format.
A Write that creates a new .md inside a protected human folder without `written-by: llm`
is denied with guidance.
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1]
ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import wiki_config  # noqa: E402

CFG = wiki_config.load_config(ROOT)
LINT = TOOLS_DIR / "wiki_lint.py"
GIT_SYNC_SCRIPT = TOOLS_DIR / "git_sync.py"
STATE_DIR = TOOLS_DIR / ".state"
BACKUP_DIR = TOOLS_DIR / ".backups"
SESSION_LOG = ROOT / CFG.get("wiki_dir", "_wiki") / "_session-log.md"
KEEP_DAYS = 7
_fh = CFG.get("focus_hours", [])
FOCUS_HOURS = range(int(_fh[0]), int(_fh[1])) if isinstance(_fh, list) and len(_fh) == 2 else range(0, 0)
BACKUP_MAX = 2 * 1024 * 1024
NO_BACKUP = ("_tools/.backups", "_tools/.state", ".obsidian", ".trash", "_workspace", ".git")
DENY_TOPS = tuple(CFG.get("deny_tops", ["raw"]))
ROOT_ALLOW = tuple(CFG.get("root_allow", ["AGENTS.md", "CLAUDE.md", "README.md"]))
GIT_SYNC_CFG = CFG.get("git_sync", {})
PATH_KEY_RE = re.compile(r"(file|path)", re.I)
WRITTEN_BY_RE = re.compile(r"^written-by:\s*llm\s*$", re.M)
WRITE_TOOL_RE = re.compile(r"write", re.I)
DENY_TEXT = ("Store LLM-authored notes in `_sources-llm/`. To create a new file in protected folder {}, "
             "add `written-by: llm` to frontmatter and retry.")


def nfc(s):
    return unicodedata.normalize("NFC", s)


def _path_values(obj, hits):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and PATH_KEY_RE.search(k):
                hits.append(v)
            elif isinstance(v, (dict, list)):
                _path_values(v, hits)
    elif isinstance(obj, list):
        for v in obj:
            _path_values(v, hits)


def read_payload():
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except Exception:
        return {}


def harness_of(payload):
    return "antigravity" if "conversationId" in payload else "claude"


def session_of(payload):
    sid = payload.get("session_id") or payload.get("conversationId") or "default"
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(sid))[:80]


def rel_of(p):
    p = p.strip()
    if not p:
        return None
    path = Path(p) if p.startswith("/") else ROOT / p
    try:
        return str(path.resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except (ValueError, OSError):
        return None


def top_of(rel):
    parts = nfc(rel).split("/")
    return parts[0] if len(parts) > 1 else ""


def classify(payload):
    hits = []
    _path_values(payload, hits)
    wiki = set()
    wiki_dir = CFG.get("wiki_dir", "_wiki")
    for p in hits:
        if not p.strip().endswith(".md"):
            continue
        rel = rel_of(p)
        if not rel:
            continue
        parts = nfc(rel).split("/")
        if len(parts) == 2 and parts[0] == wiki_dir:
            wiki.add(rel)
    return sorted(wiki)


def run_lint(*args):
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(LINT), *args], capture_output=True, text=True, timeout=20, cwd=str(ROOT))
        return (r.stdout or "") + (("\n" + r.stderr) if r.stderr.strip() else "")
    except Exception as e:
        return "[wiki-lint] failed: {}".format(e)


def run_git_sync(action):
    if not GIT_SYNC_CFG.get("enabled", True) or not (ROOT / ".git").exists() or not GIT_SYNC_SCRIPT.is_file():
        return ""
    if action == "pull" and not GIT_SYNC_CFG.get("auto_pull_on_start", True):
        return ""
    if action == "push" and not GIT_SYNC_CFG.get("auto_push_on_stop", True):
        return ""
    timeout = int(GIT_SYNC_CFG.get("timeout_sec", 15)) + 5
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(GIT_SYNC_SCRIPT), action, "--quiet"],
                           capture_output=True, text=True, timeout=timeout, cwd=str(ROOT))
        return ((r.stdout or "") + (("\n" + r.stderr) if r.stderr.strip() else "")).strip()
    except Exception as e:
        return "[git-sync] failed: {}".format(e)


def fresh_state():
    now = time.time()
    return {"v": 2, "t0": now, "ts": now, "started": False, "written": [], "pending": [],
            "last_stop": 0.0, "backed_up": []}


@contextlib.contextmanager
def locked_state(sid):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    f = STATE_DIR / "{}.json".format(sid)
    with wiki_config.file_lock(STATE_DIR / "{}.lock".format(sid)):
        st = fresh_state()
        if f.exists():
            try:
                st.update(json.loads(f.read_text(encoding="utf-8")))
            except Exception:
                pass
        yield st
        st["ts"] = time.time()
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, f)


def prune_old(active_sid=None):
    now = time.time()
    cutoff = now - KEEP_DAYS * 86400
    lock_idle_cutoff = now - 300
    if STATE_DIR.exists():
        for old in STATE_DIR.glob("*.json"):
            try:
                if old.stat().st_mtime < cutoff:
                    old.unlink()
            except OSError:
                pass
        for lf in STATE_DIR.glob("*.lock"):
            if active_sid and lf.stem == active_sid:
                continue
            if lf.stem == "git_sync":
                continue
            try:
                st = lf.stat()
                json_exists = (STATE_DIR / (lf.stem + ".json")).exists()
                if st.st_mtime < cutoff or not json_exists or (st.st_size == 0 and st.st_mtime < lock_idle_cutoff):
                    wiki_config.try_unlink_stale_lock(lf)
            except OSError:
                pass
    if BACKUP_DIR.exists():
        for f in BACKUP_DIR.rglob("*"):
            if f.is_file():
                try:
                    if f.stat().st_mtime < cutoff:
                        f.unlink()
                except OSError:
                    pass
        for d in sorted((p for p in BACKUP_DIR.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
            try:
                d.rmdir()
            except OSError:
                pass


def out_json(obj):
    print(json.dumps(obj, ensure_ascii=False))


def quick_args():
    return ["--quick", "--no-nudge"] if time.localtime().tm_hour in FOCUS_HOURS else ["--quick"]


def tool_and_args(payload):
    tc = payload.get("toolCall")
    if isinstance(tc, dict):
        return str(tc.get("name", "")), tc.get("args") or {}
    return str(payload.get("tool_name", "")), payload.get("tool_input") or {}


def target_of(args):
    return str(args.get("file_path") or args.get("TargetFile") or args.get("AbsolutePath") or args.get("Path") or "")


def content_of(args):
    return str(args.get("content") or args.get("CodeContent") or args.get("Content") or "")


def deny_reason(tool, rel, content):
    if not WRITE_TOOL_RE.search(tool) or not rel.endswith(".md") or (ROOT / rel).exists():
        return None
    top = top_of(rel)
    if not (top in DENY_TOPS or (top == "" and rel not in ROOT_ALLOW)):
        return None
    m = re.match(r"^---\n(.*?)\n---", content or "", re.S)
    if m and WRITTEN_BY_RE.search(m.group(1)):
        return None
    return DENY_TEXT.format(top or "the vault root")


def backup(sid, rel, st):
    if rel in st["backed_up"]:
        return
    src = ROOT / rel
    if not src.is_file() or src.stat().st_size > BACKUP_MAX:
        return
    if any(rel == z or rel.startswith(z + "/") for z in NO_BACKUP):
        return
    dst = BACKUP_DIR / sid / (rel + "." + time.strftime("%H%M%S") + ".bak")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    st["backed_up"].append(rel)


def pre_write(payload, sid, h):
    tool, args = tool_and_args(payload)
    rel = rel_of(target_of(args))
    allow = {"decision": "allow"} if h == "antigravity" else None
    if not rel:
        return allow
    reason = deny_reason(tool, rel, content_of(args))
    if reason and h == "antigravity":
        return {"decision": "deny", "reason": reason}
    if reason:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": reason}}
    with locked_state(sid) as st:
        backup(sid, rel, st)
    return allow


def open_items_for(st):
    items = []
    if st["written"]:
        result = run_lint("--changed", *st["written"])
        items += [l for l in result.splitlines() if l.startswith("[CRITICAL]") or l.startswith("[PENDING]")]
        try:
            if SESSION_LOG.stat().st_mtime < st["t0"]:
                items.append("[PENDING] _session-log: wiki edited in this session, prepend 1 line to _session-log.md")
        except OSError:
            pass
    return items


def join_messages(*parts):
    return "\n".join(p for p in parts if p and p.strip())


def main():
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    payload = read_payload()
    h = harness_of(payload)
    sid = session_of(payload)

    if event == "session-start":
        with locked_state(sid) as st:
            st["started"], st["t0"] = True, time.time()
        prune_old(sid)
        sync_msg = run_git_sync("pull")
        lint_msg = run_lint(*quick_args()).rstrip()
        msg = join_messages(sync_msg, lint_msg)
        if h == "antigravity":
            out_json({"injectSteps": [{"ephemeralMessage": msg}]})
        else:
            print(msg)
        return 0

    if event == "pre-invocation":
        first_run = False
        with locked_state(sid) as st:
            msg = ""
            if not st["started"]:
                st["started"], st["t0"] = True, time.time()
                first_run = True
            elif st["pending"]:
                msg = "[wiki-lint] Previous edit check\n" + "\n".join(st["pending"])
                st["pending"] = []
        if first_run:
            prune_old(sid)
            sync_msg = run_git_sync("pull")
            lint_msg = run_lint(*quick_args()).rstrip()
            msg = join_messages(sync_msg, lint_msg)
        out_json({"injectSteps": [{"ephemeralMessage": msg}]} if msg else {})
        return 0

    if event == "pre-write":
        res = pre_write(payload, sid, h)
        if res:
            out_json(res)
        return 0

    if event == "post-write":
        wiki = classify(payload)
        with locked_state(sid) as st:
            for p in wiki:
                if p not in st["written"]:
                    st["written"].append(p)
            lines = []
            if wiki:
                result = run_lint("--changed", *wiki).rstrip()
                lines = [l for l in result.splitlines() if l.strip()]
                if len(lines) == 1 and lines[0].strip() == "[wiki-lint] OK":
                    lines = []
            if h == "antigravity":
                st["pending"].extend(lines)
        if h == "antigravity":
            out_json({})
        elif lines:
            out_json({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                             "additionalContext": "[wiki-lint] " + ", ".join(wiki) + "\n" + "\n".join(lines)}})
        return 0

    if event == "stop":
        with locked_state(sid) as st:
            items = open_items_for(st)
            st["written"], st["last_stop"] = [], time.time()
            sync_msg = run_git_sync("push")
            if sync_msg:
                items.extend(l for l in sync_msg.splitlines() if l.strip())
            if h == "antigravity":
                st["pending"] = (["[wiki-lint] Open items at turn end (non-blocking)"] + items) if items else []
            else:
                st["pending"] = []
        if h == "antigravity":
            out_json({})
        elif items:
            out_json({"systemMessage": "[wiki-lint] Remaining items in this session (non-blocking):\n" + "\n".join(items)})
        return 0

    print("[wiki-hook] unknown event: {}".format(event), file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print("[wiki-hook] {}".format(e), file=sys.stderr)
        sys.exit(0)
