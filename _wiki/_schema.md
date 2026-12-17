---
created: "2026-04-16"
updated: "2026-12-17"
type: schema
tags:
  - 영역/AI/agent
  - 영역/생산성
---
# LLM Wiki Schema

> 이 문서는 LLM(Antigravity/Claude Code)이 위키를 유지보수할 때 따라야 할 데이터·등급·불변조건의 유일 정본이다.
> 작업별 절차 정본은 `.agents/skills/*/SKILL.md`에 있으며, 규칙 변경은 반드시 사람이 한다.

---

## 0. Karpathy LLM Wiki 적용 원칙

llm-wiki의 `_wiki/`는 Karpathy의 LLM Wiki 개념을 적용하는 지식 축적 레이어다.

### 0-1. 세 계층

| 계층 | 이 vault에서의 의미 | 수정 원칙 |
|------|------------------|----------|
| 사람 원본 | `raw/` (`raw/clippings/` 제외)에 사람이 쓴 노트 | LLM은 새 파일을 만들지 않는다(사람 지시 받아쓰기·이동 제외) |
| 외부 원문 | `raw/clippings/`. 사람이 고른 외부 글 | 읽기 전용 |
| LLM 근거 | `_sources-llm/`. 질답 요약·조사·세션 요약 | LLM이 만든다. 추적용으로 `sources`에 연결하되 독립 근거로 세지 않는다 |
| Wiki | `_wiki/` 아래 MOC, Topic, Digest, Index, Session Log | LLM이 생성/수정/정리 |
| Schema | `_wiki/_schema.md`와 루트 `AGENTS.md` | 사람이 기준을 정하고 LLM이 따름 |

원본(Raw sources) 계층은 쓴 주체에 따라 위의 사람 원본·외부 원문·LLM 근거 세 갈래로 나눈다(2026-10-25). 근거로 세는 방식은 §6, PARA별 관계는 §7-1에 있다.

### 0-2. 기본 동작

- llm-wiki에서 지식 질문을 받으면 먼저 `_wiki/_index.md`와 관련 Topic을 조회한다.
- `_wiki`에 답이 부족하면 원본 자료까지 검색하되, 답변에는 출처를 분리해서 표시한다.
- 사용자가 명시적으로 반영을 요청하면 Ingest로 처리하고, 새 지식을 `_wiki`에 누적한다.
- 대화 중 가치 있는 비교, 분석, 연결이 생기면 사용자의 확인 후 Topic/Digest로 축적한다.
- LLM Wiki를 이용해 답변한 뒤에는 마지막 질답이 저장 대상인지 판단하고, 저장 가치가 있으면 사용자에게 저장 여부와 위치를 짧게 확인한다.
- 위키는 원문 저장소가 아니라 요약, 교차참조, 모순 표시, 종합 판단을 축적하는 컴파일 결과물이다.

### 0-3. 내 지식과 빌린 지식 (2026-10-25, 2026-12-05 단순화)

- **온전히 나의 지식**은 내 판단과 재현이 붙은 지식이다. ① **내 판단**: Topic의 `## 내 판단`에 동의·반대·적용 조건을 날짜와 함께 1줄 이상 적는다(Topic 직접 기록 허용, 사람 원본이 있으면 `> 출처:` 병기). ② **재현**: AI 없이 다시 설명하거나 적용해 본다(`wiki-study` Stage 3 통과).
- **빌린 지식**은 위 과정 없이 LLM 질답·웹 조사·클리핑으로 정리한 지식이다. 틀렸다는 뜻이 아니라 아직 내재화 전이라는 뜻이다.
- **메타데이터 2축 원칙 (2026-12-05)**: 신규 토픽의 핵심 상태는 **품질 = `reliability`(+`verified`·`unverified`)**와 **내재화 = 선택 `study_stage`(+`next_review`)** 2축으로 관리한다. 기존 `confidence`와 참고서 `origin`은 레거시 호환용 선택 필드로 두며, `origin: mine`은 내재화 완료(`## 내 판단` 기록)를 명시할 때만 선택 표기한다.

### 0-4. 지식 이원화: 참고서 트랙 vs 내재화 트랙 (rev.2, 2026-12-04)

모든 Topic이 학습·암기 대상은 아니다. 위키 토픽은 두 트랙으로 이원화해 관리한다.

- **참고서 트랙 (기본값)**: `study_stage`를 지정하지 않은 상태다. 필요할 때 찾아보는 지식 저장소로 두고 복습 넛지 대상에서 뺀다.
- **내재화 트랙 (Active Study)**: 실제로 소화·적용할 핵심 토픽만 선별해 넣는다. 다음 중 하나를 만족할 때 진입한다.
  1. 사용자가 명시적으로 내재화 트랙 등록을 요청한 경우
  2. `## 내 판단`을 작성하거나 반복 조회(`query_count >= 2`)로 등록 제안에 동의한 경우
- **동시 진행 상한(WIP Limit)**: 현재 학습 중인 토픽(`study_stage` `1`~`3`)은 **권장 5개(최대 7개)**를 넘기지 않는다.
- **3단계 졸업 및 장기 유지**: `Stage 1` (`D+1`: 핵심 원리 1~2줄) → `Stage 2` (`D+7`: 함정·트레이드오프 1가지) → `Stage 3` (`D+21`: 내 업무·상황 적용 판단). Stage 3 통과(또는 실전 적용 조기 졸업) 시 Topic `## 내 판단`에 사용자 답변을 날짜와 함께 직접 기록(일간노트 받아쓰기는 선택)한 뒤 `study_stage: mastered`, `next_review: +90d`로 승격하며 WIP 슬롯을 반환한다. `mastered` 통과 시 `+180d`로 연장하고, `"완전 숙지"` 선택 시 `archived`로 옮긴다. 보기는 `[[study.base]]`를 쓴다.

## 1. 위키 디렉토리 구조

```
_wiki/
├── _schema.md          ← 이 파일. 위키 운영 규칙
├── _index.md           ← 전체 위키 목차 (자동 갱신)
├── _session-log.md     ← Claude Code 세션 기록 (작업마다 1줄)
├── moc-*.md            ← Maps of Content (도메인별 지식 지도)
├── topic-*.md          ← 주제별 종합 페이지
└── digest-*.md         ← 기간별 요약 다이제스트
```

LLM 근거 폴더 `_sources-llm/`는 `_wiki/` 안이 아니라 vault 최상위에 둔다(§0-1).

## 2. 페이지 유형 정의

### 2-1. MOC (Map of Content)

| 항목 | 규칙 |
|------|------|
| 파일명 | `moc-{도메인}.md` (kebab-case, 한글 허용) |
| 역할 | 해당 도메인의 모든 Topic 페이지와 원본 소스를 연결하는 지도 |
| 구조 | 카테고리별로 `[[wikilink]]` 목록. 각 링크에 1줄 설명 |
| 갱신 시점 | 새 Topic 페이지가 생성되거나 원본 소스가 추가될 때 |
| 상한 | 200줄. 초과 시 하위 MOC로 분리 |

### 2-2. Topic

| 항목 | 규칙 |
|------|------|
| 파일명 | `topic-{주제}.md` (kebab-case, 한글 허용) |
| 역할 | 여러 원본 소스에서 추출한 지식을 하나의 주제로 종합 |
| 필수 섹션 | `## 핵심 요약`, `## 상세`, `## 출처`, `## 관련 토픽` |
| 선택 절 | `## 내 판단`: `## 핵심 요약` 다음에 둔다. 사람 문장 전용이며 날짜와 함께 Topic에 직접 기록할 수 있다(사람 원본이 있으면 `> 출처:` 병기). LLM 분석은 `## 상세`에 쓴다(§0-3) |
| 선택 절 | `## 미확인 주장`: `## 상세` 다음, `## 출처` 앞에 둔다. 출처로 확인하지 못한 주장을 한 줄에 하나씩 `- … (미확인)` 형식으로 모은다. `## 핵심 요약`·`## 상세`에는 `(미확인)` 주장을 두지 않는다(§6 `reliability`, 2026-10-29) |
| 출처 표기 | 모든 주장에 원본 소스 경로를 `> 출처: [[파일명]]` 또는 URL로 명시 |
| 갱신 시점 | Ingest 시 관련 내용이 추가/변경될 때 |
| 내재화 | 참고서(기본)는 `study_stage` 미지정. 내재화 트랙 토픽만 `study_stage`·`next_review`를 두고 `[[study.base]]`로 본다 |
| 상한 | **300줄**. 초과 시 하위 토픽으로 분리 |

### 2-3. Digest

| 항목 | 규칙 |
|------|------|
| 파일명 | `digest-YYYY-wWW.md` (주간) 또는 `digest-YYYY-MM.md` (월간) |
| 역할 | 해당 기간 동안의 학습/작업 요약 |
| 구조 | `## 이번 주 핵심`, `## 새로 추가된 소스`, `## 위키 변경 사항`, `## Claude Code 세션 요약` |
| 생성 시점 | 월간 정리 시(§3-4) 또는 수동 요청 시 |
| 기간 표시 | 여러 달을 한 Digest로 묶으면 frontmatter `covers: ["YYYY-MM", …]`에 덮는 달을 모두 적는다. lint는 파일명과 `covers`로 Digest 누락(`digest_gap`)을 판정한다 |
| 상한 | 200줄 |

### 2-4. Session Log

| 항목 | 규칙 |
|------|------|
| 파일명 | `_session-log.md` (단일 파일) |
| 역할 | Claude Code 세션 작업 내역의 누적 기록 |
| 구조 | 날짜별 역순 (최신이 위). 각 엔트리: 시각, 작업 디렉토리, 요약 |
| 컴팩션 | 30일 이상 된 엔트리는 월별 Digest로 이동 후 삭제 |

---

## 3. Operation 규칙

### 3-1. Ingest (소스 → 위키 통합)

**트리거:** 사용자가 명시적으로 요청 ("이 노트를 위키에 반영해줘", "ingest") 또는 Capture Decision 선택 `1`/`2`.

**절차 정본:** 상세 체크리스트는 `.agents/skills/wiki-lint/SKILL.md` **절차 B**를 따른다.
- 핵심 요약: ① 대화 지식은 `_sources-llm/`에 근거 노트 선행 저장(독립 근거 `H`/`X`로 세지 않음), ② `reliability`·`verified`·`unverified`(§6) 및 선택 `study_stage` 설정, ③ 4 필수 섹션 + 300줄 상한, ④ `moc-*`·`_index.md`·역링크·`_session-log.md` 동기화 및 `wiki_lint.py --changed` 확인.

**금지 사항:**
- 사람 원본과 외부 원문을 수정하지 않는다. 표시 구역·받아쓰기·승인된 이동은 예외다. LLM 산출물은 `_sources-llm/`에만 만든다.
- 원문을 그대로 복사하지 않는다 (요약 + 교차참조가 위키의 가치).
- 기존 내용과 모순될 때 기존 내용을 삭제하지 않는다 → 양쪽 출처를 병기한다.
- 사실 검증으로 기존 주장을 정정할 때 확인 없이 반영하지 않는다. 정정안을 먼저 보여준다(2026-09-22 결정).
- 이동하는 값(카운트·SHA·날짜·라인 수·HEAD)을 본문에 직접 기록하지 않는다. 단, 과거 시점의 역사적 서술("2026-04-28에 생성됨")은 예외.

### 3-2. Query (위키 검색)

**트리거:** 사용자 질문 ("위키에서 ~에 대해 찾아줘", "~에 대해 알려줘")

**쿼리 라우팅:** 질문 타입에 따라 시작점이 다르다.

| 질문 타입 | 예시 | 시작점 |
|-----------|------|--------|
| topical / synthetic | "X와 Y 비교", "X에 대해 아는가" | `_wiki` 우선 조회 |
| entity lookup | "특정 파일·날짜·사람·회의록 찾기" | raw sources 우선 검색 (`rg`) |

위키 우선은 topical 질문에만 해당한다. entity lookup은 위키보다 원본에서 직접 `rg`로 찾는 것이 빠르다. 상세 절차는 `.agents/skills/wiki-query/SKILL.md`를 따른다.

### 3-3. Capture Decision (질답 → 위키 저장 판단)

**트리거:** LLM Wiki를 조회해 답변했거나, 대화 중 새 정의·비교·판단 기준·체크리스트가 생긴 경우

**원칙:** 대화 전체를 저장하지 않는다. 마지막 질답에서 나온 **재사용 가능한 지식**만 증류해 저장한다.

**저장 대상 기준:**
- 반복해서 물어볼 가능성이 높은 개념 정의
- 기존 Topic의 빈틈을 메우는 설명
- 판단 기준, 체크리스트, 비교표, 운영 원칙으로 재사용 가능한 내용
- 이 vault에서 앞으로 사용할 용어 기준이나 의사결정 기준

**저장 제외 기준:**
- 일회성 질문, 단순 번역, 짧은 사실 확인, 임시 작업 지시, 기존 Topic과 중복되는 답변
- **단일 2차/개인 출처(`reliability: D` 대상)**: 공식 문서·표준·논문(`A`), 신뢰 기관·전문 매체(`B`), 복수 2차 출처 교차 확인(`C`)이 아닌 개인 블로그·SNS(X 등)·에세이 단일 출처이거나 검증 가능한 사실 명제보다 개인 의견·직관 비중이 높은 자료
- **기존 Topic 등급 하락 유발**: 기존 Topic(`reliability: A~C`)에 편입할 경우 최저 출처 등급 규칙(§6 `reliability`) 때문에 기존 Topic의 `reliability` 등급을 떨어뜨리는 경우

**저장 위치와 우선순위:**
- 질답 요약은 `_sources-llm/`에 만든다. 이 노트는 추적용이며 독립 근거(`H`/`X`)로 세지 않는다(§6).
- 기존 Topic에 흡수하는 것을 우선한다(8:2 흡수 우선 법칙, `topic-mobile-llm-wiki` §5).

**신뢰도 사전 검사 및 사용자 확인 형식 (2026-12-05 경량화):**
위키 반영을 제안하기 전에 §6 기준으로 **예상 `reliability`(A~D)와 기존 Topic 등급 하락 여부**를 먼저 판정한다(`## 내 판단`에 추가되는 사용자 판단은 사실 출처가 아니므로 감점 제외).
- 예상 `reliability`가 `D`이거나 기존 Topic의 `reliability`를 떨어뜨리면 위키 반영을 제안하지 않는다.
- 기준을 통과할 때만 답변 끝에 간결하게 `1/2/3` 선택지를 제시한다(내재화 트랙 제안은 반복 조회 또는 사용자가 원할 때만 붙인다).

```markdown
---
위키 반영 후보 (예상 reliability: B):
1. 기존 [[topic-...]] 보강 — (추가 요지 1줄 / 현재 reliability: B 유지)
2. 새 [[topic-...]] 생성 — (등록할 [[moc-...]] 및 요지 1줄)
3. 저장하지 않음
```

사용자가 `1`/`2`를 선택하면 `.agents/skills/wiki-lint/SKILL.md` 절차 B로 반영한다. 사용자가 판단 한 줄을 함께 주면 Topic의 `## 내 판단`에 날짜와 함께 직접 기록한다(원할 경우 일간노트 `6. 일간노트/YYYY-MM/YYYY-MM-DD.md` 병기). 내재화 트랙 등록을 선택할 때만 `study_tracker.py enqueue <topic>`을 실행한다.

### 3-4. Lint (위키 건강 점검)

**점검 주기 (Cadence):**
- **평상시 비침습 복습 넛지 & 1분 인출**: 세션 시작 hook `--quick`이 기한 도래 복습이 있을 때 `[복습 대기]` 1줄을 알린다(15~19시 몰입 시간은 `--no-nudge`로 생략). `"복습"` 요청 시 `wiki-study` 스킬로 1분 1문항 인출 복습을 진행한다.
- **월 1회 정리 (`wiki-review`)**: 월말 또는 `"월간 정리"` 요청 시 ① 누락 Digest 생성 및 30일 초과 세션 로그 컴팩션(절차 D), ② `root_leak`·미소화 `_sources-llm/` 정리(1/2/3), ③ `study_tracker.py status` WIP 슬롯 점검을 실행한다.
- **분기 정기 점검 (분기 말)**: 90일 이상 노후 토픽(`stale`) 재검토.
- **수동 트리거:** `"위키 점검해줘"`, `"lint"`, `"정리 상태 확인"`.
- **실행 도구:** `python3 -I -B _tools/wiki_lint.py --report` (상세 절차 및 코드 표는 `.agents/skills/wiki-lint/SKILL.md` 절차 C). hook은 요약만 주입하고 진행을 막지 않는다(단일 차단 예외: `pre-write`가 루트·`raw/`에 `written-by: llm` 없는 새 `.md` 생성을 거부).

**핵심 점검 항목:**

| 점검 | 기준 | 조치 |
|------|------|------|
| **고아·미등록** (`orphan`, `index_missing`) | MOC 또는 `_index.md` 미등록 | 즉시 등록 |
| **구조 무결성** (`broken_link`, `over_limit`, `missing_section`, `frontmatter`, `empty_sources`, `no_digest`) | 깨진 링크, 상한 초과(Topic 300줄·MOC 200줄·Digest 200줄·Session Log 500줄), 4대 섹션 누락, `sources` 비어 있음 | 즉시 수정 |
| **파편화·노후·근거** (`micro`, `stale`, `no_callout`, `fm_field`) | 100줄 미만 스텁화, 90일 미갱신 재검토, `> 출처:` 누락, 필수 메타(`created`·`updated`·`tags`·`type`) 누락 | 통합·보강·재검토 |
| **신뢰성 감사** (`no_reliability`, `reliability_over_wiki`, `unverified_inline`, `unverified_count`, `reliability_stale`) | `reliability` 누락/역전, `## 미확인 주장` 불일치(`WARNING`), 180일 초과(`INFO`) | 출처 대조·정정 |
| **내재화 메타** (`study_meta`, `study_wip_over`) | `study_stage`·`next_review` 불일치, 동시 `learning` 7개 초과 | `study_tracker.py` 또는 frontmatter 보정 |
| **세션 로그·Digest** (`log_compaction`, `digest_gap`) | 30일 초과 로그, Digest 공백 달 | 월간 정리(절차 D) |
| **작업공간 링크·루트 누수** (`workspace_link`, `root_leak`) | `_workspace/` 전용 링크(`self` 및 예외 제외), 루트 미허용 `.md` | 평문 경로 전환·이동 |
| **참고 정보** (`one_way`, `ambiguous`, `near_limit`, `contested`, `superseded`, `updated_date`) | 단방향 링크, 동명 노트, 280줄 근접, 상충 병기, 스텁 | 정기 점검 시 일괄 정리 |

**Lint 결과 출력 형식:**
```markdown
## Wiki Lint Report — YYYY-MM-DD

### CRITICAL (즉시 조치 필요)
- 없음

### WARNING (조치 권장)
- 없음

### INFO (참고)
- ...

### 통계
- 총 위키 페이지 · Topic 본문 길이 · 마지막 갱신 · 최신 Digest
- 단방향 토픽 링크 · reliability 분포
- `_sources-llm/` 소화율 · M4(30일 H/X) · M5(30일 정정)
- 내재화 현황: WIP n/5(최대 7) · mastered N · 내 판단 절 n/N
- [복습 대기] … / [할 일] … (해당 시)
```

---

## 4. 컴팩션 규칙

위키 페이지가 비대해지면 가치가 떨어진다. 다음 규칙으로 관리한다:

### 4-1. 줄 수 상한

| 페이지 유형 | 상한 | 초과 시 |
|-----------|------|--------|
| Topic | 300줄 | 하위 토픽으로 분리 |
| MOC | 200줄 | 하위 MOC로 분리 |
| Digest | 200줄 | 이전 기간 Digest를 아카이브 |
| Session Log | 500줄 | 오래된 엔트리를 Digest로 이동 |

줄 수는 frontmatter를 제외한 **본문 기준**으로 센다(2026-09-22, frontmatter v2로 메타 필드가 늘어나면서 명시). `_tools/wiki_lint.py`가 같은 기준으로 검사한다.

### 4-2. 컴팩션 절차

1. 상한 초과 페이지를 식별한다
2. 내용을 의미 단위로 분석한다
3. 분리 가능한 하위 주제를 식별한다
4. 하위 토픽 페이지를 생성한다
5. 원본 페이지에서는 하위 토픽으로의 링크와 1줄 요약만 남긴다
6. MOC와 `_index.md`를 갱신한다

### 4-3. 삭제 금지 원칙

- 위키 페이지의 내용을 **삭제하지 않는다**
- 컴팩션은 삭제가 아니라 **압축 + 분리**이다
- 원본 소스 경로(출처)는 절대 제거하지 않는다
- vault는 git으로 추적하지 않는다. Obsidian Sync와 충돌해 동기화 문제를 일으킬 수 있다(2026-09-22 결정). LLM은 편집 전 스크래치패드 백업으로 되돌림 수단을 확보하고, 사람은 Obsidian 파일 복구 기능을 쓴다. Claude 도구 편집은 `pre-write` hook이 `_tools/.backups/`에 자동 백업한다(세션당 파일별 1회, 7일 보관)

---

## 5. 교차참조 규칙

### 5-1. Wikilink 사용

- 위키 페이지 간 참조: `[[topic-주제명]]`
- 원본 소스 참조: `[[원본 파일명]]` (전체 경로 불필요, Obsidian이 해석)
- 외부 링크: `[설명](URL)` (마크다운 표준)

### 5-2. 관련 토픽 섹션

모든 Topic 페이지 하단에 `## 관련 토픽` 섹션을 둔다:

```markdown
## 관련 토픽
- [[topic-관련주제1]] — 1줄 관계 설명
- [[topic-관련주제2]] — 1줄 관계 설명
```

### 5-3. 양방향 링크 유지

A → B 링크를 추가하면, B → A 링크도 확인하고 없으면 추가한다.

---

## 6. 메타데이터 규칙 (2026-12-05 2축 단순화)

모든 위키 페이지의 YAML frontmatter:

```yaml
---
created: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
type: topic                    # topic | moc | digest | index | schema | log | map | monitor
tags:
  - {6패싯 주제 태그}
sources:
  - "[[원본 소스 1]]"
  - "https://…"
verified: "YYYY-MM-DD"         # 선택. 마지막으로 출처 대조를 수행한 날. updated(편집일)와 구분
reliability: A                 # 신뢰성 감사 후 topic 필수. A | B | C | D | self | secret
unverified: 0                  # reliability와 함께. `## 미확인 주장` 항목 수
study_stage: 1                 # 선택. 내재화 트랙: 1 | 2 | 3 | mastered | archived (미지정 시 참고서)
next_review: "YYYY-MM-DD"      # 선택. study_stage 1~3 및 mastered일 때 다음 복습일
covers: ["YYYY-MM"]            # Digest 선택
contested: true                # 선택. 상충 주장 병기 시
superseded-by: "[[topic-…]]"   # 선택. 대체된 스텁 토픽
# 레거시 호환(신규 토픽 필수 아님, 기존 152건 점진 유지):
# confidence: high | medium | low
# origin: borrowed | mixed | mine
---
```

- `created` / `updated`: 최초 생성일 / 마지막 편집일. `updated`는 Ingest·Lint·`study_tracker` 전이 시 갱신한다.
- `type`: 페이지 유형. `위키/*` 태그 대신 이 필드로 식별한다.
- **출처 분류(H/X/L/W/D — `M4` 및 신뢰성 검증 기준)**:
  - **H 사람 원본**: `raw/` (`raw/clippings/` 제외)의 노트(`written-by: llm` 제외)
  - **X 외부 원문**: URL, `raw/clippings/` 노트
  - **L LLM 근거**: `_sources-llm/`·`_workspace/` 노트, `written-by: llm` 노트, 대화 서술 출처 — 추적용이며 **독립 근거로 세지 않는다**
  - **W 위키 파생**: `_wiki/` 페이지
  - **D 서술형**: 링크 없는 로컬·맥락 서술
- `sources`: 이 페이지에 기여한 원본. **비우지 않는다.** 질답은 `_sources-llm/` 노트로 연결한다.
- `confidence` · `origin` **(레거시/선택)**: 기존 토픽 152건에 남아 있는 값은 하위 호환을 위해 일괄 삭제하지 않고 점진 정리한다. `origin: mine`을 표기할 때는 `## 내 판단` 절이 비어 있지 않아야 한다(`origin_mismatch`).
- `covers`: Digest 선택. 한 Digest가 여러 달을 덮을 때 `["YYYY-MM", …]`로 모두 적는다.
- `contested` / `superseded-by`: §3-1 "모순 시 양쪽 병기"와 §4-3 "삭제 금지"를 검색 가능한 필드로 만든 것이다.
- `verified`: 출처 대조를 실제로 수행한 날만 적는다.
- `reliability`: 내용 신뢰성 등급. 본문 사실 문장을 출처 원문과 대조해 매긴다(2026-10-29 결정, 이력은 `_workspace/reliability-audit/_decisions.md`).
  - 출처 등급: A 1차 출처(공식 문서·표준·법령·심사 논문), B 신뢰 기관·전문 매체, C 2차 출처 여러 곳의 교차 확인, D 단일 출처.
  - 토픽 등급은 확인된 문장이 기대는 출처 중 가장 약한 등급이다(`## 내 판단`에 추가되는 사용자 판단은 사실 출처가 아니므로 감점 대상에서 제외한다). 출처와 어긋난 문장이 남아 있으면 D다. 개인 자기모델 토픽은 `self`이며 외부 대조를 하지 않는다. 회사가 주제인 토픽은 `secret`이며 감사·외부 전송 대상에서 빠지고, 다른 Topic이 근거로 쓸 때는 D로 친다. 보도에 의존하는 주제는 C가 상한이다.
  - 확인하지 못한 주장은 `## 미확인 주장` 절에만 두고 그 항목 수를 `unverified`에 적는다. 미확인 주장과 출처와 어긋난 문장이 합쳐 사실 문장의 20% 이상이거나 `## 핵심 요약`에 어긋난 문장이 있으면 1차 출처 기준으로 토픽을 다시 쓴다. 다시 써도 20%를 넘으면 원래 확인할 수 없는 주장을 지운다.
  - 재인용 금지: `## 미확인 주장`의 내용은 다른 Topic·질답 요약의 근거로 쓰지 않는다. 위키 페이지(W)를 근거로 둔 Topic은 그 페이지의 `reliability`보다 높게 매기지 않는다.
  - 정정 이력은 감사 보고서(`_workspace/reliability-audit/topic-*.md`)에 두고, 등급 보기는 `[[reliability.base]]`가 보여준다. 재감사 절차는 `.agents/skills/reliability-recheck/SKILL.md`가 정본이다.
  - lint: `reliability` 없음(`no_reliability`), 근거 위키 페이지보다 높은 등급(`reliability_over_wiki`), `## 미확인 주장` 불일치(`unverified_inline`, `unverified_count`)는 `WARNING`으로, `verified` 없음·180일 초과(`reliability_stale`)는 `INFO`로 알린다.
- `study_stage` / `next_review`: 내재화 트랙 토픽(§0-4)에만 두는 선택 필드다(참고서 기본값은 미지정).
  - `study_stage`: `1` | `2` | `3` | `mastered` | `archived`. `next_review`: `study_stage` `1`~`3` 및 `mastered`일 때 `"YYYY-MM-DD"`, `archived`면 제거.
  - 진행 경로: `1` (`D+1`: 핵심 원리) → `2` (`D+7`: 함정·트레이드오프) → `3` (`D+21`: 내 업무 적용 판단) → `## 내 판단` 직접 기록(일간노트 `재현: [[topic]]` 선택) 후 `mastered` (`+90d`, 재통과 시 `+180d`, `"완전 숙지"` 시 `archived`). 미흡 시 `1` (`+1d`)로 재예약.
  - 동시 `learning`(`1`~`3`) 상한은 WIP 5개(최대 7개)다. 상태 보기는 `[[study.base]]`, 상태 전이는 `_tools/study_tracker.py`와 `wiki-study` 스킬을 쓴다.
  - lint: `study_meta`, `study_wip_over`를 `WARNING`으로 알린다.
- `written-by: llm`: 원본 노트에 LLM 작성물을 예외적으로 둘 때 붙인다. `pre-write` 훅이 루트·`raw/`에 이 표시 없이 새 `.md`를 만드는 것을 거부한다.

---

## 7. 기존 체계와의 통합

### 7-1. 3계층 구조 (`raw/` + `_sources-llm/` + `_wiki/`)

| 계층 | 위키와의 관계 |
|------|------------|
| `raw/` | 사람이 모은 원본 노트 및 클리핑(`raw/clippings/`). 내부 하위 폴더 구조는 자유 |
| `_sources-llm/` | LLM 근거. `sources`에 연결하되 독립 근거(`H`/`X`)로 세지 않는다 |
| `_wiki/` | LLM이 컴파일하는 지식 레이어 (`MOC`, `Topic`, `Digest`, `Index`, `Session Log`) |

### 7-2. 태그 체계

페이지 유형 식별은 2026-09-22부터 frontmatter `type`(§6)이 맡는다. `위키`·`위키/MOC`·`위키/Topic`·`위키/Digest` 태그는 Obsidian 필터용 선택 태그이며 lint 대상이 아니다. 이미 붙어 있는 태그는 유지하고, 주제 태그는 `topic-tag-system`의 6패싯을 따른다.

### 7-3. CODE 시스템

- **Collect** → LLM 대화·조사 근거는 `_sources-llm/`에, 사람 메모는 `5. Quicks/`·일간노트에, 외부 글은 `Clippings/`에 모은다
- **Organize** → PARA 그대로. 월간 정리에서 사람이 옮길 곳을 정한다
- **Distill** → 신뢰도 게이트(`reliability: C` 이상)를 통과한 지식을 `_wiki/`에 컴파일하고, 사용자 판단은 Topic `## 내 판단`에 직접 기록한다
- **Express** → `wiki-study` 인출 복습과 실전 적용이 소화의 흔적이다(§0-3·§0-4)

---

## 8. 파일럿 이력 (2026-04 초기 계획)

> 초기 계획 기록으로 보존한다. 현재 페이지 목록은 [[_index]], 점검 결과는 최신 Digest(`digest-2026-09`)를 본다. 계획한 Topic 중 `topic-ai-학습.md`는 만들지 않았고, 해당 소스(딥러닝 로드맵 등)는 `topic-llm-trends`에 흡수되었다.

초기 적용 대상: **AI/LLM 도메인** (24+ 소스 파일)

### 생성할 위키 페이지 (초기)

**MOC:**
- `moc-ai-llm.md` — AI/LLM 전체 지식 지도

**Topic (예상 5~7개):**
- `topic-claude-code.md` — Claude Code 운용 지식
- `topic-prompt-engineering.md` — 프롬프트 설계 기법
- `topic-rag-context.md` — RAG + Context Engineering
- `topic-ai-agent.md` — AI 에이전트 아키텍처
- `topic-llm-trends.md` — LLM 산업 동향
- `topic-ai-학습.md` — AI 학습 로드맵

### 성공 기준

2026-04 파일럿 기준. 측정 기록 없음. 현행 지표는 §9.

| 기준 | 측정 방법 |
|------|----------|
| 위키에서 답을 찾을 수 있는가 | Query 테스트 5회 중 4회 이상 유용한 답변 |
| 교차참조가 새 발견을 주는가 | "이런 연결은 몰랐다" 경험 1회 이상 |
| 유지보수 부담이 낮은가 | Ingest에 5분 이상 걸리지 않음 |
| 사람 원본을 보호하는가 | 사람 폴더의 LLM 신규 파일 0(당시 금요일 팩 `raw_write`), 사람 노트 안 LLM 글은 표시 구역에만 |

---

## 9. 운영 리듬과 지표 (rev.2, 2026-12-04 · 2026-12-05 단순화)

금요일 15분 주간 리뷰는 폐지한다. 일상에서는 필요할 때 1분 인출 복습만 능동으로 돌리고, 정기 정리는 월 1회만 수행한다. 나머지는 LLM과 결정적 도구(`wiki_lint.py`·`study_tracker.py`·hook)가 맡는다.

### 9-1. 리듬

| 언제 | 누가 | 무엇을 |
|---|---|---|
| 평상시 (세션 시작, 15~19시 제외) | hook (`--quick`) | 기한 도래 복습이 있으면 `[복습 대기]` 1줄로 비침습 넛지. 몰입 시간(15~19시)은 `--no-nudge`로 `[할 일]`·`[복습 대기]` 모두 생략 |
| 능동 1분 복습 (`"복습"` / `"오늘 복습"`) | 사람이 답하고 LLM이 기록 | `wiki-study` 스킬로 기한 도래 최우선 1건(`learning` Stage 1~3 우선, 비었을 때 `mastered`)을 1분 1문항 출제. Stage 3 통과 시 Topic `## 내 판단`에 사용자 답변을 날짜와 함께 직접 기록(일간노트 받아쓰기 선택)하고 `mastered`로 승격(WIP 슬롯 반환). 동시 `learning` 상한은 WIP 5개(최대 7개) |
| 월 1회 정리 (`"월간 정리"` / `"월간 리뷰"`) | 사람이 결정, LLM이 실행 | `wiki-review` 스킬로 ① 누락 Digest(`digest-YYYY-MM.md`) 생성 및 30일 초과 세션 로그 컴팩션, ② `root_leak`·미소화 `_sources-llm/`·`wiki_lint.py --metrics` 점검, ③ 현재 `learning` WIP 슬롯 점검(`유지` / `drop` / `즉시 복습`) |

### 9-2. 지표 (`python3 -I -B _tools/wiki_lint.py --metrics`)

2026-12-05 구조 개편에서 0%로 사문화된 M1~M3와 미구현 M6을 폐지하고, 실제 AI-First 참고서·선별 내재화 흐름을 측정하는 4개 결정적 지표만 유지한다.

| 지표 | 식 | 주기 |
|---|---|---|
| **M4 근거 독립성** | 30일 갱신 활성 Topic 중 H/X 직접 근거 보유 비율 및 30일 `reliability` 분포 | 월(Digest) · `--metrics` |
| **M5 정정 신호** | 30일 `정정:` 로그 ÷ 30일 갱신 활성 Topic (건강 신호, 0도 급증도 아닌 띠) | 월(Digest) · `--metrics` |
| **`_sources-llm/` 위키 소화율** | `_sources-llm/` 전체·30일 노트 중 `_wiki/` 참조 비율 | 월(Digest) · `--metrics` |
| **내재화 트랙 현황** | `study_stage` WIP(`n/5`, 최대 7) · `mastered` · `archived` · 기한 도래(`due`) 건수 | 수시(`status`) · 월(Digest) |

- 모든 지표는 `python3 -I -B _tools/wiki_lint.py --metrics`가 결정적으로 계산하며, 월간 Digest는 이 표를 싣는다.
- 토픽 수 같은 개수는 성과 지표로 쓰지 않는다. 비율과 추세만 본다.
- 내재화 트랙 진행률과 대기 목록은 `[[study.base]]`에서 확인한다.
