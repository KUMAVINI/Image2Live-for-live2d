# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Carry the rig's own settings into exports and new motions.

PSD2Live's export and animation commands rig a PSD with its defaults and take no
movement range or hood setting. An export passes both to the same pipeline that
made the model. Motions need a .psd2live project, which keeps them."""
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import subprocess
import tempfile
import uuid

import rigging

NAME="adjusted.psd2live"


def hides(source):
    """Whether the hair or a hood covers an eye, as the model has it.

    A preview copy may have its irises merged into the whites, so the layers of the model decide for it."""
    import layers
    source=Path(source)
    if source.parent.parent.name=="previews":
        source=rigging.source_for(source.parents[2])
    names=[row[0].strip().lower() for row in layers.outline(source)[1]]
    return ("hood back" in names or "headwear hood" in names or
            "front hair" in names and layers.occluded(layers.read(source)[1]))


def changes(folder,source,percent=None):
    """The settings that differ from PSD2Live's defaults. They match rigging.convert.

    percent takes the place of the movement range saved with the model."""
    import seams
    result={}
    if percent is None:
        percent=seams.strength(folder)
    if percent!=100:
        result.update(headStrength=percent/100,bodyStrength=percent/100)
    if hides(source):
        result.update(seeThroughBrows=False,seeThroughEyes=False)
    return result


class Server:
    """PSD2Live's headless server on a random loopback port, ended with the block."""
    def __init__(self,store):
        self.session=self.project=self.state=None
        self.count=0
        self.proc=subprocess.Popen([str(rigging.JAVA),"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
            "-cp",str(rigging.ROOT/"app/*"),"io.github.psd2live.MainKt","mcp","--port","0","--store",str(store),
            "--profile","full","--no-register-instance","--parent-pid",str(os.getpid()),"--lang","en"],
            cwd=rigging.ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding="utf8",errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW)

    def __enter__(self):
        try:
            info={}
            while not {"endpoint","token"}<=info.keys():
                line=self.proc.stdout.readline()
                if not line:
                    raise RuntimeError("PSD2Live server failed to start")
                key,_,value=line.strip().partition(" ")
                info[key]=value
            self.token=info["token"]
            self.port=int(info["endpoint"].rsplit(":",1)[1].split("/")[0])
            self.rpc("initialize",dict(protocolVersion="2025-06-18",capabilities={},clientInfo=dict(name="image2live",version="1")))
            self.rpc("notifications/initialized")
            return self
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self,*_):
        self.proc.kill()
        self.proc.wait()
        self.proc.stdout.close()

    def rpc(self,method,params=None):
        message=dict(jsonrpc="2.0",method=method)
        if params is not None:
            self.count+=1
            message.update(id=self.count,params=params)
        headers={"Content-Type":"application/json","Accept":"application/json, text/event-stream",
                 "Authorization":"Bearer "+self.token}
        if self.session:
            headers["Mcp-Session-Id"]=self.session
        link=HTTPConnection("127.0.0.1",self.port,timeout=600)
        try:
            link.request("POST","/mcp",json.dumps(message),headers)
            response=link.getresponse()
            self.session=response.getheader("Mcp-Session-Id") or self.session
            text=response.read().decode("utf8")
        finally:
            link.close()
        if response.status>=300:
            raise RuntimeError(f"PSD2Live server failed with status {response.status}")
        if params is None:
            return None
        if text.startswith(("event:","data:")):
            text=next(line[5:] for line in text.splitlines() if line.startswith("data:"))
        reply=json.loads(text)
        if "error" in reply:
            raise RuntimeError(f"PSD2Live {method} failed: {reply['error'].get('message')}")
        return reply["result"]

    def call(self,name,/,**request):
        """Run one operation and wait for its job."""
        result=self.rpc("tools/call",dict(name=name,arguments=dict(request=request)))
        body=result.get("structuredContent") or json.loads(result["content"][0]["text"])
        if not body.get("ok"):
            raise RuntimeError(f"PSD2Live {name} failed: {json.dumps(body.get('error'))[:300]}")
        return body["data"]

    def edit(self,name,/,**request):
        data=self.call(name,project_id=self.project,state=self.state,request_id=uuid.uuid4().hex,**request)
        while "terminal" in data and not data["terminal"]:
            data=self.call("job_wait",id=data["id"])
        if data.get("status","completed")!="completed":
            raise RuntimeError(f"PSD2Live {name} failed: {json.dumps(data.get('error') or data.get('message'))[:300]}")
        self.refresh()

    def refresh(self):
        data=self.call("workspace_overview")
        self.project,self.state=data.get("project_id"),data["state"]


def export(source,wanted,target,output,name,settings):
    """What `psd2live export` does for a PSD, with the settings of the finished model."""
    import jpype as j
    runtime=rigging.ROOT/"runtime"/"bin"
    base="io.github.psd2live."
    # Java loads its image libraries by the PATH of this worker process.
    os.environ["PATH"]=os.pathsep.join((str(runtime),str(runtime/"server"),os.environ.get("PATH","")))
    with os.add_dll_directory(str(runtime)):
        j.startJVM(str(runtime/"server/jvm.dll"),"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
                   classpath=[str(p) for p in sorted((rigging.ROOT/"app").glob("*.jar"))],convertStrings=True)
        try:
            path=j.JClass("java.nio.file.Path")
            # As an attribute, Default would name the nested class.
            parser=j.JClass("kotlinx.serialization.json.Json").class_.getField("Default").get(None)
            codec=j.JClass(base+"document.WorkspaceSettingsCodec").INSTANCE
            plain=j.JClass(base+"document.PipelineConfig")()
            # Settings left out would take the values of old projects, so start from the full defaults.
            fields={**json.loads(str(codec.encode(plain))),**wanted}
            config=codec.decode(parser.parseToJsonElement(json.dumps(fields)),plain)
            quiet=j.JProxy(base+"core.ProgressListener",dict=dict(update=lambda *_:None))
            pipeline=j.JClass(base+"core.PSD2LivePipeline")()
            art=getattr(pipeline,"readPsd$io_github_psd2live_psd2live")(path.of(str(source)))
            model=j.JClass(base+"application.SourceExportKt").buildSourceExport(pipeline,art,config,quiet)
            service=j.JClass(base+"core.ExportService").INSTANCE
            exporter=service.registry(model.getConfig()).get(target)
            values=j.JClass("java.util.LinkedHashMap")()
            for key,value in settings.items():
                values.put(key,str(value))
            report=service.export(model,exporter,service.options(exporter,name,model.getConfig(),values),path.of(str(output)))
        except j.JException as exc:
            raise RuntimeError("Export failed: "+str(exc)) from None
        print("Exported",report.getFiles().size(),"files",flush=True)


def adjusted(folder,source,percent=None):
    """The project to animate: the PSD itself when nothing differs from the defaults."""
    folder,source=Path(folder),Path(source)
    if source.suffix.lower()!=".psd":
        return source
    target=folder/NAME
    if target.is_file() and target.stat().st_mtime>=source.stat().st_mtime:
        return target
    wanted=changes(folder,source,percent)
    if not wanted:
        return source
    # The server may still hold its store for a moment after it ends.
    with tempfile.TemporaryDirectory(dir=folder,ignore_cleanup_errors=True) as tmp:
        saved=Path(tmp)/NAME
        with Server(Path(tmp)/"store") as server:
            server.refresh()
            # With both strengths at 1 this preset equals the one the animation commands use.
            server.edit("project_import_psd",path=str(source.resolve()),modifiers="custom",
                        preset={k:wanted.get(k,1.) for k in ("headStrength","bodyStrength")})
            if "seeThroughEyes" in wanted:
                for entry in server.call("modifier_stack")["entries"]:
                    if entry["type"] in ("eye.see-through","brow.see-through") and entry["enabled"]:
                        server.edit("modifier_enable",id=entry["id"],enabled=False)
            server.edit("project_save_as",path=str(saved.resolve()))
        saved.replace(target)
    return target
