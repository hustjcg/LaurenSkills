# 模型量化与测评

安装 [autoeval-guide.zip](packages/autoeval-guide.zip)，将其中的 `autoeval-guide/` 解压到 Agent 的技能目录。也可以直接复制 [源码目录](skills/autoeval-guide/)。从旧版本迁移时，请先备份对旧技能的本地修改，将旧版 `quantize-autoeval/` 和其他已安装的旧技能移出技能目录，再安装整包。

通过唯一入口 `$autoeval-guide` 说明目标。它按任务读取量化验收、误差诊断、AISBench 数据集接入、技术详设、AutoEval 开发或部署指南。跨模块任务的转入条件和所需证据见[交接说明](skills/autoeval-guide/references/handoffs.md)。

> 使用 $autoeval-guide 比较 FP16 与 INT4 的报告。精度损失超过 1 个百分点时，帮我定位掉点原因。

## 安装与送测

安装包包含指南、脚本、模板和样例，可将同一 ZIP 提交评测。已有发布流程仍可运行 `python scripts/evaluation_bundle.py <输出目录>` 生成内容相同的 `autoeval-guide-evaluation.zip`。两个命令使用仓库暂存区作为打包来源。

在仓库根目录重建安装包、校验内容并运行离线样例：

```sh
python scripts/skill_packages.py --build autoeval-guide
python scripts/skill_packages.py
python skills/autoeval-guide/references/quantize-autoeval/scripts/compare_pair.py skills/autoeval-guide/references/quantize-autoeval/examples/pair.json
```

样例中两侧准确率均为 75%，候选吞吐为基线的 1.25 倍。用真实报告做交付验收时，按[配对记录与复算](skills/autoeval-guide/references/quantize-autoeval/references/pair-record.md)核对样本、运行条件和业务门槛。
