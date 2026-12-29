#!/usr/bin/env bash
# Run pytest suites in parallel, each against its own throwaway Safe 7 emulator.
#   tools/test-emulator.sh "tests/click_tests/device_menu/test_wallets.py" "tests/device_tests/zcash -k v5"
# Each argument is one pytest command line. Logs go to build/test-<n>.log.
set -uo pipefail
source "$(dirname "$0")/env.sh"
mkdir -p "$SAFE7_ROOT/build"
cd "$SAFE7_ROOT/trezor-firmware"
for suite in "$@"; do
  [[ "$suite" == tests/* ]] || { echo "each suite must start with tests/ (got: '$suite')"; exit 2; }
done
port=$((20000 + RANDOM % 20000)); n=0; pids=()
for suite in "$@"; do
  # shellcheck disable=SC2086
  ./core/emu.py -h -t -P $((port + n * 20)) -q -c pytest -q $suite >"$SAFE7_ROOT/build/test-$n.log" 2>&1 &
  pids+=($!); n=$((n + 1))
done
rc=0
for i in "${!pids[@]}"; do
  suite="${*:$((i + 1)):1}"
  if wait "${pids[$i]}"; then s=PASS; else s=FAIL; rc=1; fi
  echo "$s  $suite  ($(grep -E '[0-9]+ (passed|failed|error)' "$SAFE7_ROOT/build/test-$i.log" | tail -1))"
  [ $s = FAIL ] && grep -vE '^(TREZOR|TROPIC|Waiting|Terminating)' "$SAFE7_ROOT/build/test-$i.log" | tail -45
done
exit $rc
