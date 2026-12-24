@echo off
rem SPDX-FileCopyrightText: 2026 KUMAVINI
rem SPDX-License-Identifier: GPL-3.0-only
setlocal
cd /d "%~dp0" || goto fail
if not exist "install.cmd" goto extract
if not exist "src\studio.py" goto extract
set "PYTHONHOME="
set "PYTHONPATH="
call "%~dp0install.cmd" --auto
if errorlevel 1 goto fail
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File "tools\shortcut.ps1" 2>nul || echo Desktop shortcut unavailable.
start "" ".venv\Scripts\pythonw.exe" -X utf8 "src\studio.py" || goto fail
exit /b 0
:extract
echo Some files are missing. Extract the whole ZIP to a folder first, then run start.cmd there.
pause
exit /b 1
:fail
echo Could not start Image2Live. Check the folder and run install.cmd.
pause
exit /b 1
