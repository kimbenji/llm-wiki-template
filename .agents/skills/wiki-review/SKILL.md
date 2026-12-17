---
name: wiki-review
description: my-llm-wiki 월 1회 위키 정리(Monthly Cleanup) 절차. 누락 Digest 생성·30일 초과 세션 로그 컴팩션·루트 누수 및 미소화 _sources-llm 점검·월간 지표 확인·내재화 WIP 슬롯 점검을 수행한다. "월간 정리", "월간 리뷰", "정리 팩", 월말 정리 요청 시 사용.
triggers: ["월간 정리", "월간 리뷰", "정리 팩", "wiki review"]
---
# wiki-review

금요일 15분 주간 리뷰를 대체하는 **월 1회 위키 정리(Monthly Cleanup)** 절차다. 리듬과 지표는 `_wiki/_schema.md` §9, Digest·컴팩션 세부는 `.agents/skills/wiki-lint/SKILL.md` 절차 B·D를 따른다.

## 시작

1. `python3 -I -B _tools/wiki_lint.py --report`, `python3 -I -B _tools/wiki_lint.py --metrics`, `python3 -I -B _tools/study_tracker.py status`를 실행해 이번 달 정리 대상·지표·WIP 현황을 파악한다.
2. 아래 3단계 순서(① Digest·컴팩션 → ② 누수·미소화 `_sources-llm/` 정리 → ③ 내재화 WIP 점검)로 진행한다.

## 단계 1 — 누락 Digest 생성 및 세션 로그 컴팩션

- `--report`에서 `digest_gap` 또는 `log_compaction`이 잡히면 `.agents/skills/wiki-lint/SKILL.md` **절차 D**를 실행한다.
- 당월 또는 누락된 월의 `_wiki/digest-YYYY-MM.md`를 생성하고(여러 달을 묶으면 frontmatter `covers`에 모두 기재), 30일이 넘은 `_wiki/_session-log.md` 엔트리를 해당 Digest로 옮긴 뒤 로그에서 제거한다.
- `--metrics` 출력 표(M4·M5·`_sources-llm/` 소화율·내재화 현황)를 Digest에 포함하고 `_wiki/_index.md` Digests 절을 갱신한다.

## 단계 2 — 루트 누수·미소화 `_sources-llm/` 정리 (1/2/3 선택)

- `--report`의 `root_leak`와 `_wiki/`에서 아직 참조되지 않은 최근 `_sources-llm/` 노트를 확인한다.
- 항목마다 **1/2/3 숫자 선택지**를 제시하고 사용자 결정에 따라 처리한다(소규모 묶음으로 묻는다).
  - 예: `1. 위키 반영(Ingest) 또는 지정 폴더로 이동` / `2. 그대로 유지` / `3. .trash/ 이동`
- 규칙:
  - 위키 반영(Ingest)은 `wiki-lint` 절차 B를 따른다.
  - 이동 또는 `.trash/` 처리 시 대상 경로를 먼저 보이고 확인을 받은 뒤 실행한다.
  - 사람 원본 노트의 내용은 고치지 않는다(승인된 이동·받아쓰기만 수행).

## 단계 3 — 내재화 WIP(`study_stage` 1~3) 슬롯 점검

- `study_tracker.py status` 결과에서 현재 `learning`(Stage 1~3) 토픽 목록과 WIP(권장 5개, 최대 7개)를 보여준다.
- 오래 정체되었거나 기한이 크게 밀린 토픽에 대해 숫자로 결정을 받는다.
  - `1. 유지` (복습 트랙에 남겨 두고 다음 `"복습"` 때 다룸)
  - `2. 참고서로 내리기` (`python3 -I -B _tools/study_tracker.py drop <topic>` 실행해 `study_stage`·`next_review` 제거)
  - `3. 지금 1문항 복습` (`wiki-study` 절차로 즉시 1문항 진행)
- 전체 목록 확인이 필요하면 `[[study.base]]`를 함께 안내한다.

## 종료

1. 수정한 `_wiki/` 파일이 있으면 `python3 -I -B _tools/wiki_lint.py --changed <고친 파일들>`로 `CRITICAL`·`PENDING` 0을 확인한다.
2. `_wiki/_session-log.md` 최상단에 1줄 남긴다. 형식은 `- **YYYY-MM-DD** | my-llm-wiki | 월간 정리 YYYY-MM: Digest/컴팩션 · 누수/미소화 정리 N건 · WIP n/5 점검`이다.
3. 사용자에게 한 줄로 보고한다. 토픽 수 같은 개수를 성과 지표로 말하지 않는다.
