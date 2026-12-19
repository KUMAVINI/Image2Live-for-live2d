# SPDX-License-Identifier: GPL-3.0-only
"""Render WAV lip sync through the PSD2Live CLI."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import wave
from tkinter import filedialog as fd, messagebox as mb
import rigging

def run(source,folder):
    spec=json.loads((folder/"sequence.json").read_text("utf8"))
    project=folder/"motion.psd2live"
    cmd=[str(rigging.JAVA),"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
         "-cp",str(rigging.ROOT/"app/*"),"io.github.psd2live.MainKt"]
    def execute(title,*args):
        (folder/"stage.txt").write_text(title,"utf8")
        subprocess.run(cmd+list(map(str,args))+["--lang","en"],cwd=rigging.ROOT,check=True)
    clip="Audio Lip Sync"
    execute("WAV 입 모양 분석","animation","bake-lip",source,spec["wav"],project,spec["fps"],spec["gain"],"ParamMouthOpenY")
    execute("모델과 모션 파일 생성","export",project,"--target","moc3","--output",folder/"Cubism")
    execute("미리보기 렌더링","export",project,"--target","png-sequence","--output",folder/"frames",
            "--set","clip="+clip,"--set","fps="+str(spec["fps"]),"--set","size=512")


def create(app,spec):
    folder=Path(tempfile.mkdtemp(prefix="motion-",dir=app.completed))
    (folder/"sequence.json").write_text(json.dumps(spec,ensure_ascii=False,indent=2),"utf8")
    expected=spec["frame_count"]
    version=app.version
    app.edit_view()
    with (folder/"animation.log").open("wb") as log:
        app.job=subprocess.Popen([sys.executable,"-X","utf8",__file__,app.completed/"character.psd",folder],
                                 cwd=folder,creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log)
    app.update_tools()
    app.activity.show("애니메이션 제작","PSD2Live 시작 중")
    def poll():
        rc=app.job.poll()
        if rc is None:
            try:
                stage=(folder/"stage.txt").read_text("utf8")
                count=sum(1 for _ in (folder/"frames").glob("*.png"))
                pct=min(99,int(100*count/expected)) if count and expected else None
                app.activity.show("애니메이션 제작",stage+(f" · {count}프레임" if count else ""),pct)
            except OSError:
                pass
            app.after(400,poll)
            return
        app.job=None
        app.update_tools()
        frames=sorted((folder/"frames").glob("*.png"))
        if rc or not frames:
            mb.showerror("애니메이션 제작 실패","로그를 확인하세요.\n"+str(folder/"animation.log"))
            return
        if app.version==version:
            app.custom_folder=folder
            app.use_clip("custom",frames,spec["fps"])
            app.note("PSD2Live 립싱크 저장 완료   ·   "+str(folder))
    app.after(400,poll)


def direct(self):
    if self.job or not self.completed or self.rig_version!=self.version:
        return
    path=fd.askopenfilename(parent=self,title="PSD2Live 립싱크 · WAV 선택",initialdir=self.folder,filetypes=[("WAV","*.wav")])
    if not path:
        return
    try:
        with wave.open(path,"rb") as wav:
            sec=wav.getnframes()/wav.getframerate()
        if not .2<=sec<=60:
            raise ValueError("0.2~60초 길이의 WAV를 선택하세요.")
    except (ValueError,OSError,wave.Error,EOFError) as exc:
        mb.showerror("WAV 파일 확인",str(exc))
        return
    from workspace import prompt
    gain=prompt(self,"PSD2Live 립싱크","입 벌림 강도 (0.1~3) · 소리는 GIF에 포함되지 않아요.",1.0,(.1,3))
    if gain is not None:
        create(self,dict(wav=path,gain=gain,fps=24,frame_count=round(sec*24)))


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))
