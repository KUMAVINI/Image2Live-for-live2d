# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
SRC = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))

import layers
import external


class InstallerTests(unittest.TestCase):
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
        self.assertEqual(seams.prepare((80,80),parts,"Advanced"),parts)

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

    def test_script_opens_window(self):
        import runpy
        import tkinter as tk

        def close_window(app):
            app.withdraw()
            app.update()
            self.assertIn("Image2Live", app.title())
            app.destroy()

        with patch.object(sys, "excepthook"), patch("external.settings", return_value={}), \
                patch.object(tk.Tk, "mainloop", autospec=True, side_effect=close_window) as loop:
            runpy.run_path(str(SRC / "studio.py"), run_name="__main__")
            loop.assert_called_once()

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
        from studio import Studio
        with tempfile.TemporaryDirectory() as tmp, patch("external.settings",return_value={}):
            app=Studio()
            app.withdraw()
            try:
                app.update()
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
                    rig.assert_called_once_with(path)
                self.assertFalse(app.play)
                self.assertFalse(hasattr(app.parts[-1],"motion"))
                self.assertTrue((path/"character.lms").exists())
                app.job=SimpleNamespace(poll=lambda:0)
                with patch("creation.os.startfile") as show:
                    app.poll()
                    show.assert_called_once()
            finally:
                app.destroy()

    @patch("external.settings",return_value={})
    @patch("external.subprocess.Popen")
    def test_gui(self, popen, settings):
        from studio import Studio
        app = Studio()
        app.withdraw()
        try:
            app.update()
            self.assertEqual(str(app.editor["state"]), "disabled")
            self.assertEqual(str(app.split["state"]), "normal")
            app.adjust("opacity",120,app.pos)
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
            self.assertEqual(str(app.gif_button["state"]),"disabled")
            popen.assert_not_called()
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
