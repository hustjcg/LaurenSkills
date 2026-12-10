# 目标模型和 SSH 资源绑定

平台管理员从目标网关进入资源配置。以下 API 均以 `/api/autoeval/v1` 为前缀。写入凭据时使用受保护表单或本地受保护请求文件，不记录请求正文。

1. 选择已导入模型的**版本**。注册目标模型密钥 `POST /credentials`，将新 `credential_ref` 和 `model_version_id`、`base_url`、`remote_model` 提交给 `POST /target-bindings`，保留返回的 `target_id`。`AE_ALLOWED_MODEL_HOSTS` 配置所选主机的 JSON 列表，平台和执行容器均能验证 TLS、DNS 及路由。`POST /targets/{target_id}/connection-tests` 只检查模型列表；无需以付费生成测试连接。
2. 在 SSH 主机控制台从受信任的 host 公钥确定指纹，例如 `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256`。按实际 SSH 握手使用的主机密钥类型核对。`POST /ssh-resources/credentials` 写入本环境 SSH 密码或私钥；`POST /ssh-resources` 登记 `binding_key,host,port,username,fingerprint,workdir,auth_kind,credential_ref`。`workdir` 为该用户能写的宿主绝对路径。保存返回的**新资源 UUID**，`POST /ssh-resources/{id}/validate` 检查指纹、登录、工作区及文件传输。任务使用 `customer_ssh`。把凭据卷和 `AE_SECRET_STORE_PATH` 供给同一发布中需要解析引用的服务；数据库里的 UUID 不能还原密钥。
3. 选中的 Full/Lite 清单在目标 S3 应可读取。数据目录和逐样本 `sample_id`/`sha256` 对应。由 `GET /dataset-manifests/{id}`、`GET /profiles` 核对本次选用的 Profile 绑定了同一 Full/Lite，`tool.family,revision,scorer_reference,scorer_sha256,parallelism_owner` 完整。仅有基础 SQL 时需恢复/导入这组业务记录及 S3 原文，见[平台目录与对象导入](evaluation-catalog.md)。若从已核验的 Full 建立新的最小 Lite，`POST /dataset-manifests` 传新的 `manifest_key`、`scope=lite`、`parent_id` 及选中一个原始 `sample_id,sha256`，随后用 `POST /profiles` 建新版本关联它；保留原清单与历史 Profile。
