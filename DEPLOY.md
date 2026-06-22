# Open WebUI 镜像部署操作手册

---

## 环境一：本地（Mac）

### 1. 打包镜像

> **重要：** 服务器是 `linux/amd64`，必须显式指定平台，否则 Mac（arm64）build 出的镜像在服务器上无法运行。

```bash
# 在项目根目录
docker buildx build --platform linux/amd64 -t open-webui:latest .
```

build 完成后验证架构：

```bash
docker inspect open-webui:latest --format '{{.Architecture}}'
# 期望输出：amd64
```

### 2. 导出 tar 包

```bash
chmod +x export-image.sh
./export-image.sh
# 输出到 deploy/output/open-webui_<timestamp>.tar
```

记录输出的文件名和 MD5，传输后用于校验：

```bash
md5 deploy/output/open-webui_<timestamp>.tar
```

### 3. 切分 chunk（tar 包 > 4GB 时必须）

> 直接 scp 大文件容易在 2-3GB 处断连；切 chunk 后逐个传输更可靠。

```bash
mkdir -p /tmp/owui-chunks
split -b 500m deploy/output/open-webui_<timestamp>.tar /tmp/owui-chunks/chunk_

# 验证切分结果
ls -lh /tmp/owui-chunks/
# chunk_aa ~ chunk_au，共 21 个（最后一个较小）
```

### 4. 逐 chunk 传输到服务器

```bash
REMOTE="ubuntu@10.106.36.35"
REMOTE_DIR="~/Desktop/vertical_ai/ai-data-hub-v1/deploy/chunks"

# 在服务器建目录
ssh "$REMOTE" "mkdir -p $REMOTE_DIR"

# 逐个 scp，失败可重传单个 chunk
for chunk in /tmp/owui-chunks/chunk_*; do
  name=$(basename "$chunk")
  echo "传输 $name ..."
  scp "$chunk" "$REMOTE:$REMOTE_DIR/$name" && echo "✓ $name" || echo "✗ $name 失败"
done
```

传完后在服务器上验证每个 chunk 的 MD5：

```bash
# 本地生成 MD5 清单
for f in /tmp/owui-chunks/chunk_*; do md5 -q "$f"; done

# 服务器对比
ssh "$REMOTE" "md5sum $REMOTE_DIR/chunk_*"
```

---

## 环境二：服务器

> 工作目录：`~/Desktop/vertical_ai/ai-data-hub-v1/`

### 1. 合并 chunk（用 Python，不要用 cat）

> `cat` 在 Ubuntu 上合并大文件会丢失数据（已确认丢失 158 字节），必须用 Python 合并。

```bash
cd ~/Desktop/vertical_ai/ai-data-hub-v1/deploy

python3 -c "
import os, subprocess
chunks = sorted([f for f in os.listdir('chunks') if f.startswith('chunk_')])
total = 0
with open('open-webui.tar', 'wb') as out:
    for c in chunks:
        with open(f'chunks/{c}', 'rb') as f:
            data = f.read()
            out.write(data)
            total += len(data)
print(f'Total written: {total}')
result = subprocess.run(['md5sum', 'open-webui.tar'], capture_output=True, text=True)
print(result.stdout.strip())
"
```

对比本地 MD5，确认一致后再继续。

### 2. 导入镜像

```bash
cd ~/Desktop/vertical_ai/ai-data-hub-v1

docker load -i deploy/open-webui.tar

# 确认架构是 amd64
docker inspect open-webui:latest --format '{{.Architecture}}'
```

### 3. 执行部署

```bash
bash restart.sh
```

`restart.sh` 执行流程：
1. 备份容器内 `webui.db` 到 `~/Desktop/vertical_ai/db/`
2. 停止旧容器并重命名为 `ai-data-hub_old`（保留，不删除）
3. 用新镜像启动容器（端口 `3001:3000`）
4. 等待 3 秒后将备份 DB 写回容器
5. 重启容器使数据库生效

确认新容器正常后，删除旧容器：

```bash
docker rm ai-data-hub_old
```

---

## 快速参考

| 操作 | 命令 |
|------|------|
| 查看容器日志 | `docker logs -f ai-data-hub` |
| 查看容器状态 | `docker ps -a \| grep ai-data-hub` |
| 进入容器调试 | `docker exec -it ai-data-hub bash` |
| 手动备份 DB | `docker cp ai-data-hub:/app/backend/data/webui.db ~/Desktop/vertical_ai/db/webui.db` |
| 手动恢复 DB | `docker cp ~/Desktop/vertical_ai/db/webui.db ai-data-hub:/app/backend/data/webui.db && docker restart ai-data-hub` |
| 回滚到旧容器 | `docker stop ai-data-hub && docker rm ai-data-hub && docker rename ai-data-hub_old ai-data-hub && docker start ai-data-hub` |
