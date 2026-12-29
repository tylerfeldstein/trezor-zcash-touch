#!/usr/bin/env bash
# Compile the firmware for a real Safe 7, to check that it builds and fits. Installs nothing.
#   tools/build-device.sh            builds the last commit of trezor-firmware
# Uses upstream's Docker environment. The first run creates it and takes several minutes.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$SAFE7_ROOT/trezor-firmware"
image="trezor-firmware-env.nix-safe7_main-aarch64"
out="$SAFE7_ROOT/build/device"; log="$SAFE7_ROOT/build/device-build.log"
mkdir -p "$out"
if ! docker image inspect "$image" >/dev/null 2>&1; then
  ./build-docker.sh --non-reproducible --init-only safe7/main >"$log" 2>&1
fi
commit=$(git rev-parse HEAD)
cat >"$out/build.sh" <<EOF
set -e -o pipefail
cd /reproducible-build/trezor-firmware
git fetch --depth=1 origin $commit || git fetch --depth=1 origin safe7/main
git checkout -q --detach $commit
cd core
uv run make vendor build_firmware QUIET_MODE=1
cp build/artifacts/T3W1/firmware.{bin,elf,map} /out/
EOF
docker run --rm --platform linux/arm64 --network=host --init \
  -v "$PWD:/local:ro" -v "$out:/out" -e TREZOR_MODEL=T3W1 -e PRODUCTION=0 -e BITCOIN_ONLY=0 \
  "$image" /nix/var/nix/profiles/default/bin/nix-shell --run "bash /out/build.sh" >"$log" 2>&1 ||
  { grep -A12 -E '^error|region|overflow' "$log" | cut -c1-250 | head -60; echo "FAILED, see $log"; exit 1; }

limit=$(sed -n 's/^#define FIRMWARE_MAXSIZE (\([0-9]*\) \* 8 \* 1024).*/\1/p' core/embed/models/T3W1/memory.h)
size=$(stat -f %z "$out/firmware.bin")
echo "OK: flash $((size / 1024)) kB of $((limit * 8)) kB"
/opt/homebrew/opt/llvm/bin/llvm-size -A "$out/firmware.elf" | grep -E '^\.(heap|bss|data|stack|buf)'
[ "$size" -le $((limit * 8192)) ]
