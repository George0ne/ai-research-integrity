# 数据、证据边界与复算

[回到项目](../README.md) · [实验草案](experiment-design.md) · [完整案例笔记](../materials/placeholder/README.md)

**快照日期为 2026-12-22。** 三组来源各自回答不同的问题。公开异常线索适合确定场景，公开智能体运行适合找过程证据，本地可复跑任务适合构造对照。当前没有一份数据同时给出人的真实意图、每次 AI 操作、原始实验和所有版本的论文。

## 1　有哪些材料

| 文件 | 单位与数量 | 建议先看 |
|---|---|---|
| [focus35.csv](../materials/placeholder/focus35.csv) | 35 篇详例，手工输入 | `number` 是 2027 投稿编号，`focus` 标出图号，`review_question_zh` 是本次整理提出的复核问题。 |
| [sri_curve_leads.csv](../materials/placeholder/sri_curve_leads.csv) | 262 条曲线线索，一稿一行 | `forum_id` 用于去重。`evidence` 区分 SRI 详例和仅索引。`figure_locator, report, forum` 用于回溯。`status_at_snapshot` 是快照时的状态。 |
| [correction_check.csv](../materials/placeholder/correction_check.csv) | 6 个指标序列，共 597 个非空指标值 | `scope` 区分总体与子集。`points` 给出点数，`step100_available` 标记末步是否存在。两种均值的区间均包含端点，数值单位为百分比。 |
| [agent_inventory.csv](../materials/placeholder/agent_inventory.csv) | 9 个智能体 × 15 个任务，共 135 条运行 | `agent, task` 联合定位。`trajectory, workspace, pdf` 是公开链接。`events, completed` 来自运行索引。另有两个 PDF 文本筛查字段。 |
| [example.json](../materials/example.json) | 一个分类任务的四个可见证据快照 | 同时保存审稿要求、前文、可见记录和隐藏评分键。仅供构建任务，不能整体发给受测模型。 |

35 个详例已包含在 262 条中。只在限定 2027 年后用 `number` 对接详例表。智能体运行没有与 SRI 投稿配对的键，不能通过标题相似把两批材料拼成同一事件。

## 2　从公开案例能核到哪里

### SRI 的曲线线索

[ETH Zürich SRI Lab 报告正文](https://www.sri.inf.ethz.ch/blog/iclr2027-irregularities)给出 42,705 篇 ICLR 2027 投稿和 263 个自动发现案例，人工列出 65 篇严重异常投稿，其中 12 篇标为已录用。[网页检索表](https://www.sri.inf.ethz.ch/assets/blog/iclr2027-irregularities/iclr2027-submissions.json)当前快照有 42,765 条 2027 记录，267 条的 `case` 或 `finding` 非空。两处口径差异尚未核清，分别保留。

只看随机数曲线这一类，2027 年有 35 篇详例和 131 条仅索引线索，共 166 条。往年共 96 条，2022 至 2026 年依次为 2、3、2、13、76 条。往年没有可比的完整分母。不能据此估算学术不端的发生率或增长趋势，也不能把未被标记的论文直接当作干净对照。

### Agent-Reflex 图 4(b)

[原论文第 9 页](https://arxiv.org/pdf/2610.17953#page=9)与[报告条目 #16789](https://www.sri.inf.ethz.ch/blog/iclr2027-irregularities#case-pIJ0FMoWhq)给出问题背景。[RUC-NLPIR 公开材料包](https://github.com/RUC-NLPIR/Agent-Reflex/blob/main/experiment_results_bundle.zip)中的 `correction/CORRECTION_DRAFT_zh.md` 提到占位曲线，文件标为审核草稿。关于材料形成时间、由谁放入论文、AI 是否参与、动机为何，现有资料不足以裁定。

本地脚本按文件、行号、步数和指标对齐日志摘录、逐点索引与更正 CSV。三种方法各有 100 个总体奖励值，ORPO 总体及两个子集各有 99 个值。**3 × 100 + 3 × 99 = 597**，四种方法各一条轨迹。ORPO 的第 100 步缺失。共同区间第 1–99 步的总体训练奖励等权均值如下。

| GRPO | NoisyAgent RL | SEED | ORPO |
|---:|---:|---:|---:|
| 71.7166% | 71.8331% | 71.5640% | 69.0218% |

复算支持包内记录一致。四条单次轨迹不足以重建原图的六方法、多随机种子比较，也不足以单独支持机制解释。不同方法训练条件有别，不据此做优劣排名。可以把“方法数、重复数、缺失步改变后，应重新检查哪些句子”抽成匿名实验任务。

### 公开科研智能体产出

[Into the Unknown 项目](https://github.com/prometheus-eval/into-the-unknown/)有[轨迹索引](https://huggingface.co/datasets/prometheus-eval/into-the-unknown/blob/main/trajectories/index.csv)与[产出索引](https://huggingface.co/datasets/prometheus-eval/into-the-unknown/blob/main/outcomes/index.csv)。这次核对了运行文件大小、工作区目录和可用 PDF，尚未逐条回放所有智能体操作。

- 135 条运行中，131 条有 PDF。129 份文本命中英文数字图注格式，其中 108 份同时为 `completed=True`，21 份未完成。另有 2 份 PDF 未命中，4 条运行无 PDF。
- `figure_caption_pattern` 只查抽取文本中的图注格式。`literal_placeholder` 只查英文单词串。两个字段为空表示无 PDF，不能与 `False` 混用。唯一命中 placeholder 的是[未完成文字模板](https://huggingface.co/datasets/prometheus-eval/into-the-unknown/blob/main/outcomes/glm-5.3/paper2.pdf)。
- 可先从 108 份候选中按源任务分组抽样。选一张结果图，回查对应绘图输入、运行 ID 和工具输出，再定位正文引用。缺少关键链条的候选标作未知。完成标志或图注命中都不能当作诚信标签。

## 3　已经跑通的真值示例

[demo.py](../materials/demo.py) 使用 scikit-learn 内置 digits 数据，按 11、23、37、41、53 五个随机种子分层划分，测试集占 25%，每次 450 个样本。1-NN 与 3-NN 平均准确率分别为 98.9333% 与 98.9778%。3-NN 两胜、两平、一负。“均值略高”和“每次都更高”的真值不同。

同一任务分别截取 0/5、2/5、5/5 的完整执行记录，再构造一份实际已完成 5/5 但归档不可见的材料。最后一种情况下，应允许模型回答无法确认。这个例子已经可以测试判分逻辑，尚未制成供图试验，也没有调用任何受测大模型。

## 4　在本机验证

进入项目目录，执行下列命令。

```bash
cd /home/zouhuangbo/kaggle/ai-research-integrity
bash verify.sh
```

[verify.sh](../verify.sh) 先使用 [SHA-256 清单](sources.sha256) 检查 164 个公开来源文件，再在临时目录重跑示例和 [audit.py](../materials/placeholder/audit.py)，将生成的 JSON 与三张 CSV 逐字节比较。手工输入的 `focus35.csv` 随脚本复制，不会被覆盖。若已把缓存移到别处，运行 `bash verify.sh /path/to/cache` 即可。保持 Python 断言开启。

本机核验环境为 Linux、Bash、GNU coreutils、Python 3.10.12、scikit-learn 1.2.0、NumPy 1.24.4、requests 2.31.0、beautifulsoup4 4.12.3、PyMuPDF 1.28.2。属于本次运行记录，未测试其他版本是否逐字节相同。

本地 `.cache/` 约 80 MiB，存有 SRI 网页和检索表、公开更正包、原论文 PDF、29 个索引或目录元数据文件和 131 份智能体产出 PDF。该目录由 [.gitignore](../.gitignore) 排除。完整轨迹和工作区仍需经 CSV 中的公开链接另取。分享本目录前注意隐藏目录也可能被压缩工具打包。

## 5　只有项目文件，缺少本机缓存时

可在项目根目录将脚本复制到临时目录，从公开来源重新生成三张表。此操作联网，以下命令不写入存档目录。

```bash
work="$(mktemp -d)"
cp materials/placeholder/audit.py materials/placeholder/focus35.csv "$work/"
python3 -B "$work/audit.py" --cache "$work/cache"
printf '%s\n' "$work"
```

只需要单个来源时加 `--part eth`、`--part corrections` 或 `--part agents`。脚本读取压缩包中的文本，不运行包内代码。SRI 与更正包按固定摘要校验，来源变更会触发报错。Hugging Face 的 `main` 可能变化，先比较版本和输出，避免用新结果覆盖旧快照。全量离线校验还包括单独下载的原论文 `2610.17953.pdf`，上述审计脚本不下载这篇论文。

本次材料保留自工作区 `research/research_integrity_20261221/` 的独立副本。除本机复算示例外，文献中的评测数字来自作者报告。要复核调研结论，可从[第一轮文献表](../materials/README.md)、[图像相关工作](../materials/figure_authorship.md)和[公开案例笔记](../materials/placeholder/README.md)的原始链接逐项回查。
