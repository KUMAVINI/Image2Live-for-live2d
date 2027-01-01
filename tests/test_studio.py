# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import numpy as np
from PIL import Image
SRC = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))

import language
language.use("ko")  # The checks below read the Korean labels.
import layers
import external


class RepeatRigTests(unittest.TestCase):
    def test_independent_verified_rig(self):
        import rigging,json
        with tempfile.TemporaryDirectory() as tmp:
            a,b=Path(tmp)/"old",Path(tmp)/"new"
            for folder in (a,b):
                folder.mkdir()
                (folder/"character.psd").write_bytes(b"same")
            model=a/"Cubism"
            model.mkdir()
            refs=dict(Moc="a.moc3",Textures=["tex.png"],Physics="physics.json")
            (model/"character.model3.json").write_text(json.dumps(dict(FileReferences=refs)))
            for name in ("character.cmo3","a.moc3","tex.png","physics.json"):
                (model/name).write_bytes(b"MOC3")
            (a/"body.psd2live").write_bytes(b"project")
            (a/"background.png").write_bytes(b"private")
            rigging.remember_rig(a)
            (b/"strength.txt").write_text("80")
            self.assertFalse(rigging.reuse_rig(b))
            (b/"strength.txt").write_text("100")
            (b/"character.psd").write_bytes(b"different")
            self.assertFalse(rigging.reuse_rig(b))
            (b/"character.psd").write_bytes(b"same")
            (model/"tex.png").write_bytes(b"edit")
            self.assertFalse(rigging.reuse_rig(b))
            self.assertFalse((b/"Cubism").exists())
            (model/"tex.png").write_bytes(b"MOC3")
            self.assertTrue(rigging.reuse_rig(b))
            self.assertFalse((b/"background.png").exists())
            (b/"body.psd2live").write_bytes(b"changed")
            self.assertEqual((a/"body.psd2live").read_bytes(),b"project")

    def test_smile_preserves_timing(self):
        import limbs
        rows=[("mouth_open",20,10,(40,12)),("mouth_close",20,12,(40,10)),("handwear",18,22,(50,60))]
        self.assertTrue(limbs.drawn_smile(rows))
        self.assertFalse(limbs.drawn_smile(rows[:2]))
        server=Mock()
        server.call.return_value=dict(axes=dict(ParamMouthForm=[-1,0,1],ParamMouthOpenY=[0,.25,1],
                                                ParamMouthPressLipOpen=[-1,0,1]))
        limbs.preserve_smile(server)
        changes=server.edit.call_args.kwargs["changes"]
        self.assertEqual(len(changes),6)
        for c in changes:
            self.assertEqual(c["channels"],["geometry"])
            self.assertEqual(c["from"]["ParamMouthOpenY"],1)
            self.assertLess(c["key"]["ParamMouthOpenY"],1)


def open_studio():
    """A laid-out window that never appears on the desktop."""
    import panels
    from PySide6.QtCore import Qt
    class HiddenDialog(panels.Dialog):
        def __init__(self,*args):
            super().__init__(*args)
            self.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    if panels.Dialog.__name__=="Dialog":
        panels.Dialog=HiddenDialog
    from studio import Studio
    from workspace import application
    application()
    app=Studio()
    app.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    app.show()
    settle()
    return app


def settle():
    from PySide6.QtWidgets import QApplication
    for _ in range(3):
        QApplication.processEvents()


def until(done,limit=10):
    """Let the window work until something is true."""
    import time
    end=time.monotonic()+limit
    while not done():
        settle()
        time.sleep(.005)
        if time.monotonic()>end:
            raise AssertionError("nothing happened")


class InstallerTests(unittest.TestCase):
    def test_parts_only_install_skips_rig_and_media(self):
        import setup_tools as s
        with tempfile.TemporaryDirectory() as d, patch.object(s.engine,"BASE",Path(d)), \
                patch.object(s,"ERROR",Path(d)/"error"),patch.object(s,"gpu_check",return_value=(True,"GPU")), \
                patch.object(s,"ensure_ffmpeg") as ff,patch.object(s.rigging,"install") as rig, \
                patch.object(s.engine,"install") as ai,patch.object(s.background_ai,"install") as cut, \
                patch.object(s.background_ai,"ready",return_value=False) as have, \
                patch.object(s.segment,"ready",side_effect=[False,True]),patch.object(s.segment,"install") as sam:
            s.setup("ai")
            ai.assert_called_once_with(repair=False)
            sam.assert_called_once()
            cut.assert_called_once_with("anime")
            rig.assert_not_called()
            ff.assert_not_called()
            have.side_effect=lambda key:key=="biref"  # One model is enough.
            s.setup("ai")
            cut.assert_called_once()
            sam.assert_called_once()

    def test_cancel_before_next_stage(self):
        from unittest.mock import Mock
        import creation
        app=Mock()
        app.job.poll.return_value=0
        app.job.stop_requested=True
        app.installing=False
        creation.Creation.poll(app)
        self.assertIsNone(app.job)
        app.load_separation.assert_not_called()
        app.rig.assert_not_called()

    def test_no_cuda_does_not_start_downloads(self):
        import setup_tools as s
        with tempfile.TemporaryDirectory() as d, patch.object(s.engine,"BASE",Path(d)), \
                patch.object(s,"ERROR",Path(d)/"error"),patch.object(s,"gpu_check",return_value=(False,"GPU missing")), \
                patch.object(s,"ensure_ffmpeg") as ff,patch.object(s.rigging,"install") as rig, \
                patch.object(s.engine,"install") as ai:
            with self.assertRaisesRegex(RuntimeError,"GPU missing"):
                s.setup("full")
            self.assertIn("GPU missing",s.ERROR.read_text("utf8"))
            rig.assert_not_called()
            ff.assert_not_called()
            ai.assert_not_called()

    def test_basic_reuses_ready_rig_and_does_not_require_gpu(self):
        import setup_tools as s
        with tempfile.TemporaryDirectory() as d, patch.object(s.engine,"BASE",Path(d)), \
                patch.object(s,"ERROR",Path(d)/"error"),patch.object(s,"gpu_check") as gpu, \
                patch.object(s,"ensure_ffmpeg") as ff,patch.object(s.rigging,"ready",return_value=True), \
                patch.object(s.rigging,"install") as rig,patch.object(s.engine,"install") as ai:
            s.setup("basic")
            ff.assert_called_once()
            gpu.assert_not_called()
            rig.assert_not_called()
            ai.assert_not_called()

    def test_a_download_goes_on_where_it_stopped(self):
        import engine,hashlib
        from subprocess import CalledProcessError
        data=bytes(range(256))*40
        digest=hashlib.sha256(data).hexdigest()
        calls=[]
        def server(steps):
            steps=iter(steps)
            def run(*args,**_):
                part=Path(args[args.index("-o")+1])
                have=part.stat().st_size if part.is_file() else 0
                resumed="-C" in args
                calls.append(have if resumed else None)
                upto,code,status=next(steps)
                if upto is not None:
                    with part.open("ab" if resumed else "wb") as f:
                        f.write(data[have if resumed else 0:upto])
                if code:
                    raise CalledProcessError(code,"curl",output=status)
            return run
        with tempfile.TemporaryDirectory() as d,patch.object(engine.time,"sleep"):
            path=Path(d)/"model.bin"
            part=Path(d)/"model.bin.part"
            def get(steps,**more):
                calls.clear()
                with patch.object(engine,"run",server(steps)):
                    engine.get("https://example.invalid/model.bin",path,**more)
            # A line that keeps breaking still brings the file as long as something arrives.
            get([(1000,18,b""),(2000,56,b""),(3000,28,b""),(4000,18,b""),(None,0,b"")][:4]+[(len(data),0,b"")],digest=digest,size=len(data))
            self.assertEqual((calls,path.read_bytes()==data,part.exists()),([0,1000,2000,3000,4000],True,False))
            path.unlink()
            # Without a connection it gives up and keeps what is there for the next time.
            part.write_bytes(data[:500])
            with self.assertRaises(CalledProcessError):
                get([(None,6,b"")]*3,digest=digest,size=len(data))
            self.assertEqual((calls,part.stat().st_size),([500]*3,500))
            # A server that cannot go on, and a part that does not belong to the file.
            get([(None,33,b"200"),(len(data),0,b"")],digest=digest)
            self.assertEqual(calls,[500,0])
            path.unlink()
            part.write_bytes(b"x"*500)
            get([(len(data),0,b""),(len(data),0,b"")],digest=digest,size=len(data))
            self.assertEqual((calls,path.read_bytes()==data),([500,0],True))
            path.unlink()
            # Everything arrived, and only the check was missing.
            part.write_bytes(data)
            get([],digest=digest,size=len(data))
            self.assertEqual((calls,path.read_bytes()==data),([],True))
            # Without a checksum nobody could tell a wrong mix, so it starts over.
            path.unlink()
            part.write_bytes(data[:500])
            get([(len(data),0,b"")])
            self.assertEqual((calls,path.read_bytes()==data),([None],True))

    def test_repair_waits_for_psd2live_to_end(self):
        import os,rigging,subprocess,zipfile
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            root=Path(d)/"portable"
            java=root/"runtime/bin/java.exe"
            java.parent.mkdir(parents=True)
            java.write_bytes((Path(os.environ["SystemRoot"])/"System32/PING.EXE").read_bytes())
            with zipfile.ZipFile(Path(d)/"normal.zip","w") as z:
                z.writestr("runtime/bin/java.exe",b"new")
            with patch.object(rigging,"BASE",Path(d)),patch.object(rigging,"ROOT",root),patch.object(rigging,"JAVA",java), \
                    patch.object(rigging,"EDITOR",root/"PSD2Live.exe"),patch.object(rigging.engine,"get"),patch.object(rigging,"ready",return_value=True):
                def busy(seconds):
                    return subprocess.Popen([java,"-n",str(seconds+1),"127.0.0.1"],stdout=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
                proc=busy(20)
                try:
                    with patch("time.sleep"),self.assertRaisesRegex(RuntimeError,"PSD2Live가 실행 중"):
                        rigging.install()
                finally:
                    proc.kill()
                    proc.wait()
                proc=busy(1)
                rigging.install()
                proc.wait()
            self.assertEqual(java.read_bytes(),b"new")
        app=open_studio()
        try:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d,patch("creation.engine.BASE",Path(d)),patch("creation.subprocess.Popen") as popen, \
                    patch.object(app,"free_rigger") as free,patch.object(app,"after"):
                popen.return_value.poll.return_value=None
                for mode,ended in (("ai",0),("repair",1)):
                    app.start_install(mode)
                    self.assertEqual(free.call_count,ended)
                    app.job,app.installing=None,False
            drawing=app.drawing=Mock()
            loaded=app.live=Mock()
            app.free_rigger()
            self.assertTrue(drawing.close.called and loaded.close.called)
            self.assertEqual((app.drawing,app.live),(None,None))
        finally:
            app.shutdown()

    def test_verified_engine_skips_package_and_weight_downloads(self):
        import engine
        with tempfile.TemporaryDirectory() as d, patch.object(engine,"BASE",Path(d)), \
                patch.object(engine,"ready",return_value=True),patch.object(engine,"verify_gpu") as verify, \
                patch.object(engine,"get") as download,patch.object(engine,"run") as run:
            engine.install()
            verify.assert_called_once()
            run.assert_not_called()
            download.assert_not_called()

    def test_low_disk_stops_before_downloads(self):
        import setup_tools as s
        with tempfile.TemporaryDirectory() as d, patch.object(s.engine,"BASE",Path(d)), \
                patch.object(s,"ERROR",Path(d)/"error"),patch.object(s,"gpu_check",return_value=(True,"GPU")), \
                patch.object(s.engine,"runtime_ready",return_value=False),patch.object(s.engine,"weights_ready",return_value=False), \
                patch.object(s.rigging,"ready",return_value=False),patch.object(s.rigging,"install") as rig, \
                patch.object(s.engine,"install") as ai,patch.object(s.paths,"free_space",return_value=5) as free:
            with self.assertRaisesRegex(RuntimeError,"저장 공간"):
                s.setup("full")
            self.assertIn("저장 공간",s.ERROR.read_text("utf8"))
            rig.assert_not_called()
            ai.assert_not_called()
            self.assertEqual(s.shortage("basic"),"")
            free.return_value=30
            self.assertEqual(s.shortage("full"),"")
            free.return_value=0  # Unknown, not full.
            self.assertEqual(s.shortage("full"),"")

    def test_runtime_dlls_are_lent_only_where_windows_has_none(self):
        import engine
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for folder in ("env","home","win/System32","app/Lib/site-packages/PySide6"):
                (root/folder).mkdir(parents=True)
            (root/"env/pyvenv.cfg").write_text(f"home = {root/'home'}\nuv = 1\n","utf8")
            for name in ("msvcp140.dll","vcruntime140.dll"):
                (root/"app/Lib/site-packages/PySide6"/name).write_bytes(b"qt")
            (root/"win/System32/vcruntime140.dll").write_bytes(b"windows")
            with patch.object(engine,"BASE",root),patch.dict(engine.os.environ,SystemRoot=str(root/"win")), \
                    patch.object(engine.sys,"prefix",str(root/"app")):
                engine.runtime_dlls()
            self.assertEqual([p.name for p in (root/"home").iterdir()],["msvcp140.dll"])

    def test_failed_import_names_the_runtime_and_not_the_driver(self):
        import engine
        from subprocess import CalledProcessError
        with patch.object(engine,"progress"),patch.object(engine,"runtime_dlls"), \
                patch.object(engine,"run",side_effect=CalledProcessError(1,"python")):
            with self.assertRaisesRegex(RuntimeError,"Visual C"):
                engine.verify_gpu()
        with patch.object(engine,"progress"),patch.object(engine,"runtime_dlls"), \
                patch.object(engine,"run",side_effect=[None,CalledProcessError(1,"python")]):
            with self.assertRaisesRegex(RuntimeError,"드라이버"):
                engine.verify_gpu()

    def test_every_ai_package_version_is_fixed(self):
        import engine
        fixed=dict(line.split("==") for line in (SRC/"cuda-constraints.txt").read_text("utf8").splitlines() if line and line[0]!="#")
        for name in engine.DEPS.split():
            name,version=name.split("==")
            self.assertEqual(fixed[name.split("[")[0]],version)
        for name in ("torch","httpx","python-dateutil","setuptools"):
            self.assertIn(name,fixed)


class BackgroundTests(unittest.TestCase):
    """No way leads to the AI with a background that nobody asked to keep."""
    SIZE=(120,160)

    def setUp(self):
        import cutout
        import engine
        import rigging
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.runs=[]
        self.looks=self.code=0
        self.kind=""
        self.label=np.zeros(self.SIZE[::-1],np.uint8)
        self.cut=Image.new("L",self.SIZE)
        self.cut.paste(255,(45,10,75,60))
        self.cut.paste(255,(20,60,100,150))
        uv=self.root/"uv.exe"
        uv.touch()
        for target,name,value in ((engine,"ready",lambda:True),(engine,"has",lambda *_:True),(engine,"UV",uv),(rigging,"ready",lambda:True),
                                  (cutout.ai,"ROOT",self.root),(cutout.ai,"PREF",self.root/"selected.txt"),
                                  (cutout.ai,"ready",lambda key:key in ("anime","mask")),(cutout.subprocess,"Popen",self.model)):
            patcher=patch.object(target,name,value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.app=open_studio()
        self.addCleanup(self.app.shutdown)
        patcher=patch.object(self.app,"start_separation")
        self.sent=patcher.start()
        self.addCleanup(patcher.stop)

    def model(self,args,**_):
        if Path(args[-2]).name=="people.py":
            import json
            self.looks+=1
            Image.fromarray(self.label).save(Path(args[-1])/"people.png")
            (Path(args[-1])/"people.json").write_text(json.dumps(dict(kind=self.kind,count=2)),"ascii")
            return Mock(stop_requested=False,returncode=0,**{"poll.return_value":0})
        self.runs.append(args[-1])
        if len(args)>3:  # Otherwise it is the download of a model.
            self.cut.save(Path(args[2])/"auto.png")
        return Mock(stop_requested=False,returncode=self.code,**{"poll.return_value":self.code})

    def picture(self,cut=False):
        image=Image.new("RGBA",self.SIZE,"teal")
        if cut:
            image.putalpha(self.cut)
        self.app.dirty=False
        self.app.reset(self.SIZE,[layers.Part("picture",image)],"picture")
        self.runs.clear()
        self.sent.reset_mock()
        return image

    def page(self):
        import cutout
        page=cutout.Review(self.app)
        settle()
        return page

    def test_a_picture_with_its_background_is_told_from_a_figure(self):
        from PIL import ImageDraw
        from cutout import framed
        def shape(draw):
            image=Image.new("L",(1000,1000))
            draw(ImageDraw.Draw(image))
            return image
        self.assertTrue(framed(Image.new("L",(900,40),255)))
        self.assertTrue(framed(shape(lambda d:d.rounded_rectangle((0,0,999,999),200,fill=255))))
        self.assertTrue(framed(shape(lambda d:d.rectangle((0,200,999,800),fill=255))))
        self.assertTrue(framed(shape(lambda d:d.polygon([(200,60),(900,200),(780,940),(90,800)],fill=255))))
        self.assertFalse(framed(self.cut))
        self.assertFalse(framed(Image.new("L",(50,50))))

    def test_every_way_removes_the_background_first(self):
        import panels
        from cutout import framed
        app=self.app
        path=self.root/"picture.png"
        def page():
            self.page().accept()
        ways=dict(main=app.quick.click,other=app.split.click,parts=app.parts_only.click,page=page,motion=app.parts_btn.click)
        with patch.object(panels,"open_file",return_value=str(path)),patch.object(panels,"ask",return_value="ai") as ask:
            for cut in (False,True):
                for name,go in ways.items():
                    with self.subTest(way=name,cut=cut):
                        self.picture(cut).save(path)
                        go()
                        settle()
                        if name=="other":
                            self.assertFalse(self.sent.called)  # It waits for a look at the result.
                            app.review.findChildren(type(app.quick))[-1].click()
                        self.sent.assert_called_once()
                        self.assertFalse(framed(self.sent.call_args.args[0].getchannel("A")))
                        # A picture without its background is left as it is.
                        self.assertEqual(self.runs,[] if cut else ["anime"])
                        self.assertTrue(app.review.closed)
            self.assertEqual(ask.call_count,2)  # Only the part motion page asked how to divide the picture.

    def test_keeping_the_background_is_a_choice(self):
        import panels
        from cutout import framed
        self.picture()
        page=self.page()
        self.assertEqual(self.runs,["anime"])
        page.reset()
        for answer,started,runs in ((None,False,1),("remove",True,2),("keep",True,2)):
            with self.subTest(answer=answer),patch.object(panels,"ask",return_value=answer) as ask:
                page.accept()
                ask.assert_called_once()
                self.assertEqual((self.sent.called,len(self.runs)),(started,runs))
            if started:
                self.assertEqual(framed(self.sent.call_args.args[0].getchannel("A")),answer=="keep")
                self.sent.reset_mock()
                self.app.reset(self.app.size,self.app.parts,"again")
                page=self.page()
                self.runs[:]=["anime"]*2
                page.reset()
        page.close()

    def test_a_second_person_is_not_separated_with_the_character(self):
        self.label[:,:70],self.label[:,70:]=1,2
        def click(page,x,y):
            from types import SimpleNamespace
            page.draw()
            page.begin(SimpleNamespace(x=page.x+x*page.scale,y=page.y+y*page.scale))
        for kind,who in (("people","분홍색은"),("piece","분홍색 부분은")):
            with self.subTest(kind=kind):
                self.kind=kind
                self.picture(True)
                self.app.quick.click()
                settle()
                page=self.app.review
                self.assertFalse(self.sent.called or page.closed)  # Who moves is up to the user.
                self.assertIn(who,page.status.text())
                page.findChildren(type(self.app.quick))[-1].click()
                self.sent.assert_called_once()
                fg,*_,other=self.sent.call_args.args
                self.assertEqual((fg.getpixel((40,100))[3],fg.getpixel((95,100))[3]),(255,0))
                self.assertEqual((other[0].getpixel((40,100))[3],other[0].getpixel((95,100))[3]),(0,255))
        import cutout
        kept=[]
        class Review(cutout.Review):
            def __init__(page,*args,**more):
                super().__init__(*args,**more)
                kept.append(page)
        for kind,point,left in (("people",(95,100),(0,255)),("piece",(95,100),(255,255))):
            with self.subTest(click=kind),patch.object(cutout,"Review",Review):
                self.kind=kind
                self.picture(True)
                self.app.quick.click()
                settle()
                page=kept[-1]
                click(page,*point)
                looks=self.looks
                page.accept()
                self.assertEqual(self.looks,looks)  # The question was answered.
                fg,*_,other=self.sent.call_args.args
                self.assertEqual((fg.getpixel((40,100))[3],fg.getpixel((95,100))[3]),left)
                self.assertEqual(other is None,kind=="piece")
        with self.subTest("left out"):
            self.kind="people"
            self.picture(True)
            page=self.page()
            page.look()
            settle()
            page.stay.setChecked(False)
            page.accept()
            fg,*_,other=self.sent.call_args.args
            self.assertEqual((fg.getpixel((95,100))[3],other[0]),(0,None))
        with self.subTest("one character"):
            self.picture(True)
            page=self.page()
            page.look()
            settle()
            page.join()
            page.accept()
            self.assertIsNone(self.sent.call_args.args[-1])
            self.assertEqual(self.sent.call_args.args[0].getpixel((95,100))[3],255)

    def test_several_people_offer_the_model_that_divides_them(self):
        import cutout
        import panels
        self.kind="model"
        for answer in ("get","go",None):
            with self.subTest(answer=answer),patch.object(panels,"ask",return_value=answer),patch.object(cutout.Review,"fetch") as fetch:
                self.picture(True)
                self.app.quick.click()
                settle()
                self.assertEqual((fetch.called,self.sent.called),(answer=="get",answer=="go"))
                if not self.app.review.closed:
                    self.app.review.dismiss()

    def test_uncertain_results_are_shown_and_not_used(self):
        self.picture()
        for area in ((0,0,*self.SIZE),(0,0,3,3)):
            self.cut.paste(0,(0,0,*self.SIZE))
            self.cut.paste(255,area)
            self.app.quick.click()
            settle()
            self.assertFalse(self.sent.called or self.app.review.closed)
            self.assertIn("구분하지 못했어요",self.app.review.status.text())
            self.app.review.dismiss()

    def test_basic_way_offers_a_model_once_and_waits(self):
        import cutout
        import panels
        with patch.object(cutout.ai,"ready",lambda key:key=="mask"),patch.object(cutout.Review,"fetch") as fetch:
            for answer in (None,"get"):
                self.picture()
                with patch.object(panels,"ask",return_value=answer) as ask:
                    page=self.page()
                    ask.assert_called_once()
                self.assertEqual((fetch.called,self.runs),(answer=="get",[]))
                page.close()
            self.picture()
            with patch.object(panels,"ask",return_value="basic") as ask:
                self.app.quick.click()
                settle()
                self.assertEqual((self.runs,self.sent.called),(["mask"],False))
                self.assertIn("기본 방식",self.app.review.status.text())
                self.app.review.findChildren(type(self.app.quick))[-1].click()
                self.sent.assert_called_once()
                self.picture()
                self.page().close()
                ask.assert_called_once()

    def test_a_model_download_can_be_stopped(self):
        import cutout
        self.picture()
        page=self.page()
        proc=Mock(stop_requested=False,returncode=1,**{"poll.return_value":None})
        with patch.object(cutout.subprocess,"Popen",return_value=proc),patch.object(cutout,"stop_job") as stop:
            page.fetch("biref","BiRefNet",self.fail)
            settle()
            self.assertEqual((page.activity.stop.isVisibleTo(page.view),page.activity.stop.isEnabled()),(True,True))
            page.leave()
            self.assertIn("작업 중단으로",page.note.text())
            page.activity.stop.click()
            self.assertIs(stop.call_args.args[1],proc)
            proc.stop_requested=True
            proc.poll.return_value=1
            until(lambda:not page.busy)
        self.assertIn("이어서 받습니다",page.note.text())
        self.assertIsNone(page.proc)
        page.leave()
        self.assertEqual(self.app.tool_pages,[])

    def test_a_downloaded_model_goes_on_with_the_picture(self):
        import cutout
        import panels
        with patch.object(cutout.ai,"ready",lambda key:key=="mask" or not self.code and bool(self.runs)), \
                patch.object(panels,"ask",return_value="get"):
            for self.code in (1,0):
                self.picture()
                self.app.quick.click()
                settle()
                # First the download, then the removal.
                self.assertEqual(self.runs,["anime"] if self.code else ["anime","anime"])
                self.assertEqual((self.sent.called,self.app.review.closed),(not self.code,not self.code))
                if self.code:
                    self.assertIn("모델 설치 실패",self.app.review.status.text())
                    self.app.review.dismiss()
            self.assertEqual(cutout.ai.saved(),"anime")

    def test_the_ai_step_shows_the_picture_without_its_background(self):
        import creation
        self.picture()
        app=self.app
        cut=app.parts[0].image.copy()
        cut.putalpha(self.cut)
        with patch.object(creation.engine,"BASE",self.root/"engine"),patch.object(creation.external,"separate") as separate:
            for stop in (True,False):
                job=separate.return_value=Mock(stop_requested=False,**{"poll.return_value":None})
                creation.Creation.start_separation(app,cut,None,None,False)
                self.assertEqual(app.still(1).getpixel((2,2))[3],0)
                self.assertEqual(app.parts[0].image.getpixel((2,2))[3],255)
                job.stop_requested=stop
                job.poll.return_value=1
                with patch("creation.mb.askyesno",return_value=False):
                    app.poll()
                self.assertEqual(app.still(1).getpixel((2,2))[3],255)


class PeopleTests(unittest.TestCase):
    def test_who_is_in_front_and_the_picture_at_rest(self):
        import people
        from PIL import ImageDraw
        def disc(x,y,r):
            image=Image.new("L",(300,300))
            ImageDraw.Draw(image).ellipse((x-r,y-r,x+r,y+r),fill=255)
            return np.asarray(image)>0
        a,b=disc(110,150,75),disc(200,160,60)
        for front in (True,False):
            main,other=(a&~b,b) if front else (a,b&~a)
            self.assertEqual(people.in_front(main,other),front)
            data=np.zeros((300,300,4),np.uint8)
            data[main],data[other]=(200,80,20,255),(20,90,210,255)
            figure=Image.fromarray(data)
            two=people.part(figure,Image.fromarray(other.astype(np.uint8)*255),front)
            stack=[layers.Part("",p) for p in (two if front else two[::-1])]
            self.assertEqual(layers.render(figure.size,stack).tobytes(),figure.tobytes())
            # The one behind goes on below the other, but only a little.
            below=np.asarray(two[0 if front else 1])[:,:,3]>0
            more=below&~(main if front else other)
            self.assertTrue(more.any())
            self.assertFalse((more&~(other if front else main)).any())
            self.assertLess(more.sum(),.2*below.sum())
        self.assertFalse(people.in_front(disc(60,60,30),disc(230,230,30)))
        # Neither a soft outline nor a slightly wrong border leaves the other's colour with the character.
        data=np.zeros((300,300,4),np.uint8)
        data[b]=(20,90,210,255)
        soft=disc(200,160,63)&~b
        data[soft]=(20,90,210,90)
        data[a&~b]=(200,80,20,255)
        figure,area=Image.fromarray(data),Image.fromarray((disc(200,160,59)*255).astype(np.uint8))
        main,other=people.part(figure,area,True)
        self.assertEqual(layers.render(figure.size,[layers.Part("",main),layers.Part("",other)]).tobytes(),figure.tobytes())
        for keep in (True,False):
            own=np.asarray(people.part(figure,area,True,keep)[0])
            self.assertFalse((own[own[:,:,3]>0][:,2]>100).any())
        inside=disc(110,150,20)
        self.assertTrue(people.in_front(a&~inside,inside))

    def test_the_character_is_sent_large_and_put_back_in_place(self):
        import creation,people,studio
        from PIL import ImageDraw
        def shape(box,colour):
            image=Image.new("RGBA",(600,300))
            ImageDraw.Draw(image).ellipse(box,fill=colour)
            return image
        main,other=shape((60,40,220,299),"red"),shape((200,30,420,299),"blue")
        plate=Image.new("RGBA",(600,300),"green")
        for front in (True,False):
            for back in (None,plate):
                with self.subTest(front=front,back=back is not None),tempfile.TemporaryDirectory() as tmp:
                    app=Mock(job=None,managed=True,custom=False,profile="Balanced",motion_percent=100,aside=lambda title,text,work:work())
                    with patch.object(creation.engine,"BASE",Path(tmp)/"engine"),patch.object(creation.engine,"config",return_value={}),\
                         patch.object(creation.external,"separate"):
                        studio.Studio.start_separation(app,main,back,None,False,other=(other,front))
                    folder=app.result
                    with Image.open(folder/"input.png") as im:
                        sent=im.convert("RGBA")
                    self.assertLess(sent.width,330)
                    (folder/"input").mkdir()
                    square=creation.cutout.align(sent,(512,512))
                    square.save(folder/"input/src_img.png")
                    box=square.getbbox()
                    size,parts,rest,fit=creation.around(folder,(512,512),[layers.Part("topwear",square.crop(box),*box[:2])])
                    self.assertEqual([p.name for p in parts],["topwear",people.NAME] if front else [people.NAME,"topwear"])
                    self.assertGreater(size[0],600)  # The rest of the picture grew with the character.
                    if back:
                        self.assertEqual(fit(back).getextrema()[3],(255,255))
                    whole=fit(layers.render((600,300),[layers.Part("",p) for p in ((main,other) if front else (other,main))]))
                    # The same picture but for the outermost pixels, which were scaled on their own.
                    for shown in (layers.render(size,parts),rest):
                        off=np.abs(np.asarray(shown).astype(int)-np.asarray(whole)).max(2)>60
                        self.assertLess(off.mean(),.004)

    def test_a_small_character_does_not_blow_up_the_picture(self):
        import people
        figure=Image.new("RGBA",(3000,1000))
        figure.paste("red",(100,600,300,1000))
        box=people.closeup(figure)
        self.assertLessEqual(max(people.outward((1024,1024),figure.size,box)[0]),2048)
        with tempfile.TemporaryDirectory() as tmp:
            import creation
            parts=[layers.Part("face",Image.new("RGBA",(40,40),"red"),10,10)]
            size,same,rest,_=creation.around(Path(tmp),(100,100),parts)  # A single character stays as it was.
            self.assertEqual((size,rest),((100,100),None))
            self.assertIs(same,parts)

    def test_the_others_stay_outside_the_rig(self):
        import limbs,people
        parts=[layers.Part(n,Image.new("RGBA",(40,40),"red"),10,10) for n in ("topwear","face")]
        other=layers.Part(people.NAME,Image.new("RGBA",(28,64)),62,30)
        other.image.paste("blue",(8,0,28,60))  # With a clear margin, as after an edit.
        for stack,near,front in (([*parts,other],"face",True),([other,*parts],"topwear",False),(parts,None,None)):
            with tempfile.TemporaryDirectory() as tmp:
                source=Path(tmp)/"character.psd"
                layers.save(source,(100,100),stack)
                done=[]
                def edit(name,**request):
                    if name=="project_import_psd":
                        self.assertEqual(Path(request["path"]).name,source.name)
                        done.append([p.name for p in layers.read(request["path"])[1]])
                    else:
                        with Image.open(request["paths"][0]) as im:
                            done.append((name,im.size,request["anchor_layer_id"],request["in_front"],request["at"]))
                server=Mock(edit=edit,call=lambda _,scope,query:dict(items=[dict(name=query,layerId=query+"#0")]))
                limbs.begin(server,source,100,False)
                self.assertEqual(done,[["topwear","face"]]+([("layer_import_images",(20,60),near+"#0",front,[80,60])] if near else []))

    def test_no_room_above_a_person_the_picture_cuts_off(self):
        import creation,studio
        figure=Image.new("RGBA",(200,300))
        figure.paste("red",(50,6,150,300))
        figure.paste("red",(96,0,104,6))
        for top,height in ((0,300),(40,318)):
            other=Image.new("RGBA",(200,300))
            other.paste("blue",(150,top,200,300))
            with tempfile.TemporaryDirectory() as tmp:
                app=Mock(job=None,managed=True,custom=False,profile="Balanced",motion_percent=100,aside=lambda title,text,work:work())
                with patch.object(creation.engine,"BASE",Path(tmp)/"engine"),patch.object(creation.engine,"config",return_value={}),\
                     patch.object(creation.external,"separate"):
                    studio.Studio.start_separation(app,figure,None,None,False,other=(other,True))
                with Image.open(app.result/"other.png") as saved:
                    self.assertEqual(saved.size,(200,height))


class DriveTests(unittest.TestCase):
    def test_missing_drive_is_explained(self):
        app=open_studio()
        try:
            with patch("creation.engine.BASE",Mock(anchor=str(Path(tempfile.gettempdir())/"no-such-drive"))), \
                 patch("creation.rigging.ready",return_value=False),patch("creation.mb.showerror") as error, \
                 patch("creation.mb.ask") as ask,patch("creation.subprocess.Popen") as popen:
                app.start_install("full")
                self.assertFalse(app.rigger(lambda:None))
                self.assertEqual(error.call_count,2)
                ask.assert_not_called()
                popen.assert_not_called()
        finally:
            app.shutdown()

    def test_size_ignores_vanishing_files(self):
        import contextlib
        import setup_tools
        gone=Mock(**{"is_dir.return_value":False,"stat.side_effect":FileNotFoundError})
        with patch.object(setup_tools.os,"scandir",return_value=contextlib.nullcontext([gone])):
            self.assertEqual(setup_tools.used(Path("x")),0)

    def test_storage_is_shown_and_previews_are_cleared(self):
        import preferences
        import setup_tools
        with tempfile.TemporaryDirectory() as tmp,patch.object(setup_tools,"ROOT",Path(tmp)):
            root=Path(tmp)
            def put(name,megabytes):
                (root/name).parent.mkdir(parents=True,exist_ok=True)
                with (root/name).open("wb") as f:
                    f.truncate(megabytes*2**20)
            for name,size in (("engine/a.bin",100),("results/one/character.lms",50),("results/one/previews/idle/character_0.png",200),
                              ("results/two/previews/idle/character_0.png",300),("results/two/motion-a/frames/0.png",40),("part-motions/p/0.png",60)):
                put(name,size)
            self.assertEqual([round(v*1024) for v in setup_tools.storage()],[100,90,500,60])
            app=open_studio()
            try:
                app.completed=root/"results"/"one"
                with patch("external.settings",return_value={}):
                    preferences.open_settings(app)
                    page=app.preferences
                    from PySide6 import QtWidgets as Q
                    tidy=next(b for b in page.findChildren(Q.QPushButton) if b.text()=="미리보기 정리")
                    def shown():
                        return next((w.text() for w in page.findChildren(Q.QLabel) if w.text().startswith("도구 ")),"")
                    until(shown)
                    self.assertEqual((shown(),tidy.isEnabled()),("도구 0.1 GB   ·   작업 0.1 GB   ·   미리보기 0.5 GB   ·   파츠 모션 0.1 GB",True))
                    with patch.object(preferences.messagebox,"askyesno",return_value=False):
                        tidy.click()
                    self.assertTrue((root/"results/two/previews").is_dir())
                    with patch.object(preferences.messagebox,"askyesno",return_value=True):
                        tidy.click()
                    until(shown)
                # The open work keeps its previews, and nothing else is touched.
                self.assertEqual([(root/n).exists() for n in ("results/one/previews/idle/character_0.png","results/two/previews",
                                  "results/two/motion-a/frames/0.png","results/one/character.lms","part-motions/p/0.png")],[True,False,True,True,True])
                self.assertIn("미리보기 0.2 GB",shown())
            finally:
                app.shutdown()


class RecentWorkTests(unittest.TestCase):
    def setUp(self):
        import engine
        tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        for change in (patch.object(engine,"BASE",self.root/"engine"),patch("external.settings",return_value={})):
            change.start()
            self.addCleanup(change.stop)
        self.app=open_studio()
        self.addCleanup(self.app.shutdown)
        self.picture=self.root/"pictures"/"rabbit girl.png"
        self.picture.parent.mkdir()
        Image.new("RGBA",(200,200),"red").save(self.picture)

    def suggested(self,kind):
        import studio
        with patch.object(studio.mb,"save_file",return_value="") as ask:
            self.app.export(kind)
        return ask.call_args.args[2]

    def test_history_filters_by_source_and_clears_hidden_selection(self):
        import panels
        from PySide6.QtWidgets import QLineEdit
        for name in ("Cat","Dog"):
            folder=self.root/"results"/("character-"+name[0])
            (folder/"input").mkdir(parents=True)
            for file in ("input.psd","input.psd.json","input/src_img.png"):
                (folder/file).touch()
            (folder/"name.txt").write_text(name+".png")
        self.app.history()
        page=panels.active(self.app)
        search=page.findChild(QLineEdit)
        buttons=page.findChildren(type(self.app.quick))
        search.setText("cat.png")
        next(b for b in buttons if b.text()=="모두 선택").click()
        remove=next(b for b in buttons if "선택한 작업 삭제" in b.text())
        self.assertIn("(1)",remove.text())
        search.setText("dog")
        self.assertFalse(remove.isEnabled())
        page.dismiss()

    def test_a_separation_is_found_after_the_window_was_closed(self):
        import creation,motion,panels
        app=self.app
        app.load(path=self.picture)
        with patch.object(creation.engine,"config",return_value={}),patch.object(creation.external,"separate") as separate:
            app.managed=True
            separate.return_value=Mock(stop_requested=False,**{"poll.return_value":None})
            app.start_separation(app.part.image,None,None,False)
        folder=app.result
        self.assertIs(app.job,app.separating)
        with patch.object(panels,"ask",return_value=None) as ask,patch.object(app,"shutdown") as shutdown,patch("studio.stop_job") as stop:
            app.leave()
            shutdown.assert_not_called()
            ask.return_value="keep"
            app.leave()
            stop.assert_not_called()
            shutdown.assert_called_once()
            app.job.stop_requested=True
            ask.return_value="stop"
            app.leave()
            stop.assert_called_once()
        app.job=None
        # The AI ends later. The next window finds what it has made.
        (folder/"input").mkdir()
        self.assertFalse(motion.separations())
        Image.new("RGBA",(200,200),"red").save(folder/"input/src_img.png")
        layers.save(folder/"input.psd",(200,200),[layers.Part("topwear",Image.new("RGBA",(100,90),"blue"),50,100),
                                                  layers.Part("face",Image.new("RGBA",(80,80),"white"),60,30)])
        (folder/"input.psd.json").write_text("{}","ascii")
        app.dirty=False
        app.source,app.folder=None,self.root
        app.history()
        row=next(b for b in panels.active(app).findChildren(type(app.quick)) if folder.name in b.text())
        self.assertIn("파츠 분리만 완료",row.text())
        with patch.object(creation,"output",return_value=layers.read(folder/"input.psd")):
            row.click()
        self.assertEqual((len(app.parts),app.made,app.source),(2,folder,Path("rabbit girl.png")))
        self.assertIn("모델 만들기",app.status.full)
        # It is not offered for deletion while it is open.
        app.history()
        self.assertIn("사용 중",next(b for b in panels.active(app).findChildren(type(app.quick)) if folder.name in b.text()).text())
        panels.active(app).dismiss()

    def test_files_go_next_to_the_picture_with_its_name(self):
        import creation,studio
        app=self.app
        app.load(path=self.picture)
        self.assertEqual(self.suggested("lms"),self.picture.with_suffix(".lms"))
        two=[layers.Part(n,Image.new("RGBA",(90,90),"blue"),10,y) for n,y in (("face",10),("topwear",100))]
        app.result=self.root/"results"/"character-a"
        app.result.mkdir(parents=True)
        app.review_parts=True
        with patch.object(creation,"output",return_value=((200,200),two)):
            app.load_separation(app.result,"Advanced")
        self.assertEqual(self.suggested("lms"),self.picture.with_suffix(".lms"))
        # Never over the picture itself.
        self.assertEqual(self.suggested("png"),self.picture.with_name("rabbit girl-edit.png"))
        with patch.object(studio.mb,"save_file",return_value=str(self.picture)),patch.object(studio.mb,"showwarning") as told, \
                patch.object(app,"write_file") as write:
            app.export("png")
            told.assert_called_once()
            write.assert_not_called()
        # The same after the work is opened again.
        app.write_model(app.result)
        app.dirty,app.source=False,None
        app.load(path=app.result/"character.psd")
        self.assertEqual(self.suggested("lms"),self.picture.with_suffix(".lms"))

    def test_the_next_installer_waits(self):
        import engine,threading
        order=[]
        def second():
            with engine.alone():
                order.append("second")
        with engine.alone():
            worker=threading.Thread(target=second)
            worker.start()
            worker.join(.3)
            order.append("first")
        worker.join(5)
        self.assertEqual(order,["first","second"])
        self.app.job=Mock()
        self.app.installing="full"
        with patch("studio.prompt",return_value=None) as ask:
            self.assertFalse(self.app.release())
            self.assertIn("설치는 창을 닫아도",ask.call_args.args[2])
        self.app.job,self.app.installing=None,False


class MissingToolTests(unittest.TestCase):
    """Nothing starts while the part it needs is not installed."""
    def setUp(self):
        import engine
        import rigging
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        for target,name,value in ((engine,"PY",self.root/"env/Scripts/python.exe"),(engine,"BASE",self.root),
                                  (rigging,"ready",lambda:False)):
            patcher=patch.object(target,name,value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.app=open_studio()
        self.addCleanup(self.app.shutdown)

    def half_installed(self,*packages):
        import engine
        engine.PY.parent.mkdir(parents=True,exist_ok=True)
        engine.PY.write_bytes(b"")
        for name in packages:
            folder=self.root/"env/Lib/site-packages"/name
            folder.mkdir(parents=True)
            (folder/"__init__.py").touch()

    def two_parts(self):
        self.app.reset((40,40),[layers.Part("a",Image.new("RGBA",(40,40),"red")),
                                layers.Part("b",Image.new("RGBA",(20,20),"blue"))],"two")

    def test_background_needs_finished_packages(self):
        import cutout
        page=cutout.Review(self.app)
        said=[]
        page.say=said.append
        with patch.object(cutout.subprocess,"Popen") as start,patch.object(cutout.messagebox,"askyesno") as ask:
            page.run("mask")
            self.assertIn("필요합니다",said[-1])
            self.half_installed("torch")
            page.run("mask")
            self.assertIn("끝나지 않았습니다",said[-1])
            page.mask.paste(0,(0,0,5,5))
            page.fast.setChecked(False)
            page.fill_background()
            page.pick_model("anime")
            ask.assert_not_called()
            start.assert_not_called()
        self.assertFalse(page.busy)
        self.half_installed("cv2","PIL","numpy")
        import engine
        self.assertEqual(page.python("mask"),engine.PY)
        page.close()

    def test_sam_is_not_downloaded_without_the_engine(self):
        import part_editor
        self.two_parts()
        page=part_editor.Editor(self.app)
        with patch.object(part_editor.segment,"ready",return_value=False),patch.object(part_editor.segment,"install") as get:
            page.refine()
            self.half_installed("torch")
            page.refine()
            get.assert_not_called()
            self.assertFalse(page.pending)

    def test_tools_offer_psd2live_and_then_continue(self):
        import motion_lab,motion_studio
        app=self.app
        self.two_parts()
        app.completed,app.rig_version=self.root,app.version
        for action in (app.rig,app.launch,app.direct,lambda:motion_lab.native_export(app),
                       lambda:motion_lab.open_tool(app,motion_lab.tools),lambda:motion_studio.open_studio(app)):
            with patch("panels.ask",return_value=False) as ask,patch.object(app,"install_rig") as get:
                action()
                self.assertEqual(ask.call_args[0][0],"PSD2Live 설치")
                get.assert_not_called()
        for accept in (True,False):
            with patch("panels.ask",return_value=True) as ask,patch.object(app,"install_rig") as get:
                app.rig(approved=accept)
                self.assertEqual(ask.called,not accept)
                resume=get.call_args[0][0]
            with patch.object(app,"rig") as again:
                resume()
                again.assert_called_once()
        with patch.object(app,"rig") as again:
            app.version+=1  # Another picture was opened during the download.
            resume()
            again.assert_not_called()

    def test_finished_install_runs_the_waiting_step(self):
        from unittest.mock import Mock
        app=self.app
        for code in (0,1):
            done=Mock()
            (self.root/"rigging.log").write_text("Error: x","utf8")
            app.rig_folder=self.root
            app.job=Mock(stop_requested=False,**{"poll.return_value":code})
            with patch("panels.askyesno",return_value=False) as ask:
                app.poll_rig(True,done)
            self.assertEqual(done.called,not code)
            self.assertEqual(ask.called,bool(code))
        self.assertIn("인터넷",ask.call_args[0][1])


class TestStudio(unittest.TestCase):
    def test_visible_surfaces(self):
        from creation import preserve_visible_surfaces
        src=Image.new("RGBA",(24,20),"white")
        src.putpixel((0,0),(0,0,0,0))
        lower=layers.Part("shirt",Image.new("RGBA",src.size,"blue"))
        upper=layers.Part("collar",Image.new("RGBA",(6,6),"green"),8,7)
        eye=layers.Part("eyelash",Image.new("RGBA",(2,2),"black"),3,4)
        parts=preserve_visible_surfaces(src,[lower,upper,eye])
        result=layers.render(src.size,parts)
        self.assertEqual(result.getpixel((0,0))[3],0)
        self.assertEqual(result.getpixel((9,8)),src.getpixel((9,8)))
        self.assertEqual(parts[0].image.getpixel((9,8)),(0,0,255,255))
        self.assertEqual(result.getpixel((3,4)),(0,0,0,255))
        self.assertEqual(upper.image.getpixel((1,1)),(0,128,0,255))

    def test_missing_edge_moves_with_its_part(self):
        from creation import attach_outline
        original=Image.new("RGBA",(36,12))
        original.paste("red",(2,2,9,9))
        original.paste("blue",(30,2,32,4))
        part=layers.Part("ear",Image.new("RGBA",(5,5),"red"),3,3)
        result=attach_outline(original,[part])
        self.assertEqual(layers.render(original.size,result).tobytes(),original.tobytes())
        self.assertEqual(result[-1].image.size,(7,7))
        result[-1].x+=8
        moved=layers.render(original.size,result)
        self.assertEqual(moved.getpixel((2,2))[3],0)
        self.assertEqual(moved.getpixel((30,2))[3],255)

    def test_lash_order_follows_source(self):
        from creation import match_eye_order
        lash=layers.Part("eyelash",Image.new("RGBA",(16,2),"black"),2,4)
        white=layers.Part("eyewhite",Image.new("RGBA",(20,10),"white"))
        parts=[lash,white]
        size=(20,10)
        self.assertIs(match_eye_order(layers.render(size,parts),parts),parts)
        fixed=match_eye_order(layers.render(size,[white,lash]),parts)
        self.assertEqual(fixed,[white,lash])
        self.assertEqual(parts,[lash,white])

    def test_large_iris_preview_is_separate(self):
        white=Image.new("RGBA",(64,20))
        iris=Image.new("RGBA",white.size)
        for x in (0,40):
            white.paste("white",(x,0,x+24,20))
            iris.paste("blue",(x+3,0,x+20,20))
        parts=[layers.Part("eyewhite",white),layers.Part("irides",iris)]
        result=layers.preview_eyes(parts)
        self.assertEqual(len(result),1)
        self.assertEqual(len(parts),2)
        self.assertEqual(layers.render(white.size,parts).tobytes(),layers.render(white.size,result).tobytes())
        parts[0].visible=False
        self.assertIs(layers.preview_eyes(parts),parts)

    def test_rig_eye_bounds_exclude_faint_bridge(self):
        tile=Image.new("RGBA",(90,16),(20,20,20,4))
        tile.paste("white",(2,2,24,14))
        tile.paste("white",(66,2,88,14))
        parts=[layers.Part(name,tile,4,5) for name in ("hood back","eyewhite","irides","eyelash")]
        mapped=layers.rig_parts(parts)
        self.assertEqual(mapped[0].name,"headwear hood")
        self.assertEqual(len(mapped),7)
        self.assertEqual([p.image.width for p in mapped[1:]], [26]*6)
        self.assertEqual(mapped[1].x,4)
        self.assertEqual(mapped[2].x,68)
        self.assertEqual(parts[0].name,"hood back")
        self.assertEqual(parts[1].image.width,90)

    def test_hood_lining_occludes_bangs_only_above_its_edge(self):
        from creation import refine_hood_rim
        original=Image.new("RGBA",(96,96),"blue")
        original.paste("white",(0,0,96,28))
        hood=layers.Part("hood back",Image.new("RGBA",original.size,"white"))
        face=layers.Part("face",Image.new("RGBA",(60,60),"red"),18,18)
        hair=layers.Part("front hair",Image.new("RGBA",(96,30),"blue"),0,20)
        fixed=refine_hood_rim(original,[hood,face,hair])
        out=layers.render(original.size,fixed)
        self.assertEqual(out.getpixel((48,23)),(255,255,255,255))
        self.assertEqual(out.getpixel((48,31)),(0,0,255,255))
        self.assertEqual(hair.image.getpixel((48,3))[3],255)
        self.assertEqual(refine_hood_rim(original,[face,hair]),[face,hair])

    def test_pin_is_removed_only_from_hidden_lining(self):
        from creation import remove_hidden_pin
        hood=layers.Part("hood back",Image.new("RGBA",(128,128),"gray"))
        hair=layers.Part("front hair",Image.new("RGBA",(70,70),"blue"),25,25)
        pin=layers.Part("headwear",Image.new("RGBA",(10,10),"yellow"),70,40)
        hood.image.paste(pin.image,(70,40))
        parts=[hood,hair,pin]
        ref=layers.render((128,128),parts)
        fixed=remove_hidden_pin(ref,parts)
        self.assertEqual(fixed[0].image.getpixel((75,45)),(128,128,128,255))
        self.assertEqual(layers.render(ref.size,fixed).tobytes(),ref.tobytes())
        self.assertIs(fixed[-1],pin)

    def test_internal_colour_and_line_guard(self):
        import joints
        size=(64,64)
        base=layers.Part("topwear",Image.new("RGBA",size,"white"))
        front=layers.Part("neck",Image.new("RGBA",(18,36),"white"),23,0)
        front.image.paste("black",(0,0,1,36))
        ref=Image.new("RGBA",size,"white")
        ref.paste("black",(23,18,24,25))
        cfg=dict(joints.DEFAULT,amount=100,width=4)
        fixed=joints.soften(size,[base,front],cfg,ref)
        out=layers.render(size,fixed)
        self.assertEqual(out.getpixel((23,10)),(255,255,255,255))
        self.assertEqual(out.getpixel((23,20)),(0,0,0,255))
        self.assertEqual(out.getpixel((23,0)),(0,0,0,255))
        self.assertEqual(front.image.getpixel((0,10)),(0,0,0,255))
        self.assertEqual(out.getchannel("A").tobytes(),ref.getchannel("A").tobytes())
        self.assertEqual(len(joints.bind([base,front,layers.Part("face",ref)])),2)

    def test_motion_gap_only_inside(self):
        import joints,numpy as np
        frame=Image.new("RGBA",(32,32),"white")
        frame.paste((0,0,0,0),(14,1,16,26))
        mask=np.zeros((32,32),bool)
        mask[6:24,6:24]=True
        out,count=joints.bridge(frame,mask,2,70)
        self.assertEqual(count,36)
        self.assertEqual(out.getpixel((14,10)),(255,255,255,255))
        self.assertEqual(out.getpixel((14,3))[3],0)
        self.assertEqual(frame.getpixel((14,10))[3],0)

    def test_seams_do_not_change_exposed_pixels(self):
        import seams
        under=layers.Part("neck",Image.new("RGBA",(8,10),"red"),2,2)
        over=layers.Part("face",Image.new("RGBA",(16,12),"blue"),0,10)
        parts=[under,over]
        result=seams.pad_hidden((80,80),parts,6)
        self.assertGreater(result[0].image.height,10)
        self.assertEqual(layers.render((80,80),parts).tobytes(),layers.render((80,80),result).tobytes())
        self.assertEqual(under.image.size,(8,10))
        kept=seams.prepare((80,80),parts,"Advanced")
        self.assertEqual([p.name for p in kept],[p.name for p in parts])
        self.assertEqual(layers.render((80,80),parts).tobytes(),layers.render((80,80),kept).tobytes())

    def test_soft_edges_meeting_leave_no_crack(self):
        import seams,numpy as np
        size=(40,20)
        ramp=[255]*9+[128]
        lower=Image.new("RGBA",(12,12),"red")
        lower.putalpha(Image.fromarray(np.tile(np.array(ramp+[0,0],np.uint8),(12,1))))
        upper=Image.new("RGBA",(12,12),"blue")
        upper.putalpha(Image.fromarray(np.tile(np.array(ramp[::-1]+[128,0],np.uint8),(12,1))))
        parts=[layers.Part("topwear",lower,0,4),layers.Part("neck",upper,9,4)]
        before=layers.render(size,parts)
        self.assertLess(before.getpixel((9,10))[3],250)
        for profile in ("Advanced","Balanced"):
            after=layers.render(size,seams.prepare(size,parts,profile,dict(seams.joints.DEFAULT,amount=0)))
            self.assertEqual(after.getpixel((9,10))[3],255,profile)
            # The outer soft edges of the character keep their alpha.
            self.assertEqual(after.getpixel((19,10)),before.getpixel((19,10)))
            self.assertEqual(after.getpixel((9,4))[3],before.getpixel((9,4))[3])

    def test_merged_soft_cut_has_no_line(self):
        import seams,numpy as np
        size=(60,40)
        cut=np.clip((np.arange(60)-29.5)/4+.5,0,1)
        def half(share,name):
            image=Image.new("RGBA",size,"#c08060")
            image.putalpha(Image.fromarray(np.tile(np.rint(share*255).astype(np.uint8),(40,1))))
            return layers.Part(name,image)
        # Two complementary soft cuts of one surface, which Balanced merges.
        parts=[half(1-cut,"topwear"),half(cut,"handwear"),
               layers.Part("face",Image.new("RGBA",(4,4),"red"))]
        self.assertLess(min(layers.render(size,parts).getchannel("A").crop((10,10,50,30)).tobytes()),200)
        for profile in seams.PROFILES:
            done=layers.render(size,seams.prepare(size,parts,profile,dict(seams.joints.DEFAULT,amount=0)))
            self.assertEqual(min(done.getchannel("A").crop((10,10,50,30)).tobytes()),255,profile)

    @patch("external.settings",return_value={})
    def test_editor_shows_no_line_between_parts(self,settings):
        import time
        app=open_studio()
        try:
            left=layers.Part("left",Image.new("RGBA",(301,400),"#c08060"),50,50)
            right=layers.Part("right",Image.new("RGBA",(299,400),"#c08060"),351,50)
            app.reset((700,500),[left,right],"test")
            def lowest(image,scale):
                box=[round(v*scale) for v in (70,70,630,430)]
                return min(image.getchannel("A").crop(box).tobytes())
            for scale in (.808,.409,.37):
                self.assertLess(lowest(layers.render(app.size,app.parts,scale),scale),250)
                self.assertEqual(lowest(app.still(scale),scale),255)
            # The closed copy arrives later. The editable parts never change.
            end=time.monotonic()+10
            while not app.sealed_copy and time.monotonic()<end:
                settle()
            self.assertTrue(app.sealed_copy)
            # Timers of the window still run afterwards.
            fired=[]
            app.after(0,fired.append,1)
            while not fired and time.monotonic()<end:
                settle()
            self.assertEqual(fired,[1])
            self.assertEqual([p.image.size for p in app.parts],[(301,400),(299,400)])
            self.assertGreater(app.sealed()[0].image.width,301)
            self.assertEqual(layers.render(app.size,app.sealed()).tobytes(),layers.render(app.size,app.parts).tobytes())
            first=app.sealed_copy
            app.update_selection()
            app.sealed()
            self.assertIs(app.sealed_copy,first)
            app.part.x+=40
            app.sealed()
            self.assertIsNot(app.sealed_copy,first)
            app.seam_base=(app.version,app.parts,"Balanced")
            self.assertIs(app.sealed(),app.parts)
        finally:
            app.shutdown()

    def test_gap_repair_settings(self):
        import seams
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            self.assertIsNone(seams.repair_settings(folder))
            (folder/"character.lms").touch()
            self.assertEqual(seams.repair_settings(folder),seams.joints.DEFAULT)
            (folder/"profile.txt").write_text("Advanced","ascii")
            self.assertIsNone(seams.repair_settings(folder))
            # A person of a two-person motion passes the rig's own layers.
            rest=(64,64),[layers.Part("topwear",Image.new("RGBA",(64,64),"red"))]
            frame=Image.new("RGBA",(256,256),"red")
            frame.paste((0,0,0,0),(128,0,129,256))
            frame.save(folder/"0000.png")
            seams.joints.repair_frames(folder,folder,seams.joints.DEFAULT,"*.png",rest)
            with Image.open(folder/"0000.png") as done:
                self.assertEqual(done.getpixel((128,128)),(255,0,0,255))

    def test_transparent_pixels_take_edge_colour(self):
        image=Image.new("RGBA",(30,10),(0,0,0,0))
        image.paste((200,40,10,255),(0,0,10,10))
        image.putpixel((10,5),(200,40,10,90))
        fixed=layers.bleed(image)
        self.assertEqual(fixed.getpixel((12,5)),(200,40,10,0))
        self.assertEqual(fixed.getpixel((29,0))[:3],(200,40,10))
        self.assertEqual(fixed.getchannel("A").tobytes(),image.getchannel("A").tobytes())
        self.assertEqual(layers.render((30,10),[layers.Part("a",image)]).tobytes(),
                         layers.render((30,10),[layers.Part("a",fixed)]).tobytes())
        with tempfile.TemporaryDirectory() as tmp:
            from psd_tools import PSDImage
            layers.save(Path(tmp)/"a.psd",(30,10),[layers.Part("a",image)])
            layer=next(iter(PSDImage.open(Path(tmp)/"a.psd")))
            red=layer.numpy("color")[5,12-layer.left,0]
            self.assertGreater(red,.5)

    def test_data_folder_name(self):
        """New computers get Image2Live, earlier installations stay where they are. Both scripts agree with the app."""
        import os,subprocess,paths
        batch=(SRC.parent/"install.cmd").read_text("utf8")
        batch="@echo off\n"+batch[batch.index('set "DATA='):batch.index('set "UV_HASH=')]+"echo %UV%\n"
        script=(SRC.parent/"tools"/"shortcut.ps1").read_text("utf8")
        script=script[script.index("$data ="):script.index("$cached =")]+"$cache"
        for made,name in (((),"Image2Live"),(("LayerMotionStudio",),"LayerMotionStudio"),
                          (("Image2Live",),"Image2Live"),(("Image2Live","LayerMotionStudio"),"Image2Live")):
            with tempfile.TemporaryDirectory() as tmp,patch.dict("os.environ",{"LOCALAPPDATA":tmp}):
                for folder in made:
                    (Path(tmp)/folder).mkdir()
                self.assertEqual(paths.home(),Path(tmp)/name)
                check=Path(tmp)/"check.cmd"
                check.write_bytes(batch.replace("\n","\r\n").encode())
                for command,end in ((["cmd","/d","/c",str(check)],"engine/tools/bin/uv.exe"),
                                    (["powershell","-NoProfile","-NonInteractive","-Command",script],"icons")):
                    said=subprocess.run(command,capture_output=True,text=True,env=dict(os.environ)).stdout.strip()
                    self.assertEqual(Path(said),Path(tmp)/name/end)

    def test_the_shortcut_opens_the_version_that_was_added_last(self):
        import os,shutil,subprocess
        script=(SRC.parent/"tools"/"shortcut.ps1").read_text("utf8")
        find='[Environment]::GetFolderPath("DesktopDirectory")'
        self.assertIn(find,script)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            base=Path(tmp)
            (base/"desktop").mkdir()
            script=script.replace(find,"'"+str(base/"desktop")+"'")
            for name in ("v1","v2"):
                for folder in ("tools","src",".venv"):
                    (base/name/folder).mkdir(parents=True)
                shutil.copyfile(SRC/"image2live.ico",base/name/"src"/"image2live.ico")
                (base/name/"start.cmd").touch()
                (base/name/"tools"/"shortcut.ps1").write_text(script,"utf8")
            steps="\n".join(f"& powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File '{base/name/'tools'/'shortcut.ps1'}'\n"
                            f"(New-Object -ComObject WScript.Shell).CreateShortcut('{base/'desktop'/'Image2Live for Live2D.lnk'}').TargetPath"
                            for name in ("v1","v2","v1"))
            said=subprocess.run(["powershell","-NoProfile","-NonInteractive","-Command",steps],capture_output=True,text=True,
                                env=dict(os.environ,LOCALAPPDATA=str(base/"local"))).stdout.split("\n")
            # An older copy that is started again does not take it back.
            self.assertEqual([Path(line.strip()).parent.name for line in said if line.strip()],["v1","v2","v2"])

    def test_install_location(self):
        import paths
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            with patch.object(paths,"APPDATA",base/"app"),patch.object(paths,"POINTER",base/"app"/"location.json"):
                self.assertEqual(paths.chosen(),"")
                self.assertEqual(paths.root(),base/"app")
                self.assertEqual(paths.problem(base/"tools"),"")
                self.assertTrue(paths.problem(base/"도구"))
                self.assertTrue(paths.problem("relative"))
                paths.save(base/"tools")
                self.assertEqual(paths.root(),base/"tools")
                # The launcher alone puts uv here on a new computer.
                (base/"tools"/"engine"/"tools"/"bin").mkdir(parents=True)
                self.assertFalse(paths.installed(base/"tools"))
                (base/"tools"/"psd2live-3.15.0"/"portable").mkdir(parents=True)
                self.assertTrue(paths.installed(base/"tools"))
                paths.save("")
                self.assertEqual(paths.root(),base/"app")
                self.assertGreater(paths.free_space(base/"missing"/"deeper"),0)

    def test_motion_range_preserves_blink(self):
        import seams
        motion={"parameters":{"ParamAngleY":{"default":0}},
                "clip":{"curves":[{"parameter":"ParamAngleY","keys":[{"value":10,"in":[.2,4]}]},
                                  {"parameter":"ParamEyeLOpen","keys":[{"value":1}]}]}}
        seams.attenuate(motion,50)
        a,b=motion["clip"]["curves"]
        self.assertEqual(a["keys"][0],{"value":5,"in":[.2,2]})
        self.assertEqual(b["keys"][0]["value"],1)

    def test_outline_soft_edges(self):
        from creation import limit_outline
        original=Image.new("RGBA",(6,1),"white")
        alpha=Image.new("L",original.size)
        alpha.putdata([0,20,90,128,215,255])
        original.putalpha(alpha)
        parts=[layers.Part("back",Image.new("RGBA",(8,1),"red"),-1,0),
               layers.Part("top",Image.new("RGBA",(6,1),(0,0,0,160)))]
        fixed=limit_outline(original,parts)
        result=layers.render(original.size,fixed)
        self.assertEqual(result.getchannel("A").tobytes(),alpha.tobytes())
        self.assertEqual(fixed[0].image.getpixel((6,0))[3],255)
        self.assertEqual(parts[0].image.getpixel((1,0))[3],255)

    def test_transfer_stack_and_opacity(self):
        from part_editor import transfer
        parts=[layers.Part("lower",Image.new("RGBA",(8,6),"red"),-1,0,True,126),
               layers.Part("upper",Image.new("RGBA",(5,7),"blue"),1,0,True,200)]
        expected=layers.render((10,10),parts)
        for source in (0,1):
            merged,index=transfer(parts,source,Image.new("L",parts[source].image.size,255),1-source,"")
            self.assertEqual(merged[index].name,parts[1-source].name)
            self.assertEqual(layers.render((10,10),merged).tobytes(),expected.tobytes())

    def test_trash_stays_inside_results(self):
        import motion
        with tempfile.TemporaryDirectory() as tmp, patch.object(motion.engine,"BASE",Path(tmp)/"engine"), \
                patch.object(motion,"_recycle",side_effect=lambda p:p.rmdir()) as recycle:
            inside=Path(tmp)/"results"/"rig-a"
            nested=inside/"previews"
            outside=Path(tmp)/"other"
            for folder in (nested,outside):
                folder.mkdir(parents=True)
            self.assertEqual(motion.trash([nested,outside,inside.parent]),[nested,outside,inside.parent])
            recycle.assert_not_called()
            nested.rmdir()
            self.assertEqual(motion.trash([inside]),[])
            recycle.assert_called_once_with(inside.resolve())

    @patch("external.settings",return_value={})
    def test_unsaved_pages_and_eye_clicks(self,settings):
        import panels
        from part_editor import Editor
        app=open_studio()
        try:
            app.reset((80,80),[layers.Part(n,Image.new("RGBA",(80,80),"red")) for n in ("a","b")],"test")
            settle()
            rows=app.list.rows
            eye=rows.width()-21,22
            with patch.object(app,"rename") as rename:
                rows.choose(*eye)
                self.assertFalse(app.parts[-1].visible)
                rows.double(*eye)
                rename.assert_not_called()
                rows.double(60,22)
                rename.assert_called_once()
            self.assertTrue(app.parts[-1].visible)
            self.assertTrue(app.undo_btn.isEnabled())
            editor=Editor(app)
            editor.remember()
            with patch.object(panels,"confirm_leave",return_value=False):
                app.leave()
                self.assertIs(panels.active(app),editor.win)
            with patch.object(panels,"confirm_leave",return_value=True),patch.object(app,"shutdown") as shutdown, \
                    patch.object(app,"discard",return_value=True):
                app.leave()
                self.assertIsNone(panels.active(app))
                shutdown.assert_called_once()
        finally:
            app.shutdown()

    def test_progress_messages(self):
        from activity import measure
        self.assertEqual(measure("1/3  몸 파츠 분리    12/30  ·  40%"),((1,3),"몸 파츠 분리  12/30",40))
        self.assertEqual(measure("1/2  움직임 만들기  ·  30/60")[::2],((1,2),50))
        self.assertEqual(measure("모션 합성  ·  5/20")[::2],(None,25))
        self.assertEqual(measure("A · 인물 단독 AI 파츠 분리   2/3  깊이와 순서 계산"),((2,3),"A · 인물 단독 AI 파츠 분리  깊이와 순서 계산",None))
        self.assertEqual(measure("Live2D 모델 저장 중")[::2],(None,None))
        self.assertIsNone(measure("모션  ·  0/0")[2])

    @patch("external.settings",return_value={})
    def test_progress_over_previews(self,settings):
        import motion_ui
        from unittest.mock import Mock
        app=open_studio()
        errors=[]
        try:
            with patch.object(sys,"excepthook",lambda *e:errors.append(e)):
                app.reset((80,80),[layers.Part(n,Image.new("RGBA",(80,80),"red")) for n in ("a","b")],"test")
                scene=motion_ui.Page(app)
                for host in (app.activity,scene.activity):
                    for size in ((1280,810),(985,650)):
                        app.resize(*size)
                        settle()
                        app.job=Mock(stop_requested=False)
                        scene.busy=True
                        for message in ("1/3  몸 파츠 분리    12/30  ·  40%","준비 중"):
                            host.show("AI 파츠 분리",message)
                            host.shown=host.percent or 0
                            self.assertFalse(host.grab().isNull())
                            self.assertEqual(host.size(),host.view.size())
                            self.assertTrue(host.rect().contains(host.card().toRect()))
                            self.assertTrue(host.card().toRect().contains(host.stop.geometry()))
                        app.job=None
                        host.hide()
                        self.assertFalse(host.isVisible())
                    host.celebrate("완료")
                    host.hide()
                    self.assertTrue(host.isVisible())
                    host.grab()
                    host.since-=5
                    host.refresh()
                    self.assertFalse(host.isVisible())
                # Work that cannot be stopped has no stop button.
                scene.activity.show("저장","GIF 만드는 중")
                self.assertFalse(scene.activity.stop.isVisible())
                scene.busy=False
                scene.activity.hide()
                scene.close()
            self.assertEqual(errors,[])
        finally:
            app.job=None
            app.shutdown()

    @patch("external.settings",return_value={})
    def test_keys_and_prompts(self,settings):
        import panels
        from PySide6.QtCore import QTimer,Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication,QPushButton
        from workspace import prompt
        app=open_studio()
        try:
            app.reset((80,80),[layers.Part(n,Image.new("RGBA",(80,80),"red")) for n in ("a","b")],"test")
            app.toggle()
            QTest.keyClick(app,Qt.Key.Key_Z,Qt.KeyboardModifier.ControlModifier)
            self.assertTrue(app.part.visible)
            QTest.keyClick(app,Qt.Key.Key_Z,Qt.KeyboardModifier.ControlModifier|Qt.KeyboardModifier.ShiftModifier)
            self.assertFalse(app.part.visible)
            def answer(key):
                page=QApplication.activeModalWidget()
                self.assertTrue(page.isWindow())
                self.assertIsNone(panels.active(app))
                settle()
                buttons=page.findChildren(QPushButton)
                self.assertEqual(len(buttons),2)
                for b in buttons:
                    corner=b.mapTo(page,b.rect().bottomRight())
                    self.assertGreater(b.height(),20)
                    self.assertTrue(page.rect().contains(corner))
                QTest.keyClick(page,key)
            QTimer.singleShot(0,lambda:answer(Qt.Key.Key_Escape))
            self.assertIsNone(prompt(app,"t","d","name"))
            def enter():
                from PySide6.QtWidgets import QLineEdit
                page=QApplication.activeModalWidget()
                field=page.findChild(QLineEdit)
                field.setText("")
                QTest.keyClick(field,Qt.Key.Key_Return)
                self.assertTrue(page.isVisible())
                field.setText("new name")
                QTest.keyClick(field,Qt.Key.Key_Return)
            QTimer.singleShot(0,enter)
            self.assertEqual(prompt(app,"t","d","name"),"new name")
            QTimer.singleShot(0,lambda:QApplication.activeModalWidget().close())
            self.assertEqual(panels.ask("t","d",[("yes",1),("no",2)],app,3),3)
            import motion_ui
            for size in ((1280,810),(985,650)):
                app.resize(*size)
                settle()
                scene=motion_ui.Page(app)
                settle()
                self.assertEqual(scene.view.size(),app.canvas.size())
                self.assertEqual(scene.view.mapTo(app,scene.view.rect().topLeft()),
                                 app.canvas.mapTo(app,app.canvas.rect().topLeft()))
                self.assertFalse(app.list.isEnabled())
                scene.close()
                self.assertTrue(app.list.isEnabled())
                import cutout
                review=cutout.Review(app)
                settle()
                self.assertEqual(review.view.size(),app.canvas.size())
                self.assertEqual(review.view.mapTo(app,review.view.rect().topLeft()),
                                 app.canvas.mapTo(app,app.canvas.rect().topLeft()))
                review.leave()
                self.assertTrue(app.list.isEnabled())
        finally:
            app.shutdown()

    def test_themes_stay_readable(self):
        import themes as T
        def level(color):
            parts=[int(color[i:i+2],16)/255 for i in (1,3,5)]
            return sum(w*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for w,v in zip((.2126,.7152,.0722),parts))
        def contrast(a,b):
            a,b=sorted((level(a),level(b)))
            return (b+.05)/(a+.05)
        self.assertEqual(len(T.PALETTES),6)
        self.assertEqual(T.ABOUT.keys(),T.PALETTES.keys())
        for name in T.PALETTES:
            c=T.palette(name)
            for text,back in (("FG","PANEL"),("FG","SOFT"),("DIM","PANEL"),("DIM","SOFT"),("DIM","BG"),("ACC","PANEL"),("ACC","SELECT"),
                              ("MINT","PANEL"),("WARN","PANEL"),("BG","ACC"),("BG","MINT")):
                self.assertGreaterEqual(contrast(c[text],c[back]),4.5,(name,text,back))
        for saved in (*T.RENAMED,"","?"):
            self.assertIn(T.known(saved),T.PALETTES)
        with patch.object(T,"LIGHT",True):
            for color in ("#d7b1ff","#ffcf93","#9ecaff","#ffa6c5","#58d8ee","#f5ac67","#c3a4ff","#93eabe","#8b88a3"):
                self.assertGreaterEqual(contrast(T.tint(color),"#e6e6e9"),4.5,color)

    @patch("external.settings",return_value={})
    def test_theme_cards(self,settings):
        import preferences
        import themes as T
        app=open_studio()
        before=T.current
        try:
            with tempfile.TemporaryDirectory() as tmp,patch.object(T,"FILE",Path(tmp)/"theme.txt"),patch.object(external,"configure"):
                preferences.open_settings(app)
                settle()
                cards=app.preferences.theme_cards
                self.assertEqual([c.chosen for c in cards.values()].count(True),1)
                cards["모노크롬 페이퍼"].click()
                self.assertEqual([k for k,c in cards.items() if c.chosen],["모노크롬 페이퍼"])
                self.assertEqual(T.current,before)
                for card in cards.values():
                    self.assertFalse(card.grab().isNull())
                next(b for b in app.preferences.findChildren(type(app.parts_btn)) if b.text()=="저장").click()
                self.assertEqual(T.current,"모노크롬 페이퍼")
                self.assertTrue(T.LIGHT)
                self.assertEqual(T.FILE.read_text("utf8"),"모노크롬 페이퍼")
                T.apply_theme(app,before)
        finally:
            app.shutdown()

    def test_script_opens_window(self):
        import studio
        from PySide6.QtWidgets import QApplication

        def close_window():
            app=next(w for w in QApplication.topLevelWidgets() if isinstance(w,studio.Studio) and not w.quitting)
            self.assertIn("Image2Live",app.windowTitle())
            app.shutdown()
            return 0

        with patch.object(sys,"excepthook"),patch("external.settings",return_value={}), \
                patch.object(studio.Studio,"show"),patch.object(studio.Studio,"setup"), \
                patch.object(QApplication,"exec",side_effect=close_window) as loop:
            self.assertEqual(studio.main(),0)
            loop.assert_called_once()

    def test_damaged_files_and_turned_photos(self):
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            (tmp/"a.lms").write_bytes(b"broken")
            with zipfile.ZipFile(tmp/"b.lms","w") as z:
                z.writestr("scene.json",'{"size":[5,5],"parts":[{"name":"a"}]}')
            for name in ("a.lms","b.lms"):
                with self.assertRaises(ValueError):
                    layers.read(tmp/name)
            exif=Image.Exif()
            exif[0x112]=6
            Image.new("RGB",(40,20),"red").save(tmp/"photo.jpg",exif=exif)
            size,parts=layers.read(tmp/"photo.jpg")
            self.assertEqual((size,parts[0].image.size),((20,40),(20,40)))

    def test_tools_open_no_console_window(self):
        """The app runs without a console, so every tool needs the flag."""
        import ast
        for path in SRC.glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text("utf8"))):
                if (isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in ("run","Popen")
                        and isinstance(node.func.value,ast.Name) and node.func.value.id=="subprocess"
                        and path.name not in ("external.py","studio.py")):  # Those open programs with a window.
                    self.assertIn("creationflags",[k.arg for k in node.keywords],(path.name,node.lineno))

    def test_workers_do_not_need_the_gui(self):
        import subprocess
        code="import sys;sys.path.insert(0,sys.argv[1]);import director,seams,motion,rigging,part_motion,previews;assert 'PySide6' not in sys.modules"
        subprocess.run([sys.executable,"-c",code,str(SRC)],check=True)

    def test_unhandled_errors_are_shown(self):
        import panels,paths
        with patch("external.settings",return_value={}),tempfile.TemporaryDirectory() as tmp, \
                patch.object(paths,"APPDATA",Path(tmp)):
            app=open_studio()
            try:
                with patch.object(panels,"showerror") as shown:
                    app.report_error(ValueError,ValueError("sample"),None)
                    settle()
                    shown.assert_called_once()
                    self.assertIn("sample",shown.call_args.args[1])
                self.assertIn("sample",(Path(tmp)/"last-error.log").read_text("utf8"))
            finally:
                app.shutdown()

    def test_replay(self):
        import json,zipfile
        from motion import recover,catalog
        from playback import write_clip
        with tempfile.TemporaryDirectory() as tmp:
            node=Path(tmp)
            root=node/"Cubism"
            root.mkdir()
            size=(32,32)
            parts=[layers.Part("eye",Image.new("RGBA",size,"red"))]
            layers.save(node/"character.psd",size,parts)
            (root/"character.model3.json").write_text(json.dumps({"FileReferences":{"Motions":{
                "Blink":[{"File":"blink.motion3.json"}],"Talk":[{"File":"missing.json"}]}}}))
            (root/"blink.motion3.json").write_text(json.dumps({"Curves":[{}],"Meta":{"Duration":1.2}}))
            self.assertEqual(catalog(node),{"blink":1.2})
            with patch("motion.recent",return_value=[node]):
                self.assertEqual(recover(node/"other.lms",size,parts),node)
                parts[0].x+=1
                self.assertIsNone(recover(node/"other.lms",size,parts))
            frames=[]
            for i,color in enumerate(("red","green","blue")):
                frames.append(node/f"frame{i}.png")
                Image.new("RGBA",size,color).save(frames[-1])
            write_clip(node/"one.gif",frames[:1],1.,0)
            with Image.open(node/"one.gif") as gif:
                self.assertEqual(getattr(gif,"n_frames",1),1)
            write_clip(node/"clip.gif",frames,1.2,2)
            with Image.open(node/"clip.gif") as gif:
                self.assertEqual(gif.info["loop"],1)
                self.assertEqual(sum((gif.seek(i) or gif.info["duration"]) for i in range(gif.n_frames)),1200)
            # WebP keeps what is clear, unless there is a background.
            clear=Image.new("RGBA",(900,900))
            clear.paste("red",(300,300,600,600))
            for i,path in enumerate(frames):
                clear.save(path)
                clear=clear.rotate(20)
            for plate,corner in ((None,0),(Image.new("RGBA",(32,32),"blue"),255)):
                write_clip(node/"clip.webp",frames,1.2,2,plate)
                with Image.open(node/"clip.webp") as clip:
                    self.assertEqual((clip.n_frames,clip.info["loop"],clip.size),(3,2,(768,768)))
                    self.assertEqual(sum((clip.seek(i) or clip.load() and clip.info["duration"]) for i in range(3)),1200)
                    self.assertEqual(clip.convert("RGBA").getpixel((2,2))[3],corner)

    def test_roundtrip(self):
        size, parts = layers.demo()
        with tempfile.TemporaryDirectory() as tmp:
            for ext in ("psd", "lms", "png"):
                path = Path(tmp)/("예제."+ext)
                layers.save(path, size, parts)
                canvas, loaded = layers.read(path)
                self.assertEqual(layers.render(size, parts).tobytes(), layers.render(canvas, loaded).tobytes())
                if ext != "png":
                    self.assertEqual([p.name for p in loaded], [p.name for p in parts])
            parts.append(layers.Part("extra",Image.new("RGBA",(32,32),"red")))
            parts[0].visible = False
            parts[-1].opacity = 100
            parts[1].x = -3
            path = Path(tmp)/"edit.psd"
            layers.save(path, size, parts)
            _, loaded = layers.read(path)
            # Other programs show the merged picture.
            from psd_tools import PSDImage
            import numpy as np
            shown = Image.new("RGBA", size, "black")
            shown.alpha_composite(layers.render(size, parts))
            merged = PSDImage.open(path).topil().convert("RGBA")
            self.assertLessEqual(np.abs(np.asarray(merged, int)-np.asarray(shown, int)).max(), 1)
            # Names and places are known without the pixels.
            layers.save(path.with_suffix(".lms"), size, parts)
            for file in (path, path.with_suffix(".lms")):
                canvas, found = layers.read(file)
                self.assertEqual(layers.outline(file), (canvas, [(p.name, p.x, p.y, p.image.size, p.visible, p.opacity) for p in found]))
            self.assertFalse(loaded[0].visible)
            self.assertEqual(loaded[-1].opacity, 100)
            self.assertEqual(loaded[1].x, -3)

    @patch("external.subprocess.Popen")
    def test_external(self, popen):
        with self.assertRaises(ValueError):
            external.launch_editor("")
        popen.assert_not_called()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = root / "tool with spaces.exe"
            exe.touch()
            external.launch_editor(str(exe))
            popen.assert_called_once_with([str(exe)], cwd=root)
            scripts = root/"inference/scripts"
            scripts.mkdir(parents=True)
            for nf4 in (True,False):
                script = scripts/("inference_psd_quantized.py" if nf4 else "inference_psd.py")
                script.touch()
                external.separate(dict(root=tmp,python=str(exe),nf4=nf4),root/"source.png",root)
                args = popen.call_args.args[0]
                self.assertEqual(args[1], str(script))
                self.assertEqual("--group_offload" in args, not nf4)
            external.separate(dict(root=tmp,python=str(exe),managed=True),root/"source.png",root)
            args=popen.call_args.args[0]
            self.assertEqual(args[args.index("--resolution")+1],"1024")
            self.assertEqual(args[args.index("--num_inference_steps")+1],"30")
            self.assertNotIn("--resolution_depth",args)

    def test_ai_flow(self):
        import engine
        import creation
        with tempfile.TemporaryDirectory() as tmp, patch("external.settings",return_value={}):
            app=open_studio()
            try:
                with patch("engine.ready",return_value=False), patch.object(app,"setup") as setup:
                    app.ai()
                    setup.assert_called_once()
                path=Path(tmp)
                size,parts=layers.demo()
                parts.append(layers.Part("irides",Image.new("RGBA",(32,32),"blue")))
                layers.save(path/"input.psd",size,parts)
                (path/"input_depth.psd").write_bytes(b"excluded")
                (path/"run.log").write_text("Running LayerDiff3D (body + head)... 30%|..| 9/30 [test]")
                self.assertIn("9/30",creation.progress(path))
                from types import SimpleNamespace
                app.job=SimpleNamespace(poll=lambda:0)
                app.submitted=app.version
                app.result=path
                with patch.object(app,"rig") as rig:
                    app.poll()
                    rig.assert_called_once_with(path,approved=True)
                self.assertFalse(app.play)
                self.assertFalse(hasattr(app.parts[-1],"motion"))
                self.assertTrue((path/"character.lms").exists())
                app.job=SimpleNamespace(poll=lambda:0)
                with patch("creation.os.startfile") as show:
                    app.poll()
                    show.assert_called_once()
            finally:
                app.shutdown()

    @patch("external.settings",return_value={})
    @patch("external.subprocess.Popen")
    def test_gui(self, popen, settings):
        app = open_studio()
        try:
            self.assertFalse(app.editor.isEnabled())
            self.assertTrue(app.split.isEnabled())
            app.set_opacity(47)
            self.assertEqual(app.part.opacity,120)
            app.move(-1)
            app.toggle()
            self.assertFalse(app.part.visible)
            app.preview()
            app.preview()
            app.undo()
            self.assertTrue(app.part.visible)
            app.redo()
            self.assertFalse(app.part.visible)
            app.reset((80,80),[layers.Part("single",Image.new("RGBA",(80,80),"red"))],"test")
            self.assertFalse(app.frames)
            self.assertFalse(app.gif_button.isEnabled())
            popen.assert_not_called()
        finally:
            app.shutdown()


class RigSettingsTests(unittest.TestCase):
    """Exports and new motions keep the movement range and hood setting of the model."""
    def folder(self,tmp,names=("face",),percent=None):
        folder=Path(tmp)
        parts=[layers.Part(n,Image.new("RGBA",(8,8),"red"),i*8) for i,n in enumerate(names)]
        layers.save(folder/"character.psd",(64,64),parts)
        if percent is not None:
            (folder/"strength.txt").write_text(str(percent),"ascii")
        return folder,folder/"character.psd"

    def test_float_sound_is_turned_into_integers(self):
        import director,panels,struct,wave
        def wav(name,kind,bits,data,rate=8000,extra=b""):
            form=struct.pack("<HHIIHH",kind,1,rate,rate*bits//8,bits//8,bits)+extra
            path=Path(tmp)/name
            path.write_bytes(b"RIFF"+bytes(4)+b"WAVE"+b"LIST"+struct.pack("<I",3)+b"abc\0"+
                             b"fmt "+struct.pack("<I",len(form))+form+b"data"+struct.pack("<I",len(data))+data)
            return path
        with tempfile.TemporaryDirectory() as tmp:
            sound=struct.pack("<4000f",*([0,.5,-2.,float("nan")]*1000))
            real=struct.pack("<HHI",22,32,4)+struct.pack("<H",3)+bytes(14)
            good=[wav("a.wav",3,32,sound),wav("b.wav",0xfffe,32,sound,extra=real)]
            for path in good:
                self.assertEqual(director.float_wav(path,Path(tmp)/"out.wav"),.5)
                with wave.open(str(Path(tmp)/"out.wav"),"rb") as out:
                    self.assertEqual((out.getsampwidth(),out.getframerate(),out.getnframes()),(2,8000,4000))
                    self.assertEqual(struct.unpack("<4h",out.readframes(4)),(0,16383,-32767,0))
            bad=[wav("zero.wav",1,16,bytes(8000),0),wav("law.wav",7,8,bytes(8000)),Path(tmp)/"text.wav",Path(tmp)/"empty.wav"]
            bad[2].write_text("no sound"*9)
            bad[3].touch()
            app=Mock(job=None,rig_version=1,version=1)
            with patch.object(director,"create") as create,patch.object(panels,"showerror") as error,patch("workspace.prompt",return_value=1.):
                for path in good+bad:
                    with patch.object(panels,"open_file",return_value=str(path)):
                        director.direct(app)
                self.assertEqual([c.args[1]["float"] for c in create.call_args_list],[True,True])
                self.assertEqual(["16비트" in c.args[1] for c in error.call_args_list],[True]*4)

    def test_a_stopped_motion_is_not_offered(self):
        import director,json,motion
        with tempfile.TemporaryDirectory() as tmp:
            folder,psd=self.folder(tmp)
            def draw(name,stop=False,**spec):
                job=folder/("motion-"+name)
                (job/"frames").mkdir(parents=True)
                (job/"sequence.json").write_text(json.dumps(dict(mode="preview",clip="c",fps=20,**spec)),"utf8")
                def run(args,**_):
                    if "list" in args:
                        return Mock(stdout=json.dumps(dict(clips=[dict(id="c",name=name)])).encode())
                    Image.new("RGBA",(8,8)).save(job/"frames"/"0.png")
                    if stop:
                        raise KeyboardInterrupt
                with patch.object(director.subprocess,"run",run):
                    try:
                        director.run(folder/"motion.psd2live",job)
                    except KeyboardInterrupt:
                        pass
            draw("whole")
            draw("stopped",True)
            draw("early",frame_count=61)  # From a version that left no mark.
            self.assertEqual([m["name"] for m in motion.own(folder)],["whole"])

    def test_changes_match_the_rig(self):
        import rig_project
        with tempfile.TemporaryDirectory() as tmp:
            folder,psd=self.folder(tmp)
            self.assertEqual(rig_project.changes(folder,psd),{})
            self.assertEqual(rig_project.adjusted(folder,psd),psd)
            folder,psd=self.folder(tmp,("headwear hood","face"),75)
            self.assertEqual(rig_project.changes(folder,psd),
                             dict(headStrength=.75,bodyStrength=.75,seeThroughBrows=False,seeThroughEyes=False))

    def test_project_is_built_once_with_the_settings(self):
        import rig_project
        calls=[]
        class Server:
            def __init__(self,store): pass
            def __enter__(self): return self
            def __exit__(self,*_): pass
            def refresh(self): pass
            def call(self,name,**_):
                return dict(entries=[dict(id="m8",type="eye.see-through",enabled=True),dict(id="m9",type="eye.smile",enabled=True),
                                     dict(id="m14",type="brow.see-through",enabled=False)])
            def edit(self,name,**request):
                calls.append((name,request))
                if name=="project_save_as":
                    Path(request["path"]).write_bytes(b"project")
        with tempfile.TemporaryDirectory() as tmp,patch.object(rig_project,"Server",Server):
            folder,psd=self.folder(tmp,("hood back","face"),55)
            project=rig_project.adjusted(folder,psd)
            self.assertEqual(project,folder/rig_project.NAME)
            self.assertEqual(calls[0][1]["preset"],dict(headStrength=.55,bodyStrength=.55))
            self.assertEqual(calls[1],("modifier_enable",dict(id="m8",enabled=False)))
            self.assertEqual(len(calls),3)
            self.assertEqual(rig_project.adjusted(folder,psd),project)
            self.assertEqual(rig_project.adjusted(folder,project),project)
            self.assertEqual(len(calls),3)
            self.assertEqual(sorted(p.name for p in folder.iterdir()),["adjusted.psd2live","character.psd","strength.txt"])

    def test_export_uses_the_settings_only_when_needed(self):
        import director,json,rig_project
        with tempfile.TemporaryDirectory() as tmp:
            for percent in (100,75):
                folder,psd=self.folder(tmp,percent=percent)
                job=folder/f"motion-{percent}"
                job.mkdir()
                (job/"sequence.json").write_text(json.dumps(dict(mode="export",target="moc3",output=str(folder),settings=dict(physics="true"))),"utf8")
                with patch.object(rig_project,"export") as own,patch.object(director.subprocess,"run") as native:
                    director.run(psd,job)
                self.assertEqual((own.called,native.called),(percent!=100,percent==100))
            self.assertEqual(own.call_args[0][1:3],(dict(headStrength=.75,bodyStrength=.75),"moc3"))


class UndoRigTests(unittest.TestCase):
    def setUp(self):
        import json
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.app=open_studio()
        self.addCleanup(self.app.shutdown)
        parts=[layers.Part(n,Image.new("RGBA",(20,20),c),x,5) for n,c,x in (("face","red",5),("topwear","blue",30))]
        self.app.reset((64,64),parts,"test")
        for name in ("a","b"):
            cubism=self.root/name/"Cubism"
            cubism.mkdir(parents=True)
            (self.root/name/"character.psd").touch()
            (self.root/name/"strength.txt").write_text("55" if name=="b" else "75","ascii")
            (cubism/"idle.json").write_text(json.dumps(dict(Meta=dict(Duration=1),Curves=[1])),"utf8")
            (cubism/"character.model3.json").write_text(json.dumps(dict(FileReferences=dict(Motions=dict(Idle=[dict(File="idle.json")])))),"utf8")

    def connect(self,name):
        with patch.object(self.app,"show_clip"):
            self.app.connect_result(self.root/name)

    def test_undo_returns_to_the_same_model(self):
        app=self.app
        self.connect("a")
        app.toggle()
        self.assertNotEqual(app.rig_version,app.version)
        app.undo()
        self.assertEqual(app.rig_version,app.version)
        app.redo()
        self.assertNotEqual(app.rig_version,app.version)

    def test_a_new_edit_never_takes_an_old_version(self):
        app=self.app
        app.toggle()
        self.connect("a")
        app.undo()
        app.move(-1)
        self.assertNotEqual(app.rig_version,app.version)

    def test_undo_and_redo_switch_between_models(self):
        app=self.app
        app.seam_base=(app.version,list(app.parts),"Simple")
        self.connect("a")
        app.toggle()
        self.connect("b")
        app.undo()
        self.assertEqual((app.completed,app.rig_version,app.motion_percent),(self.root/"a",app.version,75))
        self.assertEqual(app.seam_base[0],app.version)
        app.redo()
        self.assertEqual((app.completed,app.rig_version,app.motion_percent),(self.root/"b",app.version,55))
        # A deleted model has to be built again.
        (self.root/"a"/"character.psd").unlink()
        app.undo()
        self.assertNotEqual(app.rig_version,app.version)


def figure(hips=False,arms=((14,30,20,60),(44,30,50,60)),bottom=95,shoes=True):
    """A plain body, 64 x 100. The arms and the legs are one layer each."""
    from PIL import ImageDraw
    def part(name,*boxes):
        image=Image.new("RGBA",(64,100))
        for b in boxes:
            ImageDraw.Draw(image).rectangle((b[0],b[1],b[2]-1,b[3]-1),fill="red")
        return layers.Part(name,image)
    legs=[(24,50,31,bottom),(33,50,40,bottom)]+([(24,50,40,60)] if hips else [])
    return (64,100),[part("legwear",*legs),*([part("footwear",(23,bottom-3,31,bottom+1),(33,bottom-3,41,bottom+1))] if shoes else []),
                     part("topwear",(22,28,42,56)),part("handwear",*arms),part("face",(24,8,40,26))]


class PreviewTests(unittest.TestCase):
    """Motions are drawn in the background, the one someone waits for first."""
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.size,self.parts=(64,64),[layers.Part(n,Image.new("RGBA",(20,20),c),x,5) for n,c,x in (("face","red",5),("topwear","blue",30))]
        for name in ("character.psd","character.lms"):
            layers.save(self.root/name,self.size,self.parts)

    def folder(self,key):
        return self.root/"previews"/key

    def frames(self,folder):
        folder.mkdir(parents=True,exist_ok=True)
        for i in range(3):
            Image.new("RGBA",(16,16),"red").save(folder/f"character_{i}.png")

    def test_a_motion_is_found_after_its_work_was_moved(self):
        import json,motion,motion_lab
        old,new=self.root/"old"/"work",self.root/"new"/"work"
        for name in ("motion-a","motion-b"):
            (old/name).mkdir(parents=True)
        for file in ("motion-a/motion.psd2live","body.psd2live"):
            (old/file).write_bytes(b"x")
        (old/"motion-a/selected.json").write_text(json.dumps(dict(clip="c",name="Audio Lip Sync",project=str(old/"motion-a/motion.psd2live"))),"utf8")
        (old/"motion-a/sequence.json").write_text(json.dumps(dict(wav="C:"+"/x/인사말.wav",fps=2)),"utf8")
        new.parent.mkdir()
        old.rename(new)
        def found(folder):
            return motion_lab.project(Mock(clip="custom",custom_folder=new/folder,completed=new))[0]
        self.assertEqual(found("motion-a"),new/"motion-a/motion.psd2live")
        # A motion may also play one of another project.
        for project in ("motion-a/motion.psd2live","body.psd2live"):
            (new/"motion-b/selected.json").write_text(json.dumps(dict(clip="c",name="n",project=str(old/project))),"utf8")
            self.assertEqual(found("motion-b"),new/project)
        # A voice has the name of its file everywhere.
        self.assertEqual(motion.title(new/"motion-a"),"인사말")

    def test_seams_that_cannot_be_closed_are_left(self):
        import seams,sys,time
        app=open_studio()
        self.addCleanup(app.shutdown)
        errors=[]
        with patch.object(seams,"seal",side_effect=MemoryError) as seal,patch.object(sys,"excepthook",lambda *a:errors.append(a[0])):
            app.reset(self.size,self.parts,"test")
            until(lambda:seal.called and not app.sealing)
            for _ in range(3):
                app.draw()
                end=time.monotonic()+.25
                until(lambda:time.monotonic()>end)
            self.assertEqual((seal.call_count,errors),(1,[]))
        app.record()
        app.parts[0].x+=3
        app.touch()
        app.draw()
        until(lambda:app.sealed_copy and app.same(app.sealed_copy[0]))  # An edit tries again.

    def test_review_zoom_compare_step_and_saved_timing(self):
        import gallery,paths
        from types import SimpleNamespace
        app=open_studio()
        self.addCleanup(app.shutdown)
        folder=self.root/"results"/"first"
        self.frames(folder)
        frames=sorted(folder.glob("*.png"))
        Image.new("RGBA",(16,16),"blue").save(frames[1])
        app.reset(self.size,self.parts+[layers.Part("mouth",Image.new("RGBA",(8,5),"black"),25,20)],"test")
        app.completed=folder
        app.rig_version=app.version
        app.available={"wink":3,"talk":6}
        app.rig_note=""
        app.workflow()
        with patch.object(paths,"ROOT",self.root):
            app.use_clip("wink",frames)
            app.seek(0)
            view=app.inspector
            view.step(1)
            self.assertEqual(app.phase,.5)
            view.focus_on("mouth")
            self.assertEqual(app.part.name,"mouth")
            self.assertGreater(view.zoom,1)
            view.hold(True)
            self.assertEqual(app.clip_image(16,16).getpixel((8,8))[:3],(255,0,0))
            view.hold(False)
            self.assertEqual(app.clip_image(16,16).getpixel((8,8))[:3],(0,0,255))
            dest=self.root/"selected.png"
            with patch("studio.mb.save_file",return_value=str(dest)):
                app.export("frame")
            with Image.open(dest) as result:
                self.assertEqual(result.size,(16,16))
                self.assertEqual(result.getpixel((0,0))[:3],(0,0,255))
            view.step(5)
            self.assertEqual(app.phase,1)
            point=SimpleNamespace(x=50,y=50)
            app.start_drag(point)
            app.drag(SimpleNamespace(x=90,y=120))
            app.end_drag(SimpleNamespace(x=90,y=120))
            self.assertFalse(app.play)
            self.assertEqual(app.clip,"wink")
            app.gallery.seconds.setValue(2.5)
            app.gallery.repeat.setValue(3)
            app.gallery.timing()
            self.assertEqual(gallery.playback_settings(folder),("wink",{"wink":(2.5,3)}))
            app.edit_view()
            app.use_clip("talk",frames)
            self.assertEqual((app.duration,app.repeat),(6,1))
            app.edit_view()
            app.use_clip("wink",frames)
            self.assertEqual((app.duration,app.repeat),(2.5,3))
            app.reset(self.size,self.parts,"other")
            self.assertEqual(view.zoom,1)
            self.assertTrue(view.bar.isHidden())

    def worker(self,shared=(),alone=()):
        """Run the worker with a stand-in for PSD2Live that fails for some motions. Returns it and what it drew."""
        import contextlib,previews,threading
        drawn=[]
        def draw(way,clip,folder,bad):
            if clip in bad:
                raise RuntimeError("cannot draw "+clip)
            drawn.append((way,clip))
            self.frames(Path(folder))
        @contextlib.contextmanager
        def server(store):
            yield Mock()
        for target,name,value in ((previews.rig_project,"Server",server),(previews.limbs,"begin",Mock()),
                (previews.Previews,"bring",lambda _,server,keys,hood:set(keys)),
                (previews.limbs,"export",lambda server,target,folder,clip,**_:draw("shared",clip.lower(),folder,shared)),
                (previews.seams,"render",lambda source,key,folder,percent,fps:draw("alone",key,folder,alone))):
            patcher=patch.object(target,name,value)
            patcher.start()
            self.addCleanup(patcher.stop)
        work=previews.Previews(self.root)
        work.take(dict(draw=[[k,str(self.root/"character.psd"),str(self.folder(k))] for k in ("idle","nod","shake")],now=str(self.folder("nod"))))
        thread=threading.Thread(target=work.run,daemon=True)
        thread.start()
        until(lambda:all(any((self.folder(k)/m).is_file() for m in ("complete","failed")) for k in ("idle","nod","shake")))
        return work,thread,drawn

    def test_the_wanted_motion_comes_first_and_unwatched_ones_go(self):
        import previews
        work,thread,drawn=self.worker()
        self.assertEqual(drawn,[("shared","nod"),("shared","idle"),("shared","shake")])
        self.assertEqual(len(previews.finished(self.folder("nod"))),3)
        # A finished motion is not drawn again.
        work.take(dict(draw=[["nod",str(self.root/"character.psd"),str(self.folder("nod"))]]))
        self.assertFalse(work.waiting)
        (self.folder("nod")/previews.UNSEEN).unlink()  # Someone has watched it.
        work.listen([])
        thread.join(10)
        self.assertFalse(thread.is_alive())
        self.assertEqual([len(previews.finished(self.folder(k))) for k in ("idle","nod","shake")],[0,3,0])
        self.assertFalse(list(self.folder("idle").iterdir()))

    def test_motions_are_drawn_one_by_one_when_the_server_fails(self):
        work,thread,drawn=self.worker(shared=("idle",),alone=("shake",))
        self.assertEqual(drawn,[("shared","nod"),("alone","idle")])
        self.assertTrue((self.folder("shake")/"failed").is_file())
        self.assertFalse((self.folder("shake")/"complete").exists())
        work.listen([])
        thread.join(10)
        self.assertFalse(thread.is_alive())

    def test_the_window_plays_a_motion_as_soon_as_it_is_drawn(self):
        import json,playback
        cubism=self.root/"Cubism"
        cubism.mkdir()
        (cubism/"m.json").write_text(json.dumps(dict(Meta=dict(Duration=1),Curves=[1])),"utf8")
        (cubism/"character.model3.json").write_text(json.dumps(dict(FileReferences=dict(Motions={k:[dict(File="m.json")] for k in ("Idle","Nod")}))),"utf8")
        orders=[]
        class Drawing:
            def __init__(self,root):
                self.root,self.proc=root,Mock(stop_requested=False,**{"poll.return_value":None})
            def tell(self,jobs,now=None,more=False):
                orders.append(([k for k,_,_ in jobs],now,more))
            def close(self):
                orders.append("closed")
        app=open_studio()
        self.addCleanup(app.shutdown)
        app.reset(self.size,self.parts,"test")
        with patch.object(playback,"Drawing",Drawing),patch.object(playback.rigging,"ready",return_value=True):
            # The first motions start while the model is still being finished.
            app.rig_folder,app.pending_version,app.requested_clip=self.root,app.version,"nod"
            until(lambda:app.preview_ahead() or app.drawing)
            keys,nod,more=orders.pop()
            self.assertEqual((keys,more),(["nod","idle","shake"],True))
            app.connect_result(self.root)
            keys,idle,more=orders.pop()
            self.assertEqual((keys,more,app.clip),(["idle","nod"],False,None))
            for folder in (idle,nod):
                self.frames(folder)
                (folder/"unseen").touch()
            settle()
            self.assertIsNone(app.clip)  # Frames may still be missing.
            (idle/"complete").touch()
            until(lambda:app.clip)
            self.assertEqual((app.clip,len(app.frames),app.job),("idle",3,None))
            self.assertFalse((idle/"unseen").exists())
            (nod/"failed").touch()
            app.show_clip("nod")
            self.assertFalse((nod/"failed").exists())  # Another try.
            (nod/"failed").touch()
            until(lambda:not app.job)
            self.assertIn("미리보기 생성 실패",app.status.full)
            (nod/"complete").touch()
            app.show_clip("nod")
            self.assertEqual((app.clip,app.job),("nod",None))
            app.reset(self.size,self.parts,"another")
            self.assertEqual(orders[-1],"closed")

    def test_pictures_and_projects_open_as_they_were_saved(self):
        # Pillow alone turns all but the darkest 16-bit greys white.
        grey=np.array([[0,64*257,128*257,65535]],np.uint16)
        Image.fromarray(grey).save(self.root/"grey.png")
        size,(part,)=layers.read(self.root/"grey.png")
        self.assertEqual((size,np.asarray(part.image)[0].tolist()),((4,1),[[v,v,v,255] for v in (0,64,128,255)]))
        # Only the canvas is large here. It was saved but refused afterwards.
        layers.save(self.root/"large.lms",(8192,8192),self.parts)
        self.assertEqual(layers.read(self.root/"large.lms")[0],(8192,8192))
        with patch.object(Image,"MAX_IMAGE_PIXELS",1),self.assertRaisesRegex(OSError,"너무 커서"):
            layers.read(self.root/"grey.png")

    def test_saving_keeps_the_window_alive(self):
        import time
        from PySide6.QtCore import QTimer
        import studio
        app=open_studio()
        self.addCleanup(app.shutdown)
        app.reset(self.size,self.parts,"test")
        app.dirty=True
        ticks,shown=[],[]
        timer=QTimer()
        timer.timeout.connect(lambda:(ticks.append(1),shown.append(app.activity.active)))
        timer.start(10)
        write=app.write_file
        def slow(*args):
            time.sleep(.6)
            write(*args)
        target=self.root/"saved.lms"
        with patch.object(studio.mb,"save_file",return_value=str(target)),patch.object(app,"write_file",slow):
            app.export("lms")
            self.assertGreater(len(ticks),10)
            self.assertTrue(any(shown))
            self.assertEqual((app.dirty,app.project,app.saving,app.activity.active),(False,target,None,False))
            self.assertEqual(layers.read(target)[0],self.size)
        # Another picture that arrives meanwhile does not take over this file.
        app.dirty=True
        def replaced(*args):
            app.version+=1
        with patch.object(studio.mb,"save_file",return_value=str(self.root/"other.lms")),patch.object(app,"write_file",replaced):
            app.export("lms")
        self.assertEqual((app.dirty,app.project),(True,target))
        with patch.object(studio.mb,"save_file",return_value=str(target)),patch.object(studio.mb,"showerror") as error, \
                patch.object(app,"write_file",side_effect=OSError("full")):
            app.export("lms")
        self.assertEqual((error.call_count,app.dirty,app.saving),(1,True,None))
        # A file that could not be opened again is not written.
        with patch.object(layers,"LIMIT",1),patch.object(studio.mb,"showwarning") as warning,patch.object(studio.mb,"save_file") as ask:
            app.export("lms")
        self.assertEqual((warning.call_count,ask.call_count),(1,0))

    def test_playback_stops_when_its_frames_are_gone(self):
        app=open_studio()
        self.addCleanup(app.shutdown)
        app.reset(self.size,self.parts,"test")
        frames=[]
        for i in range(4):
            frames.append(self.root/f"character_{i:04d}.png")
            Image.new("RGBA",self.size,"red").save(frames[-1])
        app.available,app.rig_note={"idle":.4},""
        app.use_clip("idle",frames)
        app.repeat=0
        self.assertTrue(app.play)
        for path in frames:
            path.unlink()
        until(lambda:not app.play)
        self.assertEqual((app.frames,app.clip),((),None))
        self.assertIn("미리보기",app.player.text())
        self.assertIn("재생을 멈췄어요",app.status.full)
        app.draw()

    def test_slow_work_leaves_the_window_alive(self):
        import time
        from activity import stop_job
        from PySide6.QtCore import QTimer
        app=open_studio()
        self.addCleanup(app.shutdown)
        ticks=[]
        timer=QTimer()
        timer.timeout.connect(lambda:ticks.append(1))
        timer.start(10)
        self.assertEqual(app.aside("a","b",lambda:time.sleep(.2) or 5),5)
        self.assertGreater(len(ticks),4)
        with self.assertRaises(ValueError):
            app.aside("a","b",lambda:int("x"))
        app.after(40,lambda:stop_job(app,app.job,app.note))
        self.assertIsNone(app.aside("a","b",lambda:time.sleep(.2) or 5))
        self.assertIsNone(app.job)
        # Another picture in the meantime calls the model off.
        app.reset(self.size,self.parts,"test")
        with patch("creation.rigging.ready",return_value=True),patch("creation.rigging.start") as start, \
                patch.object(app,"write_model",side_effect=lambda folder:time.sleep(.2) or self.root):
            app.after(40,app.reset,self.size,self.parts,"other")
            app.rig()
            start.assert_not_called()

    def test_parts_wait_for_the_work_on_them(self):
        app=open_studio()
        self.addCleanup(app.shutdown)
        app.reset(self.size,[layers.Part(n,Image.new("RGBA",self.size,"red")) for n in ("a","b")],"test")
        app.toggle()
        app.job=Mock(stop_requested=False)
        version,rows=app.version,app.arrangement()
        with patch("studio.prompt") as ask,patch("studio.mb.open_file") as add:
            for action in (app.toggle,app.undo,app.redo,app.remove,app.rename,app.effect_menu,lambda:app.move(-1),
                           lambda:app.load(True),lambda:app.list.rows.choose(app.list.rows.width()-10,20)):
                app.note("")
                action()
                self.assertIn("작업이 끝난 뒤",app.status.full)
            self.assertFalse(ask.called or add.called)
        self.assertEqual((app.version,app.arrangement()),(version,rows))
        # An install does not touch the parts, and neither does the work on an earlier picture.
        app.installing="full"
        app.toggle()
        self.assertNotEqual(app.version,version)
        app.installing=False
        app.reset(self.size,self.parts,"other")
        version=app.version
        app.toggle()
        self.assertNotEqual(app.version,version)
        app.job=None

    def test_pictures_are_dropped_or_pasted_into_the_window(self):
        from PySide6 import QtCore,QtGui
        app=open_studio()
        self.addCleanup(app.shutdown)
        app.folder=self.root
        picture,text=self.root/"고양이.png",self.root/"a.txt"
        Image.new("RGBA",(40,30),"red").save(picture)
        text.write_text("x")
        def carry(*paths):
            data=QtCore.QMimeData()
            data.setUrls([QtCore.QUrl.fromLocalFile(str(p)) for p in paths])
            return data
        def drag(data,handler=app.dropEvent):
            event=Mock(mimeData=lambda:data)
            handler(event)
            settle()
            return event.acceptProposedAction.called
        before=app.parts
        self.assertTrue(app.acceptDrops())
        self.assertFalse(drag(carry(text),app.dragEnterEvent))
        self.assertFalse(drag(carry(text)))
        self.assertIs(app.parts,before)
        self.assertTrue(drag(carry(text,picture),app.dragEnterEvent))
        self.assertTrue(drag(carry(text,picture)))
        self.assertEqual((app.size,app.origin),((40,30),picture))
        # What browsers save.
        for name,kind in (("a.jfif","JPEG"),("a.avif","AVIF"),("a.gif","GIF"),("a.bmp","BMP")):
            Image.new("RGB",(20,10),"red").save(self.root/name,kind)
            self.assertTrue(drag(carry(self.root/name)),name)
            self.assertEqual((app.size,app.origin.name),((20,10),name))
        # An open page is left first.
        app.history()
        app.reset((8,8),[layers.Part("a",Image.new("RGBA",(8,8),"red"))],"a")
        drag(carry(picture))
        self.assertEqual((app.size,app.tool_pages),((40,30),[]))
        image=QtCore.QMimeData()
        shot=QtGui.QImage(50,60,QtGui.QImage.Format.Format_ARGB32)
        shot.fill(0x80ff0000)
        image.setImageData(shot)
        for data,size in ((image,(50,60)),(carry(picture),(40,30)),(QtCore.QMimeData(),(40,30))):
            with patch("studio.Q.QApplication.clipboard",return_value=Mock(mimeData=lambda data=data:data)):
                app.paste()
            self.assertEqual((app.size,app.folder),(size,self.root))
            if data is image:
                self.assertEqual((app.source.name,app.parts[0].image.getpixel((3,3))),("붙여넣은 그림.png",(255,0,0,128)))
        self.assertIn("복사한 그림이 없어요",app.status.full)

    def test_failed_files_are_explained(self):
        import cutout,external,json,zipfile
        app=open_studio()
        self.addCleanup(app.shutdown)
        # A damaged background does not take the parts along.
        path=self.root/"damaged.lms"
        layers.save(path,self.size,self.parts,Image.new("RGBA",self.size,"blue"))
        with zipfile.ZipFile(path) as z:
            rows={n:z.read(n) for n in z.namelist()}
        with zipfile.ZipFile(path,"w") as z:
            for name,data in rows.items():
                z.writestr(name,data[:len(data)//2] if name=="background.png" else data)
        with patch("studio.mb.showwarning") as warning:
            app.load(path=path)
        self.assertEqual((warning.call_count,len(app.parts),app.plate),(1,len(self.parts),None))
        # GIF, PNG and a result folder that is gone.
        frame=self.root/"frame.png"
        Image.new("RGBA",self.size).save(frame)
        app.frames,app.clip,app.clip_fps=(frame,),"parts",20
        with patch("studio.mb.save_file",return_value=str(self.root/"a.gif")),patch("studio.mb.showerror") as error, \
                patch("studio.write_clip",side_effect=OSError("full")):
            app.export("gif")
            until(lambda:not app.saving)
        self.assertEqual(error.call_args.args[0],"저장하지 못했어요")
        app.frames,app.clip=(),None
        page=cutout.Review(app)
        for name,shown in (("a.jpg","showwarning"),("missing/a.png","showerror")):
            with patch.object(cutout.messagebox,"save_file",return_value=str(self.root/name)),patch.object(cutout.messagebox,shown) as told:
                page.export()
            self.assertEqual((told.call_count,page.busy,app.job),(1,False,None))
        with patch.object(cutout.messagebox,"save_file",return_value=str(self.root/"a.png")):
            page.export()
        self.assertIn("저장했어요",page.note.text())
        with Image.open(self.root/"a.png") as im:
            self.assertEqual(im.size,self.size)
        page.close()
        app.completed=self.root/"gone"
        with patch("studio.os.startfile",side_effect=FileNotFoundError):
            app.open_result()
        self.assertIn("결과 폴더를 열 수 없어요",app.status.full)
        app.completed=None
        # A program that is gone.
        app.configs=dict(app.configs,editor=str(self.root/"gone.exe"))
        with patch("studio.mb.showerror") as error:
            app.launch()
        self.assertIn("PSD2Live 실행 파일",error.call_args.args[1])
        # Damaged pictures raise other errors than files that are missing.
        for kind in ("PNG","GIF","WEBP","BMP"):
            path=self.root/("half."+kind.lower())
            Image.effect_noise((64,64),90).convert("RGB").save(path,kind)
            path.write_bytes(path.read_bytes()[:60])
            with self.assertRaises(OSError):
                layers.picture(path)
        with patch.object(layers.Image,"open",side_effect=SyntaxError("broken PNG file")),self.assertRaises(OSError):
            layers.picture(path)
        # A settings file with something else in it.
        config=self.root/"tools.json"
        with patch.object(external,"CONFIG",config):
            for text,value in (("[1]",{}),("{",{}),('{"nf4":false}',dict(nf4=False))):
                config.write_text(text,"utf8")
                self.assertEqual(external.settings(),value)
            config.write_text(json.dumps(dict(backdrop=5)),"utf8")
            other=open_studio()
            self.addCleanup(other.shutdown)
            self.assertEqual(other.backdrop,0)

    def test_settings_are_prepared_beside_the_window(self):
        import panels,seams,threading
        app=open_studio()
        self.addCleanup(app.shutdown)
        def press():
            seams.options(app)
            next(b for b in panels.active(app).findChildren(type(app.quick)) if b.text()=="정리하고 다시 리깅").click()
        parts=[layers.Part(n,Image.new("RGBA",(40,40),c),x,10) for n,c,x in (("topwear","red",0),("face","blue",20))]
        app.reset((64,64),parts,"test")
        threads=[]
        work=seams.prepare
        def noted(*args):
            threads.append(threading.current_thread())
            return work(*args)
        with patch.object(app,"rig") as rig:
            with patch.object(seams,"prepare",noted):
                press()
            self.assertNotEqual(threads,[threading.main_thread()])
            self.assertEqual((len(threads),rig.call_count,len(app.past),app.dirty),(1,1,1,True))
            # Another picture in the meantime keeps its parts.
            def replaced(*args):
                app.version+=1
                return work(*args)
            with patch.object(seams,"prepare",replaced):
                press()
            self.assertEqual((rig.call_count,len(app.past),app.job),(1,1,None))

    def test_frames_have_the_name_the_window_looks_for(self):
        """A hood is drawn from a project, and its frames were named after that."""
        import json,seams
        def run(args,**_):
            args=[str(a) for a in args]
            made.append(args)
            if "save-template" in args:
                Path(args[args.index("save-template")+3]).write_text(json.dumps(dict(clip=dict(name="Nod",curves=[]),parameters={})),"utf8")
        for percent in (100,75):
            made=[]
            with patch("rig_project.adjusted",return_value=self.root/"adjusted.psd2live"),patch.object(seams.subprocess,"run",run):
                seams.render(self.root/"character.psd","nod",self.root/"frames",percent,20)
            self.assertEqual(made[-1][made[-1].index("--name")+1],"character")

    def test_every_frame_loses_its_gaps(self):
        import joints
        layers.save(self.root/"character.lms",(64,64),[layers.Part("topwear",Image.new("RGBA",(64,64),"red"))])
        for i in range(6):
            image=Image.new("RGBA",(64,64),"red")
            if i%2:
                image.paste((0,0,0,0),(30,0,31,64))
            image.save(self.root/f"character_{i}.png")
        whole=(self.root/"character_0.png").read_bytes()
        joints.repair_frames(self.root,self.root,joints.DEFAULT)
        for i in range(6):
            with Image.open(self.root/f"character_{i}.png") as im:
                self.assertEqual(im.getpixel((30,32)),(255,0,0,255))
        self.assertEqual((self.root/"character_0.png").read_bytes(),whole)


class MouthTests(unittest.TestCase):
    def face(self,draw):
        from PIL import ImageDraw
        image=Image.new("RGBA",(60,30))
        draw(ImageDraw.Draw(image))
        return [layers.Part("face",Image.new("RGBA",(100,100),"white")),layers.Part("mouth",image,20,60)]

    def test_a_drawn_smile_stays_and_an_open_mouth_is_added(self):
        import mouth
        parts=self.face(lambda d:d.arc((5,-20,55,15),30,150,fill="#803030",width=2))
        done=layers.rig_parts(parts)
        self.assertEqual([p.name for p in done],["face",mouth.OPEN,mouth.SHUT])
        self.assertIs(done[2].image,parts[1].image)
        self.assertEqual((done[2].x,done[2].y),(20,60))
        wide=done[1]
        self.assertAlmostEqual(wide.x+wide.image.width/2,50,delta=3)
        self.assertGreater(wide.image.height,12)
        self.assertLess(wide.image.width,50)
        # Named layers of the user are left alone.
        self.assertIs(mouth.pair(done),done)

    def test_padded_smile_needs_opaque_face(self):
        import mouth
        parts=self.face(lambda d:d.line((7,12,30,18,53,12),fill="#803030",width=2))
        skin=Image.new("RGBA",parts[1].image.size,"#ffe3d9")
        skin.alpha_composite(parts[1].image)
        parts[1].image=skin
        result=mouth.pair(parts)
        self.assertEqual([p.name for p in result],["face",mouth.OPEN,mouth.SHUT])
        self.assertLess(result[-1].image.height,skin.height)
        parts[0].image.putpixel((40,75),(0,0,0,0))
        self.assertIs(mouth.pair(parts),parts)

    def test_other_mouths_stay_one_layer(self):
        import mouth
        for draw in (lambda d:d.ellipse((10,2,50,28),fill="#803030"),lambda d:None,lambda d:d.line((5,2,55,28,5,28),fill="#803030",width=2)):
            parts=self.face(draw)
            self.assertIs(mouth.pair(parts),parts)
        faint=self.face(lambda d:d.line((5,10,55,10),fill=(128,48,48,90),width=2))
        self.assertIs(mouth.pair(faint),faint)


class QualityTests(unittest.TestCase):
    def test_a_head_at_the_top_edge_gets_room(self):
        import creation
        from PIL import ImageDraw
        image=Image.new("RGBA",(800,1200))
        ImageDraw.Draw(image).ellipse((200,0,600,500),fill="red")
        self.assertEqual(creation.headroom(image),72)
        # A hat the picture cuts off keeps its cut at the edge, also below a soft first row.
        cut=image.crop((0,60,800,1200))
        self.assertEqual(creation.headroom(cut),0)
        cut.paste((255,0,0,90),(300,0,500,1))
        self.assertEqual(creation.headroom(cut),0)
        low=Image.new("RGBA",(200,300))
        low.paste("red",(50,30,150,300))
        self.assertEqual(creation.headroom(low),0)
        # A picture with its background stays as it is.
        self.assertEqual(creation.headroom(Image.new("RGBA",(200,300),"red")),0)

    def test_separation_starts_with_the_raised_picture(self):
        import creation,studio
        with tempfile.TemporaryDirectory() as tmp:
            image=Image.new("RGBA",(200,300))
            image.paste("red",(50,6,150,300))
            image.paste("red",(96,0,104,6))
            hat=Image.new("L",(200,300))
            hat.paste(255,(50,0,150,40))
            for plate,height in ((None,318),(Image.new("RGBA",(200,300),"blue"),300)):
                app=Mock(job=None,managed=True,custom=False,profile="Balanced",motion_percent=100,aside=lambda title,text,work:work())
                with patch.object(creation.engine,"BASE",Path(tmp)/"engine"),patch.object(creation.engine,"config",return_value={}),\
                     patch.object(creation.external,"separate") as start:
                    studio.Studio.start_separation(app,image,plate,hat,False)
                start.assert_called_once()
                for name in ("input.png","accessory.png"):
                    with Image.open(app.result/name) as saved:
                        self.assertEqual(saved.size,(200,height))
                with Image.open(app.result/"input.png") as saved:
                    self.assertEqual(saved.getchannel("A").getbbox(),(50,height-300,150,height))

    def test_hair_does_not_grow_below_the_collar_of_a_hood(self):
        import seams
        hair=layers.Part("back hair",Image.new("RGBA",(60,50),"blue"),20,10)
        body=layers.Part("topwear",Image.new("RGBA",(100,60),"white"),0,40)
        def bottom(parts):
            p=next(p for p in seams.pad_hidden((1024,1024),parts,20) if p.name=="back hair")
            return p.y+p.image.height
        hood=layers.Part("hood back",Image.new("RGBA",(100,60),"orange"))
        self.assertEqual(bottom([hair,body]),80)
        self.assertLessEqual(bottom([hood,hair,body]),62)

    def test_a_hood_with_an_empty_inside_follows_the_head(self):
        import creation
        from PIL import ImageDraw
        size=(400,400)
        def part(name,color,*boxes,hole=None):
            image=Image.new("RGBA",size)
            draw=ImageDraw.Draw(image)
            for box in boxes:
                draw.rectangle(box,fill=color)
            if hole:
                draw.rectangle(hole,fill=(0,0,0,0))
            l,t,r,b=image.getbbox()
            return layers.Part(name,image.crop((l,t,r,b)),l,t)
        rest=[part("back hair","blue",(120,70,280,230)),part("neck","pink",(180,200,220,260))]
        face=part("face","pink",(140,100,260,220))
        hooded=part("topwear","orange",(90,30,310,240),(60,240,340,399),hole=(115,65,285,239))
        parts=[*rest,hooded,face]
        done=creation.split_hood(layers.render(size,parts),parts)
        self.assertEqual([p.name for p in done],["hood back","back hair","neck","topwear","face"])
        self.assertLess(done[0].y,face.y)
        self.assertAlmostEqual(done[3].y,240,delta=12)
        self.assertEqual(done[3].y+done[3].image.height,400)
        # The separation may paint the opening grey, and put the neck in front.
        picture=layers.render(size,parts)
        grey=Image.new("RGBA",size)
        grey.paste((144,157,170,255),(115,65,286,240))
        grey.alpha_composite(hooded.image,(hooded.x,hooded.y))
        filled=layers.Part("topwear",grey.crop(grey.getbbox()),*grey.getbbox()[:2])
        for parts,names in (([*rest,filled,face],["hood back","back hair","neck","topwear","face"]),
                            ([rest[0],filled,rest[1],face],["hood back","back hair","topwear","neck","face"])):
            done=creation.split_hood(picture,parts)
            self.assertEqual([p.name for p in done],names)
            hood=layers.render(size,done[:1])
            self.assertEqual(hood.getpixel((200,150))[3],0)
            self.assertEqual(hood.getpixel((200,50)),(255,165,0,255))
        # A lining that the picture shows beside the hair stays.
        parts=[*rest,filled,face]
        self.assertIs(creation.open_hood(layers.render(size,[filled,*rest,face]),parts,2,3),filled)
        # A shirt stays whole, also with an arm raised beside the head.
        for boxes in (((60,240,340,399),),((60,240,340,399),(60,30,110,260))):
            parts=[*rest,part("topwear","orange",*boxes),face]
            self.assertIs(creation.split_hood(layers.render(size,parts),parts),parts)

    def test_previews_bind_the_irises_and_keep_the_strength_in_the_motion(self):
        """Drawn from the finished project, irises were clipped in a blink and hats slid on the head."""
        import playback
        size=(120,80)
        def pair(name,color,*boxes):
            image=Image.new("RGBA",size)
            for box in boxes:
                image.paste(color,box)
            return layers.Part(name,image)
        parts=[pair("face","pink",(5,5,115,75)),pair("eyewhite","white",(12,20,42,50),(78,20,108,50)),
               pair("irides","blue",(18,21,36,49),(84,21,102,49)),pair("eyelash","black",(10,15,44,20),(76,15,110,20))]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"rig-source").mkdir()
            layers.save(root/"character.psd",size,parts)
            layers.save(root/"rig-source"/"character.psd",size,layers.rig_parts(parts))
            (root/"body.psd2live").touch()
            app=Mock(completed=root,size=size)
            app.rigged.return_value=parts
            app.write_file=lambda path,size,parts,plate=None:layers.save(path,size,parts)
            for key in ("idle","blink","talk"):
                source,frames=playback.preview_source(app,key)
                self.assertEqual(source.name,"character.psd")
                self.assertTrue(source.parent.name.endswith("-stable-eyes"))
                self.assertEqual(frames.name,"talk-even" if key=="talk" else key)
                self.assertFalse([p.name for p in layers.read(source)[1] if "irides" in p.name.lower()])

    def test_strength_is_not_applied_twice_in_previews(self):
        import limbs,rig_project,seams
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"character.psd"
            layers.save(source,(16,16),[layers.Part("headwear hood",Image.new("RGBA",(8,8),"red"))])
            (Path(tmp)/"strength.txt").write_text("75","ascii")
            self.assertEqual(rig_project.changes(tmp,source,100),dict(seeThroughBrows=False,seeThroughEyes=False))
            made=[]
            def project(source,target,percent=100,hood=False,wanted=None,skip=(),share=100):
                made.append((percent,share,hood))
                target.touch()
                return [wanted]
            with patch.object(limbs,"project",project),patch.object(limbs,"command"):
                limbs.render(source,"talk",Path(tmp)/"frames",75,20)
            self.assertEqual(made,[(100,75,True)])
        full,less=limbs.gesture("talk"),limbs.gesture("talk")
        seams.weaken(less,50)
        for a,b in zip(full["curves"],less["curves"]):
            part=.5 if a["parameter"].startswith(("ParamAngle","ParamBodyAngle","ParamBreath")) else 1
            for x,y in zip(a["keys"],b["keys"]):
                self.assertAlmostEqual(x["value"]*part,y["value"])

    def test_an_opened_figure_gets_limbs_but_keeps_its_parts(self):
        import studio
        size,parts=figure()
        app=studio.Studio.__new__(studio.Studio)
        app.size,app.parts,app.seam_base,app.version,app.sealed_copy=size,parts,None,1,None
        names=[p.name for p in parts]
        self.assertIn("handwear left",[p.name for p in studio.Studio.rigged(app)])
        self.assertEqual([p.name for p in app.parts],names)
        # The work is done once per version of the parts.
        import limbs
        with patch.object(limbs,"separate",wraps=limbs.separate) as cut:
            studio.Studio.rigged(app)[0].x+=9
            self.assertEqual([p.x for p in studio.Studio.rigged(app)],[p.x for p in app.rigged_copy[1]])
            cut.assert_not_called()
            app.version=2
            studio.Studio.rigged(app)
            cut.assert_called_once()
        app.version=1
        app.seam_base=(1,parts,"Advanced")
        self.assertIs(studio.Studio.rigged(app),app.parts)


class LimbTests(unittest.TestCase):
    def names(self,size,parts):
        import limbs
        return [p.name for p in limbs.separate(size,parts)]

    def test_arms_and_legs_get_sides_and_the_picture_stays(self):
        import limbs
        for hips in (False,True):
            size,parts=figure(hips)
            done=limbs.separate(size,parts)
            # Joined legs leave the hips behind, so they can open.
            self.assertEqual([p.name for p in done],["hips"]*hips+["legwear right","legwear left","footwear right","footwear left","topwear",
                                                     "handwear right","handwear left","face"])
            # The character's right side is on the left of the picture.
            self.assertLess(done[hips].x,done[hips+1].x)
            self.assertEqual(layers.render(size,done).tobytes(),layers.render(size,parts).tobytes())

    def test_trousers_that_come_twice_become_one_pair_of_legs(self):
        size,parts=figure(True)
        again=layers.Part("bottomwear",parts[0].image.copy())
        names=self.names(size,[parts[1],parts[0],again,*parts[2:]])
        self.assertEqual(names[:5],["footwear right","footwear left","hips","legwear right","legwear left"])
        self.assertNotIn("bottomwear",names)
        # Legs move beneath a skirt, but not beneath a long one that hides them, nor out of shorts.
        for bottom,shorts,wanted in ((62,False,"legwear left"),(90,False,"legwear"),(66,True,"legwear")):
            skirt=Image.new("RGBA",size)
            skirt.paste("blue",(22,50,42,bottom))
            if shorts:
                skirt.paste((0,0,0,0),(30,60,34,bottom))
            names=self.names(size,[parts[1],parts[0],layers.Part("bottomwear",skirt),*parts[2:]])
            self.assertIn(wanted,names)
            self.assertIn("bottomwear",names)
            self.assertNotIn("hips",names)
            self.assertIn("handwear left",names)

    def test_the_dark_line_between_the_legs_is_not_copied(self):
        import limbs
        from PIL import ImageDraw
        size=(200,400)
        image=Image.new("RGBA",size)
        draw=ImageDraw.Draw(image)
        draw.rectangle((60,150,140,380),fill="skyblue")
        draw.rectangle((97,240,103,380),fill=(0,0,0,0))
        draw.rectangle((99,205,101,240),fill="black")
        legs=layers.Part("legwear",image)
        line,top,crease=limbs.parting(legs,size)
        self.assertAlmostEqual(top,240,delta=2)
        self.assertAlmostEqual(crease,205,delta=2)
        middle=limbs.hips(legs,size)
        pixels=[c for n,c in middle.image.getcolors(100000) if c[3]>128]
        self.assertGreater(min(c[2] for c in pixels),200)
        left,right=limbs.split_legs(legs,size)
        # Only above the line do both legs keep a strip.
        self.assertFalse(((limbs.mask(left,size)>128)&(limbs.mask(right,size)>128))[210:].any())
        self.assertTrue(((limbs.mask(left,size)>128)&(limbs.mask(right,size)>128))[180].any())

    def test_a_hop_stays_on_the_canvas(self):
        import limbs
        bones={n+s:dict(head=[x,a],tail=[x,b]) for s,x in (("r",70),("l",130)) for n,a,b in (("leg_upper_",200,290),("leg_lower_",290,380))}
        peak=max(v for _,v in limbs.ACTING["cheer"][3]["SkelHop"])
        self.assertEqual(limbs.bounce(bones,(400,400),200),1)
        self.assertEqual(limbs.bounce(bones,(400,400),8),0)
        self.assertLessEqual(limbs.bounce(bones,(400,400),11)*.17*180*peak,3.01)
        self.assertEqual(limbs.bounce({},(400,400),0),1)
        hops=[max(k["value"] for c in limbs.gesture("cheer",None,h)["curves"] if c["parameter"]=="ParamSkelHop" for k in c["keys"]) for h in (1,.5)]
        self.assertAlmostEqual(hops[0]/2,hops[1],3)

    def test_limbs_take_back_what_the_ai_drew(self):
        import limbs
        size,raw=figure()
        arms=raw[3].image.copy()
        arms.paste("green",(20,30,30,60))  # Colour added under the jacket.
        body=layers.Part("topwear",raw[2].image)
        parts=[raw[0],raw[1],layers.Part("handwear",arms),body,raw[4]]
        done=limbs.restore(size,parts,raw)
        self.assertEqual(done[2].image.getchannel("A").crop((0,0,6,30)).getextrema(),(255,255))
        self.assertLessEqual(done[2].x,14)
        shown=Image.new("RGBA",size)
        shown.paste(done[2].image,(done[2].x,done[2].y))
        self.assertEqual(shown.getpixel((26,40))[3],0)
        self.assertEqual(layers.render(size,done).getpixel((16,40)),layers.render(size,parts).getpixel((16,40)))
        # A bust keeps every pixel.
        bust=[p for p in parts if p.name not in ("legwear","footwear")]
        self.assertTrue(all(a is b for a,b in zip(limbs.restore(size,bust,raw),bust)))

    def test_other_poses_keep_their_layers(self):
        for change in (dict(arms=((14,5,20,40),(44,30,50,60))),dict(arms=((14,30,50,36),)),dict(bottom=100,shoes=False)):
            size,parts=figure(**change)
            names=self.names(size,parts)
            self.assertIn("legwear" if "bottom" in change else "handwear",names)
        size,parts=figure()
        bust=[p for p in parts if p.name not in ("legwear","footwear")]
        self.assertEqual(self.names(size,bust),[p.name for p in bust])

    def test_profiles_keep_limbs_apart(self):
        import seams
        size,parts=figure()
        for profile,wanted in (("Simple",True),("Balanced",True),("Advanced",False)):
            names=[p.name for p in seams.prepare(size,parts,profile)]
            self.assertEqual("handwear left" in names and "legwear right" in names,wanted)

    def test_clothes_do_not_grow_under_a_separate_arm(self):
        import seams
        def width(name):
            body=layers.Part("topwear",Image.new("RGBA",(40,60),"red"),20,20)
            arm=layers.Part(name,Image.new("RGBA",(30,60),"blue"),50,20)
            return seams.pad_hidden((100,100),[body,arm],20)[0].image.width
        self.assertGreater(width("neckwear"),width("handwear left"))

    def test_a_detached_limb_is_noticed(self):
        import limbs
        body=Image.new("RGBA",(60,60))
        body.paste("red",(5,5,30,50))
        self.assertEqual(limbs.loose(body),0)
        body.paste("red",(40,5,50,30))
        self.assertGreater(limbs.loose(body),.1)

    def test_performance_tracks(self):
        import limbs
        def tracks(name):
            return {c["parameter"]:c["keys"] for c in limbs.gesture(name)["curves"]}
        wink=tracks("wink")
        def at(eye):
            return next(k["value"] for k in wink["ParamEye"+eye+"Open"] if k["time"]==1)
        self.assertEqual(at("L"),0)
        self.assertGreater(at("R"),.8)
        search=tracks("search")
        def peak(key):
            return min(search["Param"+key],key=lambda k:k["value"])["time"]
        self.assertLess(peak("EyeBallX"),peak("AngleX"))
        self.assertLess(peak("AngleX"),peak("BodyAngleX"))
        for name in limbs.PERFORMANCE:
            clip=limbs.gesture(name,{"ParamAngleY","ParamEyeLOpen"})
            self.assertEqual({c["parameter"] for c in clip["curves"]},{"ParamAngleY","ParamEyeLOpen"})
            self.assertEqual(limbs.clip_name("body.psd2live",name),clip["name"])

    def test_own_motions_start_and_end_at_rest(self):
        import limbs
        for key in limbs.OWN:
            clip=limbs.gesture(key)
            for curve in clip["curves"]:
                times=[k["time"] for k in curve["keys"]]
                self.assertEqual(times,sorted(set(times)),(key,curve["parameter"]))
                first,last=curve["keys"][0],curve["keys"][-1]
                self.assertEqual((first["time"],last["time"]),(0,clip["duration"]))
                self.assertAlmostEqual(first["value"],last["value"],3,(key,curve["parameter"]))
                if not clip["loop"]:
                    self.assertAlmostEqual(first["value"],float("Eye" in curve["parameter"] and "Open" in curve["parameter"]),3)
        # A model gets only what it has.
        few=limbs.gesture("wave",{"ParamAngleX","ParamEyeLOpen"})
        self.assertEqual({c["parameter"] for c in few["curves"]},{"ParamAngleX","ParamEyeLOpen"})

    def test_talking_blinks_moves_the_head_and_shuts_the_mouth(self):
        import limbs
        clip=limbs.gesture("talk")
        self.assertFalse(clip["loop"])  # A repeating clip is exported as an idle motion.
        lines={c["parameter"]:[k["value"] for k in c["keys"]] for c in clip["curves"]}
        self.assertEqual(min(lines["ParamEyeLOpen"]),0)
        self.assertGreater(max(lines["ParamAngleY"])-min(lines["ParamAngleY"]),4)
        mouth=lines["ParamMouthOpenY"]
        self.assertGreater(max(mouth),.7)
        self.assertGreaterEqual(min(mouth),0)
        self.assertGreater(sum(v<.1 for v in mouth),.1*len(mouth))

    def test_a_sleeve_comes_apart_at_the_elbow(self):
        import limbs
        size=(200,300)
        arm=layers.Part("handwear left",Image.new("RGBA",(40,200),"white"),80,50)
        upper,fore=limbs.elbow(arm,size,dict(head=[100,60],tail=[100,150]))
        self.assertEqual((upper.name,fore.name),("handwear left","forearm left"))
        self.assertLess(upper.y+upper.image.height,165)
        self.assertLess(fore.y,135)
        self.assertEqual(layers.render(size,[upper,fore]).tobytes(),layers.render(size,[arm]).tobytes())
        self.assertIsNone(limbs.elbow(arm,size,dict(head=[10,60],tail=[10,150])))

    def test_failed_upgrade_keeps_the_model(self):
        import json,limbs
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            cubism=folder/"Cubism"
            cubism.mkdir()
            (cubism/"nod.json").write_text(json.dumps(dict(Meta=dict(Duration=1),Curves=[1])),"utf8")
            model=json.dumps(dict(FileReferences=dict(Motions=dict(Nod=[dict(File="nod.json")]))))
            (cubism/"character.model3.json").write_text(model,"utf8")
            size,parts=figure()
            layers.save(folder/"character.psd",size,parts)
            with patch.object(limbs,"project",side_effect=RuntimeError("failed")),self.assertRaises(RuntimeError):
                limbs.extend(folder,folder/"character.psd",cubism,75,False)
            self.assertEqual((cubism/"character.model3.json").read_text("utf8"),model)
            self.assertEqual(limbs.project_for(folder),folder/"character.psd")

    def test_new_models_get_eight_motions(self):
        import limbs,motion
        class Server:
            """Remembers the clips of the project it saves."""
            state,made=None,[]
            def __init__(self,store):
                self.clips=[]
            def __enter__(self):
                return self
            def __exit__(self,*_):
                pass
            def refresh(self):
                pass
            def call(self,name,**request):
                if name=="skeleton_propose":
                    return dict(spec=dict(bones=[dict(id=f"{b}_{s}",drawables=["x"],head=[0,0],tail=[0,1]) for b in ("arm_upper","leg_upper") for s in "lr"]))
                return dict(entries=[],items=[])
            def edit(self,name,**request):
                if name=="motion_put":
                    self.clips.append(request["clip"]["name"])
                elif name=="project_save_as":
                    Path(request["path"]).touch()
                    Server.made=self.clips
        names={v:k for k,v in {**limbs.BASIC,**limbs.OWN}.items()}
        eight={"idle","nod","shake","talk","headtilt","shy","wave","cheer"}
        extra={"listen","wink","startle","giggle","ponder","drowse","search","thanks"}
        self.assertEqual(eight|extra,motion.CLIPS.keys()-set(motion.RETIRED))
        with tempfile.TemporaryDirectory() as tmp,patch("rig_project.Server",Server):
            size,parts=figure()
            source=Path(tmp)/"character.psd"
            layers.save(source,size,limbs.separate(size,parts))
            limbs.project(source,Path(tmp)/"a.psd2live")
            self.assertEqual({names[n] for n in Server.made},{"headtilt","shy","wave","cheer","talk"}|extra)
            # A model made earlier can still play what it has.
            self.assertEqual(limbs.project(source,Path(tmp)/"b.psd2live",wanted="crouch"),["crouch"])

    def test_motions_go_in_together(self):
        """One by one, PSD2Live builds the whole model again for each."""
        import limbs
        class Server:
            def __init__(self,refuse=()):
                self.refuse,self.log=refuse,[]
            def call(self,name,**_):
                return dict(entries=[dict(id="m1",type="motion",targets=["body"],config=dict(name="Talk",curves=[]))],clips=[])
            def edit(self,name,**request):
                if name in self.refuse:
                    raise RuntimeError(name)
                self.log.append((name,request))
        def clips():
            return [limbs.gesture(k) for k in ("talk","headtilt","shy")]
        server=Server()
        self.assertEqual(set(limbs.put(server,clips())),{"Talk","HeadTilt","Shy"})
        self.assertEqual([n for n,_ in server.log],["modifier_add_group","modifier_update"])
        group=server.log[0][1]["entries"]
        self.assertEqual([(e["config"]["name"],e["config"]["file"],e["targets"]) for e in group],[("HeadTilt","headTilt",["body"]),("Shy","shy",["body"])])
        self.assertEqual((server.log[1][1]["id"],server.log[1][1]["config"]["file"]),("m1","talk"))
        self.assertTrue(server.log[1][1]["config"]["curves"])
        server=Server(("modifier_add_group",))
        self.assertEqual(set(limbs.put(server,clips())),{"Talk","HeadTilt","Shy"})
        self.assertEqual([n for n,_ in server.log],["motion_put"]*3)

    def test_a_retry_drops_what_was_made_from_the_failed_layers(self):
        import limbs,rigging
        for broken in (False,True):
            with tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp)
                layers.save(folder/"character.psd",(32,32),[layers.Part(n,Image.new("RGBA",(8,8),"red"),x) for n,x in (("hood back",0),("face",9))])
                tries=[]
                class Process:
                    def __init__(self,args,**_):
                        tries.append(args)
                        self.stdout,self.returncode=["line"],int(broken and len(tries)==1)
                        out=Path(args[args.index("--output")+1])
                        out.mkdir()
                        (out/"character.model3.json").write_text('{"FileReferences":{}}',"utf8")
                    def __enter__(self):
                        return self
                    def __exit__(self,*_):
                        pass
                with patch.object(rigging.subprocess,"Popen",Process),patch.object(rigging,"validate"), \
                        patch.object(limbs,"upgrade",return_value=(["shy"],0.,0.)),patch.object(limbs,"extend") as extend:
                    rigging.convert(folder/"character.psd",folder/"Cubism")
                ready=extend.call_args.args[5]
                self.assertEqual((len(tries),ready and ready[1]),(1+broken,None if broken else (["shy"],0.,0.)))
                self.assertTrue((folder/"Cubism/character.model3.json").is_file())
                self.assertEqual((folder/"rig-source").exists(),not broken)

    def test_the_blink_motion_goes_but_eyes_still_blink(self):
        import json,motion
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            for name in ("nod.json","blink.json"):
                (tmp/name).write_text("{}","utf8")
            groups=[dict(Target="Parameter",Name="EyeBlink",Ids=["ParamEyeLOpen"])]
            (tmp/"character.model3.json").write_text(json.dumps(dict(Groups=groups,FileReferences=dict(Motions=dict(
                Nod=[dict(File="nod.json")],Blink=[dict(File="blink.json")])))),"utf8")
            (tmp/"character.vtube.json").write_text(json.dumps(dict(Hotkeys=[dict(File="nod.json"),dict(File="blink.json")])),"utf8")
            for _ in range(2):
                motion.drop_blink(tmp)
                model=json.loads((tmp/"character.model3.json").read_text("utf8"))
                self.assertEqual((list(model["FileReferences"]["Motions"]),model["Groups"]),(["Nod"],groups))
                self.assertEqual(json.loads((tmp/"character.vtube.json").read_text("utf8"))["Hotkeys"],[dict(File="nod.json")])
                self.assertEqual(((tmp/"nod.json").exists(),(tmp/"blink.json").exists()),(True,False))

    def test_both_idle_motions_are_listed(self):
        import json,motion
        with tempfile.TemporaryDirectory() as tmp:
            cubism=Path(tmp)/"Cubism"
            cubism.mkdir()
            for name in ("a.json","character.idleCute2.motion3.json"):
                (cubism/name).write_text(json.dumps(dict(Meta=dict(Duration=2),Curves=[1])),"utf8")
            (cubism/"character.model3.json").write_text(json.dumps(dict(FileReferences=dict(Motions=dict(
                Idle=[dict(File="a.json"),dict(File="character.idleCute2.motion3.json")])))),"utf8")
            self.assertEqual(motion.catalog(Path(tmp)),dict(idle=2.,idlecute=2.))


if __name__ == "__main__":
    unittest.main()
