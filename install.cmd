@echo off
rem SPDX-FileCopyrightText: 2026 KUMAVINI
rem SPDX-License-Identifier: GPL-3.0-only
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt || goto fail
".venv\Scripts\python.exe" -c "import tkinter, PIL, psd_tools" || goto fail
echo Installed. Run start.cmd to launch.
pause
exit /b 0
:fail
echo Check Python 3.14 x64 with Tk and your network connection.
pause
exit /b 1
