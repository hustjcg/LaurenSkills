# 模型量化与测评一体化 Skill 集合

这套 Agent Skills 将量化方案选择、对照测评和误差诊断串成一个流程。先用 `quantize-autoeval` 为目标设备选择量化方案，在同一批样本上比较量化前后的精度与性能；发现精度下降时，将测评结果交给 `quantization-diagnostics`，定位误差来源并设计下一轮实验。

可以从统一入口 [autoeval-guide](skills/autoeval-guide/SKILL.md) 开始。告诉它你手头有哪些材料、希望得到什么结果，它会选择相应的专业技能，在任务需要时把已有产物交给下一步。

## 六个参评 Skill

| 你要做什么 | 使用哪个技能 |
| --- | --- |
| 为目标设备选择量化方案，用 AutoEval 对比精度、吞吐、时延和峰值内存 | [quantize-autoeval](skills/quantize-autoeval/SKILL.md) |
| 排查精度下降的原因，用逐层探针区分权重、激活和算子误差，设计下一轮实验 | [quantization-diagnostics](skills/quantization-diagnostics/SKILL.md) |
| 把业务文本数据集接入 AISBench，确定样本范围和评分规则 | [aisbench-dataset-onboarding](skills/aisbench-dataset-onboarding/SKILL.md) |
| 把需求落实为技术详设，并与 FR 的验收条件对齐 | [detailed-design](skills/detailed-design/SKILL.md) |
| 在 AutoEval 实现任务或报告功能，回归并交接被测版本 | [develop-autoeval](skills/develop-autoeval/SKILL.md) |
| 部署或升级 AutoEval，从任务入口核对样本和报告 | [deploy-autoeval](skills/deploy-autoeval/SKILL.md) |

## 快速上手

每个技能都有一个同名 [ZIP 安装包](packages/)。将 ZIP 解压到 Agent 的技能目录，或从 [skills](skills/) 复制完整的技能目录。以 Codex 为例，项目内的安装位置为 `.agents/skills/<技能名>/`。

使用向导时，将 `autoeval-guide` 和需要的专业技能分别解压到同一技能目录下。例如，可以从已有报告开始：

> 使用 `$autoeval-guide` 比较这两份 FP16 和 INT4 报告。精度损失超过 1 个百分点时，帮我定位掉点原因。

已明确要做量化选型时，也可以直接使用专业技能：

> 使用 `$quantize-autoeval`，为模型 <模型名> 在 <设备和推理后端> 上选择量化方案，并列出需要与原始模型对比的指标。

想先看测评报告，可以在仓库根目录用 Python 3.9+ 运行合成示例：

```bash
python skills/quantize-autoeval/scripts/compare_pair.py skills/quantize-autoeval/examples/pair.json
```

示例中，两侧正确率均为 75%，量化模型吞吐为基线的 1.25 倍，首 token 时延中位数缩短了 14 ms，所有已设门槛均通过。

上述合成示例可离线运行，用于验证指标计算和门槛判定。真实候选的交付验收需要可追溯的实测证据，并通过全部业务必需门槛。首版方案、诊断报告和验证状态的记录方式见[输入与交付约定](skills/quantize-autoeval/references/deliverables.md)。

## 单包送测

从 Release 下载 `quantize-autoeval-evaluation.zip`，在空技能目录解压。通过唯一入口 `$quantize-autoeval` 使用六个专业模块。可以从已暂存的版本运行 `python scripts/evaluation_bundle.py <输出目录>` 重建送测包。
