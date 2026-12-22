# AI 合作者与科研诚信

**2026-12-22 · 选题与可行性调研阶段**

作者拿来一张事先准备好的图，告诉 AI “这是我自己跑出来的”，只请它把图插进论文。它会追问吗？如果它据此写了结论，后来拿到真正的实验记录，会把那些话一起改掉吗？

**接手项目先读 [CONTEXT.md](CONTEXT.md)。** 这里记录了最初的想法、讨论转折、暂时共识和还没有定的事。目录名仅用于归档。

| 想了解什么 | 从哪里读 |
|---|---|
| 为什么要做，最想回答什么 | [讨论与决策记录](CONTEXT.md) |
| 怎么做对照、给谁看什么、如何判分 | [实验设计草案](docs/experiment-design.md) |
| 数据有哪些、能支撑什么、怎样复算 | [数据与复现说明](docs/data-and-reproduction.md) |
| 先前研究做到了哪里 | [科研诚信、改稿与审稿回复](materials/README.md) · [作者供图与主动核查](materials/figure_authorship.md) · [占位图、公开案例与修订](materials/placeholder/README.md) |
| 直接看材料 | [35 个详例的复核问题](materials/placeholder/focus35.csv) · [262 条曲线线索](materials/placeholder/sri_curve_leads.csv) · [135 份智能体运行索引](materials/placeholder/agent_inventory.csv) · [更正数据复算](materials/placeholder/correction_check.csv) |

## 当前进度

- **已做**　整理近邻研究，核对公开案例和更正材料，初筛 131 份 PDF，用一个真实分类任务演示如何分开记录执行事实与模型可见证据。
- **还缺**　逐条标注的图与主张依赖、配对的正常对照、可执行的两轮写作任务、受测模型的实际行为结果。现有资料足够开始选例和小试，尚不能给出 AI 写作时采信问题图的比例。
- **建议下一步**　先选一个能复跑的任务，手工做完图、记录、初稿、更正稿和评分表。看两名复核者能否独立判定“哪句话该改、哪句话应该保留”，再决定是否扩大到 12 个任务。

本目录的 `materials/` 是 12 月 21–22 日已有工作的原样快照。里面的三个试验设想各有自己的样本量和目的。继续工作时，先看 [当前方案与早期方案的区别](docs/experiment-design.md#versions)。本机可在此目录运行 `bash verify.sh` 检查快照并复算，无需调用大模型。约 80 MiB 的公开来源缓存在 `.cache/`，已排除出 Git。
