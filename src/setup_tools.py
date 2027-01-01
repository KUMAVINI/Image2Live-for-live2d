# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Hardware preflight and per-user media tools. No system PATH/driver changes."""
import ctypes
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

import background_ai
import engine
import paths
import rigging
import segment

ROOT=engine.BASE.parent
MEDIA=ROOT/"ffmpeg-9.0.2"
FFMPEG=MEDIA/"ffmpeg.exe"
WHEEL="https://files.pythonhosted.org/packages/d9/07/73b19acba7237928a8199c5526d9370b842bf51db457c4cbe835d7d2b9cd/imageio_ffmpeg-0.8.2-py3-none-win_amd64.whl"
WHEEL_SHA="c5d528e1daa9c17c71d7a600c31e1a0983ca739a20dd014159b2b7431b0b1ea7"
EXE_SHA="3256173f3f8bffd7df12227c68adf68025edb1832273a9530688a7bb1ed8edec"
ERROR=engine.BASE/"setup-error.txt"


def gpu_check():
    """Query the NVIDIA driver directly, including systems without nvidia-smi."""
    try:
        cuda=ctypes.WinDLL("nvcuda.dll",winmode=0x800)  # system32
        version=ctypes.c_int()
        if cuda.cuInit(0) or cuda.cuDriverGetVersion(ctypes.byref(version)):
            return False,"CUDA 초기화 실패 · NVIDIA 드라이버를 확인하세요."
        device=ctypes.c_int()
        if cuda.cuDeviceGet(ctypes.byref(device),0):
            return False,"사용 가능한 NVIDIA GPU가 없습니다."
        name=ctypes.create_string_buffer(128)
        cuda.cuDeviceGetName(name,len(name),device)
        major,minor=ctypes.c_int(),ctypes.c_int()
        if (cuda.cuDeviceGetAttribute(ctypes.byref(major),75,device) or cuda.cuDeviceGetAttribute(ctypes.byref(minor),76,device)
                or (major.value,minor.value)<(6,1)):  # The oldest GPU this PyTorch build supports.
            return False,"NF4 추론에 필요한 GPU 연산 기능을 확인할 수 없습니다."
        if version.value<12000:
            return False,"CUDA 12 지원 필요 · NVIDIA 드라이버를 업데이트하세요."
        memory=ctypes.c_size_t()
        cuda.cuDeviceTotalMem_v2(ctypes.byref(memory),device)
        desc=f"{name.value.decode(errors='replace')} {memory.value/2**30:.0f} GB  ·  드라이버 CUDA {version.value//1000}.{version.value%1000//10}"
        if memory.value<7.5*2**30:  # Separating the demo picture used about 8 GB.
            desc+="  ·  제작 중 메모리 부족 가능"
        if version.value<12080:
            desc+="  ·  업데이트 권장"
        return True,desc
    except (OSError,AttributeError):
        return False,"NVIDIA 드라이버를 찾지 못했습니다. 기본 도구만 설치할 수 있어요."


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def executable(path):
    try:
        result=subprocess.run([str(path),"-version"],capture_output=True,timeout=10,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        return result.returncode==0 and result.stdout.startswith(b"ffmpeg version")
    except (OSError,subprocess.TimeoutExpired):
        return False


def ffmpeg_path():
    # Use an explicit absolute PATH entry, never the working directory.
    if FFMPEG.is_file() and sha(FFMPEG)==EXE_SHA and executable(FFMPEG):
        return str(FFMPEG)
    for folder in os.get_exec_path():
        path=Path(folder.strip('"'))/"ffmpeg.exe"
        if path.is_absolute() and path.is_file() and executable(path):
            return str(path)
    return None


def ensure_ffmpeg():
    engine.progress("FFmpeg 확인 중")
    if ffmpeg_path():
        return
    engine.progress("FFmpeg 다운로드 및 무결성 확인")
    MEDIA.mkdir(parents=True,exist_ok=True)
    archive=MEDIA/"imageio-ffmpeg-0.8.2.whl"
    engine.get(WHEEL,archive,WHEEL_SHA)
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=MEDIA,ignore_cleanup_errors=True) as temp:
        candidate=Path(temp)/"ffmpeg.exe"
        with z.open("imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe") as src,candidate.open("wb") as out:
            shutil.copyfileobj(src,out)
        if sha(candidate)!=EXE_SHA or not executable(candidate):
            raise RuntimeError("FFmpeg 실행 또는 파일 검증 실패")
        (MEDIA/"imageio-LICENSE").write_bytes(z.read("imageio_ffmpeg-0.8.2.dist-info/licenses/LICENSE"))
        candidate.replace(FFMPEG)


def used(folder):
    """GB already stored under folder. Links are not followed."""
    total=0
    waiting=[folder]
    while waiting:
        try:
            with os.scandir(waiting.pop()) as rows:
                for entry in rows:
                    if entry.is_dir(follow_symlinks=False):
                        if not entry.is_junction():
                            waiting.append(entry.path)
                    else:
                        total+=entry.stat(follow_symlinks=False).st_size
        except OSError:
            pass  # A stopped install may still be removing its temporary files.
    return total/2**30


def storage():
    """GB of the tools, the results without their previews, the previews and the part motions."""
    parts=used(ROOT/"part-motions")
    previews=sum(used(folder/"previews") for folder in works())
    results=used(ROOT/"results")
    return max(0,used(ROOT)-results-parts),max(0,results-previews),previews,parts


def works():
    try:
        return [d for d in (ROOT/"results").iterdir() if d.is_dir() and not d.is_symlink() and not d.is_junction()]
    except OSError:
        return []


def clean_previews(keep=None):
    """Delete the previews of every work but the open one. They are drawn again when a motion is watched."""
    for folder in works():
        previews=folder/"previews"
        if folder!=keep and previews.is_dir() and not previews.is_symlink() and not previews.is_junction():
            shutil.rmtree(previews,ignore_errors=True)


def shortage(mode):
    """Why the drive cannot hold what is still missing, or "" if it can."""
    need=0
    if mode in ("full","repair","ai"):
        if not engine.runtime_ready():
            need+=max(1,10-used(engine.BASE/"env"))
        if not engine.weights_ready():
            need+=max(1,6-sum(used(engine.BASE/key) for key in engine.MODELS))
    if mode in ("full","repair","basic") and not rigging.ready():
        need+=1
    free=paths.free_space(engine.BASE)
    if not 0<free<need:  # 0 means that the drive did not answer.
        return ""
    return f"저장 공간이 부족합니다. 약 {need:.0f} GB가 필요하지만 {free:.1f} GB만 남았습니다. 공간을 비우거나 설치 위치를 바꾸세요."


def setup(mode):
    engine.BASE.mkdir(exist_ok=True,parents=True)
    ERROR.unlink(missing_ok=True)
    try:
        if mode not in ("full","repair","basic","ffmpeg","ai"):
            raise ValueError(mode)
        engine.progress("설치 상태 확인")
        if mode in ("full","repair","ai"):
            engine.progress("NVIDIA GPU와 드라이버 확인")
            ok,info=gpu_check()
            if not ok:
                raise RuntimeError(info)
        reason=shortage(mode)
        if reason:
            raise RuntimeError(reason)
        if mode not in ("ffmpeg","ai") and (not rigging.ready() or mode=="repair"):
            engine.progress("PSD2Live 설치 및 파일 확인")
            rigging.install()
        if mode!="ai":
            ensure_ffmpeg()
        if mode in ("full","repair","ai"):
            engine.install(repair=mode=="repair")
            have=[key for key in background_ai.FILES if background_ai.ready(key)]
            if not have or mode=="repair":
                engine.progress("배경 제거 모델 준비")
                for key in have or ["anime"]:
                    background_ai.install(key)
            if not segment.ready() or mode=="repair":
                engine.progress("SAM 2.1 Tiny 설치")
                segment.install()
        engine.progress("설치 완료")
    except Exception as exc:
        stage=(engine.BASE/"status.txt").read_text("utf8") if (engine.BASE/"status.txt").exists() else "설치 준비"
        reason=str(exc) if isinstance(exc,(RuntimeError,OSError,ValueError)) else "네트워크, 디스크 공간 및 설치 로그를 확인하세요."
        ERROR.write_text(stage+"\n"+reason[:220],"utf8")
        raise


if __name__=="__main__":
    with engine.alone():
        setup(sys.argv[1])
