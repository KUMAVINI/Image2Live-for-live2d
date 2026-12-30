# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Draw the previews of a model in the background, one motion after the other.

A single PSD2Live server keeps the character loaded. Loading it again for every motion took longer
than drawing. The window sends JSON lines with the motions to draw and the one it wants next. Once
it closes the pipe, motions that nobody has watched are deleted, because the frames of one
character can take a gigabyte."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile
import threading

import joints
import layers
import limbs
import motion
import rig_project
from rigging import PREVIEW
import seams

FPS=20
UNSEEN="unseen"


def finished(folder):
    """The frames of a motion in order. Empty while some are missing."""
    frames=sorted(folder.glob("character_*.png")) if (folder/"complete").is_file() else []
    return frames if len(frames)>1 and all(f.stat().st_size for f in frames) else []


def forget(folder):
    """Delete the frames of a motion. The mark goes first, so nobody plays half of them."""
    for path in (folder/"complete",folder/"failed",*folder.glob("character_*.png"),folder/UNSEEN):
        path.unlink(missing_ok=True)


class Previews:
    def __init__(self,root):
        self.root=Path(root)
        self.percent=seams.strength(self.root)
        self.gaps=seams.repair_settings(self.root)
        self.rest=None
        self.waiting=[]  # (key, PSD, folder), the next one first
        self.finishing=set()
        self.now=self.server=None
        self.more=self.closed=False
        self.change=threading.Condition()

    def take(self,order):
        """An order of the window: motions to draw, the one it waits for, and whether more will follow."""
        with self.change:
            known={folder for _,_,folder in self.waiting}|self.finishing
            for key,source,folder in order["draw"]:
                if Path(folder) not in known and not finished(Path(folder)):
                    self.waiting.append((key,Path(source),Path(folder)))
            self.now=order.get("now") and Path(order["now"])
            self.waiting.sort(key=lambda job:job[2]!=self.now)
            self.more=order.get("more",False)
            self.change.notify_all()

    def listen(self,lines):
        for line in lines:
            self.take(json.loads(line))
        with self.change:
            self.closed=True
            self.change.notify_all()
            if self.server:
                self.server.proc.kill()

    def next(self,source=None):
        """What to draw now. For a loaded PSD, None once another one is due or nothing is left."""
        with self.change:
            while not self.closed:
                same=[job for job in self.waiting if source in (None,job[1])]
                if same and (same[0]==self.waiting[0] or self.waiting[0][2]!=self.now):
                    return same[0]
                # While the model is still being made, the character stays loaded for what follows.
                if source and (self.waiting or not self.more):
                    return None
                self.change.wait()

    def run(self):
        alone=set()  # PSDs that did not work with the shared server.
        with ThreadPoolExecutor(1) as pool:
            while (job:=self.next()):
                key,source,folder=job
                try:
                    if source not in alone:
                        self.together(source,pool)
                        continue
                    self.clear(folder)
                    seams.render(source,key,folder,self.percent,FPS)
                    self.done(job,pool)
                except Exception as exc:  # The other motions can still be drawn.
                    if self.closed:
                        break
                    print(key,"failed:" if source in alone else "is drawn on its own:",exc,flush=True)
                    if source in alone:
                        (folder/"failed").touch()
                        with self.change:
                            self.waiting.remove(job)
                    alone.add(source)
        for mark in list(self.root.glob("previews/**/"+UNSEEN)):
            forget(mark.parent)

    def clear(self,folder):
        folder.mkdir(parents=True,exist_ok=True)
        forget(folder)
        (folder/UNSEEN).touch()

    def done(self,job,pool):
        with self.change:
            self.waiting.remove(job)
            self.finishing.add(job[2])
        pool.submit(self.finish,job[2])

    def finish(self,folder):
        """Close gaps between the parts. Then the window may play the motion."""
        try:
            if self.gaps and not self.closed:
                self.rest=self.rest or layers.read(self.root/"character.lms")
                joints.repair_frames(folder,self.root,self.gaps,rest=self.rest)
            (folder/"complete").touch()
        except Exception as exc:
            print("Could not finish",folder.name,exc,flush=True)
            (folder/"failed").touch()
        with self.change:
            self.finishing.discard(folder)

    def together(self,source,pool):
        """Draw the motions of one PSD with one server."""
        if source.suffix.lower()==".psd2live":
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, rig_project.Server(Path(tmp)/"store") as server:
                self.server=server
                try:
                    server.refresh()
                    server.edit("project_open",path=str(source.resolve()))
                    while (job:=self.next(source)):
                        key,_,folder=job
                        self.clear(folder)
                        limbs.export(server,"png-sequence",folder,size=PREVIEW,fps=FPS,clip=limbs.clip_name(source,key))
                        self.done(job,pool)
                finally:
                    self.server=None
            return
        names=[row[0].strip().lower() for row in layers.outline(source)[1]]
        hood="headwear hood" in names or "hood back" in names or (
            "front hair" in names and layers.occluded(layers.read(source)[1]))
        apart=any(limbs.sided(names))
        plain,ready=False,set()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, rig_project.Server(Path(tmp)/"store") as server:
            self.server=server
            try:
                while (job:=self.next(source)):
                    key,_,folder=job
                    if key not in ready:
                        with self.change:
                            wanted={k for k,psd,_ in self.waiting if psd==source}
                        own=[k for k in limbs.OWN if k in wanted or k not in motion.RETIRED]
                        if apart and key in own:
                            plain,ready=False,set(limbs.assemble(server,Path(tmp),source,100,hood,own,(),self.percent))
                        else:
                            # Joints take a while to build. PSD2Live's own motions do without them.
                            if not plain:
                                limbs.begin(server,source,100,hood)
                                plain,ready=True,set()
                            ready|=self.bring(server,own if key in own else [key])
                    if key not in ready:
                        raise LookupError("motion not available")
                    self.clear(folder)
                    limbs.export(server,"png-sequence",folder,size=PREVIEW,fps=FPS,clip={**limbs.BASIC,**limbs.OWN}[key])
                    self.done(job,pool)
            finally:
                self.server=None

    def bring(self,server,keys):
        """Bring motions of a model without joints to the strength of the finished one. Returns those it has."""
        known=limbs.parameters(server)
        own=[k for k in keys if k in limbs.OWN]
        added=limbs.put(server,[limbs.gesture(k,known) for k in own],self.percent)
        found=limbs.motions(server)
        native=[k for k in keys if k not in own and limbs.BASIC[k] in found]
        if self.percent!=100:
            for entry in (found[limbs.BASIC[k]] for k in native):
                seams.weaken(entry["config"],self.percent,known)
                server.edit("modifier_update",type="motion",id=entry["id"],config=entry["config"])
        return {k for k in own if limbs.OWN[k] in added}|set(native)


if __name__=="__main__":
    work=Previews(sys.argv[1])
    threading.Thread(target=work.listen,args=(sys.stdin,),daemon=True).start()
    work.run()
