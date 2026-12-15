"""Frame-by-frame 2D motion-graphics scene renderer for Clipo.
Renders independent moving layers at 15 fps and streams raw frames to FFmpeg.
"""
from PIL import Image, ImageDraw, ImageFont
import math, re, subprocess
from pathlib import Path

SW, SH, RATE = 540, 960, 15
BG=(247,246,239); INK=(27,31,34); GREEN=(36,157,99); MINT=(181,222,193); ORANGE=(239,166,77)
def ft(n,b=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if b else "")+".ttf",n)
def wrap(draw, text, f, width):
    out=[]; line=""
    for word in text.upper().split():
        test=(line+" "+word).strip()
        if draw.textbbox((0,0),test,font=f)[2] <= width: line=test
        else:
            if line: out.append(line)
            line=word
    if line: out.append(line)
    if line: out.append(line)
    return out[:3]
def person(d,x,y,t,scale=1,pose=0):
    bob=math.sin(t*5)*5
    x=int(x); y=int(y+bob); s=scale
    skin=(241,190,154); shirt=(42,83,103); dark=(31,38,43)
    # legs swing independently
    d.line((x-13*s,y+75*s,x-20*s+8*s*math.sin(t*5),y+122*s),fill=dark,width=max(5,int(12*s)))
    d.line((x+13*s,y+75*s,x+20*s-8*s*math.sin(t*5),y+122*s),fill=dark,width=max(5,int(12*s)))
    # torso and head
    d.rounded_rectangle((x-31*s,y+12*s,x+31*s,y+88*s),radius=int(12*s),fill=shirt,outline=INK,width=2)
    d.ellipse((x-25*s,y-42*s,x+25*s,y+8*s),fill=skin,outline=INK,width=2)
    d.pieslice((x-27*s,y-48*s,x+27*s,y+8*s),180,360,fill=INK)
    d.ellipse((x-12*s,y-17*s,x-7*s,y-12*s),fill=INK); d.ellipse((x+7*s,y-17*s,x+12*s,y-12*s),fill=INK)
    d.arc((x-8*s,y-7*s,x+9*s,y+4*s),5,170,fill=(139,66,65),width=2)
    # waving / pointing arm, independently animated
    a=math.sin(t*5+pose)*22
    d.line((x-25*s,y+28*s,x-53*s,y+55*s),fill=skin,width=max(6,int(12*s)))
    d.line((x+25*s,y+28*s,x+52*s,y+3*s+a),fill=skin,width=max(6,int(12*s)))
    d.ellipse((x+46*s,y-5*s+a,x+59*s,y+8*s+a),fill=skin)
def icon(d,kind,x,y,r):
    if kind=="coin":
        d.ellipse((x-r,y-r,x+r,y+r),fill=ORANGE,outline=INK,width=3)
        d.text((x-r*.35,y-r*.72),"€",font=ft(int(r*1.1),True),fill=INK)
    elif kind=="bag":
        d.rounded_rectangle((x-r,y-r*.5,x+r,y+r),radius=10,fill=(211,161,103),outline=INK,width=3)
        d.arc((x-r*.5,y-r,x+r*.5,y+r*.1),180,360,fill=INK,width=4)
    elif kind=="document":
        d.rounded_rectangle((x-r*.7,y-r,x+r*.7,y+r),radius=6,fill="white",outline=INK,width=3)
        for k in range(3): d.line((x-r*.4,y-r*.4+k*14,x+r*.4,y-r*.4+k*14),fill=GREEN,width=3)
    else:
        d.ellipse((x-r,y-r,x+r,y+r),fill=MINT,outline=INK,width=3)
def render_motion_scene(output, audio, phrase, index, total, duration, kind):
    out=Path(output); out.parent.mkdir(parents=True,exist_ok=True)
    frames=max(1,int(math.ceil(duration*RATE)))
    low=phrase.lower()
    category=("shopping" if any(k in low for k in ("prix","panier","courses","inflation","achat","consomm")) else
              "bank" if any(k in low for k in ("banque","crédit","prêt","taux","dette")) else
              "growth" if any(k in low for k in ("invest","épargne","capital","rendement","bourse","intérêt")) else
              "work" if any(k in low for k in ("salaire","emploi","travail","entreprise","revenu")) else
              "risk" if any(k in low for k in ("risque","perte","crise","baisse")) else "general")
    proc=subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{SW}x{SH}","-r",str(RATE),"-i","-","-i",str(audio),
      "-vf","scale=1080:1920:flags=lanczos,fps=30,format=yuv420p","-map","0:v","-map","1:a","-frames:v",str(frames*2),
      "-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(out)],
      stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    for n in range(frames):
        t=n/RATE; im=Image.new("RGB",(SW,SH),BG); d=ImageDraw.Draw(im)
        # Layered environment with slow parallax-like building movement.
        d.rectangle((0,670,SW,SH),fill=(238,237,226))
        for j in range(7):
            xx=(j*100-int(t*16))%700-80; hh=150+(j%3)*55
            d.rectangle((xx,670-hh,xx+75,670),fill=(229,231,221))
            for wy in range(670-hh+18,650,38):
                for wx in range(int(xx+12),int(xx+68),25): d.rectangle((wx,wy,wx+9,wy+14),fill=(247,246,239))
        d.text((28,24),"WEALTH FACTORY  /  EXPLICATION",font=ft(14,True),fill=(90,94,88))
        d.rounded_rectangle((28,55,512,61),radius=3,fill=(218,220,210))
        d.rounded_rectangle((28,55,28+int(484*index/max(total,1)),61),radius=3,fill=GREEN)
        lines=wrap(d,phrase,ft(34,True),480)
        for j,line in enumerate(lines):
            d.text((28,104+j*44),line,font=ft(34,True),fill=INK)
        # Objects travel on independent paths; scene semantics vary by narration.
        drift=math.sin(t*2.7)
        if category=="shopping":
            d.rounded_rectangle((280,440,488,610),radius=18,fill="white",outline=INK,width=4)
            for j,h in enumerate((62,96,125,82)):
                x=300+j*45; y=570-h-int((min(1,t/1.2))*20)
                d.rounded_rectangle((x,y,x+30,570),radius=7,fill=[GREEN,ORANGE,(211,116,100),MINT][j],outline=INK,width=2)
            icon(d,"bag",370+int(15*drift),390,34)
            icon(d,"coin",420-int(30*drift),320+int(12*math.sin(t*4)),27)
        elif category in ("growth","bank"):
            d.rounded_rectangle((260,350,505,610),radius=18,fill="white",outline=INK,width=4)
            for j,h in enumerate((55,90,135,190)):
                h=int(h*min(1,(t+.25)/1.1)); x=285+j*51
                d.rounded_rectangle((x,575-h,x+34,575),radius=7,fill=GREEN,outline=INK,width=2)
            pts=[(280,510),(330,475),(380,430),(430,380),(480,335)]
            visible=max(2,min(5,int(2+t*2.5)))
            d.line(pts[:visible],fill=ORANGE,width=7,joint="curve")
            icon(d,"coin",450+int(12*math.sin(t*3)),285,29)
        elif category=="work":
            d.rounded_rectangle((275,460,505,590),radius=15,fill=(255,255,255),outline=INK,width=4)
            d.rectangle((300,485,480,500),fill=(218,220,210))
            d.rounded_rectangle((300,520,300+int(160*min(1,t/1.3)),545),radius=8,fill=GREEN)
            icon(d,"document",420+int(20*math.sin(t*2)),365,36)
            icon(d,"coin",475,420-int(18*math.sin(t*3)),25)
        elif category=="risk":
            d.polygon([(390,320),(510,540),(270,540)],fill=(239,166,77),outline=INK)
            d.text((365,370),"!",font=ft(120,True),fill=INK)
            d.line([(285,590),(340,530),(390,555),(450,470),(500,505)],fill=(184,76,72),width=8)
        else:
            d.rounded_rectangle((280,390,500,580),radius=18,fill="white",outline=INK,width=4)
            d.ellipse((330,430,450,550),outline=GREEN,width=12)
            d.arc((330,430,450,550),int(t*120)%360,int(t*120)%360+210,fill=ORANGE,width=12)
            icon(d,"document",410+int(15*drift),330,32)
        # A recurring character with actual walk/bob and alternating gestures.
        person(d,155+int(8*math.sin(t*1.8)),610,t,1.05,index%2)
        # Kinetic callout enters, pulses and exits during each spoken beat.
        metric=re.search(r"\d+(?:[,.]\d+)?\s?(?:%|€|euros?)?",phrase,re.I)
        call=metric.group(0) if metric else ("À RETENIR" if kind!="HOOK" else "REGARDE ÇA")
        width=min(290,max(170,d.textbbox((0,0),call,font=ft(25,True))[2]+34))
        bx=270+int(18*math.sin(t*3))
        d.rounded_rectangle((bx,230+int(8*math.sin(t*4)),bx+width,286+int(8*math.sin(t*4))),radius=15,fill="white",outline=GREEN,width=3)
        d.text((bx+16,244+int(8*math.sin(t*4))),call,font=ft(25,True),fill=GREEN)
        d.text((28,900),f"{index:02d}  •  FINANCE / ÉCONOMIE",font=ft(13,True),fill=(100,104,97))
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    err=proc.stderr.read().decode("utf-8","replace")
    code=proc.wait()
    if code: raise RuntimeError("FFmpeg motion scene failed: "+err[-2500:])
    return frames
