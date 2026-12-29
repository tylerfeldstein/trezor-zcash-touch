# Source this file to get a shell in which trezor-firmware builds on macOS without Nix.
#   source tools/env.sh
_root="$(cd "$(dirname "${BASH_SOURCE[0]:-${(%):-%x}}")/.." && pwd)"
export SAFE7_ROOT="$_root"
export PKG_CONFIG_PATH="/opt/homebrew/opt/jpeg-turbo/lib/pkgconfig"
export LIBCLANG_PATH="/opt/homebrew/opt/llvm/lib"
export DYLD_LIBRARY_PATH="/opt/homebrew/lib"
# Apple clang warns about C code that upstream's pinned compilers accept. Keep these as
# warnings instead of errors. Only the emulator is built in this environment; device
# firmware is built in upstream's Docker image, where -Werror stays in force.
export CFLAGS="-Wno-error"
source "$_root/trezor-firmware/.venv/bin/activate"
