#!/usr/bin/env bash
set -euo pipefail

dxc_root="${LARP_DXC_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/dxc-linux}"
export LD_LIBRARY_PATH="$dxc_root/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$dxc_root/bin/dxc" "$@"
