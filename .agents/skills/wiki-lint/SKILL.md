---
name: wiki-lint
description: my-llm-wiki LLM Wiki 운영 절차. 위키 점검(lint)·Ingest 체크리스트·월말 Digest 생성·세션 로그 컴팩션·hook 동작 확인에 사용한다. "위키 점검", "lint", "정리 상태 확인", "digest 만들어", "ingest 체크", "위키 hook 확인" 요청 시 사용.
---
# wiki-lint

`_wiki/`의 구조 불변조건은 결정적 도구가 검사하고, 내용 판단(모순·노후 재검토·통합 여부)은 에이전트가 맡는다. 도구는 LLM을 호출하지 않는다.

## 도구

`python3 -I -B _tools/wiki_lint.py` (옵션은 `--help`). 검사 기준은 `_wiki/_schema.md` §2·§3-4·§4·§6이다. `-I -B`는 실행 환경을 격리하고 `__pycache__`를 만들지 않는다.

| 모드 | 용도 | 종료 코드 |
|---|---|---|
| `--quick` | 세션 시작용 요약: 페이지 수, 최신 Digest, CRITICAL·WARNING 집계, 최근 세션 로그 3줄, `[할 일]` 및 `[복습 대기]` 줄 | CRITICAL 있으면 1 |
| `--changed F [F...]` | 방금 쓴 파일만 점검: frontmatter·`sources`·4 필수 섹션·상한·깨진 링크·역링크·신뢰성·내재화·Index/MOC 등록 대기(PENDING) | 0 (`--strict`면 CRITICAL에 2) |
| `--report` | `_schema.md` §3-4 형식 전체 리포트(CRITICAL/WARNING/INFO/통계) | 0 |
| `--metrics` | 월간 Digest용 4대 지표 표(M4·M5·`_sources-llm/` 소화율·내재화 현황) 출력 | 0 |
| `--json` | 기계 판독용 findings 및 stats | 0 |

`--today YYYY-MM-DD`로 기준일을 바꿀 수 있다(재현 테스트용). `--no-nudge`는 `--quick`에서 `[할 일]`과 `[복습 대기]` 줄을 모두 뺀다. hook은 `_tools/wiki_config.json`의 `focus_hours`에 설정한 몰입 시간대에 이 옵션을 붙인다.

`[할 일]` 줄은 해당하는 항목만 모은다: 세션 로그 컴팩션 N건 · Digest 없음 YYYY-MM · 수집 대기 N건 · 루트 노트 N개. 앞의 둘은 절차 F, 나머지는 절차 E(월간 정리)에서 다룬다. `[복습 대기]` 줄은 내재화 트랙(`study_stage`)에서 복습 기한이 도래한 항목이 있을 때 1줄로 비침습 넛지하며, 사용자가 `"복습"`을 요청하면 `wiki-study` 스킬을 따른다.

내재화 상태 조회·전이는 `python3 -I -B _tools/study_tracker.py` (`due`·`status`·`hit`·`enqueue`·`pass`·`fail`·`drop`·`archive`)가 담당한다.

## 절차 A — 세션 시작

1. `_wiki/_schema.md` §0(원칙)·§3(운영) 확인
2. `_wiki/_index.md`로 기존 페이지 파악
3. `_wiki/_session-log.md` 최근 20줄 또는 최신 `digest-*`
4. `--quick` 출력의 CRITICAL을 본다. 이전부터 있던 부채(legacy)는 사용자에게 알리되 이 세션의 작업을 막지 않는다. `[할 일]`·`[복습 대기]` 줄이 있으면 한 줄로 알리되 진행 중인 작업은 끊지 않는다.

hook이 설정된 하네스(Antigravity, Claude Code)에서는 1~4의 요약이 자동 주입된다.

## 절차 B — Ingest 체크리스트

새 Topic을 만들거나 기존 Topic을 보강할 때 순서대로 확인한다.

- [ ] 원본 확보. 대화에서 나온 지식이면 질답 요약을 `_sources-llm/`에 먼저 저장하고 그 노트를 `sources`에 넣는다(추적용이며 독립 근거 `H`/`X`로 세지 않음).
- [ ] frontmatter: `created`·`updated`·`type`·`tags`·`sources`(비우지 않음)와 `reliability`·`verified`·`unverified` (`_schema.md` §6). 내재화 트랙 등록 시 선택 `study_stage: 1`·`next_review`를 둔다(`confidence`·참고서 `origin`은 선택/레거시).
- [ ] `## 핵심 요약`·`## 상세`·`## 출처`·`## 관련 토픽` 4 섹션, 300줄 상한, 100줄 미만이면 모 토픽 통합 검토.
- [ ] `## 내 판단`은 사람 문장만 둔다(날짜와 함께 직접 기록 허용, 사람 원본이 있으면 `> 출처:` 병기). LLM 분석은 `## 상세`에 쓴다.
- [ ] 수치·고유명사에 `> 출처:` 링크. 확인 못 한 주장은 `## 미확인 주장`에 `- … (미확인)`으로 분리.
- [ ] 관련 `moc-*`와 `_index.md`에 같은 턴에 등록, 링크한 Topic에 역링크.
- [ ] `_session-log.md` 최상단에 1줄.
- [ ] `--changed <파일들>` 실행: PENDING 0, CRITICAL 0 확인.
- [ ] 확인 경계: 사실 검증에 따른 정정은 정정안을 보여주고 확인 후 반영. 마이크로 토픽 통합·스텁화는 확인 없이 진행하고 세션 로그에 기록.

## 절차 C — 리포트 해석

| 심각도 | 코드 | 뜻 | 조치 주체 |
|---|---|---|---|
| CRITICAL | `orphan` `index_missing` | MOC/Index 미등록 | 도구가 찾고 에이전트가 등록 |
| CRITICAL | `broken_link` `over_limit` `missing_section` `frontmatter` `empty_sources` `no_digest` `missing_file` | 구조 규칙 위반 또는 `--changed` 대상 삭제 | 즉시 수정 |
| WARNING | `stale` `micro` | 90일 노후 재검토·100줄 미만 통합 필요 | 에이전트가 제안·통합 |
| WARNING | `no_callout` `fm_field` | `> 출처:` 또는 필수 frontmatter(`created`·`updated`·`tags`·`type`) 누락 | 보강 |
| WARNING | `no_reliability` `reliability_over_wiki` `unverified_inline` `unverified_count` | `reliability` 누락/값 오류, 근거 토픽보다 높은 등급, `## 미확인 주장` 불일치 | 출처 대조·섹션 정리 |
| WARNING | `origin_mismatch` | `origin: mine`이 명시됐으나 `## 내 판단`이 비어 있음 | 사용자 판단 기록 또는 `origin` 보정 |
| WARNING | `study_meta` `study_wip_over` | `study_stage`·`next_review` 불일치, WIP 7개 초과 (`archived` 잔존 `next_review`는 INFO) | `study_tracker.py` 또는 frontmatter 보정 |
| WARNING | `workspace_link` `root_leak` | `_workspace/` 전용 링크(`self` 및 예외 제외), 루트 미허용 `.md` | 평문 경로 전환 또는 월간 정리(절차 E) |
| WARNING | `log_compaction` `digest_gap` | 30일 넘은 세션 로그, Digest 없는 달 | 절차 D·F(월간 정리에서도 실행) |
| INFO | `reliability_stale` | `verified` 누락 또는 180일 초과 | 출처 원문과 재대조 후 `verified` 날짜 갱신 |
| INFO | `one_way` `ambiguous` `near_limit` `contested` `superseded` `updated_date` | 단방향 링크, 동명 노트, 280줄 근접, 상충 병기, 스텁, `--changed` 편집일 차이 | 정기 점검 때 일괄 처리 |
| PENDING | `index_sync` `moc_sync` `_session-log` | 이 턴의 동기화 대기(`--changed`·Stop hook) | 같은 턴에 에이전트가 처리 |

## 절차 D — 월말 Digest

매월 말(또는 월간 정리 시) 실행한다. Digest 누락(`digest_gap`)·세션 로그 컴팩션(`log_compaction`)을 처리할 때도 이 절차를 따른다.

1. `python3 -I -B _tools/wiki_lint.py --report` 및 `python3 -I -B _tools/wiki_lint.py --metrics` 실행
2. `_wiki/digest-YYYY-MM.md` 생성. 구조: 이번 달 핵심 · 새로 추가된 소스 · 위키 변경 사항 · 세션 요약 · 지표(`--metrics` 표, `_schema.md` §8). 200줄 상한. 여러 달을 한 파일로 묶으면 frontmatter `covers: ["YYYY-MM", …]`에 덮는 달을 모두 적는다
3. 30일 넘은 `_session-log.md` 엔트리를 해당 월 Digest로 옮기고 로그에서 제거
4. `_index.md` Digests 절 갱신
5. 이전 Digest의 지표와 비교해 추세를 한 줄로 남긴다. 토픽 수 같은 개수는 추세로 쓰지 않는다
6. `_session-log.md` 최상단에 1줄

## 절차 E — 월간 정리 (`wiki-review`)

사용자가 `"월간 정리"`·`"월간 리뷰"`·`"정리 팩"`을 요청하면 `wiki-review` 스킬(`.agents/skills/wiki-review`)을 따른다.

## 절차 F — Digest·컴팩션 트리거

`[할 일]`에 "Digest 없음 YYYY-MM"이나 "세션 로그 컴팩션 N건"이 보이면 절차 D가 밀린 것이다. 진행 중인 작업은 끊지 않고 월간 정리 또는 사용자 요청 시 절차 D를 실행한다.

## Hook 동작

| 시점 | Antigravity (`.agents/hooks.json`) | Claude Code (`.claude/settings.json`) |
|---|---|---|
| 세션 시작 | `SessionStart` → `injectSteps`로 `--quick` 주입(미동작 시 첫 `PreInvocation` 폴백) | `SessionStart` → `--quick` 컨텍스트 주입 |
| 몰입 시간 | `focus_hours` 설정 시간대에 `--quick --no-nudge`로 `[할 일]`·`[복습 대기]` 생략 | 동일 |
| 편집 전 백업 | `PreToolUse`(`.*(write\|edit\|replace).*`) → `_tools/.backups/<session>/`에 세션당 1회 `copyfile` 백업(2MB 이하, `_workspace` 제외) | `PreToolUse`(Write·Edit·MultiEdit) → 동일 |
| 단일 차단 예외 | `pre-write`: `write_file`이 루트·`raw/`에 `written-by: llm` 없는 새 `.md` 생성 시 `deny` | `pre-write`: 동일(`permissionDecision: deny`) |
| `_wiki` 쓰기 | `PostToolUse` → `--changed` 결과를 다음 `PreInvocation`에 주입 | `PostToolUse` → `--changed` 결과를 `additionalContext`로 주입 |
| 턴 종료 | `Stop` → 미해결 `[CRITICAL]`/`[PENDING]`(세션 로그 포함)을 다음 `PreInvocation`에 주입 | `Stop` → 미해결 항목을 `systemMessage`로 표시 |

어댑터는 `_tools/hooks/wiki_hook.py` 하나이며 stdin JSON(`conversationId` vs `session_id`)으로 하네스를 판별한다. 세션 상태(`_tools/.state/`)와 백업(`_tools/.backups/`)의 7일 초과분 및 유휴 `.lock`은 `prune_old()`가 자동 정리한다.

수동 테스트:
```bash
echo '{"session_id":"manual-check","tool_name":"Edit","tool_input":{"file_path":"_wiki/_index.md"}}' | python3 _tools/hooks/wiki_hook.py pre-write
printf '%s' '{"conversationId":"manual-check","toolCall":{"name":"write_file","args":{"Path":"raw/x.md","Content":"# t","Overwrite":false}}}' | python3 _tools/hooks/wiki_hook.py pre-write
```
확인 후 `_tools/.state/manual-check.*`와 `_tools/.backups/manual-check/`를 지운다.

## 원칙

- lint 결과를 근거 없이 무시하지 않는다. 무시할 때는 `_session-log.md`에 이유를 남긴다.
- 도구가 잡을 수 있는 규칙을 지침 문서에 다시 적지 않는다. 규칙이 바뀌면 `_schema.md`와 `_tools/wiki_lint.py`를 함께 고친다.
