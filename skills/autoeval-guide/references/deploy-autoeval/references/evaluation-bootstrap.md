# 跨环境恢复真实测评入口

基础 SQL 恢复模型、数据集、标准输入和外部榜单的目录信息。发起测评还要让目标平台读到 Full/Lite 样本清单对象、版本化 Profile、与目标模型服务对应的编译结果，并让目标执行节点读到题目、工具、评分器和依赖。以下使用 2026-11 Linux AMD64 快照，挂载表的路径左侧是新节点，右侧是该版本工具在**容器内**读取的位置。切换发布后以当次工具锁、Profile 和资源清单为准。

DeepSWE 若使用原生 Pier，按 [Pier x86 部署与验收](deepswe-pier-x86.md) 操作。下文的 DeepSWE 配置、SSH 模板和平台运行 ID 对应 AISBench/Harbor。

平台主机、生成模板的执行节点和运行预检的客户端各自按[部署入口](../guide.md)设置本机的 `SKILL`。以下 Python 工具取自对应版本的 `$SKILL/scripts`，SQL、清单和启动配置取自已校验的 `$KIT`。

## 按现象选择阶段

从第一项缺少的证据开始。已持有相应版本、绑定或回执时，直接进入下一个需要核对的阶段。仅做排查时读回现有状态；恢复或提交命令按本次授权执行。

| 当前问题 | 只需先读 | 本阶段核对什么 |
| --- | --- | --- |
| 任务菜单缺数据集、Profile 或 Full/Lite 清单 | [平台目录与对象](evaluation-catalog.md) | 目录记录、清单对象及摘要；只有离线包时先做文件核验 |
| SSH 节点缺题目、挂载或分片缓存 | [节点数据与挂载](evaluation-node-assets.md) | 选定数据集的路径、摘要和容器账号读权限。GPQA、MMMU-Pro 只取各自行；Harbor 资源检查用于 AutomationBench、DeepSWE |
| 服务或 SSH 资源选不到 | [模型和 SSH 绑定](evaluation-bindings.md) | 模型版本与目标服务是否匹配，SSH 指纹、资源 UUID 及验证结果 |
| 资源已登记但执行模板缺失或与镜像不匹配 | [执行模板](evaluation-templates.md) | 资源 UUID、Profile 版本、镜像 ID，以及各消费容器读到的模板摘要 |
| 模板已加载，预检仍报工具版本、锁文件或运行时导入错误 | [远程运行时](evaluation-runtime.md) | 对应执行器的解释器、工具提交、评分器和离线依赖 |
| 已有目标绑定、资源与清单，需要验证能否运行或回查原任务 | [编译、预检与回读](evaluation-acceptance.md) | 核对 compilation ID 和就绪结果；只做预检时止于此，已有运行按原标识回查 |
