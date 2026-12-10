# 平台目录、Profile 与对象

本次配套资源包为 `autoeval-evaluation-kit-20261125.zip`，按包内 `README.md` 操作。在平台主机把 ZIP 解入私有目录，令 `KIT` 指向含 `SHA256SUMS` 的绝对路径。执行 `(cd "$KIT" && sha256sum --quiet -c SHA256SUMS)`，成功退出后再导入。发行包包含普通 SQL、4 个版本化 Profile、8 个 Full/Lite 清单和 1 个原生数据对象、4 套启动配置，以及执行节点只读资源。源库使用 `0041_report_versions`，平台验收提交为 `08eb3dd53d3661828be780b16f189be38a42a60c`。

在**平台主机**读取当前项目的 PostgreSQL 容器、业务库名、角色和 API 容器名，先完成迁移并初始化持久化 S3 桶。已有业务数据先备份。把 `PG_CONTAINER`、`PG_ROLE`、`AE_DB`、`API_CONTAINER` 指向本次目标。以下命令通过正在使用的后端 Python 和服务端配置访问当前数据库和当前桶。为每次操作创建独立的临时目录，避免覆盖其他部署文件。

### 导入前检查后端环境

`evaluation_seed.py` 使用与目标发布匹配的后端 Python、`asyncpg`、`botocore` 和 AutoEval 的数据目录、Profile 与配置接口。一起运行的 `startup_inputs.py` 还会导入标准输入编译接口，以及同目录的 `evaluation_seed.py`。先在**目标 API 容器**验证实际导入；此步不调用数据库或 S3，也不执行 SQL。

~~~bash
docker exec -i "$API_CONTAINER" python -B - <<'PY'
import asyncpg
from botocore.exceptions import ClientError
from autoeval.catalog.datasets import ManifestInput, canonical_manifest, storage
from autoeval.catalog.profiles import ToolContract
from autoeval.catalog.standard_compilation import digest, discover, safe_json, validate_config
from autoeval.infrastructure.config import get_settings
PY
~~~

如果容器无法访问，或出现 `ModuleNotFoundError` / `ImportError`，停在导入前，记录目标镜像标识（可取得时）及首个缺失模块或符号。先在持有资源包的主机用 `(cd "$KIT" && sha256sum --quiet -c SHA256SUMS)` 校验交付文件；用 `python3 -m zipfile -l "$KIT/evaluation-seed.zip"` 核对归档内有 `seed.json` 和对象条目。此时只确认离线文件，目标库记录、S3 实物和启动配置仍待核验。恢复与发布版本匹配的后端环境后，先复跑导入检查，再继续。

### 导入和回读

依赖检查通过且本次已授权恢复资源时，在平台主机执行：

~~~bash
set -euo pipefail
(cd "$KIT" && sha256sum --quiet -c SHA256SUMS)
for file in evaluation_seed.py startup_inputs.py; do
  test -r "$SKILL/scripts/$file"
done
docker exec -i "$PG_CONTAINER" psql -X -v ON_ERROR_STOP=1 -U "$PG_ROLE" -d "$AE_DB" < "$KIT/catalog.sql"
work=$(docker exec "$API_CONTAINER" mktemp -d /tmp/ae-eval-seed.XXXXXXXX)
for file in evaluation_seed.py startup_inputs.py; do
  docker exec -i "$API_CONTAINER" sh -ec 'umask 077; cat > "$1"' sh "$work/$file" < "$SKILL/scripts/$file"
done
for file in evaluation-seed.zip startup-inputs.json; do
  docker exec -i "$API_CONTAINER" sh -ec 'umask 077; cat > "$1"' sh "$work/$file" < "$KIT/$file"
done
for action in check import check; do
  docker exec "$API_CONTAINER" python "$work/evaluation_seed.py" "$action" --bundle "$work/evaluation-seed.zip"
done
docker exec "$API_CONTAINER" python "$work/startup_inputs.py" import --file "$work/startup-inputs.json"
~~~

若容器无法写入临时目录，可用同一后端镜像启动临时 Compose 服务，沿用 API 的受保护环境并将四个文件只读挂载到该账号可读的路径。导入输出应显示 4 个 Profile、9 个对象，最后一次检查为 `0 objects initially absent`；启动配置导入会打印四个输入 ID。已有记录出现同名异值、UUID 冲突或对象摘要错误时，保留现场，按源记录和目标记录对照后选择兼容版本。包里的官方榜单仅含外部成绩。已有运行、Case、正式报告和历史成绩的证据迁移按[验收与恢复](acceptance-recovery.md)处理。
