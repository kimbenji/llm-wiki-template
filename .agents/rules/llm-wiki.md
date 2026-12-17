# my-llm-wiki — Antigravity Adapter

- Loads `AGENTS.md` directly as workspace rules; do not duplicate rule prose here.
- **Batch Parallel Delegation (4+ items)**: Explicitly set `Model: "flash"` or `"flash_lite"` in `invoke_subagent`, then end your turn without `schedule` timers or polling loops.
- **Hooks & Fallback (`.agents/hooks.json`)**: If `write_file` is denied in `raw/` or the vault root for missing `written-by: llm`, save to `_sources-llm/` instead. If the `[wiki]` summary is missing at session start, run `python3 -I -B _tools/wiki_lint.py --quick`; after editing `_wiki/`, run `--changed <files>` and prepend 1 line to `_wiki/_session-log.md`.
- **Skill Entrypoints (`.agents/skills/`)**: `wiki-query` (search & capture), `wiki-lint` (health check, ingest & digest), `wiki-study` (1-minute recall), `wiki-review` (monthly cleanup).
