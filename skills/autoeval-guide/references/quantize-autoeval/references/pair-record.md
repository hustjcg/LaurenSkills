# 配对记录与复算

[完整 JSON 示例](../examples/pair.json) 是可直接运行的合成样例。真实记录将 `evidence_type` 设为 `measurement`，按下述口径替换所有样本、摘要、测量值和证据引用。脚本只读取指定的本地 JSON；提交前由记录制作者回读原始证据并留存冻结清单。脚本核对清单内部的一致性，无法仅凭 JSON 判断设备实际加载了哪些文件。

| 字段 | 从哪里取得、怎样解释 |
| --- | --- |
| `schema_version`、`scope`、`model_revision` | 当前格式为整数 1。按实际样本范围选 `lite` 或 `full`，记录共同父模型的仓库和固定 revision。 |
| `holdout_ids`、`calibration_ids`、`tuning_ids` | 来自实际使用的三个样本清单。用带数据版本、split 的稳定 ID；跨 split 重复内容须先按内容摘要去重。确认未使用校准或调优样本时相应列表可为空。来源未知时先补证据。 |
| `expected_requests`、`thresholds` | 试跑前冻结测量窗口中的计划请求数和业务门槛。按需要选择下表中的规则，所有边界均含等号。未约定门槛时省略整个 thresholds，仅报告差值。 |
| 两侧的身份和溯源字段 | `weights_sha256` 来自产物权重清单，`loaded_weights_sha256` 来自部署端独立核验；`format` 与 `loaded_format` 分别为计划和实际格式。记录 `service_binding`、加载证据引用 `loading_evidence` 和同范围权重文件实际字节数 `weight_bytes`。候选另记父权重摘要、配方文件摘要和量化工具链版本。 |
| 两侧的条件摘要 | 分别从两侧实际冻结配置生成。精度协议含数据版本、有序样本、tokenizer、prompt、解码、裁判、分母和失败规则；硬件与运行时含 NPU 型号、卡数、引擎版本、并行度和共同引擎参数；负载含请求轨迹及输入摘要、长度上限、并发、预热、重复次数、测量窗口和聚合规则。把两侧允许变化的权重和量化格式单列。将每组字段按同一规范序列化为 UTF-8 后计算 SHA-256，并保留原文件。 |
| `accuracy` 与 `performance` 的引用 | 每侧每类任务各自记录平台返回的 `run_id`、`report_id` 和归档产物 `artifact`。四次独立任务须可分别查回；产物引用可以是内部对象 ID 或受控目录路径。 |
| `accuracy.cases` | 从逐条结果按冻结的 ID 对齐，取值为 correct、incorrect 或 missing。本版预定缺测计错，正确率分母为全部验收 ID。两侧都漏掉同一 ID 也会被拒绝。评分工具崩溃或归档缺失时先查任务原因，避免把整批未知结果填成 missing。 |
| `performance` 的计数与时间 | 从同一个非预热测量窗口取得 attempted、succeeded、成功请求的实际 output_tokens、墙钟 elapsed_s。吞吐为实际输出 token / 窗口秒数；报告同时显示失败数。要解释生成长度差异，保留每请求长度或原生 CSV。 |
| `ttft_p50_ms`、`tpot_p50_ms`、`peak_memory_gib` | 两侧显示首 token 延迟和每输出 token 延迟的 P50（毫秒），以及相同窗口内各设备峰值分配内存的最大值（GiB）。须使用相同定义、采样器和范围；没有测量值填 null，报告注明缺项。权重体积与运行内存分别记录。 |

运行 `python scripts/compare_pair.py <pair.json>`。标准输出为 JSON，可保存在实验目录。用 `accuracy_delta_pp` 看量化侧减原始侧的精度百分点差，用 `throughput_ratio` 看量化侧与原始侧的输出吞吐比。示例预期两侧均为 3/4，差 0 个百分点，吞吐从 20 到 25 token/s，倍数 1.25。

### 本轮采用哪些门槛

| 业务要求 | thresholds 中的字段 | 比较方式 |
| --- | --- | --- |
| 精度损失上限 | `max_accuracy_loss_pp` | 原始正确率减候选正确率，单位为百分点 |
| 输出吞吐收益下限 | `min_throughput_ratio` | 候选吞吐除以原始吞吐 |
| 首 token 或每输出 token 的延迟上限 | `max_ttft_p50_ms`、`max_tpot_p50_ms` | 候选 P50 毫秒数 |
| 延迟相对基线允许增加的毫秒数 | `max_ttft_increase_ms`、`max_tpot_increase_ms` | 候选 P50 减原始 P50 |
| 设备内存预算或允许增加的内存 | `max_peak_memory_gib`、`max_peak_memory_increase_gib` | 候选峰值或候选减原始峰值，单位为 GiB |

`threshold_results` 列出每个已配置门槛的观测值和判定；未设置的项只展示测量值。只提供原来两项门槛的记录仍按精度与吞吐评判。硬上限只需要候选侧观测值，增量上限需要两侧都有值。

记录可解析并可配对时进程返回 0。读取 `threshold_status` 获取总判定：已设门槛全部通过为 pass，有超限为 fail，未设门槛为 not_assessed。存在失败请求、基线吞吐为零或必需观测缺失时，总判定优先记为 incomplete，逐项结果仍会显示已知超限。未知门槛、权重绑定、血缘、样本或冻结条件有误时，进程返回 2 并解释原因。检查 evidence_type、scope 以及全部业务要求的覆盖情况后，再决定是否交付候选。
