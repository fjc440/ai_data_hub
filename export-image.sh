#!/bin/bash

IMAGE="open-webui:latest"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_DIR="$SCRIPT_DIR/deploy/output"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
OUTPUT_FILE="$OUTPUT_DIR/open-webui_${TIMESTAMP}.tar"

mkdir -p "$OUTPUT_DIR"

echo "▶ 镜像信息："
docker images "$IMAGE" --format 'table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.Size}}\t{{.CreatedAt}}'

echo ""
echo "▶ 导出路径：$OUTPUT_FILE"
read -rp "确认导出？[y/N] " confirm
[[ "$confirm" =~ ^[Yy]$ ]] || { echo "已取消"; exit 0; }

echo ""
echo "▶ 正在导出（镜像较大，请耐心等待）..."
docker save -o "$OUTPUT_FILE" "$IMAGE"

echo ""
echo "✓ 导出完成"
ls -lh "$OUTPUT_FILE"
