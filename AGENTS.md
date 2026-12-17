# my-llm-wiki Operating Instructions

Single shared routing charter for Antigravity and Claude Code. Always loaded, so keep it concise. The canonical source for data, metadata, and reliability grades is `_wiki/_schema.md`; task procedures live in `.agents/skills/*/SKILL.md`; folder and sync settings live in `_tools/wiki_config.json`.

## Language & Response Rules

- Reply and write prose in the user's conversation language (default: English). Always keep structural Markdown headings (`## Summary`, `## Details`, `## My Judgment`, `## Unverified Claims`, `## Sources`, `## Related Topics`), inline markers (`> Source:`, `(unverified)`, `Correction:`), and YAML frontmatter keys in English so deterministic tools work reliably. Legacy Korean equivalents in existing notes are still recognized; do not rewrite them unless asked.
- Ask before acting when a request is ambiguous; present numbered choices so the user can reply with a digit.
- For Q&A and research answers, place `[1]` footnote markers in the body and collect source links plus key takeaways in a `## Notes` section at the bottom (excluding `_wiki/topic-*.md`, which follows `_wiki/_schema.md`).

## Layers & Git Sync Principles

| Layer | Path | Principle |
|---|---|---|
| Human notes & external sources | `raw/` (`raw/clippings/` is external `X`; all else is human `H`) | LLM never creates new files here (except user-dictated notes or approved moves) |
| LLM evidence | `_sources-llm/` | Q&A summaries, research, session notes. Used for `sources` traceability; not counted as independent `H`/`X` evidence |
| Workspace | `_workspace/` | Intermediate audit/scratch outputs; never cite as general knowledge |
| Wiki | `_wiki/` | Compiled knowledge maintained by the LLM (`_schema.md`, `_index.md`, `_session-log.md`, `moc-*`, `topic-*`, `digest-*`) |
| Tools | `_tools/` | Deterministic lint, study tracker, git sync, and hooks (zero LLM calls) |

- This vault uses **Git-based auto-sync** instead of Obsidian Sync (configured via `git_sync` in `_tools/wiki_config.json`).
- `SessionStart` runs `git_sync.py pull` (`--rebase --autostash`), `Stop` runs `git_sync.py push`, and `pre_commit_guard.py` blocks secrets, blocked domains, and `reliability: secret` commits.

## 3-Step Session Start & Routing

Before reading or writing the wiki, check `_wiki/_schema.md` §0 & §3 → `_wiki/_index.md` → the latest 20 lines of `_wiki/_session-log.md` (or the latest `digest-*`).

- **Query & Capture Decision**: `wiki-query` skill (`.agents/skills/wiki-query`). For specific files, dates, or people, search `raw/`/`_sources-llm/` first with `rg`; for concepts and comparisons, search `_wiki/` first.
- **Ingest, Lint & Digest**: `wiki-lint` skill (`.agents/skills/wiki-lint`). Deterministic check: `python3 -I -B _tools/wiki_lint.py --report`.
- **1-Minute Recall & Active Study**: `wiki-study` skill (`.agents/skills/wiki-study`) and `_tools/study_tracker.py` (`learning` WIP cap: 5 recommended, 7 max).
- **Monthly Cleanup & Review**: `wiki-review` skill (`.agents/skills/wiki-review`).

## Execution Model (1–3 Direct + 4+ Batch Parallel)

- **1–3 items (routine/small tasks)**: Do not spawn subagents (`invoke_subagent`/Wave); the main agent handles them in a single turn using parallel tool calls (`rg`, `read_file`, web search, edits).
- **4+ independent items (batch tasks)**: Delegate in parallel using lower-tier models (`flash`/`flash_lite` or `sonnet`/`haiku`; never `inherit`). The main agent updates shared files (`_index.md`, `moc-*.md`, `_session-log.md`) and runs `wiki_lint.py` after completion.

## Core Invariants

- Never edit `raw/`. Creating a new `.md` in `raw/` or the vault root without `written-by: llm` is blocked by the `pre-write` hook.
- When factual verification corrects an existing claim, **show the proposed correction and get confirmation first**, then start the summary field of the session log line with `Correction:`. Keep contradictions side-by-side instead of deleting; isolate unverified claims in `## Unverified Claims` and never re-cite them.
- Merge micro-topics under 100 body lines into a parent topic and convert them to `superseded-by` stubs without asking (log the merge). `## My Judgment` is strictly for human-authored sentences.
- Never write volatile values (counts, SHAs, line counts) in prose. Never propose saving `reliability: D` single secondary/personal sources or additions that would lower an existing topic's `reliability` grade.

## Harness Adapters

- **Antigravity**: Loads `AGENTS.md` directly + `.agents/rules/llm-wiki.md` + `.agents/hooks.json` + `.agents/skills/`.
- **Claude Code**: `CLAUDE.md` (`@AGENTS.md`) + `.claude/settings.json` + `.claude/skills/`.
