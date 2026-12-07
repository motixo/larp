@echo off
setlocal DisableDelayedExpansion

set "LARP_EXE=%~dp0larp.exe"
if not defined LARP_BIN if not exist "%LARP_EXE%" set "LARP_EXE=%~dp0..\target\release\larp.exe"
if defined LARP_BIN set "LARP_EXE=%LARP_BIN%"
if not exist "%LARP_EXE%" (
    echo larp.exe was not found. Extract the example ZIP or set LARP_BIN to a built larp.exe.
    exit /b 2
)
for %%F in ("%LARP_EXE%") do set "LARP_BIN_DIR=%%~dpF"
if not exist "%LARP_BIN_DIR%D3D12\D3D12Core.dll" (
    echo Put the D3D12Core.dll from Agility SDK 1.620.2 in the D3D12 folder next to larp.exe.
    exit /b 2
)

if not "%~1"=="" set "LARP_GAME_DIR=%~f1"
if not defined LARP_GAME_DIR goto usage
if not exist "%LARP_GAME_DIR%\game_scarlett_master.exe" goto usage

if not defined LARP_SHADER_REPLACE if exist "%LARP_BIN_DIR%shader-replace\" set "LARP_SHADER_REPLACE=%LARP_BIN_DIR%shader-replace"
if not defined LARP_DLSS_PATH if exist "%LARP_BIN_DIR%dlss\nvngx_dlss.dll" set "LARP_DLSS_PATH=%LARP_BIN_DIR%dlss"
if not defined LARP_UPSCALER if defined LARP_DLSS_PATH set "LARP_UPSCALER=dlss"
if not defined LARP_UPSCALER set "LARP_UPSCALER=off"
if not defined LARP_UPSCALER_SCALE if /I "%LARP_UPSCALER%"=="dlss" set "LARP_UPSCALER_SCALE=0.58"
if not defined LARP_UPSCALER_SCALE set "LARP_UPSCALER_SCALE=0.667"
if not defined LARP_DLSS_PRESET set "LARP_DLSS_PRESET=K"
if not defined LARP_RESOLUTION set "LARP_RESOLUTION=1920x1080"
if not defined LARP_FULLSCREEN set "LARP_FULLSCREEN=1"
if not defined LARP_FRAME_RATE set "LARP_FRAME_RATE=60"
if not defined LARP_REFLEX set "LARP_REFLEX=off"
set "LARP_FRAME_GENERATION=off"
if not defined LARP_MIP_CAP_MODE set "LARP_MIP_CAP_MODE=peds"
if not defined LARP_PIPELINE_HOLD set "LARP_PIPELINE_HOLD=drawn"
if not defined LARP_WARM_DRAWN set "LARP_WARM_DRAWN=1"
if not defined LARP_PSO_EVICT_SECS set "LARP_PSO_EVICT_SECS=600"
if not defined LARP_CARD_COPIES_MB set "LARP_CARD_COPIES_MB=256"
if not defined LARP_WINDOW_MAPPED_MB set "LARP_WINDOW_MAPPED_MB=192"
if not defined LARP_KEPT_MIPS_MB set "LARP_KEPT_MIPS_MB=64"
if not defined LARP_CPU_BUDGET_PCT set "LARP_CPU_BUDGET_PCT=35"
if not defined LARP_TEX_BUDGET_MB set "LARP_TEX_BUDGET_MB=672"
if not defined LARP_TEXTURE_AT_CACHE set "LARP_TEXTURE_AT_CACHE=1"
if not defined LARP_PERF_OVERLAY set "LARP_PERF_OVERLAY=1"
if not defined LARP_LOG set "LARP_LOG=info"
if not defined LARP_CONSOLE set "LARP_CONSOLE=series-s"

set "LARP_CARD_ARG="
set "LARP_STREAM_ARG="
if defined LARP_CARD_BUDGET set LARP_CARD_ARG=--card-budget "%LARP_CARD_BUDGET%"
if defined LARP_STREAM_BUDGET set LARP_STREAM_ARG=--stream-budget "%LARP_STREAM_BUDGET%"
"%LARP_EXE%" run "%LARP_GAME_DIR%\game_scarlett_master.exe" --execute --console "%LARP_CONSOLE%" %LARP_CARD_ARG% %LARP_STREAM_ARG%
exit /b %errorlevel%

:usage
echo Usage: Play-LARP.cmd "C:\path\to\game-folder"
echo You can also drag the game folder onto Play-LARP.cmd.
exit /b 2
