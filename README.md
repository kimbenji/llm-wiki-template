# LLM Wiki Starter Kit

Antigravity와 Claude Code가 함께 유지보수하는 **Karpathy LLM Wiki 패턴** 기반 개인 지식 베이스 템플릿입니다.  
외부 패키지나 LLM API 의존성 없이 **Python 3.9+ 표준 라이브러리**만으로 결정적 무결성 검증(`wiki_lint.py`), 훅 보호(`wiki_hook.py`), 인출 복습(`study_tracker.py`), Git 자동 동기화(`git_sync.py`)를 제공합니다.

---

## 핵심 구조 (3계층 분리)

```text
my-llm-wiki/
├── raw/                ← 사람이 쓴 원본 노트(H) & 외부 클리핑(raw/clippings/, X). LLM 임의 생성 차단
├── _sources-llm/       ← LLM 질답 요약·조사 보고서(L). sources 추적용
├── _wiki/              ← LLM이 컴파일하는 지식 레이어 (_schema, _index, moc-*, topic-*, digest-*)
├── _workspace/         ← 감사·평가 등 중간 작업 공간
├── _tools/             ← 결정적 검증 · 복습 · Git 동기화 · 부트스트랩 도구
├── .agents/            ← Antigravity 규칙 · 훅 · 스킬 (wiki-query, wiki-lint, wiki-study, wiki-review)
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
- `.claude/settings.json` 및 `.claude/skills/*` 심볼릭 링크(Windows 제한 시 복사 폴백) 구성
- `.git/hooks/pre-commit` 보안 가드 설치

### 2. 정상 동작 검증

```bash
# 단위 테스트 실행 (40건)
python3 -I -B -m unittest discover -s _tools/tests -t _tools -v

# 위키 무결성 점검
python3 -I -B _tools/wiki_lint.py --report

# 보안 가드 전수 스캔
python3 -I -B _tools/hooks/pre_commit_guard.py --all
```

### 3. (선택) GitHub Private Repo 자동 동기화 연결

```bash
git remote add origin <YOUR_PRIVATE_REPO_URL>
git push -u origin main
```

원격이 연결되면 에이전트 훅이 자동으로 동작합니다:
- `SessionStart`: `git pull --rebase --autostash` (충돌 시 `rebase --abort` 후 덮어쓰기 없이 경고)
- `Stop`: 허용 경로 변경 시 `pre_commit_guard.py` 검사 후 자동 `commit` · `push`
- Obsidian 등에서 직접 편집한 경우 수동 동기화:
  ```bash
  python3 -I -B _tools/git_sync.py sync
  ```

---

## `_tools/wiki_config.json` 커스터마이징

폴더 구조, 집중 시간, 보안 차단 도메인, Git 동기화 옵션을 코드 수정 없이 설정할 수 있습니다.

| 키 | 기본값 | 설명 |
|---|---|---|
| `vault_name` | `"my-llm-wiki"` | 볼트 이름 (훅 그룹 식별자에 사용) |
| `human_dirs` | `["raw"]` | 사람 원본 루트 폴더 목록 (기존 PARA 폴더를 쓰려면 `["1. Projects", ...]`로 변경 가능) |
| `clip_prefixes` | `["raw/clippings"]` | 외부 원문(`X` 출처)으로 분류할 경로 접두사 |
| `deny_tops` | `["raw"]` | `written-by: llm` 없이 새 `.md` 생성을 차단할 폴더 |
| `focus_hours` | `[]` | 복습 넛지를 숨길 집중 시간대 (예: `[15, 19]`) |
| `blocked_domains` | `[]` | `pre_commit_guard.py`가 커밋을 차단할 사내·비공개 도메인 목록 |
| `git_sync` | `enabled: true` | `auto_pull_on_start`, `auto_push_on_stop`, `allowed_paths` 등 제어 |

---

## Obsidian 연동 및 권장 설정

- 이 볼트를 Obsidian에서 열면 `_wiki/study.base`(내재화 복습 현황)와 `_wiki/reliability.base`(신뢰성 등급 현황)를 바로 사용할 수 있습니다.
- Git 기반 동기화와 충돌하지 않도록 **Obsidian Sync는 비활성화**(`.obsidian/core-plugins.json`에 `"sync": false` 기본 설정됨)하는 것을 권장합니다.

---

## OS 호환성 및 선택 도구

- **macOS · Linux · Windows** 모두 지원합니다(`wiki_config.py`가 POSIX `fcntl`과 Windows `msvcrt` 파일 락을 자동 분기합니다).
- **선택 도구**: `rg`(ripgrep, 대용량 원본 고속 검색), `npx ctx7@latest`(최신 라이브러리 공식 문서 조회).
