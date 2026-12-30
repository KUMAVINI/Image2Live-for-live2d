# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""The finished model, loaded once in PSD2Live, so that a pose or a motion shows at once.

One thread draws pictures. Longer work, such as saving a motion, runs in the thread of whoever asks
for it. PSD2Live does both at the same time."""
import base64
import json
from pathlib import Path
import shutil
import tempfile
import threading

from PySide6 import QtCore, QtGui

import limbs
import rig_project

DRAFT="Draft"
KEEP=60000  # Milliseconds the model stays loaded after the last page that used it.


def catalog(server):
    """The parameters of the loaded model that can move: id → name, min, max and default."""
    known,offset={},0
    while offset is not None:
        page=server.call("workspace_inspect",scope="parameters",offset=offset,limit=64)
        for p in page["items"]:
            if p.get("min",0)<p.get("max",0):
                known[p["id"]]={k:p.get(k,p["id"] if k=="name" else 0.) for k in ("name","min","max","default")}
        offset=page.get("next")
    return known


class Live(QtCore.QObject):
    """Tells .page, the page that is open: model_ready(), model_drew(key, image), model_failed(reason)."""
    news=QtCore.Signal(str,object)

    def __init__(self,folder,source,key):
        super().__init__()
        self.folder,self.source,self.key=Path(folder),Path(source),key
        self.page=self.params=None
        self.error=""
        self.closed=False
        self.server=self.tmp=None
        self.films=0
        self.next_pose=None
        self.waiting={}
        self.change=threading.Condition()
        self.editing=threading.Lock()  # Changes to the project need the state that the one before left.
        self.timer=QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.close)
        self.news.connect(self.deliver)
        threading.Thread(target=self.run,daemon=True).start()

    def deliver(self,what,values):
        """In the thread of the window."""
        if self.page and not self.closed:
            getattr(self.page,what)(*values)

    def tell(self,what,*values):
        try:
            self.news.emit(what,values)
        except RuntimeError:
            self.closed=True  # The window is gone.

    # ------------------------------------------------------------ pictures

    def show(self,key,pose,box,edge):
        """Draw a pose for the large view. Only the newest one is drawn, so dragging never queues up."""
        with self.change:
            self.next_pose=key,dict(pose),box,edge
            self.change.notify_all()

    def small(self,key,pose,box,edge):
        """Draw a small picture when nothing else is waiting."""
        with self.change:
            self.waiting[key]=dict(pose),box,edge
            self.change.notify_all()

    def forget(self):
        with self.change:
            self.waiting.clear()
            self.next_pose=None

    def next(self):
        with self.change:
            while not self.closed:
                if self.next_pose:
                    job,self.next_pose=self.next_pose,None
                    return job
                if self.waiting:
                    key=next(iter(self.waiting))
                    return key,*self.waiting.pop(key)
                self.change.wait()

    def picture(self,pose,box,edge):
        left,top,width,height=box
        reply=self.server.rpc("tools/call",dict(name="view_render_model",arguments=dict(request=dict(parameters=pose,
            viewport=dict(mode="canvas_rect",left=left,top=top,width=width,height=height),target_long_edge=edge))))
        data=next((c["data"] for c in reply["content"] if c["type"]=="image"),None)
        if data is None:
            raise RuntimeError("PSD2Live returned no picture")
        return QtGui.QImage.fromData(base64.b64decode(data))

    def run(self):
        try:
            source=rig_project.adjusted(self.folder,self.source)
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, rig_project.Server(Path(tmp)/"store") as server:
                self.tmp,self.server=Path(tmp),server
                server.refresh()
                server.edit("project_import_psd" if source.suffix.lower()==".psd" else "project_open",path=str(source.resolve()))
                self.params=catalog(server)
                self.tell("model_ready")
                while (job:=self.next()):
                    key,*what=job
                    self.tell("model_drew",key,self.picture(*what))
        except Exception as exc:
            if not self.closed:
                print("Live model:",exc,flush=True)
                self.error=str(exc) or type(exc).__name__
                self.tell("model_failed",self.error)
        finally:
            self.server=None

    # ------------------------------------------------------------ motions, called from worker threads

    def drop(self,*names):
        for clip in self.server.call("motion_list").get("clips",[]):
            if clip["name"] in names:
                self.server.edit("motion_delete",id=clip["id"])

    def film(self,clip,size,fps):
        """Frames of a motion that is not saved, with swinging hair and clothes."""
        with self.editing:
            limbs.put(self.server,[dict(clip,name=DRAFT)])
            self.films+=1
            folder=self.tmp/f"film-{self.films}"
            limbs.export(self.server,"png-sequence",folder,size=size,fps=fps,clip=DRAFT)
            shutil.rmtree(self.tmp/f"film-{self.films-2}",ignore_errors=True)
            return sorted(folder.glob("*.png"))

    def save(self,clip,folder,size,fps):
        """Write a motion into a project of its own and draw it. Exports and PSD2Live open that project."""
        name=clip["name"]
        with self.editing:
            self.drop(DRAFT)
            taken={c["name"] for c in self.server.call("motion_list").get("clips",[])}
            while clip["name"] in taken:
                clip=dict(clip,name=clip["name"]+" *")
            if clip["name"] not in limbs.put(self.server,[dict(clip,file="own-motion")]):
                raise RuntimeError("PSD2Live did not take the motion")
            project=folder/"motion.psd2live"
            self.server.edit("project_save_as",path=str(project.resolve()))
            entry=next(c for c in self.server.call("motion_list")["clips"] if c["name"]==clip["name"])
            (folder/"selected.json").write_text(json.dumps(dict(clip=entry["id"],name=name,project=str(project),baked=False)),"utf8")
            limbs.export(self.server,"png-sequence",folder/"frames",size=size,fps=fps,clip=clip["name"])
            self.drop(clip["name"])

    # ------------------------------------------------------------ lifetime

    def close(self):
        with self.change:
            self.closed=True
            self.change.notify_all()
        server=self.server
        if server:
            server.proc.kill()

    def release(self):
        self.page=None
        self.forget()
        self.timer.start(KEEP)


def model(app,page):
    """The loaded model of the open work. It loads in the background, and pages of the same work share it."""
    source=limbs.project_for(app.completed)
    key=source,source.stat().st_mtime_ns
    live=app.live
    if live is None or live.key!=key or live.closed or live.error:
        close(app)
        live=app.live=Live(app.completed,source,key)
    live.timer.stop()
    live.page=page
    return live


def close(app):
    if app.live:
        app.live.close()
        app.live=None
