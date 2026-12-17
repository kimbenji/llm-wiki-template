**Languages**: [English](README.md) | [한국어](README.ko.md) | [Español](README.es.md) | [中文](README.zh.md) | [日本語](README.ja.md)

# LLM Wiki Starter Kit

A personal knowledge base template built on **Karpathy's LLM Wiki pattern**, designed to be maintained jointly by **Antigravity** and **Claude Code**.  
All deterministic checks (`wiki_lint.py`), hook protections (`wiki_hook.py`), spaced-repetition tracking (`study_tracker.py`), and Git synchronization (`git_sync.py`) run on **Python 3.9+ standard library only**—with zero third-party packages and zero LLM API calls inside the tooling layer.

---

## 3-Layer Architecture

```text
my-llm-wiki/
├── raw/                ← Human-authored notes (H) & external clippings (raw/clippings/, X). Protected from unlabelled LLM writes
├── _sources-llm/       ← LLM-generated Q&A summaries & research notes (L). Tracked in `sources`, not counted as independent H/X evidence
├── _wiki/              ← Compiled knowledge layer maintained by the LLM (_schema, _index, moc-*, topic-*, digest-*)
├── _workspace/         ← Scratch/audit workspace (not cited as general knowledge)
├── _tools/             ← Deterministic lint, study tracker, git sync, security guard, and bootstrap tools
├── .agents/            ← Antigravity rules, hook config, and core skills (wiki-query, wiki-lint, wiki-study, wiki-review)
└── .claude/            ← Claude Code settings and skill links
```

---

## 3-Minute Quick Start

### 1. Clone and Bootstrap

```bash
git clone <YOUR_TEMPLATE_REPO_URL> my-llm-wiki
cd my-llm-wiki
python3 -I -B _tools/setup.py
```

What `setup.py` configures automatically:
- Detects the current vault path and Python interpreter to generate `.agents/hooks.json`
- Sets up `.claude/settings.json` and `.claude/skills/*` links (with directory-copy fallback on Windows when symlinks are restricted)
- Installs `.git/hooks/pre-commit` pointing to `_tools/hooks/pre_commit_guard.py`

### 2. Verify the Setup

```bash
# Run the deterministic unit test suite
python3 -I -B -m unittest discover -s _tools/tests -t _tools -v

# Run full wiki integrity lint
python3 -I -B _tools/wiki_lint.py --report

# Run the security & secret guard across the vault
python3 -I -B _tools/hooks/pre_commit_guard.py --all
```

### 3. (Optional) Connect a GitHub Private Repo for Auto-Sync

```bash
git remote add origin <YOUR_PRIVATE_REPO_URL>
git push -u origin main
```

Once a remote is configured, the agent hooks synchronize automatically:
- **`SessionStart`**: Runs `git pull --rebase --autostash`. If a merge conflict occurs, it aborts the rebase cleanly (`git rebase --abort`) and warns without overwriting local work.
- **`Stop`**: Scans changed files in `allowed_paths` with `pre_commit_guard.py`, then commits and pushes automatically.
- **Manual sync** (e.g., after editing directly in Obsidian):
  ```bash
  python3 -I -B _tools/git_sync.py sync
  ```

---

## Built-in Quality & Learning Rules

- **Source Reliability (`reliability`)**: Grades topics by the weakest verified source (`A` primary/official docs, `B` trusted institutions/media, `C` cross-checked secondary sources, `D` single source, plus `self` and `secret`). Marks `verified` stale after 180 days and isolates unverified claims in `## Unverified Claims` (never re-cited).
- **Capture Decision Gate**: Only proposes saving reusable knowledge graded `reliability: C` or higher, and blocks additions that would lower an existing topic's grade.
- **Spaced-Repetition Internalization (`study_stage`)**: Opt-in active study track (`1` → `2` → `3` → `mastered` → `archived`) with a WIP cap (recommended 5, max 7) and 1-question-per-minute retrieval practice.
- **Write & Commit Guards**: `pre-write` blocks creating new `.md` files in `raw/` or the vault root without `written-by: llm` and backs up edited files to `_tools/.backups/`. `pre_commit_guard.py` blocks API keys, private keys, `reliability: secret`, and configured `blocked_domains`.
- **Language Policy**: Agent instructions are in English. New notes use English structural markers such as `## Summary`, `> Source:`, `(unverified)`, and `Correction:`. The agent uses your language for prose. Existing Korean topic headings, source and unverified markers, correction entries, and agent session headings can be kept as written. Licensed under MIT (`LICENSE`).

---

## Customizing `_tools/wiki_config.json`

Adapt folder names, focus hours, blocked domains, and Git sync behavior without editing Python code:

| Key | Default | Description |
|---|---|---|
| `vault_name` | `"my-llm-wiki"` | Vault identifier used in hook group names |
| `human_dirs` | `["raw"]` | Top-level human note folders (can be overridden to PARA folders like `["1. Projects", ...]`) |
| `clip_prefixes` | `["raw/clippings"]` | Path prefixes classified as external clippings (`X` evidence) |
| `deny_tops` | `["raw"]` | Folders where `pre-write` blocks new `.md` files without `written-by: llm` |
| `focus_hours` | `[]` | Hour range `[start, end]` to suppress `[Review Due]`/`[Todo]` nudges (e.g., `[15, 19]`) |
| `blocked_domains` | `[]` | Internal/private domains blocked by `pre_commit_guard.py` |
| `git_sync` | `enabled: true` | Controls `auto_pull_on_start`, `auto_push_on_stop`, `timeout_sec`, and `allowed_paths` |

---

## Obsidian Integration

- Open the folder as an Obsidian vault to use `_wiki/study.base` (active study queue) and `_wiki/reliability.base` (reliability overview).
- **Disable Obsidian Sync** when using Git auto-sync (`"sync": false` is pre-configured in `.obsidian/core-plugins.json`).

---

## OS Compatibility & Optional Tools

- **macOS · Linux · Windows**: Cross-platform file locking (`fcntl` on POSIX, `msvcrt` on Windows) and symlink fallback in `setup.py`.
- **Optional Tools**: `rg` (ripgrep for fast raw-source search) and `npx ctx7@latest` (up-to-date library/CLI documentation lookup).
