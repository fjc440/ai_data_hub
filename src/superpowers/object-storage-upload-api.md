# 通用对象存储上传接口

> 将单个文件上传到对象存储平台（当前实现 Aliyun OSS）。目标桶由业务枚举服务端决定，前端不可指定。桶为公开读，返回永久公开访问链接。

---

## 接口概览

| 项 | 内容 |
|------|------|
| 接口名称 | 通用对象存储上传 |
| 请求方法 | `POST` |
| 请求路径 | `/api/v1/object-storage/upload` |
| 请求格式 | `multipart/form-data` |
| 响应格式 | `application/json` |
| 鉴权方式 | Bearer Token（已登录用户） |
| 接口状态 | 已发布 |

---

## 请求头 Headers

| 参数名 | 示例值 | 类型 | 必填 | 说明 |
|--------|--------|------|------|------|
| `Authorization` | `Bearer {token}` | string | 是 | 登录后获取的访问令牌 |
| `Content-Type` | `multipart/form-data` | string | 是 | 表单上传，含文件 |

---

## 请求参数 Body (form-data)

| 参数名 | 类型 | 必填 | 示例值 | 说明 |
|--------|------|------|--------|------|
| `file` | file | 是 | sales.xlsx | 要上传的文件，默认最大 5MB |
| `business` | string | 是 | `PC` | 业务枚举：`VOC` / `PC` / `ACC`，决定目标桶 |
| `directory` | string | 否 | `2026/06/reports` | 调用方指定的目录前缀，默认空 |

**参数约束**

- `business` 仅接受 `VOC` / `PC` / `ACC`，其他值返回 `400`。
- `directory` 只允许字符 `[A-Za-z0-9._/-]`；禁止 `..`、空路径段、反斜杠 `\`、连续斜杠 `//`；自动去除首尾 `/`；长度上限 256 字符，超长返回 `400`。
- `file` 文件名只允许 ASCII 字母、数字、点、下划线、中划线；服务端会用 `os.path.basename()` 去掉客户端路径，并加短 UUID 前缀防同名覆盖。
- 文件大小超过 `5MB`（`OBJECT_STORAGE_MAX_FILE_SIZE`）返回 `413`。

---

## 业务枚举映射

| 业务枚举 | 目标桶 | 桶内根目录 | 最终对象 Key |
|----------|--------|-----------|--------------|
| `VOC` | `lenovo-novadata-prod` | `voc_agent` | `voc_agent/{directory}/{uuid8}_{filename}` |
| `PC` | `lenovo-sales-agent` | `pc` | `pc/{directory}/{uuid8}_{filename}` |
| `ACC` | `lenovo-sales-agent` | `acc` | `acc/{directory}/{uuid8}_{filename}` |

> `directory` 为空时，Key 退化为 `{root}/{uuid8}_{filename}`。PC、ACC 虽共用同一桶，但分别隔离在 `pc/`、`acc/` 根目录下。

---

## 请求示例

```bash
curl -X POST 'https://{host}/api/v1/object-storage/upload' \
  -H 'Authorization: Bearer {token}' \
  -F 'file=@/path/to/sales.xlsx' \
  -F 'business=PC' \
  -F 'directory=2026/06/reports'
```

---

## 响应示例

### 成功 `200`

```json
{
  "success": true,
  "provider": "aliyun",
  "bucket": "lenovo-sales-agent",
  "business": "PC",
  "object_key": "pc/2026/06/reports/a1b2c3d4_sales.xlsx",
  "uri": "oss://lenovo-sales-agent/pc/2026/06/reports/a1b2c3d4_sales.xlsx",
  "url": "https://lenovo-sales-agent.oss-cn-hangzhou.aliyuncs.com/pc/2026/06/reports/a1b2c3d4_sales.xlsx",
  "size": 24576,
  "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  "filename": "a1b2c3d4_sales.xlsx",
  "original_filename": "sales.xlsx"
}
```

### 响应字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `success` | boolean | 是否上传成功 |
| `provider` | string | 当前对象存储平台，如 `aliyun` |
| `bucket` | string | 实际写入的桶名（服务端按业务枚举映射） |
| `business` | string | 请求的业务枚举 |
| `object_key` | string | 对象在桶内的键（路径），供后端/程序间引用，不可直接在浏览器打开 |
| `uri` | string | `oss://bucket/key` 逻辑标识，不可在浏览器打开 |
| `url` | string | **永久公开访问/下载链接**（虚拟主机式 `https://{bucket}.{endpoint}/{key}`），不签名、不过期，前端可直接使用 |
| `size` | integer | 服务端实际读取的文件字节数 |
| `content_type` | string | 文件 MIME 类型 |
| `filename` | string | 加 UUID 前缀后的存储文件名 |
| `original_filename` | string | 上传时的原始文件名 |

> 桶为公开读，`url` 为永久有效明文链接，无需换取。注意：任何持有链接者均可匿名访问，敏感文件不应上传到公开桶。

---

## 状态码说明

| 状态码 | 场景 | 响应 Body |
|--------|------|-----------|
| `200` | 上传成功 | 见成功响应示例 |
| `400` | `business` 非法 / 文件为空 / `directory` 含非法路径 | `{"detail": "..."}` |
| `401` | 未登录或令牌无效 | `{"detail": "Not authenticated"}` |
| `413` | 超过文件大小上限（默认 5MB） | `{"detail": "File too large"}` |
| `500` | OSS 上传失败 | `{"detail": "Upload failed"}` |
| `501` | provider 配置为未实现平台（`xcloud` / `local_s3`） | `{"detail": "Provider not implemented"}` |
