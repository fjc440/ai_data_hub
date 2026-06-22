# Open WebUI 镜像部署操作手册

---

## 环境一：本地

### 1. 打包镜像

```bash
# 在项目根目录
docker build -t open-webui:latest .
```

### 2. 导出 tar 包

```bash
chmod +x export-image.sh
./export-image.sh
# 输出到 deploy/output/open-webui_<timestamp>.tar
```

### 3. 传输到服务器

```bash
scp deploy/output/open-webui_*.tar \
  ubuntu@192.168.36.35:~/Desktop/vertical_ai/ai-data-hub-v1/deploy/
```

---

## 环境二：服务器

> 工作目录：`~/Desktop/vertical_ai/ai-data-hub-v1/`

### 1. 导入镜像

```bash
cd ~/Desktop/vertical_ai/ai-data-hub-v1

docker load -i deploy/open-webui_<timestamp>.tar

# 确认导入成功
docker images open-webui
```

### 2. 执行部署

```bash
chmod +x restart.sh
./restart.sh
```

`restart.sh` 执行流程：
1. 备份容器内 `webui.db` 到 `~/Desktop/vertical_ai/db/`
2. 强制删除旧容器
3. 用新镜像启动容器（端口 `3001:3000`）
4. 等待 3 秒后将备份 DB 写回容器
5. 重启容器使数据库生效

---

## 快速参考

| 操作 | 命令 |
|------|------|
| 查看容器日志 | `docker logs -f ai-data-hub` |
| 查看容器状态 | `docker ps -a \| grep ai-data-hub` |
| 进入容器调试 | `docker exec -it ai-data-hub bash` |
| 手动备份 DB | `docker cp ai-data-hub:/app/backend/data/webui.db ~/Desktop/vertical_ai/db/webui.db` |
| 手动恢复 DB | `docker cp ~/Desktop/vertical_ai/db/webui.db ai-data-hub:/app/backend/data/webui.db && docker restart ai-data-hub` |
