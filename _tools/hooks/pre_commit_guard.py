#!/usr/bin/env python3
"""Pre-commit and git-sync security guard for llm-wiki.

Usage:
  pre_commit_guard.py --all
  pre_commit_guard.py --staged
  pre_commit_guard.py PATH [PATH...]

Exits 0 when clean, 1 when any forbidden path, secret reliability, blocked domain,
or credential pattern is detected. Never prints sensitive content.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Iterable, List, Tuple

TOOLS_DIR = Path(__file__).resolve().parents[1]
ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import wiki_config  # noqa: E402

SKIP_SCAN_EXACT = {
    "_tools/hooks/pre_commit_guard.py",
    "_tools/wiki_config.json",
}
SKIP_SCAN_PREFIXES = (
    "_tools/tests/",
    ".git/",
)
FORBIDDEN_PREFIXES = (
    "_tools/.backups/",
    "_tools/.state/",
)
FORBIDDEN_EXACT = {
    ".claude/settings.local.json",
    "_tools/.study_state.json",
}

SECRET_RELIABILITY_RE = re.compile(r"^reliability:\s*[\"']?secret[\"']?\s*$", re.M)
FM_RE = re.compile(r"^---\n(.*?)\n---", re.S)

SECRET_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("OPENAI_KEY", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}\b")),
    ("ANTHROPIC_KEY", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("GITHUB_PAT", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b")),
    ("GITHUB_FINE_PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}\b")),
    ("GOOGLE_API_KEY", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("SLACK_TOKEN", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("PRIVATE_KEY", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
]


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def rel_of(p: Path) -> str:
    return nfc(str(p.resolve().relative_to(ROOT.resolve())).replace("\\", "/"))


def should_skip(rel: str) -> bool:
    return rel in SKIP_SCAN_EXACT or any(rel.startswith(px) for px in SKIP_SCAN_PREFIXES)


def build_domain_re(domains: List[str]) -> re.Pattern[str] | None:
    cleaned = [re.escape(d.strip()) for d in domains if isinstance(d, str) and d.strip()]
    if not cleaned:
        return None
    return re.compile(r"(?<![A-Za-z0-9.-])(?:[A-Za-z0-9-]+\.)*(?:" + "|".join(cleaned) + r")(?![A-Za-z0-9-])", re.I)


def scan_file(path: Path, rel: str, domain_re: re.Pattern[str] | None, check_forbidden: bool = True) -> List[Tuple[str, str]]:
    hits: List[Tuple[str, str]] = []
    if check_forbidden and (rel in FORBIDDEN_EXACT or any(rel.startswith(px) for px in FORBIDDEN_PREFIXES)):
        hits.append(("FORBIDDEN_PATH", rel))
    if should_skip(rel) or not path.is_file():
        return hits
    try:
        raw = path.read_bytes()
    except OSError:
        return hits
    if b"\x00" in raw[:4096]:
        return hits
    text = raw.decode("utf-8", errors="replace")

    if rel.endswith(".md"):
        m = FM_RE.match(text)
        if m and SECRET_RELIABILITY_RE.search(m.group(1)):
            hits.append(("SECRET_RELIABILITY", rel))

    if domain_re and domain_re.search(text):
        hits.append(("BLOCKED_DOMAIN", rel))

    for label, pat in SECRET_PATTERNS:
        if pat.search(text):
            hits.append((f"SECRET_PATTERN:{label}", rel))
            break
    return hits


def iter_all_files() -> Iterable[Path]:
    for dp, dns, fns in os.walk(ROOT):
        rel_dir = os.path.relpath(dp, ROOT).replace("\\", "/")
        parts = rel_dir.split("/")
        if parts[0] == ".git" or rel_dir in ("_tools/.state", "_tools/.backups"):
            dns[:] = []
            continue
        for fn in fns:
            yield Path(dp) / fn


def iter_staged_files() -> List[Path]:
    r = subprocess.run(
        ["git", "-c", "core.quotepath=false", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"],
        cwd=str(ROOT),
        capture_output=True,
    )
    if r.returncode != 0:
        return []
    out: List[Path] = []
    for raw in r.stdout.split(b"\x00"):
        if not raw:
            continue
        rel = raw.decode("utf-8", errors="replace")
        out.append(ROOT / rel)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Security and secret guard for llm-wiki")
    ap.add_argument("--all", action="store_true", help="Scan all non-.git files in the vault")
    ap.add_argument("--staged", action="store_true", help="Scan git staged files")
    ap.add_argument("paths", nargs="*", help="Specific paths to scan")
    args = ap.parse_args()

    cfg = wiki_config.load_config(ROOT)
    domain_re = build_domain_re(cfg.get("blocked_domains", []))

    targets: List[Path] = []
    if args.all:
        targets = list(iter_all_files())
    elif args.staged:
        targets = iter_staged_files()
    elif args.paths:
        for p in args.paths:
            path = Path(p)
            targets.append(path if path.is_absolute() else ROOT / path)
    else:
        targets = iter_staged_files()

    violations: List[Tuple[str, str]] = []
    seen = set()
    for p in targets:
        try:
            rel = rel_of(p)
        except ValueError:
            continue
        if rel in seen:
            continue
        seen.add(rel)
        violations.extend(scan_file(p, rel, domain_re, check_forbidden=not args.all))

    if violations:
        for rule_id, rel in violations:
            print(f"[GUARD] {rule_id}: {rel}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
