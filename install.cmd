@echo off
rem SPDX-FileCopyrightText: 2026 KUMAVINI
rem SPDX-License-Identifier: GPL-3.0-only
setlocal
cd /d "%~dp0" || goto fail
if not exist "requirements.txt" (
  echo Some files are missing. Extract the whole ZIP to a folder first.
  goto fail
)
set "PYTHONHOME="
set "PYTHONPATH="
set "PY=.venv\Scripts\python.exe"
rem An installation that began as LayerMotionStudio stays there. src\paths.py has the same rule.
set "DATA=%LOCALAPPDATA%\Image2Live"
if not exist "%DATA%\" if exist "%LOCALAPPDATA%\LayerMotionStudio\" set "DATA=%LOCALAPPDATA%\LayerMotionStudio"
set "UV_PYTHON_INSTALL_DIR=%DATA%\python"
set "UV_PYTHON_BIN_DIR=%DATA%\bin"
set "UV=%DATA%\engine\tools\bin\uv.exe"
set "UV_HASH=6F6A56CA3972FB9CEE588969BB47AE8578C8A19E484EB3CB6BEA3AEACA8F4646"
set "UV_WHEEL=https://files.pythonhosted.org/packages/bf/58/06a44d31faa6c149eb8ff52b5f8788a1a7ab49a99600d648c49c96d0f53d/uv-0.14.0-py3-none-win_amd64.whl"
set "UV_WHEEL_HASH=BF2AA77B0798DDC74520593C4A89F37DECA603761EEC08A792587A934F42ECB3"
set "UV_HTTP_RETRIES=3"
set "UV_NO_CONFIG=1"
if /i not "%PROCESSOR_ARCHITECTURE%"=="AMD64" if /i not "%PROCESSOR_ARCHITEW6432%"=="AMD64" (
  echo Image2Live requires Windows x64.
  goto fail
)
call :check 2>nul && goto done
echo [1/3] Preparing a private Python 3.14 environment...
if exist ".venv\Scripts\pythonw.exe" if exist "%PY%" (
  "%PY%" -I -c "import sys,pip; assert sys.version_info[:2]==(3,14) and sys.maxsize>2**32" 2>nul && goto packages
)
rem Use a working system interpreter if present. Skip Store installer aliases.
for /f "delims=" %%P in ('where.exe $PATH:python.exe 2^>nul ^| findstr.exe /i /v "WindowsApps"') do (
  "%%P" -I -c "import sys,venv; assert sys.version_info[:2]==(3,14) and sys.maxsize>2**32" 2>nul && (
    "%%P" -I -m venv .venv && goto packages
  )
)
call :verifyuv && goto managed
echo Downloading the verified uv installer from PyPI...
set "WHEEL=%TEMP%\image2live-uv-%RANDOM%-%RANDOM%.whl"
"%SystemRoot%\System32\curl.exe" -q -fSL --proto "=https" --retry 3 --connect-timeout 25 --speed-time 90 --speed-limit 512 "%UV_WHEEL%" -o "%WHEEL%" || goto fail
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; if ((Get-FileHash -LiteralPath $env:WHEEL -Algorithm SHA256).Hash -ne $env:UV_WHEEL_HASH) {throw 'uv archive checksum mismatch'}; Add-Type -AssemblyName System.IO.Compression.FileSystem; $z=[IO.Compression.ZipFile]::OpenRead($env:WHEEL); try { $exe=$z.Entries | Where-Object Name -eq 'uv.exe'; [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($env:UV)); [IO.Compression.ZipFileExtensions]::ExtractToFile($exe,$env:UV+'.part',$true); if ((Get-FileHash -LiteralPath ($env:UV+'.part')).Hash -ne $env:UV_HASH) {throw 'uv checksum mismatch'}; Move-Item -LiteralPath ($env:UV+'.part') -Destination $env:UV -Force } finally {$z.Dispose(); Remove-Item -LiteralPath $env:WHEEL}" || goto fail
call :verifyuv || goto fail
:managed
"%UV%" venv --managed-python --python 3.14 --allow-existing --seed .venv || goto fail
:packages
echo [2/3] Installing GUI packages...
"%PY%" -I -m pip install --disable-pip-version-check --only-binary=:all: --retries 3 -r requirements.txt || goto fail
echo [3/3] Verifying Python, Qt and image support...
call :check || goto fail
echo Image2Live is ready.
:done
if /i not "%~1"=="--auto" pause
exit /b 0

:check
if not exist ".venv\Scripts\pythonw.exe" exit /b 1
if not exist "%PY%" exit /b 1
"%PY%" -I -c "import sys,numpy,PySide6.QtWidgets,PIL,psd_tools,importlib.metadata as m; assert sys.version_info[:2]==(3,14) and sys.maxsize>2**32 and m.version('Pillow')=='13.0.0' and m.version('psd-tools')=='1.28.0' and m.version('JPype1')=='1.8.1' and m.version('PySide6-Essentials')=='6.12.1'"
exit /b %errorlevel%

:verifyuv
if not exist "%UV%" exit /b 1
powershell.exe -NoProfile -NonInteractive -Command "if ((Get-FileHash -LiteralPath $env:UV -Algorithm SHA256).Hash -ne $env:UV_HASH) {exit 1}"
exit /b %errorlevel%

:fail
echo Setup failed. Check your network, disk space and write permissions. Run install.cmd to retry.
if /i not "%~1"=="--auto" pause
exit /b 1
