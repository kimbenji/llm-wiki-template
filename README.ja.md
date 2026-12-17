**Languages**: [English](README.md) | [한국어](README.ko.md) | [Español](README.es.md) | [中文](README.zh.md) | [日本語](README.ja.md)

# LLM Wiki Starter Kit

**Karpathy の LLM Wiki パターン**をベースに、**Antigravity** と **Claude Code** の双方で共同運用できる個人ナレッジベース用テンプレートです。  
決定論的リント（`wiki_lint.py`）、フック保護（`wiki_hook.py`）、間隔反復トラッカー（`study_tracker.py`）、Git 自動同期（`git_sync.py`）はすべて **Python 3.9+ 標準ライブラリのみ**で動作し、外部パッケージやツール内での LLM API 呼び出しを必要としません。

---

## 3層ディレクトリ構成

```text
my-llm-wiki/
├── raw/                ← 人間が書いたノート (H) と外部クリッピング (raw/clippings/, X)。LLM の無許可新規作成を禁止
├── _sources-llm/       ← LLM が生成した Q&A 要約・調査ノート (L)。`sources` 追跡用（独立した H/X 根拠には数えない）
├── _wiki/              ← LLM がコンパイル・保守する知識レイヤー (_schema, _index, moc-*, topic-*, digest-*)
├── _workspace/         ← 監査・作業用一時領域（一般知識の出典には使用しない）
├── _tools/             ← 決定論的リント・学習トラッカー・Git 同期・セキュリティガード・初期化ツール
├── .agents/            ← Antigravity 用ルール・フック設定・主要スキル (wiki-query, wiki-lint, wiki-study, wiki-review)
└── .claude/            ← Claude Code 用設定・スキルリンク
```

---

## 3分クイックスタート

### 1. クローンと初期セットアップ

```bash
git clone <YOUR_TEMPLATE_REPO_URL> my-llm-wiki
cd my-llm-wiki
python3 -I -B _tools/setup.py
```

`setup.py` が自動で行う処理：
- 現在の Vault 絶対パスと Python 実行パスを検出し、`.agents/hooks.json` を生成
- `.claude/settings.json` および `.claude/skills/*` リンクを構成（Windows でシンボリックリンクが制限される場合はディレクトリコピーへ自動フォールバック）
- `_tools/hooks/pre_commit_guard.py` を呼び出す `.git/hooks/pre-commit` を設置

### 2. 動作確認

```bash
# 決定論的ユニットテストを実行
python3 -I -B -m unittest discover -s _tools/tests -t _tools -v

# Wiki 全体の整合性チェック
python3 -I -B _tools/wiki_lint.py --report

# セキュリティ・機密情報ガードの全件スキャン
python3 -I -B _tools/hooks/pre_commit_guard.py --all
```

### 3. （任意）GitHub Private Repo との自動同期設定

```bash
git remote add origin <YOUR_PRIVATE_REPO_URL>
git push -u origin main
```

リモート設定後はエージェントフックが自動で同期を行います：
- **`SessionStart`**: `git pull --rebase --autostash` を実行します。競合時は即座に `git rebase --abort` を行い、ローカル作業を上書きせず警告のみ表示します。
- **`Stop`**: `allowed_paths` 内の変更を `pre_commit_guard.py` で検証したうえで自動 `commit`・`push` します。
- **手動同期**（Obsidian で直接編集した場合など）：
  ```bash
  python3 -I -B _tools/git_sync.py sync
  ```

---

## 組み込みの品質・学習・セキュリティルール

- **出典信頼性グレード（`reliability`）**: 確認済み出典のうち最も低いグレード（`A` 一次・公式ドキュメント、`B` 信頼できる機関・専門メディア、`C` 複数二次情報の交差確認、`D` 単一出典、および `self`・`secret`）を付与します。`verified` から180日超過で再確認を促し、未確認の主張は `## Unverified Claims` に隔離して再引用を禁止します。
- **保存判定ゲート（Capture Decision）**: `reliability: C` 以上の再利用可能な知識のみ Wiki への反映を提案し、既存トピックのグレードを下げる追記はブロックします。
- **間隔反復による定着（`study_stage`）**: 選択式の学習トラック（`1` → `2` → `3` → `mastered` → `archived`）で WIP 上限（推奨5件、最大7件）を保ちつつ、1分1問の想起練習を行います。
- **書き込み・コミット保護**: `pre-write` は `raw/` とルート直下での `written-by: llm` なしの新規 `.md` 作成を拒否し、編集前バックアップを `_tools/.backups/` に保存します。`pre_commit_guard.py` は API キー、秘密鍵、`reliability: secret`、`blocked_domains` のコミットを遮断します。
- **言語ポリシーとライセンス**: エージェントへの指示書は英語です。新しいノートの構造マーカー（`## Summary`、`> Source:`、`(unverified)`、`Correction:`）は英語で書きます。本文と応答はユーザーの言語で書きます。既存ノートにある韓国語のトピック見出し、出典・未確認マーカー、訂正記録、エージェントセッション見出しはそのまま使えます。MIT ライセンス（`LICENSE`）で提供されます。

---

## `_tools/wiki_config.json` のカスタマイズ

Python コードを変更せずにフォルダ構成、集中時間帯、ブロック対象ドメイン、Git 同期設定を変更できます：

| キー | デフォルト | 説明 |
|---|---|---|
| `vault_name` | `"my-llm-wiki"` | フックグループ識別に使う Vault 名 |
| `human_dirs` | `["raw"]` | 人間ノート用ルートフォルダ（PARA 構成 `["1. Projects", ...]` への変更も可能） |
| `clip_prefixes` | `["raw/clippings"]` | 外部クリッピング（`X` 根拠）として分類するパス接頭辞 |
| `deny_tops` | `["raw"]` | `pre-write` が無印の新規 `.md` 作成をブロックするフォルダ |
| `focus_hours` | `[]` | 復習・ToDo 通知を抑止する集中時間帯（例：`[15, 19]`） |
| `blocked_domains` | `[]` | `pre_commit_guard.py` がコミットを遮断する社内・非公開ドメイン一覧 |
| `git_sync` | `enabled: true` | `auto_pull_on_start`、`auto_push_on_stop`、`timeout_sec`、`allowed_paths` を制御 |

---

## Obsidian 連携の推奨設定

- このフォルダを Obsidian Vault として開くと、`_wiki/study.base` と `_wiki/reliability.base` をそのまま利用できます。
- Git 自動同期と競合しないよう **Obsidian Sync は無効化**（`.obsidian/core-plugins.json` で `"sync": false` を設定済み）することを推奨します。

---

## OS 互換性と任意ツール

- **macOS · Linux · Windows**: `wiki_config.py` が POSIX（`fcntl`）と Windows（`msvcrt`）のファイルロックを自動切り替えし、`setup.py` はシンボリックリンク不可時にコピーへフォールバックします。
- **任意ツール**: `rg`（ripgrep、原資料の高速検索用）、`npx ctx7@latest`（最新のライブラリ・CLI 公式ドキュメント参照用）。
