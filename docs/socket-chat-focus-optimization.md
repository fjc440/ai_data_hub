# Socket.io Chat Focus 优化方案

> 解决多对话并发时，非活跃对话的流式事件持续推送导致前端内存溢出的问题。

---

## 问题描述

用户同时发起多个对话（尤其涉及 tool 调用如 `router` → `inquiry`），切换对话后：

1. 后端继续为所有对话推送 `chat:completion` 事件，每条携带 `serialize_output(full_output())` 全量内容
2. 前端虽不渲染非活跃对话，但 **socket.io 仍接收并解析所有 JSON payload**，造成内存压力
3. 3 个对话并行 + 大数据量 tool 结果 → 内存溢出，页面卡死

## 根因分析

### 后端事件推送架构

后端有两条独立通道：

| 通道 | 函数 | 机制 | 用途 | 可否跳过 |
|------|------|------|------|----------|
| `event_emitter` | `sio.emit()` | 单向推送，后端不等回复 | `chat:completion`, `status`, `source` 等 | ✅ 可跳过 |
| `event_caller` | `sio.call()` | 双向 RPC，后端阻塞等 `cb` | `execute:tool`, `execute:python` 等 | ❌ 必须响应 |

关键代码位置：

- `event_emitter`: `backend/open_webui/socket/main.py:900-918` — 推送到 `room=f'user:{user_id}'`
- `event_caller`: `backend/open_webui/socket/main.py:1020-1047` — 推送到 `to=session_id`

**所有对话的事件无差别推到同一个 `user:{user_id}` room，前端无法按对话取消订阅。**

### 前端事件处理

两层 handler 同时监听 `'events'` 事件：

1. **Layout handler** (`src/routes/+layout.svelte:429`)
   - `execute:tool`（line 494）: `session_id` 匹配时必须处理，回传 `cb()` 给后端
   - `chat:completion`（line 587）: 非活跃对话只在 `done=true` 时弹通知
2. **Chat.svelte handler** (`src/lib/components/chat/Chat.svelte:488`)
   - `event.chat_id === $chatId` 过滤，只处理当前活跃对话
   - 非活跃对话的事件直接跳过，**不渲染**

**前端已经不渲染非活跃对话内容，但 socket 帧已到达、JSON 已解析，内存开销无法避免。**

### DB 保存时间线（`ENABLE_REALTIME_CHAT_SAVE = False`，默认）

| 时机 | 写 DB | 说明 |
|------|-------|------|
| 用户发送消息 | ✅ | 前端 `saveChatHandler` 保存用户消息 + 空 assistant 消息 |
| 流式输出每个 token | ❌ | 只更新 middleware 内存变量 |
| tool 调用边界 | ❌ | `event_emitter` 对 `chat:completion` 类型不触发 DB 保存 |
| 最终完成 `done: True` | ✅ | `middleware.py:5055-5066` 直接写 DB |
| 取消/中断 | ✅ | `middleware.py:5126-5135` 直接写 DB |

---

## 方案设计

### 核心思路

前端告诉后端当前查看的对话 ID，后端对非查看对话的 `chat:completion` 事件跳过 `sio.emit`（`execute:tool` 不受影响）。用户切回时，后端立即推送一次当前快照。

### 前端改动

#### 1. 导航时通知后端当前焦点对话

**文件**: `src/lib/components/chat/Chat.svelte`

在 `navigateHandler()` 和 `onMount` 中，emit `chat:focus` 事件：

```javascript
// navigateHandler 中（约 line 215）
const navigateHandler = async () => {
    // ... 现有逻辑 ...

    // 通知后端当前查看的对话
    $socket?.emit('chat:focus', { chat_id: chatIdProp || null });

    // ... 其余逻辑 ...
};

// onMount 中也需要发一次（首次加载）
onMount(() => {
    // ... 现有逻辑 ...
    $socket?.emit('chat:focus', { chat_id: chatIdProp || null });
    // ...
});
```

回到首页（无对话）时 `chatIdProp` 为空，发送 `null` 表示无焦点对话。

### 后端改动

#### 1. 注册 `chat:focus` 事件（`backend/open_webui/socket/main.py`）

```python
@sio.on('chat:focus')
async def chat_focus(sid, data):
    user = SESSION_POOL.get(sid)
    if user:
        SESSION_POOL[sid] = {**user, 'active_chat_id': data.get('chat_id')}
```

#### 2. `event_emitter` 中条件跳过推送（`backend/open_webui/socket/main.py:905`）

```python
async def __event_emitter__(event_data):
    user_id = request_info['user_id']
    chat_id = request_info['chat_id']
    session_id = request_info.get('session_id')
    message_id = request_info['message_id']

    should_emit = True
    if session_id and event_data.get('type') == 'chat:completion':
        session = SESSION_POOL.get(session_id)
        if session and session.get('active_chat_id') != chat_id:
            done = (event_data.get('data') or {}).get('done', False)
            if not done:
                should_emit = False

    if should_emit:
        await sio.emit(
            'events',
            {'chat_id': chat_id, 'message_id': message_id, 'data': event_data},
            room=f'user:{user_id}',
        )

    # DB 保存逻辑不变，始终执行
    if update_db and message_id and not request_info.get('chat_id', '').startswith('local:'):
        # ... 现有 DB 保存逻辑 ...
```

**规则**:
- `chat:completion` + `done != true` + 非活跃对话 → 跳过 `sio.emit`
- `chat:completion` + `done = true` → 始终推送（用于触发前端通知）
- 其他事件类型（`status`, `source`, `execute:tool` 等）→ 不受影响
- `event_caller`（`sio.call`）→ 完全不受影响，tool 链照常运行
- DB 保存 → 始终执行

#### 3. 用户切回时推送当前快照（`backend/open_webui/socket/main.py`）

这是方案的关键部分——解决切回时 DB 中无最新内容的问题。

```python
@sio.on('chat:focus')
async def chat_focus(sid, data):
    user = SESSION_POOL.get(sid)
    if not user:
        return

    chat_id = data.get('chat_id')
    SESSION_POOL[sid] = {**user, 'active_chat_id': chat_id}

    if not chat_id:
        return

    # 从 DB 获取当前消息状态，推送给前端
    # 如果对话已完成（done=true），loadChat 已经够用
    # 如果对话仍在生成中，推送 DB 中已有的最新状态作为过渡
    message = await Chats.get_latest_assistant_message_by_chat_id(chat_id)
    if message and not message.get('done', False):
        await sio.emit(
            'events',
            {
                'chat_id': chat_id,
                'message_id': message.get('id'),
                'data': {
                    'type': 'chat:completion',
                    'data': {
                        'content': message.get('content', ''),
                        'output': message.get('output', []),
                    },
                },
            },
            to=sid,
        )
```

**注意**: 这里有一个限制——`ENABLE_REALTIME_CHAT_SAVE = False` 时 DB 在生成中不包含最新内容。要让这个快照推送有意义，需要配合以下改动：

#### 4. 在 tool 调用边界增加 DB 保存（`backend/open_webui/utils/middleware.py`）

在 middleware 的 tool 循环中，每次 tool 执行前后保存一次 DB，确保 DB 在 tool 调用过程中保持相对最新：

```python
# middleware.py tool 循环中（约 line 4514 和 4766 附近）
# 在现有 event_emitter 调用之后，增加 DB 保存：

if not ENABLE_REALTIME_CHAT_SAVE and not metadata['chat_id'].startswith('channel:'):
    await Chats.upsert_message_to_chat_by_id_and_message_id(
        metadata['chat_id'],
        metadata['message_id'],
        {
            'content': serialize_output(full_output()),
            'output': full_output(),
        },
    )
```

插入位置（2 处）：
- `middleware.py:4522` 之后（tool 执行前，已有 `event_emitter` 调用）
- `middleware.py:4774` 之后（tool 执行后，已有 `event_emitter` 调用）

这样 DB 在每次 tool 边界都是最新的，`chat:focus` 快照推送能拿到有意义的内容。

---

## 数据流总结

### 用户在 Chat A → 切到 Chat B

```
1. 前端 emit chat:focus { chat_id: B }
2. 后端 SESSION_POOL[sid].active_chat_id = B
3. Chat A 的 chat:completion 事件 → should_emit = false → 跳过 sio.emit
4. Chat A 的 execute:tool 事件 → 走 event_caller(sio.call) → 不受影响
5. Chat A 的 DB 保存 → 不受影响（tool 边界 + 完成时都写 DB）
```

### 用户切回 Chat A

```
1. 前端 emit chat:focus { chat_id: A }
2. 后端 SESSION_POOL[sid].active_chat_id = A
3. 后端立即从 DB 读取 Chat A 最新状态，推送快照
4. 前端 loadChat() 从 DB 加载（可能略旧于快照）
5. 快照事件到达 → message.content = content → 覆盖为最新
6. 后续 chat:completion 恢复正常推送
```

### 对话在后台完成

```
1. 后端完成生成 → 写 DB（done=true + 完整 content）
2. 后端 emit chat:completion { done: true } → 始终推送
3. 前端 Layout handler 收到 → 弹通知 toast
4. 用户切回 → loadChat() 从 DB 读到完整结果 ✅
```

---

## 影响范围

| 模块 | 改动 | 风险 |
|------|------|------|
| `Chat.svelte` | 新增 `chat:focus` emit（2 处） | 低 — 纯新增，不影响现有逻辑 |
| `socket/main.py` | 新增 `chat:focus` handler + `event_emitter` 条件判断 | 中 — 需确保 `should_emit` 逻辑无遗漏 |
| `middleware.py` | tool 边界增加 DB 保存（2 处） | 低 — 仅增加写入，幂等操作 |
| `execute:tool` 通道 | 无改动 | 无 |

## 前置条件

在实施此方案前，建议先优化 tool 返回的数据量（减少单次 query 返回的商品数量），从源头降低每条 `chat:completion` 事件的 payload 大小。

---

## 相关引用

- GitHub Issue: [open-webui/open-webui#23733](https://github.com/open-webui/open-webui/issues/23733) — O(N²) bandwidth 问题（后端每条事件发全量内容）
- `ENABLE_REALTIME_CHAT_SAVE`: `backend/open_webui/env.py:444` — 默认 `False`
- `CHAT_RESPONSE_MAX_TOOL_CALL_RETRIES`: `backend/open_webui/env.py:724` — 默认 `30`
- `WEBSOCKET_EVENT_CALLER_TIMEOUT`: `backend/open_webui/env.py:810` — 默认 `300` 秒
