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


def convert(psd,out):
    cmd=[JAVA,"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
         "-cp",str(ROOT/"app/*"),"io.github.psd2live.MainKt","--lang","en",
         "--input",psd,"--output",out,"--atlas","2048"]
    engine.run(*cmd,cwd=ROOT)
    validate(out,psd.stem)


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
        install()
    if len(sys.argv)>1:
        convert(Path(sys.argv[1]),Path.cwd()/"Cubism")
