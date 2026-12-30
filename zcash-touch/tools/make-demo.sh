#!/usr/bin/env bash
# Make the transactions for our pictures: made-up coins of a public test wallet.
#   zcash-touch/tools/make-demo.sh <directory>
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$SAFE7_ROOT/zcash-touch/tools/zcash-bridge"
seed=$(python -c "import hashlib; print(hashlib.pbkdf2_hmac('sha512', b' '.join([b'abandon'] * 23 + [b'art']), b'mnemonic', 2048).hex())")
env -u CFLAGS cargo build --release --quiet
rm -rf "$1"
./target/release/zcash-bridge demo "$1" "$seed" >/dev/null
