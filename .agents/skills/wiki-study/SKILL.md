---
name: wiki-study
description: my-llm-wiki 내재화 트랙(Stage 1→2→3→mastered/archived) 1분 1문항 인출 복습 및 내재화 등록 절차. "복습", "오늘 복습", "wiki study", "내재화 복습", "복습 목록", "내재화 등록" 요청 시 사용.
triggers: ["복습", "오늘 복습", "wiki study", "내재화 복습", "복습 목록", "내재화 등록"]
---
# wiki-study

`my-llm-wiki`의 **내재화 트랙(Active Study)** 토픽을 1분 1문항 인출 연습으로 소화하고, 3단계 검증을 거쳐 `origin: mine`·`mastered`로 승격하는 표준 절차다. 규칙 정본은 `_wiki/_schema.md` §0-3·§6·§8에 있다.

## 0. 빠른 분기 (`복습 목록` / `내재화 등록`)

- **복습 목록·현황 확인 (`"복습 목록"`)**:
  - `python3 -I -B _tools/study_tracker.py status`를 실행해 현재 기한 도래 항목, 진행 중(`learning`, Stage 1~3) WIP(`n/5`, 최대 7개), `mastered` 현황을 3~5줄로 요약한다. 전체 목록 보기는 `[[study.base]]`를 안내한다.
- **내재화 트랙 등록 (`"내재화 등록"`)**:
  - `python3 -I -B _tools/study_tracker.py enqueue <topic>`을 실행해 `study_stage: 1`, `next_review: +1d`로 등록한다.
  - WIP 상한(권장 5개, 최대 7개)을 초과하면 새 등록 전에 기존 `learning` 토픽 1개를 먼저 졸업(`pass`)하거나 참고서로 내릴지(`drop`) 안내한다.

## 1. 기한 도래 최우선 1건 조회 (Step 1)

1. `python3 -I -B _tools/study_tracker.py due`를 실행한다.
   - `learning`(Stage 1~3) 중 `next_review <= today`인 항목을 최우선으로 1건 뽑는다.
   - `learning` 대기가 비었을 때만 `mastered` 중 `next_review <= today`인 항목을 1건 뽑는다.
2. 기한 도래 항목이 0건이면 다음 예정 복습일만 1줄로 알리고 종료한다.

## 2. 1분 1문항 출제 (Step 2)

선정된 `topic-*.md`를 읽되, **정답을 미리 요약해 주지 않고** 현재 `study_stage`에 맞는 질문 1개만 짧게 제시한다.

| `study_stage` | 간격 | 출제 초점 |
|---|---|---|
| `1` | `D+1` | **핵심 원리 1~2줄**: 이 개념·원칙의 핵심 메커니즘을 자기 말로 1~2줄 설명하기 |
| `2` | `D+7` | **함정·트레이드오프 1가지**: 실무 적용 시 놓치기 쉬운 예외·제약·트레이드오프 1가지 짚기 |
| `3` | `D+21` | **내 업무·상황 적용 판단**: 내 프로젝트·판단 기준에 적용할 때의 조건·기준·반대 지점 판단하기 |
| `mastered` | `D+90` / `D+180` | **핵심 재확인 + 탈출 옵션**: 핵심 기준 1줄 재확인(더 이상 복습이 불필요하면 `"완전 숙지"` 선택 가능 안내) |

- 사용자가 Stage 1·2 진행 중이라도 실제 업무 적용 경험을 답하며 조기 졸업을 원하면 Stage 3 기준(받아쓰기 + `재현: [[topic]]` + `## 내 판단`)으로 조기 졸업시킬 수 있다.

## 3. 답변 평가 및 상태 전이 (Step 3)

사용자 답변을 Topic 근거와 대조해 통과 여부를 판정한다.

### 3-1. 통과 시

- **`Stage 1` 통과**:
  - `python3 -I -B _tools/study_tracker.py pass <topic>` 실행 (`study_stage: 2`, `next_review: +7d`).
- **`Stage 2` 통과**:
  - `python3 -I -B _tools/study_tracker.py pass <topic>` 실행 (`study_stage: 3`, `next_review: +21d`).
- **`Stage 3` 통과 (또는 실전 적용 조기 졸업)**:
  1. **`## 내 판단` 직접 기록**: Topic의 `## 핵심 요약` 바로 다음(없으면 생성)에 `## 내 판단` 절을 두고 사용자 답변·판단 문장을 날짜와 함께 기록한다(**절대 LLM의 분석·윤문·요약을 섞지 않는다**). 사용자가 원할 경우 `raw/` 원본 메모에도 받아 적고 `재현: [[topic-...]]` 및 `> 출처: [[메모 파일명]]`를 병기한다.
  2. **`origin` 선택 표기**: `origin` 필드를 쓰는 토픽이고 `raw/` 원본 메모 받아쓰기까지 병행한 경우에만 `origin: mine`으로 올린다(원본 메모 미작성 시 생략 가능).
  3. **트래커 전이**: `python3 -I -B _tools/study_tracker.py pass <topic>` 실행 (`study_stage: mastered`, `next_review: +90d`, WIP 슬롯 반환).
- **`mastered` 통과**:
  - 일반 통과: `python3 -I -B _tools/study_tracker.py pass <topic>` 실행 (`next_review: +180d`).
  - 사용자가 `"완전 숙지"` 선택 시: `python3 -I -B _tools/study_tracker.py archive <topic>` 실행 (`study_stage: archived`, `next_review` 필드 제거).

### 3-2. 미흡 / 기억 안 남 시

1. 장황한 설명 대신 **핵심 요점 2줄만 힌트로 제시**한다.
2. `python3 -I -B _tools/study_tracker.py fail <topic>`을 실행해 `study_stage: 1`, `next_review: +1d`로 재예약한다.

## 4. 검증 및 세션 기록 (Step 4)

1. `_wiki/` 내 파일을 수정했으면 `python3 -I -B _tools/wiki_lint.py --changed <수정한 파일들>`을 실행해 `CRITICAL`·`PENDING` 0을 확인한다.
2. `_wiki/_session-log.md` 최상단에 1줄 남긴다(예: `- **YYYY-MM-DD** | my-llm-wiki | wiki-study: [[topic-...]] Stage 2 → 3`).

## 하지 않는 것

- 한 번에 여러 문항을 쏟아내지 않는다(항상 1분 1문항).
- `## 내 판단`이나 `raw/` 메모에 LLM이 지어낸 판단·분석을 섞어 적지 않는다.
- `## 내 판단` 없이 `origin: mine`으로 올리지 않는다.
