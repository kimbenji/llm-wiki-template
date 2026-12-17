---
name: wiki-query
description: Standard procedure for LLM Wiki knowledge lookup (Query) and saving decisions (Capture Decision) in my-llm-wiki. Covers question-type routing (topical/synthetic -> _wiki first, entity lookup -> raw sources first, persona -> self-model first), 4+ batch parallel search, separated source/reliability attribution, and concise save proposals (1/2/3). Use on "wiki query", "search wiki", "find in wiki", "ask wiki", or "tell me about ...".
triggers: ["wiki query", "search wiki", "find in wiki", "ask wiki"]
---
# wiki-query

Shared **LLM Wiki Query & Capture Decision** skill for Antigravity and Claude Code in `my-llm-wiki`. Canonical rules live in `_wiki/_schema.md` §0, §3-2, and §3-3.

## 1. Classify Question & Route (Step 1)

| Question Type | Criteria & Examples | Starting Point & Order |
|---|---|---|
| **Topical / Synthetic** | Concepts, comparisons, principles, trends, guides ("Compare X and Y", "What do we know about X?") | `_wiki/_index.md` → relevant `moc-*.md` → candidate `topic-*.md` → (if needed) raw sources |
| **Entity Lookup** | Specific files, dates, people, meeting notes, exact quotes ("When did I note X?", "Which file mentions Y?") | Search `raw/` and `_sources-llm/` first via `rg` → check related `_wiki/` |
| **Persona / Self-Criteria (optional)** | Personal context, learning style, decision criteria ("By my standards", "In my style") | Query user-authored `reliability: self` topics first if present |

## 2. Search Execution (Step 2)

- **Routine lookup (1–3 candidate topics/sources + web search)**:
  - **Main agent executes directly** (do not spawn subagents).
  - Gather evidence in one turn using parallel tool calls (`rg`, targeted `read_file` line ranges, web search).
- **Large-scale lookup (4+ independent targets, domains, or long raw sources)**:
  - Only when there are **4 or more** independent targets, invoke lower-tier subagents **in parallel** to extract only key facts, numbers, and `> Source:` citations.
    - **Antigravity**: Call `invoke_subagent` with `Model: "flash"` (or `"flash_lite"` for simple scans) and end turn without timers or polling.
    - **Claude Code**: Call `Task` with `model: "haiku"` or `"sonnet"`.
- **Optional study hit tracking**:
  - Run `python3 -I -B _tools/study_tracker.py hit <topic>` only when the user actively uses the study track or repeatedly queries the same topic (do not force on every lookup).

## 3. Separate Evidence & Synthesize Answer (Step 3)

1. **Separate source layers**:
   - **Wiki-compiled knowledge**: Cite referenced topics as `[[topic-name]]`.
   - **Raw sources**: Attribute additional facts from raw notes as `> Source: [[filename]]`.
   - **External knowledge / inference**: Explicitly label model knowledge or inference outside the vault as "Inference" or "External context".
2. **Disclose reliability and status**:
   - State the `reliability` grade (`A`–`D` or `self`) and `contested` status of cited topics. Never use `## Unverified Claims` as factual evidence (if mentioned, mark it unverified and never copy it into a new topic or Q&A summary).
   - Label quotes from `## My Judgment` as "User judgment".
   - For Persona questions, provide both **Mirror mode** (reflecting existing criteria) and **Critic mode** (pointing out blind spots or rationalizations).
3. **Cross-references & visuals**:
   - Suggest 2–4 related `[[topic-...]]` links with 1-line descriptions at the end.
   - Use Mermaid diagrams, tables, or structured visuals for complex flows or trade-offs.

## 4. Capture Decision & Reliability Gate (Step 4)

After answering, check `_wiki/_schema.md` §3-3 and §6 to decide whether **reusable new knowledge** emerged.

- **Reliability Gate (required before proposing)**:
  - Determine expected `reliability`: `A` (primary/official), `B` (trusted institution/specialist media), or `C` (multiple cross-checked secondary sources). User entries in `## My Judgment` are not factual claims and do not lower the grade.
  - Ensure adding this evidence to an existing topic will not lower its `reliability` grade under the weakest-verified-source rule.
- **Exclude from saving**: Summaries of already-documented topics, one-off facts, simple translations, file-location lookups, single secondary/personal sources (`reliability: D`), or additions that degrade an existing topic's grade.
- **Recommend saving**: Reusable knowledge graded `reliability: C` or higher that fills a gap in an existing topic or warrants a new topic (prefer absorbing into an existing topic 8:2).

Only when the gate passes, append a concise `1/2/3` proposal at the end (add an active-study option only on repeat queries or when requested):

```markdown
---
Wiki Capture Candidate (expected reliability: B):
1. Enrich existing [[topic-...]] — (target section & 1-line summary / keeps reliability: B)
2. Create new [[topic-...]] — (target [[moc-...]] & 1-line summary)
3. Do not save
```

- If the user picks `1` or `2`, follow `.agents/skills/wiki-lint/SKILL.md` **Procedure B (Ingest Checklist)**: save the Q&A summary in `_sources-llm/` first, link it in `sources`, and update the Topic, MOC, `_index.md`, backlinks, and `_session-log.md` (main agent handles 1–3 items in one turn).
- If the user provides a judgment line, record it directly with the date under `## My Judgment` (optionally noting a `raw/` source note). Only run `python3 -I -B _tools/study_tracker.py enqueue <topic>` when the user explicitly opts into the active study track.
