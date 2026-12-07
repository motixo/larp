#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
game="${LARP_GAME_DIR:-}"
if [[ ${1:-} == --help ]]; then
    printf 'Usage: %s [game-directory] [larp-run-arguments...]\n' "$0"
    printf 'Set LARP_GAME_DIR to pass the directory through the environment instead.\n'
    exit 0
fi
if [[ $# -gt 0 && $1 != -* ]]; then
    game="$1"
    shift
fi
if [[ -z "$game" || ! -f "$game/game_scarlett_master.exe" ]]; then
    printf 'Pass the directory containing game_scarlett_master.exe or set LARP_GAME_DIR.\n' >&2
    exit 2
fi
game="$(cd "$game" && pwd)"

state="${LARP_STATE:-${XDG_DATA_HOME:-$HOME/.local/share}/larp}"
binary="${LARP_BIN:-$repo/target/x86_64-pc-windows-msvc/release/larp.exe}"
if [[ ! -f "$binary" ]]; then
    printf 'larp.exe not found at %s. Build it or set LARP_BIN.\n' "$binary" >&2
    exit 2
fi

if [[ -n ${LARP_WINE_BIN_DIR:-} ]]; then
    export PATH="$LARP_WINE_BIN_DIR:$PATH"
fi
if [[ -n ${LARP_WINE_LIB_DIR:-} ]]; then
    export LD_LIBRARY_PATH="$LARP_WINE_LIB_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
wine_binary="${WINE:-wine}"
if ! command -v "$wine_binary" >/dev/null; then
    printf 'Wine launcher not found: %s\n' "$wine_binary" >&2
    exit 2
fi

mkdir -p "$state"/{larp-cache,larp-data,nvidia-shaders,vkd3d-cache}
state="$(cd "$state" && pwd)"
binary="$(cd "$(dirname -- "$binary")" && pwd)/$(basename -- "$binary")"

winpath() { printf 'Z:%s' "${1//\//\\}"; }

export WINEPREFIX="${WINEPREFIX:-$state/prefix}"
export WINEDEBUG="${WINEDEBUG:--all}"
export WINEFSYNC="${WINEFSYNC:-1}"
export GLIBC_TUNABLES="${GLIBC_TUNABLES:-glibc.pthread.rseq=0}"
export WINEDLLOVERRIDES="${WINEDLLOVERRIDES:-d3d12,d3d12core,d3d11,dxgi,d3dcompiler_47,nvapi64,nvofapi64=n;nvcuda=b}"
export DXVK_CONFIG="${DXVK_CONFIG:-dxgi.hideNvidiaGpu = False}"
export DXVK_ENABLE_NVAPI="${DXVK_ENABLE_NVAPI:-1}"
export PROTON_ENABLE_NVAPI="${PROTON_ENABLE_NVAPI:-1}"
export __GL_SHADER_DISK_CACHE="${__GL_SHADER_DISK_CACHE:-1}"
export __GL_SHADER_DISK_CACHE_SIZE="${__GL_SHADER_DISK_CACHE_SIZE:-4294967296}"
export __GL_SHADER_DISK_CACHE_PATH="${__GL_SHADER_DISK_CACHE_PATH:-$state/nvidia-shaders}"
export VKD3D_SHADER_CACHE_PATH="${VKD3D_SHADER_CACHE_PATH:-$state/vkd3d-cache}"

export LARP_GAME_DIR="$(winpath "$game")"
export LARP_CACHE_DIR="${LARP_CACHE_DIR:-$(winpath "$state/larp-cache")}"
export LARP_DATA_DIR="${LARP_DATA_DIR:-$(winpath "$state/larp-data")}"
if [[ -z ${LARP_SHADER_REPLACE:-} ]]; then
    if [[ -d ${binary%/*}/shader-replace ]]; then
        export LARP_SHADER_REPLACE="$(winpath "${binary%/*}/shader-replace")"
    elif [[ -d $repo/target/shader-replace ]]; then
        export LARP_SHADER_REPLACE="$(winpath "$repo/target/shader-replace")"
    fi
fi
if [[ -z ${LARP_DLSS_PATH:-} && -f $repo/tools/dlss/nvngx_dlss.dll ]]; then
    export LARP_DLSS_PATH="$(winpath "$repo/tools/dlss")"
fi
if [[ -z ${LARP_FSR_PATH:-} && -d $repo/tools/fsr ]]; then
    export LARP_FSR_PATH="$(winpath "$repo/tools/fsr")"
fi
export LARP_RESOLUTION="${LARP_RESOLUTION:-1920x1080}"
export LARP_FULLSCREEN="${LARP_FULLSCREEN:-1}"
export LARP_FRAME_RATE="${LARP_FRAME_RATE:-60}"
export LARP_UPSCALER="${LARP_UPSCALER:-dlss}"
if [[ ${LARP_UPSCALER,,} == dlss ]]; then
    export LARP_UPSCALER_SCALE="${LARP_UPSCALER_SCALE:-0.58}"
else
    export LARP_UPSCALER_SCALE="${LARP_UPSCALER_SCALE:-0.667}"
fi
export LARP_DLSS_PRESET="${LARP_DLSS_PRESET:-K}"
export LARP_REFLEX="${LARP_REFLEX:-off}"
export LARP_FRAME_GENERATOR="${LARP_FRAME_GENERATOR:-fsr}"
export LARP_FRAME_GENERATION="${LARP_FRAME_GENERATION:-off}"
export LARP_MIP_CAP_MODE="${LARP_MIP_CAP_MODE:-peds}"
export LARP_PIPELINE_HOLD="${LARP_PIPELINE_HOLD:-drawn}"
export LARP_WARM_DRAWN="${LARP_WARM_DRAWN:-1}"
export LARP_PSO_EVICT_SECS="${LARP_PSO_EVICT_SECS:-600}"
export LARP_CARD_COPIES_MB="${LARP_CARD_COPIES_MB:-256}"
export LARP_WINDOW_MAPPED_MB="${LARP_WINDOW_MAPPED_MB:-192}"
export LARP_KEPT_MIPS_MB="${LARP_KEPT_MIPS_MB:-64}"
export LARP_CPU_BUDGET_PCT="${LARP_CPU_BUDGET_PCT:-35}"
export LARP_TEX_BUDGET_MB="${LARP_TEX_BUDGET_MB:-672}"
export LARP_TEXTURE_AT_CACHE="${LARP_TEXTURE_AT_CACHE:-1}"
export LARP_PERF_OVERLAY="${LARP_PERF_OVERLAY:-1}"
export LARP_LOG="${LARP_LOG:-info}"

args=(--execute --console "${LARP_CONSOLE:-series-s}")
if [[ -n ${LARP_CARD_BUDGET:-} ]]; then
    args+=(--card-budget "$LARP_CARD_BUDGET")
fi
if [[ -n ${LARP_STREAM_BUDGET:-} ]]; then
    args+=(--stream-budget "$LARP_STREAM_BUDGET")
fi
exec "$wine_binary" "$(winpath "$binary")" run "$(winpath "$game/game_scarlett_master.exe")" "${args[@]}" "$@"
