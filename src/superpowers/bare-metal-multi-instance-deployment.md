# Open WebUI 裸机多实例 + 负载均衡部署方案

> 目标：在单台 workstation 裸机上部署多个 Open WebUI 实例，实现负载均衡，解决环境冲突与单实例瓶颈。
> 编排方案：**Docker Compose + Nginx**　|　数据库：**PostgreSQL + pgvector**　|　规划副本数：**5 个 open-webui 实例**
> 文档版本：v1　|　日期：2026-06-23

---

## 0. 待确认事项（请审阅后纠正）

本方案基于以下假设撰写，若有出入请指出，我会据此修订对应章节：

| # | 假设 | 影响章节 | 若不成立的处理 |
|---|------|---------|--------------|
| A1 | `open-terminal` 是**有状态**服务（每会话开 shell/容器），不做多副本，单实例 + Nginx 路由 | §6 | 若无状态，可一并多副本，纳入 upstream |
| A2 | 对外入口走**内网 IP / 统一域名**，TLS 在 Nginx 终止（可选启用） | §4, §8 | 若有公网域名 + 证书，启用 §8 的 HTTPS 配置 |
| A3 | RAG 当前用默认本地 ChromaDB，可迁移到 pgvector | §3, §7 | 若已用外部向量库，跳过迁移 |
| A4 | GPU 推理（Ollama）保持**单实例共享**，不随 web 副本扩展 | §3, §6 | 若需多 GPU 分片，另做 Ollama 池化 |
| A5 | 前端静态产物由 Nginx 统一托管，后端只提供 API/WS | §4, §5 | 若前端仍随后端容器内置，去掉静态托管段 |

---

## 1. 现状诊断

当前 `op-webui` 直接部署在裸机（部分以 docker 运行），存在两类问题：环境冲突（node/python）、无法多实例与负载均衡。逐项体检如下：

| 维度 | 当前状态 | 多实例可行性 | 结论 |
|------|---------|------------|------|
| **关系数据库** | 默认 SQLite（`open-webui` volume → `/app/backend/data`） | ❌ SQLite 单写者，多实例并发写会锁库/损坏 | **必须**迁移 PostgreSQL |
| **实时通信** | Socket.io 单实例内存态（`$socket`） | ❌ 多实例 WS 事件不互通 | **必须**引入 Redis pub/sub |
| **会话/JWT** | `WEBUI_SECRET_KEY=`（空） | ❌ 各实例自生成密钥，token 跨实例失效 | **必须**固定统一密钥 |
| **文件存储** | 阿里云 OSS（已接入） | ✅ 已外部化 | 无需改动 |
| **向量库 (RAG)** | 默认本地 ChromaDB 文件 | ⚠️ 本地文件无法多实例共享 | 迁移 pgvector |
| **前端** | `deploy-frontend.sh` 单独构建上传静态产物 | ⚠️ 已与后端解耦 | 由 Nginx 统一托管 |
| **环境隔离** | 裸机直跑 node/python | ❌ 版本冲突根因 | 全量容器化 |

> **核心判断**：多实例的硬前提是**无状态化**——把状态从「单机内存 + SQLite + 本地向量文件」抽离到「PostgreSQL + Redis + 对象存储」。对象存储你已完成，剩下 PG 与 Redis 是必做项，没有可选项。可选的只是向量库选型与编排工具，已在前序讨论中定为 pgvector + Compose/Nginx。

---

## 2. 目标架构总览

```
                         ┌─────────────────────────────────────────────┐
                         │                workstation (32C+/64G+)        │
   client ──────────►    │                                               │
   (内网/域名)            │   ┌──────────────┐                            │
                         │   │    Nginx     │  ← TLS 终止(可选) + LB     │
                         │   │ (reverse LB) │  ← 静态前端托管             │
                         │   └──────┬───────┘                            │
                         │          │ upstream (least_conn + ip_hash)    │
                         │   ┌──────┼──────┬──────┬──────┬──────┐        │
                         │   ▼      ▼      ▼      ▼      ▼      │        │
                         │  webui-1 webui-2 webui-3 webui-4 webui-5      │
                         │   │      │      │      │      │               │
                         │   └──────┴───┬──┴──────┴──────┘               │
                         │              │ 共享后端依赖                    │
                         │   ┌──────────┼───────────┬───────────┐        │
                         │   ▼          ▼           ▼           ▼        │
                         │ PostgreSQL  Redis    Ollama(GPU)  open-terminal│
                         │ +pgvector  (pub/sub)  单实例        (有状态)   │
                         │   │                                            │
                         │   └──► 阿里云 OSS（外部，文件/附件）            │
                         └─────────────────────────────────────────────┘
```

**分层职责**：

- **接入层**：Nginx，反向代理 + 负载均衡 + 静态前端托管 + （可选）TLS。
- **应用层**：5 个无状态 open-webui 副本，仅持有连接，不落本地状态。
- **数据层**：PostgreSQL（关系数据 + pgvector 向量）、Redis（WS pub/sub + 缓存 + session）。
- **外部依赖**：阿里云 OSS（已接入）、Ollama（GPU 推理，单实例共享）。
- **特殊**：open-terminal 有状态，单实例旁挂（见 §6）。

---

## 3. 无状态化改造（多实例前提）

### 3.1 PostgreSQL 迁移

Open WebUI 通过 `DATABASE_URL` 切换数据库，原生支持 PostgreSQL。

```bash
# 环境变量
DATABASE_URL=postgresql://owui:<password>@postgres:5432/openwebui
```

**数据迁移**（从现有 SQLite 到 PG）：

1. 停止现有单实例，备份 `webui.db`（位于 `/app/backend/data/webui.db`）。
2. 启动 PostgreSQL，创建库与用户。
3. 用 Open WebUI 内置迁移或 `pgloader` 导入：
   ```bash
   pgloader sqlite:///path/to/webui.db postgresql://owui:<pwd>@localhost:5432/openwebui
   ```
4. 启动一个新实例指向 PG，验证用户/对话/配置完整后再放量。

> ⚠️ **失败要喊**：迁移后必须核对「用户数、对话数、模型配置数」三项计数与源库一致，任何一项不符即视为迁移失败，不得放量。

### 3.2 Redis（WebSocket 横向扩展）

多实例下 Socket.io 必须用 Redis 做 pub/sub，否则 A 实例的事件推不到连在 B 实例的客户端。

```bash
ENABLE_WEBSOCKET_SUPPORT=true
WEBSOCKET_MANAGER=redis
WEBSOCKET_REDIS_URL=redis://redis:6379/0
REDIS_URL=redis://redis:6379/0          # 应用级缓存/session
```

### 3.3 统一密钥（JWT 跨实例有效）

```bash
WEBUI_SECRET_KEY=<openssl rand -hex 32 生成一次，所有副本共用>
```

> 所有副本必须注入**同一个** `WEBUI_SECRET_KEY`，否则用户在副本间跳转会被登出。

### 3.4 向量库 → pgvector

```bash
VECTOR_DB=pgvector
PGVECTOR_DB_URL=postgresql://owui:<password>@postgres:5432/openwebui   # 可复用主库
```

ChromaDB 本地文件无法多实例共享，迁移到 pgvector 后向量随关系库一并扩展、一并备份。已有向量需重新嵌入（reindex）现有知识库文档。

### 3.5 文件存储（已完成）

阿里云 OSS 已接入（`OBJECT_STORAGE_PROVIDER=aliyun`），所有副本共享，无需改动。这是已经做对的部分。

---

## 4. 负载均衡层（Nginx）

### 4.1 策略选择

Open WebUI 有 WebSocket 长连接。虽然引入了 Redis pub/sub，但仍建议 `ip_hash` 让同一客户端尽量落到同一副本，减少跨副本广播开销；纯 HTTP API 用 `least_conn` 更均衡。本方案用 **ip_hash 保证会话黏性**（WS 优先），适合聊天类长连接场景。

### 4.2 `nginx.conf` 关键段

```nginx
upstream openwebui_backend {
    ip_hash;                       # 会话黏性，WS 长连接优先
    server webui-1:8080 max_fails=3 fail_timeout=30s;
    server webui-2:8080 max_fails=3 fail_timeout=30s;
    server webui-3:8080 max_fails=3 fail_timeout=30s;
    server webui-4:8080 max_fails=3 fail_timeout=30s;
    server webui-5:8080 max_fails=3 fail_timeout=30s;
    keepalive 32;
}

server {
    listen 80;
    server_name _;

    client_max_body_size 200m;     # 与上传/附件大小匹配

    # 静态前端（deploy-frontend.sh 产物）
    location / {
        root /usr/share/nginx/html;
        try_files $uri $uri/ /index.html;
    }

    # 后端 API + WebSocket
    location ~ ^/(api|ws|socket\.io|ollama|openai) {
        proxy_pass http://openwebui_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;          # WS 升级
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600s;                        # 长流式响应
        proxy_send_timeout 3600s;
        proxy_buffering off;                             # 流式 SSE 关闭缓冲
    }

    # open-terminal（有状态，单实例直连，见 §6）
    location /terminal {
        proxy_pass http://open-terminal:7681;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 3600s;
    }
}
```

> **关键点**：`proxy_buffering off` 对流式输出（SSE/逐字返回）必须关闭，否则用户看不到逐字效果；`proxy_read_timeout 3600s` 防止长回答被截断。

---

## 5. 完整 `docker-compose.yml`（生产）

```yaml
services:
  # ---------- 接入层 ----------
  nginx:
    image: nginx:1.27-alpine
    container_name: owui-nginx
    ports:
      - "80:80"
      # - "443:443"               # 启用 HTTPS 时打开
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/conf.d/default.conf:ro
      - ./frontend/build:/usr/share/nginx/html:ro   # deploy-frontend.sh 产物
      # - ./nginx/certs:/etc/nginx/certs:ro          # TLS 证书
    depends_on: [webui-1, webui-2, webui-3, webui-4, webui-5]
    restart: unless-stopped

  # ---------- 应用层（5 副本，配置同源）----------
  webui-1: &webui
    image: ghcr.io/open-webui/open-webui:${WEBUI_DOCKER_TAG-main}
    restart: unless-stopped
    env_file: .env.prod
    environment:
      - DATABASE_URL=postgresql://owui:${PG_PASSWORD}@postgres:5432/openwebui
      - VECTOR_DB=pgvector
      - PGVECTOR_DB_URL=postgresql://owui:${PG_PASSWORD}@postgres:5432/openwebui
      - ENABLE_WEBSOCKET_SUPPORT=true
      - WEBSOCKET_MANAGER=redis
      - WEBSOCKET_REDIS_URL=redis://redis:6379/0
      - REDIS_URL=redis://redis:6379/0
      - WEBUI_SECRET_KEY=${WEBUI_SECRET_KEY}
      - OLLAMA_BASE_URL=http://ollama:11434
    depends_on: [postgres, redis]
    deploy:
      resources:
        limits: { cpus: '4', memory: 8g }
    extra_hosts: ["host.docker.internal:host-gateway"]

  webui-2: { <<: *webui }
  webui-3: { <<: *webui }
  webui-4: { <<: *webui }
  webui-5: { <<: *webui }

  # ---------- 数据层 ----------
  postgres:
    image: pgvector/pgvector:pg16        # 自带 pgvector 扩展
    container_name: owui-postgres
    environment:
      - POSTGRES_DB=openwebui
      - POSTGRES_USER=owui
      - POSTGRES_PASSWORD=${PG_PASSWORD}
    volumes:
      - pgdata:/var/lib/postgresql/data
    deploy:
      resources:
        limits: { cpus: '8', memory: 16g }
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U owui -d openwebui"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    container_name: owui-redis
    command: redis-server --save 60 1 --appendonly yes
    volumes:
      - redisdata:/data
    restart: unless-stopped

  # ---------- GPU 推理（单实例共享）----------
  ollama:
    image: ollama/ollama:latest
    container_name: owui-ollama
    volumes:
      - ollama:/root/.ollama
    deploy:
      resources:
        reservations:
          devices:
            - { driver: nvidia, count: all, capabilities: [gpu] }
    restart: unless-stopped

  # ---------- open-terminal（有状态，单实例，见 §6）----------
  open-terminal:
    image: <your-open-terminal-image>
    container_name: owui-terminal
    restart: unless-stopped

volumes:
  pgdata: {}
  redisdata: {}
  ollama: {}
```

> **YAML 锚点 `&webui` / `<<: *webui`**：5 个副本共用同一份配置定义，改一处即可同步，避免漂移。这是保证「所有副本配置同源」的工程手段。

---

## 6. open-terminal（有状态服务）

> ⚠️ A1 待确认。以下基于「每会话分配 shell/容器、状态在本地」的假设。

有状态服务**不适合**无脑多副本，因为某会话的终端状态绑定在某个进程上。处理策略，按服务实际形态二选一：

- **方案 A（默认）**：单实例旁挂，Nginx 用独立 `location /terminal` 直连，不进 LB upstream。简单、够用，单机场景推荐。
- **方案 B（需横向扩展时）**：若 open-terminal 支持外部 session store（如把终端会话元数据放 Redis），则可多副本 + `ip_hash` 黏性路由。需服务本身支持，不能假设。

**请确认 open-terminal 的真实形态**（镜像/端口/是否有本地状态），我再细化这一段。

---

## 7. 实施步骤（Runbook）

| 阶段 | 步骤 | 验证标准（成功才进下一步）|
|------|------|------------------------|
| **P0 准备** | 安装 Docker + Compose + NVIDIA Container Toolkit | `docker run --gpus all nvidia-smi` 正常 |
| **P1 数据层** | 起 PostgreSQL(pgvector) + Redis | `pg_isready` 通过；`redis-cli ping` 返回 PONG |
| **P2 数据迁移** | SQLite → PG（§3.1）；向量 reindex（§3.4） | 用户/对话/模型计数与源库一致 |
| **P3 单副本验证** | 只起 webui-1 指向 PG/Redis | 登录、发消息、流式回复、RAG 检索、文件上传全通 |
| **P4 多副本** | 起满 5 副本 + Nginx | 关掉任一副本，会话不中断；新请求自动转移 |
| **P5 前端** | `deploy-frontend.sh` 产物挂到 Nginx | 静态资源加载正常，API/WS 走后端 |
| **P6 灰度切流** | 旧单实例与新集群并行，逐步切 DNS/入口 | 新集群稳定 24h 后下线旧实例 |

> **失败要喊**：任一阶段验证标准不达标，停在该阶段排查，不得跳过。P2 迁移尤其严格，宁可回退也不带病放量。

---

## 8. HTTPS（可选，A2 确认后启用）

若有域名 + 证书，在 Nginx 加 443 server 段：

```nginx
server {
    listen 443 ssl;
    server_name your-domain;
    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;
    # ... 其余 location 同 §4.2
}
server {                          # 80 → 443 跳转
    listen 80;
    server_name your-domain;
    return 301 https://$host$request_uri;
}
```

证书可用 Let's Encrypt（certbot）或内网自签。同时设置 `FORWARDED_ALLOW_IPS` 与 `X-Forwarded-Proto`，让后端正确识别 HTTPS。

---

## 9. 可观测性（复用现有 OTel）

项目已有 `docker-compose.otel.yaml`（Grafana otel-lgtm 一体化栈），可直接并入：

```bash
ENABLE_OTEL=true
ENABLE_OTEL_METRICS=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://lgtm:4317
OTEL_SERVICE_NAME=open-webui
```

5 个副本各自上报，Grafana 按 `instance` 维度区分。关注指标：各副本 QPS / 延迟 / 错误率、PG 连接数、Redis 内存、Ollama GPU 利用率。

> ⚠️ **端口冲突**：otel 的 Grafana 默认占 3000，与 Open WebUI 默认端口冲突。生产中前端走 Nginx 80/443，Grafana 改映射到 3001 即可避让。

---

## 10. 备份与容灾

| 对象 | 方式 | 频率 |
|------|------|------|
| PostgreSQL | `pg_dump` 全量 + WAL 归档 | 全量每日，WAL 持续 |
| Redis | RDB + AOF（compose 已配 `--appendonly yes`） | 持续 |
| 对象存储 | 阿里云 OSS 自带冗余 | 依赖云端 |
| 配置 | `.env.prod` / `nginx.conf` 纳入私有 git（密钥用 secrets 管理）| 变更即提交 |

> ⚠️ **单机风险**：单台 workstack 是单点。本方案解决「实例级」高可用（副本互备），不解决「机器级」灾难。若需机器级容灾，须第二台机器异地备份 PG dump + OSS（OSS 本身已异地冗余）。这是单机裸机方案的固有边界，需明确告知。

---

## 11. 资源配额规划（32C+/64G+ 参考）

| 服务 | CPU limit | 内存 limit | 副本 | 小计 CPU | 小计内存 |
|------|----------|-----------|------|---------|---------|
| open-webui | 4 | 8g | 5 | 20 | 40g |
| postgres | 8 | 16g | 1 | 8 | 16g |
| redis | 2 | 4g | 1 | 2 | 4g |
| nginx | 1 | 1g | 1 | 1 | 1g |
| open-terminal | 2 | 4g | 1 | 2 | 4g |
| **合计（不含 Ollama）** | | | | **33** | **65g** |
| ollama | 剩余 | 剩余 + GPU 显存 | 1 | — | — |

> Ollama GPU 推理走显存，CPU/内存占用相对低，可与上表共存。若 32C/64G 偏紧，先降到 **3 副本**（CPU 12 / 内存 24g），观察负载再加。副本数是最容易调的旋钮，不必一步到位。

---

## 12. 关键风险与对策汇总

| 风险 | 后果 | 对策 |
|------|------|------|
| SQLite 未迁移就多实例 | 数据损坏 | §3.1 硬前提，先迁移再放量 |
| WEBUI_SECRET_KEY 不统一 | 用户随机被登出 | §3.3 固定同一密钥 |
| 未配 Redis pub/sub | WS 事件丢失、消息不实时 | §3.2 强制 redis manager |
| Nginx 开了 proxy_buffering | 流式回复卡顿/不逐字 | §4.2 `proxy_buffering off` |
| 向量库未迁移 | RAG 在部分副本查不到 | §3.4 pgvector + reindex |
| 单机单点 | 机器宕机全挂 | §10 异地备份，明确边界 |
| 端口冲突(3000) | Grafana 与前端撞车 | §9 Grafana 改 3001 |

---

## 附：从当前 `docker-compose.yaml` 到本方案的差异

| 项 | 当前 | 本方案 |
|----|------|--------|
| 数据库 | SQLite（volume） | PostgreSQL + pgvector |
| 实例数 | 1（`container_name: open-webui`）| 5 副本（YAML 锚点） |
| WS | 单实例内存 | Redis pub/sub |
| 入口 | 端口直出 `3000:8080` | Nginx LB + 静态托管 |
| 密钥 | `WEBUI_SECRET_KEY=`（空）| 固定统一密钥 |
| 文件 | OSS（已接入）| 不变 |
| 前端 | 脚本上传裸机 | Nginx 托管构建产物 |

---

*下一步：请审阅 §0 的 5 项待确认假设（尤其 A1 open-terminal 形态），确认后我可据此细化 open-terminal 段、补全 `.env.prod` 模板与 `nginx.conf` 完整文件。*
