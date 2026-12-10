# KDA 状态诊断与 MX 块尺度实验

## GLM-5.3-Flash 的观测点

先锁定模型、推理后端及 kernel 的 revision，读取实际 checkpoint 的键名、排除量化列表、模块树与融合映射。公开的 Transformers 实现将遗忘门两级投影放在 `forget_gate.f_a_proj`、`forget_gate.f_b_proj`，模型配置可使用较扁平的名称。融合 QKV 的后端需要从实际布局识别 K、V 切片。用对应来源的 BF16 权重建立对照，记录 tokenizer、配置和权重来源。 [Z.ai BF16 模型卡](https://huggingface.co/zai-org/GLM-5.3-Flash-BF16) · [模型配置](https://huggingface.co/zai-org/GLM-5.3-Flash/blob/main/config.json) · [Transformers GLM 实现](https://github.com/huggingface/transformers/blob/main/src/transformers/models/glm5_next/modeling_glm5_next.py)

| 注入点 | 配对观测 |
| --- | --- |
| `k_proj` | 投影输出、卷积后及 L2 归一化后的 `k`、更新前的状态读出与写入增量 |
| `v_proj` | 投影输出、卷积后的 `v`、写入残差 `v - S_decay.T @ k` 和写入增量 |
| `f_a_proj`、`f_b_proj` | 逐级输出、遗忘门 `g`、实际乘数 `alpha = exp(g)`、遗忘后的状态 `S_decay` |
| `b_proj` | sigmoid 前值、`beta`、写入残差的缩放与写入增量 |
| `q_proj`、输出门与 `o_proj` | 状态读出、门控前后、投影后输出与 logits。固定其余输入时，换 `q` 只影响当前读出，可用作状态路径的对照 |

对每头计算 `S_decay = alpha[:, None] * S_prev`、`r = v - S_decay.T @ k`、`write = outer(k, beta * r)`、`S_next = S_decay + write`、`o = S_next.T @ q`。`q`、`k` 表示 kernel 实际使用的向量，包含该实现的归一化和 query 缩放。公开回退递推在 FP32 中计算，记录目标 kernel 的累加和状态缓存 dtype。卷积状态与 KDA 递推状态分别捕获。 [Kimi Linear §3 式 (1)](https://arxiv.org/html/2510.26692v1#S3) · [Transformers GLM 实现](https://github.com/huggingface/transformers/blob/main/src/transformers/models/glm5_next/modeling_glm5_next.py)

## 把当前注入与累积状态分开

1. **投影重放。** 固定同一浮点隐藏输入、mask、卷积历史，只针对一层一投影比较浮点、仅权重 QDQ、仅输入激活 QDQ、权重及激活 QDQ。对 `f_b_proj` 使用浮点 `f_a_proj` 输出做局部实验，再补做 `f_a_proj`、`f_b_proj` 联合消融。检查卷积、归一化和门函数前后的误差变化。记录幅度稳定的区域和接近门边界的区域。
2. **单步状态重放。** 用同一浮点 `S_prev`、同一卷积状态及固定 token，全部使用同一个递推实现，替换一次投影的结果或 `k`、`v`、`g`、`beta`、`q` 中一个输入。计算 `S_decay`、写入增量、`S_next`、读出和 block 输出的差值。清除或重置 cache 并复制状态后再重放，避免原地写污染。可在一个位置注入扰动后恢复浮点输入并续跑，观察扰动跨步保留的长度。
3. **固定 token 序列的状态滚动。** 每次只在起点复制相同的状态，此后让浮点和候选各自携带递推状态，沿同一 token 序列前进。纯状态实验重放同一组浮点块输入和卷积历史。全模型 teacher forcing 可以使用同一 token 序列做第二层验证，此时上游隐藏状态与卷积状态也会变化。按短、中、长上下文及 chunk 边界记录误差曲线，区分 prefill 和单 token decode。
4. **缓存精度与算子对照。** 在浮点投影下单独模拟状态存取 QDQ。比较部署 kernel 与参考递推时固定投影结果、量化码及尺度、初始状态、mask、输出 dtype 和序列切分，先测浮点实现间的差值，再测同一量化语义下的差值。上报首次分歧的步、张量和形状。导出、装载和执行都验证过才归因为 runtime，能进一步定位到累加精度、布局或舍入时再报告该机制。
5. **自由生成复核。** 同一提示、解码设定与样本集进行配对测评，报告首次 token 分歧位置和任务分差。分歧后每个模型在不同 token 历史上运行，用任务指标评价。位置对齐的状态因果比较使用固定 token 实验。

可用精确分解检查滚动误差。在固定输入流和同一递推实现下，用 `F_Q`、`F_FP` 表示候选与浮点的当步状态更新。候选递推对历史状态的线性变换为 `A_Q = (I - beta_Q * outer(k_Q, k_Q)) @ diag(alpha_Q)`。滚动误差可计算为

```text
local_t   = F_Q(S_FP_prev) - F_FP(S_FP_prev)
history_t = F_Q(S_Q_prev)  - F_Q(S_FP_prev) = A_Q @ (S_Q_prev - S_FP_prev)
delta_t   = local_t + history_t
```

状态读写 QDQ、截断或算子差异会让最后的矩阵形式多出残差，此时保留函数差值定义。保存向量/矩阵差值或其范数与内积，范数之间直接相加会忽略相互抵消。按样本与头记录状态绝对 L2、带分母的相对 L2、读出误差 p95 及最大值，核对状态近零时的分母，保留首个分歧的 token 位置。若只看到长上下文差异，优先做单次注入/传播和 chunk 对照，再依据配对实验定位门或投影。

## 从结果到混合精度候选

以全浮点、当前量化为锚点。在排名靠前的模块上做“全浮点中单独量化”和“当前量化中单独恢复浮点”两类实验，分别估计注入损害和恢复收益。先测过 `f_a_proj`、`f_b_proj` 的单项收益再联测，比较联合恢复是否超过单项收益之和。模块恢复只有在固定 token 与独立小样本任务指标均改善、部署时满足成本上限后才成为 BF16 候选。其余模块的 W8A8 也以已支持的导出和 kernel 实测为准。若后端把多个投影合成一条量化路径，候选粒度以可独立切换的单元为准。

## MXFP8 与 MXFP4

OCP MX 的典型浮点格式为 32 元素共享指数块。MXFP8 支持 E4M3 或 E5M2，MXFP4 为 E2M1，指数尺度在 v1.0 称 E8M0、v1.1 称 UE8M0。固定块轴、元素格式、尺度编码、舍入和饱和规则后再比较尺度算法。分块时记录转置前后的 axis、最后一块补齐以及 nibble 排列。 [OCP MX v1.0 §5–6](https://www.opencompute.org/documents/ocp-microscaling-formats-mx-v1-0-spec-final-pdf) · [OCP MX v1.1 §5–6](https://www.opencompute.org/documents/ocp-microxcaling-mx-specification-v1-1-0/#page=2) · [Microscaling Data Formats for Deep Learning](https://arxiv.org/abs/2310.10537)

- **MXFP8 `mse_round` 权重量化。** ModelSlim 对每块的 `absmax` 求 floor 和 ceil 共享指数候选，然后分别 QDQ，选块内 MSE 更低的有效候选，平局沿用 floor。记录 ceil 选中率、饱和率和 MSE 改变量，再在同一激活和数据划分上比较层输出与任务质量。ModelSlim 文档将实现注册为 `mxfp8_per_block_sym` 权重量化，激活量化方法需独立固定。 [ModelSlim MSE_Round 实现](https://github.com/Ascend/msmodelslim/blob/97e8bb8dae19e86e8442d15d67434458e2d66780/msmodelslim/core/quantizer/impl/mse_round.py)
- **MXFP4 `ceil_x` 权重量化。** 用 `m = max(abs(w))` 和正除数 `c` 计算 `s = ceil(log2(m/c))` 选择共享指数，实际运行以版本中的零块保护、偏移和指数裁剪为准。理想有限正值且指数未裁剪时，缩放后最大值落在区间 `(c/2, c]`，E2M1 的有限最大幅度为 6。实现在所引 revision 中默认除数为 7.25，仍可能饱和。对 floor/minmax、支持的固定 `c` 与可选的 MSE 搜索逐项做对照，观察大值饱和改善是否伴随小值归零或误差变大。文档中可选搜索用整个搜索权重范围的重构误差选择除数，块仍各自编码尺度。 [ModelSlim Ceil_X 实现](https://github.com/Ascend/msmodelslim/blob/97e8bb8dae19e86e8442d15d67434458e2d66780/msmodelslim/core/quantizer/impl/ceil_x.py#L59-L125)
- **分开统计块最大值与其余元素。** 记录块 max/RMS、饱和率、非零变零率、块最大值与其余元素各自的误差，聚合至层与通道后再挑尺度实验。MX+ 论文对块最大值的分析给出这个对照的依据。块级 MSE 的改善要用固定输入的层重放和留出任务验证。 [MX+ §3](https://doi.org/10.1145/3725843.3756118)

最小一致性样本应包含全零块、单个极大值、共享指数的整数边界、元素舍入中点、尾块、正负极值与可用指数边界。逐项核对模拟 QDQ、导出的 code/scale、解包反量化和目标 matmul 输出。确认 `mse_round`、`ceil_x` 在所用版本和权重侧受支持后才生成相应配置。若部署走不同的激活动态量化或双尺度，单列其算子参数与验证结果。延迟用真实 kernel、固定设备与相同负载测量，单列伪量化脚本耗时。
