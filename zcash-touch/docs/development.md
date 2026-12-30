# Development

The scripts are written for a Mac with Apple silicon.

## Setup

```bash
git clone --recurse-submodules https://github.com/tylerfeldstein/trezor-zcash-touch.git
```

```bash
brew install sdl3 sdl3_image jpeg-turbo pkgconf libusb llvm protobuf zbar uv
```

Install Rust with [rustup](https://rustup.rs) and use the nightly version that Trezor pins in `flake.nix`:

```bash
rustup default nightly-2026-03-16
```

In the new folder, create the Python environment:

```bash
uv sync --frozen --no-install-package scan-build
```

Build the emulator and start it with the public test seed (`all` twelve times) and empty storage:

```bash
zcash-touch/tools/build-emulator.sh
```

```bash
source zcash-touch/tools/env.sh && ./core/emu.py -s -t
```

The emulator keeps its storage in an ordinary file, so never type a real seed into it. Use `-h` to run it without a window. `trezorctl` finds a running emulator on its own.

## Where things are

| Path | |
| --- | --- |
| `core/src/apps/wallets/` | Wallet browser |
| `core/src/apps/zcash/` | Zcash addresses, transaction digests and signing |
| `core/src/apps/vizor/` | Vizor mode |
| `core/embed/rust/src/zcash/` | Connects the Python code to the Zcash crates |
| `core/embed/rust/src/ui/layout_eckhart/firmware/receive_screen.rs` | Receive screen |
| `common/protob/messages-zcash.proto` | Messages 9300 to 9313 |
| `python/src/trezorlib/zcash.py` | Client library behind `trezorctl zcash` |
| `zcash-touch/tools/` | Build and test scripts, and `zcash-bridge` |

The Cargo feature `zcash_shielded` enables the shielded and post-quantum code. Only the Safe 7 (T3W1) turns it on.

## Tests

```bash
zcash-touch/tools/test-unit.sh zcash
```

```bash
zcash-touch/tools/test-emulator.sh tests/device_tests/zcash
```

`test-emulator.sh` starts one emulator per argument and runs them in parallel. The Zcash device tests include a computer that lies about each field it sends.

| Script | |
| --- | --- |
| `check-zcash.sh` | Builds transactions with the official Zcash library, signs them in the emulator, and gives them to the official verifier |
| `check-vizor.sh` | The same through Vizor's own code |
| `check-qr.sh` | Reads the QR codes on the screens with `zbar` |
| `check-vendored.sh` | Compares the patched `pasta_curves` with the published crate |
| `build-device.sh` | Compiles for the Safe 7 in Docker and checks that it fits in flash |
| `test-heap.py`, `stack-depth.py` | Measure memory use |
| `make-media.sh`, `make-vizor-media.sh` | Record the pictures in these docs, with made-up coins from `make-demo.sh` |

## Updating to a new Trezor release

`update-from-trezor.sh` tells you whether there is a new release and which files would conflict. With `merge` it merges the release on a branch of its own and leaves `main` alone.

```bash
zcash-touch/tools/update-from-trezor.sh merge
```

Most conflicts are in generated files. Take either side, then run `core/tools/build_mocks` and `tools/build_protobuf`. For `core/embed/Cargo.lock`, take Trezor's version and run `cargo metadata` in `core/embed`, which adds the Zcash packages again. In `supply-chain/config.toml`, keep both sides.

Afterwards run `git submodule update --init --recursive`, all the tests above and the device build. Then fast-forward `main` to the branch. Don't rebase `main`, or the next merge loses the shared history with Trezor.
