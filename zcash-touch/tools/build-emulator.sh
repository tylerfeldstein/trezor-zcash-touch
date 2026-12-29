#!/usr/bin/env bash
# Build the Safe 7 emulator. Prints only errors; full log in build/emulator-build.log.
set -uo pipefail
source "$(dirname "$0")/env.sh"
mkdir -p "$SAFE7_ROOT/build"
log="$SAFE7_ROOT/build/emulator-build.log"
cd "$SAFE7_ROOT/trezor-firmware"
emu=core/build/artifacts/latest/firmware-emu
# The build keeps an existing program which is newer, even if it has other options, such as
# --frozen. Overwriting it in place would also make macOS kill it.
rm -f "$emu"
if xtask build firmware --emulator -m T3W1 -p "${PRESET:-test-live}" "$@" >"$log" 2>&1; then
  echo "OK: core/build/artifacts/latest/firmware-emu"
else
  grep -nE -A12 '^error|error:|error\[|Undefined symbols' "$log" | cut -c1-400 | head -80
  echo "FAILED, see $log"; exit 1
fi
