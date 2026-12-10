# 生成与部署执行模板

`$SKILL/scripts/render_evaluation_resources.py` 在**目标 Linux 执行节点**运行，需要 Python 3 和 Docker。一个 SSH 资源的 `executors` 每个工具家族只容纳一个镜像/提交。快照中 GPQA 和 MMMU-Pro 均属 `aisbench`，但工具提交不同；在同一主机登记两个不同 `binding_key` 的资源，各自生成一份。DeepSWE 与 AutomationBench 使用相同版本 Harbor 时可在同一项挂两套资源。脚本只生成一个新资源片段，不含凭据，也不会写配置或拉取镜像。

1. 从已校验的镜像清单取目标执行镜像 ID。GPQA 使用 `autoeval/r13-aisbench:525ed17-locked`，MMMU-Pro 使用 `autoeval/r13-aisbench:031a793-locked`，Harbor 使用 `autoeval/harbor-runner:main-f4d0ea9` 或已在新节点校验的重建镜像。镜像内 `git -C /benchmark rev-parse HEAD` 必须与目标 Profile 的完整 `tool.revision` 一致；在同一镜像和执行账号下比较 `sha256sum /benchmark/<scorer_reference>` 与 `scorer_sha256`。
2. 准备此节点上常驻的规划容器，使用包含 Python、固定适配器及规划依赖的发布镜像，命名为本目标独有的 `ANCHOR_NAME`。首次安装且镜像包含这些依赖时可用下面的独立容器。重用已有容器时先检查运行状态和镜像 ID。锚定的规划容器与平台为每个测评创建的分片分别校验。

~~~bash
set -euo pipefail
# ANCHOR_IMAGE 为已在此节点检查的本地镜像 ID；首次创建，已有同名容器不覆盖。
docker run -d --pull never --restart unless-stopped --name "$ANCHOR_NAME" \
  --entrypoint python3 "$ANCHOR_IMAGE" -c 'import time; time.sleep(10**8)'
docker exec "$ANCHOR_NAME" sh -ec 'python3 --version; git --version; command -v autoeval-adaptor; test -w /tmp'
~~~

3. 在节点运行下例，每次选一个资源 UUID。`PROFILE_REVISION` 来自目标刚核验的 Profile；`EXEC_IMAGE_ID` 来自已核验清单。按需改为 `mmmu-pro`、`automationbench`、`deepswe` 或 `automationbench deepswe`。Harbor 调用再传 `--harbor-network-capacity "$NETWORK_CAPACITY"`。输出目录为本次新建的私有发行目录。

~~~bash
set -euo pipefail
umask 077
fragments=$(mktemp -d)
python3 "$SKILL/scripts/render_evaluation_resources.py" \
  gpqa --resource-id "$SSH_ID" --assets "$ASSETS" --planning-container "$ANCHOR_NAME" \
  --revision "$PROFILE_REVISION" --image-id "$EXEC_IMAGE_ID" > "$fragments/$SSH_ID.json"
~~~

脚本从当前 Docker 引擎读取规划容器完整 `Id` 和 `Image`，用禁网临时容器按分片身份打开只读数据、缓存和依赖，核对镜像里的实际 Git 提交。出现 PermissionError 时先检查数据目录能否遍历、挂载文件是否对容器用户可读。复制**成功生成且非空**的片段到平台受保护的发布目录。多节点使用不同文件名；在目标平台合并并拒绝重复 UUID。例如首次部署在新目录中执行 `jq -es 'if ([.[]|keys[]] | length == (unique|length)) then add else error("duplicate resource UUID") end' fragments/*.json > planning-containers.json`。升级时纳入应保留的既有资源，备份原配置；原地换镜像先处理对应在途任务。受保护文件提供给 API、planning worker 和 planning-execution worker。为实际消费配置的每个容器设置相同的 `AE_PLANNING_CONTAINER_CONFIG` **容器内文件路径**、只读挂载、可读权限；用 `sha256sum` 比较容器内文件摘要。随发布重建/重载消费进程。缺模板、路径不存在、Git/scorer 不符时，修正目标资源并重新预检。
