# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Making motions and the motion library. A stand-in takes the place of the model in PSD2Live."""
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from PIL import Image

from test_studio import SRC,open_studio,settle,until
import keyframes as kf
import layers

PARAMS={"Param"+n:dict(name=n,min=a,max=b,default=d) for n,a,b,d in (
    ("AngleX",-30,30,0),("AngleY",-30,30,0),("AngleZ",-30,30,0),("BodyAngleX",-10,10,0),("BodyAngleY",-10,10,0),("BodyAngleZ",-10,10,0),
    ("EyeLOpen",0,1.5,1),("EyeROpen",0,1.5,1),("EyeLSmile",0,1,0),("EyeRSmile",0,1,0),("EyeBallX",-1,1,0),("EyeBallY",-1,1,0),
    ("BrowLY",-1,1,0),("BrowRY",-1,1,0),("BrowLAngle",-1,1,0),("BrowRAngle",-1,1,0),("MouthForm",-1,1,0),("MouthOpenY",0,1,0),
    ("Cheek",0,1,0),("Gloom",0,1,0),("Breath",0,1,0),("ArmRA",-120,120,0),("ArmRB",-120,120,0),("ArmLA",-120,120,0),("ArmLB",-120,120,0),
    ("SkelHop",0,1,0),("SkelCrouch",0,1,0),("SkelWeight",-1,1,0))}


class KeyTests(unittest.TestCase):
    def test_a_file_gives_the_same_motion_back(self):
        for loop in (True,False):
            doc=dict(kf.fresh("인사"),loop=loop,curve="smooth",keys={0.:{"ParamAngleX":5.},.6:{"ParamEyeLOpen":0.},1.1:{}})
            data=kf.write(doc,PARAMS)
            self.assertEqual(data["samples"][0]["values"],{"ParamAngleX":5.,"ParamEyeLOpen":1})
            again=kf.read(json.loads(json.dumps(data)),PARAMS)
            self.assertEqual(kf.closed(again),kf.closed(doc))
            self.assertEqual((again["length"],again["loop"],again["curve"]),(1.6,loop,"smooth"))

    def test_files_of_earlier_versions_open(self):
        greeting=kf.load(SRC.parent/"docs/kuma-greeting.json",PARAMS)
        self.assertEqual((sorted(greeting["keys"]),greeting["length"],greeting["loop"]),([0,.6,1.2,1.9,2.3],3,True))
        # The first ones held a sample for every frame.
        frames=[dict(time=i/20,values={"ParamAngleX":15*min(i,60-i)/30}) for i in range(61)]
        doc=kf.read(dict(name="old",fps=20,samples=frames),PARAMS)
        self.assertLess(len(doc["keys"]),12)
        self.assertAlmostEqual(kf.pose_at(doc,PARAMS,1.5)["ParamAngleX"],15,delta=1)

    def test_broken_files_are_refused(self):
        for poses in ({0:{}},{0:{},1:{"ParamNothing":5}},{0:{},61:{}},{0:{},1:{"ParamAngleX":float("nan")}},{.5:{},1:{}}):
            with self.assertRaises(ValueError):
                kf.read(dict(name="x",fps=20,samples=[dict(time=t,values=v) for t,v in poses.items()]),PARAMS)
        for data in (None,[],{},dict(name="",fps=20,samples=[]),dict(name="x",fps=0,samples=[dict(time=0,values={}),dict(time=1,values={})])):
            with self.assertRaises(ValueError):
                kf.read(data,PARAMS)

    def test_the_pose_on_screen_is_the_one_that_is_saved(self):
        doc=dict(kf.fresh("t"),life=False,length=3.,keys={0.:{},1.:{"ParamAngleX":20.},2.:{"ParamEyeLOpen":0.}})
        for curve in kf.CURVES:
            doc["curve"]=curve
            times,moves=kf.played(doc,PARAMS)
            for t,pose in doc["keys"].items():
                i=int(abs(times-t).argmin())
                for name,line in moves.items():
                    self.assertAlmostEqual(line[i],pose.get(name,PARAMS[name]["default"]),places=5,msg=curve)
            for i in range(0,len(times),7):
                pose=kf.pose_at(doc,PARAMS,times[i])
                for name,line in moves.items():
                    self.assertAlmostEqual(pose.get(name,PARAMS[name]["default"]),line[i],delta=.002,msg=curve)

    def test_ready_motions_can_be_edited_and_stay_in_range(self):
        for key in kf.STARTERS:
            for hood in (False,True):
                doc=kf.starter(key,PARAMS,hood)
                self.assertTrue(2<=len(doc["keys"])<=12,key)
                self.assertTrue(kf.moving(doc,PARAMS),key)
                self.assertTrue(kf.peak(doc,PARAMS),key)
                for curve in kf.clip(kf.louder(doc,PARAMS,9),PARAMS,key)["curves"]:
                    p=PARAMS[curve["parameter"]]
                    self.assertTrue(all(p["min"]<=k["value"]<=p["max"] for k in curve["keys"]),key)
            self.assertAlmostEqual(kf.paced(doc,.5)["length"],doc["length"]/2,places=2)

    def test_life_is_added_without_changing_the_poses(self):
        doc=dict(kf.fresh(),length=6.,keys={0.:{},3.:{"ParamBodyAngleX":8.,"ParamAngleX":20.}})
        self.assertFalse(kf.moving(kf.fresh(),PARAMS))
        times,moves=kf.played(doc,PARAMS)
        self.assertGreater(moves["ParamBreath"].max(),.9)
        self.assertLess(moves["ParamEyeLOpen"].min(),.1)
        self.assertAlmostEqual(moves["ParamBodyAngleX"][90],8,delta=.6)
        # The end meets the beginning, so that it repeats without a jump.
        for line in moves.values():
            self.assertAlmostEqual(line[0],line[-1],delta=.01)
        laugh=dict(kf.fresh(),length=6.,keys={0.:kf.FACES["laugh"][1]})
        self.assertGreater(kf.played(laugh,PARAMS)[1]["ParamEyeLOpen"].min(),.05)


class Model:
    """What live.Live offers, without PSD2Live."""
    server=object()
    closed=False
    error=""
    slow=0.

    def __init__(self):
        self.params=PARAMS
        self.page=None
        self.saved=[]

    def show(self,key,pose,box,edge):
        from PySide6 import QtCore,QtGui
        image=QtGui.QImage(8,8,QtGui.QImage.Format.Format_ARGB32)
        image.fill(0xff808080)
        QtCore.QTimer.singleShot(0,lambda:self.page and self.page.model_drew(key,image))

    small=show

    def film(self,clip,size,fps):
        return []

    def save(self,clip,folder,size,fps):
        (folder/"frames").mkdir()
        (folder/"selected.json").write_text(json.dumps(dict(clip="c",name=clip["name"])),"utf8")
        self.saved.append(clip)
        for i in range(round(clip["duration"]*fps)+1):
            Image.new("RGBA",(8,8),(i%256,0,0,255)).save(folder/"frames"/f"{i:05}.png")
            time.sleep(self.slow)
            if self.closed:
                raise RuntimeError("closed")

    def forget(self):
        pass

    def release(self):
        self.page=None

    def close(self):
        self.closed=True


class MotionPageTests(unittest.TestCase):
    def setUp(self):
        import live,rigging
        tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        (self.root/"body.psd2live").write_bytes(b"x")
        self.model=Model()
        def model(app,page):
            if self.model.closed:
                self.model=Model()
            self.model.page=page
            return self.model
        for change in (patch.object(live,"model",model),patch.object(rigging,"ready",return_value=True)):
            change.start()
            self.addCleanup(change.stop)
        self.app=app=open_studio()
        self.addCleanup(app.shutdown)
        app.reset((200,200),[layers.Part("topwear",Image.new("RGBA",(100,70),"red"),50,130),
                             layers.Part("face",Image.new("RGBA",(80,90),"white"),60,40)],"doll")
        app.completed,app.rig_version,app.rig_note=self.root,app.version,""
        self.addCleanup(lambda:setattr(app,"dirty",False))

    def editor(self,*args):
        import motion_studio
        motion_studio.open_studio(self.app,*args)
        settle()
        return self.app.tool_pages[-1].studio

    def make(self,name,key="nod"):
        page=self.editor()
        page.begin(key)
        page.name.setText(name)
        page.name.textEdited.emit(name)
        page.save()
        until(lambda:not self.app.tool_pages)
        return self.app.custom_folder

    def test_dragging_the_head_makes_a_motion_that_is_saved_and_played(self):
        import motion
        from workspace import Point
        page=self.editor()
        self.assertEqual(sorted(page.doc["keys"]),[0,.7])
        x,y,w,h=page.spots["head"]
        a,b=page.screen(x+w/2,y+4),page.screen(x+w,y+4)
        page.pressed(Point(a.x(),a.y()))
        for i in range(1,5):
            page.dragged(Point(a.x()+(b.x()-a.x())*i/4,a.y()))
        page.released(Point(b.x(),b.y()))
        self.assertGreater(page.doc["keys"][.7]["ParamAngleX"],5)
        self.assertEqual(page.doc["keys"][0.],{})
        page.undo()  # The whole drag is one step.
        self.assertEqual(page.doc["keys"][.7],{})
        page.redo()
        page.save()
        until(lambda:not self.app.tool_pages)
        self.assertEqual((self.app.clip,len(self.app.frames),self.app.repeat),("custom",39,0))
        done=motion.own(self.root)
        self.assertEqual([(m["name"],m["seconds"],m["editable"]) for m in done],[("내 모션",1.6,True)])
        self.assertEqual(sorted(p.name for p in done[0]["folder"].iterdir()),["frames","keys.json","selected.json","sequence.json"])
        self.assertFalse((self.root/"draft-motion.json").exists())

    def test_an_edited_motion_takes_the_place_of_the_old_one(self):
        import motion
        first=self.make("인사")
        page=self.editor(first)
        self.assertEqual((page.doc["name"],page.doc["length"]),("인사",1.8))
        page.go(sorted(page.doc["keys"])[1])
        page.face("shy")
        with patch.object(motion,"_recycle") as bin:
            page.save()
            until(lambda:not self.app.tool_pages)
        bin.assert_called_once()
        self.assertEqual(Path(bin.call_args[0][0]).name,first.name)
        page=self.editor(first)
        page.save(new=True)
        until(lambda:not self.app.tool_pages)
        self.assertTrue(first.is_dir())
        self.assertEqual(len({m["name"] for m in motion.own(self.root)}),len(motion.own(self.root))-1)  # Two of 인사, one copy.

    def test_an_unfinished_motion_waits_until_the_page_opens_again(self):
        page=self.editor()
        page.face("laugh")
        page.close()
        settle()
        self.assertFalse(self.app.tool_pages)
        page=self.editor()
        self.assertEqual(page.doc["keys"][.7]["ParamMouthOpenY"],.6)
        page.go(.7)
        page.clear_pose()  # Nothing is left to come back to.
        page.close()
        self.assertEqual(self.editor().doc["keys"],{0.:{},.7:{}})

    def test_another_start_leaves_the_unfinished_motion_alone(self):
        import motion,motion_library
        def laughs(doc):
            return doc["keys"].get(.7,{}).get("ParamMouthOpenY")==.6
        page=self.editor()
        page.face("laugh")
        page.name.setText("첫 모션")
        page.name.textEdited.emit("첫 모션")
        page.close()
        first,=motion.drafts(self.root)
        # From the library, and from the ready motions on the page. Looking at one makes no new file.
        page=self.editor(None,"nod")
        page.begin("shake")
        page.close()
        self.assertEqual(motion.drafts(self.root),[first])
        page=self.editor()
        self.assertTrue(laughs(page.doc))
        page.begin("nod")
        page.face("shy")
        page.close()
        self.assertEqual(len(motion.drafts(self.root)),2)
        self.assertTrue(laughs(kf.load(first,PARAMS)))
        # Undo goes back to the first one and to its file.
        page=self.editor(None,first)
        page.begin("nod")
        page.undo()
        self.assertEqual((laughs(page.doc),page.draft()),(True,first))
        page.close()
        self.assertEqual(len(motion.drafts(self.root)),2)
        motion_library.open_library(self.app)
        settle()
        library=self.app.tool_pages[-1].library
        self.assertEqual({t.title.full for t in library.mine.items},{"첫 모션",kf.name(next(d for d in motion.drafts(self.root) if d!=first))})
        until(lambda:library.tiles[first].picture.image)
        with patch("panels.ask",return_value=True),patch.object(motion,"_recycle",lambda path:path.unlink()):
            library.delete(first,"첫 모션")
            until(lambda:len(library.mine.items)==1)
        library.make("blank")
        settle()
        page=self.app.tool_pages[-1].studio
        self.assertEqual(page.doc["keys"],{0.:{},.7:{}})
        page.face("laugh")
        page.save()
        until(lambda:not self.app.tool_pages)
        self.assertEqual(len(motion.drafts(self.root)),1)

    def test_the_time_of_a_pose_can_be_typed(self):
        page=self.editor()
        page.begin("nod")
        page.go(0.)
        self.assertFalse(page.when.isEnabled())
        a,b,c=sorted(page.doc["keys"])[1:4]
        page.go(b)
        self.assertTrue(page.when.isEnabled())
        page.when.setValue(round(b+.06,2))
        self.assertEqual(sorted(page.doc["keys"])[1:4],[a,round(b+.06,2),c])
        page.when.setValue(50)  # Not past the next one.
        self.assertAlmostEqual(page.when.value(),c-.05,places=2)
        page.undo()
        self.assertEqual(sorted(page.doc["keys"])[1:4],[a,b,c])

    def test_motions_of_another_character_can_be_used(self):
        import motion,motion_library
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            other=Path(tmp)
            place=other/"motion-far"
            (place/"frames").mkdir(parents=True)
            for i in range(3):
                Image.new("RGBA",(8,8),"red").save(place/"frames"/f"{i}.png")
            (place/"selected.json").write_text(json.dumps(dict(clip="c",name="먼 인사")),"utf8")
            (place/"sequence.json").write_text(json.dumps(dict(mode="keys",name="먼 인사",fps=2,frame_count=3,seconds=1.)),"utf8")
            samples=[dict(time=t,values=dict(ParamAngleX=x,ParamTail=x)) for t,x in ((0,0),(.5,9),(1,0))]
            (place/"keys.json").write_text(json.dumps(dict(name="먼 인사",fps=2,samples=samples)),"utf8")
            (other/"name.txt").write_text("토끼.png","utf8")
            with patch.object(motion,"recent",return_value=[self.root,other]):
                motion_library.open_library(self.app)
                library=self.app.tool_pages[-1].library
                until(lambda:library.others.items)
                self.assertTrue(library.others_title.isVisibleTo(library.win))
                library.make(place)
                settle()
            page=self.app.tool_pages[-1].studio
            self.assertEqual((page.doc["name"],page.doc["keys"]),("먼 인사",{0.:{},.5:{"ParamAngleX":9.}}))
            page.save()
            until(lambda:not self.app.tool_pages)
            self.assertEqual([m["name"] for m in motion.own(self.root)],["먼 인사"])
            self.assertTrue((place/"keys.json").is_file())

    def test_a_stopped_save_leaves_nothing_behind(self):
        self.model.slow=.03
        page=self.editor()
        page.begin("nod")
        page.save()
        until(lambda:self.model.saved)
        page.close()  # Not while it saves.
        self.assertTrue(self.app.tool_pages)
        page.stop()
        until(lambda:not page.busy)
        self.assertEqual(list(self.root.glob("motion-*")),[])
        self.assertTrue(page.ready)
        self.assertGreater(len(page.doc["keys"]),3)

    def test_many_poses_stay_apart_on_the_timeline(self):
        page=self.editor()
        page.begin("nod")
        page.doc=dict(page.doc,keys={round(i*.1,2):{"ParamAngleX":float(i)} for i in range(17)})
        strip=page.strip
        times,widths=strip.times(),strip.widths()
        for a,b in zip(times,times[1:]):
            self.assertLess((widths[a]+widths[b])/2,strip.x(b)-strip.x(a)+.01)
        for t in page.doc["keys"]:
            self.assertEqual(strip.hit(strip.x(t),20),t)
        self.assertEqual(strip.hit(strip.x(page.doc["length"]),20),"end")
        self.assertIsNone(strip.hit(strip.x(.4),strip.LINE+20))
        strip.over=.5
        strip.grab()

    def test_the_library_finds_renames_and_deletes(self):
        import motion,motion_library
        nod=self.make("인사")
        self.make("도리도리 둘","shake")
        self.app.available=dict(idle=12.,nod=1.6,talk=6.)
        half=self.root/"motion-half"
        (half/"frames").mkdir(parents=True)
        (half/"unfinished").touch()
        (half/"sequence.json").write_text(json.dumps(dict(mode="keys",name="half",fps=20,frame_count=1)),"utf8")
        Image.new("RGBA",(8,8)).save(half/"frames"/"0.png")
        motion_library.open_library(self.app)
        settle()
        page=self.app.tool_pages[-1].library
        self.assertEqual({m["name"] for m in motion.own(self.root)},{"인사","도리도리 둘"})
        self.assertEqual(len(page.mine.items),2)
        # Basic motions have a picture before they are played for the first time.
        until(lambda:all(page.tiles[key].picture.image for key in self.app.available))
        page.search.setText("인사")
        self.assertEqual([t.gone for t in page.mine.items].count(False),1)
        page.search.setText("")
        with patch.object(motion_library,"prompt",return_value="반가워"):
            page.rename(nod,"인사")
        self.assertEqual((motion.title(nod),json.loads((nod/"keys.json").read_text("utf8"))["name"]),("반가워","반가워"))
        for answer in (False,True):
            with patch("panels.ask",return_value=answer),patch.object(motion,"_recycle") as bin:
                page.delete(nod,"반가워")
                if answer:
                    until(lambda:bin.called)  # It moves in the background.
                self.assertEqual(bin.called,answer)


if __name__=="__main__":
    unittest.main()
