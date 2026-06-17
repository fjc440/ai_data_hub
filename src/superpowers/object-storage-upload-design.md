# 通用对象存储上传接口 — 设计方案

> 状态：**已实现**（代码 + 单元测试已完成，42 用例全过）
> 日期：2026/06/16
> 范围：后端 `ai-data-hub/backend`

---

## 1. 需求

设计一个**通用化**的文件上传接口，文件上传至对象存储平台，支持通过**配置**切换不同平台。

- 目标平台（3 个）：
  1. Aliyun OSS — **本次实现**
  2. Lenovo XCloud — 预留接口，不实现
  3. Local S3 System — 预留接口，不实现
- 上传**目录**由调用方指定。
- 上传到**哪个分桶不可由前端指定**，由接口提供业务枚举，服务端映射。

### 业务枚举 → 分桶映射

| 业务枚举 | 分桶 |
|----------|------|
| VOC | `lenovo-novadata-prod` |
| PC | `lenovo-sales-agent` |
| ACC | `lenovo-sales-agent` |

---

## 2. 后端结构分析

| 发现 | 说明 |
|------|------|
| 已有存储抽象 | `open_webui/storage/provider.py`：`StorageProvider` ABC + `Local/S3/GCS/Azure` 实现 |
| 不可直接复用 | 末尾是**单例** `Storage = get_storage_provider(...)`，且**绑定单一桶**（`S3_BUCKET_NAME`）；upload 签名 `(file, filename, tags)`，无"按业务选桶 / 调用方指定目录"能力 |
| 配置位置 | `config.py` 第 1000–1022 行 `STORAGE PROVIDER` 区块，全部 `os.environ.get(...)` 模块级常量（非 PersistentConfig）。这是本 fork 存储配置统一位置 |
| 依赖 | `boto3==1.42.62` 已装；本接口新增 `oss2==2.19.1`（阿里云稳定版 SDK） |
| 路由约定 | `main.py` 统一 `app.include_router(x.router, prefix='/api/v1/xxx')`；鉴权用 `get_verified_user` / `get_admin_user` 依赖 |

### 放置位置结论

- 平台抽象层 → **新建** `open_webui/storage/object_storage.py`（不动现有 `provider.py`，外科手术式修改）
- HTTP 接口 → **新建** `open_webui/routers/object_storage.py`，注册为 `/api/v1/object-storage`。不放进 `files.py`（那是 OpenWebUI 内部、强绑定 DB `FileModel` 的逻辑，职责不同）
- 配置 → 追加到 `config.py` 的 `STORAGE PROVIDER` 区块

---

## 3. 已确认的设计决策

| 决策点 | 选择 |
|--------|------|
| ① 阿里云 SDK | **oss2==2.19.1**（Production/Stable，满足文件上传） |
| ② 对象 Key 前缀 | **不加 business 前缀**：key = `directory/filename`，完全由调用方指定路径（`business` 仅用于选桶） |
| ③ 文件名 | **加短 UUID 前缀**：`{uuid8}_{原名}`（防同名覆盖） |
| ④ 鉴权 | **get_verified_user**（已登录用户即可，与现有上传一致） |
| ⑤ 桶访问策略 | **公开读桶**（public-read），对象可匿名直接访问 |
| ⑥ 返回 URL | **返回永久公开访问 URL**（虚拟主机式 `https://{bucket}.{endpoint}/{key}`，不签名、不过期） |
| ⑦ 文件大小 | **默认最大 5MB**，服务端校验，超限返回 `413` |
| ⑧ 业务权限 | 本期只做登录鉴权，不做 VOC/PC/ACC 业务级授权；如后续有业务隔离要求，再加枚举级权限校验 |

---

## 4. 架构设计

### 4.1 平台抽象（可配置切换）

```
ObjectStorageProvider (ABC)
  ├─ upload(file, bucket, object_key, content_type) -> UploadResult
  ├─ generate_public_url(bucket, object_key) -> str
  │
  ├─ AliyunOSSProvider     ✅ 本次实现（公开桶，URL = https://{bucket}.{endpoint}/{key}）
  ├─ XCloudProvider        ⏳ 预留，抛 NotImplementedError
  └─ LocalS3Provider       ⏳ 预留，抛 NotImplementedError
```

- 由 `OBJECT_STORAGE_PROVIDER`（env，默认 `aliyun`）决定实例化哪个 provider，工厂函数 `get_object_storage_provider()`。
- Provider 只负责"把字节流写到 bucket/key"，**不决定桶**——桶由上层业务枚举映射后传入。

### 4.2 业务枚举 → 分桶映射（前端不可指定桶）

```python
class BusinessBucket(str, Enum):
    VOC = "VOC"
    PC  = "PC"
    ACC = "ACC"

BUSINESS_BUCKET_MAP = {
    "VOC": OBJECT_STORAGE_BUCKET_VOC,  # lenovo-novadata-prod
    "PC":  OBJECT_STORAGE_BUCKET_PC,   # lenovo-sales-agent
    "ACC": OBJECT_STORAGE_BUCKET_ACC,  # lenovo-sales-agent
}
```

- 前端只传业务枚举（`VOC/PC/ACC`），服务端查表得到真实桶名；非法枚举 → `400`。
- 映射是确定性业务路由，作为代码常量（code answers，不用模型）。
- 配置名使用 `OBJECT_STORAGE_BUCKET_*`，避免把通用对象存储抽象绑定到 OSS 命名；未来切换 XCloud / Local S3 时仍可复用同一业务映射。

### 4.3 对象 Key 组装

```
object_key = {business_root}/{directory}/{uuid8}_{filename}
```

- `business_root`：按业务枚举服务端映射的根目录，前端不可指定。ACC→`acc`、PC→`pc`、VOC→`voc_agent`。每个业务隔离在各自根目录下。
- `directory`：调用方指定（如 `2026/06/voc-reports`），默认空；为空时退化为 `{business_root}/{uuid8}_{filename}`。
- `filename`：短 UUID 前缀 `{uuid8}_原名`，原名做安全校验。
- PC、ACC 虽共用 `lenovo-sales-agent` 桶，但分别落在 `pc/`、`acc/` 根目录下,业务隔离由 `business_root` 保证。

#### 目录与文件名校验规则

- `directory` 只允许 ASCII 字母、数字、点、下划线、中划线、正斜杠：`[A-Za-z0-9._/-]`。
- 去除首尾 `/`；空目录允许，最终 key 退化为 `{business_root}/{uuid8}_{filename}`。
- 禁止 `..` 路径段、空路径段、反斜杠 `\`、连续斜杠 `//`。
- `directory` 长度建议限制为 256 字符，超过返回 `400`。
- `filename` 使用 `os.path.basename()` 去掉客户端路径，只允许 ASCII 字母、数字、点、下划线、中划线；为空或包含非法字符则返回 `400`。
- 非法输入直接返回 `400`，不做静默替换，避免调用方以为上传到了原始路径。

### 4.4 配置（追加到 config.py STORAGE PROVIDER 区块）

```python
OBJECT_STORAGE_PROVIDER = os.environ.get("OBJECT_STORAGE_PROVIDER", "aliyun")

# Aliyun OSS
ALIYUN_OSS_ENDPOINT          = os.environ.get("ALIYUN_OSS_ENDPOINT", None)
ALIYUN_OSS_ACCESS_KEY_ID     = os.environ.get("ALIYUN_OSS_ACCESS_KEY_ID", None)
ALIYUN_OSS_ACCESS_KEY_SECRET = os.environ.get("ALIYUN_OSS_ACCESS_KEY_SECRET", None)
ALIYUN_OSS_REGION            = os.environ.get("ALIYUN_OSS_REGION", None)

# 业务枚举对应的目标 bucket/container。前端不可指定真实 bucket。
OBJECT_STORAGE_BUCKET_VOC = os.environ.get("OBJECT_STORAGE_BUCKET_VOC", "lenovo-novadata-prod")
OBJECT_STORAGE_BUCKET_PC  = os.environ.get("OBJECT_STORAGE_BUCKET_PC", "lenovo-sales-agent")
OBJECT_STORAGE_BUCKET_ACC = os.environ.get("OBJECT_STORAGE_BUCKET_ACC", "lenovo-sales-agent")

# 业务枚举对应的桶内根目录前缀。最终 key = {root}/{directory}/{uuid8}_{filename}。
OBJECT_STORAGE_ROOT_VOC = os.environ.get("OBJECT_STORAGE_ROOT_VOC", "voc_agent")
OBJECT_STORAGE_ROOT_PC  = os.environ.get("OBJECT_STORAGE_ROOT_PC", "pc")
OBJECT_STORAGE_ROOT_ACC = os.environ.get("OBJECT_STORAGE_ROOT_ACC", "acc")

OBJECT_STORAGE_MAX_FILE_SIZE = int(os.environ.get("OBJECT_STORAGE_MAX_FILE_SIZE", 5 * 1024 * 1024))  # 5MB
```

> 桶为公开读，下载链接是永久公开 URL，无需有效期配置。

### 4.5 鉴权

`get_verified_user`（已登录用户即可），与 `files.py` 上传一致。

本期不做 VOC/PC/ACC 枚举级权限隔离；即所有已登录用户都可以请求任一业务枚举。若业务上要求用户只能上传到指定业务域，需要在 router 层追加权限映射，例如 `user/group -> allowed business list`。

### 4.6 文件大小校验

- 默认上限：`OBJECT_STORAGE_MAX_FILE_SIZE = 5MB`。
- 如果请求头包含 `Content-Length` 且超过上限，直接返回 `413`，避免继续处理 multipart。
- 实际上传时仍需分块读取并累计字节数；累计超过上限立即中断并返回 `413`。
- 不允许为了计算大小一次性 `file.read()` 读完整文件到内存。
- 上传结果中的 `size` 必须来自服务端实际读取的字节数，不信任前端传值。

### 4.7 错误处理原则

- OSS / provider 原始异常写入后端日志。
- 返回给前端的 `500` 使用稳定、简短的错误信息，例如 `{"detail": "Upload failed"}`，不暴露 AccessKey、endpoint、bucket 权限细节或底层堆栈。

---

## 5. API 文档

### `POST /api/v1/object-storage/upload`

将单个文件上传到对象存储平台。桶由 `business` 枚举服务端决定，前端不可指定。桶为公开读，返回永久公开访问链接。

- **鉴权**：Bearer Token（已登录用户）
- **Content-Type**：`multipart/form-data`

**请求参数**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `file` | file | 是 | 要上传的文件 |
| `business` | string(enum) | 是 | 业务枚举：`VOC` / `PC` / `ACC`，决定目标桶 |
| `directory` | string | 否 | 调用方指定的目录前缀，如 `2026/06/reports`，默认空 |

**成功响应 `200`**

```json
{
  "success": true,
  "provider": "aliyun",
  "bucket": "lenovo-sales-agent",
  "business": "PC",
  "object_key": "2026/06/reports/a1b2c3d4_sales.xlsx",
  "uri": "oss://lenovo-sales-agent/2026/06/reports/a1b2c3d4_sales.xlsx",
  "url": "https://lenovo-sales-agent.oss-cn-hangzhou.aliyuncs.com/2026/06/reports/a1b2c3d4_sales.xlsx",
  "size": 24576,
  "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  "filename": "a1b2c3d4_sales.xlsx",
  "original_filename": "sales.xlsx"
}
```

**响应字段说明**

| 字段 | 说明 |
|------|------|
| `object_key` | 对象在桶内的键（路径），不可直接访问，供后端/程序间引用 |
| `uri` | `oss://bucket/key` 逻辑标识，不可在浏览器打开 |
| `url` | **永久公开访问/下载链接**（虚拟主机式 `https://{bucket}.{endpoint}/{key}`）。桶为公开读，链接不签名、不过期，前端可直接使用或自行拼接 |

> 桶为公开读，`url` 是永久有效的明文链接，无需重新换取。注意：公开桶内的对象任何持有链接者均可匿名访问，敏感文件不应上传到公开桶。

**错误响应**

| 状态码 | 场景 | body |
|--------|------|------|
| `400` | `business` 非法 / 文件为空 / `directory` 含非法路径 | `{"detail": "..."}` |
| `401` | 未登录 | `{"detail": "Not authenticated"}` |
| `413` | 超过 `OBJECT_STORAGE_MAX_FILE_SIZE`（默认 5MB） | `{"detail": "File too large"}` |
| `500` | OSS 上传失败 | `{"detail": "Upload failed"}` |
| `501` | provider 配置为未实现平台（xcloud/local_s3） | `{"detail": "Provider not implemented"}` |

---

## 6. 落地清单（Review 通过后执行）

全部为新增/追加，不改现有逻辑：

1. `requirements.txt` — 新增 `oss2==2.19.1`
2. `config.py` STORAGE PROVIDER 区块 — 追加 `OBJECT_STORAGE_PROVIDER` + `ALIYUN_OSS_*` + `OBJECT_STORAGE_BUCKET_*` + `MAX_FILE_SIZE`
3. **新建** `open_webui/storage/object_storage.py` — `ObjectStorageProvider` ABC（`upload` + `generate_public_url`）+ `AliyunOSSProvider`（实现）+ `XCloudProvider`/`LocalS3Provider`（预留）+ 工厂
4. **新建** `open_webui/routers/object_storage.py` — `BusinessBucket` 枚举、桶映射、`POST /upload`（上传后生成永久公开 URL）、路径清洗、大小校验、错误映射
5. `main.py` — 注册 `app.include_router(object_storage.router, prefix='/api/v1/object-storage', tags=['object-storage'])`

### 已确认项

- 阿里云 SDK 使用 `oss2==2.19.1`。
- 文件大小上限默认 `5MB`。
