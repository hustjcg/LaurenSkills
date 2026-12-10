# 执行节点的数据与挂载

用将由平台通过 SSH 登录的账号执行。`ASSETS` 设为本次经过哈希核验、已解包的绝对路径；`REPO` 指向同版本的平台源码。镜像导入和标签/ID 核对见[镜像手册](obs-images.md)。目标不通外网时，在中转机下载镜像包、只读数据包及发布包，校验后带入。

解包使用**私有父目录、新的发行目录**。在 `umask 077` 下解包曾使容器中的不同 UID 无权打开文件。`PRIVATE` 是目标 SSH 用户所有的私有父目录，`DATA_ARCHIVE` 为已核验、目录结构与下表一致的 gzip 压缩包。先查看 `tar -tzf "$DATA_ARCHIVE"`；若发布为多个独立包，分别使用发布清单列出的解包位置和格式。

~~~bash
set -euo pipefail
install -d -m 0700 "$PRIVATE"
mkdir -m 0755 "$ASSETS"      # ASSETS 直接位于 PRIVATE 下；必须是新的目录
(umask 022; tar --no-same-owner -xzpf "$DATA_ARCHIVE" -C "$ASSETS")
~~~

未压缩的 tar 改用 `-xpf`。只读数据子目录通常为 0755，题目数据文件为 0644；私有父目录 0700 限制宿主上的遍历。`-p` 保留归档内权限，归档本身过严时只修正本次解包的题目目录、数据文件和应可执行的脚本。在模板对应容器的实际 UID 下打开一份真实文件验证；宿主可读与容器可读需分别检查。平台配置、密钥及运行状态文件保持私有。

| 数据集 | 本次快照的只读资源与容器路径 | 核对点 |
| --- | --- | --- |
| GPQA | `$ASSETS/gpqa` → `/benchmark/ais_bench/datasets/gpqa` | `gpqa_diamond.csv` 是完整 Diamond 数据，198 项；用发布的 `backend/tool-locks/gpqa-source.json` 验 CSV。按固定提交单独取源时还要核对 ZIP 和许可文件。 |
| MMMU-Pro | `$ASSETS/mmmu` → `/benchmark/ais_bench/datasets/mmmu_pro` | `MMMU_Pro_10c.tsv` 为 1,730 项、140,919,931 字节，图像随文件提供；核对数据包摘要。执行镜像使用 `031a793` 系列的工具和评分器。源机快照已用断网的新容器，仅挂该 TSV，实际加载全部 1,730 条并获取 content 与 answer。原挂载 `/home/yanhe/agent_deps` 可从本组合的模板省去。此次检查为只读根镜像设置了 `BFCL_PROJECT_ROOT=/tmp`；新节点若报 BFCL 缓存目录无写权限，在派生镜像中将此变量设为可写的 `/tmp`。 |
| AutomationBench | `$ASSETS/automationbench/tasks` → `/home/chenluwen/autoeval-automationbench-acceptance-20261116/tasks-public` | 右侧为快照编译所用的容器路径；保留 `_runtime` 和原生文件布局，核对 600 个任务。其他标准输入若锁了不同路径，调整挂载目标并重新预检。 |
| DeepSWE | `$ASSETS/deepswe/tasks` → `/data/deep-swe/tasks`，`$ASSETS/wheelhouse` → `/acceptance/deepswe-lite-wheelhouse-20261120` | 固定提交 `0b9fabbb63b9104d678fe965e1632f2dd9eaa2ea` 共 113 个任务，Lite 样本为 `abs-module-cache-flags`。保留 Git 原始 LF；`deploy/executors/deepswe/install-deepswe-tasks.sh` 包含验证脚本及补丁哈希。wheelhouse 对应 Python 3.12、MiniSwe 2.4.6，含 `requirements.lock`、wheels 和 `sha256sums`。 |

按本次所选数据集执行对应检查，所需变量均指向当前执行节点的已核验资源。

**GPQA**

~~~bash
set -euo pipefail
test "$(sha256sum "$ASSETS/gpqa/gpqa_diamond.csv" | cut -d' ' -f1)" = \
  "$(jq -er .csv_sha256 "$REPO/backend/tool-locks/gpqa-source.json")"
~~~

**MMMU-Pro**

~~~bash
set -euo pipefail
test "$(wc -c < "$ASSETS/mmmu/MMMU_Pro_10c.tsv")" -eq 140919931
~~~

**AutomationBench**

~~~bash
set -euo pipefail
test -d "$ASSETS/automationbench/tasks/_runtime"
~~~

**DeepSWE**

~~~bash
set -euo pipefail
test "$(find "$ASSETS/deepswe/tasks" -mindepth 1 -maxdepth 1 -type d | wc -l)" -eq 113
(cd "$ASSETS/wheelhouse" && echo '5365624582ff0bd98eb8ccf3b5ef91479df349f8f90173c28b87f1b1919c209e  sha256sums' | sha256sum -c - && sha256sum --quiet -c sha256sums)
~~~

## Harbor 分片（仅 AutomationBench、DeepSWE）

Harbor 额外需要 `$ASSETS/rootless/bin/{autoeval-rootless-docker,autoeval-rootless-docker-seeded}` 和同级 `docker/`、`docker-rootless-extras/` 程序目录。SSH 账号需要运行宿主 Docker、SFTP、`/usr/bin/python3`，能创建自有的工作目录和 `/var/tmp/autoeval-harbor-job-<UUID>`。检查目标用户的从属 UID/GID 段、`newuidmap` 和 `newgidmap`，宿主须支持非特权用户命名空间、RootlessKit 所需网络以及私有 Docker 数据目录空间。核实 Docker 地址池可用容量，生成[执行模板](evaluation-templates.md)时按实际值传入。

在目标执行账号下检查 `id -u`、`id -g`、镜像内的 `getent passwd`/`getent group` 以及挂载读权限；根用户能列目录并不能证明分片账号能打开题目、读取 `_runtime` 或写 trial。Harbor 通过 helper 为每个分片创建私有 daemon，用同一路径共享任务目录；不复制旧 socket、daemon 数据或源机用户身份。若预置镜像缺目标用户或 Agent 阶段允许的模型源不同，用 `deploy/executors/harbor/Dockerfile.r13-runner` 按 `docs/deepswe-task-deployment.md` 同步准备固定基镜像并传 `RUNNER_UID`、`RUNNER_GID` 和需要的 `DEEPSWE_MODEL_ORIGIN` 重新构建，记录新 ID。`AE_DEEPSWE_MODEL_ORIGIN` 须匹配模型或预算网关的实际 HTTPS origin。

在使用 Harbor 的执行节点，从已核验标签生成未压缩的 Docker tar。下面两个例子对应 AutomationBench 和固定的 DeepSWE Lite 样本，各按需执行。已有文件先与发布清单核对；原子发布或保留旧发行目录，避免改写在途分片正在使用的文件。

~~~bash
set -euo pipefail
mkdir -p "$ASSETS/cache"
save_cache() (
  tag=$1 expected=$2 dest=$3
  test "$(docker image inspect --format '{{.Id}}' "$tag")" = "$expected"
  test ! -e "$dest"
  tmp=$(mktemp "$ASSETS/cache/.image-XXXXXXXX")
  trap 'rm -f "$tmp"' EXIT
  docker save -o "$tmp" "$tag"
  chmod 0644 "$tmp"
  ln "$tmp" "$dest"
)
save_cache harbor-automationbench:e45f2f2ac0d7e2215205fa44 \
  sha256:086c2b1898ad38faa5420a29046e8430c285e2fae35bdea3977b5fc5b6afa779 \
  "$ASSETS/cache/automationbench-base.tar"
save_cache public.ecr.aws/d3j8x8q7/swe-bench-202605:kh75679ajj3b8dtd7se3h7z0a1833y6r-v1.1 \
  sha256:85f743fa1c3b772abbac100056350657e771a10196c31512f68fc4dc114c19cd \
  "$ASSETS/cache/deepswe-85f743fa1c3b.tar"
~~~

`cache/docker-cli` 是可执行文件，挂到 `/opt/autoeval-r13/bin/docker`。模板挂上对应的 `/opt/autoeval-cache/*.tar`，包装器才会在使用时把镜像导入该分片的 daemon。DeepSWE 全量需要为选中的其余样本在实际分片供应相应标签/ID；当前 Lite 包装器只处理一个 DeepSWE 标签。逐个核实后才开放相应范围。
