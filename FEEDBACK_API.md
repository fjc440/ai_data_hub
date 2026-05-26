# Feedback (User Suggestion) API

用户在 Settings → Feedback 页面提交文字反馈的接口说明。

每条反馈绑定到提交者的 `user_id` 和 `user_name`，用户只能查看自己的记录。

---

## 接口列表

| Method | URL | 权限 | 说明 |
|--------|-----|------|------|
| POST | `/api/v1/evaluations/suggestion` | 登录用户 | 提交反馈 |
| GET | `/api/v1/evaluations/suggestions` | 登录用户 | 查看自己的反馈列表 |

---

## POST `/api/v1/evaluations/suggestion`

提交一条文字反馈。`user_id` 和 `user_name` 由后端从 JWT token 自动取得，前端无需传递。

#### Request

```
POST /api/v1/evaluations/suggestion
Content-Type: application/json
Authorization: Bearer <token>
```

Body：

```json
{
  "content": "这里是用户输入的反馈文字"
}
```

#### Response `200`

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": "abc123",
  "user_name": "张三",
  "content": "这里是用户输入的反馈文字",
  "created_at": 1748234567
}
```

---

## GET `/api/v1/evaluations/suggestions`

获取当前登录用户自己提交的所有反馈，按时间倒序。其他用户的记录不可见。

#### Request

```
GET /api/v1/evaluations/suggestions
Authorization: Bearer <token>
```

#### Response `200`

```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "user_id": "abc123",
    "user_name": "张三",
    "content": "这里是用户输入的反馈文字",
    "created_at": 1748234567
  }
]
```

---

## 用户隔离说明

- `user_id` 和 `user_name` 由后端从 JWT token 解析，**客户端无法伪造**
- GET 接口在 SQL 层用 `WHERE user_id = <当前用户>` 过滤，A 用户调用只能看到 A 的记录，B 用户只能看到 B 的记录
- 管理员如需查看所有用户的建议，可通过现有的 `GET /api/v1/evaluations/feedbacks/all` 接口（需 admin 权限），按 `type = "user_suggestion"` 过滤

---

## 数据存储

写入 `feedback` 表：

| 列 | 值 |
|----|----|
| id | 自动生成 UUID |
| user_id | 当前用户 ID（来自 JWT） |
| type | `"user_suggestion"` |
| data | `{"content": "用户输入的文字"}` |
| meta | `null` |
| snapshot | `null` |
| version | `0` |

> `user_name` 不单独存储，GET 接口通过 join `user` 表实时取得，保持与账号信息同步。

---

## 改动文件清单

| 文件 | 改动内容 |
|------|---------|
| `backend/open_webui/models/feedbacks.py` | 新增 `UserSuggestionForm`、`UserSuggestionResponse`（含 user_id/user_name/content）、`insert_user_suggestion`、`get_suggestions_by_user_id` |
| `backend/open_webui/routers/evaluations.py` | 新增 `POST /suggestion`、`GET /suggestions` |
