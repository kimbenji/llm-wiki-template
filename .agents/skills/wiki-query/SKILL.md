---
name: wiki-query
description: my-llm-wiki LLM Wiki 지식 조회(Query) 및 저장 판단(Capture Decision) 표준 절차. 질문 유형별 라우팅(topical/synthetic → _wiki 우선, entity lookup → 원본 우선, persona → 자기모델 우선), 4건 이상 배치 병렬 탐색, 출처·신뢰도 분리 표기, 답변 말미 간결한 위키 저장 제안(1/2/3)에 사용한다. "위키에서 찾아줘", "~에 대해 알려줘", "내 기준으로 판단해줘", "wiki query", "위키 검색" 요청 시 사용.
triggers: ["wiki query", "위키 검색", "위키 조회", "위키에서 찾아줘"]
---
# wiki-query

`my-llm-wiki` 볼트 내에서 Antigravity와 Claude Code가 공통으로 사용하는 **LLM Wiki 지식 조회(Query) 및 저장 판단(Capture Decision)** 스킬이다. 기준 정본은 `_wiki/_schema.md` §0·§3-2·§3-3에 있다.

## 1. 질문 유형 분류 및 라우팅 (Step 1)

| 질문 유형 | 판별 기준 및 예시 | 조회 시작점 및 순서 |
|---|---|---|
| **Topical / Synthetic** | 개념·비교·원리·트렌드·가이드 질문 ("X와 Y 비교", "X에 대해 알려줘") | `_wiki/_index.md` → 관련 `moc-*.md` → 후보 `topic-*.md` → (부족 시) 원본 계층 |
| **Entity Lookup** | 특정 파일·날짜·사람·회의록·원문 구절 찾기 ("언제 적었지?", "어느 파일에 있나?") | 원본 계층(`raw/`, `Clippings/`, `_sources-llm/`) `rg` 우선 검색 → 관련 `_wiki/` 확인 |
| **Persona / 자기기준** | 개인 맥락·학습·의사결정·커리어·위임 경계 ("내 스타일로", "내 기준으로") | `_wiki/topic-persona-agent-prompt.md`를 코어 지침으로 삼고 `topic-persona`·`topic-decision-principles`·`topic-learning-style`·`topic-personal-operating-system` 우선 조회 |

## 2. 탐색 실행 기준 (Step 2)

- **일상 조회 (후보 Topic·원본 1~3건 + 웹 검색)**:
  - **메인 에이전트가 직접 수행한다** (서브에이전트 호출 금지).
  - 한 턴에 `rg` 검색, 필요한 섹션 부분 읽기(`read_file` 줄 범위 지정), `search_web`을 **도구 수준 병렬 호출**로 묶어 근거를 수집한다.
- **대규모 확장 조회 (독립된 조사 대상·도메인·장문 원본 4건 이상)**:
  - 독립된 조사 대상이 **4건 이상**일 때만 하위 모델 서브에이전트를 **병렬로 호출**해 핵심 근거·수치·인용구(`> 출처:`)만 요약받는다.
    - **Antigravity**: `invoke_subagent`에 `Model: "flash"`(단순 스캔은 `"flash_lite"`)로 병렬 실행. 호출 후 타이머/폴링 없이 턴 종료.
    - **Claude Code**: `Task` 도구에 `model: "haiku"` 또는 `"sonnet"`을 명시해 병렬 서브에이전트 호출.
- **내재화 조회 추적 (선택)**:
  - 사용자가 복습·내재화 트랙을 활용하거나 같은 토픽을 반복 조회한 경우에만 `python3 -I -B _tools/study_tracker.py hit <topic>`을 실행한다(매 조회 강제 실행하지 않음).

## 3. 근거 분리 및 답변 합성 (Step 3)

1. **출처 계층 분리 표기**:
   - **위키 컴파일 지식**: 참조한 토픽을 `[[topic-주제]]` 형태로 명시한다.
   - **원본(Raw) 자료**: 원본 노트에서 추가로 찾은 내용은 `> 출처: [[원본 파일명]]`으로 분리한다.
   - **외부 지식 / 추론**: 위키와 원본에 없는 모델 자체 지식이나 추론은 "추론" 또는 "외부 보충"으로 구분한다.
2. **신뢰도 및 상태 고지**:
   - 인용한 Topic의 `reliability` 등급(A~D·self)과 `contested` 여부를 밝힌다. `## 미확인 주장` 절의 내용은 답변 근거로 쓰지 않는다(언급 시 "미확인" 명시, 새 Topic·질답 요약으로 옮기지 않음).
   - Topic의 `## 내 판단` 절을 인용할 때는 "사용자 판단"으로 구분해 적는다.
   - Persona 질문에 답할 때는 기존 기준을 비추는 **Mirror 모드**와 맹점·자기합리화를 짚는 **Critic 모드**를 함께 제공한다.
3. **교차참조 및 도메인별 시각 자료**:
   - 답변 하단에 함께 보면 좋은 `[[관련 토픽]]` 2~4개를 1줄 설명과 함께 안내한다.
   - `[[moc-health-and-sports]]` 관련 질문(근육 동원, 운동 역학, 통증 부위, 생리·대사 기전)에는 `[[topic-open-source-human-body-modeling]]` §3의 시각 표현 체계(인라인 SVG·Mermaid·이미지)를 적극 활용한다.

## 4. 저장 가치 판단 및 제안 (Step 4 — Capture Decision & 신뢰도 게이트)

답변을 마친 뒤, 이번 질답이나 외부 자료에서 **재사용 가능한 새로운 지식**이 도출되었는지 `_wiki/_schema.md` §3-3·§6 기준으로 사전 검사한다.

- **신뢰도 사전 검사 (Reliability Gate — 제안 전 필수)**:
  - 예상 `reliability`가 `A`(1차)·`B`(신뢰 기관/전문 매체)·`C`(복수 2차 교차 확인)인지 판정한다(`## 내 판단`에 추가되는 사용자 판단은 감점 제외).
  - 기존 Topic에 근거로 추가할 때 최저 출처 등급 규칙 때문에 기존 Topic의 `reliability`를 떨어뜨리지 않는지 확인한다.
- **저장 제외 대상**: 이미 정리된 내용 요약, 일회성 사실 확인·단순 번역·파일 위치 조회, 단일 2차/개인 출처(`reliability: D`) 위주, 기존 Topic 등급 하락 유발.
- **저장 권장 대상**: `reliability: C` 이상 근거를 갖추고 기존 Topic의 빈틈을 메우거나 반복 참조할 새 도메인 주제가 도출된 경우(8:2 기존 Topic 흡수 우선).

기준을 통과했을 때만 답변 말미에 간결한 `1/2/3` 선택지를 제시한다(내재화 트랙 제안은 반복 조회 또는 사용자가 원할 때만 덧붙인다):

```markdown
---
위키 반영 후보 (예상 reliability: B):
1. 기존 [[topic-...]] 보강 — (추가할 섹션과 핵심 요지 1줄 / 현재 reliability: B 유지)
2. 새 [[topic-...]] 생성 — (등록할 [[moc-...]] 및 핵심 요지 1줄)
3. 저장하지 않음
```

- 사용자가 `1` 또는 `2`를 선택하면 `.agents/skills/wiki-lint/SKILL.md` **절차 B(Ingest 체크리스트)**에 따라 질답 요약을 `_sources-llm/`에 먼저 남기고 `sources`에 연결한 뒤 Topic·MOC·`_index.md`·역링크·`_session-log.md`를 동기화한다(1~3건은 메인이 한 턴에 직접 처리).
- 사용자가 판단 한 줄을 함께 주면 Topic의 `## 내 판단`에 날짜와 함께 직접 기록한다(원할 경우 일간노트 `raw/`에도 병기). 내재화 트랙 등록을 명시적으로 요청한 경우에만 `python3 -I -B _tools/study_tracker.py enqueue <topic>`으로 Stage 1을 등록한다.
