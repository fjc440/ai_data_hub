#!/bin/bash
set -e

BUILD_DIR=/home/ubuntu/Desktop/vertical_ai/ai-data-hub-v1
DB_FILE=/home/ubuntu/Desktop/vertical_ai/db/webui.db

echo ===== [1/5] 构建镜像 =====
./build.sh

docker cp ai-data-hub:/app/backend/data/webui.db /home/ubuntu/Desktop/vertical_ai/db/webui.db

echo ===== [2/5] 停止并删除旧容器 =====
docker rm -f ai-data-hub || true

echo ===== [3/5] 启动新容器 =====
docker run -d --name ai-data-hub --restart always   -p 3001:3000   -e WEBUI_SSL_CERT_VERIFY=false -e AIOHTTP_CLIENT_SESSION_SSL=False  -e HOST=0.0.0.0   -e PORT=3000   open-webui:latest

echo ===== [4/5] 替换数据库 =====
sleep 3
docker cp /home/ubuntu/Desktop/vertical_ai/db/webui.db ai-data-hub:/app/backend/data/webui.db

echo ===== [5/5] 重启容器 =====
docker restart ai-data-hub

echo 
echo ===== 部署完成，查看日志 =====
docker logs -f ai-data-hub
