#!/usr/bin/env bash
# Record the Vizor app and the emulated device during the same actions.
#   zcash-touch/tools/make-vizor-media.sh     needs macOS with Xcode, CocoaPods, and Flutter
#   FLUTTER=<path>  the flutter program, in the version named in Vizor's .fvmrc
# Everything on the screens of the app is Vizor's own. The coins are made up, and a
# stand-in on this computer takes the transaction, so nothing reaches the network.
# Run check-vizor.sh first, it creates the payment.
set -euo pipefail
source "$(dirname "$0")/env.sh"
cd "$SAFE7_ROOT"
flutter="${FLUTTER:-flutter}"
app="$SAFE7_ROOT/build/vizor-app"
commit=931e5c3845ae35f3535ddccbb427077829e84f66
raw="$SAFE7_ROOT/build/media-vizor"
export LANG=en_US.UTF-8

if [ ! -d "$app" ]; then
    git init -q "$app"
    git -C "$app" fetch -q --depth 1 https://github.com/chainapsis/vizor-wallet "$commit"
    git -C "$app" checkout -q FETCH_HEAD
    python zcash-touch/tools/vizor-app/prepare.py "$app"
fi
cp zcash-touch/tools/vizor-app/capture.dart "$app/integration_test/"
# `flutter test` builds as well. This first build only shows its errors, and is slow once.
if [ ! -d "$app/build/macos/Build/Products/Debug/Vizor.app" ]; then
    (cd "$app" && env -u CFLAGS "$flutter" build macos --debug) >build/vizor-app.log 2>&1 ||
        { tail -40 build/vizor-app.log; exit 1; }
fi

rm -rf "$raw"; mkdir -p "$raw"
export SAFE7_MEDIA="$raw" SAFE7_VIZOR_DIR="$SAFE7_ROOT/build/zcash-vizor"
export SAFE7_VIZOR_APP="cd '$app' && env -u CFLAGS '$flutter' test integration_test/ledger_speculos_desktop_test.dart -d macos --plain-name capture --dart-define=VIZOR_E2E_HIDDEN_WINDOW=true"
zcash-touch/tools/test-emulator.sh tests/click_tests/device_menu/test_vizor_app.py || { tail -40 "$raw/app.log"; exit 1; }
out=build/media-vizor-images; mkdir -p "$out"
python zcash-touch/tools/render-vizor-media.py "$raw" "$out"
for file in zcash-touch/docs/images/*; do
    if [ -f "$out/${file##*/}" ]; then cp "$out/${file##*/}" "$file"; fi
done
