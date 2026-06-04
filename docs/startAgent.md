##构建
 ./build.sh
 
 ##启动
 docker rm -f ai-data-hub && docker run -d --name ai-data-hub --restart always -p 3001:3000 -e HOST=0.0.0.0 -e PORT=3000 open-webui:latest

##替换数据库（每次重启都要替换）
docker cp ./webui.db ai-data-hub:/app/backend/data/

##重启
docker restart ai-data-hub

##查看日志
docker logs -f ai-data-hub
