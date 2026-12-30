# SPDX-FileCopyrightText: 2026 KUMAVINI
# SPDX-License-Identifier: GPL-3.0-only
"""Motions made of a few poses: how they move in between, ready ones to start from, and their files.

A motion is a dict: name, length, fps, curve, loop, life and keys. The keys are {seconds: pose}. A pose
holds only the parameters that are not at rest. Nothing here needs a window or PSD2Live."""
import json
import math

import numpy as np

import limbs

RATE=30
LONGEST=60.
CURVES=("natural","smooth","linear","hold")
# What one word of the choreographies in limbs means for the model.
WORDS=dict(Smile=("EyeLSmile","EyeRSmile"),Brow=("BrowLY","BrowRY"),Lid=("EyeLOpen","EyeROpen"),
           LeftLid=("EyeLOpen",),RightLid=("EyeROpen",))
SIMPLE={
    "nod":(1.8,False,(),dict(AngleY=((0,0),(.35,-11),(.7,3),(1.05,-9),(1.45,1),(1.8,0)),MouthForm=((0,0),(.7,.5),(1.8,0)))),
    "shake":(2.2,False,(),dict(AngleX=((0,0),(.35,-15),(.8,15),(1.25,-12),(1.65,7),(2.2,0)),Brow=((0,0),(.6,-.3),(2.2,0)))),
}
STARTERS=("nod","shake","headtilt","wink","listen","giggle","startle","shy","thanks","ponder","search","drowse","sway","wave","cheer")


def both(name,value):
    return {f"ParamEyeL{name}":value,f"ParamEyeR{name}":value}


def brows(height=0.,angle=0.):
    return dict(ParamBrowLY=height,ParamBrowRY=height,ParamBrowLAngle=angle,ParamBrowRAngle=angle)


FACES={
    "rest":("기본",{}),
    "smile":("미소",both("Smile",.35)|dict(ParamMouthForm=.8)),
    "laugh":("활짝 웃음",both("Open",.08)|both("Smile",1.)|dict(ParamMouthForm=.9,ParamMouthOpenY=.6,ParamCheek=.3)),
    "surprise":("놀람",both("Open",1.35)|brows(.9)|dict(ParamMouthOpenY=.6,ParamMouthForm=-.45)),
    "wink":("윙크",dict(ParamEyeLOpen=0.,ParamEyeLSmile=.5,ParamEyeRSmile=.3,ParamMouthForm=.85)),
    "closed":("눈 감기",both("Open",0.)),
    "sleepy":("졸림",both("Open",.35)|brows(-.25)|dict(ParamEyeBallY=-.3)),
    "shy":("부끄러움",both("Open",.82)|both("Smile",.25)|dict(ParamCheek=1.,ParamEyeBallX=-.45,ParamEyeBallY=-.35,ParamMouthForm=.35)),
    "sad":("슬픔",both("Open",.75)|brows(-.2,.9)|dict(ParamMouthForm=-.8,ParamEyeBallY=-.35)),
    "angry":("화남",both("Open",.85)|brows(-.7,-.9)|dict(ParamMouthForm=-.7)),
    "pout":("뾰로통",brows(-.3,-.5)|dict(ParamMouthForm=-1.,ParamCheekPuff=1.)),
    "gloom":("우울",both("Open",.7)|brows(-.3,.7)|dict(ParamGloom=1.,ParamMouthForm=-.6,ParamEyeBallY=-.4)),
}
FACE=frozenset(k for _,pose in FACES.values() for k in pose)


def fresh(name="",blank=True):
    """A new motion. The second pose is there to be changed, so the first drag already moves something."""
    return dict(name=name,length=1.6,fps=24,curve="natural",loop=True,life=True,keys={0.:{},.7:{}} if blank else {0.:{}})


def neat(pose,params):
    """Values inside the range of the model. What is at rest is left out."""
    result={}
    for name,value in pose.items():
        p=params.get(name)
        if p:
            value=round(min(p["max"],max(p["min"],float(value))),3)
            if abs(value-p["default"])>1e-6:
                result[name]=value
    return result


def closed(doc):
    """The keys with the end of the motion: back at the first pose, or the last one held."""
    keys=dict(sorted(doc["keys"].items()))
    if max(keys)<doc["length"]:
        keys[doc["length"]]=keys[0.] if doc["loop"] else keys[max(keys)]
    return keys


def lines(keys,params,curve,times):
    """What every parameter does that leaves its rest, at each of the times."""
    at=np.array(sorted(keys),float)
    times=np.asarray(times,float)
    result={}
    for name in dict.fromkeys(k for t in sorted(keys) for k in keys[t]):
        if name not in params:
            continue
        rest=params[name]["default"]
        values=np.array([keys[t].get(name,rest) for t in sorted(keys)],float)
        if (values==rest).all():
            continue
        if len(at)<2:
            result[name]=np.full(times.shape,values[0])
        elif curve=="natural":
            # Flows through poses on the way and slows down only at a turn.
            result[name]=limbs.ease(list(zip(at,values)),at[-1],np.clip(times,0,at[-1]))
        else:
            i=np.clip(np.searchsorted(at,times,side="right")-1,0,len(at)-2)
            u=np.clip((times-at[i])/(at[i+1]-at[i]),0,1)
            u=u*u*(3-2*u) if curve=="smooth" else np.floor(u) if curve=="hold" else u
            result[name]=values[i]+(values[i+1]-values[i])*u
    return result


def pose_at(doc,params,t):
    """The pose at one moment, without what is added to bring it to life."""
    if t in doc["keys"]:
        return dict(doc["keys"][t])
    return neat({k:v[0] for k,v in lines(closed(doc),params,doc["curve"],[t]).items()},params)


def enliven(moves,times,seconds,params):
    """Breathing, a trace of drift, a body that follows the head, and blinks. Poses set by hand stay."""
    def rest(name):
        return np.full(len(times),float(params[name]["default"]))
    calm=np.minimum(1,np.minimum(times,seconds-times)/.6)
    if "ParamBreath" in params and "ParamBreath" not in moves:
        moves["ParamBreath"]=.5-.5*np.cos(2*np.pi*times*max(1,round(seconds/2.6))/seconds)
    for axis,gain,lag in (("X",.32,.16),("Y",.29,.12),("Z",.34,.19)):
        head,body="ParamAngle"+axis,"ParamBodyAngle"+axis
        if head in moves and body in params and body not in moves and seconds>lag:
            late=np.maximum(0,times-lag)*seconds/(seconds-lag)
            moves[body]=(np.interp(late,times,moves[head])-params[head]["default"])*gain+params[body]["default"]
    for name,size,rate,phase in (("ParamAngleX",.7,.37,.1),("ParamAngleZ",.6,.29,.4),("ParamBodyAngleX",.5,.31,.7)):
        if name in params:
            moves[name]=moves.get(name,rest(name))+calm*size*np.sin(2*np.pi*(rate*times+phase))
    lids=[n for n in ("ParamEyeLOpen","ParamEyeROpen") if n in params]
    count=int(seconds/2.4+.35)
    for i in range(count):
        start=(i+.55)*seconds/count
        near=(times>=start-.1)&(times<=start+.45)
        # Eyes that a pose has shut, or that laugh, do not blink as well.
        if any((moves[n][near]<.6).any() for n in lids if n in moves) or any(
                (moves[n][near]>.6).any() for n in ("ParamEyeLSmile","ParamEyeRSmile") if n in moves):
            continue
        shut=np.interp(times,[start,start+.07,start+.12,start+.21,start+.32],[1,0,0,.75,1])
        for n in lids:
            moves[n]=moves.get(n,rest(n))*shut
    return moves


def played(doc,params):
    """Times and the value of every moving parameter, as the motion is saved."""
    seconds=doc["length"]
    times=np.linspace(0,seconds,round(seconds*RATE)+1)
    moves=lines(closed(doc),params,doc["curve"],times)
    if doc["life"]:
        moves=enliven(moves,times,seconds,params)
    return times,{n:np.clip(v,params[n]["min"],params[n]["max"]) for n,v in moves.items()}


def clip(doc,params,name):
    """The motion as PSD2Live takes it. Not marked as repeating, or it is filed with the idle motions."""
    times,moves=played(doc,params)
    return dict(id="own_motion",name=name,duration=doc["length"],fps=RATE,loop=False,enabled=True,
                curves=[dict(parameter=n,keys=[dict(time=round(float(t),4),value=round(float(v),4),interpolation="LINEAR")
                                               for t,v in zip(times,line)]) for n,line in moves.items()])


def moving(doc,params):
    """Whether anything but breathing happens."""
    return bool(lines(closed(doc),params,doc["curve"],np.linspace(0,doc["length"],12)))


def thin(moves,times,params,most=12,near=.13):
    """A few poses that give nearly the same motion."""
    names=list(moves)
    if not names:
        return {0.:{}}
    span=np.array([max(np.ptp(moves[n]),.12*(params[n]["max"]-params[n]["min"])) for n in names])[:,None]
    goal=np.array([moves[n] for n in names])
    chosen=[0,len(times)-1]
    while len(chosen)<most:
        now=np.array([limbs.ease([(times[i],line[i]) for i in sorted(chosen)],times[-1],times) for line in goal])
        error=(np.abs(now-goal)/span).max(0)
        for i in chosen:
            error[np.abs(times-times[i])<.14]=0
        worst=int(error.argmax())
        if error[worst]<near:
            break
        chosen.append(worst)
    return {round(float(times[i]),2):neat({n:line[i] for n,line in zip(names,goal)},params) for i in sorted(chosen)}


def ends(doc):
    """Take the last key as the end of the motion. It comes back by itself when it equals the first."""
    keys=doc["keys"]
    last=max(keys)
    doc["length"]=last
    doc["loop"]=len(keys)>1 and keys[last]==keys[0.]
    if doc["loop"]:
        del keys[last]
    return doc


def starter(key,params,hood=False):
    """An editable motion from the choreographies of this app."""
    seconds,_,_,poses=SIMPLE.get(key) or limbs.ACTING[key]
    times=np.arange(round(seconds*RATE)+1)/RATE
    moves={}
    for word,line in poses.items():
        for name in WORDS.get(word,(word,)):
            name="Param"+name
            if name in params:
                # Large rolls show the lower edge of a hood.
                gain=dict(ParamAngleZ=.42,ParamAngleX=.63).get(name,1) if hood else 1
                moves[name]=limbs.ease(line,seconds,times)*gain
    doc=fresh(blank=False)
    doc["keys"]=thin(moves,times,params)
    return ends(doc)


def glimpse(key,params):
    """Stands for a motion that is not made of poses, as long as nobody has played it."""
    doc=fresh(blank=False)
    if key=="talk":
        doc["keys"]={i*.2:neat(dict(ParamMouthOpenY=v),params) for i,v in enumerate((0,.7,.2,.9,.1,.6,.3,.8))}
    return doc


def peak(doc,params):
    """The most telling pose, for a small picture."""
    def weight(pose):
        return sum(abs(v-params[n]["default"])/(params[n]["max"]-params[n]["min"]) for n,v in pose.items() if n in params)
    return max(doc["keys"].values(),key=weight)


def louder(doc,params,factor):
    """Every pose larger or smaller."""
    return dict(doc,keys={t:neat({n:params[n]["default"]+(v-params[n]["default"])*factor for n,v in pose.items() if n in params},params)
                          for t,pose in doc["keys"].items()})


def paced(doc,factor):
    """The same motion slower or faster."""
    length=round(min(LONGEST,max(.4,doc["length"]*factor)),2)
    factor=length/doc["length"]
    return dict(doc,length=length,keys={round(t*factor,3):pose for t,pose in doc["keys"].items()})


def write(doc,params):
    """The file of a motion. Earlier versions of this app can open it too."""
    keys=closed(doc)
    used=[n for n in dict.fromkeys(n for pose in keys.values() for n in pose) if n in params]
    return dict(name=doc["name"],fps=doc["fps"],duration=doc["length"],curve=doc["curve"],loop=doc["loop"],life=doc["life"],
                samples=[dict(time=t,values={n:pose.get(n,params[n]["default"]) for n in used}) for t,pose in keys.items()])


def read(data,params,strict=True):
    """A motion from its file. Raises ValueError when it does not fit the model.

    Not strict: the motion of another character leaves out what this one cannot move."""
    try:
        keys={}
        for sample in data["samples"]:
            t=float(sample["time"])
            pose={str(n):float(v) for n,v in sample["values"].items()}
            if not 0<=t<=LONGEST or not all(math.isfinite(v) for v in pose.values()):
                raise ValueError
            keys[round(t,3)]=pose
        name,fps=str(data["name"]).strip()[:64],int(data["fps"])
        if not name or not 1<=fps<=60 or len(keys)<2 or min(keys)!=0 or max(keys)<.2:
            raise ValueError
    except (KeyError,TypeError,ValueError,AttributeError,OverflowError):
        raise ValueError("모션 파일이 아니거나 내용이 손상됐어요.") from None
    unknown=next((n for pose in keys.values() for n in pose if n not in params),None)
    if unknown and strict:
        raise ValueError("이 모델에 없는 파라미터가 있어요. "+unknown)
    curve=data.get("curve")
    doc=dict(name=name,fps=fps,length=max(keys),curve=curve if curve in CURVES else "linear",loop=False,
             life=bool(data.get("life",False)),keys={t:neat(pose,params) for t,pose in keys.items()})
    if len(keys)>40:
        # Motions of early versions hold every single frame.
        times=np.array(sorted(keys))
        doc["keys"]=thin(lines(keys,params,"linear",times),times,params,24,.05)
        doc["curve"]="natural"
    # A motion that ends where it began and stops there says so.
    return doc if data.get("loop") is False else ends(doc)


def name(path):
    """The name in the file of a motion."""
    try:
        return str(json.loads(path.read_text("utf-8-sig"))["name"])[:64] or path.stem
    except (OSError,ValueError,LookupError,TypeError):
        return path.stem


def load(path,params,strict=True):
    try:
        data=json.loads(path.read_text("utf-8-sig"))
    except (OSError,ValueError):
        raise ValueError("모션 파일을 읽을 수 없어요.") from None
    return read(data,params,strict)
