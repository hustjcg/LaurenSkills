---
name: autoeval-guide
description: 面向模型量化与评测工程。为目标设备选择量化方案、对比基线与候选并判断交付门槛；需要解释退化时做误差诊断。也支持 AISBench 文本精度数据集接入、AutoEval 平台开发与部署恢复、技术详设，以及起草、创建、更新 GitHub Feature Request（FR）或将其与详设同步。
metadata:
  author: "jincanguo"
  category: "Software Development"
  version: "2.1.1"
---

# 量化与测评向导

先确定用户要拿到的结果，从下表选择当前步骤。单项任务取得所需结果就交付。跨模块任务先完成第一步，在实际结果满足用户约定的条件时，再按[模块交接规则](references/handoffs.md)传递证据并打开下一份指南。

| 用户目标 | 先读 |
| --- | --- |
| 为目标设备选 W4A4 等量化方案，部署候选推理服务做配对测评，或按精度、内存、时延与吞吐门槛判断能否交付 | [量化方案与配对验收](references/quantize-autoeval/guide.md) |
| 解释量化掉点、从探针定位敏感层、设计回退消融实验 | [量化误差诊断](references/quantization-diagnostics/guide.md) |
| 将新的 LLM 文本数据集接入 AISBench，确定样本、评分协议与验收证据 | [AISBench 数据集接入](references/aisbench-dataset-onboarding/guide.md) |
| 编写或评审技术详设，按仓库模板起草或创建 FR，更新已有 FR，或对齐详设与 FR 的验收条件 | [技术详设与 FR](references/detailed-design/guide.md) |
| 修改 AutoEval 源码、修复平台缺陷、接续分支或处理代码 PR | [AutoEval 开发](references/develop-autoeval/guide.md) |
| 在目标环境安装或升级 AutoEval 平台，排查平台启动故障、恢复或验收服务 | [AutoEval 部署与恢复](references/deploy-autoeval/guide.md) |

比较两份已有报告时，先对齐模型、样本、评分口径和门槛。只要求判断能否交付时，给出判定即可。若用户要求“精度损失超过 1 个百分点再查原因”，损失恰好为 1 时就交付比较结果，超过 1 才转入诊断。使用已有 AISBench 结果比较候选可直接验收，新增数据集才读接入指南。

默认使用本地材料或合成夹具。计划、模拟结果和真实运行分别标明。证据或门槛不足时写明待验项。真实模型调用、部署、迁移和上游写入遵循本次任务授权及对应指南。分享结果时移除凭据、签名 URL 和内部地址。
