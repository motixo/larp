#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -z ${LARP_MSVC_ROOT:-} ]]; then
    printf 'Set LARP_MSVC_ROOT to the SDK root containing VC and Windows Kits.\n' >&2
    exit 2
fi
sdk="$(cd "$LARP_MSVC_ROOT" && pwd)"
if [[ ! -d $sdk/VC || ! -d "$sdk/Windows Kits" ]]; then
    printf 'LARP_MSVC_ROOT needs VC and Windows Kits subdirectories.\n' >&2
    exit 2
fi

export CARGO_BUILD_TARGET=x86_64-pc-windows-msvc
export CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_LINKER=lld-link
# Cargo and cc-rs parse flags differently. Keep paths with spaces as single arguments.
export CARGO_ENCODED_RUSTFLAGS
printf -v CARGO_ENCODED_RUSTFLAGS '%s\x1f%s\x1f%s\x1f%s' \
    "-Clink-arg=/winsysroot:$sdk" "--remap-path-prefix=$repo=/larp" \
    "--remap-path-prefix=${CARGO_HOME:-$HOME/.cargo}=/cargo" '-Clink-arg=/PDBALTPATH:%_PDB%'
export CC_x86_64_pc_windows_msvc=clang-cl CXX_x86_64_pc_windows_msvc=clang-cl AR_x86_64_pc_windows_msvc=llvm-lib
export CC_SHELL_ESCAPED_FLAGS=1
export CFLAGS_x86_64_pc_windows_msvc="--target=x86_64-pc-windows-msvc -Wno-unused-command-line-argument -fuse-ld=lld-link \"/winsysroot$sdk\""
export CXXFLAGS_x86_64_pc_windows_msvc="$CFLAGS_x86_64_pc_windows_msvc"

if [[ -z ${DXC:-} && ( -n ${LARP_DXC_ROOT:-} || -x $repo/tools/dxc-linux/bin/dxc ) ]]; then
    export DXC="$repo/tools/dxc-wrap.sh"
fi
cd "$repo"
if [[ $# -eq 0 ]]; then
    set -- build
fi
subcommand=$1
shift
exec cargo "$subcommand" --locked --release -j "${CARGO_BUILD_JOBS:-2}" -p "${PKG:-larp}" "$@"
