# 远程运行时与离线依赖

平台侧参照 `backend/src/autoeval/planning/planning_transport.py`。发布容器须能读取 `runtime_files()` 使用的源码和相对位置的 `tool-locks/planner-package.json`；对只安装 wheel 的镜像实际执行下面的读取及哈希核验。规划包由同版后端按 `backend/uv.lock` 安装，`PlanningRemoteContainer` 通过 SSH 在容器里写入控制脚本、已核验的 Planner 包及其发行元数据，逐文件读回哈希。目标机仅安装宿主 Python 不会给分片安装 AISBench、Adaptor、Harbor 及其依赖。适配器须已在执行镜像或明确的只读依赖目录内，`python3`、`autoeval-adaptor` 和所选 `python_executable` 必须能加载它。

在实际 API 和两个规划/执行 worker 的**发布容器**内运行：

~~~bash
python - <<'PY'
from autoeval.planning.planning_transport import execution_template, runtime_files
from autoeval_runtime.planning_runtime import PLANNER_REVISION, installed_revision
files = runtime_files()
assert files["planning_runtime.py"] and files["planner-package.json"]
assert installed_revision("autoeval-task-planner") == PLANNER_REVISION
assert callable(execution_template)
print("控制脚本、锁文件和固定 Planner 可用")
PY
~~~

在执行节点对所选 `EXEC_IMAGE_ID` 运行，使用与平台一致的 `python3`。Harbor 另用 `/acceptance/runtime/bin/python`（本快照的兼容入口）或实际编译的解释器导入 `harbor.models.job.config`。发现 `/home/<旧账户>/…`、可执行文件依赖写入运行容器的临时目录、缺 `direct_url.json` 或 `git … HEAD` 不符时，使用同版离线 wheelhouse/固定 Git checkout 在发行镜像中安装依赖，保留真实来源记录，再执行模板检查。

~~~bash
docker run --rm --pull=never --network none --entrypoint sh "$EXEC_IMAGE_ID" -ec '
  command -v autoeval-adaptor
  python3 -c "import importlib.metadata as m,json,sys; import autoeval_adaptor; print(sys.executable); print(json.loads(m.distribution(\"autoeval-benchmark-adaptor\").read_text(\"direct_url.json\"))[\"vcs_info\"][\"commit_id\"])"
  git -C /benchmark rev-parse HEAD'
~~~

历史部署快照使用 Adaptor `955089ab32ef696c231d628f5ad0d9da28f430c4` 和 Planner `0ee9abf49a57c5accc62df8900693cdcea88ea9a`。随包四份 Profile 中，GPQA、MMMU-Pro 的 AISBench 提交分别为 `525ed1779f50a8ac068b8638771f633a151e769f`、`031a79318a350732af1ac86b8c58f6ceabc08bd7`，两个 Harbor Profile 均为 `698ff2d1e027c07df37bdd158b62aace2a41ae3b`。图片协议、网关路由和额外 Python 依赖也要用实际组合验证。MMMU-Pro 历史上出现过模型端拒绝本地文件形式 `image_url`；应核对所选模型的图像能力、原生转换及实际小样本响应。

**离线工具供应与修复**

- 原版阻断外网的执行路径不会临时克隆 GitHub。准确率镜像构建时须带固定 `/benchmark/.git`、AISBench 依赖、带真实 VCS 元数据的 Adaptor 以及可执行的 `autoeval-adaptor`。若预检报 `adaptor_revision_mismatch`，在构建机取锁定提交的 Git bundle（含该提交及 refs），在发行构建上下文还原工作树和 `.git`；依照 `deploy/executors/aisbench/r13-aisbench.Dockerfile` 由目标 Python 通过 `pip install --no-index --no-deps --no-build-isolation git+file://…@<commit>` 安装进派生镜像并复核元数据。先核实基础镜像已有对应构建/运行依赖。将修复后的镜像连同 ID、校验清单带入目标并重新生成模板。不要把不同数据集工具提交一次套用到全部镜像。
- `PlanningRemoteContainer` 只在后端已安装 Planner 的版本验证通过时才把 `autoeval_planner/` 和发行元数据复制到调用方 `<runtime_root>/<内容哈希>/deps`，在该远端 Python 命令的 `PYTHONPATH` 前置此目录。后端离线 Dockerfile 已为 `tool-locks` 的包相对路径建立链接。若 `runtime_files()` 出错，修复实际发布镜像的 wheel、锁文件或链接。规划锚点用可写 `/tmp/autoeval-planning-runtime`；Harbor 分片则用属于其 SSH 用户的 `/var/tmp/autoeval-harbor-job-<UUID>`。不用源容器 `/tmp`、用户 venv 或宿主 site-packages 作为依赖源。
- 对最终 Harbor 镜像以分片身份运行下面的离线导入，检查解释器、两个 Agent、Docker CLI 和任务配置加载器。`PYTHONPATH` 与 `PATH` 要在镜像内可继承；该发布的模板只转交 `AE_HARBOR_NETWORK_CAPACITY` 和 `AE_VALIDATED_DATASETS` 两类环境字段。随意在模板里加 `PYTHONPATH`、模型密钥或安装命令不会修复镜像。

~~~bash
docker run --rm --pull=never --network none --user "$(id -u):$(id -g)" \
  --env HOME=/tmp --entrypoint sh "$HARBOR_IMAGE_ID" -ec '
    test -x /usr/local/bin/docker
    /acceptance/runtime/bin/python -c "from harbor.models.job.config import DatasetConfig"
    /opt/venvs/harbor/bin/python -c "from automationbench_adapter.agent import AutomationBenchOfficialAgent; from harbor.agents.installed.mini_swe_agent import MiniSweAgent; from harbor.agents.factory import AgentFactory, AgentName; assert AgentFactory.get_agent_class(AgentName.MINI_SWE_AGENT) is MiniSweAgent"'
~~~

历史发布按当时记录的镜像 ID 核对。新 DeepSWE 的源码组合、基础镜像、节点 UID/GID、离线包和验证入口见目标 AutoEval 仓库所选提交的 `docs/deepswe-task-deployment.md`「原生 DeepSWE 构建」章节。导出新版启动配置包时，核对 `source.adaptor_revision` 与候选 Runner 的实际版本一致。
