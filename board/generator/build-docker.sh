#!/usr/bin/env bash
# Run build.sh in Docker, with KiCad 10, Java 25, Freerouting and zip from docker/Dockerfile.
# Only Docker is needed on your computer (on Linux, usable without sudo).
#
#   board/generator/build-docker.sh outputs     # or sch, place, or nothing for a full build
#
# The first run builds the image (about 5 GB, mostly KiCad's 3D models).
set -euo pipefail
GEN="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$GEN/../.." && pwd)"
IMAGE="${TOH_KICAD_IMAGE:-toh-devkit-kicad:10}"

if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "== building the $IMAGE image (once)"
  docker build --platform linux/amd64 -t "$IMAGE" "$GEN/docker"
fi
exec docker run --rm --platform linux/amd64 --user "$(id -u):$(id -g)" \
  -v "$REPO:/repo" -w /repo "$IMAGE" board/generator/build.sh "$@"
