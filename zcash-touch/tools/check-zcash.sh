#!/usr/bin/env bash
# End-to-end check of shielded and post-quantum signing with fresh transactions:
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
SAFE7_ZCASH_DIR="$out" zcash-touch/tools/test-emulator.sh \
    "tests/device_tests/zcash/test_shielded.py::test_sign" \
    "tests/device_tests/zcash/test_v7.py::test_sign"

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

# The official libraries verify post-quantum signatures with the code which the device uses
# for signing. The Python verifier of the same project shares no code with it.
name=zpq-blake2-160-0.4.0
checksum=$(grep -A3 '^name = "zpq-blake2-160"' core/embed/Cargo.lock | sed -n 's/^checksum = "\(.*\)"/\1/p')
crate=$(ls "${CARGO_HOME:-$HOME/.cargo}"/registry/cache/*/$name.crate | head -1)
echo "$checksum  $crate" | shasum -a 256 -c - >/dev/null || { echo "FAIL  wrong checksum of $name"; exit 1; }
original=$(mktemp -d)
trap 'rm -rf "$original"' EXIT
tar xzf "$crate" -C "$original"
key=$("$bridge" pq-public-key "$seed" 0)
python -I zcash-touch/tools/verify-pq.py "$original/$name/host/verify.py" "$key" "$out" || failed=1
exit $failed
