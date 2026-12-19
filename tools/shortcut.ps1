# SPDX-License-Identifier: GPL-3.0-only
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
if (-not $desktop) { exit 1 }
$path = Join-Path $desktop "Image2Live for Live2D.lnk"
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($path)
$target = Join-Path $root "start.cmd"
$icon = "$(Join-Path $root 'src\image2live.ico'),0"
if ($link.TargetPath -eq $target -and $link.IconLocation -eq $icon -and $link.WorkingDirectory -eq $root) { exit 0 }
if ($link.TargetPath -and $link.TargetPath -ne $target -and (Test-Path -LiteralPath $link.TargetPath)) { exit 0 }
$link.TargetPath = $target
$link.WorkingDirectory = $root
$link.IconLocation = $icon
$link.Description = "Make Live2D easy"
$link.WindowStyle = 7
$link.Save()
