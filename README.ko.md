**Languages**: [English](README.md) | [한국어](README.ko.md) | [Español](README.es.md) | [中文](README.zh.md) | [日本語](README.ja.md)

# LLM Wiki Starter Kit

Antigravity와 Claude Code가 함께 유지보수하는 **Karpathy LLM Wiki 패턴** 기반 개인 지식 베이스 템플릿입니다.  
외부 패키지나 LLM API 의존성 없이 **Python 3.9+ 표준 라이브러리**만으로 결정적 무결성 검증(`wiki_lint.py`), 훅 보호(`wiki_hook.py`), 인출 복습(`study_tracker.py`), Git 자동 동기화(`git_sync.py`)를 제공합니다.

---

## 3계층 구조

```text
my-llm-wiki/
├── raw/                ← 사람이 쓴 원본 노트(H) & 외부 클리핑(raw/clippings/, X). LLM 임의 생성 차단
├── _sources-llm/       ← LLM 질답 요약·조사 보고서(L). `sources` 추적용이며 독립 근거로 세지 않음
├── _wiki/              ← LLM이 컴파일하는 지식 레이어 (_schema, _index, moc-*, topic-*, digest-*)
├── _workspace/         ← 감사·평가 등 중간 작업 공간 (일반 지식 출처로 사용 금지)
├── _tools/             ← 결정적 검증 · 복습 · Git 동기화 · 보안 가드 · 부트스트랩 도구
├── .agents/            ← Antigravity 규칙 · 훅 설정 · 핵심 스킬 (wiki-query, wiki-lint, wiki-study, wiki-review)
└── .claude/            ← Claude Code 설정 · 스킬 링크
```

---

## 3분 빠른 시작

### 1. 저장소 복제 및 초기 설정

```bash
git clone <YOUR_TEMPLATE_REPO_URL> my-llm-wiki
cd my-llm-wiki
python3 -I -B _tools/setup.py
```

`setup.py`가 자동으로 수행하는 작업:
- 현재 볼트 절대 경로와 Python 인터프리터를 감지해 `.agents/hooks.json` 생성
- `.claude/settings.json` 및 `.claude/skills/*` 심볼릭 링크 구성 (Windows 권한 제한 시 디렉토리 복사 폴백)
- `_tools/hooks/pre_commit_guard.py`를 호출하는 `.git/hooks/pre-commit` 설치

### 2. 정상 동작 검증

```bash
# 결정적 단위 테스트 실행
python3 -I -B -m unittest discover -s _tools/tests -t _tools -v

# 전체 위키 무결성 점검
python3 -I -B _tools/wiki_lint.py --report

# 볼트 전체 보안·비밀값 가드 스캔
python3 -I -B _tools/hooks/pre_commit_guard.py --all
```

### 3. (선택) GitHub Private Repo 자동 동기화 연결

```bash
git remote add origin <YOUR_PRIVATE_REPO_URL>
git push -u origin main
```

원격이 연결되면 에이전트 훅이 자동으로 동작합니다:
- **`SessionStart`**: `git pull --rebase --autostash` 실행. 충돌 시 `git rebase --abort`로 즉시 중단해 로컬 작업을 덮어쓰지 않고 경고만 알립니다.
- **`Stop`**: `allowed_paths` 변경분을 `pre_commit_guard.py`로 검사한 뒤 자동 `commit` · `push` 합니다.
- **수동 동기화** (Obsidian에서 직접 편집한 경우):
  ```bash
  python3 -I -B _tools/git_sync.py sync
  ```

---

## 내장 품질 · 학습 · 보안 규칙

- **출처 신뢰성 등급 (`reliability`)**: 확인된 출처 중 가장 약한 등급(`A` 1차/공식 문서, `B` 신뢰 기관·전문 매체, `C` 복수 2차 교차 확인, `D` 단일 출처, `self`, `secret`)을 부여합니다. `verified` 180일 초과 시 재확인 알림이 뜨며, 미확인 주장은 `## Unverified Claims`에 격리해 재인용을 금지합니다.
- **저장 가치 게이트 (Capture Decision)**: `reliability: C` 이상 근거를 갖춘 재사용 지식만 위키 반영을 제안하며, 기존 토픽 등급을 떨어뜨리는 반영은 차단합니다.
- **간격 반복 내재화 (`study_stage`)**: 필요한 토픽만 선별해 `1 → 2 → 3 → mastered → archived` 단계로 1분 1문항 인출 복습을 진행합니다(동시 진행 WIP 권장 5개, 최대 7개).
- **쓰기 · 커밋 가드**: `pre-write` 훅이 `raw/`와 루트에 `written-by: llm` 없는 새 `.md` 생성을 차단하고 편집 전 백업을 `_tools/.backups/`에 보관합니다. `pre_commit_guard.py`는 API 키, 개인키, `reliability: secret`, `blocked_domains` 커밋을 차단합니다.
- **언어 정책 및 라이선스**: 에이전트 지침과 새 노트의 구조 표지(`## Summary`, `> Source:`, `(unverified)`, `Correction:`)는 영어로 씁니다. 본문과 답변은 사용자의 언어로 씁니다. 기존 노트의 한글 토픽 절 제목, 출처·미확인 표지, 정정 기록, 에이전트 세션 제목은 그대로 사용할 수 있습니다. MIT 라이선스(`LICENSE`)를 따릅니다.

---

## `_tools/wiki_config.json` 커스터마이징

Python 코드를 고치지 않고 폴더 구조, 몰입 시간, 차단 도메인, Git 동기화 옵션을 설정할 수 있습니다.

| 키 | 기본값 | 설명 |
|---|---|---|
| `vault_name` | `"my-llm-wiki"` | 훅 그룹 식별자에 쓰이는 볼트 이름 |
| `human_dirs` | `["raw"]` | 사람 원본 루트 폴더 목록 (기존 PARA 폴더를 쓰려면 `["1. Projects", ...]`로 변경 가능) |
| `clip_prefixes` | `["raw/clippings"]` | 외부 클리핑(`X` 출처)으로 분류할 경로 접두사 |
| `deny_tops` | `["raw"]` | `written-by: llm` 없이 새 `.md` 생성을 차단할 폴더 |
| `focus_hours` | `[]` | 복습·할 일 넛지를 숨길 몰입 시간대 (예: `[15, 19]`) |
| `blocked_domains` | `[]` | `pre_commit_guard.py`가 커밋을 차단할 사내·비공개 도메인 목록 |
| `git_sync` | `enabled: true` | `auto_pull_on_start`, `auto_push_on_stop`, `timeout_sec`, `allowed_paths` 제어 |

---

## Obsidian 연동 및 권장 설정

- Obsidian에서 이 폴더를 볼트로 열면 `_wiki/study.base`(내재화 복습 현황)와 `_wiki/reliability.base`(신뢰성 등급 현황)를 바로 쓸 수 있습니다.
- Git 자동 동기화와 충돌하지 않도록 **Obsidian Sync는 비활성화**(`.obsidian/core-plugins.json`에 `"sync": false` 기본 설정)하는 것을 권장합니다.

---

## OS 호환성 및 선택 도구

- **macOS · Linux · Windows**: `wiki_config.py`가 POSIX(`fcntl`)와 Windows(`msvcrt`) 파일 락을 자동 분기하며, `setup.py`는 심볼릭 링크 실패 시 복사로 폴백합니다.
- **선택 도구**: `rg`(ripgrep, 대용량 원본 고속 검색), `npx ctx7@latest`(최신 라이브러리·CLI 공식 문서 조회).
