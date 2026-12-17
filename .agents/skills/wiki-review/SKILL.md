---
name: wiki-review
description: Monthly wiki cleanup procedure for my-llm-wiki. Generates missing Digests, compacts session logs older than 30 days, resolves root_leak and undigested _sources-llm/ notes, checks monthly metrics, and audits active-study WIP slots. Use on "monthly review", "monthly cleanup", or "wiki review".
triggers: ["monthly review", "monthly cleanup", "wiki review"]
---
# wiki-review

**Monthly Wiki Cleanup** procedure. Cadence and metrics follow `_wiki/_schema.md` §8; Digest and compaction details follow `.agents/skills/wiki-lint/SKILL.md` Procedures B and D.

## Start

1. Run `python3 -I -B _tools/wiki_lint.py --report`, `python3 -I -B _tools/wiki_lint.py --metrics`, and `python3 -I -B _tools/study_tracker.py status`.
2. Proceed through the 3 stages below in order.

## Stage 1 — Missing Digests & Session Log Compaction

- If `--report` flags `digest_gap` or `log_compaction`, run `.agents/skills/wiki-lint/SKILL.md` **Procedure D**.
- Create `_wiki/digest-YYYY-MM.md` for the current or missing months (use frontmatter `covers: [...]` if one file spans multiple months), move `_session-log.md` entries older than 30 days into it, and remove them from the log.
- Include the `--metrics` table (M4, M5, `_sources-llm/` coverage, study status) and update `_wiki/_index.md`.

## Stage 2 — Root Leaks & Undigested `_sources-llm/` Notes (1/2/3 Choices)

- Review `root_leak` findings from `--report` and recent `_sources-llm/` notes not yet cited in `_wiki/`.
- Present **1/2/3 numbered choices** in small batches:
  - Example: `1. Ingest into wiki or move to folder` / `2. Keep as-is` / `3. Move to .trash/`
- Rules:
  - Follow `wiki-lint` Procedure B when ingesting.
  - Show the destination path and get confirmation before moving or trashing files.
  - Never alter the prose of human-authored `raw/` notes (only approved moves or dictation).

## Stage 3 — Active-Study WIP (`study_stage` 1–3) Slot Audit

- Show current `learning` (`Stage 1`–`3`) topics and WIP count (`5` recommended, `7` max) from `study_tracker.py status`.
- Ask for a numbered decision on stalled or overdue topics:
  - `1. Keep` (leave in active study for the next `"review"` session)
  - `2. Return to reference` (`python3 -I -B _tools/study_tracker.py drop <topic>`)
  - `3. Review 1 question now` (run `wiki-study` immediately)
- Mention `[[study.base]]` if the user wants the full view.

## Wrap-up

1. If any `_wiki/` file changed, run `python3 -I -B _tools/wiki_lint.py --changed <files>` and confirm 0 `CRITICAL` and 0 `PENDING`.
2. Prepend 1 line to `_wiki/_session-log.md`: `- **YYYY-MM-DD** | my-llm-wiki | Monthly review YYYY-MM: Digest/compaction · cleaned N items · audited WIP n/5`.
3. Report back in 1 concise line. Do not present raw topic counts as performance metrics.
