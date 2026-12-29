#!/usr/bin/env bash
# Record the screenshots and animations of the documentation on the emulator.
#   zcash-touch/tools/make-media.sh      writes docs/images/, needs a built emulator
# Look at the pictures before you commit them.
set -euo pipefail
source "$(dirname "$0")/env.sh"
raw="$SAFE7_ROOT/build/media"; rm -rf "$raw"; mkdir -p "$raw"
test=tests/click_tests/device_menu/test_media.py
SAFE7_MEDIA="$raw" "$SAFE7_ROOT/zcash-touch/tools/test-emulator.sh" "$test -k test_sign" "$test -k (not(test_sign))"
python "$SAFE7_ROOT/zcash-touch/tools/render-media.py" "$raw" "$SAFE7_ROOT/zcash-touch/docs/images"
