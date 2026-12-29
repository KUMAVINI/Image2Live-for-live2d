# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Run PSD2Live animation and export jobs off the UI thread."""
from pathlib import Path
import json
import struct
import subprocess
import sys
import tempfile
import wave
import limbs
import rigging


def float_wav(path,dest=None):
    """Length in seconds of a WAV with float samples, as audio editors save them.

    PSD2Live and the wave module read only integers. With dest it is written there as 16-bit."""
    with open(path,"rb") as f:
        known=f.read(12)[8:]==b"WAVE"
        form=b""
        while known and len(head:=f.read(8))==8 and head[:4]!=b"data":
            size=int.from_bytes(head[4:],"little")
            chunk=f.read(size+size%2)
            form=chunk if head[:4]==b"fmt " else form
        kind,channels,rate,_,_,bits=struct.unpack_from("<HHIIHH",form.ljust(16,b"\0"))
        if kind==0xfffe:  # The real format follows.
            kind=int.from_bytes(form[24:26],"little")
        if kind!=3 or bits not in (32,64) or not channels or not rate:
            raise ValueError("WAV 파일이 손상됐거나 지원하지 않는 형식이에요. 16비트 PCM WAV로 저장한 뒤 다시 선택하세요.")
        frame=channels*bits//8
        count=min(int.from_bytes(head[4:],"little"),Path(path).stat().st_size-f.tell())//frame
        if dest:
            import numpy as np
            sound=np.nan_to_num(np.frombuffer(f.read(count*frame),f"<f{bits//8}")).clip(-1,1)
            with wave.open(str(dest),"wb") as out:
                out.setparams((channels,2,rate,0,"NONE",None))
                out.writeframes((sound*32767).astype("<i2").tobytes())
    return count/rate


def run(source,folder):
    spec=json.loads((folder/"sequence.json").read_text("utf8"))
    convert(source,folder,spec)
    if spec.get("mode")=="export":
        import motion
        # Models made earlier still have this motion, and so do their exports.
        if "blink" not in motion.catalog(folder.parent):
            motion.drop_blink(spec["output"])


def convert(source,folder,spec):
    project=folder/"motion.psd2live"
    cmd=[str(rigging.JAVA),"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
         "-cp",str(rigging.ROOT/"app/*"),"io.github.psd2live.MainKt"]
    def execute(title,*args,capture=False):
        (folder/"stage.txt").write_text(title,"utf8")
        result=subprocess.run(cmd+list(map(str,args))+["--lang","en"],cwd=rigging.ROOT,check=True,
                              stdout=subprocess.PIPE if capture else None,
                              creationflags=subprocess.CREATE_NO_WINDOW)
        if capture:
            return json.loads(result.stdout.decode("utf-8-sig"))
    mode=spec.get("mode","wav")
    if source.suffix.lower()==".psd":
        import rig_project
        if mode=="export":
            wanted=rig_project.changes(folder.parent,source)
            if wanted:
                (folder/"stage.txt").write_text("파일 변환","utf8")
                rig_project.export(source,wanted,spec["target"],spec["output"],"character",spec["settings"])
                return
        else:
            (folder/"stage.txt").write_text("움직임 설정 적용","utf8")
            source=rig_project.adjusted(folder.parent,source)
    if mode=="inspect":
        data=execute("모델 파라미터 확인","animation","list",source,capture=True)
        (folder/"model.json").write_text(json.dumps(data),"utf8")
        return
    if mode=="export":
        options=[arg for k,v in spec["settings"].items() for arg in ("--set",k+"="+str(v))]
        execute("파일 변환","export",source,"--target",spec["target"],"--output",spec["output"],"--name","character",*options)
        return
    if mode=="template":
        execute("템플릿 저장","animation","save-template",source,spec["clip"],folder/"template.json")
        return
    if mode=="record":
        execute("키프레임 기록","animation","record",source,folder/"take.json",project)
    elif mode=="apply":
        execute("템플릿 적용","animation","apply-template",source,spec["template"],project)
    elif mode=="physics":
        execute("물리 효과 기록","animation","bake-physics",source,spec["clip"],project,spec["fps"],spec["tail"])
    elif mode=="preview":
        project=source
    elif mode=="wav":
        sound=spec["wav"]
        if spec.get("float"):
            sound=folder/"voice.wav"
            float_wav(spec["wav"],sound)
        execute("WAV 입 모양 분석","animation","bake-lip",source,sound,project,spec["fps"],spec["gain"],"ParamMouthOpenY")
        execute("모델과 모션 파일 생성","export",project,"--target","moc3","--output",folder/"Cubism")
    else:
        raise ValueError(mode)
    info=execute("모션 확인","animation","list",project,capture=True)
    if mode=="preview":
        clip=spec["clip"]
    elif mode=="wav":
        clip=next(c["id"] for c in info["clips"] if c["name"]=="Audio Lip Sync")
    else:
        existing=set(spec.get("existing",[]))
        new=[c for c in info["clips"] if c["id"] not in existing]
        clip=next((c["id"] for c in new if c["name"]==spec.get("name")),new[0]["id"] if new else None)
        if not clip:
            raise ValueError("No new clip")
    name=next(c["name"] for c in info["clips"] if c["id"]==clip)
    (folder/"selected.json").write_text(json.dumps(dict(clip=clip,name=name,project=str(project),baked=mode=="physics" or spec.get("baked",False))),"utf8")
    unfinished=folder/"unfinished"  # The motion library leaves it out while this is there.
    unfinished.touch()
    physics=["--set","physics=false"] if mode=="physics" or spec.get("baked") else []
    execute("미리보기 렌더링","export",project,"--target","png-sequence","--output",folder/"frames",
            "--set","clip="+clip,"--set","fps="+str(spec["fps"]),"--set",f"size={rigging.PREVIEW}",*physics)
    import seams
    config=seams.repair_settings(folder.parent)
    if config:
        (folder/"stage.txt").write_text("파츠 틈새 보정","utf8")
        seams.joints.repair_frames(folder/"frames",folder.parent,config,"*.png")
    unfinished.unlink()


def create(app,spec,source=None,callback=None,destination=None):
    import panels as mb  # Worker processes import this module without the GUI.
    if app.job:
        return
    source=source or limbs.project_for(app.completed)
    folder=Path(tempfile.mkdtemp(prefix="motion-",dir=app.completed))
    if destination:
        spec["output"]=str(Path(tempfile.mkdtemp(prefix=spec["target"]+"-",dir=destination)).resolve())
    if "keys" in spec:
        (folder/"keys.json").write_text(json.dumps(spec["keys"],ensure_ascii=False,indent=2),"utf8")
    if "take" in spec:
        (folder/"take.json").write_text(json.dumps(spec["take"],ensure_ascii=False,indent=2),"utf8")
    (folder/"sequence.json").write_text(json.dumps({k:v for k,v in spec.items() if k not in ("take","keys")},ensure_ascii=False,indent=2),"utf8")
    expected=spec.get("frame_count")
    version=app.version
    if not callback:
        app.edit_view()
    with (folder/"animation.log").open("wb") as log:
        app.job=subprocess.Popen([sys.executable,"-X","utf8",__file__,source,folder],
                                 cwd=folder,creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log)
    app.update_tools()
    title={"inspect":"모델 분석","export":"내보내기","template":"템플릿 저장"}.get(spec.get("mode"),"모션 제작")
    app.activity.show(title,"PSD2Live 시작 중")
    def poll():
        rc=app.job.poll()
        if rc is None:
            try:
                stage=(folder/"stage.txt").read_text("utf8")
                count=sum(1 for _ in (folder/"frames").glob("*.png"))
                pct=min(99,int(100*count/expected)) if count and expected else None
                app.activity.show(title,stage+(f" · {count}프레임" if count else ""),pct)
            except OSError:
                pass
            app.after(400,poll)
            return
        from activity import cancelled
        if cancelled(app):
            return
        app.job=None
        app.update_tools()
        frames=sorted((folder/"frames").glob("*.png"))
        if not rc and callback:
            if app.version==version:
                try:
                    callback(Path(spec["output"]) if destination else folder)
                except OSError as err:
                    mb.showerror(title,str(err),parent=app)
            return
        if rc or not frames:
            path=folder/"animation.log"
            lines=path.read_text("utf8",errors="replace").splitlines()
            why=next((s for s in lines if "failed" in s.lower()),"결과 파일을 만들지 못했습니다.")
            mb.showerror(title+" 실패",why[:220]+"\n"+str(path),parent=app)
            return
        if app.version==version:
            selected=json.loads((folder/"selected.json").read_text("utf8"))
            app.custom_name=selected["name"]
            app.custom_folder=folder
            app.use_clip("custom",frames,spec["fps"])
            app.note("모션 저장 완료   ·   "+str(folder))
    app.after(400,poll)


def direct(self):
    if self.job or not self.completed or self.rig_version!=self.version:
        return
    if not self.rigger(self.direct):
        return
    import panels as mb
    path=mb.open_file(self,"PSD2Live 립싱크 · WAV 선택",self.folder,[("WAV","*.wav")])
    if not path:
        return
    spec=dict(wav=path,fps=24)
    try:
        try:
            with wave.open(path,"rb") as wav:
                sec=wav.getnframes()/wav.getframerate()
        except (wave.Error,EOFError,ZeroDivisionError):
            sec=float_wav(path)
            spec["float"]=True
        if not .2<=sec<=60:
            raise ValueError("0.2~60초 길이의 WAV를 선택하세요.")
    except (ValueError,OSError) as exc:
        mb.showerror("WAV 파일 확인",str(exc),parent=self)
        return
    from workspace import prompt
    gain=prompt(self,"PSD2Live 립싱크","입 벌림 강도 (0.1~3) · 소리는 GIF에 포함되지 않아요.",1.0,(.1,3))
    if gain is not None:
        create(self,dict(spec,gain=gain,frame_count=round(sec*24)))


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))
