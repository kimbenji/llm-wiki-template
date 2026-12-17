---
created: "2026-04-16"
updated: "2026-12-17"
type: schema
tags:
  - domain/ai/agent
  - domain/productivity
---
# LLM Wiki Schema

> Canonical specification for data structure, reliability grading, and invariants maintained by the LLM (Antigravity / Claude Code).
> Task workflows live in `.agents/skills/*/SKILL.md`. Only the human owner may modify schema rules.

---

## 0. Karpathy LLM Wiki Principles

`_wiki/` is the compiled knowledge layer implementing the LLM Wiki pattern.

### 0-1. Three Source & Wiki Layers

| Layer | Role in This Vault | Edit Policy |
|---|---|---|
| Human notes | Notes authored by the human in `raw/` (excluding `raw/clippings/`) | LLM never creates new files here (except user-dictated notes or approved moves) |
| External sources | `raw/clippings/` — curated external articles | Read-only |
| LLM evidence | `_sources-llm/` — Q&A summaries, research, session summaries | Created by LLM; linked in `sources` for traceability, never counted as independent `H`/`X` evidence |
| Wiki | `_wiki/` — MOC, Topic, Digest, Index, Session Log | Created, updated, and compacted by LLM |
| Schema | `_wiki/_schema.md` and root `AGENTS.md` | Defined by human, followed by LLM |

Raw sources are classified by author into Human (`H`), External (`X`), and LLM (`L`). See §6 for counting rules and §7-1 for layer relationships.

### 0-2. Core Behavior

- When asked a knowledge question, check `_wiki/_index.md` and relevant Topic pages first.
- If `_wiki/` lacks detail, search raw sources as well and separate source layers in the answer.
- When the user explicitly requests ingestion, run Ingest to compile new knowledge into `_wiki/`.
- When valuable comparisons, analyses, or links emerge in conversation, propose saving to a Topic or Digest after confirmation.
- After answering with the wiki, evaluate whether the final Q&A contains reusable knowledge; if so, briefly offer save candidates.
- The wiki is a compiled layer of summaries, cross-references, noted contradictions, and synthesis — not a raw-file dump.

### 0-3. Owned Knowledge vs. Borrowed Knowledge

- **Owned knowledge** combines personal judgment and recall: (1) **Judgment** — at least 1 dated line of agreement, dissent, or applicability condition written by the human under `## My Judgment` (may be recorded directly in the Topic, with `> Source:` if backed by a raw note); (2) **Recall** — explaining or applying the concept without AI (`wiki-study` Stage 3 pass).
- **Borrowed knowledge** is material compiled from LLM Q&A, web research, or clippings without personal judgment/recall yet. It is not wrong; it is simply not yet internalized.
- **Two-axis metadata**: New topics track **Quality = `reliability` (+ `verified`, `unverified`)** and **Internalization = optional `study_stage` (+ `next_review`)**. Legacy `confidence` and `origin` are optional backward-compatible fields (`origin: mine` requires a non-empty `## My Judgment`).

### 0-4. Dual Track: Reference vs. Active Study

Not every Topic needs spaced repetition. Topics split into two tracks:

- **Reference track (default)**: `study_stage` is omitted. Serves as on-demand lookup without `[Review Due]` nudges.
- **Active Study track**: Opt-in for core topics worth internalizing. Entered when:
  1. The user explicitly requests enrolling the topic, or
  2. The user writes `## My Judgment` or accepts an enrollment suggestion after repeat queries (`query_count >= 2`).
- **WIP limit**: Keep concurrent `learning` topics (`study_stage` `1`–`3`) at **5 recommended (7 maximum)**.
- **3-stage graduation & maintenance**: `Stage 1` (`D+1`: 1–2 line core mechanism) → `Stage 2` (`D+7`: 1 practical pitfall/trade-off) → `Stage 3` (`D+21`: real-world applicability judgment). Passing Stage 3 (or early practical graduation) records the user's dated answer directly under `## My Judgment` (copy to a `raw/` note with `Recall: [[topic]]` if the user asks), promotes to `study_stage: mastered` (`next_review: +90d`), and frees a WIP slot. For early graduation, record `## My Judgment` first, then run `study_tracker.py pass` repeatedly until the stage reads `mastered`. Passing `mastered` extends to `+180d`, or choosing `"fully mastered"` moves it to `archived`. View status in `[[study.base]]`.

---

## 1. Wiki Directory Structure

```text
_wiki/
├── _schema.md          <- This file: canonical schema and invariants
├── _index.md           <- Full wiki index
├── _session-log.md     <- Agent session log (1 line per task)
├── moc-*.md            <- Maps of Content (domain knowledge maps)
├── topic-*.md          <- Synthesized topic pages
└── digest-*.md         <- Periodic summary digests
```

`_sources-llm/` lives at the vault root, outside `_wiki/` (§0-1).

---

## 2. Page Types

### 2-1. MOC (Map of Content)

| Item | Rule |
|---|---|
| Filename | `moc-{domain}.md` (kebab-case; non-ASCII letters such as Korean are allowed) |
| Role | Map linking all Topic pages and key sources in a domain |
| Structure | Grouped `[[wikilink]]` lists with a 1-line description per link |
| Updated | Whenever a new Topic is created or key sources are added |
| Line limit | **200 body lines**. Split into sub-MOCs if exceeded |

### 2-2. Topic

| Item | Rule |
|---|---|
| Filename | `topic-{subject}.md` (kebab-case; non-ASCII letters such as Korean are allowed) |
| Role | Synthesize knowledge from multiple sources into one coherent page |
| Required sections | `## Summary`, `## Details`, `## Sources`, `## Related Topics` |
| Optional section (`## My Judgment`) | Placed right after `## Summary`. Strictly human-authored sentences with dates (add `> Source:` if backed by a raw note). Put LLM analysis in `## Details` (§0-3) |
| Optional section (`## Unverified Claims`) | Placed after `## Details` and before `## Sources`. Lists unverified claims one per line as `- ... (unverified)`. Never place `(unverified)` claims in `## Summary` or `## Details` (§6) |
| Citations | Every claim must cite its original source path or URL with `> Source: [[filename]]` or `> Source: https://...` |
| Updated | During Ingest when related facts are added or revised |
| Active study | Omitted by default (reference track). Only Active Study topics carry `study_stage` and `next_review` (`[[study.base]]`) |
| Line limit | **300 body lines**. Split into sub-topics if exceeded |

### 2-3. Digest

| Item | Rule |
|---|---|
| Filename | `digest-YYYY-wWW.md` (weekly) or `digest-YYYY-MM.md` (monthly) |
| Role | Summary of learning and wiki activity for the period |
| Structure | `## Highlights`, `## New Sources`, `## Wiki Changes`, `## Session Summary` |
| Created | During monthly cleanup (§3-4) or on manual request |
| Multi-month coverage | List all covered months in frontmatter `covers: ["YYYY-MM", ...]` so lint checks `digest_gap` accurately |
| Line limit | **200 body lines** |

### 2-4. Session Log

| Item | Rule |
|---|---|
| Filename | `_session-log.md` (single file) |
| Role | Reverse-chronological log of agent sessions |
| Structure | Newest entry at top. One line per entry with date, workspace, and summary (format below) |
| Compaction | Move entries older than 30 days into the corresponding monthly Digest and remove from the log |

```markdown
- **YYYY-MM-DD** | workspace | summary
```

### 2-5. Starter Skeletons (Copy-Paste Reference)

```markdown
---
created: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
type: topic
# reliability: A | B | C | D | self | secret
# verified: "YYYY-MM-DD"
unverified: 0
tags:
  - domain/example
sources:
  - "[[qa-source-note]]"
  - "https://example.com/primary-doc"
---

# Topic Title

## Summary

- Concise core takeaway.

## Details

> Source: https://example.com/primary-doc

Detailed synthesis...

## Sources

- https://example.com/primary-doc
- [[qa-source-note]]

## Related Topics

- [[moc-example]] — Parent domain map
```

Uncomment `reliability` and `verified` only after checking the sources (§6). The skeleton has no `## My Judgment` on purpose: add it right after `## Summary` only when the user supplies a dated sentence (§0-3).

```markdown
---
created: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
type: moc
tags:
  - domain/example
---

# MOC Domain Name

## Core Topics

- [[topic-example]] — 1-line description
```

---

## 3. Operation Rules

### 3-1. Ingest (Sources → Wiki)

**Trigger:** Explicit user request (`"ingest"`, `"add this to the wiki"`) or Capture Decision choice `1`/`2`.

**Canonical workflow:** Follow `.agents/skills/wiki-lint/SKILL.md` **Procedure B**.
- Summary: (1) save conversational Q&A to `_sources-llm/` first (traceability only, not independent `H`/`X` evidence); (2) set `reliability`, `verified`, `unverified` (§6), and optional `study_stage`; (3) enforce 4 required sections and 300-line cap; (4) sync `moc-*`, `_index.md`, backlinks, and `_session-log.md`, then run `wiki_lint.py --changed`.

**Prohibitions:**
- Never modify human notes or external clippings in `raw/` (except marked agent zones, user-dictated notes, or approved moves). Save LLM-generated notes in `_sources-llm/`.
- Never copy raw sources verbatim; synthesize and cross-reference.
- Never delete contradicting claims; present both sides with sources and set `contested: true`.
- Never apply factual corrections silently; show the proposed correction first and get confirmation.
- Never write volatile values (counts, SHAs, dates, line counts, HEAD) in prose, except historical timestamps (`"Created on YYYY-MM-DD"`).

### 3-2. Query (Wiki Lookup)

**Trigger:** User questions (`"search wiki"`, `"tell me about ..."`).

| Question Type | Examples | Starting Point |
|---|---|---|
| Topical / Synthetic | "Compare X and Y", "What do we know about X?" | `_wiki/` first |
| Entity Lookup | "Find specific file, date, person, or meeting note" | Raw sources first via `rg` |

Follow `.agents/skills/wiki-query/SKILL.md`.

### 3-3. Capture Decision (Q&A → Save Proposal)

**Trigger:** After answering with the wiki, or when a conversation yields a reusable definition, comparison, criterion, or checklist.

**Principle:** Never dump whole transcripts. Distill only **reusable knowledge** from the final Q&A.

**Save criteria:**
- Concept definitions likely to be asked again
- Explanations filling gaps in an existing Topic
- Reusable criteria, checklists, comparisons, or operating principles
- Shared terminology or decision standards for this vault

**Exclude from saving:**
- One-off questions, simple translations, brief fact checks, temporary instructions, or duplicates of existing Topics
- **Single secondary/personal sources (`reliability: D`)**: Single blog posts, social posts, or opinion essays lacking official docs/papers (`A`), trusted institutions/specialist media (`B`), or cross-checked secondary sources (`C`)
- **Grade degradation**: Additions that would lower an existing Topic's `reliability` (`A`–`C`) under the weakest-verified-source rule (§6)

**Save priority:**
- Prefer absorbing into an existing Topic over creating a new one (8:2 absorb-first rule).

**Reliability Gate & Confirmation Format:**
Determine expected `reliability` (`A`–`D`) and check for grade degradation before proposing (`## My Judgment` entries do not lower the grade).
- If expected `reliability` is `D` or would degrade an existing Topic, **do not propose saving**.
- When the gate passes, append concise `1/2/3` choices (include active-study enrollment only on repeat queries or when requested):

```markdown
---
Wiki Capture Candidate (expected reliability: B):
1. Enrich existing [[topic-...]] — (1-line summary / keeps reliability: B)
2. Create new [[topic-...]] — (target [[moc-...]] & 1-line summary)
3. Do not save
```

If the user picks `1` or `2`, execute `.agents/skills/wiki-lint/SKILL.md` Procedure B. If the user includes a judgment sentence, record it under `## My Judgment` with the date. Run `study_tracker.py enqueue <topic>` only when requested.

### 3-4. Lint (Wiki Health Checks)

**Cadence:**
- **Routine non-intrusive nudge & 1-minute recall**: Session-start `--quick` prints a 1-line `[Review Due]` nudge when a topic is due (omitted via `--no-nudge` during `focus_hours` in `_tools/wiki_config.json`). On `"study"`, run `wiki-study`.
- **Monthly cleanup (`wiki-review`)**: At month-end or on `"monthly review"`, run (1) Digest & >30-day log compaction (Procedure D), (2) `root_leak` & undigested `_sources-llm/` triage (`1/2/3`), (3) `study_tracker.py status` WIP audit.
- **Quarterly check**: Review `stale` topics (>90 days without update).
- **Manual trigger:** `"lint"`, `"check wiki"`, `"wiki health"`.
- **Tool:** `python3 -I -B _tools/wiki_lint.py --report` (codes in `.agents/skills/wiki-lint/SKILL.md` Procedure C). Hooks only inject summaries without blocking workflow, except `pre-write` denying unlabelled new `.md` files in `raw/` or the vault root.

**Core Checks:**

| Check | Criteria | Action |
|---|---|---|
| **Orphans & Index** (`orphan`, `index_missing`) | Missing from MOC or `_index.md` | Register immediately |
| **Structure** (`broken_link`, `over_limit`, `missing_section`, `frontmatter`, `empty_sources`, `no_digest`) | Broken link, line cap exceeded (Topic 300, MOC 200, Digest 200, Session Log 500), missing required section, empty `sources` | Fix immediately |
| **Fragmentation, Staleness & Citations** (`micro`, `stale`, `no_callout`, `fm_field`) | <100 lines stub merge, >90d stale review, missing `> Source:`, missing required metadata (`created`, `updated`, `tags`, `type`) | Merge, enrich, or review |
| **Reliability Audit** (`no_reliability`, `reliability_over_wiki`, `unverified_inline`, `unverified_count`, `reliability_stale`) | Missing/inverted `reliability`, `## Unverified Claims` mismatch (`WARNING`), >180d `verified` (`INFO`) | Verify against sources |
| **Active Study Meta** (`study_meta`, `study_wip_over`) | `study_stage`/`next_review` mismatch, >7 concurrent `learning` topics | Fix via `study_tracker.py` or frontmatter |
| **Log & Digest** (`log_compaction`, `digest_gap`) | Log entries >30d, past month missing Digest | Monthly cleanup (Procedure D) |
| **Workspace Links & Root Leaks** (`workspace_link`, `root_leak`) | Link only in `_workspace/` (non-`self`/non-exempt), unallowed root `.md` | Convert to plain path or move |
| **Info** (`one_way`, `ambiguous`, `near_limit`, `contested`, `superseded`, `updated_date`) | One-way links, duplicate note names, >=280 lines, contested notes, stubs | Clean up periodically |

**Report Output Format:**
```markdown
## Wiki Lint Report — YYYY-MM-DD

### CRITICAL (Action Required)
- None

### WARNING (Recommended)
- None

### INFO (Reference)
- ...

### Statistics
- Total pages, Topic body length, last update, latest Digest
- One-way topic links, reliability distribution
- `_sources-llm/` coverage, M4 (30d H/X), M5 (30d corrections)
- Active study: WIP n/5 (max 7), mastered N, My Judgment n/N
- [Review Due] ... / [Todo] ... (when applicable)
```

---

## 4. Compaction Rules

Bloated pages lose clarity. Keep pages sharp with these limits:

### 4-1. Line Limits (Body Lines, Excluding Frontmatter)

| Page Type | Limit | When Exceeded |
|---|---|---|
| Topic | 300 lines | Split into sub-topics |
| MOC | 200 lines | Split into sub-MOCs |
| Digest | 200 lines | Archive older period Digests |
| Session Log | 500 lines | Move older entries to Digest |

`_tools/wiki_lint.py` counts body lines excluding YAML frontmatter.

### 4-2. Compaction Steps

1. Identify pages exceeding the limit.
2. Group content into semantic sub-units.
3. Identify separable sub-topics.
4. Create sub-topic pages.
5. Keep only a 1-line summary and link in the parent page.
6. Update MOC and `_index.md`.

### 4-3. No-Deletion Principle

- Never delete wiki page content; compaction means **compression + splitting**, not deletion.
- Never remove original `sources` links.
- This vault manages history and rollback via Git auto-sync and `pre_commit_guard.py` instead of Obsidian Sync. Before editing, `pre-write` saves a per-session backup under `_tools/.backups/` (retained for 7 days).

---

## 5. Cross-Referencing Rules

### 5-1. Wikilinks

- Between wiki pages: `[[topic-name]]`
- Raw source notes: `[[filename]]` (Obsidian resolves shortest name)
- External links: `[label](URL)`

### 5-2. Related Topics Section

Place `## Related Topics` at the bottom of every Topic page:

```markdown
## Related Topics
- [[topic-related-1]] — 1-line relationship summary
- [[topic-related-2]] — 1-line relationship summary
```

### 5-3. Bidirectional Links

When adding `A → B`, check `B` and add `B → A` if missing.

---

## 6. Metadata Rules

YAML frontmatter for all wiki pages:

```yaml
---
created: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
type: topic                    # topic | moc | digest | index | schema | log | map | monitor
tags:
  - domain/example
sources:
  - "[[source-note-1]]"
  - "https://..."
verified: "YYYY-MM-DD"         # Optional. Date sources were last checked (distinct from updated)
reliability: A                 # Required on topics after audit: A | B | C | D | self | secret
unverified: 0                  # Paired with reliability: count of items in ## Unverified Claims
study_stage: 1                 # Optional. Active study: 1 | 2 | 3 | mastered | archived
next_review: "YYYY-MM-DD"      # Optional. Next review date when study_stage is 1-3 or mastered
covers: ["YYYY-MM"]            # Optional for Digest
contested: true                # Optional when presenting conflicting claims
superseded-by: "[[topic-...]]" # Optional stub pointer after merge
# Legacy optional fields:
# confidence: high | medium | low
# origin: borrowed | mixed | mine
---
```

- `created` / `updated`: Creation date / last edit date. Update `updated` on Ingest, Lint, and `study_tracker` transitions.
- `type`: Identifies page type (instead of tags).
- **Source classification (`H`/`X`/`L`/`W`/`D` — used for M4 & reliability)**:
  - **H (Human)**: Notes in `raw/` (excluding `raw/clippings/` and `written-by: llm`)
  - **X (External)**: URLs, `raw/clippings/` notes
  - **L (LLM evidence)**: `_sources-llm/` and `_workspace/` notes, `written-by: llm` notes, conversational references — traceability only, **not counted as independent evidence**
  - **W (Wiki-derived)**: `_wiki/` pages
  - **D (Descriptive)**: Unlinked local/contextual text
- `sources`: Contributing sources. **Never leave empty.** Link Q&A summaries in `_sources-llm/`.
- `confidence` / `origin` (legacy optional): If `origin: mine` is set, `## My Judgment` must be non-empty (`origin_mismatch`).
- `covers`: Optional for Digest covering multiple months (`["YYYY-MM", ...]`).
- `contested` / `superseded-by`: Searchable flags for side-by-side contradictions (§3-1) and non-destructive merges (§4-3).
- `verified`: Set only on the date factual statements were actually checked against sources.
- `reliability`: Factual reliability grade determined by checking factual statements in the body against the original text of their cited sources:
  - Source grades: `A` primary (official docs, standards, statutes, peer-reviewed papers), `B` trusted institutions/specialist media, `C` cross-checked secondary sources, `D` single source.
  - Topic grade equals the weakest verified source supporting its factual claims (`## My Judgment` entries are excluded). Any remaining claim contradicting sources forces `D`. Personal self-model topics use `self` (no external verification). Confidential/internal topics use `secret` (excluded from audits and external transmission; treated as `D` when cited by another Topic). News-dependent topics cap at `C`.
  - Isolate unverified claims in `## Unverified Claims` and store the item count in `unverified`. If unverified + contradicted claims reach >=20% of factual claims or affect `## Summary`, rewrite from primary sources (and drop claims still unverifiable above 20%).
  - **No re-citation**: Never cite `## Unverified Claims` as evidence in other Topics or Q&A summaries. A Topic citing a Wiki page (`W`) cannot exceed that page's `reliability`.
  - Store detailed audit reports in `_workspace/audit/` when needed; view grades in `[[reliability.base]]`.
  - Lint: `no_reliability`, `reliability_over_wiki`, `unverified_inline`, `unverified_count` emit `WARNING`; missing or >180d `verified` (`reliability_stale`) emits `INFO`.
- `study_stage` / `next_review`: Optional fields for Active Study topics (§0-4; omitted on reference topics).
  - `study_stage`: `1` | `2` | `3` | `mastered` | `archived`. `next_review`: `"YYYY-MM-DD"` for `1`–`3` and `mastered`; omitted for `archived`.
  - Path: `1` (`D+1`) → `2` (`D+7`) → `3` (`D+21`) → record `## My Judgment` (copy to a `raw/` note with `Recall: [[topic]]` if the user asks) → `mastered` (`+90d`, then `+180d`, or `archived` on `"fully mastered"`). Failed recall resets to `1` (`+1d`).
  - WIP cap for `learning` (`1`–`3`): 5 recommended (7 max). Manage via `[[study.base]]`, `_tools/study_tracker.py`, and `wiki-study`.
  - Lint: `study_meta` and `study_wip_over` emit `WARNING`.
- `written-by: llm`: Required frontmatter if an LLM exception note is intentionally placed in `raw/` or the vault root; otherwise `pre-write` denies creation.

---

## 7. Vault Architecture & Workflow Integration

### 7-1. Three-Layer Layout (`raw/` + `_sources-llm/` + `_wiki/`)

| Layer | Relationship to Wiki |
|---|---|
| `raw/` | Human notes and external clippings (`raw/clippings/`). Subfolder organization is up to the user |
| `_sources-llm/` | LLM-generated evidence linked in `sources`, not counted as independent `H`/`X` evidence |
| `_wiki/` | Compiled knowledge layer (`MOC`, `Topic`, `Digest`, `Index`, `Session Log`) |

### 7-2. Tagging

Page types are identified by frontmatter `type` (§6); page-type tags are optional Obsidian filters and are not linted. Subject tags follow a consistent hierarchy (e.g., `domain/...`).

### 7-3. CODE Mapping

- **Collect** → LLM Q&A/research in `_sources-llm/`, human notes in `raw/`, external clippings in `raw/clippings/`
- **Organize** → Organize `raw/` freely as needed
- **Distill** → Compile knowledge passing the reliability gate (`>= C`) into `_wiki/`; record human judgment in `## My Judgment`
- **Express** → `wiki-study` retrieval practice and real-world application (§0-3, §0-4)

---

## 8. Operating Cadence & Metrics

Use lightweight 1-minute retrieval on demand and monthly cleanup once a month; let deterministic tools (`wiki_lint.py`, `study_tracker.py`, hooks) handle the rest.

### 8-1. Cadence

| When | Who | What |
|---|---|---|
| Session start (outside `focus_hours`) | Hook (`--quick`) | Prints 1-line `[Review Due]` nudge if due; `--no-nudge` suppresses `[Todo]` & `[Review Due]` during `focus_hours` |
| Active 1-minute recall (`"study"` / `"recall"`) | Human answers, LLM logs | `wiki-study` asks 1 question on top-priority due item (`learning` 1–3 before `mastered`). Stage 3 pass records `## My Judgment` directly and promotes to `mastered` (frees WIP slot) |
| Monthly cleanup (`"monthly review"`) | Human decides, LLM executes | `wiki-review`: (1) generate missing `digest-YYYY-MM.md` & compact >30d logs, (2) triage `root_leak`, undigested `_sources-llm/`, and `--metrics`, (3) audit `learning` WIP slots (`Keep` / `drop` / `study now`) |

### 8-2. Metrics (`python3 -I -B _tools/wiki_lint.py --metrics`)

Four deterministic metrics track evidence independence and internalization:

| Metric | Formula | Cadence |
|---|---|---|
| **M4 Evidence Independence** | Share of 30d active Topics with direct `H`/`X` sources + 30d `reliability` distribution | Monthly (Digest) · `--metrics` |
| **M5 Correction Signal** | 30d `Correction:` log entries ÷ 30d updated active Topics (healthy band: neither 0 nor spiking) | Monthly (Digest) · `--metrics` |
| **`_sources-llm/` Coverage** | Share of total & 30d `_sources-llm/` notes cited in `_wiki/` | Monthly (Digest) · `--metrics` |
| **Active Study Status** | `study_stage` WIP (`n/5`, max 7), `mastered`, `archived`, and `due` counts | On demand (`status`) · Monthly (Digest) |

- All metrics are computed deterministically by `python3 -I -B _tools/wiki_lint.py --metrics` and included in monthly Digests.
- Never use raw topic counts as a performance metric; track ratios and trends.
- Check queue and status anytime in `[[study.base]]`.
