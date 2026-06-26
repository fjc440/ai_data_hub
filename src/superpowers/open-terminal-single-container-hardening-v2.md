# open-terminal 单容器模式加固方案 V2

> 本文是 `open-terminal-single-container-hardening.md` 的修订版。
> 主要修订：
> 1. 纠正根因定位——真实事故是单进程内存无界增长触发宿主机全局 OOM，而非会话计数耗尽。
> 2. 把容器资源限制提到第一优先级（零改源码、即时可回滚、唯一能兜住本次事故的措施）。
> 3. 推翻“不改源码与彻底修复互相冲突”的结论——在全代理路径下，回收逻辑可放在自有后端代理层实现，无需改 open-terminal 源码、无需构建补丁镜像。

## 0. 与 V1 的关键差异

| 维度 | V1 | V2 |
|------|----|----|
| 根因 | 未 attach 会话累积到 `MAX_TERMINAL_SESSIONS`(16) | **单 open-terminal 进程内存无界增长 → 487GB RSS → 宿主机全局 OOM**；会话计数耗尽是次要问题，事故日志中**没有出现 429** |
| 首要措施 | 补丁镜像 + 固定 digest | **容器 `--memory`/`--pids-limit` 硬限制**（零改源码、即时可回滚、能隔离本次事故） |
| 回收实现位置 | 修改 open-terminal 源码，构建补丁镜像 | **自有后端代理层 `terminals.py` 实现状态机 + reaper**，调用上游 DELETE |
| 是否改源码 | 必须 | **不必**（前提：全代理路径，已确认成立） |
| 资源限制时机 | 推迟到建立监控之后 | **第一步就做**，不依赖监控先行 |

## 1. 结论与边界

### 1.1 真实根因（修订）

事故内核日志（`problem trace/排查线索信息.md`）：

```
task=open-terminal, pid=2354104
Out of memory: Killed process 2354104 (open-terminal)
total-vm:490295952kB, anon-rss:487201132kB        ← 单进程 487 GB RSS
oom-kill:constraint=CONSTRAINT_NONE ... global_oom ← 宿主机全局 OOM，连带杀死 coredns/grafana/milvus
```

16 个空闲 shell 不可能产生 487 GB。这是 **open-terminal 单进程内的内存无界增长**，最可能的来源是 **PTY 输出无界缓冲**：某会话的 WebSocket 读取端已消失或拖慢，而其 shell 仍在持续输出，数据被缓冲在内存中且无人消费。单个失控/疯狂刷日志的孤儿会话即可在数秒内吃光内存。

因此存在**两个独立故障模式**，V1 只覆盖了其中之一：

| 故障模式 | 症状 | 本次事故是否命中 |
|---------|------|----------------|
| 会话**计数**耗尽 | 创建返回 HTTP 429 | 否——日志中无 429 |
| 会话**内存**体量失控 | 单进程 487 GB → 全局 OOM | **是** |

V1 的 60s TTL + 15s reaper 主要解决计数模式，**无法**阻止单个孤儿在一个 reaper 周期内缓冲数十 GB 内存。所以无论会话回收怎么做，容器级内存上限都是不可省略的。

### 1.2 “不改源码”可行性（修订）

已确认两个前提：

1. **生产终端仅走系统/代理路径**：所有 `POST`(创建) 与 `WS`(attach) 都经过自有后端 `backend/open_webui/routers/terminals.py`。
2. open-terminal 对外仅暴露 `POST` / `WS` / `DELETE`，**没有列出会话的接口**。

由（1），后端代理层是唯一能看到“每一次创建”和“每一次 attach”的节点，正好是状态机所需的两个事件源。因此 V1 中“在 open-terminal 源码内实现 TTL/reaper”的逻辑，可以**完整移到自有后端代理层**实现，由代理向上游发 `DELETE`。open-terminal 只需支持 `POST`/`WS`/`DELETE`（已满足），**无需列表接口**，因为代理层自身就是会话登记表。

结论修订：**“不改源码”与“彻底修复未 attach 泄漏”不冲突。** V1 的冲突前提（会话对外不可见）在全代理路径下不成立。

### 1.3 边界与未决项

- 由（2）无列表接口：后端代理只能可靠回收**自己创建并记录过**的会话。后端重启会丢失内存登记表，该窗口由容器内存上限和每日重启兜底（当前单 worker、无 Redis，详见 §4.1 存储选型）。
- 容器内存上限**不能**省略：它兜住内存模式，代理 reaper 兜住计数/未 attach 模式，两者互补，缺一不可。
- 直连路径（`__direct__`）若未来启用，将绕过后端代理，代理 reaper 对其失明。当前生产不使用，列为约束（见 §7）。

## 2. 已确认问题

1. `POST /api/terminals` 会立即 spawn shell 并写入上游会话表；WS 未 attach 时上游无回收入口。
2. 上游 `_cleanup_session()` 只在 WebSocket `finally` 触发。
3. 前端 `onDestroy -> disconnect()` 只关闭 WebSocket，没有主动 DELETE（`XTerminal.svelte:158-169`）。
4. 前端 POST 创建期间销毁或切换时，旧请求仍可能返回并创建 WebSocket；仅提升变量不能解决竞态。
5. 容器无内存 cgroup 限制（`constraint=CONSTRAINT_NONE`）→ 单容器内存失控会拖垮整个宿主机。
6. 容器 `RestartPolicy=no`，异常退出或宿主机重启后不能自动恢复。

## 3. 成功标准

- **容器内存/PID 有硬上限**；open-terminal 内存失控时只杀自己，不触发宿主机全局 OOM。
- 宿主机重启或容器异常退出后，open-terminal 自动恢复。
- 创建后未 attach 的会话在 TTL（默认 60 秒）内被后端代理回收。
- WebSocket 正常或异常结束后，会话在 10 秒内回收。
- 前端在 POST 未完成时关闭或切换，不留下会话，也不创建过期 WebSocket。
- 正常关闭面板会主动 DELETE；DELETE 重复调用安全。
- 当前单 worker 下用进程内会话表即可正确回收；未来横向扩展（多 worker/多实例）时，attach 事件不会被另一个 worker 的 reaper 误判为未 attach 而误删活跃会话。
- 泄漏不会累积到 `MAX_TERMINAL_SESSIONS`；达到 70%/90% 有告警。
- 重启和升级前后 `/home` 校验文件不丢失。

## 4. 分层回收设计

### 4.1 后端代理层：会话状态机 + TTL reaper（根因修复，零改上游源码）

在 `backend/open_webui/routers/terminals.py` 内实现，open-terminal 镜像不动。

**会话登记表**，每条记录：

- `session_id`
- `server_id`
- `user_id`
- `created_at`
- `attached`: bool（默认 False）
- `attached_at`

**三个写入点**：

1. `proxy_terminal` 中，当代理的请求是 `POST /api/terminals` 且上游返回 2xx：解析 `session.id`，写入记录 `attached=False, created_at=now`。
2. `ws_terminal` 中，当上游 `ws_connect` 成功且首条 auth 完成：把该 `session_id` 标记 `attached=True, attached_at=now`。**必须在认证完成后标记**，不能在 WS accept/TCP 建连时提前标记。
3. `ws_terminal` 的 `finally`：标记会话关闭并从表中移除（或交给 reaper 统一回收）。

**后台 reaper**（FastAPI startup 时拉起的 asyncio task，每 ~15s 扫描一次）：

- `attached=False` 且 `created_at` 超过 TTL（默认 60s）：向上游发 `DELETE {base}/api/terminals/{id}`（复用 connection key 和 §4.2 的 URL 约定），成功或 404 后移除记录。
- DELETE 必须幂等；与 WS finally、前端主动 DELETE 并发时只允许一次实际删除。

**存储选型（基于已核对的当前部署）**：

已核对当前部署实际状态：

- **单 worker**：`backend/start.sh:73` 默认 `UVICORN_WORKERS=1`，`.env` 未覆盖。
- **未部署 Redis**：`.env` 无 `REDIS_URL`/`WEBSOCKET_MANAGER`，`docker-compose.yaml` 无 redis 服务。Redis 仅出现在 `bare-metal-multi-instance-deployment.md` / `dual-vm-ha-deployment.md` 两份**未落地的规划文档**中。

因此当前拓扑下：

- **会话登记表用进程内 dict 即可，不需要 Redis。** 单进程同时处理每一次 POST 和每一次 WS attach，下面的多 worker 误删竞态在当前部署中**不会发生**。
- 进程内 dict 唯一的代价：**后端重启丢失登记表**。该窗口由容器内存上限（§4.3.1）和每日重启（§5）兜底，可接受。

**多 worker 误删竞态（仅当未来横向扩展时适用）**：

> 一旦后端跑多个 uvicorn/gunicorn worker 或多实例（即 `bare-metal-multi-instance-deployment.md` 的规划落地），进程内 dict 是 per-worker 的：`POST` 落在 worker A、`WS` attach 落在 worker B 时，worker A 永远看不到 `attached=True`，其 reaper 会**误删一个正在使用的会话**——比现状更糟。

因此：

- 当前（单 worker、无 Redis）：用进程内 dict。
- 未来 worker > 1 或多实例：会话登记表必须迁到 **Redis**（届时本就要为 WS pub/sub 引入 Redis，复用即可），不能用本地 dict。
- 实现时把存储抽象成一个接口（`get/set/list/delete` 会话记录），dict 与 Redis 两种后端可切换，避免未来重写 reaper 逻辑。

**约束**：

- 不以“用户无键盘输入”作为 attached 会话的 idle 判定，避免误杀长任务。
- `DELETE` 对已删除会话返回 204 或 404 均按成功处理。
- reaper 单次 DELETE 失败不能让整个 reaper 退出（`try/except` 包裹单条）。

**测试**：

- 未 attach 会话超过 TTL 后被 reaper DELETE。
- 已 attach 会话不被未 attach TTL 误杀。
- POST 成功记录、WS attach 翻转状态、WS finally 移除，三个写入点行为正确。
- 多 worker 场景（仅未来横向扩展、启用 Redis 后才需测）：A 创建、B attach 后，A 的 reaper 不删该会话。
- DELETE、reaper、WS finally 并发只回收一次。

### 4.2 前端：主动释放并消除异步竞态

> 本节与 V1 §4.2 一致，保留。

修改 `src/lib/components/chat/XTerminal.svelte`，保存当前连接上下文：`sessionId`、DELETE URL 和认证头、`AbortController`、单调递增的 `connectionGeneration`。

连接规则：

1. 每次 `connect()` 生成新 generation，并取消上一次 POST。
2. POST 返回后，先检查组件是否仍存活且 generation 仍是当前值。
3. 若已过期，立即 DELETE 刚创建的 session，且不创建 WebSocket。
4. 创建 WebSocket 前把 session 上下文原子保存为当前连接。
5. `disconnect()` 先使 generation 失效并清空当前上下文，再关闭 WS、取消 POST、发送 DELETE。
6. DELETE 使用本地快照，避免旧连接删除新连接。
7. DELETE 使用 `fetch(..., { keepalive: true })`，仅作尽力而为；最终回收由后端 TTL 保证。
8. `disconnect()` 可重复调用，不抛错、不阻塞 UI。

路径约定：

- 直连：`DELETE {base}/api/terminals/{sessionId}`，open-terminal API key。
- 代理：`DELETE {base}/terminals/{serverId}/api/terminals/{sessionId}`，Open WebUI token；后端代理注入 terminal key 和 `X-User-Id`。

前端测试：POST 未返回时销毁不建 WS 并 DELETE；快速切换 A→B 时 A 不覆盖/删除 B；正常关闭只 DELETE 当前 session；POST/DELETE 失败不产生未处理 rejection。

### 4.3 宿主机：内存边界（第一优先级）、恢复、持久化

**4.3.1 容器资源硬限制（最高优先级，零改源码、即时可回滚）**

事故 `constraint=CONSTRAINT_NONE ... global_oom` 表明容器无内存 cgroup 限制，导致单容器失控拖垮宿主机。这是唯一能隔离本次事故的措施，必须最先做：

```bash
docker update --memory 4g --memory-swap 4g --pids-limit 2048 \
              --restart unless-stopped open-terminal
docker inspect open-terminal --format \
  '{{.HostConfig.Memory}} {{.HostConfig.PidsLimit}} {{.HostConfig.RestartPolicy.Name}}'
```

效果：open-terminal 内存再失控时，被 cgroup 单独 OOM-kill（配合 `unless-stopped` 自动重启），不再触发宿主机全局 OOM。`--memory` 具体值按压测和正常并发确定，4g 为起点。

> 与 V1 不同：**不**推迟到“建立监控之后再设上限”。上限本身就是兜底，监控是观测，二者不互为前提。

**4.3.2 现场保护与持久化校验**（重启前必做）

```bash
docker inspect open-terminal > /home/ubuntu/open-terminal-inspect.before.json
docker inspect open-terminal --format '{{json .Mounts}}'
docker inspect open-terminal --format '{{.Config.Image}} {{.Image}}'
docker inspect open-terminal --format '{{json .HostConfig}}'
```

确认 `/home` 映射到具名卷或明确宿主机目录，执行重启前后校验文件测试，未通过不得重启。

### 4.4 监控与告警

后端代理暴露/记录：当前 session 总数（按 `attached` 分类）、未 attach TTL 回收计数、DELETE 成功/失败计数、429 计数、session 生命周期分布；容器内存/PID/重启次数（容器级，与 §4.3.1 上限配套，观察是否频繁触限）。

告警：session 数达上限 70% 持续 5 分钟 → warning；达 90%、出现 429、reaper 连续失败、容器反复重启或频繁触内存上限 → critical；最老 `attached=False` 会话年龄超 90s → critical（reaper 失效）。

告警先通知值班，不自动提高上限。

## 5. 临时止损

后端 reaper 上线前，可每天 04:00 重启限制泄漏存活时间：

```cron
0 4 * * * /usr/bin/flock -n /run/open-terminal-reset.lock /usr/bin/docker restart open-terminal >> /home/ubuntu/open-terminal-reset.log 2>&1
```

前提：cron 用户具备 Docker 权限；已验证 `/home` 持久化；已通知 04:00 会断开在线终端；日志纳入 logrotate。

> 注意：**容器内存上限（§4.3.1）不是临时止损，是常驻措施**，不随 reaper 上线删除。每日重启在 reaper 稳定观察 7 天后删除。

## 6. 发布顺序

### 阶段 A：现场保护与内存隔离（最高优先级）

1. 保存 inspect、镜像 digest、挂载、环境变量、资源配置。
2. 验证 `/home` 持久化。
3. **设置 `--memory`/`--pids-limit` 硬限制 + `unless-stopped`。**
4. 低峰期手动重启一次清理现存残留。
5. 临时安装带 `flock` 的每日重启任务。

通过门槛：容器有内存/PID 上限且恢复正常、校验文件仍在、终端可新建并使用。

### 阶段 B：前端修复

1. 实现 generation、AbortController、过期结果 DELETE、幂等 disconnect。
2. 运行针对性测试和 `svelte-check`，只报告改动文件诊断。
3. 浏览器验证代理路径（直连当前不启用）。

通过门槛：正常关闭、创建中关闭、快速切换三类场景均无残留。

### 阶段 C：后端代理层根因修复（替代 V1 的补丁镜像）

1. 当前单 worker、无 Redis，会话表用进程内 dict（存储抽象成接口，未来横向扩展再切 Redis）。
2. 在 `terminals.py` 实现三写入点 + reaper task。
3. 测试环境完成并发、attach 翻转、误删防护、重复清理测试。
4. 灰度上线，不动 open-terminal 镜像。

通过门槛：未 attach 会话 TTL 内回收，attached 会话不被误杀，多 worker 下不误删，重复清理安全。

> 与 V1 差异：**无需构建/扫描/推送/固定 digest 补丁镜像，无需替换生产容器**，回滚即回滚后端部署版本。

### 阶段 D：观察与收口

1. 连续观察 7 天：内存触限次数、429、容器重启、残留进程、session 数趋势。
2. 验证 session 数不持续单调增长。
3. 删除每日重启 cron。
4. **保留**容器资源上限、restart policy、监控、告警。

## 7. 验收用例

1. 创建终端并正常关闭：10 秒内 session 和进程消失。
2. POST 发出后立即关闭面板：不建立 WS；TTL 内无残留。
3. 连续快速切换 20 次：最终只保留当前 attached session。
4. 使用错误 WS token：创建的 session 在 TTL 内回收。
5. 建连后断网或强制关闭浏览器：后端最终回收 session。
6. DELETE 连续调用两次：无 500，无残留。
7. 终端运行超过 TTL 的长命令：不因未 attach TTL 误杀。
8. **内存压测**：单会话疯狂输出/分配内存，容器被单独 OOM-kill 并自动重启，**宿主机其它服务不受影响**（对照事故中 coredns/grafana/milvus 被连带杀死）。
9. **多 worker 误删防护**（若启用）：worker A 创建、worker B attach，A 的 reaper 不删该活跃会话。
10. 重启容器和宿主机：服务自动恢复，`/home` 校验文件存在。

验收时同时检查后端 session 指标、容器内存/PID 触限情况和容器进程树，不只看前端提示或 HTTP 日志。

## 8. 回滚

- 资源上限：`docker update --memory 0 --pids-limit -1` 解除（一般无需，上限是兜底）。
- 前端：回滚前端部署版本；后端 TTL 仍保证最终回收。
- 后端 reaper：回滚后端部署版本；容器内存上限仍兜住内存模式。
- 任何回滚后重新执行 `/home` 校验、终端创建、WS attach、DELETE 测试。

## 9. 不采用的做法

- 仅靠前端 DELETE：浏览器崩溃、断网、CORS 预检下不可靠。
- 仅靠每日重启：无法阻止当天提前耗尽会话，也无法阻止单会话内存失控。
- 只提高 `MAX_TERMINAL_SESSIONS`：掩盖泄漏并扩大 OOM/PID 风险。
- **只做会话回收、不设容器内存上限**：无法阻止单个孤儿在一个 reaper 周期内吃光宿主机内存（本次事故正是此模式）。
- **修改 open-terminal 源码构建补丁镜像**：在全代理路径下没有必要；代理层即可承担回收，且无镜像构建/扫描/digest/回滚负担。
- 进程内 dict 跨多 worker 共享会话状态：会因 attach 事件落在不同 worker 而误删活跃会话。
- 按键盘 idle 时间杀 attached 会话：可能误杀长任务。
- 通过匹配进程命令批量 kill：易误杀，且不能原子清理会话元数据。
