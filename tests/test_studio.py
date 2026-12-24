# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from PIL import Image
SRC = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))

import language
language.use("ko")  # The checks below read the Korean labels.
import layers
import external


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


class InstallerTests(unittest.TestCase):
    def test_parts_only_install_skips_rig_and_media(self):
        import setup_tools as s
        with tempfile.TemporaryDirectory() as d, patch.object(s.engine,"BASE",Path(d)), \
                patch.object(s,"ERROR",Path(d)/"error"),patch.object(s,"gpu_check",return_value=(True,"GPU")), \
                patch.object(s,"ensure_ffmpeg") as ff,patch.object(s.rigging,"install") as rig, \
                patch.object(s.engine,"install") as ai:
            s.setup("ai")
            ai.assert_called_once_with(repair=False)
            rig.assert_not_called()
            ff.assert_not_called()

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
        import setup_tools
        gone=Mock()
        gone.is_file.return_value=True
        gone.stat.side_effect=FileNotFoundError
        self.assertEqual(setup_tools.used(Mock(rglob=lambda _:[gone])),0)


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
        import motion_lab
        app=self.app
        self.two_parts()
        app.completed,app.rig_version=self.root,app.version
        for action in (app.rig,app.launch,app.direct,lambda:motion_lab.native_export(app),
                       lambda:motion_lab.open_tool(app,motion_lab.library)):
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


class MotionLabTests(unittest.TestCase):
    def test_recording_uses_model_defaults_and_keeps_sparse_keys(self):
        from motion_lab import take,interpolate
        params={"eye":dict(min=0,max=2,default=1),"idle":dict(min=-1,max=1,default=0)}
        doc=take("blink","20",{0:{},.2:{"eye":0},.4:{}},params)
        self.assertEqual(doc["samples"][0]["values"],{"eye":1})
        self.assertEqual(len(interpolate(doc,"smooth")["samples"]),9)
        self.assertEqual(interpolate(doc,"hold")["samples"][3]["values"],{"eye":1})
        self.assertEqual(len(doc["samples"]),3)

    def test_invalid_keyframes(self):
        from motion_lab import take
        params={"x":dict(min=-20,max=20,default=0)}
        for keys in ({0:{}},{0:{},1:{"x":21}},{0:{},1:{"y":5}},
                     {0:{},61:{"x":2}},{0:{},1:{"x":float("nan")}}):
            with self.assertRaises(ValueError):
                take("test",20,keys,params)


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

    def test_workers_do_not_need_the_gui(self):
        import subprocess
        code="import sys;sys.path.insert(0,sys.argv[1]);import director,seams,motion,rigging,part_motion;assert 'PySide6' not in sys.modules"
        subprocess.run([sys.executable,"-c",code,str(SRC)],check=True)

    def test_unhandled_errors_are_shown(self):
        import panels
        with patch("external.settings",return_value={}),tempfile.TemporaryDirectory() as tmp, \
                patch.dict("os.environ",{"LOCALAPPDATA":tmp}):
            app=open_studio()
            try:
                with patch.object(panels,"showerror") as shown:
                    app.report_error(ValueError,ValueError("sample"),None)
                    settle()
                    shown.assert_called_once()
                    self.assertIn("sample",shown.call_args.args[1])
            finally:
                app.shutdown()

    def test_native_selection(self):
        from motion import choose
        names={"blink":1.2,"nod":1.58}
        self.assertEqual(choose("2초 동안 고개를 두 번 끄덕여 줘",names),("nod",2,2))
        self.assertEqual(choose("눈을 천천히 깜빡여",names),("blink",1.8,1))
        for text in ("도리도리","통통","눈 깜박이고 끄덕","눈 감지 말고"):
            with self.assertRaises(ValueError):
                choose(text,names)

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
            write_clip(node/"clip.gif",frames,1.2,2)
            with Image.open(node/"clip.gif") as gif:
                self.assertEqual(gif.info["loop"],1)
                self.assertEqual(sum((gif.seek(i) or gif.info["duration"]) for i in range(gif.n_frames)),1200)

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


if __name__ == "__main__":
    unittest.main()
