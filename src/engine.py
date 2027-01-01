# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Per-user Windows installation for the pinned See-through NF4 pipeline."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile

import paths
BASE = paths.ROOT/"engine"
REV = "e4cb250dc69defe6f982168dab684aa461552b5b"
SOURCE = BASE/("see-through-live2d-"+REV)
PY = BASE/"env/Scripts/python.exe"
UV = BASE/"tools/bin/uv.exe"
MODELS = {
    "layerdiff": ("24yearsold/seethroughv0.0.2_layerdiff3d_nf4","96f9311ff449dc86cfaba101ce4dfb4fd4958b80"),
    "depth": ("24yearsold/seethroughv0.0.1_marigold_nf4","e53b344b5aa5beec7c141bd5601decaaff0898c9")
}
SCRIPT = "inference/scripts/inference_psd_quantized.py"
MARK = BASE/"verified-v1.json"


def run(*args,**kw):
    # The app has no console. Without the flag every tool would open a black window.
    subprocess.run([str(a) for a in args],check=True,creationflags=subprocess.CREATE_NO_WINDOW,**kw)


def progress(msg):
    print(msg,flush=True)
    (BASE/"status.txt").write_text(msg,"utf8")


@contextmanager
def alone():
    """One installer at a time. The installer of a closed window goes on, so the next one waits
    for it and then finds everything in place. Windows frees the lock when a process ends."""
    import msvcrt
    BASE.mkdir(parents=True,exist_ok=True)
    with (BASE/"install.lock").open("ab") as lock:
        while True:
            try:
                lock.seek(0)
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
                break
            except PermissionError:
                time.sleep(.5)
            except OSError:  # Some network drives have no locks. Installing works there all the same.
                break
        yield  # Closing the file frees it.


def get(url,dest,digest=None,size=None):
    """Download a file and check it. One with a checksum goes on where an earlier download stopped."""
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix(dest.suffix+".part")
    def there():
        return tmp.stat().st_size if tmp.is_file() else 0
    failures=0
    while True:
        before=there() if digest else 0
        try:
            if not dest.exists() or failures or (size and dest.stat().st_size!=size):
                path=tmp
                if not (size and before==size):
                    # curl's own retry would throw away what has arrived.
                    way=("-C","-") if digest else ("--retry","3")
                    run(Path(os.environ["SystemRoot"])/"System32/curl.exe","-q","-fsSL","--proto","=https",*way,"--connect-timeout","25",
                        "--speed-time","90","--speed-limit","512",url,"-o",tmp,"-w","%{http_code}",stdout=subprocess.PIPE)
            else:
                path=dest
            if size and path.stat().st_size!=size:
                raise ValueError(f"Incomplete file: {path.name}")
            if digest:
                with path.open("rb") as f:
                    if hashlib.file_digest(f,"sha256").hexdigest()!=digest:
                        raise ValueError(f"Checksum mismatch: {path.name}")
            if path==tmp:
                tmp.replace(dest)
            return
        except (OSError,ValueError,subprocess.CalledProcessError) as exc:
            failures+=1
            if isinstance(exc,subprocess.CalledProcessError):
                if exc.returncode==33 or (exc.output or b"").strip()==b"416":
                    tmp.unlink(missing_ok=True)  # The server cannot go on from here.
                elif before<there() and digest:
                    failures=1  # A bad connection that still brings something.
            elif isinstance(exc,ValueError):
                tmp.unlink(missing_ok=True)
            if failures==3:
                raise
            time.sleep(2*failures)


def models():
    manifest={}
    for key,(repo,rev) in MODELS.items():
        meta=BASE/(key+".json")
        get(f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true",meta)
        try:
            files=json.loads(meta.read_bytes())["siblings"]
        except (ValueError,KeyError,TypeError):
            meta.unlink(missing_ok=True)
            get(f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true",meta)
            files=json.loads(meta.read_bytes())["siblings"]
        for i,item in enumerate(files,1):
            name=item["rfilename"]
            if name.startswith("."):
                continue
            dst=BASE/key/name
            if not dst.resolve().is_relative_to((BASE/key).resolve()):
                raise ValueError(name)
            progress(f"{key} NF4   {i}/{len(files)}   {name}")
            get(f"https://huggingface.co/{repo}/resolve/{rev}/{name}",dst,
                item.get("lfs",{}).get("sha256"),item["size"])
            manifest[key+"/"+name]=item["size"]
    (BASE/"weights.json").write_text(json.dumps(manifest),"utf8")


def weights_ready():
    try:
        data=json.loads((BASE/"weights.json").read_text("utf8"))
        return all(k+"/unet/diffusion_pytorch_model.safetensors" in data for k in MODELS) and all(
            (BASE/name).stat().st_size==size for name,size in data.items())
    except (OSError,ValueError,TypeError,AttributeError):
        return False

DEPS = "pycocotools==2.0.11 numpy==2.2.6 pillow==12.1.1 opencv-python==4.13.0.92 pillow-jxl-plugin==1.3.7 scipy==1.15.3 scikit-learn==1.7.2 scikit-image==0.25.2 einops==0.8.2 transformers==5.0.0 diffusers==0.37.0 huggingface-hub==1.7.2 tokenizers==0.22.2 accelerate==1.13.0 safetensors==0.7.0 kornia==0.8.2 omegaconf==2.3.0 natsort==8.4.0 termcolor==3.3.0 pyyaml==6.0.3 psd-tools[composite]==1.14.2 tqdm==4.67.3 bitsandbytes==0.49.2 matplotlib==3.9.4"


def scheduler():
    # This extra scheduler config is resolved by the upstream pipeline at startup.
    run(PY,"-c","from huggingface_hub import hf_hub_download; from pathlib import Path; import sys; "
        "p=hf_hub_download('frankjoshua/juggernautXL_version6Rundiffusion','scheduler/scheduler_config.json'); "
        "Path(sys.argv[1]).write_text(p,encoding='utf8')", BASE/"scheduler-path.txt")


def scheduler_ready():
    try:
        return Path((BASE/"scheduler-path.txt").read_text("utf8")).is_file()
    except (OSError,ValueError):
        return False


def has(*names):
    """Whether these packages are in the AI environment. An interrupted install leaves only Python."""
    packages=PY.parents[1]/"Lib/site-packages"
    return PY.is_file() and all((packages/name/"__init__.py").is_file() for name in names)


def runtime_ready():
    packages=BASE/"env/Lib/site-packages"
    return (MARK.is_file() and PY.is_file() and MARK.read_bytes()==REV.encode()
            and all((packages/name/"__init__.py").is_file() for name in
                    ("torch","transformers","bitsandbytes","diffusers","psd_tools","pycocotools")))


def ready():
    return runtime_ready() and (SOURCE/SCRIPT).is_file() and weights_ready() and scheduler_ready()


def config():
    return dict(root=str(SOURCE),python=str(PY),nf4=True,managed=True)


def environment(root):
    env=os.environ.copy()
    env["PYTHONPATH"]=os.pathsep.join(str(p) for p in (root,root/"common",root/"inference"))
    env["PYTHONUTF8"]="0"
    env["PYTHONIOENCODING"]="utf-8"
    env["PYTHONUNBUFFERED"]="1"
    env["PYTHONNOUSERSITE"]="1"
    env["HF_HUB_DISABLE_TELEMETRY"]="1"
    return env


def runtime_dlls():
    """PyTorch needs the Visual C++ runtime. Where Windows has none, lend its private Python Qt's copy."""
    system=Path(os.environ["SystemRoot"])/"System32"
    source=Path(sys.prefix)/"Lib/site-packages/PySide6"
    try:
        lines=(BASE/"env/pyvenv.cfg").read_text("utf8").splitlines()
        home=Path(next(s.split("=",1)[1].strip() for s in lines if s.split("=")[0].strip()=="home"))
        for name in ("msvcp140.dll","msvcp140_1.dll","concrt140.dll","vcruntime140.dll","vcruntime140_1.dll"):
            if not (system/name).is_file() and not (home/name).exists() and (source/name).is_file():
                shutil.copyfile(source/name,home/name)
    except (OSError,StopIteration):
        pass  # The check below reports what is still missing.


def verify_gpu():
    progress("PyTorch CUDA 연산 확인")
    runtime_dlls()
    try:
        run(PY,"-c","import torch,bitsandbytes")
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("PyTorch를 불러올 수 없습니다. Microsoft Visual C++ 재배포 가능 패키지(x64)를 설치한 뒤 설치 복구를 실행하세요.") from exc
    try:
        run(PY,"-c","import torch,bitsandbytes; assert torch.cuda.is_available(); "
            "assert torch.ones(1,device='cuda').item()==1; print(torch.cuda.get_device_name())")
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("PyTorch가 GPU를 사용할 수 없습니다. NVIDIA 드라이버를 업데이트하고 설치 복구를 실행하세요.") from exc


def verify():
    progress("CUDA · See-through 설치 확인 중")
    env=environment(SOURCE)
    env["HF_HUB_OFFLINE"]="1"
    run(PY,SOURCE/SCRIPT,"--help",cwd=SOURCE,env=env)
    if not weights_ready():
        raise RuntimeError("Incomplete model files")
    MARK.write_text(REV,"utf8")
    progress("AI 준비 완료")


def install(repair=False):
    BASE.mkdir(parents=True,exist_ok=True)
    if ready() and not repair:
        verify_gpu()
        return
    need_packages=repair or not runtime_ready()
    MARK.unlink(missing_ok=True)
    if paths.chosen():
        os.environ["UV_CACHE_DIR"]=str(BASE/"cache"/"uv")
        os.environ["PIP_CACHE_DIR"]=str(BASE/"cache"/"pip")
    os.environ["UV_HTTP_RETRIES"]="3"
    os.environ["UV_NO_CONFIG"]="1"
    if repair or not (SOURCE/SCRIPT).is_file():
        progress("1/5   See-through · Apache 2.0")
        archive=BASE/"source.zip"
        get(f"https://codeload.github.com/qingkong151/see-through-live2d/zip/{REV}",archive,
            "7e55ed21705ad76e6712c35a8c46f7362e262360cf41e684d392be3808a95163")
        with zipfile.ZipFile(archive) as z:
            z.extractall(BASE)
    if need_packages:
        progress("2/5   독립 Python 3.12 설치")
        if not UV.is_file() or repair:
            run(sys.executable,"-I","-m","pip","install","--upgrade","--target",BASE/"tools","uv==0.14.0")
        if not PY.is_file() or repair:
            os.environ["UV_PYTHON_INSTALL_DIR"]=str(BASE.parent/"python")
            os.environ["UV_PYTHON_BIN_DIR"]=str(BASE.parent/"bin")
            run(UV,"venv","--allow-existing","--managed-python","--python","3.12",BASE/"env")
        progress("3/5   PyTorch CUDA 12.8 설치")
        # uv skips installed packages after an interrupted download. Repair
        # rebuilds packages from its local cache without clearing user data.
        flags=["--reinstall"] if repair else []
        run(UV,"pip","install","--python",PY,*flags,"torch==2.8.0+cu128","torchvision==0.23.0+cu128",
            "--index-url","https://download.pytorch.org/whl/cu128")
        progress("4/5   추론 라이브러리 설치")
        packages=DEPS.split()
        refresh=[arg for dep in packages for arg in ("--reinstall-package",dep.split("==")[0].split("[")[0])] if repair else []
        run(UV,"pip","install","--python",PY,*refresh,*packages,
            "--constraint",Path(__file__).with_name("cuda-constraints.txt"))
    verify_gpu()
    progress("5/5   모델 준비")
    if repair or not weights_ready():
        models()
    if not scheduler_ready():
        scheduler()
    verify()


if __name__=="__main__":
    from setup_tools import setup
    setup("full")
