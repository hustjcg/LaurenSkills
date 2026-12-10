# 编译、预检、按授权提交和回读

这份基础 SQL 的 147 条官方标准输入没有启动配置，且其目录内没有 AutomationBench。随包的 `startup-inputs.json` 在 `local-operator/deployment-startup` 名下登记四项精简验收配置。注册目标模型服务后，在具备**同版本后端 Python 环境**的客户端执行以下命令。选用导入输出的输入 ID；脚本从目标 API 校验服务归属，回查所保存配置的 SHA-256 和 ID，结果用于后面的预检。AutomationBench 使用当前模型服务对应的 Agent 地址。精简验收参数仅用于该样本范围，正式测评另行核对模型能力与参数。

~~~bash
set -euo pipefail
platform=(--base-url "$GATEWAY" --ca-file "$CA_FILE" --user "$GW_USER" --target-id "$TARGET_ID")
python "$SKILL/scripts/compile_evaluation_input.py" "${platform[@]}" --file "$KIT/startup-inputs.json" \
  --dataset GPQA --tool-root /benchmark --datasets-dir /benchmark/ais_bench/datasets
~~~

MMMU-Pro 使用同一 datasets-dir 并选择 `--dataset MMMU-Pro`。DeepSWE 和 AutomationBench 用 `--task-path` 替换 `--datasets-dir`，值分别为[节点资源表](evaluation-node-assets.md)中相应的容器内任务路径。各保留自己的 `compilation_id`。

1. 在“测评配置”选择目标标准输入、模型资产和属于其版本的服务绑定。`POST /standard-inputs/{input_id}/compile` 使用目标 `model_id,target_id`、匹配 Adaptor 的 `adaptor_revision`，`tool_root=/benchmark`。准确率配置 `datasets_dir=/benchmark/ais_bench/datasets`，启用逐样本评分的 `dump_eval_details`；Harbor 配置 `task_path` 为[节点资源表](evaluation-node-assets.md)中的容器内任务路径，核对 Agent、`python_executable` 和 `n_attempts`。检查标准锁字段与工具、评分契约，选择此版本支持的 `input_policy` 和 `execution`。标准缺 `benchmark_config.json` 时，使用支持补全的策略和新 `template_version`，提供带非空 `params` 的启动模板，保留平台生成的服务与作业目录字段；切换配置后要求 `input_ready=true` 且 `blocking_reasons=[]`。通过 `GET /planning/options` 取得与编译摘要匹配的 `compilations[].id` 作为 `compilation_id`，它与 `sha256` 是不同字段。
2. 在任务页面选择新 SSH 资源及目标服务，挑刚冻结的 Lite 清单。对完全相同的 `target_id,resource_id,resource_ids,tasks` 运行 `POST /planning/resources/preflight`，其中任务含 `task_id,dataset,manifest_id,compilation_id`。以 `GET /planning/plans/{job_id}` 读作业；需作业完成、`execution_ready=true`、所选数据集均受支持、`blocking_reasons` 为空。逐项核对预期与实际版本、评分文件、路径和分片镜像。看到 `dataset_not_validated` 保留首次实跑待验状态；不在环境变量中预标已经验收。镜像/资源/模板/清单变化或预检过期后重做。
3. 最小真实验收选择 GPQA 的一个连续样本，`concurrency=1`、`dataset_concurrency=1`，确认尝试次数 1、已批准的模型、输出上限、请求重试行为和费用策略。用户明确不限额时，记录授权引用；指定额度时，在账本或供应商处落实后再提交。启用请求级预算时，目标账号、价格、凭据与截止时间必须有效，`AE_ENFORCE_TASK_BUDGET` 开启，`AE_BILLING_EXECUTION_CONFIG` 和预算代理路由须可从执行容器访问，`ignore_budget=false`。平台读取 `AE_EVALUATION_ORIGIN=real`。记录本次唯一 `Idempotency-Key`，在任务确认页面提交一次（`POST /evaluation-tasks`）。记录 `run_id`；响应丢失时先按原任务、原键及账务查证，不能用新键再发。
4. `GET /evaluation-tasks/{run_id}` 跟踪分发、真实分片及终态，`GET /evaluation-tasks/{run_id}/report` 或报告页核对同一运行、样本 ID、原生判分、证据归档与当前报告。按对象引用从持久化 S3 回读并核对摘要；记录预算/上游请求观测，不记录密钥或题目正文。一个选错答案但原生正确判为 0 的案例也能验证执行链路。逐数据集登记所测范围；仅预检、固定产物、结果未知、未给目标或预算的均保留对应状态，不能据此宣布四项真实评分通过。

在能访问目标平台的受控客户端，可直接用随包命令完成相同预检并保留状态。以下 Bash 示例针对随包的一题 GPQA Lite；变量均来自目标网关、所选服务和本次导入记录。`STATE` 为本次验收专用的新文件路径，续查始终使用同一文件。首次运行不提交模型任务。

~~~bash
set -euo pipefail
umask 077
args=(--base-url "$GATEWAY" --ca-file "$CA_FILE" --user "$GW_USER"
      --dataset GPQA --scope lite --target-id "$TARGET_ID" --resource-id "$SSH_ID"
      --compilation-id "$COMPILATION_ID" --manifest-id "$LITE_MANIFEST_ID")
python3 "$SKILL/scripts/check_evaluation_readiness.py" "${args[@]}"
python3 "$SKILL/scripts/accept_evaluation.py" "${args[@]}" --state-file "$STATE"
~~~

本次模型和资源已获真实调用授权，且费用策略已确认后，在同一终端运行。`BUDGET_REF` 是授权引用；费用上限由已配置的平台账本或供应商执行。超时保留 `STATE` 和原运行标识，先续查已提交运行。

~~~bash
python3 "$SKILL/scripts/accept_evaluation.py" "${args[@]}" \
  --state-file "$STATE" --submit --max-samples 1 --max-attempts 1 --budget-ref "$BUDGET_REF"
~~~
