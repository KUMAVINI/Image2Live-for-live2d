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


class TestStudio(unittest.TestCase):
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
