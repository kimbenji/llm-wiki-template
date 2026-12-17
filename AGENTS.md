# my-llm-wiki 작업 지침

Antigravity와 Claude Code가 공유하는 단일 라우팅 헌장이다. 항상 로드되므로 짧게 유지한다. 데이터·메타데이터·등급 정본은 `_wiki/_schema.md`, 작업별 절차 정본은 `.agents/skills/*/SKILL.md`에 있으며, 폴더·동기화 설정은 `_tools/wiki_config.json`에서 관리한다.

## 대화 규칙

- 대화와 산출물은 한국어로 작성한다(코드·전문용어·고유명사 예외).
- 요청이 모호하면 작업 전에 되묻는다. 선택지는 숫자형으로 제시하고 숫자만 답해도 이어서 진행한다.
- 질의응답·조사 답변의 본문에는 `[1]` 형식의 각주 번호만 두고, 참고 문서 링크와 핵심 내용은 답변 하단 `## 주석` 절에 모아 정리한다(`_wiki/topic-*.md` 파일 본문의 기존 스키마 형식은 예외).

## 계층 및 Git 동기화 원칙

| 계층 | 경로 | 원칙 |
|---|---|---|
| 사람 원본 · 외부 원문 | `raw/` (`raw/clippings/`는 외부 원문 `X`, 그 외는 사람 원본 `H`) | LLM은 새 파일을 만들지 않는다(사람 지시 받아쓰기·이동 제외) |
| LLM 근거 | `_sources-llm/` | 질답 요약·조사·세션 요약. `sources` 추적용이며 독립 근거(`H`/`X`)로 세지 않는다 |
| 작업 공간 | `_workspace/` | 감사·평가 등 중간 작업 산출물. 일반 지식 출처 금지 |
| 위키 | `_wiki/` | LLM이 유지보수하는 컴파일 결과물(`_schema.md`·`_index.md`·`_session-log.md`·`moc-*`·`topic-*`·`digest-*`) |
| 도구 | `_tools/` | 결정적 lint·study_tracker·git_sync·hook (LLM 호출 없음) |

- 이 볼트는 Obsidian Sync 대신 **Git 기반 자동 동기화**를 기본으로 사용한다(`_tools/wiki_config.json`의 `git_sync`로 제어).
- `SessionStart`에서 `git_sync.py pull`(`--rebase --autostash`), `Stop`에서 `git_sync.py push`를 자동 실행하며, `pre_commit_guard.py`가 비밀값·차단 도메인·`reliability: secret` 커밋을 차단한다.

## 세션 시작 3단계 & 작업 라우팅

위키를 읽고 쓰기 전 `_wiki/_schema.md` §0·§3 → `_wiki/_index.md` → `_wiki/_session-log.md` 최근 20줄(또는 최신 `digest-*`) 순으로 확인한다.

- **지식 조회 · 저장 판단**: `wiki-query` 스킬(`.agents/skills/wiki-query`). 구체적 파일·날짜·사람 찾기는 `rg`로 `raw/`/`_sources-llm/` 우선, 개념·비교는 `_wiki/` 우선.
- **반영(Ingest) · 점검(Lint) · Digest**: `wiki-lint` 스킬(`.agents/skills/wiki-lint`). 결정적 검사는 `python3 -I -B _tools/wiki_lint.py --report`.
- **1분 복습 · 내재화 등록**: `wiki-study` 스킬(`.agents/skills/wiki-study`) 및 `_tools/study_tracker.py` (동시 `learning` WIP 5개, 최대 7개).
- **월간 정리 · 리뷰**: `wiki-review` 스킬(`.agents/skills/wiki-review`).

## 실행 모델 (1~3건 직접 + 4건 이상 배치 병렬)

- **1~3건 소규모·일상 작업**: 서브에이전트(`invoke_subagent`/Wave)를 띄우지 않고 메인이 도구 수준 병렬 호출(`rg`·`read_file`·`search_web`·편집)로 한 턴에 처리한다.
- **4건 이상 대규모 배치**: 독립 대상이 4건 이상일 때만 하위 모델(`flash`/`flash_lite` 또는 `sonnet`/`haiku`)로 병렬 위임하고(`inherit` 금지), 공유 파일(`_index.md`, `moc-*.md`, `_session-log.md`)과 `wiki_lint.py` 검증은 완료 후 메인이 직접 마무리한다.

## 핵심 불변 경계

- 사람 원본·외부 원문(`raw/`)은 수정하지 않으며, 루트·`raw/`에 `written-by: llm` 없이 새 `.md`를 만들면 `pre-write` 훅이 차단한다.
- 사실 검증으로 기존 주장을 정정할 때는 **정정안을 먼저 보이고 확인 후 반영**하며 세션 로그 첫머리에 `정정:`을 붙인다. 모순 시 삭제하지 않고 병기하며, 미확인 주장은 `## 미확인 주장`에만 두고 재인용하지 않는다.
- 100줄 미만 마이크로 토픽은 모 토픽 통합 후 `superseded-by` 스텁으로 전환(확인 없이 진행, 로그 기록). `## 내 판단`에는 사람 문장만 둔다.
- 본문에 이동하는 값(카운트·SHA·줄 수)을 적지 않는다. `reliability: D` 단일 2차/개인 출처나 기존 토픽 등급을 떨어뜨리는 내용은 위키 반영을 제안하지 않는다.

## 하네스별 어댑터

- **Antigravity**: `AGENTS.md` 직접 로드 + `.agents/rules/llm-wiki.md` + `.agents/hooks.json` + `.agents/skills/`.
- **Claude Code**: `CLAUDE.md`(`@AGENTS.md`) + `.claude/settings.json` + `.claude/skills/`.
