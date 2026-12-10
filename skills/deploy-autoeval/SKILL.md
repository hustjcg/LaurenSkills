---
name: deploy-autoeval
description: 发布、安装、升级、恢复单团队 AutoEval 测评平台，或验收已有环境。支持发布 OBS 镜像、制作离线升级包、Linux 内网部署、Windows 本地部署、启动与验收。修改平台源码、实现 AISBench 数据集接入或只写技术详设时不触发。
metadata:
  author: "chenluwen"
  category: "Software Development"
  version: "1.0.1"
---

# 部署 AutoEval

根据目标发布包或运行中的实例选择运维流程。核对线上 Alembic revision 以判断升级前提属于部署检查。修改调度重试或迁移源码、整理代码 PR 交给 develop-autoeval，接入新的 AISBench 文本数据集交给 aisbench-dataset-onboarding，只写技术详设交给 detailed-design。仅要部署计划或检查时，只做相应的只读步骤。

## 按需读取手册

先依据用户目标和可取得的只读证据判断发布、首装、升级、验收或恢复。每次只打开命中场景的手册，再定位本次步骤。

手册中的 `$SKILL` 指向当前主机上 **deploy-autoeval 的 SKILL.md 所在目录**。仓库安装和独立 ZIP 解包都以这个文件定位。需要运行包内脚本时，在该主机的 Bash 中把 `SKILL` 设为这个目录，再执行以下检查。切换到另一台主机时，使用该机上与发布版本匹配的 Skill 副本。平台源码用 `$REPO`，测评资源包用 `$KIT`。

```bash
set -eu
SKILL=$(realpath -e -- "${SKILL:?请设置为 deploy-autoeval 的 SKILL.md 所在目录}")
test -r "$SKILL/SKILL.md"
test -d "$SKILL/scripts"
```

| 手册 | 读取条件 | 可跳过的场景 |
| --- | --- | --- |
| [平台发布](references/platform-release.md) | 按 main 发布镜像、制作跨环境升级包或应用该包。只出 OBS 包时，以回读完整 ZIP 并校验为交付终点。 | 日常健康检查、单独的 Windows 本地启动 |
| [内网部署](references/intranet.md) | Linux 内网单机安装、适配配置或核对该环境的启动故障。 | 只发包、Windows 本地操作 |
| [Windows 部署](references/windows.md) | Windows 工作站首次启动、升级或定位本地部署故障。 | Linux 部署、只发包 |
| [验收与恢复](references/acceptance-recovery.md) | 请求环境验收、升级或恢复时，读取相应的健康检查、停写备份或回滚章节。 | 只构建或回读发布包、无需验收的首次启动说明 |
| [OBS 镜像](references/obs-images.md) | 需要从 OBS 复用归档 AMD64 镜像，并在实际使用的 Docker 引擎中导入或核验。 | 镜像已经核验且无需重新导入、无 OBS 镜像环节 |
| [测评资源](references/evaluation-bootstrap.md) | 跨环境迁入测评资源、任务选项缺失，或需要准备及验证真实测评入口。 | 仅核对平台健康或发布包 |
| [Pier 手册](references/deepswe-pier-x86.md) | 已确认执行器是 Linux x86_64 原生 Pier，且任务涉及 DeepSWE 运行或诊断。 | 其他执行器、只看平台状态 |
| [历史复现](references/new-environment-upgrade.md) | 复现 347b335 的部署与 DeepSWE Lite 流程。 | 其他版本及日常故障排查 |

1. 在源码目录运行 `git rev-parse --show-toplevel`、`git status --short`、`git rev-parse HEAD`。读取本次版本的 AGENTS.md、README.md、backend/README.md，确认 frontend、backend、deploy/intranet 都来自同一源码。工作区有未提交修改时，区分“指定提交”和“包含本地改动的快照”；缺少版本选择且差异影响发布时先确认。保留原工作区。
2. 从当次任务或受保护部署清单确定目标、既有 Compose 项目/卷、访问路径、允许写入范围、发布源及恢复位置。历史验收记录仅供复现。发现现有服务先取证，再选择首次安装、同工作空间升级或隔离演练。缺目标时仍可完成离线包准备。身份模式、OAuth 回调、管理员引导和凭据按所选提交的 backend/README.md 与目标配置核对。
3. Linux 服务器按[内网单机发布](references/intranet.md)执行。Windows 开发工作站按[本地部署](references/windows.md)执行。升级或迁移先读[验收与恢复](references/acceptance-recovery.md)的停写与备份步骤。所有命令从手册注明的目录运行，匹配目标发布版本。配置、对象和密钥留在受保护位置。
4. 跨环境安装、任务选项缺失或需要真实测评时，按[跨环境测评资源](references/evaluation-bootstrap.md)逐层取证。先核对目标机的配置、模型和 SSH 资源绑定，记录缺项及配置来源。再核对所选数据集的版本化 Profile、Full/Lite 清单、S3 实物和节点挂载，记录清单位置及首个差异。需要恢复入口时，按手册导入所缺资源、注册绑定并准备挂载。前置条件齐备后，在执行授权内重新编译，让目标 Worker 对同一资源和任务预检，记录作业 ID 和就绪结果。缺项时写明阻塞位置和继续条件。只有离线清单证据时，Worker 预检标为未验证。逐数据集保留结论。
5. 任务包含验收时，按[验收与恢复](references/acceptance-recovery.md)检查用户指定的层，分别记录目标环境与隔离环境证据。真实测评或探测须在本次授权内使用指定的模型、资源、样本和费用策略。遇请求结果未知时保留原运行。
6. 交付版本、入口、各层验收结果及恢复位置。说明当前可使用哪些能力，列出失败或未验项的直接原因。

## 可判定产物

仅做方案、只读检查，或目标执行环境不可用时，交付记录首行标 `dry-run`。只做可用的只读核对，允许在本地草稿记录计划命令。为每个拟执行步骤列明目标、前置条件、预期观察和停止条件。未观察到的层标为未验证。隔离评测使用[固定状态与判据](tests/isolated-evaluation.md)。

| 记录 | 本次填写 |
| --- | --- |
| 版本标识 | 源码 SHA、实际镜像标识与数据库 revision。无法取得的值注明来源限制。 |
| 执行清单 | 实际命令或操作、工作目录或目标、退出码或回执；敏感值脱敏。 |
| 分层验收 | 包与镜像、服务健康、Worker 预检、样本与报告。逐层标通过、未通过或未验证并附证据；超出委托范围的层注明按范围跳过。 |
| 未完成项 | 缺少的输入、权限或环境，受影响的结论及恢复条件。 |

## 失败与降级

| 情形 | 处理与停止条件 |
| --- | --- |
| 前置检查失败 | 主机状态不明时先回读服务、Compose 项目和卷。存在或无法排除已有数据时，按已有环境核对备份和版本前提，前提未满足时暂停迁移。 |
| 权限不足 | 缺目标主机或 OBS 权限时保留包清单与待执行步骤，不切换身份绕过。 |
| 状态不确定 | 迁移或测评回执未知时按原 revision、run_id 查日志和状态，确认前不重放。 |
| 外部依赖不可达 | OBS、模型或执行节点不可达时记录端点类别和受影响验收层，不用本地健康检查代替。 |
