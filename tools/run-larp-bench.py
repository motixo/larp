#!/usr/bin/env python3
"""Guarded Proton benchmark runner for larp.exe (waits for one-time pipeline compile, enters 3D world, benchmarks gameplay)."""
import ctypes as C
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

LARP_REPO = Path(__file__).resolve().parents[1]
STATE = Path(os.environ.get(
    "LARP_STATE", Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "larp",
)).expanduser().resolve()
game_dir = os.environ.get("LARP_GAME_DIR")
if not game_dir or not (Path(game_dir).expanduser() / "game_scarlett_master.exe").is_file():
    sys.exit("Set LARP_GAME_DIR to the directory containing game_scarlett_master.exe.")
if not os.environ.get("DISPLAY"):
    sys.exit("Set DISPLAY to the X11 display for the benchmark.")

DUMP = Path(game_dir).expanduser().resolve()
DISPLAY = os.environ["DISPLAY"].encode()
case_name = sys.argv[1] if len(sys.argv) > 1 else "larp-test"
if not re.fullmatch(r"[A-Za-z0-9_-]+", case_name):
    sys.exit("Use letters, numbers, underscores, or hyphens for the benchmark name.")
play_seconds = int(os.environ.get("PLAY_SECONDS", "210"))
max_total_seconds = int(os.environ.get("MAX_TOTAL_SECONDS", "2400"))
free_gpu_floor = int(os.environ.get("SAFE_FREE_MB", "1024"))
console = os.environ.get("LARP_CONSOLE", "series-s")
card_budget = os.environ.get("LARP_CARD_BUDGET", "6144")
stream_budget = os.environ.get("LARP_STREAM_BUDGET", "")

case_dir = STATE / "test" / case_name
case_dir.mkdir(parents=True, exist_ok=True)
(STATE / "larp-cache").mkdir(parents=True, exist_ok=True)
(STATE / "larp-data").mkdir(parents=True, exist_ok=True)
(STATE / "nvidia-shaders").mkdir(parents=True, exist_ok=True)
(STATE / "vkd3d-cache").mkdir(parents=True, exist_ok=True)

def winpath(p: Path) -> str:
    return "Z:" + str(p).replace("/", "\\")

def available_mb() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return 0

def gpu_mem():
    r = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used,memory.free", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, timeout=2, check=True,
    )
    used, free = [int(x.strip()) for x in r.stdout.splitlines()[0].split(",")]
    return used, free

class X11Helper:
    def __init__(self):
        self.x11 = C.CDLL("libX11.so.6")
        self.xtst = C.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.argtypes = [C.c_char_p]
        self.x11.XOpenDisplay.restype = C.c_void_p
        self.x11.XCloseDisplay.argtypes = [C.c_void_p]
        self.x11.XDefaultRootWindow.argtypes = [C.c_void_p]
        self.x11.XDefaultRootWindow.restype = C.c_ulong
        self.x11.XQueryTree.argtypes = [
            C.c_void_p, C.c_ulong, C.POINTER(C.c_ulong), C.POINTER(C.c_ulong),
            C.POINTER(C.POINTER(C.c_ulong)), C.POINTER(C.c_uint),
        ]
        self.x11.XFetchName.argtypes = [C.c_void_p, C.c_ulong, C.POINTER(C.c_char_p)]
        self.x11.XFree.argtypes = [C.c_void_p]
        self.x11.XRaiseWindow.argtypes = [C.c_void_p, C.c_ulong]
        self.x11.XSetInputFocus.argtypes = [C.c_void_p, C.c_ulong, C.c_int, C.c_ulong]
        self.x11.XKeysymToKeycode.argtypes = [C.c_void_p, C.c_ulong]
        self.x11.XKeysymToKeycode.restype = C.c_uint
        self.x11.XFlush.argtypes = [C.c_void_p]
        self.xtst.XTestFakeKeyEvent.argtypes = [C.c_void_p, C.c_uint, C.c_int, C.c_ulong]
        self._handler = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)(lambda a, b: 0)
        self.x11.XSetErrorHandler(self._handler)

    def find_window(self):
        d = self.x11.XOpenDisplay(DISPLAY)
        if not d:
            return None, ""
        found = []
        def walk(w, depth=0):
            if depth > 5 or found:
                return
            name = C.c_char_p()
            if self.x11.XFetchName(d, w, C.byref(name)) and name:
                title = name.value.decode(errors="replace")
                self.x11.XFree(C.cast(name, C.c_void_p))
                low = title.lower()
                if any(k in low for k in ("larp", "americas", "victory", "grand theft", "scarlett")):
                    found.append((w, title))
                    return
            parent, root, count = C.c_ulong(), C.c_ulong(), C.c_uint()
            children = C.POINTER(C.c_ulong)()
            ids = []
            if self.x11.XQueryTree(d, w, C.byref(root), C.byref(parent), C.byref(children), C.byref(count)):
                ids = [children[i] for i in range(count.value)]
                if children:
                    self.x11.XFree(children)
            for child in ids:
                walk(child, depth + 1)
        try:
            walk(self.x11.XDefaultRootWindow(d))
        finally:
            self.x11.XCloseDisplay(d)
        return found[0] if found else (None, "")

    def send_enter(self):
        w, title = self.find_window()
        if not w:
            return False
        d = self.x11.XOpenDisplay(DISPLAY)
        if not d:
            return False
        try:
            self.x11.XRaiseWindow(d, w)
            # RevertToParent = 2, CurrentTime = 0
            self.x11.XSetInputFocus(d, w, 2, 0)
            self.x11.XFlush(d)
            time.sleep(0.15)
            kc = self.x11.XKeysymToKeycode(d, 0xFF0D)  # XK_Return
            self.xtst.XTestFakeKeyEvent(d, kc, 1, 0)
            self.x11.XFlush(d)
            time.sleep(0.2)
            self.xtst.XTestFakeKeyEvent(d, kc, 0, 0)
            self.x11.XFlush(d)
            return True
        finally:
            self.x11.XCloseDisplay(d)

    def capture(self, dest: Path) -> str:
        w, title = self.find_window()
        if not w:
            return ""
        subprocess.run(
            ["import", "-window", hex(w), str(dest)],
            timeout=12, check=True,
        )
        return f"{hex(w)} {title}"

x11 = X11Helper()

env = os.environ.copy()
if wine_bin_dir := env.get("LARP_WINE_BIN_DIR"):
    env["PATH"] = wine_bin_dir + ":" + env.get("PATH", os.defpath)
if wine_lib_dir := env.get("LARP_WINE_LIB_DIR"):
    env["LD_LIBRARY_PATH"] = ":".join(filter(None, (wine_lib_dir, env.get("LD_LIBRARY_PATH"))))
env.setdefault("WINEPREFIX", str(STATE / "prefix"))
env["WINEDEBUG"] = "-all"
env["WINEFSYNC"] = "1"
env["GLIBC_TUNABLES"] = "glibc.pthread.rseq=0"
env["WINEDLLOVERRIDES"] = "d3d12,d3d12core,d3d11,dxgi,d3dcompiler_47,nvapi64,nvofapi64=n;nvcuda=b"
env["DXVK_CONFIG"] = "dxgi.hideNvidiaGpu = False"
env["DXVK_ENABLE_NVAPI"] = "1"
env["PROTON_ENABLE_NVAPI"] = "1"
env["__GL_SHADER_DISK_CACHE"] = "1"
env["__GL_SHADER_DISK_CACHE_SIZE"] = "3758096384"
env["__GL_SHADER_DISK_CACHE_SKIP_CLEANUP"] = "1"
env["__GL_SHADER_DISK_CACHE_PATH"] = str(STATE / "nvidia-shaders")
env["VKD3D_SHADER_CACHE_PATH"] = str(STATE / "vkd3d-cache")
env.pop("VK_LAYER_PATH", None)
env.pop("VK_INSTANCE_LAYERS", None)

env["LARP_GAME_DIR"] = winpath(DUMP)
env["LARP_CACHE_DIR"] = winpath(STATE / "larp-cache")
env["LARP_DATA_DIR"] = winpath(STATE / "larp-data")
env["LARP_SHADER_REPLACE"] = winpath(LARP_REPO / "target/shader-replace")
env.setdefault("LARP_DLSS_PATH", winpath(LARP_REPO / "tools/dlss"))
env.setdefault("LARP_RESOLUTION", "1920x1080")
env.setdefault("LARP_FRAME_RATE", "60")
env.setdefault("LARP_FRAME_GENERATION", "off")
env.setdefault("LARP_UPSCALER", "dlss")
env.setdefault("LARP_PERF_OVERLAY", "1")
env.setdefault("LARP_LOG", "info")

for kv in sys.argv[2:]:
    if "=" in kv:
        k, v = kv.split("=", 1)
        env[k] = v

if env["LARP_UPSCALER"].lower() == "dlss":
    env.setdefault("LARP_UPSCALER_SCALE", "0.58")

avail = available_mb()
cap = max(2048, avail - 4096)
unit = f"larp-bench-{os.getpid()}.scope"
larp_exe = Path(
    os.environ.get("LARP_BIN", LARP_REPO / "target/x86_64-pc-windows-msvc/release/larp.exe"),
).expanduser().resolve()
if not larp_exe.is_file():
    sys.exit(f"larp.exe not found at {larp_exe}. Build it or set LARP_BIN.")
game_exe = DUMP / "game_scarlett_master.exe"

cmd = [
    "systemd-run", "--user", "--scope", "--collect", "-q",
    "--unit", unit,
    "-p", f"MemoryMax={cap}M",
    "-p", "MemorySwapMax=4096M",
    "--",
    env.get("WINE", "wine"), winpath(larp_exe), "run", winpath(game_exe),
    "--execute", "--console", console,
]
if card_budget and card_budget != "0":
    cmd.extend(["--card-budget", card_budget])
if stream_budget and stream_budget != "0":
    cmd.extend(["--stream-budget", stream_budget])

log_path = case_dir / "play.log"
initial_avail = available_mb()
min_avail = initial_avail
max_vram_used = 0
min_vram_free = 999999
captures = []
play_shots = [int(x) for x in os.environ["PLAY_SHOTS"].split(",") if x.strip()] if os.environ.get("PLAY_SHOTS") else [10, 30, 70, 110, 150, 190]
shot_idx = 0

since = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
started = time.monotonic()
input_released_at = None
world_started_at = None
last_enter_at = 0.0
last_progress_at = 0.0
log_pos = 0
last_being_made = None
last_draws = 0
last_fps = 0.0

ansi_re = re.compile(r"\x1b\[[0-9;]*m")
host_re = re.compile(r"([0-9.]+) fps, ([0-9.]+) ms/frame .*? (\d+) draws/frame.*?(\d+) being made")

def stop(reason: str):
    print(f"[guard] stopping {unit}: {reason}", flush=True)
    subprocess.run(["systemctl", "--user", "kill", "--kill-whom=all", "--signal=SIGTERM", unit], capture_output=True)
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    subprocess.run(["systemctl", "--user", "kill", "--kill-whom=all", "--signal=SIGKILL", unit], capture_output=True)
    try:
        child.wait(timeout=3)
    except subprocess.TimeoutExpired:
        pass

with log_path.open("wb") as logf:
    child = subprocess.Popen(cmd, env=env, cwd=LARP_REPO, stdout=logf, stderr=subprocess.STDOUT)
    reason = None
    try:
        while child.poll() is None:
            now = time.monotonic()
            elapsed = now - started
            cur_avail = available_mb()
            min_avail = min(min_avail, cur_avail)
            used, free = 0, 999999
            try:
                used, free = gpu_mem()
                max_vram_used = max(max_vram_used, used)
                min_vram_free = min(min_vram_free, free)
                if free < free_gpu_floor:
                    reason = f"only {free} MiB VRAM free; reserve is {free_gpu_floor} MiB"
            except Exception:
                pass
            if cur_avail < 3072:
                reason = f"only {cur_avail} MiB host RAM available"
            if elapsed >= max_total_seconds:
                reason = f"max total time reached ({max_total_seconds}s)"

            # Tail play.log incrementally
            try:
                with log_path.open("r", errors="replace") as rf:
                    rf.seek(log_pos)
                    chunk = rf.read()
                    log_pos = rf.tell()
                if chunk:
                    clean = ansi_re.sub("", chunk)
                    if input_released_at is None and "the title gets its input" in clean:
                        input_released_at = elapsed
                        print(f"[{elapsed:.0f}s] Pipelines done! Title input released.", flush=True)
                    for m in host_re.finditer(clean):
                        last_fps = float(m.group(1))
                        last_draws = int(m.group(3))
                        last_being_made = int(m.group(4))
                        if world_started_at is None and last_draws >= 500:
                            world_started_at = now
                            print(f"[{elapsed:.0f}s] 3D WORLD STARTED! ({last_fps:.1f} fps, {last_draws} draws/frame)", flush=True)
            except Exception:
                pass

            # Once pipelines are done and we're still on the menu (draws >= 11), send Enter every 10s
            if input_released_at is not None and world_started_at is None and last_draws >= 11 and now - last_enter_at >= 10.0:
                if x11.send_enter():
                    last_enter_at = now
                    print(f"[{elapsed:.0f}s] Sent Enter to dismiss menu (draws={last_draws}, being_made={last_being_made})", flush=True)

            if now - last_progress_at >= 30.0:
                last_progress_at = now
                phase = f"3D+{now - world_started_at:.0f}s" if world_started_at else ("menu" if input_released_at else "compiling")
                print(
                    f"[{elapsed:.0f}s | {phase}] fps={last_fps:.1f} draws={last_draws} being_made={last_being_made} | "
                    f"RAM drop={initial_avail - cur_avail} MiB | VRAM={used}M used/{free}M free",
                    flush=True,
                )

            if world_started_at is not None:
                play_elapsed = now - world_started_at
                if shot_idx < len(play_shots) and play_elapsed >= play_shots[shot_idx]:
                    s = play_shots[shot_idx]
                    shot_idx += 1
                    dest = case_dir / f"frame-{s}.png"
                    try:
                        win = x11.capture(dest)
                        captures.append({"play_seconds": s, "total_seconds": round(elapsed, 1), "path": str(dest), "window": win})
                        print(f"Capture 3D+{s}s: {win} | RAM drop {initial_avail - cur_avail} MiB | VRAM {used}M/{free}M", flush=True)
                    except Exception as e:
                        print(f"Capture 3D+{s}s failed: {e}", flush=True)
                if play_elapsed >= play_seconds:
                    reason = f"3D gameplay benchmark finished after {play_seconds}s"

            try:
                jr = subprocess.run(
                    ["journalctl", "-k", "--since", since, "--no-pager", "-q", "-g",
                     "intermapRegisterDmaMapping|nvAssertFailed|NVRM: Xid|Failed to allocate NVKMS"],
                    capture_output=True, text=True, timeout=2,
                )
                if jr.stdout.strip():
                    reason = "NVIDIA kernel driver error"
            except Exception:
                pass
            if reason:
                stop(reason)
                break
            time.sleep(1)
    except KeyboardInterrupt:
        stop("interrupted")

summary = {
    "case": case_name,
    "console": console,
    "card_budget": card_budget,
    "total_seconds": round(time.monotonic() - started, 1),
    "input_released_at_s": round(input_released_at, 1) if input_released_at is not None else None,
    "world_started_at_s": round(world_started_at - started, 1) if world_started_at is not None else None,
    "play_seconds": round(time.monotonic() - world_started_at, 1) if world_started_at is not None else 0.0,
    "exit_code": child.returncode,
    "stop_reason": reason,
    "initial_ram_avail_mb": initial_avail,
    "min_ram_avail_mb": min_avail,
    "peak_ram_drop_mb": initial_avail - min_avail,
    "max_vram_used_mb": max_vram_used,
    "min_vram_free_mb": min_vram_free,
    "captures": captures,
    "log": str(log_path),
}
(case_dir / "summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2), flush=True)
