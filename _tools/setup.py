#!/usr/bin/env python3
"""Bootstrap script for llm-wiki hooks, skill links, and git pre-commit guard.

Generates .agents/hooks.json and .claude/settings.json using the current vault path
and Python interpreter, links .claude/skills/* -> .agents/skills/* (falling back to
directory copy on Windows when symlinks are restricted), and installs .git/hooks/pre-commit.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import wiki_config  # noqa: E402


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def setup_hooks(root: Path, python_exe: str, vault_name: str) -> None:
    hook_script = (root / "_tools" / "hooks" / "wiki_hook.py").resolve()
    cmd_base = f'"{python_exe}" "{hook_script}"' if " " in python_exe or " " in str(hook_script) else f"{python_exe} {hook_script}"

    ag_hooks = {
        f"{vault_name}-wiki-lint": {
            "enabled": True,
            "SessionStart": [{"type": "command", "command": f"{cmd_base} session-start", "timeout": 20}],
            "PreInvocation": [{"type": "command", "command": f"{cmd_base} pre-invocation", "timeout": 20}],
            "PreToolUse": [
                {
                    "matcher": ".*(write|edit|replace).*",
                    "hooks": [{"type": "command", "command": f"{cmd_base} pre-write", "timeout": 10}],
                }
            ],
            "PostToolUse": [
                {
                    "matcher": ".*(write|edit|replace).*",
                    "hooks": [{"type": "command", "command": f"{cmd_base} post-write", "timeout": 20}],
                }
            ],
            "Stop": [{"type": "command", "command": f"{cmd_base} stop", "timeout": 20}],
        }
    }
    write_json(root / ".agents" / "hooks.json", ag_hooks)

    claude_cmd = 'python3 "$CLAUDE_PROJECT_DIR/_tools/hooks/wiki_hook.py"'
    claude_settings = {
        "hooks": {
            "SessionStart": [
                {
                    "hooks": [
                        {
                            "type": "command",
                            "command": f"{claude_cmd} session-start",
                            "timeout": 20,
                            "statusMessage": "wiki-lint: session start summary",
                        }
                    ]
                }
            ],
            "PreToolUse": [
                {
                    "matcher": "Write|Edit|MultiEdit",
                    "hooks": [
                        {
                            "type": "command",
                            "command": f"{claude_cmd} pre-write",
                            "timeout": 10,
                            "statusMessage": "wiki-hook: pre-write backup & source protection",
                        }
                    ],
                }
            ],
            "PostToolUse": [
                {
                    "matcher": "Write|Edit|MultiEdit",
                    "hooks": [
                        {
                            "type": "command",
                            "command": f"{claude_cmd} post-write",
                            "timeout": 20,
                            "statusMessage": "wiki-lint: check edited files",
                        }
                    ],
                }
            ],
            "Stop": [
                {
                    "hooks": [
                        {
                            "type": "command",
                            "command": f"{claude_cmd} stop",
                            "timeout": 20,
                            "statusMessage": "wiki-lint: end-of-turn check",
                        }
                    ]
                }
            ],
        }
    }
    write_json(root / ".claude" / "settings.json", claude_settings)


def setup_skill_links(root: Path) -> None:
    ag_skills = root / ".agents" / "skills"
    cl_skills = root / ".claude" / "skills"
    if not ag_skills.is_dir():
        return
    cl_skills.mkdir(parents=True, exist_ok=True)
    for skill_dir in sorted(ag_skills.iterdir()):
        if not skill_dir.is_dir() or skill_dir.name.startswith("."):
            continue
        target = cl_skills / skill_dir.name
        if target.is_symlink():
            target.unlink()
        elif target.exists():
            shutil.rmtree(target)
        rel_target = os.path.relpath(skill_dir, cl_skills)
        try:
            target.symlink_to(rel_target, target_is_directory=True)
        except OSError:
            shutil.copytree(skill_dir, target)


def setup_git_pre_commit(root: Path, python_exe: str) -> bool:
    git_hooks = root / ".git" / "hooks"
    if not (root / ".git").is_dir():
        return False
    git_hooks.mkdir(parents=True, exist_ok=True)
    hook_file = git_hooks / "pre-commit"
    guard = (root / "_tools" / "hooks" / "pre_commit_guard.py").resolve()
    content = (
        "#!/bin/sh\n"
        f'"{python_exe}" -I -B "{guard}" --staged\n'
    )
    hook_file.write_text(content, encoding="utf-8")
    try:
        mode = hook_file.stat().st_mode
        hook_file.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass
    return True


def main() -> int:
    cfg = wiki_config.load_config(ROOT)
    python_exe = sys.executable or "/usr/bin/python3"
    setup_hooks(ROOT, python_exe, str(cfg.get("vault_name", "llm-wiki")))
    setup_skill_links(ROOT)
    git_installed = setup_git_pre_commit(ROOT, python_exe)
    print(f"[setup] root={ROOT}")
    print(f"[setup] hooks=.agents/hooks.json, .claude/settings.json (python={python_exe})")
    print(f"[setup] git pre-commit={'installed' if git_installed else 'skipped (no .git directory)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
