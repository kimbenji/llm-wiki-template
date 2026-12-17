# my-llm-wiki — Claude Code Adapter

This vault is a personal knowledge base built on Karpathy's LLM Wiki pattern. Shared rules live in `AGENTS.md` and the canonical data schema lives in `_wiki/_schema.md`; do not duplicate rule prose here.

@AGENTS.md

## Claude Harness Entrypoints

| Request | Entrypoint |
|---|---|
| Wiki search, query routing, capture decision | `wiki-query` skill (`.claude/skills/wiki-query`) |
| Wiki health check, lint, ingest, digest, hook check | `wiki-lint` skill (`.claude/skills/wiki-lint`, `.claude/settings.json`) |
| 1-minute 1-question retrieval review, study enrollment | `wiki-study` skill (`.claude/skills/wiki-study`) |
| Monthly cleanup, monthly review, WIP slot audit | `wiki-review` skill (`.claude/skills/wiki-review`) |
