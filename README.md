# 模型量化与评测工程

[quantize-autoeval](skills/quantize-autoeval/SKILL.md) 是安装和提测的唯一入口。它按任务选择量化验收、误差诊断、AISBench 数据集接入、技术详设、AutoEval 开发或部署恢复指南。完整实现、脚本和样例随入口一起分发。

## 提测方式

| 测评 | 提交对象 | 核对内容 |
| --- | --- | --- |
| 安全测评 | 从同一提交构建的完整 `quantize-autoeval.zip` | 整个目录，包括所有参考文件、可执行脚本、模板及夹具。记录提交 SHA 和扫描结果。 |
| 质量测评 | `skills/quantize-autoeval/SKILL.md` 作为唯一调用入口，同一份包作为运行环境 | 按[主入口质量测评](skills/quantize-autoeval/tests/isolated-evaluation.md#主入口质量测评)分别记录触发、指南选择和任务完成情况，用同一批题对比读取量、token 和耗时。 |

从已检出的提交构建送测包。脚本读取 Git 暂存区；本地验证未提交的改动时，先暂存本次需要入包的文件。在仓库根目录执行：

```sh
python scripts/skill_packages.py --build quantize-autoeval --output-dir dist/evaluation
```

取生成的 `dist/evaluation/quantize-autoeval.zip`。包内只有一个顶层目录和一个 `SKILL.md`。平台从源码读取时直接选择 `skills/quantize-autoeval/`。手工安装也可将该目录复制到 `.agents/skills/`；从旧布局升级时检查并移除之前单独安装的模块，以免重复触发。

安全扫描覆盖完整包。质量测评从短入口按需读取一条任务路径，默认使用随包样例；无需遍历全部参考、下载模型或启动平台。若整包扫描达到平台的 1 小时上限，记录超时阶段和未完成项，按相同提交复核。发布包同步遵循 [仓库协作规则](AGENTS.md)。

## 离线示例

```sh
python skills/quantize-autoeval/scripts/compare_pair.py skills/quantize-autoeval/examples/pair.json
```

示例中两侧准确率均为 75%，候选的吞吐为基线的 1.25 倍。合成样本用于校验计算和门槛判定，真实交付仍需可追溯的实测证据。详见[配对记录与复算](skills/quantize-autoeval/references/pair-record.md)。
