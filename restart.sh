#!/bin/bash

CONTAINER="ai-data-hub"
IMAGE="open-webui:latest"
DB_BACKUP="/home/ubuntu/Desktop/vertical_ai/db/webui.db"
ENV_FILE="$(dirname "$0")/.env_prod"

echo "▶ 当前容器状态："
docker inspect --format \
  '  image:  {{.Config.Image}}
  status: {{.State.Status}}
  ports:  {{json .NetworkSettings.Ports}}' \
  "$CONTAINER" 2>/dev/null || echo "  （容器不存在）"

echo ""
read -rp "确认用新镜像替换？[y/N] " confirm
[[ "$confirm" =~ ^[Yy]$ ]] || { echo "已取消"; exit 0; }

echo ""
echo "▶ 备份数据库..."
mkdir -p "$(dirname "$DB_BACKUP")"
docker cp "$CONTAINER":/app/backend/data/webui.db "$DB_BACKUP" 2>/dev/null && \
  echo "  已备份到 $DB_BACKUP" || echo "  （旧容器不存在，跳过备份）"

echo "▶ 停止旧容器（保留，不删除）..."
OLD_CONTAINER="${CONTAINER}_old"
docker rm "$OLD_CONTAINER" 2>/dev/null && echo "  已清理上次遗留的 $OLD_CONTAINER" || true
docker stop "$CONTAINER" 2>/dev/null || true
docker rename "$CONTAINER" "$OLD_CONTAINER" 2>/dev/null || true
echo "  旧容器已重命名为 $OLD_CONTAINER"

echo "▶ 启动新容器..."
ENV_ARGS=""
if [ -f "$ENV_FILE" ]; then
  ENV_ARGS="--env-file $ENV_FILE"
  echo "  加载环境变量：$ENV_FILE"
fi
docker run -d \
  --name "$CONTAINER" \
  --restart always \
  -p 3001:3000 \
  -e WEBUI_SSL_CERT_VERIFY=false \
  -e AIOHTTP_CLIENT_SESSION_SSL=False \
  -e HOST=0.0.0.0 \
  -e PORT=3000 \
  $ENV_ARGS \
  "$IMAGE"

echo "▶ 等待容器启动..."
sleep 3

echo "▶ 恢复数据库..."
if [ -f "$DB_BACKUP" ]; then
  docker cp "$DB_BACKUP" "$CONTAINER":/app/backend/data/webui.db
  docker restart "$CONTAINER"
  echo "  数据库已恢复，容器已重启"
else
  echo "  无备份文件，跳过恢复"
fi

echo ""
echo "✓ 完成"
docker ps --filter "name=$CONTAINER" --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
echo ""
echo "⚠ 旧容器 $OLD_CONTAINER 已停止保留，确认无误后执行以下命令删除："
echo "  docker rm $OLD_CONTAINER"
