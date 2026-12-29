#!/usr/bin/env bash
# Check that our copy of pasta_curves is the published crate, except for the known changes.
#   zcash-touch/tools/check-vendored.sh [--diff]
# The published crate comes from cargo, which verifies it against the checksum below.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
name=pasta_curves-0.6.4
checksum=e4600446f600184497beb7dbe6edfc7a6edb5c999a75f4fd4808f4757063152f
expected="Cargo.toml src/arithmetic.rs src/arithmetic/fields.rs src/fields/fp.rs src/fields/fq.rs"

(cd "$SAFE7_ROOT/zcash-touch/tools/zcash-bridge" && cargo fetch --locked --quiet)
crate=$(ls "${CARGO_HOME:-$HOME/.cargo}"/registry/cache/*/$name.crate | head -1)
echo "$checksum  $crate" | shasum -a 256 -c - >/dev/null || { echo "FAIL: wrong checksum"; exit 1; }
original=$(mktemp -d); trap 'rm -rf "$original"' EXIT
tar xzf "$crate" -C "$original"
ours="$SAFE7_ROOT/rust/pasta_curves"

changed=""
while read -r file; do
  [ "$file" = CHANGES.trezor.md ] && continue
  cmp -s "$original/$name/$file" "$ours/$file" && continue
  changed="$changed $file"
  if [ "${1:-}" = --diff ]; then diff -u "$original/$name/$file" "$ours/$file" || true; fi
done < <(git -C "$ours" ls-files | sort)
[ "${changed# }" = "$expected" ] || { echo "FAIL: changed files:$changed"; exit 1; }
[ -z "$(git -C "$ours" status --porcelain .)" ] || echo "note: there are uncommitted changes"
echo "OK: only the expected files differ from the published crate"
