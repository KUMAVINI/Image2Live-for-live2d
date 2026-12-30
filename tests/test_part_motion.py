# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
sys.path.insert(0,str(Path(__file__).resolve().parent))

import layers
import part_motion as pm


def block(name,area,color):
    l,t,r,b=area
    return layers.Part(name,Image.new("RGBA",(r-l,b-t),color),l,t)


def figure():
    """A fixed body with an arm on top of it."""
    return (300,300),[block("body",(90,60,210,290),"#4488cc"),block("arm",(190,100,270,130),"#cc8844")]


def moving(kind="turn",**values):
    cfg=pm.settings(2)
    cfg["assign"]=[0,1]
    cfg["groups"][0].update(kind=kind,strength=80,**values)
    return cfg


class EngineTests(unittest.TestCase):
    def test_frame_period_includes_parent_and_frame_alignment(self):
        cfg=moving("bob",cycles=4)
        self.assertEqual(pm.period(cfg,60),15)
        self.assertEqual(pm.period(cfg,61),61)
        cfg["groups"][0]["follow"]=2
        cfg["groups"][1]["cycles"]=2
        self.assertEqual(pm.period(cfg,60),30)
        cfg["groups"][1]["cycles"]=1
        self.assertEqual(pm.period(cfg,60),60)

    def test_instant_loops_have_fixed_edges(self):
        parts=[block("picture",(0,0,160,120),"red")]
        for key in pm.PRESETS:
            cfg=pm.preset(pm.settings(1),["picture"],key)
            scene=pm.Scene((160,120),parts,pm.check(cfg,1))
            moves=np.stack([scene.displacement(1,i/20) for i in range(21)])
            self.assertTrue(np.array_equal(moves[0],moves[-1]),key)
            self.assertGreater(np.ptp(moves,axis=0).max(),.1,key)
            self.assertFalse(moves[:,[0,-1]].any())
            self.assertFalse(moves[:,:,[0,-1]].any())

    def test_split_cache_checks_outputs_and_never_shares_edits(self):
        import split_cache as cache
        with tempfile.TemporaryDirectory() as tmp:
            old=Path(tmp)/"character-old"
            new=Path(tmp)/"character-new"
            (old/"input").mkdir(parents=True)
            new.mkdir()
            for name in cache.FILES:
                (old/name).write_text("original")
            (old/"character.lms").write_text("edit")
            cache.remember(old,"one")
            self.assertFalse(cache.restore(new,"two"))
            (old/"input.psd").write_text("corrupt")
            self.assertFalse(cache.restore(new,"one"))
            self.assertEqual(list(new.iterdir()),[])
            (old/"input.psd").write_text("original")
            self.assertTrue(cache.restore(new,"one"))
            self.assertFalse((new/"character.lms").exists())
            (new/"input.psd").write_text("changed")
            self.assertEqual((old/"input.psd").read_text(),"original")

    def test_fixed_parts_never_change(self):
        size,parts=figure()
        rest=layers.render(size,parts)
        still=pm.Scene(size,parts,pm.settings(2))
        self.assertEqual(still.frame(.3).tobytes(),rest.tobytes())
        for kind in pm.KINDS:
            scene=pm.Scene(size,parts,moving(kind,delay=5))
            frames=[np.asarray(scene.frame(t)).astype(int) for t in (0,.2,.45,.7)]
            for frame in frames:
                # Away from the arm every pixel of the body stays.
                self.assertEqual(frame[180:,:].tobytes(),np.asarray(rest).astype(int)[180:,:].tobytes(),kind)
            self.assertGreater(max(np.abs(frames[0]-f).max() for f in frames[1:]),60,kind)

    def test_loop_closes_and_joint_stays(self):
        size,parts=figure()
        cfg=moving("turn",pivot=[200.,115.],cycles=2)
        scene=pm.Scene(size,parts,cfg)
        self.assertEqual(scene.frame(0).tobytes(),scene.frame(1).tobytes())
        move=np.hypot(*np.moveaxis(scene.displacement(1,.125),-1,0))
        near=np.hypot(scene.grid[...,0]-200,scene.grid[...,1]-115)
        self.assertLess(move[near<8].max(initial=0),.5)
        self.assertGreater(move[np.abs(near-70)<8].max(),8)
        self.assertAlmostEqual(scene.joints[1][0],200)

    def test_quick_trembling_is_saved(self):
        size,parts=figure()
        # With 20 frames per second the first two were saved as a still picture.
        for seconds,cycles in ((2.,5),(1.6,4),(.5,8)):
            cfg=dict(moving("shake",cycles=cycles),seconds=seconds)
            scene=pm.Scene(size,parts,cfg)
            count=round(seconds*pm.rate(cfg))
            saved,live=(max(np.abs(scene.displacement(1,t)).max() for t in times)
                        for times in (np.arange(count)/count,np.linspace(0,1,700)))
            self.assertGreater(saved,.9*live)
            self.assertLessEqual(pm.rate(cfg),50)
        self.assertEqual(pm.rate(moving()),pm.FPS)

    def test_one_group_moves_as_one_piece(self):
        size=(300,300)
        # Two touching halves of one surface show no line while they move together.
        parts=[block("left",(60,60,150,240),"#c08060"),block("right",(150,60,240,240),"#c08060")]
        cfg=pm.settings(2)
        cfg["assign"]=[1,1]
        cfg["groups"][0].update(kind="sway",strength=60,pivot=[150.,60.])
        frame=pm.Scene(size,parts,cfg).frame(.2)
        self.assertEqual(min(frame.getchannel("A").crop((130,90,170,200)).tobytes()),255)

    def test_hidden_padding_closes_a_moving_cut(self):
        size=(300,300)
        parts=[block("몸",(60,120,240,290),"#c08060"),block("손",(60,20,240,120),"#c08060")]
        cfg=pm.settings(2)
        cfg["assign"]=[1,0]
        cfg["groups"][0].update(kind="bob",strength=60,soft=0)
        def worst(items):
            scene=pm.Scene(size,items,cfg)
            return min(min(scene.frame(i/12).getchannel("A").crop((80,60,220,180)).tobytes()) for i in range(12))
        self.assertEqual(worst(parts),0)
        # Names chosen by the user get the same cover as the known ones.
        ready=pm.prepare(size,parts)
        self.assertEqual(layers.render(size,ready).tobytes(),layers.render(size,parts).tobytes())
        cfg["groups"][0]["strength"]=20
        self.assertEqual(worst(ready),255)

    def test_follow_adds_the_parent_motion(self):
        size=(300,300)
        parts=[block("face",(100,60,200,160),"red"),block("front hair",(100,40,200,90),"blue")]
        cfg=pm.settings(2)
        cfg["assign"]=[1,2]
        cfg["groups"][0].update(kind="side",strength=50,soft=0)
        cfg["groups"][1].update(kind="sway",strength=0,follow=1)
        scene=pm.Scene(size,parts,cfg)
        self.assertTrue(np.allclose(scene.displacement(1,.25),scene.displacement(2,.25)))
        cfg["groups"][0]["follow"]=2
        with self.assertRaises(ValueError):
            pm.chain(cfg,1)
        with self.assertRaises(ValueError):
            pm.check(cfg,2)

    def test_settings_follow_part_names(self):
        cfg=pm.settings(3)
        cfg["assign"]=[1,0,2]
        saved=json.loads(json.dumps(dict(names=["a","b","c"],cfg=cfg)))
        self.assertEqual(pm.match(saved,["c","new","a"])["assign"],[2,0,1])
        for broken in (dict(cfg,seconds="x"),dict(cfg,seconds=float("nan")),dict(cfg,assign=[9,0,0]),
                       dict(cfg,groups=cfg["groups"][:1]),{}):
            with self.assertRaises(ValueError):
                pm.check(broken,3)
        names=["back hair","neck","topwear","legwear","face","eyewhite","front hair","내 파츠"]
        self.assertEqual(pm.recommend(names)["assign"],[2,3,3,0,1,1,2,0])
        pm.check(pm.recommend(names),len(names))

    def test_moods_move_known_parts_and_keep_hand_made_ones(self):
        names=["back hair","topwear","handwear","face","mouth","front hair","tail"]
        for key in pm.PRESETS:
            cfg=pm.preset(pm.settings(7),names,key)
            self.assertEqual(pm.check(cfg,7),cfg)
            self.assertEqual(cfg["assign"],[2,3,3,1,1,2,0])
            self.assertEqual(pm.preset(cfg,names,key),cfg)
        # A waving hand and a moving tail stay when the mood changes.
        cfg=pm.place(cfg,names,[2],"turn",3)
        cfg=pm.place(cfg,names,[6],"sway",0)
        cfg=pm.preset(cfg,names,"breeze")
        self.assertEqual([cfg["groups"][cfg["assign"][i]-1]["kind"] for i in (2,6)],["turn","sway"])
        self.assertEqual(cfg["groups"][cfg["assign"][2]-1]["follow"],3)
        # Unknown names only change what is already moving.
        self.assertIsNone(pm.preset(pm.settings(2),["a","b"],"nap"))
        self.assertEqual(pm.preset(moving(),["a","b"],"nap")["groups"][0]["kind"],"bob")

    def test_a_place_moves_with_what_belongs_to_it(self):
        names=["back hair","topwear","handwear l","face","eyewhite","front hair","tail"]
        self.assertEqual(pm.unit(names,4),[3,4])
        self.assertEqual(pm.unit(names,0),[0,5])
        self.assertEqual(pm.unit(names,2),[2])
        still=pm.settings(7)
        # Hair hangs on a moving head, and everything above hangs on a moving body.
        head=pm.place(still,names,[3,4],"turn")
        self.assertEqual([bool(v) for v in head["assign"]],[True,False,False,True,True,True,False])
        self.assertEqual(still,pm.settings(7))
        body=pm.place(head,names,[1],"side")
        self.assertEqual(body["groups"][body["assign"][3]-1]["follow"],body["assign"][1])
        self.assertEqual(body["assign"][2],body["assign"][1])
        hair=pm.place(body,names,[0,5],"sway")
        self.assertEqual(hair["groups"][hair["assign"][0]-1]["follow"],hair["assign"][3])
        self.assertEqual(pm.check(hair,7),hair)
        self.assertFalse(any(pm.place(head,names,[3,4],None)["assign"]))
        many=pm.settings(7)
        for i in range(6):
            many=pm.place(many,list("abcdefg"),[i],"bob",i)
            pm.check(many,7)
        with self.assertRaises(ValueError):
            pm.place(many,list("abcdefg"),[6],"bob")

    def test_touching_part_decides_what_to_follow(self):
        size,parts=figure()
        self.assertEqual(pm.touching(size,parts,[2,0],[1]),2)
        self.assertEqual(pm.touching(size,parts,[0,0],[1]),0)
        far=[parts[0],block("star",(0,0,20,20),"red")]
        self.assertEqual(pm.touching(size,far,[2,0],[1]),0)

    def test_picture_cut_at_the_bottom_stays_on_its_edge(self):
        size=(200,200)
        parts=[block("topwear",(40,60,160,200),"red")]
        cfg=pm.settings(1)
        cfg["assign"]=[1]
        cfg["groups"][0].update(kind="bob",strength=100,soft=0)
        scene=pm.Scene(size,parts,cfg)
        for t in (.25,.75):
            # Only the filter may soften the last row a little.
            self.assertGreater(min(scene.frame(t).getchannel("A").crop((60,196,140,200)).tobytes()),235)
        self.assertGreater(np.abs(scene.displacement(1,.25)).max(),5)

    def test_files_with_four_motions_still_open(self):
        old=moving()
        old["groups"]=old["groups"][:4]
        self.assertEqual(len(pm.check(old,2)["groups"]),pm.GROUPS)

    def test_worker_saves_a_loop_without_the_gui(self):
        import subprocess
        size,parts=figure()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            layers.save(root/"parts.lms",size,parts)
            cfg=dict(moving(),seconds=.5)
            (root/"scene.json").write_text(json.dumps(dict(names=["body","arm"],cfg=cfg)),"utf8")
            code=("import sys;sys.path.insert(0,sys.argv[1]);import part_motion,rigging;from pathlib import Path;"
                  "rigging.ready=lambda:False;part_motion.run(Path(sys.argv[2]));assert 'PySide6' not in sys.modules")
            subprocess.run([sys.executable,"-X","utf8","-c",code,str(Path(pm.__file__).parent),tmp],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            self.assertTrue((root/"complete").is_file())
            self.assertIn("PSD2Live",(root/"model-error.txt").read_text("utf8"))
            self.assertEqual(len(list((root/"frames").glob("*.png"))),10)


@patch("external.settings",return_value={})
class PageTests(unittest.TestCase):
    def setUp(self):
        from test_studio import open_studio,settle
        self.settle=settle
        with patch("external.settings",return_value={}):
            self.app=open_studio()
        self.app.reset(figure()[0],figure()[1],"test")

    def tearDown(self):
        self.app.job=None
        self.app.shutdown()

    def open(self,easy=False):
        import panels
        self.app.motion_easy=easy
        self.app.parts_btn.click()
        self.settle()
        return panels.active(self.app).motion_page

    def test_parts_are_fixed_or_moving(self,settings):
        import panels
        from workspace import Point
        page=self.open()
        self.assertEqual(page.view.size(),self.app.canvas.size())
        self.assertFalse(page.finish.isEnabled())
        page.rows.choose(60,20)
        self.assertEqual(page.cfg["assign"],[0,1])
        self.assertTrue(page.finish.isEnabled())
        # The picture and the list work the same way.
        at=page.screen((120,250))
        page.choose(2)
        page.pressed(Point(at.x(),at.y()))
        self.assertEqual(page.cfg["assign"],[2,1])
        page.pressed(Point(at.x(),at.y()))
        self.assertEqual(page.cfg["assign"],[0,1])
        page.undo()
        self.assertEqual(page.cfg["assign"],[2,1])
        page.choose(1)
        page.dials["strength"].set(70,False)
        page.dials["strength"].set(75,False)
        self.assertEqual(page.group["strength"],75)
        page.undo()
        self.assertEqual(page.group["strength"],40)
        page.pick()
        at=page.screen((200,115))
        page.pressed(Point(at.x(),at.y()))
        self.assertAlmostEqual(page.group["pivot"][0],200,places=3)
        page.group["follow"]=2
        page.choose(2)
        # Movements without parts and the one that already follows are not offered.
        self.assertEqual([page.follow.itemData(i) for i in range(page.follow.count())],[0])
        self.assertFalse(page.view.grab().isNull() or page.rows.grab().isNull())
        kept=page.cfg
        page.close()
        self.assertIsNone(panels.active(self.app))
        again=self.open()
        self.assertEqual(again.cfg,kept)
        again.fix_all()
        self.assertFalse(again.finish.isEnabled())
        again.close()
        self.app.reset(*figure(),"next")
        self.assertIsNone(self.app.motion_setup)

    def test_easy_view_needs_no_motion_numbers(self,settings):
        from workspace import Point
        size=(300,300)
        parts=[block("topwear",(90,150,210,290),"#4488cc"),block("face",(110,60,190,150),"#ffddcc"),
               block("mouth",(140,120,160,130),"red"),block("front hair",(110,40,190,80),"blue"),block("tail",(210,200,280,230),"green")]
        self.app.reset(size,parts,"known")
        page=self.open(easy=True)
        # It moves before the first click.
        self.assertTrue(page.finish.isEnabled() and page.moods["calm"].property("selected"))
        self.assertTrue(page.easy_area.isVisible() and not page.detail.isVisible())
        self.assertFalse(page.tiles["bob"].isEnabled())
        page.moods["bounce"].click()
        self.assertEqual(page.cfg["seconds"],2.)
        # A click on the mouth means the whole head.
        def click(x,y):
            at=page.screen((x,y))
            page.pressed(Point(at.x(),at.y()))
        click(150,125)
        self.assertEqual(page.unit,[1,2])
        page.tiles["shake"].click()
        self.assertEqual(page.group["kind"],"shake")
        self.assertFalse(page.moods["bounce"].property("selected"))
        page.power.set(77,False)
        self.assertEqual(page.cfg["groups"][page.cfg["assign"][2]-1]["strength"],77)
        click(250,215)
        page.tiles["sway"].click()
        self.assertGreater(page.cfg["assign"][4],3)
        self.assertEqual(page.group["follow"],page.cfg["assign"][0])
        self.assertTrue(page.joint())
        page.tiles[None].click()
        self.assertEqual(page.cfg["assign"][4],0)
        self.assertIsNone(page.joint())
        page.undo()
        self.assertTrue(page.cfg["assign"][4])
        before=page.cfg["seconds"]
        page.overall[3].click()
        self.assertLess(page.cfg["seconds"],before)
        click(5,5)
        self.assertEqual(page.unit,[])
        self.assertFalse(page.view.grab().isNull() or page.rows.grab().isNull())
        kept=page.cfg
        page.modes[1].click()
        self.assertEqual(page.cfg,kept)
        self.assertTrue(page.detail.isVisible() and not page.easy_area.isVisible())
        page.close()

    def test_movements_are_called_by_what_they_move(self,settings):
        import language
        names=["back hair","handwear","neck","topwear","회전","face","nose","mouth","front hair"]
        self.app.reset((300,300),[block(n,(20+i*20,60,60+i*20,200),"red") for i,n in enumerate(names)],"known")
        page=self.open()
        def chips():
            return [b.text() for b in page.shown if b.isVisible()]
        page.recommend()
        self.assertEqual(chips(),["머리 전체","머리카락","몸","＋ 새 움직임"])
        self.assertFalse(any(c.isdigit() for text in chips() for c in text))
        page.add()
        self.assertEqual(chips(),["머리 전체","머리카락","몸","새 움직임"])
        # The place keeps its name when one part moves by itself.
        page.assign(7)
        self.assertEqual(chips(),["머리 전체","머리카락","몸","mouth","＋ 새 움직임"])
        self.assertEqual([page.follow.itemText(i) for i in range(page.follow.count())],["없음","머리 전체","머리카락","몸"])
        page.assign(1)
        self.assertEqual(page.titles[page.current],"mouth 외 1개")
        self.assertFalse(page.rows.grab().isNull())
        # Undo also leaves a movement that has no parts any more.
        for _ in range(3):
            page.undo()
        self.assertEqual(chips(),["머리 전체","머리카락","몸","＋ 새 움직임"])
        for i in (4,5,6):
            page.add()
            page.assign(i)
        self.assertEqual(len(chips()),6)
        self.assertNotIn("＋ 새 움직임",chips())
        page.close()
        try:
            language.use("en")
            page=self.open()
            self.assertIn("Hair",chips())
            self.assertIn("회전",chips())  # A name from the user is not a word of the app.
            page.close()
        finally:
            language.use("ko")

    def test_easy_view_with_unknown_names(self,settings):
        page=self.open(easy=True)
        self.assertFalse(page.finish.isEnabled())
        page.moods["nap"].click()
        self.assertFalse(any(page.cfg["assign"]))
        page.select(1)
        page.tiles["turn"].click()
        self.assertTrue(page.finish.isEnabled() and page.cfg["assign"][1])
        page.close()

    def test_settings_file(self,settings):
        import panels
        page=self.open()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"m.json"
            page.assign(1)
            with patch.object(panels,"save_file",return_value=str(path)):
                page.save()
            page.fix_all()
            page.load(path)
            self.assertEqual(page.cfg["assign"],[0,1])
            path.write_text("[]","utf8")
            with patch.object(panels,"showwarning") as shown:
                page.load(path)
                shown.assert_called_once()
            self.assertEqual(page.cfg["assign"],[0,1])
        page.close()

    def test_parts_are_edited_from_the_page(self,settings):
        import panels
        import studio
        app=self.app
        page=self.open()
        page.choose(2)
        page.assign(1)
        page.group["strength"]=66
        # The edit area of a row opens the tools and keeps the motion.
        with patch.object(page,"edit_menu") as menu:
            page.rows.choose(page.rows.width()-10,20)
            self.assertEqual(menu.call_args.args[0],1)
        self.assertEqual(page.cfg["assign"],[0,2])
        from PySide6.QtCore import QPoint
        page.edit_menu(1,QPoint(0,0))
        titles=[a.text() for a in page.menu.actions()]
        self.assertIn("SAM",titles[0])
        page.menu.actions()[0].trigger()
        tool=panels.active(app)
        self.assertFalse(hasattr(tool,"motion_page"))
        self.assertEqual(app.part.name,"arm")
        # Cut a piece out of the arm, as the area editor does.
        from part_editor import transfer
        mask=Image.new("L",app.part.image.size)
        mask.paste(255,(40,0,80,30))
        app.record()
        app.parts,app.idx=transfer(app.parts,app.idx,mask,None,"hand")
        tool.dismiss()
        self.settle()
        page=panels.active(app).motion_page
        self.assertEqual(dict(zip(page.names,page.cfg["assign"])),{"body":0,"arm":2,"hand":2})
        self.assertEqual(page.cfg["groups"][1]["strength"],66)
        with patch.object(studio,"prompt",return_value="sleeve"):
            page.edit(page.names.index("arm"),app.rename)
        page=panels.active(app).motion_page
        self.assertEqual(dict(zip(page.names,page.cfg["assign"])),{"body":0,"sleeve":2,"hand":2})
        # Another menu wins over coming back.
        from part_editor import open_editor
        page.edit(0,lambda:open_editor(app))
        next(b for b in app.topbar.findChildren(type(app.parts_btn)) if b.text()=="내보내기").click()
        self.settle()
        self.assertFalse(hasattr(panels.active(app),"motion_page"))
        self.assertEqual(len(app.tool_pages),1)
        panels.active(app).dismiss()

    def test_single_picture_is_sent_to_separation(self,settings):
        import panels
        self.app.reset((50,50),[block("picture",(0,0,50,50),"red")],"one")
        with patch.object(panels,"ask",return_value="ai"),patch.object(self.app,"review_input") as review:
            self.app.parts_btn.click()
            review.assert_called_once_with(auto=True,parts_only=True)
        self.assertIsNone(panels.active(self.app))
        with patch.object(panels,"ask",return_value="instant"):
            self.app.parts_btn.click()
        page=panels.active(self.app).motion_page
        self.assertEqual(page.cfg["assign"],[1])
        page.mood("beat")
        self.assertEqual(page.group["kind"],"eight")
        page.close()

    def test_finished_motion_continues_in_the_editor(self,settings):
        import motion_ui
        import panels
        from test_studio import until
        app=self.app
        with tempfile.TemporaryDirectory() as tmp,patch.object(motion_ui,"BASE",Path(tmp)):
            page=self.open()
            page.assign(1)
            page.seconds.setValue(.5)
            class Job:
                stop_requested=False
                def poll(self):
                    return 0
            def worker(args,**_):
                root=Path(args[-1])
                (root/"frames").mkdir()
                for i in range(10):
                    Image.new("RGBA",(30,30),(i*20,0,0,255)).save(root/"frames"/f"{i:04d}.png")
                (root/"complete").touch()
                return Job()
            # The parts cannot be written, then they can.
            with patch.object(motion_ui.subprocess,"Popen",side_effect=worker) as start:
                for error,text in ((MemoryError(),"메모리가 부족"),(OSError("disk full"),"disk full")):
                    with patch.object(app,"write_file",side_effect=error):
                        page.finish.click()
                        until(lambda:not page.busy)
                    self.assertIn(text,page.win.status.text())
                self.assertEqual((start.called,app.job),(False,None))
                page.finish.click()
                self.assertTrue(page.busy)
                page.close()
                self.assertIs(panels.active(app),page.win)
                until(lambda:not page.busy)
            self.assertIsNone(panels.active(app))
            self.assertEqual((app.clip,len(app.frames),app.duration,app.repeat),("parts",10,.5,0))
            self.assertTrue(app.gif_button.isEnabled() and app.folder_btn.isEnabled() and app.more.isVisible())
            app.edit_view()
            app.preview()
            self.assertEqual(app.clip,"parts")
            # Editing a part makes the motion outdated.
            app.toggle()
            self.assertFalse(app.motion_ready() or app.frames)


class TrimTests(unittest.TestCase):
    def test_hidden_patch_near_the_outline(self):
        # Hair shows above the collar. Its invented lower end reaches the shoulder outline.
        from PIL import Image
        size=(1024,1024)
        hair=layers.Part("back hair",Image.new("RGBA",(400,500),"blue"),300,200)
        body=layers.Part("topwear",Image.new("RGBA",(420,500),"orange"),290,400)
        result=pm.trim_hidden(size,[hair,body])
        self.assertEqual(layers.render(size,result).tobytes(),layers.render(size,[hair,body]).tobytes())
        alpha=result[0].image.getchannel("A")
        self.assertEqual(alpha.getpixel((5,205)),255)
        self.assertEqual(alpha.getpixel((5,300)),0)
        self.assertEqual(alpha.getpixel((200,300)),255)
        self.assertIs(result[1],body)


if __name__=="__main__":
    unittest.main()
