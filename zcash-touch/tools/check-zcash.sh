#!/usr/bin/env bash
# End-to-end check of shielded signing with fresh transactions:
#   official builder -> emulated Safe 7 -> official verifier, including the proofs.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$SAFE7_ROOT"
bridge=zcash-touch/tools/zcash-bridge/target/release/zcash-bridge
out="$SAFE7_ROOT/build/zcash"
# public test seed of SLIP-14: "all all all all all all all all all all all all"
seed=$(python -c "import hashlib; print(hashlib.pbkdf2_hmac('sha512', b' '.join([b'all'] * 12), b'mnemonic', 2048).hex())")
key=$(sed -n 's/^VIEWING_KEY = "\(.*\)"/\1/p' tests/device_tests/zcash/test_shielded.py)

(cd zcash-touch/tools/zcash-bridge && env -u CFLAGS cargo build --release --quiet)
rm -rf "$out"
"$bridge" vectors "$out" "$seed" >/dev/null
echo "viewing key: $("$bridge" check-viewing-key "$key" "$seed" 0)"
SAFE7_ZCASH_DIR="$out" zcash-touch/tools/test-emulator.sh "tests/device_tests/zcash/test_shielded.py::test_sign"

failed=0
for pczt in "$out"/*.pczt; do
    name=$(basename "$pczt" .pczt)
    if result=$("$bridge" finish "$pczt" "$out/$name.signatures.json" 2>&1 >"$out/$name.tx"); then
        echo "OK    $name  $result"
    else
        echo "FAIL  $name  $result"
        failed=1
    fi
done
exit $failed
