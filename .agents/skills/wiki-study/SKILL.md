---
name: wiki-study
description: Active-study spaced-repetition workflow (Stage 1 -> 2 -> 3 -> mastered/archived) in my-llm-wiki using 1-minute 1-question retrieval practice. Use on "study", "recall", "wiki study", "study status", or "enqueue study".
triggers: ["study", "recall", "wiki study", "study status", "enqueue study"]
---
# wiki-study

Standard procedure for practicing **Active Study** topics in `my-llm-wiki` via 1-minute 1-question retrieval and promoting them to `mastered` (`origin: mine` optional). Canonical rules live in `_wiki/_schema.md` §0-3, §0-4, §6, and §8.

## 0. Quick Branches (`study status` / `enqueue study`)

- **Check study status (`"study status"`)**:
  - Run `python3 -I -B _tools/study_tracker.py status` and summarize due items, active `learning` WIP (`n/5`, max 7), and `mastered` count in 3–5 lines. Mention `[[study.base]]` for the full table.
- **Enroll a topic (`"enqueue study"`)**:
  - Run `python3 -I -B _tools/study_tracker.py enqueue <topic>` to set `study_stage: 1` and `next_review: +1d`.
  - If WIP exceeds the cap (5 recommended, 7 max), prompt the user to graduate (`pass`) or drop (`drop`) an existing `learning` topic first.

## 1. Pick Highest-Priority Due Topic (Step 1)

1. Run `python3 -I -B _tools/study_tracker.py due`.
   - Prioritizes `learning` (`Stage 1`–`3`) with `next_review <= today`.
   - Picks `mastered` with `next_review <= today` only when no `learning` items are due.
2. If nothing is due, report the next scheduled `next_review` date in 1 line and stop.

## 2. Ask 1 Question in 1 Minute (Step 2)

Read the selected `topic-*.md` **without summarizing the answer beforehand**, and ask 1 short question matching its `study_stage`:

| `study_stage` | Interval | Question Focus |
|---|---|---|
| `1` | `D+1` | **Core mechanism (1–2 lines)**: Explain the core principle in your own words |
| `2` | `D+7` | **Pitfall or trade-off**: Name 1 practical caveat, edge case, or trade-off |
| `3` | `D+21` | **Real-world judgment**: State when/how you would apply or reject this in your own work |
| `mastered` | `D+90` / `D+180` | **Quick check + exit option**: Confirm the key criterion in 1 line (offer `"fully mastered"` to archive if no longer needed) |

- If a user in Stage 1 or 2 gives a concrete real-world application answer and asks to graduate early, evaluate against Stage 3 criteria (`## My Judgment`; copy to a `raw/` note with `Recall: [[topic]]` if the user asks).

## 3. Evaluate Answer & Transition State (Step 3)

Verify the user's answer against the Topic's sources.

### 3-1. On Pass

- **`Stage 1` pass**:
  - Run `python3 -I -B _tools/study_tracker.py pass <topic>` (`study_stage: 2`, `next_review: +7d`).
- **`Stage 2` pass**:
  - Run `python3 -I -B _tools/study_tracker.py pass <topic>` (`study_stage: 3`, `next_review: +21d`).
- **`Stage 3` pass (or early graduation)**:
  1. **Record `## My Judgment` directly**: Place `## My Judgment` right after `## Summary` and record the user's own judgment sentence with the date (**never mix in LLM polishing, analysis, or summaries**). If the user asks, copy their exact words to a `raw/` note with `Recall: [[topic-...]]` and cite `> Source: [[note-name]]`.
  2. **Optional `origin`**: Only set `origin: mine` if the topic uses the legacy `origin` field and also has a `raw/` recall note.
  3. **Transition tracker**: Run `python3 -I -B _tools/study_tracker.py pass <topic>` (`study_stage: mastered`, `next_review: +90d`, frees a WIP slot). For early graduation from Stage 1 or 2, finish step 1 first, then repeat `pass` until the stage reads `mastered`; each run advances one stage, and the Stage 3 pass warns when `## My Judgment` is empty.
- **`mastered` pass**:
  - Standard pass: `python3 -I -B _tools/study_tracker.py pass <topic>` (`next_review: +180d`).
  - User chooses `"fully mastered"`: `python3 -I -B _tools/study_tracker.py archive <topic>` (`study_stage: archived`, removes `next_review`).

### 3-2. On Needs Work / Forgotten

1. Give **only a 2-line core hint** instead of a long lecture.
2. Run `python3 -I -B _tools/study_tracker.py fail <topic>` to reset to `study_stage: 1` (`next_review: +1d`).

## 4. Validate & Log (Step 4)

1. If any `_wiki/` file was edited, run `python3 -I -B _tools/wiki_lint.py --changed <files>` and confirm 0 `CRITICAL` and 0 `PENDING`.
2. Prepend 1 line to `_wiki/_session-log.md` (e.g., `- **YYYY-MM-DD** | my-llm-wiki | wiki-study: [[topic-...]] Stage 2 -> 3`).

## Non-Goals

- Never ask multiple questions at once (always 1 question per minute).
- Never fabricate or rewrite judgment text inside `## My Judgment` or `raw/` notes.
- Never set `origin: mine` while `## My Judgment` is empty.
