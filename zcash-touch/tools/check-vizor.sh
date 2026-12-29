#!/usr/bin/env bash
# End-to-end check of Vizor mode with fresh transactions:
#   official builder -> Vizor's own code -> emulated Safe 7 -> official verifier.
# The first run downloads and compiles Vizor, which takes several minutes.
#   VIZOR=<checkout>  uses another checkout of https://github.com/chainapsis/vizor-wallet
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$SAFE7_ROOT"
commit=931e5c3845ae35f3535ddccbb427077829e84f66
vizor="${VIZOR:-$SAFE7_ROOT/build/vizor-wallet}"
bridge=zcash-touch/tools/zcash-bridge/target/release/zcash-bridge
out="$SAFE7_ROOT/build/zcash-vizor"
seed=$(python -c "import hashlib; print(hashlib.pbkdf2_hmac('sha512', b' '.join([b'all'] * 12), b'mnemonic', 2048).hex())")

if [ ! -d "$vizor" ]; then
    git init -q "$vizor"
    git -C "$vizor" fetch -q --depth 1 https://github.com/chainapsis/vizor-wallet "$commit"
    git -C "$vizor" checkout -q FETCH_HEAD
fi
cp zcash-touch/tools/vizor-check.rs "$vizor/rust/examples/vizor_check.rs"
# Its transport for tests exists only in debug builds.
export CARGO_TARGET_DIR="$SAFE7_ROOT/build/vizor-target"
(cd "$vizor/rust" && env -u CFLAGS cargo build --locked --ignore-rust-version --example vizor_check) \
    >build/vizor-build.log 2>&1 || { tail -40 build/vizor-build.log; exit 1; }
unset CARGO_TARGET_DIR
(cd zcash-touch/tools/zcash-bridge && env -u CFLAGS cargo build --release --quiet)

rm -rf "$out"
"$bridge" vectors "$out" "$seed" >/dev/null
SAFE7_VIZOR_PROGRAM="$SAFE7_ROOT/build/vizor-target/debug/examples/vizor_check" \
    SAFE7_VIZOR_DIR="$out/vizor" \
    zcash-touch/tools/test-emulator.sh "tests/click_tests/device_menu/test_vizor.py::test_vizor" ||
    { cat "$out/vizor/vizor.log"; exit 1; }

failed=0
for signed in "$out"/vizor/*.signed; do
    name=$(basename "$signed" .signed)
    if result=$("$bridge" complete "$signed" 2>&1 >"$out/vizor/$name.tx"); then
        echo "OK    $name  $result"
    else
        echo "FAIL  $name  $result"
        failed=1
    fi
done
exit $failed
