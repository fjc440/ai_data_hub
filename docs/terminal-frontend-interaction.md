# Terminal 前端交互机制说明

> 本文档说明聊天页中 terminal 相关前端机制，包括通信通道、组件分工、
> store 流转、文件浏览/预览 HTTP API，以及交互式 terminal shell。

---

## 1. 通信通道概览

terminal 前端交互由三条通道共同组成：

| 通道                | 协议               | 作用                                                                         | 主要入口                                           |
| ------------------- | ------------------ | ---------------------------------------------------------------------------- | -------------------------------------------------- |
| Chat 事件通道       | Socket.IO `events` | 接收 Open WebUI chat/tool 运行过程中的事件通知，例如 `terminal:display_file` | `Chat.svelte`                                      |
| Terminal 文件通道   | HTTP API           | 查询目录、预览文件、读取文本、维护 cwd、上传、删除等文件操作                 | `FileNav.svelte`, `src/lib/apis/terminal/index.ts` |
| Terminal Shell 通道 | WebSocket          | 提供 xterm.js 交互式 shell 输入输出                                          | `XTerminal.svelte`                                 |

三条通道的关系：

1. Chat 事件通道只负责把 chat/tool 执行过程中的 terminal 意图通知到前端。
2. Terminal 文件通道负责实际目录和文件 API 调用。
3. Terminal Shell 通道负责交互式终端，不参与 `files/list` 或 `files/view` 文件预览。

例如，工具执行后返回 `terminal:display_file` 时，socket 事件只携带要展示的文件路径。
前端随后通过 HTTP API 调用 `files/list` 和 `files/view` 完成目录查询与文件读取。

---

## 2. 组件分工

terminal 相关组件位于聊天页右侧面板内：

```text
Chat.svelte
  └── ChatControls.svelte
        └── FileNav.svelte
              └── XTerminal.svelte   仅 terminal shell 展开时挂载
```

| 文件                                          | 职责                                                                                               |
| --------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| `src/lib/components/chat/Chat.svelte`         | 管理 chat 生命周期、监听 Open WebUI socket `events`、把 terminal chat 事件转换成前端文件预览信号。 |
| `src/lib/components/chat/ChatControls.svelte` | 右侧 Controls/Files 面板容器；Files tab 激活时渲染 `FileNav`。                                     |
| `src/lib/components/chat/FileNav.svelte`      | terminal 文件浏览器；负责目录列表、文件打开、cwd、上传、下载、删除等 HTTP API 调用。               |
| `src/lib/components/chat/XTerminal.svelte`    | 交互式 shell；负责 xterm.js 初始化、WebSocket 创建、输入输出转发。                                 |
| `src/lib/apis/terminal/index.ts`              | terminal HTTP API client。                                                                         |
| `src/lib/utils/index.ts`                      | 提供 `displayFileHandler()`，用于打开右侧面板并发出文件预览信号。                                  |

---

## 3. 全局 Store

terminal 前端状态通过全局 Svelte store 协调：

| Store                | 类型/含义            | 用途                                                            |
| -------------------- | -------------------- | --------------------------------------------------------------- | ------------------------------------------------- |
| `terminalServers`    | terminal server 列表 | 保存 system terminal 以及部分 direct terminal 数据。            |
| `selectedTerminalId` | 当前 terminal id/url | system terminal 使用 `id`；direct terminal 使用配置中的 `url`。 |
| `showControls`       | boolean              | 控制右侧面板显示与隐藏。                                        |
| `showFileNavPath`    | `string              | null`                                                           | 一次性文件预览信号，要求 `FileNav` 打开指定文件。 |
| `showFileNavDir`     | `string              | null`                                                           | 一次性目录刷新信号，要求 `FileNav` 刷新相关目录。 |
| `chatId`             | 当前 active chat id  | 传给 terminal HTTP API 的 `X-Session-Id`。                      |

`showFileNavPath` 和 `showFileNavDir` 是面向 `FileNav` 的前端信号。它们不直接发起请求，
而是由 `FileNav` 订阅后转换为对应 HTTP API 调用。

---

## 4. Terminal 选择与请求参数

用户选择 terminal 后，选择结果写入 `selectedTerminalId`。

`FileNav` 根据 `selectedTerminalId` 解析当前 terminal：

| 类型            | 匹配方式                                                | API base URL            | 鉴权                 |
| --------------- | ------------------------------------------------------- | ----------------------- | -------------------- |
| System terminal | `terminalServers[].id === selectedTerminalId`           | `terminal.url`          | `localStorage.token` |
| Direct terminal | `settings.terminalServers[].url === selectedTerminalId` | 用户配置的 terminal URL | 用户配置的 key       |

发送 chat completion 请求时，`Chat.svelte` 会把 terminal 相关信息放入 payload：

```ts
terminal_id: terminalEnabled ? (activeTerminalId ?? undefined) : undefined,
tool_servers: [
	...selected tool servers,
	...direct terminal servers
],
session_id: $socket?.id,
chat_id: _chatId || undefined
```

这些字段用于后端选择 terminal、关联当前 socket session 和当前 chat session。

---

## 5. Chat 事件到文件预览信号

`Chat.svelte` 在 mount 时注册 Open WebUI chat socket 事件：

```ts
$socket?.on('events', chatEventHandler);
```

destroy 时取消注册：

```ts
$socket?.off('events', chatEventHandler);
```

`chatEventHandler` 先按 active chat 过滤事件：

```ts
if (event.chat_id === $chatId) {
	// process active chat event
}
```

当事件类型以 `terminal:` 开头时，进入 terminal chat 事件处理逻辑。

### `terminal:display_file`

该事件表示工具执行产出了可展示文件。

流转顺序：

1. `chatEventHandler` 收到 active chat 的 `terminal:display_file`。
2. `terminalEventHandler` 读取 `data.path`。
3. 如果 assistant message 仍在生成中，路径暂存到 `pendingTerminalDisplayFiles`。
4. assistant completion 到 `done` 后，`flushPendingTerminalDisplayFile(message.id)` 取出路径。
5. `flushPendingTerminalDisplayFile()` 调用 `openTerminalPreview(path)`。
6. `openTerminalPreview()` 调用 `displayFileHandler(path, { showControls, showFileNavPath })`。
7. `displayFileHandler()` 设置 `showControls = true`，并写入 `showFileNavPath = path`。
8. `FileNav` 消费 `showFileNavPath`，开始目录查询和文件预览。

### `terminal:write_file` / `terminal:replace_file_content`

该事件表示 terminal 写入或替换了文件内容。

前端处理：

```ts
showFileNavDir.set(data.path);
```

`FileNav` 收到后根据当前目录和选中文件状态决定是否刷新。

### `terminal:run_command`

该事件表示 terminal 执行了命令。

前端处理：

```ts
showFileNavDir.set('/');
```

`FileNav` 收到后刷新可见目录上下文。

---

## 6. Terminal 文件 HTTP API

terminal 文件浏览和预览由 HTTP API 完成。

用户观察到的典型请求：

```text
GET http://localhost:3000/api/v1/terminals/local-system/files/list?directory=%2Fhome%2Ffe29e8a9%2Facc_reports%2F
GET http://localhost:3000/api/v1/terminals/local-system/files/view?path=%2Fhome%2Ffe29e8a9%2Facc_reports%2Fportfolio_Mice_20260624084440.pptx
```

这些请求对应：

| UI 动作                               | 前端函数                                      | API                                          |
| ------------------------------------- | --------------------------------------------- | -------------------------------------------- |
| 加载目录                              | `FileNav.loadDir()` -> `listFiles()`          | `GET /files/list?directory=<encoded-dir>`    |
| 预览二进制/Office/图片/PDF/音视频文件 | `FileNav.openEntry()` -> `downloadFileBlob()` | `GET /files/view?path=<encoded-file>`        |
| 预览文本文件                          | `FileNav.openEntry()` -> `readFile()`         | `GET /files/read?path=<encoded-file>`        |
| 获取当前工作目录                      | `getCwd()`                                    | `GET /files/cwd`                             |
| 保存当前工作目录                      | `setCwd()`                                    | `POST /files/cwd`                            |
| 上传文件                              | `uploadToTerminal()`                          | `POST /files/upload?directory=<encoded-dir>` |
| 删除文件或目录                        | `deleteEntry()`                               | `DELETE /files/delete?path=<encoded-path>`   |

文件预览顺序：

1. `FileNav` 收到目标文件路径。
2. 将完整路径拆成目录和文件名。
3. 调 `loadDir(directory)` 加载包含该文件的目录。
4. `loadDir()` 调 `listFiles()`，发起 `GET /files/list?directory=...`。
5. 目录 entries 返回后，`openEntry(file)` 打开目标文件。
6. 对 PPTX 等 Office 文件，`openEntry()` 调 `downloadFileBlob()`。
7. `downloadFileBlob()` 发起 `GET /files/view?path=...`。
8. 前端拿到 blob 后按文件类型渲染预览，例如 PPTX 使用 `pptxToImages()`。

所有 terminal 文件 HTTP 请求都会设置：

```ts
Authorization: `Bearer ${apiKey}`;
```

如果当前存在 chat id，还会设置：

```ts
X-Session-Id: chatId
```

`X-Session-Id` 用于让 terminal 后端按 chat/session 维护 cwd 等上下文。

---

## 7. System Terminal URL 组织

System terminal 的 HTTP 请求通常通过 Open WebUI 后端代理。

例如：

```text
http://localhost:3000/api/v1/terminals/local-system/files/list
```

其中：

```text
/api/v1/terminals/local-system
```

是当前 system terminal 的 HTTP base URL。`src/lib/apis/terminal/index.ts` 在该 base URL
后拼接具体文件 API：

```text
/files/list
/files/view
/files/read
/files/cwd
```

Direct terminal 则使用用户配置的 terminal URL 作为 base URL。

---

## 8. 历史消息中的 `terminal-preview://` 链接

assistant 消息中可以包含 terminal 文件预览链接：

```text
terminal-preview:///home/fe29e8a9/acc_reports/file.pptx
```

`MarkdownInlineTokens.svelte` 会拦截该链接点击：

1. `preventDefault()` 阻止浏览器按普通链接跳转。
2. `showControls.set(true)` 打开右侧面板。
3. `showFileNavPath.set(path)` 发出文件预览信号。
4. 300ms 后再次写入同一个 `showFileNavPath`。

300ms retry 的作用是覆盖面板刚打开但 `FileNav` 尚未完成 mount 的时序场景。

---

## 9. FileNav 生命周期

`FileNav.svelte` mount 时执行：

1. 解析当前 `selectedTerminalId` 对应的 terminal URL 和鉴权信息。
2. 订阅 `showFileNavPath`。
3. 订阅 `showFileNavDir`。
4. 获取 terminal config。
5. 根据当前 `chatId` 获取 cwd。
6. 加载当前目录。
7. 注册键盘和页面可见性事件。

`FileNav.svelte` destroy 时执行：

1. 取消 `showFileNavPath` 订阅。
2. 取消 `showFileNavDir` 订阅。
3. 移除键盘和页面可见性事件。
4. revoke 文件预览使用的 object URL。

`chatId` 变化时，`FileNav` 的 reactive block 会重新处理目录上下文：

1. 对比当前 `chatId` 和 `prevChatId`。
2. 如果 chat 发生变化，重新获取当前 session cwd。
3. 调 `loadDir()` 加载对应目录。
4. 如果是空 chat 变成真实 chat id，则把当前 `savedPath` 写入新 session cwd。

---

## 10. XTerminal WebSocket 生命周期

`XTerminal.svelte` 负责交互式 shell，与文件预览 HTTP API 分离。

初始化流程：

1. 初始化 xterm.js `Terminal`。
2. 加载 `FitAddon` 和 `WebLinksAddon`。
3. 打开 terminal DOM 容器。
4. 注册 `term.onData()`，把键盘输入发给 WebSocket。
5. 注册 `term.onBinary()`，把二进制输入发给 WebSocket。
6. 注册 `term.onResize()`，把窗口尺寸变化发给 WebSocket。
7. 创建 `ResizeObserver`，让 xterm 跟随容器 resize。

连接流程：

1. 解析当前 terminal。
2. 通过 HTTP 创建 terminal shell session。
3. 如果存在 `chatId`，创建 session 时带 `X-Session-Id: chatId`。
4. 根据返回的 session id 创建 WebSocket。
5. WebSocket `open` 后发送 auth 消息。
6. WebSocket `message` 到达时写入 xterm。
7. WebSocket `open` 后启动 25s ping interval。

清理流程：

1. `disconnect()` 清理 ping interval。
2. `disconnect()` 关闭 WebSocket。
3. `onDestroy()` 调 `disconnect()`。
4. `onDestroy()` 断开 `ResizeObserver`。
5. `onDestroy()` dispose xterm instance。

---

## 11. Chat 切换时的前端清理

`Chat.svelte.navigateHandler()` 在加载另一个 `/c/:id` chat 时执行：

1. 保存当前 controls 参数。
2. `showControls.set(false)` 关闭右侧面板。
3. `showFileNavPath.set(null)` 清空待预览文件路径。
4. `pendingTerminalDisplayFiles.clear()` 清空当前 Chat 内暂存的 terminal display file。
5. 重置 prompt、files、tool/filter 选择和 feature 开关。
6. 调 `loadChat()` 加载目标 chat。

`Chat.svelte` 还订阅 `showControls`：

```ts
if (!value) {
	showCallOverlay.set(false);
	showArtifacts.set(false);
	showEmbeds.set(false);
	showFileNavPath.set(null);
}
```

右侧面板关闭时，`ChatControls` 下的 `FileNav` 和 `XTerminal` 会随条件渲染卸载，并执行各自
destroy cleanup。

---

## 12. 端到端文件预览示例

以文件：

```text
/home/fe29e8a9/acc_reports/portfolio_Mice_20260624084440.pptx
```

为例，自动预览链路如下：

1. 后端在 chat/tool 流程中发出 `terminal:display_file`，携带该 path。
2. `Chat.svelte` 收到 active chat 的 socket event。
3. `Chat.svelte` 在 assistant 完成后调用 `displayFileHandler(path, ...)`。
4. `displayFileHandler()` 打开右侧面板并写入 `showFileNavPath`。
5. `ChatControls.svelte` 渲染 Files tab 下的 `FileNav.svelte`。
6. `FileNav` 消费 `showFileNavPath`。
7. `FileNav` 拆分目录：

```text
/home/fe29e8a9/acc_reports/
```

8. `FileNav.loadDir()` 发起：

```text
GET /api/v1/terminals/local-system/files/list?directory=%2Fhome%2Ffe29e8a9%2Facc_reports%2F
```

9. `FileNav.openEntry()` 打开目标 PPTX。
10. `downloadFileBlob()` 发起：

```text
GET /api/v1/terminals/local-system/files/view?path=%2Fhome%2Ffe29e8a9%2Facc_reports%2Fportfolio_Mice_20260624084440.pptx
```

11. 前端读取 blob，并使用 PPTX 预览逻辑渲染内容。
