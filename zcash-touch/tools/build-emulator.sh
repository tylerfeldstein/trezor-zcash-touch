#!/usr/bin/env bash
# Build the Safe 7 emulator. Prints only errors; full log in build/emulator-build.log.
set -uo pipefail
source "$(dirname "$0")/env.sh"
mkdir -p "$SAFE7_ROOT/build"
log="$SAFE7_ROOT/build/emulator-build.log"
cd "$SAFE7_ROOT/trezor-firmware"
if xtask build firmware --emulator -m T3W1 -p "${PRESET:-test-live}" "$@" >"$log" 2>&1; then
  # macOS kills a program whose file was overwritten in place. Give it a new file.
  emu=core/build/artifacts/latest/firmware-emu
  cp "$emu" "$emu.new" && mv "$emu.new" "$emu"
  echo "OK: core/build/artifacts/latest/firmware-emu"
else
  grep -nE -A12 '^error|error:|error\[|Undefined symbols' "$log" | cut -c1-400 | head -80
  echo "FAILED, see $log"; exit 1
fi
