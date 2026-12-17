# my-llm-wiki — Antigravity 어댑터

- 공통 지침 `AGENTS.md`를 Rules로 직접 로드하므로 규칙 본문을 여기에 중복하지 않는다.
- **배치 병렬 위임(4건 이상)**: `invoke_subagent`에 `Model: "flash"` 또는 `"flash_lite"`를 명시하고, 호출 후 `schedule` 타이머·폴링 없이 턴을 종료한다.
- **Hook·폴백(`.agents/hooks.json`)**: `write_file`이 `raw/` 또는 루트에 `written-by: llm` 없이 새 `.md`를 쓰려 해 거부되면 경로를 `_sources-llm/`으로 바꿔 저장한다. 세션 시작에 `[wiki]` 요약이 안 보이면 `python3 -I -B _tools/wiki_lint.py --quick`을, `_wiki/` 편집 뒤에는 `--changed <파일>`을 직접 실행하고 `_wiki/_session-log.md` 최상단에 1줄을 남긴다.
- **스킬 진입점(`.agents/skills/`)**: 조회·저장 판단 `wiki-query`, 점검·Ingest·Digest `wiki-lint`, 1분 복습 `wiki-study`, 월간 정리 `wiki-review`.
