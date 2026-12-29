# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Build one Cubism runtime model through the installed PSD2Live 3.15 IR API."""
import io
from itertools import product
import json
import os
from pathlib import Path, PurePosixPath
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
from PIL import Image

import layers


def export(root,scene,plate,count,fps):
    """Only the separate motion worker loads the JVM. No native handles in the GUI."""
    import jpype as j
    import rigging
    runtime=rigging.ROOT/"runtime"/"bin"
    jars=sorted((rigging.ROOT/"app").glob("*.jar"))
    if not jars:
        raise RuntimeError("설정에서 PSD2Live를 설치해 주세요.")
    with os.add_dll_directory(str(runtime)):
        j.startJVM(str(runtime/"server/jvm.dll"),"-Djava.awt.headless=true",
                   "--enable-native-access=ALL-UNNAMED","-Xmx1536m",
                   classpath=[str(p) for p in jars],convertStrings=True)
        bundle=_build(j,scene,plate,count,fps)
        with tempfile.TemporaryDirectory(dir=root,ignore_cleanup_errors=True) as tmp:
            dest=Path(tmp)/"Live2D"
            dest.mkdir()
            for item in bundle.getFiles():
                name=PurePosixPath(str(item.getName()))
                output=dest.joinpath(*name.parts)
                if not output.resolve().is_relative_to(dest.resolve()):
                    raise ValueError("잘못된 모델 파일 경로입니다.")
                output.parent.mkdir(parents=True,exist_ok=True)
                output.write_bytes(bytes(item.getBytes()))
            refs=json.loads((dest/"Scene.model3.json").read_text("utf-8-sig"))["FileReferences"]
            if not refs.get("Motions",{}).get("Idle") or not refs.get("Textures"):
                raise ValueError("모델에서 반복 동작 또는 텍스처를 찾을 수 없어요.")
            package=Path(tmp)/"Scene.live2d.zip"
            with ZipFile(package,"w",ZIP_DEFLATED) as archive:
                for path in dest.rglob("*"):
                    if path.is_file():
                        archive.write(path,path.relative_to(dest).as_posix())
            dest.rename(root/"Live2D")
            package.replace(root/"Scene.live2d.zip")


def _build(j,scene,plate,count,fps):
    base="io.github.psd2live."
    def model(name):
        return j.JClass(base+"format.model."+name)
    def vector(name,dtype,values):
        factory=model(name).class_.getField("Companion").get(None)
        return factory.of(j.JArray(dtype)(values))
    def floats(values):
        return vector("Floats",j.JFloat,np.asarray(values,dtype="float32").ravel().tolist())
    def ints(values):
        return vector("Ints",j.JInt,list(values))
    def items(*values):
        result=j.JClass("java.util.ArrayList")()
        for value in values:
            result.add(value)
        return result
    empty=j.JClass("java.util.Collections").emptyMap()
    params,curves=items(),items()
    keys=floats([-1,1])
    duration=count/fps
    moving=sorted({group for group,_,_ in scene.runs if group})
    drivers={group:scene.drivers(group) for group in moving}
    def title(group,part):
        return f"ParamMotion{group}"+("B" if part else "A")
    for group,part in sorted({(g,i) for rows in drivers.values() for g,i,_ in rows}):
        name=title(group,part)
        params.add(model("Parameter")(name,name,-1.,1.,0.,False,False,keys))
        pose=[float(scene.wave(group,frame/count)[part]) for frame in range(count+1)]
        segments=items()
        for frame,value in enumerate(pose[1:],1):
            segments.add(model("CurveSegment$Linear")(frame/fps,value))
        curves.add(model("Curve")(name,0.,pose[0],segments,None,None))
    clip=model("Clip")("MotionScene","Scene","Idle","idle",duration,float(fps),True,
                       None,None,curves,items(),items())
    w,h=scene.size
    def keyforms(group,area):
        """Corner poses of every driver. Cubism blends between them linearly, like the preview."""
        axes,cells=items(),items()
        rows=drivers[group]
        for g,i,_ in rows:
            axes.add(model("KeyAxis")(title(g,i),keys))
        for corner in product((0,1),repeat=len(rows)):
            delta=sum((2*side-1)*field[area] for side,(_,_,field) in zip(corner,rows))
            cells.add(model("KeyCell")(ints(corner),model("MeshOffsets")(floats(delta))))
        return model("KeyGrid")(axes,cells)
    pages,meshes,children,draw=items(),items(),items(),items()
    def add(name,image,grid,offsets):
        # Pad the texture. Grid and picture share their pixels, so UVs only shift.
        tw,th=image.size
        side=max(256,1 << (max(tw,th)+3).bit_length())
        atlas=Image.new("RGBA",(side,side))
        atlas.paste(layers.bleed(image,4),(2,2))
        data=io.BytesIO()
        atlas.save(data,format="PNG",compress_level=3)
        png=vector("Bytes",j.JByte,data.getvalue())
        page=pages.size()
        pages.add(model("TexturePage")(side,side,png))
        rows,cols=grid.shape[:2]
        indices=[]
        for y in range(rows-1):
            for x in range(cols-1):
                p=y*cols+x
                indices.extend((p,p+cols,p+1,p+1,p+cols,p+cols+1))
        uv=(grid-grid[0,0]+2)/side
        geometry=model("MeshGeometry")(floats(grid),floats(uv),ints(indices))
        meshes.add(model("Mesh")(name,name,None,model("ColorBlend").NORMAL,
            model("AlphaBlend").OVER,items(),False,geometry,offsets,empty,500.+page,1.,
            model("Rgb")(1.,1.,1.),model("Rgb")(0.,0.,0.),False,True,True,
            None,page,None,items(),""))
        children.add(model("ChildRef$MeshRef")(name))
        draw.add(model("RenderMesh")(name))
    if plate is not None:
        add("ArtMeshBackground",plate,np.array([[[0,0],[w,0]],[[0,h],[w,h]]]),None)
    for index,(group,image,box) in enumerate(scene.runs,1):
        if group and drivers[group]:
            a,b,c,d=scene.cells(box,2)
            area=np.s_[c:d+1,a:b+1]
            grid=scene.grid[area]
            l,t,r,bottom=(int(v) for v in (*grid[0,0],*grid[-1,-1]))
            add(f"ArtMeshPart{index}",image.crop((l,t,r,bottom)),grid,keyforms(group,area))
        else:
            l,t,r,bottom=box
            add(f"ArtMeshPart{index}",image.crop(box),np.array([[[l,t],[r,t]],[[l,bottom],[r,bottom]]]),None)
    canvas=model("Canvas")(float(w),float(h),w/2,-h/2,None)
    textures=model("Textures")(pages,empty,items(),items(),True,1,2,items())
    render=model("RenderGroup")(None,500,draw,empty,None)
    rig=model("RigIR")(canvas,params,items(),items(),items(),items(),children,None,
        items(),meshes,items(),render,textures,model("Physics")(),items(clip),empty,
        model("Authoring")(),model("AdvancedIR")(),items())
    options=j.JClass(base+"format.compile.ExportOptions")("Scene",empty,empty)
    target=j.JClass(base+"targets.cubism.Moc3Target").INSTANCE
    return target.bundle(rig,options)
