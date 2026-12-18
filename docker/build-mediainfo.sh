#!/bin/sh
set -eu

# Older Alpine packages lack the DTS:X supplemental speaker layout.
version=26.12
sha256=3bfb29ff2be1a3eda7613136e0b1224545b6086372c9b84ec9aa30d3e0a02416
apk add --no-cache build-base linux-headers zlib-dev curl xz
curl -fsSL --retry 3 "https://mediaarea.net/download/binary/mediainfo/$version/MediaInfo_CLI_${version}_GNU_FromSource.tar.xz" -o source.tar.xz
echo "$sha256  source.tar.xz" | sha256sum -c -
tar -xJf source.tar.xz
cd MediaInfo_CLI_GNU_FromSource
# The upstream script otherwise uses the host CPU count, including under QEMU.
sed -i 's/make -s -j "$numprocs"/make -s -j 3/' CLI_Compile.sh
CXXFLAGS="-O1 -g0" sh CLI_Compile.sh --without-libcurl --without-libmms
install -m755 MediaInfo/Project/GNU/CLI/mediainfo /usr/local/bin/mediainfo
strip /usr/local/bin/mediainfo
mediainfo --Version | grep -F "MediaInfoLib - v$version"
