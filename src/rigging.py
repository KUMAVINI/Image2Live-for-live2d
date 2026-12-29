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


def install():
    BASE.mkdir(parents=True,exist_ok=True)
    archive=BASE/"normal.zip"
    engine.get(URL,archive,SHA)
    with zipfile.ZipFile(archive) as z:
        z.extractall(ROOT)
    if not ready():
        raise RuntimeError("PSD2Live installation incomplete")


def source_for(folder):
    fixed=folder/"rig-source"/"character.psd"
    return fixed if fixed.is_file() else folder/"character.psd"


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
        hood=any(p.name=="headwear hood" for p in mapped)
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


def validate(out,stem):
    refs=json.loads((out/(stem+".model3.json")).read_text("utf8"))["FileReferences"]
    files=[stem+".cmo3",refs["Moc"],refs["Physics"],*refs["Textures"]]
    files.extend(e["File"] for e in refs.get("Expressions",[]))
    files.extend(m["File"] for group in refs.get("Motions",{}).values() for m in group)
    for name in files:
        p=(out/name).resolve()
        if not p.is_relative_to(out.resolve()) or not p.is_file() or not p.stat().st_size:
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
