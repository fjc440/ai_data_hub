# open-terminal 单容器模式加固方案

## 1. 结论与边界

当前故障的根因是：`POST /api/terminals` 创建 shell 后，服务端只在 WebSocket 生命周期结束时回收；如果 WebSocket 从未 attach，活着的 shell 不会被清理。

真正的加固必须同时覆盖：

1. 前端正常关闭和“创建中取消”。
2. 服务端已创建但从未 attach 的会话。
3. WebSocket 异常断开后的会话。
4. 容量逼近上限、容器异常退出和宿主机重启。
5. `/home` 数据持久化、变更回滚和可观测性。

因此，“不改 open-terminal 源码”与“彻底修复未 attach 泄漏”互相冲突。本文选择可靠性优先：维护一个最小源码补丁并固定镜像 digest。每日重启仅作为补丁上线前的临时止损，不作为稳态回收机制。

## 2. 已确认问题

1. `POST /api/terminals` 会立即 spawn `script -qc sudo -i -u {user}` 并写入 `_terminal_sessions`。
2. `_cleanup_session()` 只在 WebSocket `finally` 中触发；WS 未 attach 时没有回收入口。
3. dead-session 剪枝只处理进程已退出的会话，无法回收活着的孤儿 shell。
4. 前端 `onDestroy -> disconnect()` 只关闭 WebSocket，没有主动 DELETE。
5. 前端 POST 创建会话期间发生销毁或切换时，旧请求仍可能返回并创建 WebSocket；仅提升 `sessionId` 变量不能解决该竞态。
6. 容器当前 `RestartPolicy=no`，异常退出或宿主机重启后不能自动恢复。

## 3. 成功标准

- 宿主机重启或容器异常退出后，open-terminal 自动恢复。
- 创建后未 attach 的会话在 60 秒内回收。
- WebSocket 正常或异常结束后，会话在 10 秒内回收。
- 前端在 POST 未完成时关闭或切换，不留下会话，也不创建过期 WebSocket。
- 正常关闭面板会主动 DELETE；DELETE 重复调用是安全的。
- 泄漏不会在一天内累积到 `MAX_TERMINAL_SESSIONS`，达到 70%/90% 时有告警。
- 重启和升级前后 `/home` 校验文件不丢失。
- 所有镜像、配置、宿主机任务均可审计和回滚。

## 4. 分层回收设计

### 4.1 服务端：会话状态机和 TTL（根因修复）

基于当前使用的 open-terminal 版本创建最小补丁镜像，不升级其他依赖。每个 session 至少记录：

- `created_at`
- `attached_at`
- `last_activity_at`
- `state`: `CREATED | ATTACHED | CLOSING | CLOSED`

增加后台 reaper，每 15 秒扫描一次：

- `CREATED` 且 60 秒内没有成功 attach：调用统一的 `_cleanup_session()`。
- WebSocket `finally`：立即调用同一清理函数。
- 进程已退出：立即清理 session 元数据。
- 清理函数必须幂等；DELETE、reaper 和 WS finally 并发执行时，只允许一次实际终止和移除。

约束：

- 不以“用户无键盘输入”作为 attached 会话的 idle 判定，避免误杀长时间运行的命令。
- attach 成功必须在认证完成后标记，不能在 TCP/WS 建连时提前标记。
- shutdown 时遍历并清理所有 session，给子进程短暂优雅退出窗口，随后强制终止。
- `DELETE /api/terminals/{session_id}` 对已删除会话返回 204 或 404 均可，前端按成功处理。

补丁必须包含单元测试：

- 未 attach 会话超时后被清理。
- 已 attach 会话不会被“未 attach TTL”误杀。
- DELETE、reaper、WS finally 并发时只清理一次。
- 清理后 shell 子进程和 session 元数据都不存在。

镜像要求：

- 使用内部仓库，例如 `registry.example/open-terminal:<upstream-version>-hardening.1`。
- 部署时固定不可变 digest，禁止生产使用 `latest`。
- 记录 upstream tag/commit、补丁 commit、构建时间和回滚 digest。

### 4.2 前端：主动释放并消除异步竞态

修改 `src/lib/components/chat/XTerminal.svelte`，保存当前连接上下文：

- `sessionId`
- DELETE URL 和认证头
- `AbortController`
- 单调递增的 `connectionGeneration`

连接规则：

1. 每次 `connect()` 生成新的 generation，并取消上一次 POST。
2. POST 返回后，先检查组件是否仍存活且 generation 仍是当前值。
3. 若已过期，立即 DELETE 刚创建的 session，且不得创建 WebSocket。
4. 创建 WebSocket 前把 session 上下文原子保存为当前连接。
5. `disconnect()` 先使 generation 失效并清空当前上下文，再关闭 WS、取消 POST、发送 DELETE。
6. DELETE 使用本地快照，避免旧连接删除新连接。
7. DELETE 使用 `fetch(..., { keepalive: true })`，但只视为尽力而为；最终回收由服务端 TTL 保证。
8. `disconnect()` 可重复调用，不抛错、不阻塞 UI。

路径保持现有约定：

- 直连：`DELETE {base}/api/terminals/{sessionId}`，使用 open-terminal API key。
- 代理：`DELETE {base}/terminals/{serverId}/api/terminals/{sessionId}`，使用 Open WebUI token；后端代理负责注入 terminal key 和 `X-User-Id`。

前端测试至少覆盖：

- POST 未返回时销毁组件，返回后不会建立 WS，并执行 DELETE。
- 快速切换 A -> B 时，A 的异步结果不会覆盖或删除 B。
- 正常关闭只针对当前 session 发起 DELETE。
- POST 失败、DELETE 失败不会造成未处理 Promise rejection。

### 4.3 宿主机：恢复、持久化和资源边界

变更前先记录现场，未通过持久化检查不得重启：

```bash
docker inspect open-terminal > /home/ubuntu/open-terminal-inspect.before.json
docker inspect open-terminal --format '{{json .Mounts}}'
docker inspect open-terminal --format '{{.Config.Image}} {{.Image}}'
docker inspect open-terminal --format '{{json .HostConfig}}'
```

确认 `/home` 映射到具名卷或明确的宿主机目录，并执行重启前后校验文件测试。

设置自动恢复：

```bash
docker update --restart unless-stopped open-terminal
docker inspect open-terminal --format '{{.HostConfig.RestartPolicy.Name}}'
```

生产容器必须设置经过压测确定的 CPU、内存和 PID 上限，避免单容器拖垮宿主机。不要在未建立资源监控前把 `MAX_TERMINAL_SESSIONS` 从 16 直接提高到 64。

### 4.4 监控与告警

服务端暴露或记录以下指标；若暂时不能接入指标系统，先通过结构化日志采集：

- 当前 session 总数，按 `CREATED/ATTACHED` 分类。
- 未 attach TTL 回收计数。
- DELETE 回收计数和失败计数。
- session 创建 429 计数。
- session 生命周期分布。
- open-terminal 容器重启次数、内存、CPU、PID 数。

告警建议：

- session 数达到上限 70% 持续 5 分钟：warning。
- 达到 90%、出现 429、reaper 连续失败或容器反复重启：critical。
- `CREATED` 最老年龄超过 90 秒：critical，表示 reaper 失效。

告警先通知值班人员，不自动提高上限。自动重启只用于明确的 reaper/服务失效恢复，并加 `flock`、冷却时间和每小时最大次数，避免重启循环。

## 5. 临时止损

服务端补丁部署前，可每天 04:00 重启以限制泄漏存活时间：

```cron
0 4 * * * /usr/bin/flock -n /run/open-terminal-reset.lock /usr/bin/docker restart open-terminal >> /home/ubuntu/open-terminal-reset.log 2>&1
```

前提：

- cron 所属用户具备 Docker 权限。
- 已验证 `/home` 持久化。
- 已通知 04:00 的在线终端会断开。
- 日志纳入 logrotate。

该任务不能防止高频泄漏在当天提前耗尽 16 个会话。服务端 TTL 验证通过并稳定观察 7 天后，应删除每日重启任务；保留 restart policy 和告警。

## 6. 发布顺序

### 阶段 A：现场保护和止损

1. 保存 inspect、镜像 digest、挂载、环境变量和资源配置。
2. 验证 `/home` 持久化。
3. 设置 `unless-stopped`。
4. 低峰期手动重启一次清理现存残留。
5. 临时安装带 `flock` 的每日重启任务。

通过门槛：容器恢复正常、校验文件仍存在、终端可新建并使用。

### 阶段 B：前端修复

1. 实现 generation、AbortController、过期结果 DELETE 和幂等 disconnect。
2. 运行针对性测试和 `svelte-check`，只报告改动文件诊断。
3. 浏览器验证直连和代理两种路径。

通过门槛：正常关闭、创建中关闭、快速切换三类场景均无残留。

### 阶段 C：服务端根因修复

1. 固定当前 upstream 版本并应用最小 TTL/reaper 补丁。
2. 构建、扫描并推送固定 digest 镜像。
3. 在测试环境完成并发和进程回收测试。
4. 低峰期替换生产容器，保持原 `/home` 挂载和已记录配置。

通过门槛：未 attach 会话 60 秒内回收，attached 会话不被误杀，重复清理安全。

### 阶段 D：观察和收口

1. 连续观察 7 天指标、429、容器重启和残留进程。
2. 验证 session 数不会持续单调增长。
3. 删除每日重启 cron。
4. 保留 restart policy、资源限制、监控和告警。

## 7. 验收用例

1. 创建终端并正常关闭：10 秒内 session 和进程消失。
2. POST 发出后立即关闭面板：不得建立 WS；60 秒内无残留。
3. 连续快速切换 20 次终端：最终只保留当前 attached session。
4. 使用错误 WS token：创建的 session 在 60 秒内回收。
5. 建连后断网或强制关闭浏览器：服务端最终回收 session。
6. DELETE 连续调用两次：无 500，无残留。
7. 让终端运行超过 60 秒的长命令：不得因未 attach TTL 被误杀。
8. 模拟 16 个并发创建：上限行为明确，释放后可再次创建。
9. 重启容器和宿主机：服务自动恢复，`/home` 校验文件存在。
10. 回滚旧镜像：挂载和配置不变，服务可恢复。

验收时同时检查服务端 session 指标和容器进程树，不能只依赖前端提示或 HTTP 日志。

## 8. 回滚

- 前端：回滚前端部署版本；服务端 TTL 仍保证最终回收。
- 服务端：按记录的旧 digest 重建容器，复用原 `/home` 挂载和环境配置。
- 若新 reaper 误杀 attached session：立即回滚镜像，恢复临时每日重启并保留告警。
- 任何回滚后都重新执行 `/home` 校验、终端创建、WS attach 和 DELETE 测试。

## 9. 不采用的做法

- 仅靠前端 DELETE：浏览器崩溃、断网和 CORS 预检下不可靠。
- 仅靠每日重启：无法阻止当天提前耗尽会话。
- 只提高 `MAX_TERMINAL_SESSIONS`：会掩盖泄漏并扩大 OOM/PID 风险。
- 按键盘 idle 时间杀 attached 会话：可能误杀长任务。
- 通过匹配进程命令批量 kill：容易误杀，且不能原子清理服务端 session 元数据。
