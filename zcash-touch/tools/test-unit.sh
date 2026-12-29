#!/usr/bin/env bash
# Run the firmware's MicroPython unit tests in parallel. Optional argument: name filter.
#   tools/test-unit.sh [zcash]
# Each worker has its own model of the Tropic01 secure element and its own flash files.
set -uo pipefail
source "$(dirname "$0")/env.sh"
workers="${WORKERS:-6}"
out="$SAFE7_ROOT/build/unit"; mkdir -p "$out"; find "$out" -name '*.log' -delete
cd "$SAFE7_ROOT/trezor-firmware/core/tests"
base=$((20000 + RANDOM % 20000))

worker() {
  export SDL_VIDEODRIVER=dummy MICROPYPATH=.:../src TROPIC_MODEL_PORT=$((base + $1 * 20))
  export TREZOR_UDP_PORT=$((base + $1 * 20 + 1))
  export TREZOR_PROFILE_DIR="$out/profile-$1"; mkdir -p "$TREZOR_PROFILE_DIR"
  model_server tcp -c ../../tests/tropic_model/firmware_config/current.yml -p "$TROPIC_MODEL_PORT" \
    >"$out/tropic-$1.log" 2>&1 &
  local model=$! t
  # shellcheck disable=SC2064
  trap "kill $model 2>/dev/null" EXIT
  for _ in $(seq 100); do nc -z 127.0.0.1 "$TROPIC_MODEL_PORT" 2>/dev/null && break; sleep 0.1; done
  shift
  for t in "$@"; do
    if ../build/artifacts/latest/firmware-emu -X heapsize=2M "$t" >"$out/$t.log" 2>&1; then echo "OK $t"; else echo "FAIL $t"; fi
  done
}

shopt -s nullglob
tests=(test_*"${1:-}"*.py)
[ ${#tests[@]} -gt 0 ] || { echo "no such tests"; exit 2; }
[ ${#tests[@]} -ge "$workers" ] || workers=${#tests[@]}
for ((w = 0; w < workers; w++)); do
  mine=(); for ((i = w; i < ${#tests[@]}; i += workers)); do mine+=("${tests[$i]}"); done
  (worker "$w" "${mine[@]}") >"$out/result-$w.log" &
done
wait
results="$(cat "$out"/result-*.log)"
grep '^FAIL' <<<"$results" | while read -r _ t; do echo "--- FAIL $t"; tail -20 "$out/$t.log"; done | head -120
passed=$(grep -c '^OK' <<<"$results")
echo "$passed of ${#tests[@]} unit test files passed"
[ "$passed" -eq ${#tests[@]} ]
