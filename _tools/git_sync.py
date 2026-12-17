#!/usr/bin/env python3
"""Git synchronization helper for llm-wiki (pull / push / sync / status).

Standard library only (-I -B safe). Uses wiki_config.file_lock for mutual exclusion
and pre_commit_guard.py before any commit/push. Never force-pushes.
"""
from __future__ import annotations

import argparse
import datetime
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

TOOLS_DIR = Path(__file__).resolve().parent
ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import wiki_config  # noqa: E402

GUARD_SCRIPT = TOOLS_DIR / "hooks" / "pre_commit_guard.py"


def run_git(args: List[str], timeout: int = 15) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def has_git_repo() -> bool:
    return (ROOT / ".git").exists()


def has_remote(remote: str) -> bool:
    r = run_git(["remote", "get-url", remote])
    return r.returncode == 0 and bool(r.stdout.strip())


def existing_allowed(allowed_paths: List[str]) -> List[str]:
    return [p for p in allowed_paths if (ROOT / p).exists() or run_git(["ls-files", "--", p]).stdout.strip()]


def changed_files(allowed_paths: List[str]) -> List[str]:
    paths = existing_allowed(allowed_paths)
    if not paths:
        return []
    r = run_git(["status", "--porcelain", "-z", "-uall", "--", *paths])
    if r.returncode != 0 or not r.stdout:
        return []
    out: List[str] = []
    entries = r.stdout.split("\x00")
    i = 0
    while i < len(entries):
        entry = entries[i]
        if len(entry) >= 4:
            status = entry[:2]
            path = entry[3:]
            if "R" in status or "C" in status:
                i += 1
                if i < len(entries) and entries[i]:
                    path = entries[i]
            if not status.strip().startswith("D"):
                out.append(path)
        i += 1
    return out


def do_pull(cfg: dict, quiet: bool = False) -> int:
    gs = cfg.get("git_sync", {})
    if not gs.get("enabled", True) or not has_git_repo():
        return 0
    remote = str(gs.get("remote", "origin"))
    branch = str(gs.get("branch", "main"))
    timeout = int(gs.get("timeout_sec", 15))
    if not has_remote(remote):
        return 0

    try:
        rf = run_git(["fetch", remote, branch], timeout=timeout)
    except subprocess.TimeoutExpired:
        print("[git-sync] 원격 fetch 시간 초과(오프라인) — 로컬 유지")
        return 0
    if rf.returncode != 0:
        print("[git-sync] 원격 fetch 실패(오프라인 또는 권한) — 로컬 유지")
        return 0

    rc = run_git(["rev-list", "--count", "HEAD..FETCH_HEAD"])
    behind = int(rc.stdout.strip() or "0") if rc.returncode == 0 else 0
    if behind == 0:
        if not quiet:
            print("[git-sync] 이미 최신 상태")
        return 0

    try:
        rp = run_git(["pull", "--rebase", "--autostash", remote, branch], timeout=timeout)
    except subprocess.TimeoutExpired:
        run_git(["rebase", "--abort"])
        print("[git-sync] pull 시간 초과 — rebase 중단, 수동 확인 필요")
        return 1

    if rp.returncode != 0:
        run_git(["rebase", "--abort"])
        print("[git-sync] 충돌 감지 — rebase 중단, 수동 병합 필요")
        return 1

    # autostash apply 단계에서 충돌 마커가 남은 경우에도 안전하게 감지
    ru = run_git(["diff", "--name-only", "--diff-filter=U"])
    if ru.returncode == 0 and ru.stdout.strip():
        print("[git-sync] 충돌 감지 — 수동 병합 필요")
        return 1

    if not quiet:
        print(f"[git-sync] 원격 변경 {behind}커밋 반영 완료")
    return 0


def run_guard(paths: List[str]) -> Optional[str]:
    if not paths or not GUARD_SCRIPT.is_file():
        return None
    r = subprocess.run(
        [sys.executable, "-I", "-B", str(GUARD_SCRIPT), *paths],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        return (r.stdout or r.stderr or "[GUARD] 보안 가드 차단").strip()
    return None


def make_commit_message(paths: List[str]) -> str:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    names = [Path(p).name for p in paths[:3]]
    summary = ", ".join(names)
    if len(paths) > 3:
        summary += f" 외 {len(paths) - 3}건"
    return f"sync: {now} ({summary})"


def do_push(cfg: dict, quiet: bool = False) -> int:
    gs = cfg.get("git_sync", {})
    if not gs.get("enabled", True) or not has_git_repo():
        return 0
    remote = str(gs.get("remote", "origin"))
    branch = str(gs.get("branch", "main"))
    timeout = int(gs.get("timeout_sec", 15))
    allowed = list(gs.get("allowed_paths", []))

    paths = existing_allowed(allowed)
    if not paths:
        return 0

    r_stat = run_git(["status", "--porcelain", "-uall", "--", *paths])
    if r_stat.returncode != 0 or not r_stat.stdout.strip():
        if not quiet:
            print("[git-sync] 커밋할 변경 없음")
        return 0

    check_targets = changed_files(allowed)
    guard_err = run_guard(check_targets)
    if guard_err:
        print("[git-sync] 보안 가드 차단 — 커밋·푸시 중단\n" + guard_err)
        return 1

    ra = run_git(["add", "--", *paths])
    if ra.returncode != 0:
        print("[git-sync] git add 실패: " + ra.stderr.strip())
        return 1

    rd = run_git(["diff", "--cached", "--quiet"])
    if rd.returncode == 0:
        return 0

    msg = make_commit_message(check_targets or paths)
    rc = run_git(["commit", "--no-verify", "-m", msg])
    if rc.returncode != 0:
        print("[git-sync] git commit 실패: " + (rc.stderr or rc.stdout).strip())
        return 1

    if not has_remote(remote):
        if not quiet:
            print("[git-sync] 로컬 커밋 완료 (원격 저장소 미연결)")
        return 0

    try:
        rpush = run_git(["push", remote, branch], timeout=timeout)
    except subprocess.TimeoutExpired:
        print("[git-sync] 로컬 커밋 완료, 원격 push 시간 초과(오프라인) — 보류")
        return 0
    if rpush.returncode != 0:
        print("[git-sync] 로컬 커밋 완료, 원격 push 보류(오프라인 또는 원격 선행)")
        return 0

    if not quiet:
        print(f"[git-sync] 커밋 및 push 완료 ({branch})")
    return 0


def do_status(cfg: dict) -> int:
    if not has_git_repo():
        print("[git-sync] git 저장소 아님")
        return 0
    gs = cfg.get("git_sync", {})
    remote = str(gs.get("remote", "origin"))
    branch = str(gs.get("branch", "main"))
    allowed = list(gs.get("allowed_paths", []))
    rb = run_git(["branch", "--show-current"])
    cur = rb.stdout.strip() or "(detached)"
    rem = "연결됨" if has_remote(remote) else "미연결"
    dirty = len(changed_files(allowed))
    print(f"[git-sync] branch={cur} (target={branch}) · remote={remote}({rem}) · pending_files={dirty}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Git sync helper for llm-wiki")
    ap.add_argument("action", choices=["pull", "push", "sync", "status"])
    ap.add_argument("--quiet", action="store_true", help="Suppress normal no-op/success logs")
    args = ap.parse_args()

    cfg = wiki_config.load_config(ROOT)
    lock_path = ROOT / "_tools" / ".state" / "git_sync.lock"
    with wiki_config.file_lock(lock_path):
        if args.action == "status":
            return do_status(cfg)
        if args.action == "pull":
            return do_pull(cfg, quiet=args.quiet)
        if args.action == "push":
            return do_push(cfg, quiet=args.quiet)
        if args.action == "sync":
            rc = do_pull(cfg, quiet=args.quiet)
            if rc != 0:
                return rc
            return do_push(cfg, quiet=args.quiet)
    return 0


if __name__ == "__main__":
    sys.exit(main())
