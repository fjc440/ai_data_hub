# Open WebUI 双 VM 主备（高可用）部署方案 —— A/B/C 三套落地对比

> 场景：单台 workstation 上开 2 个 VM，每 VM 装服务，前置 Nginx。**目标是高可用（主备故障切换），不是并发负载均衡。**
> 前置说明：主备 = 同一时刻只有主在干活，主挂了备顶上。三套方案的本质区别是**「备机的数据从哪来、丢不丢、切换快不快」**。
> 文档版本：v1　|　日期：2026-06-23　|　配套文档：`bare-metal-multi-instance-deployment.md`（容器并发 LB 版）

---

## 0. 先厘清一个概念（决定整份文档的前提）

| 概念 | 含义 | 同时几台干活 | 本文档 |
|------|------|------------|--------|
| **负载均衡 (LB)** | 多实例**同时**分摊同一批用户流量 | N 台 | ❌ 不是本文档 |
| **高可用 (HA) / 主备** | 主力 1 台，备机待命，主挂切备 | 1 台（备机闲置或只读） | ✅ 本文档 |

> ⚠️ **必须先认同这一点再往下看**：主备模式下第二个 VM 在正常时段是**不分摊流量**的（A/B 方案备机可承担只读，C 方案备机完全闲置）。它买的是「宕机时间从几小时降到几十秒」，不是「吞吐翻倍」。如果你真正想要的是吞吐翻倍 / 并发分摊，请回到容器并发 LB 版文档——VM 主备给不了那个。

三套方案共享同一个「故障切换」骨架，区别只在数据层：

```
            ┌─────────────────────────────────────────┐
            │            workstation (宿主机)            │
  client ─► │   ┌─────────────┐                          │
            │   │    Nginx     │ ← 健康检查 + 主备切换      │
            │   │ (宿主机上跑)  │   backup 指令              │
            │   └──┬───────┬──┘                          │
            │      │ 主     │ 备(故障时启用)               │
            │   ┌──▼──┐  ┌──▼──┐                          │
            │   │VM-1 │  │VM-2 │   ← app 层(三套相同)       │
            │   └──┬──┘  └──┬──┘                          │
            │      │        │                            │
            │   【数据层差异：A / B / C 三套不同 ↓】        │
            └─────────────────────────────────────────┘
```

**共享的 Nginx 主备配置**（A/B/C 通用，差别仅 upstream 指向）：

```nginx
upstream owui_ha {
    server VM1_IP:8080 max_fails=2 fail_timeout=10s;          # 主
    server VM2_IP:8080 backup;                                 # 备：仅当主全挂才启用
    keepalive 32;
}
server {
    listen 80;
    location / {
        proxy_pass http://owui_ha;
        proxy_next_upstream error timeout http_502 http_503;   # 主出错自动转备
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 3600s;
        proxy_buffering off;                                   # 流式回复必须关
    }
}
```

> `backup` 关键字是主备的核心：备机平时不接流量，主全部失败才上。三套方案的 Nginx 段几乎一致，**真正的工程差异全在数据层**，下面逐一展开。

---

# 方案 A：宿主共享数据（推荐）

## A.1 架构

数据服务（PostgreSQL + Redis + Ollama）**装在宿主机**，两个 VM 只跑无状态的 open-webui app，都连宿主机的数据层。

```
┌──────────────────────────────────────────────────┐
│                  workstation 宿主机                  │
│                                                    │
│   Nginx ──┬─► VM-1 (app, 主) ──┐                    │
│           └─► VM-2 (app, 备) ──┤                    │
│                                ▼                    │
│        ┌──────────────────────────────────┐        │
│        │ 宿主机数据层(host network):        │        │
│        │  PostgreSQL+pgvector  :5432        │        │
│        │  Redis                :6379        │        │
│        │  Ollama (独占 GPU)     :11434       │        │
│        └──────────────────────────────────┘        │
│                       │                            │
│                       └─► 阿里云 OSS (已接入)         │
└──────────────────────────────────────────────────┘
```

VM 通过宿主机的网桥地址（如 `192.168.122.1`，libvirt 默认 virbr0 网关）访问数据层。

## A.2 落地步骤

**宿主机侧：**

1. 装 KVM/libvirt：`apt install qemu-kvm libvirt-daemon-system virtinst`
2. 宿主机跑数据层（用 docker 起最省事，与 app 互不污染环境）：
   ```yaml
   # 宿主机 /opt/owui-data/docker-compose.yml
   services:
     postgres:
       image: pgvector/pgvector:pg16
       network_mode: host                      # 暴露给 VM 访问
       environment: [POSTGRES_DB=openwebui, POSTGRES_USER=owui, POSTGRES_PASSWORD=${PG_PWD}]
       volumes: [pgdata:/var/lib/postgresql/data]
       restart: unless-stopped
     redis:
       image: redis:7-alpine
       network_mode: host
       command: redis-server --appendonly yes
       restart: unless-stopped
     ollama:
       image: ollama/ollama:latest
       network_mode: host
       deploy: { resources: { reservations: { devices: [{driver: nvidia, count: all, capabilities: [gpu]}] } } }
       volumes: [ollama:/root/.ollama]
       restart: unless-stopped
   volumes: { pgdata: {}, ollama: {} }
   ```
3. PG 开放 VM 网段访问：`pg_hba.conf` 加 `host all all 192.168.122.0/24 scram-sha-256`，`listen_addresses='*'`。

**VM 侧（VM-1 / VM-2 配置完全相同）：**

4. 每个 VM 装 docker，只跑 app：
   ```yaml
   services:
     open-webui:
       image: ghcr.io/open-webui/open-webui:main
       ports: ["8080:8080"]
       environment:
         - DATABASE_URL=postgresql://owui:${PG_PWD}@192.168.122.1:5432/openwebui
         - VECTOR_DB=pgvector
         - PGVECTOR_DB_URL=postgresql://owui:${PG_PWD}@192.168.122.1:5432/openwebui
         - REDIS_URL=redis://192.168.122.1:6379/0
         - ENABLE_WEBSOCKET_SUPPORT=true
         - WEBSOCKET_MANAGER=redis
         - WEBSOCKET_REDIS_URL=redis://192.168.122.1:6379/0
         - WEBUI_SECRET_KEY=${SHARED_SECRET}      # 两 VM 必须相同
         - OLLAMA_BASE_URL=http://192.168.122.1:11434
       restart: unless-stopped
   ```
5. 宿主机 Nginx 按 §0 配置，主 = VM-1，备 = VM-2。

## A.3 故障切换行为

| 故障对象 | 影响 | 切换 |
|---------|------|------|
| VM-1 (主 app) 崩 | Nginx 健康检查失败，~10s 内切 VM-2 | ✅ 自动，数据零丢失(RPO=0)，用户重连即恢复 |
| VM-2 (备) 崩 | 无感知（平时不接流量） | 修复即可 |
| 宿主数据层崩 | **两 VM 都受影响** | ❌ 这是本方案单点，见 A.5 |

## A.4 优点

- **RPO=0（零数据丢失）**：数据只有一份，在宿主机，切 app 不动数据。
- **解决单 GPU 难题**：Ollama 在宿主独占 GPU，两 VM 都能调用，无需 GPU 直通分配。
- **切换快**：app 无状态，Nginx 健康检查秒级切换，无需手动介入。
- **备机可转只读分流**（进阶）：因数据共享，备机其实具备随时承接读流量的能力，可平滑升级为真 LB。
- **资源省**：数据层只一份，不像 B 要双份 PG。

## A.5 缺点 / Tradeoff

- **数据层是新单点**：PG/Redis 在宿主机只有一份，它崩则全崩。app 层高可用了，数据层没有。→ 对策：宿主数据层做本地主从或频繁备份；但单机终究是单机。
- **环境隔离打折**：数据层在宿主机（虽用 docker 隔离），不像 C 那样每 VM 完全自包含。
- **网络依赖**：VM↔宿主走虚拟网桥，配置 `pg_hba` / 防火墙时容易踩坑。
- **偏离"VM 装完整服务"原话**：app 和数据被拆开了，VM 里不是"完整栈"。

---

# 方案 B：VM 间 PostgreSQL 流复制

## B.1 架构

每个 VM 自带**完整栈**（app + PG + Redis）。VM-1 的 PG 作为 primary，通过**流复制 (streaming replication)** 实时同步到 VM-2 的 PG（standby）。主挂时，VM-2 的 standby 提升为 primary。

```
┌──────────────────────────────────────────────────┐
│                  workstation 宿主机                  │
│                                                    │
│   Nginx ──┬─► VM-1 [app + PG(primary) + Redis] 主   │
│           │              │ WAL 流复制 ↓             │
│           └─► VM-2 [app + PG(standby) + Redis] 备   │
│                                                    │
│   GPU: 直通给 VM-1，或宿主共享(见 B.5)              │
│                       └─► 阿里云 OSS (已接入)         │
└──────────────────────────────────────────────────┘
```

## B.2 落地步骤

**VM-1（primary）PG 配置：**

1. `postgresql.conf`：
   ```
   wal_level = replica
   max_wal_senders = 3
   wal_keep_size = 512MB
   ```
2. `pg_hba.conf`：允许 VM-2 复制连接
   ```
   host replication replica VM2_IP/32 scram-sha-256
   ```
3. 创建复制用户：`CREATE ROLE replica WITH REPLICATION LOGIN PASSWORD '...';`

**VM-2（standby）：**

4. 用 `pg_basebackup` 拉基线：
   ```bash
   pg_basebackup -h VM1_IP -U replica -D /var/lib/postgresql/data -R -P
   ```
   `-R` 自动生成 `standby.signal` + `primary_conninfo`，VM-2 启动后进入只读 standby，持续追主。

**故障切换（手动或脚本）：**

5. 主挂 → 在 VM-2 执行 `pg_ctl promote`（或 `SELECT pg_promote();`），standby 升 primary。
6. VM-2 的 app 本就连本机 PG，自动可写。Nginx `backup` 把流量转到 VM-2。
7. ⚠️ Redis 状态不复制，切换后 WS 连接需重连（可接受）。

**进阶（自动切换）**：引入 `repmgr` 或 `Patroni`（需额外 etcd/consul），实现 standby 自动 promote。单机双 VM 上 Patroni 偏重，通常手动 promote 即可。

## B.3 故障切换行为

| 故障对象 | 影响 | 切换 |
|---------|------|------|
| VM-1 整体崩 | standby 落后量内的数据可能丢（异步复制，RPO≈秒级） | ⚠️ 需 promote VM-2，手动或 repmgr 自动 |
| VM-1 仅 app 崩、PG 还活 | 尴尬：Nginx 切 VM-2，但 VM-2 PG 是只读 standby → **需先 promote** | ⚠️ 不能纯靠 Nginx，要协调 |
| 同步复制模式 | RPO=0 但主每次写要等备确认，**主写延迟上升** | tradeoff：一致性 vs 性能 |

## B.4 优点

- **VM 自包含**：每 VM 是完整栈，符合"VM 装完整服务"的原意，隔离性好。
- **数据冗余**：两份物理数据，宿主或单 VM 磁盘故障不致命。
- **可调一致性**：异步复制（快、可能丢秒级）vs 同步复制（RPO=0、主变慢），按需选。

## B.5 缺点 / Tradeoff

- **运维最重**：要懂 PG 复制、WAL、promote、可能还要 repmgr/Patroni。出故障时心智负担最高。
- **切换不纯自动**：app 崩和 PG 崩要分开处理；standby promote 后还要防"脑裂"（旧主复活变双主）。
- **GPU 仍是问题**：每 VM 想独立完整就各要 GPU，单卡直通只能给一个 → 实际还是得把 Ollama 挪到宿主共享（退化成 A 的 GPU 处理），或备机无 GPU（切换后推理能力下降）。
- **Redis 不在复制范围**：WS/session 状态切换后丢，需重连。
- **双份资源**：两套 PG 各占内存/磁盘。

---

# 方案 C：定时同步温备（最贴近"VM 装完整服务"原话）

## C.1 架构

每个 VM 装**完整独立服务**（可保留 SQLite，无需上 PG）。VM-1 是主，定时（如每 5 分钟）把数据快照同步到 VM-2。VM-2 平时**完全闲置**，主挂时用最近一次快照顶上。

```
┌──────────────────────────────────────────────────┐
│                  workstation 宿主机                  │
│                                                    │
│   Nginx ──┬─► VM-1 [完整服务 + SQLite/data] 主      │
│           │         │ 定时 rsync/dump (cron 5min)  │
│           │         ▼                              │
│           └─► VM-2 [完整服务 + data 副本] 冷/温备    │
│                                                    │
│                       └─► 阿里云 OSS (已接入)         │
└──────────────────────────────────────────────────┘
```

## C.2 落地步骤

1. 两 VM 各装完整 open-webui（沿用你现在的单机部署方式，几乎零改造）。
2. VM-1 上 cron 定时同步 data 目录到 VM-2：
   ```bash
   # VM-1 crontab，每 5 分钟
   */5 * * * * sqlite3 /app/backend/data/webui.db ".backup '/tmp/webui.bak'" && \
               rsync -az /tmp/webui.bak /app/backend/data/uploads/ \
               ubuntu@VM2_IP:/app/backend/data/
   ```
   > SQLite 必须用 `.backup` 命令做一致性快照，**不能直接 rsync 活动中的 .db 文件**（会拷到半写状态损坏）。
3. VM-2 平时不启动 app（冷备）或启动但不接流量（温备，Nginx `backup`）。
4. 主挂 → Nginx 自动切 VM-2 → VM-2 用最近快照提供服务。
5. ⚠️ 切换后产生的新数据在 VM-2，主修复后需**反向同步**，否则数据回滚。

## C.3 故障切换行为

| 故障对象 | 影响 | 切换 |
|---------|------|------|
| VM-1 崩 | **丢失最近一个同步周期的数据**（最多 5 分钟的对话/上传）| ⚠️ 自动切 VM-2，但数据回退到上次快照点 |
| 切换后主复活 | 双方数据分叉，需人工决定以谁为准 | ❌ 需手动反向同步，易出错 |

## C.4 优点

- **最简单、改造最小**：完全沿用你现在的单机部署，连 SQLite 都不用换，只加一个 cron + rsync。
- **VM 完全自包含**：100% 符合"VM 装完整服务"的字面意思，隔离最彻底。
- **无新增组件**：不用学 PG 复制、不用配 Redis 共享。
- **上手最快**：今天就能落地。

## C.5 缺点 / Tradeoff

- **会丢数据（RPO = 同步周期）**：故障时丢最近 5 分钟（或你设的周期）。对聊天服务 = 用户最近几条对话/刚传的文件没了。缩短周期可缓解，但越频繁同步开销越大。
- **切换后数据分叉**：主备都可能产生独立数据，复活后合并是人工活，**最易出运维事故**。
- **SQLite 并发上限低**：没解决你原始的环境/性能问题，只是加了个备份。高并发下 SQLite 本身会成瓶颈。
- **备机资源闲置**：VM-2 平时纯占资源不干活，利用率最低。
- **"温备"切换可能有冷启动**：若 VM-2 app 没常驻，切换时要等启动，RTO 上升。

---

## 三套方案横向对比（决策核心）

| 维度 | A 宿主共享 | B PG 流复制 | C 定时温备 |
|------|----------|------------|-----------|
| **数据丢失 (RPO)** | ✅ 0（零丢失）| 🟡 异步≈秒级 / 同步=0 | ❌ 一个周期（如 5min）|
| **切换速度 (RTO)** | ✅ 秒级自动 | 🟡 需 promote，手动/repmgr | 🟡 自动切但可能冷启动 |
| **落地复杂度** | 🟡 中（拆数据层 + 网络）| ❌ 高（PG 复制 + promote + 防脑裂）| ✅ 低（cron + rsync）|
| **改造量** | 🟡 中（需上 PG/Redis）| ❌ 大（双 PG + 复制）| ✅ 极小（沿用现状）|
| **VM 自包含度** | ❌ 低（app/数据分离）| ✅ 高（完整栈）| ✅ 最高（完全独立）|
| **GPU 单卡问题** | ✅ 已解决（宿主共享）| ❌ 仍存在（要退化到宿主）| ❌ 仍存在 |
| **数据冗余** | ❌ 单份（宿主单点）| ✅ 双份物理 | ✅ 双份（滞后）|
| **切换后数据分叉风险** | ✅ 无（共享一份）| 🟡 防脑裂 | ❌ 高（需反向同步）|
| **备机能否转只读分流** | ✅ 能（易升级真 LB）| 🟡 standby 可读 | ❌ 不能 |
| **运维心智负担** | 🟡 中 | ❌ 高 | ✅ 低 |
| **解决原始环境冲突** | ✅ | ✅ | 🟡 部分（仍 SQLite）|

---

## 关键 Tradeoff 总结（一句话版）

- **A** = 拿"数据层单点"换"零丢失 + 秒级切换 + 顺手解决 GPU"。**最平衡，推荐。**
- **B** = 拿"最高运维复杂度"换"VM 完全自包含 + 物理数据双份"。教科书级 HA，但单机双 VM 上性价比低，且 GPU 问题绕不开。
- **C** = 拿"丢几分钟数据 + 分叉风险"换"几乎零改造 + 今天能上"。最省事，但对聊天服务"丢最近对话"和"切换后数据打架"是真实痛点。

---

## 横切问题：三套方案都要面对

1. **GPU 单卡直通**：单块 GPU 用 VFIO 通常只能直通给一个 VM。
   - A 天然规避（Ollama 在宿主）。
   - B/C 若要 VM 自包含跑推理，要么放弃备机 GPU、要么把 Ollama 挪宿主（退化成 A 的处理）。
   - 这是"VM 装完整服务"在有 GPU 时最容易被忽略的坑。

2. **资源开销**：两个 guest OS 各吃一份内存/磁盘，比容器方案重。32C/64G 下，建议每 VM 给 8C/16G，留余量给宿主数据层 + Ollama 显存外的 CPU 占用。

3. **WEBUI_SECRET_KEY 必须两 VM 相同**：否则切换后用户全部被登出（token 跨实例失效）。三套都适用。

4. **对象存储已外置**：阿里云 OSS 已接入，三套方案的文件/附件都共享 OSS，**无需在 VM 间同步文件**——这点你已经做对，省了一大块同步复杂度（尤其利好 C，否则 rsync uploads 目录会很重）。

5. **单机仍是单点**：A/B/C 都解决"实例/VM 级"故障，都**不解决"workstation 整机宕机"**。机器级容灾需第二台物理机，超出本方案边界。

---

## 推荐路径

| 你的优先级 | 选 |
|-----------|-----|
| 要零数据丢失 + 自动切换 + 省心，能接受拆数据层 | **A** ✅ |
| 强隔离 + 物理数据双份，且有人懂 PG 运维 | B |
| 今天就要上、改造最小，能容忍丢几分钟数据 | C |

**我的建议仍是 A**：它在你这个"单机 + 有 GPU + 聊天服务"的具体约束下，唯一同时做到了零丢失、秒级自动切换、并顺手解决 GPU 共享。C 看似最贴合"VM 装完整服务"的原话，但"切换后数据分叉"在生产里是会真出事的——聊天服务尤其经不起"用户对话丢了/回退了"。

> 下一步：你定了 A/B/C，我可以把选中方案补全为可直接执行的配置（完整 Nginx + 宿主/VM 的 compose + 切换脚本 + 验证 Runbook）。
