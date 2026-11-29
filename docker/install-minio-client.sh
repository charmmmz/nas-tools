#!/bin/sh
set -eu

release="RELEASE.2025-08-13T08-35-41Z"
case "$(uname -m)" in
    x86_64)
        arch=amd64
        checksum=01f866e9c5f9b87c2b09116fa5d7c06695b106242d829a8bb32990c00312e891
        ;;
    aarch64)
        arch=arm64
        checksum=14c8c9616cfce4636add161304353244e8de383b2e2752c0e9dad01d4c27c12c
        ;;
    *)
        echo "Unsupported MinIO client architecture: $(uname -m)" >&2
        exit 1
        ;;
esac

download=$(mktemp)
trap 'rm -f "$download"' EXIT
curl -fsSL --retry 3 \
    "https://github.com/minio/mc/releases/download/${release}/mc.linux-${arch}.${release}" \
    -o "$download"
printf '%s  %s\n' "$checksum" "$download" | sha256sum -c -
install -m 0755 "$download" /usr/bin/mc
