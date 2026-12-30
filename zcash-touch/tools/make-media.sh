#!/usr/bin/env bash
# Record the screenshots and animations of the documentation on the emulator.
#   zcash-touch/tools/make-media.sh      needs a built emulator
# Writes build/media-images/, and updates those pictures that are in docs/images/.
# Look at the pictures before you commit them.
set -euo pipefail
source "$(dirname "$0")/env.sh"
raw="$SAFE7_ROOT/build/media"; rm -rf "$raw"; mkdir -p "$raw"
demo="$SAFE7_ROOT/build/zcash-demo"
"$SAFE7_ROOT/zcash-touch/tools/make-demo.sh" "$demo"
export SAFE7_DEMO="$demo"
test=tests/click_tests/device_menu/test_media.py
SAFE7_MEDIA="$raw" "$SAFE7_ROOT/zcash-touch/tools/test-emulator.sh" "$test -k test_sign" "$test -k (not(test_sign))"
out="$SAFE7_ROOT/build/media-images"; docs="$SAFE7_ROOT/zcash-touch/docs/images"; mkdir -p "$out"
python "$SAFE7_ROOT/zcash-touch/tools/render-media.py" "$raw" "$out"
for file in "$docs"/*; do
  if [ -f "$out/${file##*/}" ]; then cp "$out/${file##*/}" "$file"; fi
done
