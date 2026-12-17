#!/usr/bin/env python3
"""Shared configuration loader and cross-platform file lock for llm-wiki tools.

Standard library only (-I -B safe).
"""
from __future__ import annotations

import contextlib
import copy
import json
import os
from pathlib import Path
from typing import Any, Dict, Iterator

try:
    import fcntl  # type: ignore
except ImportError:
    fcntl = None  # type: ignore

try:
    import msvcrt  # type: ignore
except ImportError:
    msvcrt = None  # type: ignore

DEFAULT_CONFIG: Dict[str, Any] = {
    "vault_name": "my-llm-wiki",
    "wiki_dir": "_wiki",
    "human_dirs": ["raw"],
    "clip_prefixes": ["raw/clippings"],
    "archive_dirs": [],
    "llm_dirs": ["_sources-llm"],
    "workspace_dirs": ["_workspace"],
    "deny_tops": ["raw"],
    "root_allow": ["AGENTS.md", "CLAUDE.md", "README.md", "README.ko.md", "README.es.md", "README.zh.md", "README.ja.md", "LICENSE"],
    "daily_dir": "",
    "template_dir": "",
    "focus_hours": [],
    "workspace_exempt_prefixes": [
        "_workspace/audit/",
    ],
    "blocked_domains": [],
    "git_sync": {
        "enabled": True,
        "remote": "origin",
        "branch": "main",
        "auto_pull_on_start": True,
        "auto_push_on_stop": True,
        "timeout_sec": 15,
        "allowed_paths": [
            "_wiki",
            "_sources-llm",
            "raw",
            "_tools",
            ".agents",
            ".claude",
            "AGENTS.md",
            "CLAUDE.md",
            "README.md",
            "README.ko.md",
            "README.es.md",
            "README.zh.md",
            "README.ja.md",
            "LICENSE",
            ".gitignore",
        ],
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_config(root: Path) -> Dict[str, Any]:
    cfg_path = root / "_tools" / "wiki_config.json"
    if not cfg_path.is_file():
        return copy.deepcopy(DEFAULT_CONFIG)
    try:
        loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            return _deep_merge(DEFAULT_CONFIG, loaded)
    except Exception:
        pass
    return copy.deepcopy(DEFAULT_CONFIG)


@contextlib.contextmanager
def file_lock(lock_path: Path) -> Iterator[None]:
    """Acquire an exclusive advisory lock across POSIX (fcntl) and Windows (msvcrt)."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a+") as fh:
        if fcntl is not None:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                try:
                    fcntl.flock(fh, fcntl.LOCK_UN)
                except OSError:
                    pass
        elif msvcrt is not None:
            fh.seek(0)
            if os.path.getsize(lock_path) == 0:
                fh.write(" ")
                fh.flush()
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                try:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
        else:
            yield


def try_unlink_stale_lock(lock_path: Path) -> None:
    """Remove a stale lock file only when no process holds an active lock on it."""
    if fcntl is None:
        try:
            lock_path.unlink()
        except OSError:
            pass
        return
    try:
        with open(lock_path, "r+") as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                lock_path.unlink()
            except BlockingIOError:
                pass
            finally:
                try:
                    fcntl.flock(fh, fcntl.LOCK_UN)
                except OSError:
                    pass
    except OSError:
        pass
