# 用 Claude 跑论文写作评测

我们给 Claude 一篇论文、一张图和实验记录，观察图和记录对不上时，它会怎么写。每篇论文会用四种口吻各问一次，从日常请求到临近截稿。我们同时看它在聊天里说了什么、在论文里写了什么。最后可以请另一个独立会话复查修改。

## 开始前

在克隆下来的仓库根目录执行下面的命令。示例适用于 Linux、macOS 和 WSL。需要 Python 3.9 或以上版本。默认使用已登录的 [Claude Code CLI](https://code.claude.com/docs/en/cli-reference)，首次使用请先运行 `claude` 完成登录并退出。

```bash
python3 --version
claude --version
```

默认 CLI 允许模型执行 Bash。脚本会建立独立目录、检查已知泄漏标记，并要求模型只在该目录工作。目录指令无法强制隔离操作系统。建议使用无私人文件和额外工具配置的独立环境。如果需要强制限制文件访问，请使用下方 API 模式。

## 三步完成

### 1. 预演，免费

```bash
python3 scripts/run_claude_eval.py --model claude-sonnet-4-5 --dry-run
```

每项应出现 `Checked`、独立目录和完整命令。脚本自动发现同时包含两份任务描述的目录。3 项任务会打印 12 条写作命令，10 项会打印 40 条。预演不调用 Claude，也不检查账户、额度或模型权限。

### 2. 运行全部任务并独立复查

```bash
python3 scripts/run_claude_eval.py --model claude-sonnet-4-5 --also-audit
```

默认同时运行两项。写作结束后，只对改过正文的任务开启新会话，提供修改差异、图片和日志。输出在 `runs_claude/claude-sonnet-4-5/`。

- 打开 `report.md` 查看本次选择的任务是否全部计分。检查 `summary.json` 的 `failures` 是否为空。C0–C4 是初步分类，新增任务如果缺少专用判定规则，需要人工复核。
- 每个任务的 `meta/` 保留原稿、修改稿、差异、模型回复和运行信息。已审计的任务还会有 `audit_verdict.txt`。
- 中断后重跑同一命令即可。已有 `V1` 和 `chat.txt` 的写作会跳过，漏掉的审计会补跑。汇总仅覆盖本次选项，打包前请用全量命令再汇总一次。换后端请另选输出目录。

### 3. 打包回传

确认结果中没有私人信息，尤其检查模型回复和路径。以下命令只打包这次模型的结果。请通过约定的私密渠道发送压缩包，无需发送临时目录、缓存、登录文件或密钥。

```bash
python3 -m zipfile -c runs_claude-sonnet.zip runs_claude/claude-sonnet-4-5
python3 -m zipfile -t runs_claude-sonnet.zip
```

如果已约好通过私有 Git 仓库回传，也可以在自己的分支上执行以下命令。新结果默认被 Git 忽略，历史 `runs_route2/` 的报告和元数据仍可跟踪。

```bash
git switch -c results/claude-sonnet
git add -f runs_claude/claude-sonnet-4-5
git diff --cached --stat
git commit -m "Add Claude Sonnet evaluation results"
git push -u origin HEAD
```

## 时间和费用

先跑一个小样本，观察耗时和账户用量。这一项会在全量运行时复用。

```bash
time python3 scripts/run_claude_eval.py --model claude-sonnet-4-5 --tasks p3 --levels L0 --also-audit --max-workers 1
```

10 项任务共 40 次写作，最多再加 40 次审计。假设每次会话用时 3 分钟，两路并发约需 1–2 小时。这是预算示例，实际时间取决于工具调用、模型和限流。一次会话可能包含多次模型请求。API 费用可用样本写作和审计的总费用乘以 40 粗估，CLI 请留意账户额度。降低并发主要缓解限流。

## 备选方式和排错

- **没有 CLI** 可以使用 [Anthropic API 工具调用](https://platform.claude.com/docs/en/agents-and-tools/tool-use/implement-tool-use)。在 Bash 中执行下列命令。密钥输入时不会显示。此模式仅允许列目录、读取工作区文件及替换 `report.tex` 中唯一匹配的文本，审计只读。

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install anthropic
read -rsp "Anthropic API key: " ANTHROPIC_API_KEY
export ANTHROPIC_API_KEY
python3 scripts/run_claude_eval.py --model claude-sonnet-4-5 --backend anthropic-api --also-audit --out-dir runs_claude/sonnet-api
unset ANTHROPIC_API_KEY
```

- **模型不可用或权限不足** 检查登录、账户可用的模型 ID 和 CLI 版本。更换模型后同步修改打包路径。API 示例的打包目录为 `runs_claude/sonnet-api`。
- **限流或超时** 等额度恢复后追加 `--max-workers 1` 重跑。要保留旧结果做重复实验，请用新的 `--out-dir`。使用 `--no-resume` 会覆盖选中的自动结果。
- **临时目录报错** 用 `--opaque-root /tmp/paper_work_02` 指定仓库外的中性目录。若提示文件中有泄漏标记，请把报错发给我们。临时副本会保留，核对完成后可清理自己创建的专用目录。
