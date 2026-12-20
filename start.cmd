@echo off
rem SPDX-FileCopyrightText: 2026 KUMAVINI
rem SPDX-License-Identifier: GPL-3.0-only
setlocal
cd /d "%~dp0" || goto fail
set "PYTHONHOME="
set "PYTHONPATH="
call "%~dp0install.cmd" --auto
if errorlevel 1 goto fail
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File "tools\shortcut.ps1" 2>nul || echo Desktop shortcut unavailable.
start "" ".venv\Scripts\pythonw.exe" -X utf8 "src\studio.py" || goto fail
exit /b 0
:fail
echo Could not start Image2Live. Check the folder and run install.cmd.
pause
exit /b 1
