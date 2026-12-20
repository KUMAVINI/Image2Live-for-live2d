@echo off
rem SPDX-FileCopyrightText: 2026 KUMAVINI
rem SPDX-License-Identifier: GPL-3.0-only
setlocal
cd /d "%~dp0" || goto fail
if not exist ".venv\Scripts\pythonw.exe" (
  call install.cmd
  if errorlevel 1 exit /b 1
)
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File "tools\shortcut.ps1" 2>nul || echo Desktop shortcut unavailable.
start "" ".venv\Scripts\pythonw.exe" -X utf8 "src\studio.py" || goto fail
exit /b 0
:fail
echo Could not start Layer Motion Studio. Check the folder and run install.cmd.
pause
exit /b 1
