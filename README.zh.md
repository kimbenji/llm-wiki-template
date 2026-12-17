**Languages**: [English](README.md) | [한국어](README.ko.md) | [Español](README.es.md) | [中文](README.zh.md) | [日本語](README.ja.md)

# LLM Wiki Starter Kit

基于 **Karpathy LLM Wiki 模式** 打造的个人知识库模板，专为 **Antigravity** 与 **Claude Code** 协同维护而设计。  
所有确定性校验（`wiki_lint.py`）、Hook 防护（`wiki_hook.py`）、间隔重复学习追踪（`study_tracker.py`）和 Git 自动同步（`git_sync.py`）均**仅依赖 Python 3.9+ 标准库**，工具层零第三方依赖、零 LLM API 调用。

---

## 三层目录架构

```text
my-llm-wiki/
├── raw/                ← 人工原始笔记 (H) 与外部剪藏 (raw/clippings/, X)，禁止 LLM 未标记写入
├── _sources-llm/       ← LLM 生成的问答摘要与调研报告 (L)，仅用于 `sources` 溯源，不计入独立 H/X 依据
├── _wiki/              ← 由 LLM 编译维护的知识层 (_schema, _index, moc-*, topic-*, digest-*)
├── _workspace/         ← 临时工作与审计区（不作为通用知识来源引用）
├── _tools/             ← 确定性 lint、学习追踪、Git 同步、安全守卫与初始化工具
├── .agents/            ← Antigravity 规则、Hook 配置与核心技能 (wiki-query, wiki-lint, wiki-study, wiki-review)
└── .claude/            ← Claude Code 配置与技能链接
```

---

## 3 分钟快速开始

### 1. 克隆仓库并初始化

```bash
git clone <YOUR_TEMPLATE_REPO_URL> my-llm-wiki
cd my-llm-wiki
python3 -I -B _tools/setup.py
```

`setup.py` 会自动完成以下配置：
- 检测当前知识库绝对路径与 Python 解释器，生成 `.agents/hooks.json`
- 配置 `.claude/settings.json` 与 `.claude/skills/*` 符号链接（在 Windows 权限受限时自动回退为目录复制）
- 安装指向 `_tools/hooks/pre_commit_guard.py` 的 `.git/hooks/pre-commit`

### 2. 验证运行环境

```bash
# 运行确定性单元测试
python3 -I -B -m unittest discover -s _tools/tests -t _tools -v

# 运行全库一致性检查
python3 -I -B _tools/wiki_lint.py --report

# 运行全库安全与密钥守卫扫描
python3 -I -B _tools/hooks/pre_commit_guard.py --all
```

### 3. （可选）绑定 GitHub 私有仓库实现自动同步

```bash
git remote add origin <YOUR_PRIVATE_REPO_URL>
git push -u origin main
```

绑定远程仓库后，Agent Hook 将自动执行同步：
- **`SessionStart`**：执行 `git pull --rebase --autostash`。若检测到冲突，会立即执行 `git rebase --abort` 并发出警告，绝不覆盖本地修改。
- **`Stop`**：使用 `pre_commit_guard.py` 检查 `allowed_paths` 中的变更文件，通过后自动 `commit` 并 `push`。
- **手动同步**（例如在 Obsidian 中直接编辑后）：
  ```bash
  python3 -I -B _tools/git_sync.py sync
  ```

---

## 内置质量、学习与安全规则

- **来源可信度分级（`reliability`）**：按已核验来源中的最低等级评定（`A` 一手/官方文档、`B` 权威机构/专业媒体、`C` 多方二手交叉印证、`D` 单一来源，另含 `self` 与 `secret`）。`verified` 超过 180 天会提示复核；未核实断言隔离在 `## Unverified Claims` 节中，禁止二次引用。
- **收录门槛（Capture Decision）**：仅建议沉淀可信度 `C` 及以上的可复用知识，并阻止会拉低现有主题评级的写入。
- **间隔重复内化（`study_stage`）**：按需启用主动学习轨道（`1` → `2` → `3` → `mastered` → `archived`），控制并行 WIP 上限（建议 5 个，最多 7 个），每次 1 分钟 1 道提取练习题。
- **写入与提交守卫**：`pre-write` 禁止在 `raw/` 与根目录创建缺少 `written-by: llm` 的新 `.md` 文件，并在编辑前备份至 `_tools/.backups/`；`pre_commit_guard.py` 拦截 API 密钥、私钥、`reliability: secret` 及 `blocked_domains` 提交。
- **语言策略与许可证**：Agent 指令使用英文。新笔记的结构标记（`## Summary`、`> Source:`、`(unverified)`、`Correction:`）使用英文。正文与回复使用用户的语言。已有笔记中的韩文主题标题、来源与未验证标记、更正记录以及 Agent 会话标题可以原样保留。基于 MIT 许可证（`LICENSE`）开源。

---

## 自定义 `_tools/wiki_config.json`

无需修改 Python 代码，即可调整目录结构、专注时段、拦截域名与 Git 同步策略：

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `vault_name` | `"my-llm-wiki"` | 用于 Hook 分组标识的知识库名称 |
| `human_dirs` | `["raw"]` | 人工笔记根目录列表（可改为 PARA 目录，如 `["1. Projects", ...]`） |
| `clip_prefixes` | `["raw/clippings"]` | 归类为外部剪藏（`X` 依据）的路径前缀 |
| `deny_tops` | `["raw"]` | `pre-write` 拦截无标记新建 `.md` 的目录 |
| `focus_hours` | `[]` | 隐藏复习与待办提示的专注时段（如 `[15, 19]`） |
| `blocked_domains` | `[]` | `pre_commit_guard.py` 禁止提交的内网或私有域名列表 |
| `git_sync` | `enabled: true` | 控制 `auto_pull_on_start`、`auto_push_on_stop`、`timeout_sec` 与 `allowed_paths` |

---

## Obsidian 集成建议

- 将本目录作为 Obsidian Vault 打开，即可直接使用 `_wiki/study.base` 与 `_wiki/reliability.base`。
- 使用 Git 自动同步时请**关闭 Obsidian Sync**（`.obsidian/core-plugins.json` 已默认配置 `"sync": false`）。

---

## 系统兼容性与可选工具

- **macOS · Linux · Windows**：`wiki_config.py` 自动适配 POSIX（`fcntl`）与 Windows（`msvcrt`）文件锁，`setup.py` 在符号链接受限时自动回退为复制。
- **可选工具**：`rg`（ripgrep，用于原始资料高速检索）与 `npx ctx7@latest`（查询最新库与 CLI 官方文档）。
