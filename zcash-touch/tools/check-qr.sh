#!/usr/bin/env bash
# Record the receive screens and decode every QR code with an independent reader (zbar).
#   zcash-touch/tools/check-qr.sh        needs: brew install zbar
# Fails if a code does not decode to the expected published test address.
set -uo pipefail
source "$(dirname "$0")/env.sh"
out="$SAFE7_ROOT/build/qr"; mkdir -p "$out"
find "$out" -name '*.png' -delete
SAFE7_SCREENSHOTS="$out" "$SAFE7_ROOT/zcash-touch/tools/test-emulator.sh" \
  "tests/click_tests/device_menu/test_wallets.py -k screenshots" || exit 1
rc=0
for dir in "$out"/*/; do
  want="$(basename "$dir")"; ok=0; bad=0
  while IFS= read -r -d '' png; do
    got="$(zbarimg -q --raw "$png" 2>/dev/null)" || continue
    # bech32 addresses are uppercased in the QR code to make it smaller
    if [ "$got" = "$want" ] || { [[ "$want" == bc1* ]] && [ "$(tr A-Z a-z <<<"$got")" = "$want" ]; }; then
      ok=$((ok + 1)); else bad=$((bad + 1)); echo "MISMATCH $png: $got"; fi
  done < <(find "$dir" -name '*.png' -print0)
  echo "$want: $ok decoded, $bad wrong"
  [ $ok -ge 2 ] && [ $bad -eq 0 ] || rc=1
done
[ $rc = 0 ] && echo "OK: all QR codes decode" || echo "FAILED"
exit $rc
