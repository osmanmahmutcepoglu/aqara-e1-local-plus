#!/bin/bash
# build_tools.sh - kamerada çalışan küçük araçları podman (veya docker) ile statik ARMv7 olarak ./bin içine derler.
#   motorctl3 : /dev/mi_motor aracı (yatay/dikey hareket)
#   aibus     : kameranın iç mesaj yolu ve vidicond soketleri için istemci
#   recserve  : hafıza kartındaki kayıtları Home Assistant'a salt okunur sunan küçük HTTP sunucusu
set -euo pipefail
cd "$(dirname "$0")"
ENGINE=${ENGINE:-$(command -v podman || command -v docker)}
mkdir -p bin
"$ENGINE" run --rm -v "$PWD":/w:Z -w /w debian:bookworm-slim bash -c '
  set -e
  apt-get update -qq && apt-get install -y -qq gcc-arm-linux-gnueabihf >/dev/null
  for t in motorctl3 aibus recserve; do
    arm-linux-gnueabihf-gcc -static -O2 -o bin/$t src/$t.c
    arm-linux-gnueabihf-strip bin/$t
  done
  ls -l bin/'
