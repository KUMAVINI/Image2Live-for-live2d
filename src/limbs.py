# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""More motions: separate arms and legs, give a full body a skeleton, add clips.

Everything here is optional. When a check fails the model stays as it was made
before, so a picture never ends up with less than before."""
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageFilter

import layers
import people

NAME="body.psd2live"
# PSD2Live takes "skirt" for bottomwear, but not this.
SKIRT="hip skirt"
# PSD2Live's own motions, by the key used in this app.
NATIVE={"headtilt":"HeadTilt","sway":"Sway","idlecute":"IdleCute","shy":"Shy",
        "wave":"Wave","cheer":"Cheer","crouch":"Crouch","weightshift":"WeightShift","legkick":"LegKick"}
BASIC={"idle":"Idle","blink":"Blink","nod":"Nod","shake":"Shake","talk":"Talk"}
# Motions of this app. Its talking replaces the one of PSD2Live, in which only the mouth moves.
PERFORMANCE={"listen":"Listen","wink":"Wink","startle":"Startle","giggle":"Giggle","ponder":"Ponder","drowse":"Drowse","search":"Search","thanks":"Thanks"}
OWN={**NATIVE,"talk":"Talk",**PERFORMANCE}
ARMS=("wave","cheer")
LEGS=("crouch","weightshift","legkick")
ANYONE=("headtilt","sway","idlecute","shy")
# Seconds in which PSD2Live blends its own motions in and out.
FADE=1.


# Seconds, whether it repeats, blinks, and key poses (time, value) for each parameter.
# The eyes lead, the head follows, then the body and at last the arms. Small and never quite still.
ACTING={
    "listen":(4.2,False,(.42,2.95),dict(
        EyeBallX=((0,0),(.23,.32),(.65,.12),(1.03,0),(3.5,0)),
        AngleX=((0,0),(.68,6),(1.3,4),(2.7,3),(3.9,0)),
        AngleZ=((0,0),(.92,-5),(2.4,-4),(3.7,0)),
        AngleY=((0,0),(.9,3),(1.35,-7),(1.73,1),(2.05,-4),(2.42,1),(3.9,0)),
        Brow=((0,0),(.67,.32),(1.4,.08),(2,.25),(3,0)),
        MouthForm=((0,0),(1.1,.25),(2.3,.6),(3.92,0)))),
    "wink":(3.,False,(2.25,),dict(
        AngleX=((0,0),(.5,-3),(1.04,7),(1.4,5.6),(2.5,0)),
        AngleZ=((0,0),(.48,2),(1.,-9),(1.36,-7.3),(1.7,-8),(2.58,0)),
        AngleY=((0,0),(.6,2),(1.1,-3.5),(1.62,1.5),(2.8,0)),
        LeftLid=((0,1),(.76,1),(.9,0),(1.29,0),(1.56,1),(3,1)),
        RightLid=((0,1),(.8,1),(1.1,.88),(1.5,1),(3,1)),
        BrowRY=((0,0),(.86,.36),(1.6,.13),(2,0)),
        MouthForm=((0,0),(.94,.85),(1.8,.7),(2.8,0)),
        Cheek=((0,0),(1.2,.32),(2.6,0)),Smile=((0,0),(1,.52),(1.7,.28),(2.5,0)))),
    "startle":(3.5,False,(.4,1.66,2.07),dict(
        EyeBallX=((0,0),(.24,-.48),(.6,-.32),(1.1,-.28),(1.32,.09),(2.4,0)),
        AngleX=((0,0),(.26,1),(.66,-10),(1,-7),(1.48,-8),(2.45,2),(3.3,0)),
        AngleY=((0,0),(.34,-3),(.62,9),(.94,5),(1.5,6),(2.34,-3),(3.32,0)),
        AngleZ=((0,0),(.72,5),(1,3),(1.88,4),(3.14,0)),
        Brow=((0,0),(.31,-.22),(.6,.85),(1.41,.56),(2.41,-.2),(3.3,0)),
        MouthOpenY=((0,0),(.48,0),(.72,.55),(1.2,.32),(1.64,.3),(2,0)),
        MouthForm=((0,0),(.57,-.46),(1.5,-.32),(2.82,0)))),
    "giggle":(3.8,False,(.38,2.92),dict(
        AngleY=((0,0),(.73,4),(1.08,-6),(1.36,2),(1.63,-5),(1.9,1),(2.35,-2),(3.65,0)),
        AngleZ=((0,0),(.78,4),(1.65,6.8),(2.2,5),(3.5,0)),
        Lid=((0,1),(.73,.9),(.99,.08),(1.81,.05),(2.34,.84),(2.7,1)),
        Smile=((0,0),(.9,.9),(1.86,1),(2.85,.36),(3.6,0)),
        MouthForm=((0,0),(.78,.88),(2,.84),(3,.55),(3.65,0)),
        MouthOpenY=((0,0),(.69,0),(.95,.58),(1.22,.11),(1.5,.47),(1.87,.1),(2.15,.25),(2.54,0)),
        Cheek=((0,0),(1.5,.3),(3.6,0)))),
    "ponder":(5.,False,(.58,3.12),dict(
        EyeBallX=((0,0),(.3,.42),(1.8,.33),(2.06,.08),(2.78,.1),(3.06,0)),
        EyeBallY=((0,0),(.34,.38),(2.7,.25),(3.18,0)),
        AngleX=((0,0),(1.12,7),(2.82,5),(3.49,-2),(4.8,0)),
        AngleZ=((0,0),(1.3,-7),(2.93,-8),(3.78,2),(4.8,0)),
        AngleY=((0,0),(1.28,3),(2.7,1),(3.06,-3),(3.48,6),(4.11,2),(4.8,0)),
        BrowLY=((0,0),(.9,.48),(2.95,.26),(3.5,.6),(4.5,0)),
        BrowRY=((0,0),(1.15,-.2),(2.9,-.09),(3.55,.49),(4.5,0)),
        MouthForm=((0,0),(1,-.28),(3,-.12),(3.65,.6),(4.9,0)))),
    "drowse":(5.6,False,(4.24,4.65),dict(
        Lid=((0,1),(.72,.48),(1.06,.81),(1.94,.29),(2.26,.52),(2.96,0),(3.59,0),(3.78,1),(5.6,1)),
        AngleZ=((0,0),(1.9,-3),(3.38,-8),(3.92,2),(4.37,-1),(5.46,0)),
        AngleY=((0,0),(.82,-4),(1.2,-1),(2.1,-6),(2.42,-4),(3.41,-13),(3.62,-12),(3.95,5),(4.3,-2),(5.4,0)),
        Brow=((0,0),(2.95,-.24),(3.6,-.14),(3.92,.61),(5.2,0)),
        EyeBallY=((0,0),(1.5,-.27),(3.44,-.3),(3.87,.12),(4.52,0)))),
    "search":(4.6,False,(1.68,3.59),dict(
        EyeBallX=((0,0),(.16,0),(.32,-.59),(.8,-.21),(1.4,-.26),(1.65,.56),(2.26,.23),(2.9,.29),(3.17,0)),
        EyeBallY=((0,0),(.34,.12),(1.36,.08),(1.65,-.22),(2.86,-.11),(3.2,0)),
        AngleX=((0,0),(.24,0),(.86,-11),(1.27,-9),(1.57,-9),(2.31,12),(2.72,10),(3.14,10),(3.91,-1),(4.5,0)),
        AngleY=((0,0),(.8,3),(1.7,-1),(2.45,-4),(3.67,1),(4.5,0)),
        AngleZ=((0,0),(1.1,3),(2.45,-5),(3.06,-4),(4.3,0)),
        Brow=((0,0),(.56,.27),(1.7,0),(2.38,.39),(3.8,0)))),
    "thanks":(4.,False,(3.42,),dict(
        Lid=((0,1),(.67,1),(.94,0),(2.22,0),(2.61,1),(4,1)),
        AngleY=((0,0),(.54,2),(1.43,-14),(1.98,-13),(2.85,2),(3.8,0)),
        AngleZ=((0,0),(.46,-2),(1.52,.6),(2.27,0),(2.99,-3),(3.87,0)),
        BodyAngleY=((0,0),(.67,1),(1.61,-6),(2.11,-5),(3.08,.7),(3.81,0)),
        Smile=((0,0),(.71,.66),(2.45,.72),(3.9,0)),
        MouthForm=((0,0),(.59,.73),(2.61,.66),(3.85,0)))),
    # Not marked as repeating, or PSD2Live files it with the idle motions.
    "talk":(6.,False,(.9,2.75,4.7),dict(
        # Two sentences. The mouth shuts between words, the head stresses some of them.
        MouthOpenY=((.3,0),(.42,.6),(.55,.25),(.7,.8),(.85,.3),(1.,.6),(1.12,.05),(1.25,.05),(1.38,.7),(1.52,.35),(1.68,.75),(1.85,.2),(2.,.5),(2.2,0),
                    (2.75,0),(2.88,.65),(3.02,.3),(3.18,.85),(3.35,.4),(3.5,.65),(3.65,.1),(3.8,.55),(3.95,.25),(4.1,.75),(4.25,.05),(4.4,.05),(4.55,.6),(4.7,.3),(4.88,.7),(5.1,.25),(5.35,0)),
        MouthForm=((.2,0),(.45,.2),(.7,.5),(1.,-.1),(1.4,.4),(1.7,.1),(2.2,.45),(2.7,.4),(3.2,.1),(3.5,.5),(3.8,-.1),(4.1,.5),(4.6,.2),(5.3,.5),(5.9,0)),
        AngleY=((.1,0),(.5,-3),(.75,2),(1.2,-1),(1.7,3),(2.2,-2),(2.7,0),(3.2,3.5),(3.6,-1),(4.1,2.5),(4.6,-2),(4.9,1.5),(5.4,-2.5),(5.9,0)),
        AngleX=((.1,0),(.9,4),(1.9,2),(2.6,-1),(3.3,-5),(4.3,-3),(5.1,1),(5.9,0)),AngleZ=((.1,0),(1.,-2.5),(2.1,-1),(3.1,3),(4.2,2),(5.2,-1),(5.9,0)),
        BodyAngleX=((.1,0),(1.1,1.8),(2.4,.3),(3.4,-2),(4.6,-1),(5.9,0)),BodyAngleZ=((.2,0),(1.2,-1),(3.3,1.3),(5.,.2),(5.9,0)),
        EyeBallX=((.1,0),(.6,.1),(2.3,.05),(2.6,-.25),(3.2,-.15),(3.5,.05),(5.9,0)),EyeBallY=((2.2,0),(2.5,.15),(3.1,0)),
        Brow=((.2,0),(.65,.35),(1.1,.1),(1.65,.3),(2.3,0),(3.1,.45),(3.7,.1),(4.1,.3),(5.2,0)),Smile=((.3,0),(1.9,.15),(2.5,.3),(3.2,.1),(4.8,.15),(5.3,.3),(5.9,0)),
        ArmRA=((.2,0),(1.2,1.5),(3.,.5),(4.2,2),(5.9,0)),ArmLA=((.2,0),(1.3,1),(3.3,2),(5.9,0)))),
    "headtilt":(3.2,False,(.32,2.3),dict(
        EyeBallX=((.1,0),(.3,-.35),(1.9,-.3),(2.2,0)),EyeBallY=((.1,0),(.3,.12),(1.9,.1),(2.2,0)),
        AngleZ=((.15,0),(.32,.8),(.9,-4.2),(1.2,-3.6),(1.95,-4),(2.65,.5),(3.,0)),
        AngleX=((.15,0),(.85,-5),(1.95,-4),(2.7,0)),AngleY=((.15,0),(.4,-2.5),(.95,2),(1.95,1),(2.7,0)),
        BodyAngleZ=((.3,0),(1.1,-4),(2.1,-4.2),(2.95,0)),BodyAngleX=((.3,0),(1.1,1.5),(2.1,1),(2.95,0)),
        Smile=((.5,0),(1.,.45),(1.9,.45),(2.4,0)),MouthForm=((.5,0),(1.,.6),(1.95,.6),(2.6,0)),Brow=((.2,0),(.6,.35),(1.9,.25),(2.5,0)),
        ArmLA=((.4,0),(1.3,3),(2.2,2.6),(3.,0)),ArmRA=((.4,0),(1.3,-1),(2.2,-.8),(3.,0)),SkelWeight=((.3,0),(1.2,-.3),(2.1,-.3),(3.,0)))),
    "sway":(5.,False,(1.5,3.6),dict(
        BodyAngleX=((.1,0),(.8,4),(1.9,-4),(3.,4),(4.1,-2.2),(4.8,0)),BodyAngleZ=((.1,0),(.95,-2.6),(2.05,2.6),(3.15,-2.6),(4.2,1.4),(4.9,0)),
        AngleX=((0,0),(.65,5),(1.75,-5),(2.85,5),(3.95,-3),(4.7,0)),AngleZ=((.15,0),(1.05,4.5),(2.15,-4.5),(3.25,4.5),(4.3,-2),(4.95,0)),
        AngleY=((.1,0),(.5,1.5),(1.3,-1),(1.7,1.5),(2.4,-1),(2.8,1.5),(3.5,-1),(4.6,0)),
        EyeBallX=((0,0),(.55,.2),(1.6,-.2),(2.7,.2),(3.8,-.1),(4.6,0)),
        Smile=((.2,0),(.8,.45),(3.9,.45),(4.6,0)),MouthForm=((.2,0),(.8,.6),(3.9,.6),(4.7,0)),
        SkelWeight=((.1,0),(.85,.4),(1.95,-.4),(3.05,.4),(4.15,-.2),(4.9,0)),
        ArmRA=((.2,0),(1.1,-1),(2.2,4.5),(3.3,-1),(4.3,2),(4.95,0)),ArmLA=((.2,0),(1.1,4.5),(2.2,-1),(3.3,4.5),(4.3,0),(4.95,0)),
        ArmRB=((.3,0),(1.3,-1),(2.4,4),(3.5,-1),(4.95,0)),ArmLB=((.3,0),(1.3,4),(2.4,-1),(3.5,4),(4.95,0)))),
    "shy":(4.4,False,(.45,1.95,3.4),dict(
        # Looks away, peeks back once, then recovers.
        EyeBallX=((.1,0),(.35,-.55),(1.8,-.5),(2.1,.15),(2.75,.15),(3.,-.3),(3.4,-.2),(3.7,0)),
        EyeBallY=((.1,0),(.35,-.35),(1.8,-.3),(2.1,.2),(2.75,.2),(3.,-.3),(3.7,0)),
        AngleX=((.15,0),(.8,-8),(1.85,-7),(2.45,-3),(2.8,-3),(3.2,-5),(4.1,0)),AngleY=((.15,0),(.8,-8),(1.85,-8.5),(2.45,-4.5),(2.8,-4.5),(3.2,-7),(4.1,0)),
        AngleZ=((.15,0),(.95,-5),(1.9,-5.5),(2.5,-7),(2.9,-7),(3.3,-4),(4.2,0)),
        BodyAngleX=((.3,0),(1.1,-2.5),(1.6,-1.2),(2.2,-2.5),(2.8,-1.5),(3.4,-2),(4.3,0)),BodyAngleZ=((.3,0),(1.1,2),(3.,2.2),(4.3,0)),
        BodyAngleY=((.3,0),(1.1,-2),(3.,-1.8),(4.3,0)),Cheek=((.3,0),(1.,1),(3.2,1),(4.2,0)),
        Smile=((.6,0),(1.2,.25),(2.2,.4),(3.2,.25),(3.9,0)),MouthForm=((.4,0),(.9,-.15),(1.8,-.1),(2.4,.6),(3.1,.5),(4.1,0)),
        Brow=((.2,0),(.7,.3),(1.8,.25),(2.3,.5),(3.2,.2),(4.,0)),Lid=((.2,1),(.7,.78),(1.8,.8),(2.2,.95),(3.1,.8),(3.8,1)),
        SkelKneesIn=((.4,0),(1.2,.22),(3.1,.25),(4.2,0)),
        ArmRA=((.35,0),(1.2,5),(2.,4),(3.,5),(4.2,0)),ArmLA=((.35,0),(1.2,5),(2.,6),(3.,5),(4.2,0)),
        ArmRB=((.45,0),(1.3,-8),(2.1,-6),(3.1,-8),(4.25,0)),ArmLB=((.45,0),(1.3,-8),(2.1,-9.5),(3.1,-8),(4.25,0)))),
    "wave":(3.4,False,(.3,2.55),dict(
        AngleZ=((.1,0),(.3,-1),(.85,6),(1.3,5),(1.8,6.5),(2.3,5.5),(3.1,0)),AngleX=((.1,0),(.8,-3),(2.3,-2.5),(3.,0)),
        AngleY=((.1,0),(.35,-2),(.85,3),(1.3,1.5),(1.8,3),(2.3,2),(3.1,0)),
        BodyAngleZ=((.2,0),(1.,1.8),(1.5,1.2),(2.,1.8),(2.4,1.5),(3.25,0)),BodyAngleX=((.2,0),(1.,-1.5),(2.4,-1.2),(3.25,0)),
        Smile=((.3,0),(.8,.6),(2.3,.6),(2.9,0)),MouthForm=((.2,0),(.7,.9),(2.4,.8),(3.1,0)),MouthOpenY=((.5,0),(.8,.35),(1.9,.3),(2.3,0)),
        Brow=((.1,0),(.5,.5),(2.2,.3),(2.9,0)),SkelWeight=((.1,0),(.9,.3),(2.3,.3),(3.2,0)),
        # The elbow stays low and the forearm waves beside the face.
        ArmRA=((.1,0),(.25,-2),(.8,27),(1.5,25),(2.35,27),(3.,-1),(3.3,0)),
        ArmRB=((.15,0),(.3,6),(.9,146),(1.15,128),(1.4,147),(1.65,129),(1.9,146),(2.15,133),(2.4,138),(3.05,3),(3.35,0)),
        HandR=((.2,0),(.55,-10),(1.,22),(1.25,0),(1.5,23),(1.75,1),(2.,21),(2.3,8),(2.7,-6),(3.3,0)),
        ArmLA=((.3,0),(1.1,2),(2.4,1.5),(3.3,0)))),
    "cheer":(3.,False,(.2,2.5),dict(
        SkelCrouch=((.1,0),(.38,.22),(.58,0),(.86,.12),(1.06,0),(1.3,.1),(1.6,0)),SkelHop=((.5,0),(.68,.16),(.86,0),(1.,0),(1.16,.12),(1.32,0)),
        SkelKneesIn=((.1,0),(.38,.45),(.58,0),(.86,.25),(1.06,0),(1.3,.25),(1.65,.12),(2.2,.12),(2.8,0)),
        AngleY=((.1,0),(.38,-5),(.72,6),(.92,2.5),(1.2,5.5),(1.5,3),(2.1,3.5),(2.8,0)),AngleZ=((.3,0),(.85,-3.5),(1.35,3.5),(1.95,1.5),(2.7,0)),
        BodyAngleY=((.1,0),(.42,-2),(.76,2),(1.,.5),(1.26,1.8),(2.1,1),(2.85,0)),BodyAngleZ=((.3,0),(.9,-1.2),(1.4,1.2),(2.1,.4),(2.8,0)),
        Smile=((.3,0),(.65,.85),(2.,.8),(2.6,0)),MouthForm=((.2,0),(.6,1),(2.1,.9),(2.8,0)),MouthOpenY=((.4,0),(.68,.7),(1.3,.55),(1.9,.35),(2.3,0)),
        Brow=((.1,0),(.4,-.1),(.7,.7),(2.,.4),(2.6,0)),
        # Fists beside the shoulders, pumped twice.
        ArmRA=((.1,0),(.38,3),(.75,32),(.95,25),(1.2,31),(1.45,26),(2.05,27),(2.65,-1),(2.9,0)),
        ArmLA=((.12,0),(.4,3),(.78,33),(.98,25),(1.23,32),(1.48,26),(2.08,27),(2.68,-1),(2.92,0)),
        ArmRB=((.1,0),(.38,10),(.8,146),(1.,134),(1.25,147),(1.5,137),(2.05,138),(2.7,4),(2.95,0)),
        ArmLB=((.12,0),(.4,10),(.83,147),(1.03,134),(1.28,147),(1.53,137),(2.08,138),(2.73,4),(2.95,0)),
        HandR=((.2,0),(.6,-8),(.95,24),(1.3,14),(2.,18),(2.4,-4),(2.95,0)),HandL=((.2,0),(.63,-8),(.98,24),(1.33,14),(2.,18),(2.43,-4),(2.95,0)))),
    "crouch":(3.,False,(.5,2.1),dict(
        # Knees together, or the legs bow outwards.
        SkelCrouch=((.2,0),(.95,.34),(1.25,.29),(1.8,.31),(2.5,0)),SkelKneesIn=((.2,0),(.95,.75),(1.25,.65),(1.8,.68),(2.5,0)),
        AngleY=((.1,0),(.8,-7),(1.3,-3),(1.8,-3.5),(2.3,3),(2.8,0)),AngleZ=((.2,0),(1.1,4),(1.8,4.5),(2.7,0)),AngleX=((.2,0),(1.,3),(1.8,3),(2.6,0)),
        BodyAngleY=((.2,0),(.9,-2.5),(1.3,-1.6),(1.85,-1.8),(2.45,1.2),(2.9,0)),BodyAngleZ=((.3,0),(1.2,1),(1.9,1),(2.8,0)),
        EyeBallY=((.05,0),(.35,-.3),(1.,.1),(1.8,.15),(2.4,0)),Smile=((.7,0),(1.2,.45),(1.8,.45),(2.3,0)),MouthForm=((.6,0),(1.2,.6),(1.9,.6),(2.6,0)),
        ArmRA=((.25,0),(1.1,10),(1.4,8),(1.9,8.5),(2.75,0)),ArmLA=((.28,0),(1.13,10),(1.43,8),(1.93,8.5),(2.78,0)),
        ArmRB=((.35,0),(1.2,-5),(1.9,-3),(2.6,3),(2.95,0)),ArmLB=((.38,0),(1.23,-5),(1.93,-3),(2.63,3),(2.95,0)))),
    "weightshift":(5.,False,(1.3,3.1),dict(
        SkelWeight=((.2,0),(1.2,.7),(2.2,.62),(3.4,-.55),(3.9,-.5),(4.8,0)),
        BodyAngleZ=((.2,0),(1.25,-1.8),(2.2,-1.6),(3.4,1.8),(3.95,1.6),(4.85,0)),BodyAngleX=((.2,0),(1.2,2.2),(2.2,2),(3.4,-2.2),(3.95,-2),(4.85,0)),
        AngleZ=((.3,0),(1.4,3.6),(2.3,3),(3.55,-3.6),(4.05,-3),(4.9,0)),AngleX=((.05,0),(.8,4),(2.1,2.5),(3.,-5),(3.9,-3.5),(4.7,0)),
        AngleY=((.1,0),(.7,-2),(1.6,1.2),(2.6,-1.8),(3.7,1.2),(4.7,0)),EyeBallX=((0,0),(.3,.35),(1.2,.1),(2.3,.1),(2.5,-.4),(3.4,-.1),(4.3,0)),
        MouthForm=((.5,0),(1.4,.35),(3.9,.35),(4.7,0)),Smile=((.8,0),(1.6,.2),(3.8,.2),(4.5,0)),
        ArmRA=((.4,0),(1.5,-.5),(2.5,0),(3.7,4),(4.2,3.4),(4.95,0)),ArmLA=((.4,0),(1.5,4),(2.5,3.4),(3.7,-.5),(4.95,0)),
        ArmRB=((.5,0),(1.7,-1),(2.7,0),(3.9,3),(4.95,0)),ArmLB=((.5,0),(1.7,3),(2.7,2),(3.9,-1),(4.95,0)))),
    "legkick":(3.8,False,(.4,3.),dict(
        # Taps the ground twice with one foot, looking at it.
        LegRB=((.4,0),(.9,15),(1.15,8),(1.4,17),(1.7,8),(2.,16),(2.7,-1),(3.1,0)),LegRA=((.4,0),(.95,3),(2.05,3),(2.8,0)),
        FootR=((.45,0),(.95,10),(1.2,2),(1.45,11),(1.75,2),(2.05,9),(2.8,0)),SkelWeight=((.1,0),(.7,.5),(2.3,.5),(3.4,0)),
        EyeBallX=((.1,0),(.35,-.3),(2.,-.25),(2.4,.1),(3.,0)),EyeBallY=((.1,0),(.35,-.5),(2.,-.45),(2.4,.1),(3.,0)),
        AngleY=((.15,0),(.8,-8),(1.4,-7),(2.,-8),(2.7,1),(3.4,0)),AngleX=((.15,0),(.8,-5),(2.,-4.5),(2.8,0)),AngleZ=((.2,0),(.95,4),(1.5,3),(2.1,4.5),(3.1,0)),
        BodyAngleZ=((.2,0),(1.,1.8),(2.2,1.8),(3.3,0)),BodyAngleX=((.2,0),(1.,1.6),(2.2,1.5),(3.3,0)),
        MouthForm=((.6,0),(1.2,.3),(2.2,.4),(3.2,0)),Lid=((.1,1),(.6,.8),(2.,.8),(2.5,1)),
        ArmRA=((.3,0),(1.1,7),(1.6,5.5),(2.2,7),(3.4,0)),ArmLA=((.3,0),(1.1,9),(1.6,7.5),(2.2,9),(3.4,0)),
        ArmRB=((.4,0),(1.3,3),(1.8,1),(2.4,3),(3.6,0)),ArmLB=((.4,0),(1.3,4),(1.8,2),(2.4,4),(3.6,0)))),
}


def ease(poses,seconds,times):
    """A smooth line through key poses that slows down at every turn."""
    first,last=poses[0][1],poses[-1][1]
    poses=[(t,v) for t,v in poses if 0<t<seconds]
    t,v=(np.array(a,float) for a in zip((0.,first),*poses,(float(seconds),last)))
    step=np.diff(t)
    slope=np.diff(v)/step
    tangent=np.zeros(len(t))
    for i in range(1,len(t)-1):
        a,b=slope[i-1],slope[i]
        if a*b>0:
            w1,w2=2*step[i]+step[i-1],step[i]+2*step[i-1]
            tangent[i]=(w1+w2)/(w1/a+w2/b)
    i=np.clip(np.searchsorted(t,times,side="right")-1,0,len(step)-1)
    h,u=step[i],(times-t[i])/step[i]
    return ((1+2*u)*(1-u)**2*v[i]+u*(1-u)**2*h*tangent[i]+u*u*(3-2*u)*v[i+1]+u*u*(u-1)*h*tangent[i+1])


def gesture(key,known=None,hop=1.,hood=False):
    """A motion clip of this app. `known` limits it to parameters the model has."""
    if key=="idlecute":
        # Repeats without a seam, so it is made of whole waves.
        seconds,loop,blinks=9.,True,(1.8,5.1,5.42)
        times=np.arange(round(seconds*20)+1)/20
        def wave(size,turns=1,lag=0.):
            return size*np.sin(2*np.pi*(turns*times/seconds-lag))
        curves=dict(Breath=.5-.5*np.cos(6*np.pi*times/seconds),
            AngleZ=2.+wave(4.,1,.08)+wave(1.2,3,.2),AngleX=wave(5.,1,.3)+wave(1.5,2),AngleY=wave(2.2,2,.1)+wave(1.,3,.45),
            BodyAngleX=wave(3.,1,.02)+wave(.8,3,.3),BodyAngleZ=wave(2.4,1,.14),BodyAngleY=wave(1.,3,.25),
            EyeBallX=wave(.22,1,.24)+wave(.08,2),EyeBallY=wave(.08,2,.3),Smile=.18+wave(.1,1,.2),MouthForm=.35+wave(.15,1,.2),
            Brow=.1+wave(.08,2,.1),SkelWeight=wave(.35,1,.04),SkelUpperBody=wave(.8,1,.12),
            ArmRA=2.5+wave(1.6,1,.2)+wave(.5,3,.35),ArmLA=2.5-wave(1.6,1,.24)+wave(.5,3,.38),
            ArmRB=wave(1.6,1,.28)-1,ArmLB=-wave(1.6,1,.32)-1,HandR=wave(1.5,1,.34),HandL=-wave(1.5,1,.38))
        lid=np.ones(len(times))
    else:
        seconds,loop,blinks,poses=ACTING[key]
        hz=30 if key in PERFORMANCE else 20
        times=np.arange(round(seconds*hz)+1)/hz
        curves={name:ease(p,seconds,times) for name,p in poses.items()}
        if key in PERFORMANCE:
            # Keep the lining down behind the collar. Large rolls reveal its
            # hidden lower edge on hooded portraits.
            if hood:
                for axis,gain in (("AngleZ",.42),("AngleX",.63)):
                    if axis in curves:
                        curves[axis]*=gain
            # The torso settles after the head. Hair uses the rig's physics.
            for axis,gain,lag in (("X",.32,.16),("Y",.29,.12),("Z",.34,.19)):
                primary="Angle"+axis
                if primary in curves and "Body"+primary not in curves:
                    q=np.maximum(0,times-lag)*seconds/(seconds-lag)
                    curves["Body"+primary]=np.interp(q,times,curves[primary])*gain
        lid=curves.pop("Lid",np.ones(len(times)))
        if "SkelHop" in curves:
            curves["SkelHop"]=curves["SkelHop"]*hop
        # Breathing and a trace of drift go on beneath the acting.
        calm=np.minimum(1,np.minimum(times,seconds-times)/.6)
        curves["Breath"]=(.5-.5*np.cos(2*np.pi*times*round(seconds/2.6)/seconds))
        for name,size,rate,lag in (("AngleX",.7,.37,.1),("AngleZ",.6,.29,.4),("BodyAngleX",.5,.31,.7)):
            curves[name]=curves.get(name,0)+calm*size*np.sin(2*np.pi*(rate*times+lag))
    lids=(curves.pop("LeftLid",lid),curves.pop("RightLid",lid))
    values={}
    for name,line in curves.items():
        for full in dict(Smile=("EyeLSmile","EyeRSmile"),Brow=("BrowLY","BrowRY")).get(name,(name,)):
            values["Param"+full]=[(float(t),float(v)) for t,v in zip(times,line)]
    for full,late,lid in (("ParamEyeLOpen",0.,lids[0]),("ParamEyeROpen",.02,lids[1])):
        # Lids fall fast and rise slower.
        points={round(float(t),3):float(v) for t,v in zip(times,lid)}
        for b in blinks:
            b+=late
            points={t:v for t,v in points.items() if not b<t<b+.32}
            level=float(np.interp(b,times,lid))
            points.update({round(b+d,3):level*v for d,v in ((0.,1.),(.07,0.),(.12,0.),(.21,.75),(.32,1.))})
        values[full]=sorted(points.items())
    return dict(id="gesture_"+key,name=OWN[key],duration=seconds,fps=30,loop=loop,enabled=True,
                curves=[dict(parameter=name,keys=[dict(time=round(t,4),value=round(v,4),interpolation="LINEAR") for t,v in line])
                        for name,line in values.items() if known is None or name in known])


def mask(part,size):
    plane=Image.new("L",size)
    plane.paste(part.image.getchannel("A"),(part.x,part.y))
    return np.asarray(plane)


def box(area):
    ys,xs=np.nonzero(area)
    return int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1


def islands(solid):
    """The two areas that make up nearly all of a layer, left one first."""
    from tidy import regions
    labels,sizes=regions(solid)
    order=np.argsort(sizes)[::-1]
    if len(order)<3 or sizes[order[1]]<.2*sizes[order[0]] or sizes[order[:2]].sum()<.93*sizes.sum():
        return None
    pair=[labels==i for i in order[:2]]
    return sorted(pair,key=lambda a:np.nonzero(a)[1].mean())


def cut(part,size,pair,overlap=None):
    """Two parts from one. Soft edges and specks go to the nearer area."""
    alpha=mask(part,size)
    left,right=pair
    near=np.zeros(alpha.shape,np.float32)
    for radius in (3,12,48,192):
        blur=ImageFilter.BoxBlur(radius)
        a,b=(np.asarray(Image.fromarray(v).convert("L").filter(blur),np.float32) for v in pair)
        near=np.where(near==0,a-b,near)
    side=np.where(left,True,np.where(right,False,near>=0))
    result=[]
    # Sides are the character's own, as PSD2Live reads them.
    for keep,word in ((side,"right"),(~side,"left")):
        if overlap is not None:
            keep=keep|overlap
        image=Image.new("RGBA",size)
        image.paste(part.image,(part.x,part.y))
        image.putalpha(Image.fromarray(np.where(keep,alpha,0).astype(np.uint8)))
        rect=image.getchannel("A").getbbox()
        if not rect:
            return None
        result.append(layers.Part(part.name.strip()+" "+word,image.crop(rect),rect[0],rect[1],part.visible,part.opacity))
    return result


def parting(part,size):
    """Where joined legs come apart: a column for each row, the top of the gap, and the top of
    the dark line that is drawn above it. None when they are not clearly apart."""
    solid=mask(part,size)>128
    l,t,r,b=box(solid)
    width,height=r-l,b-t
    # Follow the gap between the legs upwards from the feet.
    gap={}
    middle=None
    for y in range(b-1,t-1,-1):
        line=np.flatnonzero(np.diff(np.concatenate(([0],solid[y].astype(np.int8),[0]))))
        runs=[(s,e) for s,e in zip(line[::2].tolist(),line[1::2].tolist()) if e-s>=max(3,.04*width)]
        spaces=[(a[1],c[0]) for a,c in zip(runs,runs[1:])]
        if not spaces:
            if middle is None and y>b-1-.15*height:
                continue  # One foot reaches lower than the other.
            break
        # The first gap is the widest, later rows continue the same one.
        space=max(spaces,key=lambda v:v[1]-v[0]) if middle is None else min(spaces,key=lambda v:abs(sum(v)/2-middle))
        if middle is not None and abs(sum(space)/2-middle)>.06*width+3:
            break
        middle=sum(space)/2
        gap[y]=middle
    if len(gap)<.45*height or not .25*width<middle-l<.75*width:
        return None
    column=np.arange(size[0])[None,:]
    line=np.full(size[1],middle)
    top=min(gap)
    for y in range(size[1]):
        line[y]=gap.get(y,middle if y<top else gap[max(gap)])
    # Above the gap the legs often touch along a dark line, which belongs to neither one.
    strip=seam(size)
    plane=Image.new("RGBA",size)
    plane.paste(part.image,(part.x,part.y))
    light=np.asarray(plane.convert("L").filter(ImageFilter.BoxBlur(1)),np.float32)
    crease,missed=top,0
    for y in range(top-1,max(t,top-round(.35*height)),-1):
        near=round(line[crease])
        l1,r1=max(l,near-strip),min(r,near+strip+1)
        dark=l1+int(light[y,l1:r1].argmin())
        beside=min(light[y,max(l,dark-4*strip):max(l,dark-2*strip)+1].max(),light[y,min(r-1,dark+2*strip):dark+4*strip+1].max())
        if beside-light[y,dark]<40:
            missed+=1
            if missed>strip//2:
                break
            continue
        missed=0
        line[y:crease]=dark+.5
        crease=y
    line[:crease]=line[crease]
    return line,top,crease


def seam(size):
    """Half the strip that both legs keep where they are cut apart."""
    return max(3,round(8*max(size)/1024))


def split_legs(part,size):
    """Two legs, also when they join at the hips. None when they are not clearly apart."""
    solid=mask(part,size)>128
    if not solid.any():
        return None
    pair=islands(solid)
    if pair:
        return cut(part,size,pair)
    found=parting(part,size)
    if found is None:
        return None
    line,_,crease=found
    off=np.arange(size[0])[None,:]-line[:,None]
    left=solid&(off<0)
    # Both legs keep a strip across the cut, so bending does not open it.
    overlap=(np.abs(off)<seam(size))&(np.arange(size[1])[:,None]<=crease)
    return cut(part,size,(left,solid&~left),overlap)


def hips(part,size):
    """What stays between two legs that were cut apart, so they can open. None when they never touched."""
    if islands(mask(part,size)>128):
        return None
    line,gap,crease=parting(part,size)
    # Just past the point where the legs meet; lower down it would hang between them.
    bottom=min(gap,crease+2*seam(size))
    alpha=mask(part,size)
    top=box(alpha>128)[1]
    middle=float(np.median(line[top:bottom+1]))
    rows=np.arange(size[1])[:,None]
    off=np.arange(size[0])[None,:]-middle
    down=np.clip((rows-top)/max(1,bottom-top),0,1)
    keep=(rows<bottom)&(np.abs(off)<.21*part.image.width*np.sqrt(1-down**2.5))
    image=Image.new("RGBA",size)
    image.paste(part.image,(part.x,part.y))
    if crease<bottom:
        # The dark line between the legs would stay behind on the hips. Cloth goes there instead.
        wide=4*seam(size)
        colour=np.array(image)
        soft=np.asarray(image.filter(ImageFilter.BoxBlur(seam(size)//2)),np.float32)
        for y in range(max(top,crease-wide),bottom):
            l,r=max(0,round(line[y])-wide),min(size[0]-1,round(line[y])+wide)
            if alpha[y,l]>128 and alpha[y,r]>128:
                share=np.linspace(0,1,r-l+1)[:,None]
                cloth=soft[y,l,:3]*(1-share)+soft[y,r,:3]*share
                # Fades in above the line and at both sides.
                mix=np.minimum(1,4*np.minimum(share,1-share))*min(1,(y-crease+wide)/wide)
                colour[y,l:r+1,:3]=colour[y,l:r+1,:3]*(1-mix)+cloth*mix
                alpha=alpha if alpha.flags.writeable else alpha.copy()
                alpha[y,l:r+1]=255
        image=Image.fromarray(colour)
    image.putalpha(Image.fromarray(np.where(keep,alpha,0).astype(np.uint8)))
    rect=image.getchannel("A").getbbox()
    return layers.Part("hips",image.crop(rect),rect[0],rect[1]) if rect else None


def shorts(part,size):
    """Whether a garment has two legs of its own. Those would have to move along."""
    solid=mask(part,size)>128
    if not solid.any():
        return False
    l,t,r,b=box(solid)
    for share in (.75,.88):
        line=np.flatnonzero(np.diff(np.concatenate(([0],solid[round(t+share*(b-t)-.5)].astype(np.int8),[0]))))
        if sum(e-s>=.2*(r-l) for s,e in zip(line[::2].tolist(),line[1::2].tolist()))>1:
            return True
    return False


def trousers(size,parts):
    """Trousers often arrive twice, as bottomwear and as legwear. One layer has to bend.

    None when a long skirt hides the legs."""
    names=[p.name.strip().lower() for p in parts]
    if names.count("bottomwear")!=1 or names.count("legwear")!=1:
        return list(parts)
    low,legs=parts[names.index("bottomwear")],parts[names.index("legwear")]
    if not low.visible or low.opacity!=255 or not legs.visible or legs.opacity!=255:
        return list(parts)
    a,b=mask(low,size)>128,mask(legs,size)>128
    if not a.any() or not b.any():
        return list(parts)
    top,bottom=box(b)[1],box(b)[3]
    if box(a)[3]<top+.55*(bottom-top):
        return list(parts)
    if split_legs(low,size) is None:
        return None
    from part_editor import merge_parts
    first,second=sorted((parts.index(low),parts.index(legs)))
    if second!=first+1:
        # Another layer lies between them, so the hidden one goes.
        return [p for p in parts if p is not legs] if (b&~a).sum()<.1*b.sum() else None
    merged,_=merge_parts(list(parts),parts.index(legs),[first,second])
    return merged


def restore(size,parts,raw):
    """Take back what the AI drew under the clothes, for limbs that will move on their own.

    The colour added to close seams is only good while it stays hidden."""
    if [p.name for p in separate(size,parts)]==[p.name for p in parts]:
        return list(parts)
    first={}
    for p in raw:
        first.setdefault(p.name.strip().lower(),[]).append(p)
    covered=np.zeros((size[1],size[0]),np.uint8)
    near=2*max(1,round(3*max(size)/1024))+1
    result=[]
    for p in reversed(parts):
        old=first.get(p.name.strip().lower(),[])
        if p.name.strip().lower() in ("handwear","legwear","bottomwear","footwear") and len(old)==1 and p.visible and p.opacity==255:
            planes=[]
            for q in (p,old[0]):
                plane=Image.new("RGBA",size)
                plane.paste(q.image,(q.x,q.y))
                planes.append(np.array(plane))
            now,drawn=planes
            hidden=covered>8
            # The outline of the clothes above also ended up on the limb.
            edge=np.asarray(Image.fromarray(hidden).convert("L").filter(ImageFilter.MaxFilter(near)))>0
            colour=edge&(drawn[:,:,3]>128)
            now[colour,:3]=drawn[colour,:3]
            now[hidden,3]=np.where(drawn[hidden,3]>16,drawn[hidden,3],0)
            image=Image.fromarray(now)
            rect=image.getchannel("A").getbbox()
            if rect:
                p=layers.Part(p.name,image.crop(rect),rect[0],rect[1])
        result.append(p)
        if p.visible:
            covered=np.maximum(covered,(mask(p,size).astype(np.int32)*p.opacity//255).astype(np.uint8))
    return result[::-1]


def separate(size,parts):
    """Give each arm and leg its own layer where the pose allows joints to bend.

    Raised, folded or cropped limbs stay as they are."""
    given=list(parts)
    joined=trousers(size,given)
    parts=given if joined is None else joined
    names=[p.name.strip().lower() for p in parts]
    def only(name):
        return parts[names.index(name)] if names.count(name)==1 else None
    body=only("topwear")
    legs,arms,feet=only("legwear"),only("handwear"),only("footwear")
    if body is None or legs is None:
        return given
    for p in (body,legs):
        if not p.visible or p.opacity!=255 or not (mask(p,size)>128).any():
            return given
    w,h=size
    torso=box(mask(body,size)>128)
    center=(torso[0]+torso[2])/2
    def fits(pair,low):
        a,b=pair
        ends=[(p.x,p.y,p.x+p.image.width,p.y+p.image.height) for p in pair]
        return ((a.x+a.image.width/2)<center<(b.x+b.image.width/2) and
                all(y1<h-3 and y1-y0>=low*(x1-x0) for x0,y0,x1,y1 in ends) and
                .5<(ends[0][3]-ends[0][1])/(ends[1][3]-ends[1][1])<2)
    change={}
    skirt="bottomwear" in names
    pair=split_legs(legs,size) if joined is not None and not (skirt and shorts(parts[names.index("bottomwear")],size)) else None
    if pair and fits(pair,1.6):
        change[id(legs)]=pair
        if feet is not None:
            # A shoe that stays behind would come off its leg.
            two=islands(mask(feet,size)>128)
            shoes=cut(feet,size,two) if two and feet.visible and feet.opacity==255 else None
            if shoes and all(abs(s.x+s.image.width/2-(p.x+p.image.width/2))<.3*w for s,p in zip(shoes,pair)):
                change[id(feet)]=shoes
            else:
                change.clear()
    if id(legs) not in change and len(parts)!=len(given):
        parts=given
    if id(legs) in change:
        middle=None if skirt else hips(legs,size)
        if middle:
            change[id(legs)]=[middle,*pair]
    if arms is not None and arms.visible and arms.opacity==255:
        two=islands(mask(arms,size)>128)
        pair=cut(arms,size,two) if two else None
        # Hands below the shoulders, arms along the body.
        if pair and fits(pair,1.) and all(p.y>=torso[1]-.03*h for p in pair):
            change[id(arms)]=pair
    result=[]
    for p in parts:
        result.extend(change.get(id(p),[p]))
    return result


def sided(names):
    """Whether arms and legs have a left and a right layer."""
    known={n.strip().lower() for n in names}
    return tuple({k+" left",k+" right"}<=known or {k+"-l",k+"-r"}<=known for k in ("handwear","legwear"))


def bounce(bones,size,top):
    """How much of the hop fits, so the head stays below the edge of the canvas."""
    # A full hop lifts the body by about a sixth of the legs.
    lift=max((.17*(bones["leg_lower_"+s]["tail"][1]-bones["leg_upper_"+s]["head"][1])
              for s in "lr" if {"leg_lower_"+s,"leg_upper_"+s}<=bones.keys()),default=0)
    peak=lift*max(v for _,v in ACTING["cheer"][3]["SkelHop"])
    return max(0.,min(1.,(top-.02*size[1])/peak)) if peak>0 else 1.


def elbow(part,size,bone):
    """The upper arm and the forearm, which share a round piece at the joint.

    A sleeve that folds as one layer tears on the inside of the elbow. None when the joint
    lies outside the arm."""
    alpha=mask(part,size)
    start,joint=np.array(bone["head"],float),np.array(bone["tail"],float)
    length=np.hypot(*(joint-start))
    if length<4:
        return None
    way=(joint-start)/length
    ys,xs=np.mgrid[:size[1],:size[0]]
    along=(xs-joint[0])*way[0]+(ys-joint[1])*way[1]
    across=(ys-joint[1])*way[0]-(xs-joint[0])*way[1]
    row=across[(alpha>128)&(np.abs(along)<1)]
    if not len(row) or row.min()>-1 or row.max()<1:
        return None
    radius=max(-row.min(),row.max())+1
    if radius>length:
        return None
    away=np.hypot(along,across)
    image=Image.new("RGBA",size)
    image.paste(part.image,(part.x,part.y))
    result=[]
    # The upper arm needs little of it. What bends with the joint would fray.
    for keep,name in ((along<=0)|(away<=.4*radius),part.name),((along>=0)|(away<=radius),part.name.lower().replace("handwear","forearm")):
        piece=image.copy()
        piece.putalpha(Image.fromarray(np.where(keep,alpha,0).astype(np.uint8)))
        rect=piece.getchannel("A").getbbox()
        if not rect:
            return None
        result.append(layers.Part(name,piece.crop(rect),rect[0],rect[1]))
    return result


def drawn_smile(rows):
    """Only the matching, bottom-aligned crops made by mouth.smile_pair."""
    for a,b,c in zip(rows,rows[1:],rows[2:]):
        if (a[0],b[0],c[0])!=("mouth_open","mouth_close","handwear"):
            continue
        extra=max(1,round(.18*b[3][1]))
        if (a[1]==b[1] and a[2]+extra==b[2] and a[3]==(b[3][0],b[3][1]+extra)
                and b[2]+b[3][1]<=c[2]):
            return True
    return False


def preserve_smile(server):
    """Blend geometry only. Leave the native lip visibility and timing intact."""
    target="mesh:ArtMeshMouthOpen"
    axes=server.call("workspace_inspect",scope="objects",target=target)["axes"]
    if set(axes)!={"ParamMouthForm","ParamMouthOpenY","ParamMouthPressLipOpen"}:
        return
    if 1 not in axes["ParamMouthOpenY"] or 0 not in axes["ParamMouthPressLipOpen"]:
        return
    changes=[]
    for form in axes["ParamMouthForm"]:
        full=dict(ParamMouthForm=form,ParamMouthOpenY=1,ParamMouthPressLipOpen=0)
        for value in axes["ParamMouthOpenY"]:
            if 0<=value<1:
                changes.append({"target":target,"op":"paste","from":full,"ratio":.72,
                                "key":full|dict(ParamMouthOpenY=value),"channels":["geometry"]})
    if changes:
        server.edit("keyform_apply",changes=changes)


def begin(server,source,percent,hood):
    """Import a PSD with the settings of the finished model, in place of what the server had loaded.

    hood keeps covered eyes from showing through, also under hair."""
    source=Path(source).resolve()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        parts=[]
        rows=layers.outline(source)[1]
        if any(row[0]==people.NAME for row in rows):
            size,parts=layers.read(source)
            source=Path(tmp)/source.name
            layers.save(source,size,[p for p in parts if p.name!=people.NAME])
        server.refresh()
        server.edit("project_import_psd",path=str(source),modifiers="custom",
                    preset=dict(headStrength=percent/100,bodyStrength=percent/100),discard_unsaved=True)
        still(server,parts,Path(tmp)/"other.png")
    if hood:
        for entry in server.call("modifier_stack")["entries"]:
            if entry["type"] in ("eye.see-through","brow.see-through") and entry["enabled"]:
                server.edit("modifier_enable",id=entry["id"],enabled=False)
    if drawn_smile(rows):
        try:
            preserve_smile(server)
        except (LookupError,RuntimeError) as exc:
            print("Kept the fitted mouth:",exc,flush=True)


def still(server,parts,file):
    """Add the other people as pictures of their own, outside the rig.

    As a layer of the PSD they would hang on the head and swing far around it."""
    for i,p in enumerate(parts):
        if p.name!=people.NAME or not p.visible:
            continue
        image=p.image.copy()
        image.putalpha(image.getchannel("A").point(lambda v:v*p.opacity//255))
        # PSD2Live trims a clear margin before it places the middle.
        box=image.getbbox()
        if not box:
            continue
        image.crop(box).save(file)
        # Next to the closest layer that made it into the model, first below and then above.
        for near,front in [(q,True) for q in parts[:i][::-1]]+[(q,False) for q in parts[i+1:]]:
            found=[m["layerId"] for m in server.call("workspace_inspect",scope="objects",query=near.name)["items"]
                   if m.get("name")==near.name and m.get("layerId")]
            if found:
                server.edit("layer_import_images",paths=[str(file.resolve())],anchor_layer_id=found[0],in_front=front,
                            at=[p.x+(box[0]+box[2])/2,p.y+(box[1]+box[3])/2])
                break


def parameters(server):
    """The parameters this model has, with their values at rest."""
    known,offset={},0
    while offset is not None:
        page=server.call("workspace_inspect",scope="parameters",offset=offset,limit=64)
        known.update((p["id"],p.get("default",0.)) for p in page["items"])
        offset=page.get("next")
    return known


def cloth(server,settings):
    """Let the renamed skirt swing as PSD2Live had set it up."""
    mesh=server.call("object_find",find=SKIRT,kinds=["mesh"])["matches"][0]["id"]
    for config in settings:
        config=json.loads(json.dumps(config).replace(config["targets"][0],mesh))
        server.edit("modifier_add",type="simulation",config=config,targets=[dict(kind="mesh",id=mesh)])


def motions(server):
    """The motions of the loaded project that PSD2Live keeps as modifiers, by name."""
    return {e["config"]["name"]:e for e in server.call("modifier_stack")["entries"] if e["type"]=="motion"}


def stem(name):
    """Readable file names. Other programs list the motions by them."""
    return name[0].lower()+name[1:]


def put(server,clips,share=100):
    """Add motions, or replace the ones with the same name. Returns the names of those that made it."""
    if share!=100:
        from seams import weaken
        for clip in clips:
            weaken(clip,share)
    clips={c["name"]:c for c in clips}
    done=[]
    # The usual operation builds the whole model again for every motion. Modifiers go in together.
    try:
        old=motions(server)
        fresh=[c for name,c in clips.items() if name not in old]
        if old and fresh:
            targets=next(iter(old.values()))["targets"]
            server.edit("modifier_add_group",group="Motions",entries=[dict(type="motion",config=dict(fade_in=FADE,fade_out=FADE,file=stem(c["name"]))|c,targets=targets) for c in fresh])
            done+=[c["name"] for c in fresh]
        for name in [n for n in clips if n in old]:
            server.edit("modifier_update",type="motion",id=old[name]["id"],config=old[name]["config"]|dict(file=stem(name))|{k:v for k,v in clips[name].items() if k!="id"})
            done.append(name)
    except (RuntimeError,LookupError) as exc:
        print("Motions one by one:",exc,flush=True)
    for name in [n for n in clips if n not in done]:
        try:
            clip=dict(clips[name])
            clip.pop("file",None)
            clip["id"]=next((c["id"] for c in server.call("motion_list").get("clips",[]) if c["name"]==name),clip["id"])
            server.edit("motion_put",clip=clip)
            done.append(name)
        except RuntimeError as exc:
            print("Motion not available:",name,exc,flush=True)
    return done


def project(source,target,percent=100,hood=False,wanted=None,skip=(),share=100,plain=None,use=None):
    """A PSD2Live project with more motions, and joints for separate limbs. Returns the motions.

    percent is the range of the rig, share that of the motions. plain(server) sees the model as PSD2Live
    makes it. use(server,added) sees the finished one before it is saved, and may take motions out again."""
    from rig_project import Server
    # The server may still hold its store for a moment after it ends.
    with tempfile.TemporaryDirectory(dir=Path(target).parent,ignore_cleanup_errors=True) as tmp:
        tmp=Path(tmp)
        with Server(tmp/"store") as server:
            added=assemble(server,tmp,source,percent,hood,wanted,skip,share,plain)
            if use:
                use(server,added)
            saved=tmp/NAME
            server.edit("project_save_as",path=str(saved.resolve()))
        saved.replace(target)
    return added


def assemble(server,tmp,source,percent=100,hood=False,wanted=None,skip=(),share=100,plain=None):
    """Load a PSD with more motions, and joints for separate limbs, into a server. Returns the motions.

    wanted is one motion, several, or None for those of a new model."""
    from motion import RETIRED
    if wanted is None:
        skip=(*skip,*RETIRED)
    else:
        wanted={wanted} if isinstance(wanted,str) else set(wanted)
    size,parts=layers.read(source)
    names=[p.name.strip().lower() for p in parts]
    arms,legs=sided(names)
    moves=legs and "bottomwear" in names
    folds=arms and all(n in names for n in ("handwear left","handwear right"))
    settings,bones=[],{}
    if moves or folds:
        # PSD2Live ties the legs to any bottomwear and the feet stay behind. Under another
        # name they are free, and the swing of the skirt is carried over.
        try:
            begin(server,source,percent,False)
            if plain:
                plain(server)
                plain=None
            if folds:
                bones={b["id"]:b for b in server.call("skeleton_propose")["spec"]["bones"]}
            settings=[] if not moves else [e["config"] for e in server.call("modifier_stack")["entries"] if e["type"]=="simulation" and e["enabled"]
                      and {k.get("object_name","").strip().lower() for k in e["owned_keyforms"]}=={"bottomwear"}]
        except (RuntimeError,LookupError) as exc:
            print("Could not prepare the limbs:",exc,flush=True)
            moves=folds=False
    halves={n:elbow(parts[names.index(n)],size,bones["arm_upper_"+n[9]]) for n in ("handwear left","handwear right")
            if folds and "arm_upper_"+n[9] in bones}
    # Joints of the whole arm. PSD2Live would look for new ones in the upper half.
    joints=bones if len(halves)==2 and all(halves.values()) else None
    top=min((p.y for p in parts if p.visible),default=0)
    def fill(arms,legs,settings=(),joints=None):
        return build(server,size,top,wanted,skip,arms,legs,settings,joints,share,layers.hooded(parts))
    for joints in (joints,None) if joints else (None,):
        if not moves and not joints:
            break
        free=tmp/"character.psd"
        changed=[]
        for n,p in zip(names,parts):
            if n=="bottomwear" and moves:
                p=layers.Part(SKIRT,p.image,p.x,p.y,p.visible,p.opacity)
            changed.extend(halves[n] if joints and n in halves else [p])
        layers.save(free,size,changed)
        try:
            begin(server,free,percent,hood)
            return fill(arms,legs and (moves or "bottomwear" not in names),settings,joints)
        except (RuntimeError,LookupError) as exc:
            print("Arms bend as one piece:" if joints else "Legs stay still under the skirt:",exc,flush=True)
    begin(server,source,percent,hood)
    if plain:
        plain(server)
    return fill(arms,legs and "bottomwear" not in names)


def build(server,size,top,wanted,skip,arms,legs,settings,joints,share,hood=False):
    """Joints and motions for the loaded model."""
    server.edit("settings_update",changes=dict(atlasSize=2048))
    bones={}
    if arms or legs:
        spec=server.call("skeleton_propose")["spec"]
        if joints:
            for b in spec["bones"]:
                if b["id"] in joints:
                    b.update(head=joints[b["id"]]["head"],tail=joints[b["id"]]["tail"])
                if b["id"] in ("arm_fore_l","arm_fore_r"):
                    side="left" if b["id"][-1]=="l" else "right"
                    b["drawables"]=[server.call("object_find",find="forearm "+side,kinds=["mesh"])["matches"][0]["id"]]
        server.edit("skeleton_put",spec=spec)
        bones={b["id"]:b for b in spec["bones"]}
        bound={k for k,b in bones.items() if b["drawables"]}
        arms=arms and {"arm_upper_l","arm_upper_r"}<=bound
        legs=legs and {"leg_upper_l","leg_upper_r"}<=bound
    if settings:
        cloth(server,settings)
    known=parameters(server)
    keys=[key for key in OWN if not (wanted is not None and key not in wanted or key in skip or key in ARMS and not arms or key in LEGS and not legs)]
    done=put(server,[gesture(key,known,bounce(bones,size,top),hood) for key in keys],share)
    return [key for key in keys if OWN[key] in done]


def command(*args):
    import rigging
    subprocess.run([str(rigging.JAVA),"-Djava.awt.headless=true","--enable-native-access=ALL-UNNAMED",
        "-cp",str(rigging.ROOT/"app/*"),"io.github.psd2live.MainKt",*map(str,args),"--lang","en"],
        cwd=rigging.ROOT,check=True,creationflags=subprocess.CREATE_NO_WINDOW)


def export(server,target,folder,**settings):
    """Files of the loaded project."""
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    server.edit("project_export_target",target=target,output_directory=str(folder.resolve()),settings={k:str(v) for k,v in settings.items()})


def resting(server,folder):
    """The loaded model before it moves."""
    known=motions(server)
    export(server,"png-sequence",folder,size=512,fps=1,clip=next(n for n in ("Nod","Shake","Blink","Idle") if n in known))
    with Image.open(sorted(Path(folder).rglob("*.png"))[0]) as im:
        return im.convert("RGBA")


def loose(image):
    """Share of the picture that is not connected to the body."""
    from tidy import regions
    sizes=regions(np.asarray(image.getchannel("A"))>128)[1]
    return 1-sizes.max()/max(1,sizes.sum())


def holds(server,clip,folder,rest):
    """False when a limb comes off the body during a motion."""
    export(server,"png-sequence",folder,size=256,fps=5,clip=NATIVE[clip])
    for path in Path(folder).rglob("*.png"):
        with Image.open(path) as im:
            if loose(im.convert("RGBA"))>rest+.01:
                return False
    return True


def difference(picture,wanted):
    a,b=(np.asarray(im.convert("RGBA"),np.float32) for im in (picture,wanted.resize(picture.size,Image.Resampling.BOX)))
    a,b=a[:,:,:3]*a[:,:,3:]/255,b[:,:,:3]*b[:,:,3:]/255
    return float(np.abs(a-b).mean())


def upgrade(source,out,percent,hood):
    """The model with more motions, not yet in use: Cubism files in `out` and the project beside them.

    Returns the motions, and how far the resting pose is from the picture before and after."""
    import mouth
    import rigging
    out=Path(out)
    out.mkdir(parents=True)
    size,parts=layers.read(source)
    # At rest the mouth is shut.
    picture=layers.render(size,[p for p in parts if p.name!=mouth.OPEN])
    poses={}
    def finish(server,added):
        if any(sided([p.name for p in parts])):
            rest=loose(picture)
            broken=[k for k in added if k in ARMS+LEGS+("shy",) and not holds(server,k,out.parent/k,rest)]
            if broken:
                print("Left out, a limb comes off:",", ".join(broken),flush=True)
                names={OWN[k] for k in broken}
                for clip in server.call("motion_list")["clips"]:
                    if clip["name"] in names:
                        server.edit("motion_delete",id=clip["id"])
                added[:]=[k for k in added if k not in broken]
        for name,entry in motions(server).items():
            if not entry["config"].get("file"):
                server.edit("modifier_update",type="motion",id=entry["id"],config=entry["config"]|dict(file=stem(name)))
        poses["new"]=resting(server,out.parent/"new")
        for target in ("cmo3","moc3"):
            export(server,target,out)
    added=project(source,out.parent/NAME,percent,hood,plain=lambda server:poses.update(old=resting(server,out.parent/"old")),use=finish)
    rigging.validate(out,"character")
    return added,difference(poses["old"],picture),difference(poses["new"],picture)


def extend(folder,source,cubism,percent,hood,ready=None):
    """Replace the finished model by one with more motions, if nothing is lost.

    ready is the outcome of upgrade() with its folder, when that was started earlier."""
    import motion
    folder=Path(folder)
    before=motion.catalog(cubism.parent,cubism.name)
    with tempfile.TemporaryDirectory(dir=folder,ignore_cleanup_errors=True) as tmp:
        tmp=Path(tmp)
        out,(added,old,new)=ready or (tmp/"Cubism",upgrade(source,tmp/"Cubism",percent,hood))
        after=motion.catalog(out.parent,out.name)
        lost=before.keys()-after.keys()
        if lost or not added:
            raise ValueError("motions lost: "+", ".join(sorted(lost)) if lost else "no new motion")
        print(f"Resting pose difference: {old:.2f} before, {new:.2f} after",flush=True)
        if new>old*1.15+.25:
            raise ValueError("the resting pose changed")
        report=cubism/"character.psd2live.json"
        if report.is_file():
            shutil.copyfile(report,out/report.name)
        spare=tmp/"plain"
        cubism.rename(spare)
        try:
            out.rename(cubism)
        except OSError:
            spare.rename(cubism)
            raise
        (out.parent/NAME).replace(folder/NAME)
    print("Added motions:",", ".join(added),flush=True)


def project_for(folder):
    """What exports and new motions start from."""
    import rigging
    made=Path(folder)/NAME
    return made if made.is_file() else rigging.source_for(folder)


def clip_name(source,clip):
    """A project lists its motions by name, a PSD by key."""
    return {**BASIC,**OWN}.get(clip,clip) if Path(source).suffix.lower()==".psd2live" else clip


def render(source,clip,dest,percent,fps):
    """Frames of a motion from the finished project, or from a PSD for a motion of this app."""
    from rig_project import changes
    from rigging import PREVIEW
    source=Path(source)
    if source.suffix.lower()==".psd2live":
        command("export",source,"--target","png-sequence","--output",dest,"--name","character",
                "--set",f"size={PREVIEW}","--set",f"fps={fps}","--set","clip="+clip_name(source,clip))
        return
    made=source.parent/f"even-{clip}-{percent}.psd2live"
    if not made.is_file() or made.stat().st_mtime<source.stat().st_mtime:
        hood="seeThroughEyes" in changes(source.parent,source,100)
        if clip not in project(source,made,100,hood,clip,share=percent):
            made.unlink()
            raise ValueError("Motion not available: "+clip)
    command("export",made,"--target","png-sequence","--output",dest,"--name","character",
            "--set",f"size={PREVIEW}","--set",f"fps={fps}","--set","clip="+OWN[clip])

