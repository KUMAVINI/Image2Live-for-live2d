# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Where the large tools and results live. Read once at start; a change needs a restart.

Only small settings and this pointer stay in %LOCALAPPDATA%. The AI engine,
models, PSD2Live, FFmpeg and results go under the chosen root."""
import json
import os
from pathlib import Path
import uuid


def home():
    """Image2Live in %LOCALAPPDATA%. An installation that began as LayerMotionStudio stays there,
    because its tools contain that path. install.cmd and shortcut.ps1 follow the same rule."""
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    new, old = base/"Image2Live", base/"LayerMotionStudio"
    return old if old.is_dir() and not new.is_dir() else new


APPDATA = home()
POINTER = APPDATA/"location.json"
# Present after any tool was installed under a root.
MARKERS = ("engine/env", "psd2live-3.15.0/portable", "ffmpeg-9.0.2/ffmpeg.exe",
           "sam2.1-tiny/model.safetensors", "engine/background")


def chosen():
    """The folder picked at install time, or "" for the default."""
    try:
        data = json.loads(POINTER.read_text("utf8"))
        value = str(data.get("root") or "") if isinstance(data, dict) else ""
        return value if value and Path(value).is_absolute() else ""
    except (OSError, ValueError):
        return ""


def root():
    folder = chosen()
    return Path(folder) if folder else APPDATA


ROOT = root()


def installed(base=None):
    base = Path(base or ROOT)
    return any((base/m).exists() for m in MARKERS)


def problem(folder):
    """Why the folder cannot hold the tools, or "" if it can."""
    folder = Path(folder)
    if not folder.is_absolute():
        return "전체 경로를 선택하세요."
    if not str(folder).isascii():
        return "AI 도구가 한글 등 영문 외 문자가 있는 경로를 읽지 못할 수 있어요. 영문 경로를 선택하세요."
    if len(str(folder)) > 100:
        return "경로가 너무 길어요. 100자 이내의 폴더를 선택하세요."
    windows = os.environ.get("SystemRoot")
    if windows and folder.resolve().is_relative_to(Path(windows).resolve()):
        return "Windows 폴더에는 설치할 수 없어요."
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder/f".lms-{uuid.uuid4().hex}"
        probe.write_bytes(b"")
        probe.unlink()
    except OSError:
        return "이 폴더에 파일을 만들 수 없어요. 쓰기 권한을 확인하세요."
    return ""


def save(folder):
    """Keep the choice. "" goes back to the default."""
    APPDATA.mkdir(parents=True, exist_ok=True)
    value = "" if not folder or Path(folder) == APPDATA else str(Path(folder))
    temp = POINTER.with_suffix(".tmp")
    temp.write_text(json.dumps({"root": value}, ensure_ascii=False), "utf8")
    os.replace(temp, POINTER)


def free_space(folder=None):
    """Free GB on the drive that holds folder."""
    import shutil
    folder = Path(folder or ROOT)
    while not folder.exists() and folder.parent != folder:
        folder = folder.parent
    try:
        return shutil.disk_usage(folder).free/2**30
    except OSError:
        return 0
