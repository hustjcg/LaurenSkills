# 真实执行与平台操作

开始前确认用户已授权的环境、服务、数据和操作。部署、登记服务或提交任务前，由发起人核对预计变更、执行身份及权限范围，已有授权覆盖这些操作时可继续。权限不足或平台返回未认证、拒绝访问时，停止对应操作和依赖它的后续提交，向用户报告缺项。

使用平台或执行环境提供的凭据引用及完成任务所需的最小权限。凭据值仅由运行环境使用，禁止写入提示词、命令参数、日志、配对记录和分享产物。交接时遵循 [SKILL.md 的脱敏规则](../SKILL.md#选择执行范围)。

## 生成候选权重

1. 先在 [msModelSlim 模型矩阵](https://github.com/Ascend/msmodelslim/blob/master/docs/zh/knowledge_base/model/README.md)和 [vLLM Ascend 量化指南](https://docs.vllm.ai/projects/ascend/en/main/user_guide/feature_guide/quantization.html)核对模型架构、NPU、量化格式和推理后端。把实际采用的提交或发布版本写入清单。W8A8 仅适用于已核实支持的组合。
2. 固定模型仓库及 revision、权重分片清单、tokenizer、校准样本 ID 和配方摘要。可按相对文件名排序，逐个计算权重文件 SHA-256，再计算这份清单的 SHA-256；两侧采用相同算法和文件范围。区分原始、量化和实际加载的摘要。
3. 脚本调用以所用版本的 `msmodelslim quant --help` 为准。下例来自 [Ascend 量化 skill](https://github.com/Ascend/msagent/blob/9ffb1c767b3147cd6e4c5525143ee602dd0438e4/skills/quantizer/quant-tuning-quantize/SKILL.md)。先设置各变量，使用本次授权的 NPU 和新输出目录。完成后检查退出状态、量化配置和权重分片，再用目标推理引擎实际加载。

```bash
msmodelslim quant --model_path "$MODEL_PATH" --save_path "$WORKDIR/round_1/quantized" \
  --device "$NPU_DEVICE" --model_type "$MODEL_TYPE" --config_path "$PRACTICE_YAML" \
  --trust_remote_code False
```

需要筛选多个候选时，可以固定 [Ascend 快速精度评测脚本](https://github.com/Ascend/msagent/blob/9ffb1c767b3147cd6e4c5525143ee602dd0438e4/skills/quantizer/quant-tuning-evaluate/scripts/run_evaluation.py)、msModelSlim 和配套的 msmodelslim-tools-common 版本。核对返回的 `ok` 与 `evaluate_result`，分别记录各轮配置和样本。自动调优只使用调优集；在独立验收集揭晓后继续选型需重新准备独立验收集。

## 配对运行 AutoEval

- **服务**　在「管理模型服务」登记或选择原始与量化服务，保存平台绑定 ID、远端模型名和装载证据。模型服务提供推理，所选 SSH 节点运行 AISBench 客户端。分别从执行侧做连接检测。[平台服务接入](https://github.com/AISBench/autoeval-platform/blob/83bd47ab9eb6f37eb99e7d0a0e526bb90194f5bc/docs/performance-evaluation.md)
- **精度**　选择同一数据版本、Full/Lite 清单和评分配置，逐侧执行。回读每个样本的预测及判分，按预先约定处理缺测。保留原始样本和报告地址。[任务管理](https://github.com/AISBench/autoeval-platform/blob/83bd47ab9eb6f37eb99e7d0a0e526bb90194f5bc/docs/unified-evaluation-tasks.md)
- **性能**　在「控制台 → 性能测评」选普通推理，固定引擎、并行策略、卡型卡数、请求轨迹、并发、目标输入长度、最大输出长度和预热。逐侧预检并提交，回读完整原生结果，核对成功数、实际生成 token、测量窗口和延迟统计口径。峰值设备内存取相同采样范围和方法。[平台作业与原始结果](https://github.com/AISBench/autoeval-platform/blob/83bd47ab9eb6f37eb99e7d0a0e526bb90194f5bc/docs/performance-evaluation.md)
- **交接**　把四个任务及报告标识写入配对记录，使用脱敏产物引用。单侧失败时保留可用结果、脱敏后的错误摘要和任务标识，明确恢复所需环节后再续跑。

### 提交回执未知

若提交超时或连接中断，记录已提交的侧别、任务类型、请求标识、时间范围和已完成侧的报告引用。用现有请求标识或平台任务列表回读；已找到原任务时继续跟踪并复用其结果。只有明确确认原任务未创建，才在原授权和预算内重试该次提交。无法确定时保留待确认状态，交付已知结果及待回读项。
