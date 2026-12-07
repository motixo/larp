# larp

A modified version of [VIctory](https://github.com/Marvisak/VIctory), a
compatibility layer that runs an Xbox Series title natively on Windows from
files the user supplies.

**This repository contains no game files, code or assets.** You need your own
copy of the game. It is not affiliated with or endorsed by the game's
developer or publisher.

## This fork

This branch is based on the original CNF LARP source (1c2a608), preserved on
[upstream's stock branch](https://github.com/larpcity/larp/tree/stock-original).
### Changes from stock LARP

| Area | Changes |
| --- | --- |
| VRAM and streaming | Size-classed D3D12 texture heaps, tighter residency budgets, eviction of cold cached textures, and DXGI pressure tracking against the configured video-memory budget. The pressure controller relaxes mip limits after memory headroom recovers. |
| Host memory and uploads | Bounded copy and mapping windows, selective staging and readback, and revised DirectStorage and BCPack paths. |
| Frame pacing | Batched and inline uploads, descriptor-table caching, command-list reuse, and fewer redundant barriers and waits. |
| Shaders and pipelines | Preserve the disk caches, prewarm previously drawn pipelines, age out idle PSOs, and fix selected translated and replacement shaders for water, lighting, and buffer access across page boundaries. |
| Launchers | A portable Wine/Proton launcher, a guarded Linux benchmark, and a Windows x64 example with an 8 GiB VRAM preset. |

## Windows x64 example

Download the example ZIP from [Releases](https://github.com/motixo/larp/releases)
and extract it. It includes `larp.exe`, `Play-LARP.cmd`, and the compiled
replacement shaders. Frame generation is disabled in this launcher.

1. Install the [Microsoft Visual C++ x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/).
2. Download [DirectX 12 Agility SDK 1.620.2](https://www.nuget.org/packages/Microsoft.Direct3D.D3D12/1.620.2).
   Open the NuGet package as a ZIP and copy `build/native/bin/x64/D3D12Core.dll`
   into a `D3D12` folder next to `larp.exe`.
3. Give the launcher the folder containing your own compatible title executable
   and data. For example, from PowerShell:

   ```powershell
   .\Play-LARP.cmd "D:\Games\My Game Files"
   ```

### 8 GiB VRAM profile

The example's executable defaults to Series S and an 8192 MiB card budget.
LARP uses the lower of this cap and the available DXGI budget, then reserves
at least 384 MiB of headroom inside that budget. At an 8192 MiB budget the
internal target is 7680 MiB. This is a soft target for LARP's allocations,
so driver allocations and the desktop can change total VRAM use. Texture
detail can adapt under sustained memory pressure. The launcher defaults to
1080p and leaves the title's streaming budget at its Series S default.

Set `LARP_CARD_BUDGET=0` in your environment to use the system budget, or give
an explicit value in MiB. The executable also accepts `--card-budget` and
`--console` directly. Frame generation is off in the Windows launcher.
For DLSS upscaling on a compatible NVIDIA system, put your own
`dlss\nvngx_dlss.dll` next to `larp.exe` or set `LARP_DLSS_PATH` to the model folder.
The launchers in this repository default to **DLSS Balanced** when DLSS is
selected, using a render scale of 0.58. Set `LARP_UPSCALER_SCALE` explicitly
to override it, for example `0.667` for Quality.

## Linux / Wine and Proton

Use a configured Wine/Proton prefix with working D3D12 via vkd3d-proton.
For DLSS, the prefix also needs its NVIDIA/DXVK-NVAPI libraries. The shell
launcher accepts an existing `WINEPREFIX`, optional `WINE` and `WINESERVER`
paths, and optional `LARP_WINE_BIN_DIR` and `LARP_WINE_LIB_DIR` directories.

```bash
LARP_BIN="/path/to/extracted-example/larp.exe" \
LARP_UPSCALER=off \
bash tools/play-larp-dlss.sh "/path/to/game folder"
```

If you built from source, the launcher defaults to the Windows executable under
`target/x86_64-pc-windows-msvc/release/`. It finds the replacement shaders next
to the executable or in `target/shader-replace/`. `LARP_DLSS_PATH` takes a Wine
path such as `Z:\path\to\dlss` when you supply an external model directory.
Set `LARP_STATE` to select the cache, save-data and default Wine-prefix location.
It defaults to `$XDG_DATA_HOME/larp` or `~/.local/share/larp`. Set
`LARP_CARD_BUDGET=8192` to use the same cap when launching a stock-profile build.

For a Linux cross-build, install LLVM's `clang-cl`, `lld-link`, `llvm-lib`, Rust,
and Microsoft's Windows SDK and MSVC C++ libraries in a root with `VC`
and `Windows Kits` subdirectories. Provide Linux DXC via `DXC` on your system.

```bash
LARP_MSVC_ROOT="/path/to/msvc-sdk" DXC="/path/to/dxc" bash tools/build-local.sh
```

The optional guarded benchmark needs X11, NVIDIA's `nvidia-smi`, ImageMagick,
and a systemd user session. Set `LARP_GAME_DIR` to the Linux game directory and
use a dedicated display or close other game windows before running it.

## Credits

- **CNF** released the original LARP source under GPL-3.0-or-later.
- **[VIctory](https://github.com/Marvisak/VIctory)** by Marvisak and its
  contributors is the base of everything here. Licensed GPL-3.0-or-later; so
  is this fork.
- **[XCL](https://github.com/ivall/xcl)** by ivall and its contributors
  (GPL-2.0-only) was used as a reference for how the same title behaves under
  another layer. Fixes inspired by it were written anew in VIctory's code.

## Building

Requirements: Windows 10/11 x64, Rust (pinned in `rust-toolchain.toml`), a
C++17 compiler, and `dxc` (the one `DXC` names, else the newest of the Windows
Kits, else `dxc` on the path).

```powershell
cargo build --locked --release -p larp
target\release\larp.exe run <game dir>\<the title's exe> --execute
```

Build the same 8 GiB profile used in the example with
`cargo build --locked --release -p larp --features vram-8gb`. On Linux, append
`build --features vram-8gb` to the cross-build command above.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
