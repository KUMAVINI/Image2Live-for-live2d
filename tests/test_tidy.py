# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import sys
import unittest
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import layers, tidy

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

    def test_normal_mouth_is_unchanged(self):
        original,parts=self.scene()
        parts[3]=part("mouth",(190,50,60,255),(110,110,150,120))
        original=layers.render(SIZE,parts)
        result=tidy.rejoin_hands(original,parts)
        self.assertTrue(all(a is b for a,b in zip(result,parts)))
        self.assertEqual(len(result),len(parts))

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


if __name__=="__main__":
    unittest.main()