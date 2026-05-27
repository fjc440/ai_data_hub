#!/bin/bash
set -e

IMAGE_NAME="${IMAGE_NAME:-open-webui}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
BUILD_HASH=$(git rev-parse --short HEAD 2>/dev/null || echo "dev-build")

echo "Building ${IMAGE_NAME}:${IMAGE_TAG} (${BUILD_HASH})"

docker build \
    --build-arg BUILD_HASH="$BUILD_HASH" \
    -t "${IMAGE_NAME}:${IMAGE_TAG}" \
    .

echo "Done: ${IMAGE_NAME}:${IMAGE_TAG}"
