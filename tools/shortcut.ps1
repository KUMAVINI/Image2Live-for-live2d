# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
if (-not $desktop) { exit 1 }
$path = Join-Path $desktop "Image2Live for Live2D.lnk"
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($path)
$target = Join-Path $root "start.cmd"
$original = Join-Path $root 'src\image2live.ico'
# A new filename prevents Explorer from reusing an older cached mascot.
$hash = (Get-FileHash -LiteralPath $original -Algorithm SHA256).Hash.Substring(0,16)
$cache = Join-Path $env:LOCALAPPDATA 'LayerMotionStudio\icons'
[void][IO.Directory]::CreateDirectory($cache)
$cached = Join-Path $cache "kuma-$hash.ico"
if (-not (Test-Path -LiteralPath $cached)) {
    Copy-Item -LiteralPath $original -Destination $cached
}
$icon = "$cached,0"
# This runs at every start. A shortcut that was made for this folder once and is gone was deleted by the user.
$made = Join-Path $root '.venv\shortcut-made'
if ((Test-Path -LiteralPath $made) -and -not (Test-Path -LiteralPath $path)) { exit 0 }
if ($link.TargetPath -eq $target -and $link.IconLocation -eq $icon -and $link.WorkingDirectory -eq $root) {
    [IO.File]::WriteAllText($made, "")
    exit 0
}
if ($link.TargetPath -and $link.TargetPath -ne $target -and (Test-Path -LiteralPath $link.TargetPath)) { exit 0 }
$link.TargetPath = $target
$link.WorkingDirectory = $root
$link.IconLocation = $icon
$link.Description = "Make Live2D easy"
$link.WindowStyle = 7
$link.Save()
[IO.File]::WriteAllText($made, "")

Add-Type -Namespace Image2Live -Name Shell -MemberDefinition @"
[System.Runtime.InteropServices.DllImport("shell32.dll", CharSet=System.Runtime.InteropServices.CharSet.Unicode)]
public static extern void SHChangeNotify(int eventId, uint flags, string path, System.IntPtr unused);
"@
[Image2Live.Shell]::SHChangeNotify(0x2000, 5, $path, [IntPtr]::Zero)