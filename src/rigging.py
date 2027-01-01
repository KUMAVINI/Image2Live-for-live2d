# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""PSD2Live portable command-line export, separate from AI inference."""
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

import engine

VERSION="3.15.0"
BASE=engine.BASE.parent/("psd2live-"+VERSION)
ROOT=BASE/"portable"
# Long side of preview frames. A face in a full-body picture is unreadable at half of it.
PREVIEW=1024
EDITOR=ROOT/"PSD2Live.exe"
JAVA=ROOT/"runtime/bin/java.exe"
URL=f"https://github.com/tsunehimatoi/psd2live/releases/download/v{VERSION}/PSD2Live-{VERSION}-windows-x64-portable.zip"
SHA="77d6f5b783078d03ab6e11e4581ed6a4d3b2ae324391030135ceae82564c6a1a"


def ready():
    return JAVA.is_file() and EDITOR.is_file() and any((ROOT/"app").glob(f"psd2live-{VERSION}-*.jar"))


BUSY="PSD2Live가 실행 중이라 파일을 바꿀 수 없어요. PSD2Live와 다른 Image2Live 창을 닫고 다시 시도하세요."


def install():
    import time
    BASE.mkdir(parents=True,exist_ok=True)
    archive=BASE/"normal.zip"
    engine.get(URL,archive,SHA)
    # Windows does not replace a running program. Previews that were just stopped need a moment to end.
    for trial in range(40):
        try:
            for path in (JAVA,EDITOR):
                if path.is_file():
                    path.open("r+b").close()
            break
        except PermissionError:
            time.sleep(.25)
    try:
        with zipfile.ZipFile(archive) as z:
            z.extractall(ROOT)
    except PermissionError as exc:
        raise RuntimeError(BUSY) from exc
    if not ready():
        raise RuntimeError("PSD2Live installation incomplete")


def source_for(folder):
    fixed=folder/"rig-source"/"character.psd"
    return fixed if fixed.is_file() else folder/"character.psd"


RIG_MARK="rig-v1.json"


def rig_key(folder):
    import hashlib
    from seams import strength
    from split_cache import digest
    modules=("rigging","layers","mouth","limbs","motion","rig_project","seams","people","pixels","tidy")
    spec=[VERSION,SHA,strength(folder),digest(folder/"character.psd"),
          *[digest(Path(__file__).with_name(name+".py")) for name in modules]]
    return hashlib.sha256(json.dumps(spec).encode()).hexdigest()


def rig_files(folder):
    # Do not carry backgrounds, source images or user edits into another work.
    yield folder/"body.psd2live"
    source=folder/"rig-source/character.psd"
    if source.is_file():
        yield source
    for path in (folder/"Cubism").rglob("*"):
        if path.is_file():
            yield path


def remember_rig(folder):
    from split_cache import digest
    try:
        files={str(p.relative_to(folder)):digest(p) for p in rig_files(folder)}
        (folder/RIG_MARK).write_text(json.dumps(dict(key=rig_key(folder),files=files)),"ascii")
    except OSError:
        pass


def reuse_rig(folder):
    """Restore a verified copy, publishing the Cubism folder last."""
    import shutil,tempfile
    from concurrent.futures import ThreadPoolExecutor
    from split_cache import digest
    try:
        key=rig_key(folder)
        markers=list(folder.parent.glob("*/"+RIG_MARK))
    except OSError:
        return False
    for marker in reversed(markers):
        try:
            old=marker.parent
            if old==folder or old.resolve().parent!=folder.parent.resolve():
                continue
            record=json.loads(marker.read_text("ascii"))
            if not isinstance(record,dict) or record.get("key")!=key:
                continue
            with tempfile.TemporaryDirectory(dir=folder,ignore_cleanup_errors=True) as tmp:
                stage=Path(tmp)
                base=old.resolve()
                def copy(src):
                    rel=src.relative_to(old)
                    if str(rel) not in record["files"] or not src.resolve().is_relative_to(base):
                        raise ValueError(rel)
                    dst=stage/rel
                    dst.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(src,dst)
                    return str(rel),digest(dst)
                with ThreadPoolExecutor(8) as pool:
                    files=dict(pool.map(copy,rig_files(old)))
                if files!=record["files"]:
                    continue
                validate(stage/"Cubism","character")
                (stage/RIG_MARK).write_text(json.dumps(record),"ascii")
                names=[n for n in ("rig-source","body.psd2live",RIG_MARK,"Cubism") if (stage/n).exists()]
                if any((folder/n).exists() for n in (*names,"rig-source")):
                    return False
                moved=[]
                try:
                    for name in names:
                        (stage/name).rename(folder/name)
                        moved.append(name)
                except OSError:
                    for name in reversed(moved):
                        (folder/name).rename(stage/name)
                    raise
                return True
        except (OSError,LookupError,ValueError,TypeError,RuntimeError,AttributeError):
            continue
    return False


def convert(psd,out):
    cmd=[JAVA,"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
         "-cp",str(ROOT/"app/*"),"io.github.psd2live.MainKt","--lang","en",
         "--input",psd,"--output",out,"--atlas","2048"]
    from seams import strength
    factor=str(strength(out.parent)/100)
    cmd.extend(["--head-strength",factor,"--body-strength",factor])
    import tempfile
    def execute(source,target):
        args=cmd.copy()
        args[args.index("--input")+1]=source
        args[args.index("--output")+1]=target
        tail=[]
        with subprocess.Popen(args,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              text=True,encoding="utf8",errors="replace",
                              creationflags=subprocess.CREATE_NO_WINDOW) as proc:
            for line in proc.stdout:
                print(line,end="",flush=True)
                tail.append(line)
                tail=tail[-180:]
        if not proc.returncode:
            validate(target,source.stem)
            return
        detail="".join(tail)
        if "FittedEyeMotion" in detail and "empty range" in detail:
            raise ArithmeticError("FittedEyeMotion: empty range")
        raise RuntimeError(f"PSD2Live failed with exit status {proc.returncode}")

    import layers
    import limbs
    import shutil
    from concurrent.futures import ThreadPoolExecutor
    # Do not expose a partial model to Recent Results.
    with tempfile.TemporaryDirectory(dir=out.parent,ignore_cleanup_errors=True) as tmp, ThreadPoolExecutor(1) as pool:
        target=Path(tmp)/"Cubism"
        size,parts=layers.read(psd)
        mapped=layers.rig_parts(parts)
        prepared=[p.name for p in mapped]!=[p.name for p in parts]
        if prepared:
            src=Path(tmp)/"rig-source"
            src.mkdir()
            layers.save(src/psd.name,size,mapped)
        hood=layers.occluded(mapped)
        if hood:
            cmd.append("--no-see-through")
        # The version with more motions takes longer, so it is made at the same time.
        work=Path(tmp)/"more"
        work.mkdir()
        shutil.copyfile(src/psd.name if prepared else psd,work/"character.psd")
        more=pool.submit(limbs.upgrade,work/"character.psd",work/"Cubism",strength(out.parent),hood)
        try:
            execute(src/psd.name if prepared else psd,target)
        except (ArithmeticError,RuntimeError) as exc:
            more=None  # Made from the layers that failed.
            target=Path(tmp)/"retry"
            if prepared:
                print("Retrying original layer names",flush=True)
                execute(psd,target)
                prepared=False
            elif isinstance(exc,ArithmeticError):
                fixed=layers.split_eye_pairs(parts)
                if len(fixed)==len(parts):
                    raise
                src=Path(tmp)/"rig-source"
                src.mkdir()
                layers.save(src/psd.name,size,fixed)
                execute(src/psd.name,target)
                prepared=True
            else:
                raise
        if prepared:
            src.rename(out.parent/"rig-source")
        target.rename(out)
        print(" 90% Adding motions",flush=True)
        try:
            limbs.extend(out.parent,source_for(out.parent),out,strength(out.parent),hood,more and (work/"Cubism",more.result()))
        except Exception as exc:
            print("Kept the model without more motions:",exc,flush=True)
    import motion
    motion.drop_blink(out)
    if (out.parent/"body.psd2live").is_file() and psd==out.parent/"character.psd":
        remember_rig(out.parent)


def validate(out,stem):
    refs=json.loads((out/(stem+".model3.json")).read_text("utf8"))["FileReferences"]
    files=[stem+".cmo3",refs["Moc"],refs["Physics"],*refs["Textures"]]
    files.extend(e["File"] for e in refs.get("Expressions",[]))
    files.extend(m["File"] for group in refs.get("Motions",{}).values() for m in group)
    base=out.resolve()
    for name in files:
        p=(out/name).resolve()
        if not p.is_relative_to(base) or not p.is_file() or not p.stat().st_size:
            raise ValueError("Incomplete Cubism export: "+name)
    with (out/refs["Moc"]).open("rb") as f:
        if f.read(4)!=b"MOC3":
            raise ValueError("Invalid MOC3 header")


def start(folder,psd=None):
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/"rigging.log").open("wb") as log:
        return subprocess.Popen([sys.executable,"-X","utf8",__file__,*([str(psd)] if psd else [])],
                                cwd=folder,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)


if __name__=="__main__":
    if not ready():
        with engine.alone():
            if not ready():
                install()
    if len(sys.argv)>1:
        convert(Path(sys.argv[1]),Path.cwd()/"Cubism")
