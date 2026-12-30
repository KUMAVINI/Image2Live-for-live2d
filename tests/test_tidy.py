# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import sys
import unittest
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import layers, pixels, tidy

SIZE=(256,256)


def part(name,color,*boxes):
    image=Image.new("RGBA",SIZE)
    for box in boxes:
        ImageDraw.Draw(image).rectangle(box,fill=color)
    return layers.Part(name,image,0,0)


class TidyTests(unittest.TestCase):
    def scene(self,link=False):
        skin=(250,215,200,255)
        hand=(240,190,170,255)
        parts=[part("topwear",(60,80,150,255),(40,150,215,255)),part("handwear",hand,(110,160,150,230)),
               part("face",skin,(70,40,185,159))]
        mouth=part("mouth",(190,50,60,255),(110,110,150,120))
        ImageDraw.Draw(mouth.image).rectangle((118,130,142,159),fill=hand)
        if link:
            ImageDraw.Draw(mouth.image).line((130,120,130,130),fill=(40,20,20,255))
        parts+=[mouth,part("front hair",(40,40,50,255),(70,20,185,60))]
        return layers.render(SIZE,parts),parts

    def test_finger_leaves_the_mouth(self):
        for link in (False,True):
            original,parts=self.scene(link)
            result=tidy.rejoin_hands(original,parts)
            self.assertEqual([p.name for p in result],["topwear","handwear","face","mouth","handwear","front hair"])
            mouth,finger=result[3:5]
            self.assertLess(mouth.y+mouth.image.height,131)
            self.assertLessEqual(finger.y,131)
            # It overlaps the hand under the cut, so both can move without a break.
            self.assertGreater(finger.y+finger.image.height,168)
            self.assertIsNone(Image.fromarray(np.abs(np.asarray(layers.render(SIZE,result)).astype(int)
                                                     -np.asarray(original)).astype("uint8")).convert("RGB").getbbox())

    def test_solid_cheek_with_duplicate_finger(self):
        _,parts=self.scene()
        hand=(240,90,80,255)
        parts[1]=part("handwear",hand,(118,140,142,230))
        parts[3]=part("mouth",(250,215,200,255),(110,92,150,139),(118,140,142,159))
        draw=ImageDraw.Draw(parts[3].image)
        draw.rectangle((112,120,148,130),fill=(140,30,45,255))
        draw.rectangle((118,140,142,159),fill=hand)
        original=layers.render(SIZE,parts)
        fixed=tidy.rejoin_hands(original,parts)
        self.assertEqual(fixed[4].name,"handwear")
        self.assertEqual(tidy.canvas(fixed[3],SIZE)[148,130,3],0)
        self.assertEqual(layers.render(SIZE,fixed).tobytes(),original.tobytes())
        rig=layers.rig_parts(fixed)
        self.assertEqual([p.name for p in rig[3:5]],["mouth_open","mouth_close"])
        for lip in rig[3:5]:
            self.assertLessEqual(lip.y+lip.image.height,140)
        self.assertEqual(layers.render(SIZE,rig[:3]+rig[4:]).tobytes(),original.tobytes())
        parts[1]=part("handwear","blue",(118,140,142,230))
        self.assertEqual(len(tidy.rejoin_hands(original,parts)),len(parts))

    def test_bangs_occlude_one_iris(self):
        eye=part("right irides B","red",(100,70,128,98))
        hair=part("front hair","blue",(95,60,130,100))
        self.assertTrue(layers.occluded([eye,hair]))
        self.assertFalse(layers.occluded([hair,eye]))
        hair.opacity=100
        self.assertFalse(layers.occluded([eye,hair]))

    def test_previews_hide_the_eye_that_the_model_hides(self):
        """Preview copies may have the irises merged into the whites."""
        import tempfile
        from pathlib import Path
        import limbs,rig_project
        white=part("eyewhite",(250,250,250,255),(60,70,90,100),(130,70,160,100))
        iris=part("irides","red",(62,71,88,99),(132,71,158,99))
        lash=part("eyelash","black",(60,66,90,72),(130,66,160,72))
        for right,covered in ((165,True),(125,False)):
            parts=[part("face",(230,200,180,255),(20,20,230,230)),white,iris,lash,part("front hair","blue",(100,40,right,110))]
            self.assertEqual(layers.occluded(parts),covered)
            self.assertEqual(layers.occluded(layers.rig_parts(parts)),covered)
            with tempfile.TemporaryDirectory() as tmp:
                source=Path(tmp)/"rig-source"/"character.psd"
                copy=Path(tmp)/"previews"/"resting-stable-eyes"/"character.psd"
                merged=layers.preview_eyes(parts)
                self.assertNotIn("irides",[p.name for p in merged])
                for path,rows in ((source,layers.rig_parts(parts)),(copy,merged)):
                    path.parent.mkdir(parents=True)
                    layers.save(path,SIZE,rows)
                for path in (source,copy):
                    self.assertEqual(rig_project.hides(path),covered)
                    self.assertEqual("seeThroughEyes" in rig_project.changes(tmp,path,100),covered)
        # Only a real hood asks for smaller turns of the head.
        self.assertFalse(layers.hooded(parts))
        def reach(**how):
            return max(k["value"] for c in limbs.gesture("listen",**how)["curves"] if c["parameter"]=="ParamAngleX" for k in c["keys"])
        self.assertLess(reach(hood=True),.75*reach())

    def test_the_lining_of_a_hood_goes_on_behind_the_hair(self):
        import seams
        lining=part("hood back","orange",(10,10,60,230))
        hair=part("front hair","blue",(50,10,200,230))
        def right(name):
            p=seams.pad_hidden(SIZE,[layers.Part(name,lining.image,lining.x,lining.y),hair],24)[0]
            return p.x+p.image.width
        self.assertGreater(right("hood back"),right("neck"))

    def test_no_extrusion_into_inner_corner(self):
        import seams
        body=part("topwear","black",(10,40,180,55),(10,55,30,180))
        face=part("face","white",(20,40,180,180))
        result=seams.pad_hidden(SIZE,[body,face],8)
        alpha=tidy.canvas(result[0],SIZE)[:,:,3]
        self.assertEqual(alpha[57,80],255)
        self.assertEqual(alpha[58,80],0)

    def test_normal_mouth_is_unchanged(self):
        original,parts=self.scene()
        parts[3]=part("mouth",(190,50,60,255),(110,110,150,120))
        original=layers.render(SIZE,parts)
        result=tidy.rejoin_hands(original,parts)
        self.assertTrue(all(a is b for a,b in zip(result,parts)))
        self.assertEqual(len(result),len(parts))

    def test_moving_features_leave_no_tint_on_hidden_skin(self):
        import seams
        size=(384,384)
        def rect(name,xy,wh,tone):
            return layers.Part(name,Image.new("RGBA",wh,tone),*xy)
        skin=rect("face",(40,40),(300,300),(253,225,215,252))
        surfaces=[rect("back hair",(20,20),(340,340),"navy"),skin]
        details=[rect(name,(148,y),(55,8),"maroon")
                 for y,name in zip((80,115,169,215,254),("eyebrow","eyelash","irides","nose","mouth"))]
        original=layers.render(size,[surfaces[0],rect("face",(40,40),(300,300),(251,220,209,253)),*details])
        clean=tidy.tidy(original,surfaces+details)
        for profile in ("Advanced","Balanced","Simple"):
            parts=seams.prepare(size,clean,profile,reference=original)
            face=next(p for p in parts if p.name=="face")
            area=np.s_[70:285,125:230]
            self.assertTrue(np.array_equal(tidy.canvas(face,size)[area],tidy.canvas(skin,size)[area]),profile)
            for detail in details:
                self.assertEqual(next(p for p in parts if p.name==detail.name).image.tobytes(),detail.image.tobytes())

    def test_borders(self):
        light,dark=(230,200,180,255),(50,60,90,255)
        original=layers.render(SIZE,[part("face",light,(20,20,235,235)),part("front hair",dark,(20,20,235,120))])
        # Ragged cut, a stray island and a faint fringe in the wrong colour.
        face=part("face",light,(20,100,235,235))
        hair=part("front hair",dark,(20,20,235,120))
        pixels=np.array(hair.image)
        pixels[118:121,40:60,3]=0
        pixels[60:62,100:103,3]=0
        pixels[121:123,21:235]=(255,0,0,90)
        under=np.array(face.image)
        under[55:70,95:110]=light
        hair.image=Image.fromarray(pixels)
        face.image=Image.fromarray(under)
        eye=part("irides",(20,90,200,255),(100,170,110,180))
        shown=layers.render(SIZE,[layers.Part("original",original,0,0),eye])
        result=tidy.tidy(shown,[face,hair,eye])
        self.assertEqual([p.name for p in result],["face","front hair","irides"])
        self.assertTrue(np.array_equal(np.asarray(result[2].image.getchannel("A")).sum(),np.asarray(eye.image.getchannel("A")).sum()))
        seen=np.asarray(layers.render(SIZE,result)).astype(int)
        inner=np.s_[22:234,22:234]
        self.assertLess(np.abs(seen-np.asarray(shown))[inner].max(),6)
        alpha=tidy.canvas(result[1],SIZE)[:,:,3]
        self.assertTrue((alpha[60:62,100:103]==255).all())
        self.assertTrue((alpha[118:121,40:60]==255).all())

    def test_regions(self):
        rng=np.random.default_rng(3)
        mask=rng.random((60,70))>.45
        labels,sizes=tidy.regions(mask)
        self.assertEqual(sizes.sum(),mask.sum())
        for a,b in ((np.s_[1:,:],np.s_[:-1,:]),(np.s_[:,1:],np.s_[:,:-1])):
            both=mask[a]&mask[b]
            self.assertTrue((labels[a][both]==labels[b][both]).all())
        left=set(zip(*np.nonzero(mask)))
        count=0
        while left:
            count+=1
            todo=[left.pop()]
            while todo:
                y,x=todo.pop()
                for q in ((y+1,x),(y-1,x),(y,x+1),(y,x-1)):
                    if q in left:
                        left.remove(q)
                        todo.append(q)
        self.assertEqual(np.count_nonzero(sizes),count)


class PixelTests(unittest.TestCase):
    """The quick versions give the same result as the plain ones."""
    def test_masks(self):
        rng=np.random.default_rng(1)
        for r,share in ((1,.9),(2,.95),(5,.99)):
            mask=rng.random((40,50))>share
            def rank(m,kind):
                return np.asarray(Image.fromarray(m).convert("L").filter(kind(2*r+1)))>0
            self.assertTrue(np.array_equal(pixels.wider(mask,r),rank(mask,ImageFilter.MaxFilter)))
            self.assertTrue(np.array_equal(pixels.narrower(~mask,r,True),rank(~mask,ImageFilter.MinFilter)))
            self.assertTrue(np.array_equal(pixels.narrower(~mask,r),rank(np.pad(~mask,r),ImageFilter.MinFilter)[r:-r,r:-r]))

    def test_colour_grows_ring_by_ring(self):
        rng=np.random.default_rng(2)
        h,w=24,30
        data=rng.integers(0,256,(h,w,4),dtype=np.uint8)
        weight=np.where(rng.random((h,w))>.93,rng.integers(1,256,(h,w)),0).astype(np.uint8)
        area=(weight==0)&(rng.random((h,w))>.15)
        plain,load,left=data.astype(int),weight.astype(int),area.copy()
        for _ in range(3):
            colour,heavy=plain.copy(),load.copy()
            for y,x in zip(*np.nonzero(left)):
                near=[(j,i) for j in range(max(0,y-1),min(h,y+2)) for i in range(max(0,x-1),min(w,x+2)) if heavy[j,i]]
                if near:
                    plain[y,x,:3]=[sum(colour[n][c]*heavy[n] for n in near)//sum(heavy[n] for n in near) for c in range(3)]
                    load[y,x],left[y,x]=255,False
        painted=pixels.grow(data,weight,area,3)
        self.assertTrue(np.array_equal(painted,area&~left))
        self.assertTrue(np.array_equal(data,plain))


if __name__=="__main__":
    unittest.main()
