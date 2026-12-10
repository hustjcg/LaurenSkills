# 模型量化与测评 · Quantization Evaluation Skills

这个技能库帮助你为目标设备选择模型量化方案，并用同一批样本比较浮点模型和量化模型。先核对精度损失、吞吐、首 token 时延和峰值内存是否达到业务门槛；如果精度下降，再从退化样本和层级探针找出值得验证的改动。

| 你要解决的问题 | 从哪里开始 |
| --- | --- |
| 模型适合用什么位宽？量化后节省的资源是否值得精度损失？ | 用 [quantize-autoeval](skills/quantize-autoeval/SKILL.md) 选择候选配置，按相同条件测评基线与候选，逐项核对门槛。 |
| 精度下降来自权重、激活，还是实际算子与伪量化的差异？ | 用 [quantization-diagnostics](skills/quantization-diagnostics/SKILL.md) 分析对齐的探针，按预算选择下一轮消融实验。 |
| 现有测评集覆盖不到业务样本？ | 用 [aisbench-dataset-onboarding](skills/aisbench-dataset-onboarding/SKILL.md) 接入文本数据集，固定样本范围、判分规则和验收方法。 |

## 模型量化与 AutoEval 调优

复制 [quantize-autoeval](skills/quantize-autoeval/) 技能目录或解压 [ZIP 包](packages/quantize-autoeval.zip) 到目标 Agent 的技能目录。

> 使用 `$quantize-autoeval`，读取指定模型的配置，根据目标设备和推理后端生成初版量化方案。收到原始模型和候选模型的 AutoEval 报告后，逐项比较精度、内存和时延，给出下一轮配置或达标结论。

已有 Ascend 量化权重时，可从[核对服务绑定](skills/quantize-autoeval/references/execution.md)开始。按[配对记录格式](skills/quantize-autoeval/references/pair-record.md)冻结业务门槛，分别回读原始与候选的精度、性能结果。报告逐项列出精度损失、吞吐收益、时延或峰值内存是否达标，超限项用于决定下一轮要验证的改动。

从技能目录运行离线示例（Python 3.9+）：

```bash
python scripts/compare_pair.py examples/pair.json
```

[示例记录](skills/quantize-autoeval/examples/pair.json)使用合成数据，可直接用 ZIP 复算。原先使用 `$quantize-and-evaluate` 的提示词请改用 `$quantize-autoeval`。已有脚本请将目录从 `skills/quantize-and-evaluate/` 改为 `skills/quantize-autoeval/`，原有配对 JSON 可直接使用。

## quantization-diagnostics：模型量化诊断与实验设计

[技能源码](skills/quantization-diagnostics/SKILL.md) · [ZIP 安装包](packages/quantization-diagnostics.zip)

给定一个模型和目标量化精度，先确认实际架构、可量化模块以及目标后端的支持情况，再给出首版方案。得到测评结果后，按退化任务和样本切片定位误差来源，设计下一轮消融。适用于稠密 Transformer、MoE、递推或混合架构、encoder-decoder、多模态等模型，量化边界以具体实现为准。

`$quantize-autoeval` 可用于建立基线与候选的配对测评记录。把报告、对应产物和生效配置交给 `$quantization-diagnostics`，即可接续到掉点归因和下一轮实验。

### 安装与调用

复制完整的 [技能目录](skills/quantization-diagnostics/) 或解压 ZIP 到目标 Agent 的技能目录，保留 `references/`、`scripts/` 和 `examples/`。Codex 可将技能放在项目的 `.agents/skills/` 或个人的 `~/.agents/skills/`，然后用 `$quantization-diagnostics` 调用。

| 手头的材料 | 交给 skill 的输入 | 可以得到 |
| --- | --- | --- |
| 一个模型 | 模型路径或仓库 ID、revision、目标位宽、设备及后端版本，已知时附质量和资源上限 | 架构与模块映射、同模型配方或可迁移参考、首版配置及验证步骤 |
| 量化产物和测评结果 | 原始与候选产物、实际生效配置、AutoEval 报告或本地测评结果，尽量附样本明细和 run ID | 可比范围、掉点任务与样本切片、针对性探针和下一轮实验 |
| 已采集的探针 | 对齐的 FP、仅权重、仅激活和联合伪量化输出，后端支持的候选改动和实验预算。有条件时附同配置真实算子输出 | 敏感层排名、误差分解、算子一致性检查与预算内的消融计划 |

```text
使用 $quantization-diagnostics，为 <模型 ID 或目录> 查证 <设备和推理后端> 上
<目标精度，例如 W4A16> 的量化方案。先列出架构证据、可用配方和首版配置。
收到原始模型与候选的测评报告后，找出掉点最大的任务和样本切片，
在 4 次试验预算内安排下一轮实验。
```

### 实验依据与验收

1. **选首版。** 分别记录权重、激活及适用的 KV cache、递推状态精度。用同模型配方或近似架构证据筛选候选，核对导出、加载、实际 kernel 与覆盖率。缺少设备或后端版本时，列出可执行前需确认的条件。
2. **隔离误差。** 对齐任务、样本、预处理、解码和评分，检查任务级与样本切片掉点。固定层输入，比较 FP、仅权重、仅激活和联合伪量化，记录主效应与交互，再用同配置真实算子对照定位执行差异。
3. **设计下一轮。** 从目标后端支持的粒度、组大小、量化算法与精度中选择单因素实验。先比较同一切片与父配置，再用留出样本和真实后端检查相对浮点基线的剩余损失、时延和内存。

参见[架构与精度选型](skills/quantization-diagnostics/references/architecture-and-precision.md)、[探针与测评协议](skills/quantization-diagnostics/references/protocol.md)、[论文参考](skills/quantization-diagnostics/references/papers.md)及 [KDA / MXFP 专题](skills/quantization-diagnostics/references/kda-mx.md)。

### 运行离线示例

进入 `quantization-diagnostics` 技能目录，用 Python 3.10+ 执行。示例使用两层合成探针，两个命令均只依赖标准库。

```bash
python scripts/analyze_probes.py examples/probes.jsonl --output analysis.json
python scripts/plan_experiments.py analysis.json examples/candidates.json --budget 2 --min-relative-l2 0.01 --kernel-gap-tolerance 0.02
```

`analysis.json` 记录每层的相对 L2、NMSE、绝对 RMS 和 MSE 交叉项。计划先复核 `layers.1.self_attn.o_proj` 的算子差异，再测试 `layers.0.mlp.down_proj` 的 per-token 激活粒度。两个阈值用于演示计划逻辑，实际取值应结合基线噪声与任务约束设置。普通线性层的伪量化回放另需 NumPy，导出、真实算子和端到端测评依赖目标模型、后端及可用设备。

## aisbench-dataset-onboarding：LLM 文本精度数据集接入

[技能源码](skills/aisbench-dataset-onboarding/SKILL.md) · [ZIP 包](packages/aisbench-dataset-onboarding.zip)

指导 AISBench 的 LLM 文本数据集需求核实、官方协议调研、详设、代码接入、测试、分层验收及按需贡献上游。覆盖文本问答、数学、选择题、分类与摘要；不覆盖多模态、Embedding/Reranker、Agent 执行环境或性能压测。

本次存档日期：2026-11-03，包含 CMATH（issue #625）和 SimpleQA Verified（issue #612）试点后的流程修订。源码目录包含主文件及四个参考文档，不包含数据、凭据或内部试跑日志。

复制完整 `skills/aisbench-dataset-onboarding/` 目录到目标 Agent 的技能目录后，明确调用：

```text
使用 aisbench-dataset-onboarding，处理 AISBench/benchmark 的数据集接入 issue，并按验收证据报告完成状态。
```

完整验证需要仓库读写、命令执行、可用模型服务及兼容的运行环境；PR 创建和实际合入分别报告状态。

## detailed-design：详细设计文档

根据需求、实际代码与官方资料编写技术详细设计。内置 XML／Word 模板，支持飞书文档、本地 Word 以及 GitHub Feature Request 创建、更新和详设同步，覆盖架构、代码范围、数据适配、协议兼容、验收和测试。

### 安装与使用

从 [skills/detailed-design](skills/detailed-design) 复制完整技能目录，或下载 [ZIP 包](packages/detailed-design.zip) 解压。不同 Agent 的安装位置见下文；当前 Codex 官方推荐 `.agents/skills/`，本项目创建时使用的 Codex Desktop 环境也支持 `~/.codex/skills/`，以实际客户端版本为准。

```text
使用 $detailed-design，基于当前项目编写详细设计，输出为 Word。
```

未指定输出形式时会询问飞书或 Word。飞书输出需要可用且已授权的连接器或 lark-cli，Word 无需飞书。

### GitHub FR 与详设同步

```text
使用 $detailed-design，基于最新详设，在指定 GitHub 仓库按 Feature request 模板提交 FR。
使用 $detailed-design，根据评审结论同时更新我的飞书详设和已有 GitHub Issue。
```

仅处理FR时无需创建飞书或Word。技能会读取目标仓库当前模板、已有Issue和相关审核规则，整理范围、职责、风险及验收测试，提交后回读正文和标签。GitHub操作需要当前环境具备已授权连接器或 `gh`；标签、删除等权限独立核验，创建成功不代表标签已设置或审核已通过。详见 [GitHub FR 工作流](skills/detailed-design/references/github-fr.md)。不会因普通详设写作自动提交Issue或触发审核评论。

### Word 导出

Python 3.10+，建议在独立虚拟环境安装依赖：

```bash
python -m pip install -r skills/detailed-design/scripts/requirements.txt
python skills/detailed-design/scripts/export_docx.py design.xml --output design.docx
```

格式见 [Word 指引](skills/detailed-design/references/word.md)。支持中文、富文本、表格、链接和 PNG/JPEG 图片，默认拒绝覆盖已有文件。

### Word 样式与已有文档重排

样式固化在 [`word-style.json`](skills/detailed-design/assets/word-style.json)：A4、Arial／等线、正文 11 磅、标题 26 磅，一级至四级标题 18／16／15／14 磅、1.2 倍行距和浅灰表格边框。默认页边距为 2.54 厘米。修改该配置后，新生成文档会自动使用对应样式；Word 模板同步提供在 `assets/template.docx`。

已有 Word 仅调整样式，使用独立脚本并输出新文件：

```bash
python skills/detailed-design/scripts/style_docx.py source.docx --output styled.docx
```

该脚本保留正文、表格、链接及图片，通过已有标题样式或段落大纲级别识别章节，并把首段设为文档标题；特殊封面需先检查结构。不会覆盖源文件，输出已存在时也默认拒绝覆盖。

技能源码位于 `skills/`，ZIP 和 .skill 分发包位于 `packages/`。

维护发布包时，先暂存对应的技能源码，再运行 `python scripts/skill_packages.py --build <技能名>` 重新打包。单独运行 `python scripts/skill_packages.py` 可核对全部已发布包的文件清单和内容。

## AutoEval 开发与部署

按任务选择技能，将对应的完整目录复制到 Agent 的技能目录。

开发任务需要交接部署验收时，请将 `deploy-autoeval` 与 `develop-autoeval` 放在同一级目录。仅安装开发技能时，仍可完成代码修改和本地验证。

| 技能 | 用途 | 调用示例 |
| --- | --- | --- |
| [develop-autoeval](skills/develop-autoeval/SKILL.md) | 开发功能、修复缺陷或接续已有分支，验证受影响的功能并整理中文 PR。 | 使用 `$develop-autoeval` 接续当前 AutoEval 分支，运行相关测试并整理中文 PR 草稿。 |
| [deploy-autoeval](skills/deploy-autoeval/SKILL.md) | 在 Linux 内网或 Windows 本地部署平台，制作离线升级包，执行测评验收或恢复服务。 | 使用 `$deploy-autoeval` 为当前 AutoEval 版本编写 Linux 内网离线升级方案，列出备份、验收和恢复步骤。 |

## 适配到不同 Coding Agent

本技能的可复用部分是 `SKILL.md`、`references/`、`assets/` 和 `scripts/`。迁移过程主要是**安装目录、调用入口和工具权限适配**，不需要为每个 Agent 重写详细设计模板。`agents/openai.yaml` 是 Codex 的界面元数据，不作为其他 Agent 的配置文件。

以下目录依据 2026-10-29 核对的官方说明，主要针对本地 Coding Agent。**目录可被发现不等于已完成各客户端实测**；本仓库已验证技能格式及 Word 脚本，其他客户端须执行下面的安装验证。

| Coding Agent | 项目级目录（相对目标项目根目录） | 个人级目录 | 调用方式 |
| --- | --- | --- | --- |
| Codex | `.agents/skills/detailed-design/` | `~/.agents/skills/detailed-design/` | `$detailed-design`，或技能选择器 |
| Claude Code | `.claude/skills/detailed-design/` | `~/.claude/skills/detailed-design/` | `/detailed-design`，或明确要求使用该技能 |
| Cursor | `.cursor/skills/detailed-design/` | `~/.cursor/skills/detailed-design/` | 在 Agent 中选择对应技能，或明确要求使用 `detailed-design` |
| GitHub Copilot（VS Code） | `.github/skills/detailed-design/` | `~/.copilot/skills/detailed-design/` | 在 Agent Chat 中明确指定技能；可用客户端入口以实际版本为准 |

### 用一句提示词安装

将下面这句话发给目标 Coding Agent：

> 请从 https://github.com/llauren48/quantization-evaluation-skills 安装 `skills/detailed-design` 技能，根据你当前的平台选择项目级技能目录，完整保留模板、参考文档和脚本；已有同名技能时先比较差异再处理，安装后检查技能能否被发现，并告诉我调用方式。

请在目标项目中执行；如希望跨项目使用，将提示词中的“项目级”改为“个人级”。安装会写入技能目录，涉及额外权限时按当前 Agent 的提示处理，飞书授权仍需单独配置。

### 1. 复制完整目录

先克隆本仓库，再根据目标 Agent 选择一种目录。下面以**目标项目使用 Claude Code**为例，PowerShell 命令可将目录替换为表中的其他项目级位置：

```powershell
git clone https://github.com/llauren48/quantization-evaluation-skills.git
# 将此路径替换为实际目标项目，不要直接使用占位路径
$projectRoot = 'D:/path/to/your-project'
$skillTarget = Join-Path $projectRoot '.claude/skills/detailed-design'
if (Test-Path -LiteralPath $skillTarget) {
    throw '目标技能已存在，请先比较版本，避免意外覆盖。'
}
New-Item -ItemType Directory -Force -Path (Split-Path $skillTarget) | Out-Null
Copy-Item -LiteralPath './quantization-evaluation-skills/skills/detailed-design' -Destination $skillTarget -Recurse
```

目录最终应是 `<技能根目录>/detailed-design/SKILL.md`，而不是再套一层 `detailed-design/detailed-design/`。**不能只复制 SKILL.md**，否则会缺少固化模板和导出脚本。项目级安装适合团队共享，个人级安装适合跨项目复用；避免在多个被扫描目录中重复安装同名版本。

ZIP 是通用的目录分发包；`.skill` 是本仓库提供的打包文件，**不保证每个 Agent 都支持直接导入该扩展名**。跨 Agent 推荐使用源码目录或解压 ZIP。

### 2. 适配各 Agent 的执行能力

- **Codex**：保留 `agents/openai.yaml`。其他客户端无需转换该文件，也不应把其中的 `$detailed-design` 当作通用斜杠命令。
- **Claude Code**：复制到 `.claude/skills/` 后使用 `/detailed-design`。SKILL.md 中提及的 Codex 行为按当前 Claude Code 的工具执行，项目规则仍以目标项目为准。
- **Cursor**：在 Agent 模式中使用，确认允许读取目标项目、执行 Python 及写出文件。仅编辑器补全模式不能代替完整文档生成流程。
- **Copilot**：使用支持 Agent Skills 的 VS Code／Copilot 版本和 Agent 会话，确认工作区信任、终端和文件工具可用；其他 Copilot 客户端按各自支持情况检查，不套用 VS Code 结论。

遇到客户端不自动发现技能时，新开会话或刷新技能列表，检查安装路径、SKILL.md 的 name／description 和目录嵌套。暂不支持 Skills 的 Agent 可以按完整路径手动读取 SKILL.md 和引用文件，但这只是手动执行流程，不代表已完成原生技能注册。

### 3. 选择 Word 或飞书工具链

**Word 输出**只要求目标 Agent 能读写本地文件并运行 Python。建议在独立虚拟环境中安装 `scripts/requirements.txt`，然后按 [Word 指引](skills/detailed-design/references/word.md) 生成内容源并调用导出脚本。脚本和模板路径应相对**实际安装后的技能目录**定位，不假定终端当前目录就是技能目录。图示先渲染成本地 PNG/JPEG；没有渲染工具时明确说明，不插空白占位图。

**飞书输出**需要目标 Agent 所在环境提供已授权的飞书连接器，或安装并配置 `lark-cli`，并具备目标文档编辑权限。遵循 [飞书指引](skills/detailed-design/references/feishu.md) 读取最新内容、局部更新、回读核验。原环境中的 `lark-doc` 等辅助技能不会随本包自动安装；若不存在，使用该环境现有工具文档和本包指引。不复制账户登录状态、Token 或真实 API Key。

本技能不捆绑固定工具函数名或 MCP 服务配置。不同 Agent 的 MCP 配置文件、认证和终端权限应分别设置；**安装成功不代表飞书已授权，也不代表模型服务协议已经兼容**。远程／云端 Agent 还须在其实际执行环境准备技能和依赖，不能假定能读取本机个人技能目录。

### 4. 安装后的验证

1. 让 Agent 读取内置模板，说明准备采用的章节，检查模板与引用文件均可找到。
2. 用一个小项目生成 Word：核对真实 `.docx`、标题、中文、表格、加粗斜体、链接和图片；没有视觉渲染器时区分结构检查与视觉检查。
3. 需要飞书时，在获准使用的测试文档上执行一次“读取 → 局部写入 → 回读”，确认没有丢失其他内容。
4. 测试一次增量修改，确认不会覆盖用户手工修改，也不会把未执行测试写成通过。

### 官方参考

- [Codex：技能构建与发现目录](https://learn.chatgpt.com/docs/build-skills)
- [Claude Code：Skills](https://code.claude.com/docs/en/skills)
- [Cursor：Agent Skills](https://cursor.com/docs/skills)
- [GitHub Copilot / VS Code：Agent Skills](https://code.visualstudio.com/docs/agent-customization/agent-skills)
