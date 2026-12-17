---
name: wiki-lint
description: Standard operating procedures for LLM Wiki maintenance in my-llm-wiki. Covers wiki health checks (lint), Ingest checklist, monthly Digest generation, session log compaction, and hook verification. Use on "lint", "check wiki", "wiki health", "create digest", "ingest check", or "check hooks".
---
# wiki-lint

Deterministic tools check `_wiki/` structural invariants without calling any LLM, while the agent handles content judgment (contradictions, stale reviews, topic merges).

## Tooling

`python3 -I -B _tools/wiki_lint.py` (see `--help`). Rules match `_wiki/_schema.md` §2, §3-4, §4, and §6. `-I -B` isolates Python execution and suppresses `__pycache__`.

| Mode | Purpose | Exit Code |
|---|---|---|
| `--quick` | Session-start summary: page counts, latest Digest, CRITICAL/WARNING counts, latest 3 log lines, `[Todo]` and `[Review Due]` | `1` if any CRITICAL |
| `--changed F [F...]` | Fast check on edited files: frontmatter, `sources`, 4 required sections, line limits, broken links, backlinks, reliability, study meta, pending Index/MOC registration | `0` (`2` on CRITICAL with `--strict`) |
| `--report` | Full report in `_schema.md` §3-4 format (`CRITICAL` / `WARNING` / `INFO` / `Statistics`) | `0` |
| `--metrics` | Monthly Digest 4-metric table (M4, M5, `_sources-llm/` coverage, study status) | `0` |
| `--json` | Machine-readable findings and stats | `0` |

Use `--today YYYY-MM-DD` to override the reference date for reproducible tests. `--no-nudge` suppresses both `[Todo]` and `[Review Due]` in `--quick` (applied automatically by the hook during `focus_hours` in `_tools/wiki_config.json`).

The `[Todo]` line lists only the items that apply: `log compaction N item(s)` · `missing Digest YYYY-MM` · `ingest queue N item(s)` · `root leak N note(s)`. The first two are handled by Procedure F; the rest by Procedure E (monthly cleanup). The `[Review Due]` line provides a non-intrusive 1-line nudge when a topic in `study_stage` is due; follow `wiki-study` if the user asks to study.

Active-study queries and transitions are handled by `python3 -I -B _tools/study_tracker.py` (`due`, `status`, `hit`, `enqueue`, `pass`, `fail`, `drop`, `archive`).

## Procedure A — Session Start

1. Check `_wiki/_schema.md` §0 (principles) and §3 (operations).
2. Read `_wiki/_index.md` to see existing pages.
3. Read the latest 20 lines of `_wiki/_session-log.md` or the latest `digest-*`.
4. Review CRITICAL items from `--quick`. Report pre-existing debt to the user without blocking the current task; mention `[Todo]` / `[Review Due]` in one line without interrupting workflow.

Harnesses with configured hooks (Antigravity, Claude Code) inject steps 1–4 automatically.

## Procedure B — Ingest Checklist

Verify in order when creating or updating a Topic:

- [ ] Secure sources. For knowledge from conversation, save a Q&A summary in `_sources-llm/` first and list it in `sources` (for traceability; not counted as independent `H`/`X` evidence).
- [ ] Frontmatter: `created`, `updated`, `type`, `tags`, non-empty `sources`, plus `reliability`, `verified`, and `unverified` (`_schema.md` §6). Add `study_stage: 1` and `next_review` only when enrolling in active study (`confidence` and `origin` are optional/legacy).
- [ ] Include the 4 required sections (`## Summary`, `## Details`, `## Sources`, `## Related Topics`), stay within 300 body lines, and merge into a parent topic if under 100 body lines.
- [ ] Keep `## My Judgment` strictly human-authored (record with date; add `> Source:` if backed by a raw note). Put LLM analysis in `## Details`.
- [ ] Add `> Source:` citations for numbers and proper nouns. Isolate unverified claims in `## Unverified Claims` as `- ... (unverified)`.
- [ ] Register in relevant `moc-*.md` and `_index.md` in the same turn, and add backlinks in linked topics.
- [ ] Prepend 1 line to `_session-log.md`.
- [ ] Run `--changed <files>` and confirm 0 `PENDING` and 0 `CRITICAL`.
- [ ] Confirmation boundary: show factual corrections to the user before applying; merge/stub micro-topics without asking and log it.

## Procedure C — Interpreting Lint Findings

| Severity | Codes | Meaning | Owner |
|---|---|---|---|
| CRITICAL | `orphan`, `index_missing` | Missing from MOC or `_index.md` | Tool detects; agent registers |
| CRITICAL | `broken_link`, `over_limit`, `missing_section`, `frontmatter`, `empty_sources`, `no_digest`, `missing_file` | Structural violation or deleted `--changed` target | Fix immediately |
| WARNING | `stale`, `micro` | Not updated >90 days or <100 body lines | Agent proposes review or merges |
| WARNING | `no_callout`, `fm_field` | Missing `> Source:` or required frontmatter (`created`, `updated`, `tags`, `type`) | Enrich |
| WARNING | `no_reliability`, `reliability_over_wiki`, `unverified_inline`, `unverified_count` | Missing/invalid `reliability`, grade exceeds cited wiki topic, `## Unverified Claims` mismatch | Audit sources & fix |
| WARNING | `origin_mismatch` | `origin: mine` set while `## My Judgment` is empty | Record user judgment or adjust `origin` |
| WARNING | `study_meta`, `study_wip_over` | `study_stage`/`next_review` mismatch or WIP >7 (`archived` with `next_review` is `INFO`) | Fix via `study_tracker.py` or frontmatter |
| WARNING | `workspace_link`, `root_leak` | Link only in `_workspace/` (non-`self`/non-exempt) or unallowed root `.md` | Convert to plain path or handle in monthly review (Procedure E) |
| WARNING | `log_compaction`, `digest_gap` | Log entries >30 days old or past month missing Digest | Procedures D & F |
| INFO | `reliability_stale` | Missing `verified` or >180 days old | Re-verify against sources & update `verified` |
| INFO | `one_way`, `ambiguous`, `near_limit`, `contested`, `superseded`, `updated_date` | One-way topic link, duplicate note names, >=280 lines, contested note, stub, `--changed` date mismatch | Batch cleanup during regular review |
| PENDING | `index_sync`, `moc_sync`, `_session-log` | Sync needed in this turn (`--changed` / `Stop` hook) | Agent handles in same turn |

## Procedure D — Monthly Digest

Run at month-end or during monthly review (also resolves `digest_gap` and `log_compaction`).

1. Run `python3 -I -B _tools/wiki_lint.py --report` and `python3 -I -B _tools/wiki_lint.py --metrics`.
2. Create `_wiki/digest-YYYY-MM.md` with sections: `## Highlights`, `## New Sources`, `## Wiki Changes`, `## Session Summary`, and the `--metrics` table (`_schema.md` §8), within 200 body lines. If one Digest covers multiple months, list all in frontmatter `covers: ["YYYY-MM", ...]`.
3. Move `_session-log.md` entries older than 30 days into the corresponding Digest and remove them from the log.
4. Update the Digest section in `_index.md`.
5. Add 1 trend line comparing metrics against the previous Digest (do not use raw topic counts as a metric).
6. Prepend 1 line to `_session-log.md`.

## Procedure E — Monthly Cleanup (`wiki-review`)

When the user requests `"monthly review"` or `"monthly cleanup"`, follow `.agents/skills/wiki-review/SKILL.md`.

## Procedure F — Digest & Compaction Trigger

If `[Todo]` shows missing Digests or log compaction items, run Procedure D during monthly review or when requested without interrupting ongoing tasks.

## Hook Behavior

| Event | Antigravity (`.agents/hooks.json`) | Claude Code (`.claude/settings.json`) |
|---|---|---|
| Session start | `SessionStart` → injects `--quick` via `injectSteps` (falls back to first `PreInvocation`) | `SessionStart` → injects `--quick` context |
| Focus hours | Runs `--quick --no-nudge` during `focus_hours` | Same |
| Pre-edit backup | `PreToolUse` (`.*(write\|edit\|replace).*`) → 1 `copyfile` backup per file per session in `_tools/.backups/<session>/` (<=2MB, skips `_workspace`) | `PreToolUse` (`Write\|Edit\|MultiEdit`) → Same |
| Single block rule | `pre-write` denies creating a new `.md` in `raw/` or root without `written-by: llm` | `pre-write` denies with `permissionDecision: deny` |
| `_wiki` write | `PostToolUse` → queues `--changed` output for next `PreInvocation` | `PostToolUse` → injects `--changed` output via `additionalContext` |
| Turn end | `Stop` → queues unresolved `[CRITICAL]`/`[PENDING]` (including `_session-log`) for next `PreInvocation` | `Stop` → displays unresolved items in `systemMessage` |

One shared adapter `_tools/hooks/wiki_hook.py` handles both harnesses by inspecting stdin JSON (`conversationId` vs `session_id`). `prune_old()` automatically removes `_tools/.state/` and `_tools/.backups/` entries older than 7 days plus idle `.lock` files.

Manual smoke test:
```bash
echo '{"session_id":"manual-check","tool_name":"Edit","tool_input":{"file_path":"_wiki/_index.md"}}' | python3 _tools/hooks/wiki_hook.py pre-write
printf '%s' '{"conversationId":"manual-check","toolCall":{"name":"write_file","args":{"Path":"raw/x.md","Content":"# t","Overwrite":false}}}' | python3 _tools/hooks/wiki_hook.py pre-write
```
Delete `_tools/.state/manual-check.*` and `_tools/.backups/manual-check/` afterward.

## Principles

- Never ignore lint findings without reason; if waived, document why in `_session-log.md`.
- Do not duplicate tool-enforced rules in prose; update `_schema.md` and `_tools/wiki_lint.py` together when rules change.
