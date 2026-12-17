# my-llm-wiki — Claude Code 어댑터

이 vault는 Karpathy의 LLM Wiki 패턴을 적용한 개인 지식 축적 시스템이다. 공통 기준은 `AGENTS.md`, 데이터 스키마 정본은 `_wiki/_schema.md`를 따르며 규칙 본문을 여기에 중복하지 않는다.

@AGENTS.md

## Claude 전용 하네스 진입점

| 요청 | 진입점 |
|---|---|
| 위키 지식 조회 · 질문 라우팅 · 저장 가치 판단 | `wiki-query` 스킬 (`.claude/skills/wiki-query`) |
| 위키 점검 · lint · Ingest · Digest · hook 확인 | `wiki-lint` 스킬 (`.claude/skills/wiki-lint`, `.claude/settings.json`) |
| 1분 1문항 인출 복습 · 내재화 등록 | `wiki-study` 스킬 (`.claude/skills/wiki-study`) |
| 월간 정리 · 월간 리뷰 · WIP 슬롯 점검 | `wiki-review` 스킬 (`.claude/skills/wiki-review`) |
