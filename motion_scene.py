"""Frame-by-frame 2D explainer renderer: varied compositions and animated semantic props."""
from PIL import Image, ImageDraw, ImageFont
import math, re, subprocess
from pathlib import Path

SW, SH, RATE = 540, 960, 15
BG=(248,247,241); INK=(27,31,34); GREEN=(36,157,99); MINT=(181,222,193); ORANGE=(239,166,77); RED=(205,82,75); BLUE=(91,151,190)
def ft(n,b=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if b else "")+".ttf",n)
def person(d,x,y,t,scale=1,pose=0,shirt=None):
    s=scale; bob=math.sin(t*5+pose)*4; x=int(x); y=int(y+bob)
    skin=(241,190,154); shirt=shirt or ([BLUE, GREEN, (125,103,163)][pose%3])
    dark=(31,38,43)
    # legs and shoes
    d.line((x-12*s,y+75*s,x-20*s+8*s*math.sin(t*5),y+126*s),fill=dark,width=max(5,int(12*s)))
    d.line((x+12*s,y+75*s,x+20*s-8*s*math.sin(t*5),y+126*s),fill=dark,width=max(5,int(12*s)))
    d.ellipse((x-30*s,y+116*s,x-10*s,y+129*s),fill=dark); d.ellipse((x+10*s,y+116*s,x+30*s,y+129*s),fill=dark)
    d.rounded_rectangle((x-31*s,y+12*s,x+31*s,y+88*s),radius=int(12*s),fill=shirt,outline=INK,width=2)
    d.ellipse((x-25*s,y-42*s,x+25*s,y+8*s),fill=skin,outline=INK,width=2)
    d.pieslice((x-27*s,y-48*s,x+27*s,y+8*s),180,360,fill=INK)
    d.ellipse((x-12*s,y-17*s,x-7*s,y-12*s),fill=INK); d.ellipse((x+7*s,y-17*s,x+12*s,y-12*s),fill=INK)
    d.arc((x-8*s,y-7*s,x+9*s,y+4*s),5,170,fill=(139,66,65),width=2)
    a=math.sin(t*4+pose)*18
    d.line((x-25*s,y+28*s,x-53*s,y+55*s-a),fill=skin,width=max(6,int(12*s)))
    d.line((x+25*s,y+28*s,x+52*s,y+3*s+a),fill=skin,width=max(6,int(12*s)))
    d.ellipse((x+46*s,y-5*s+a,x+59*s,y+8*s+a),fill=skin)
def coin(d,x,y,r,t):
    yy=y+int(math.sin(t*4)*7)
    d.ellipse((x-r,yy-r,x+r,yy+r),fill=ORANGE,outline=INK,width=3)
    d.text((x-r*.36,yy-r*.72),"€",font=ft(max(12,int(r*1.05)),True),fill=INK)
def icon(d,kind,x,y,r):
    if kind=="bag":
        d.rounded_rectangle((x-r,y-r*.5,x+r,y+r),radius=10,fill=(211,161,103),outline=INK,width=3)
        d.arc((x-r*.5,y-r,x+r*.5,y+r*.1),180,360,fill=INK,width=4)
    elif kind=="document":
        d.rounded_rectangle((x-r*.7,y-r,x+r*.7,y+r),radius=6,fill="white",outline=INK,width=3)
        for k in range(3): d.line((x-r*.4,y-r*.4+k*14,x+r*.4,y-r*.4+k*14),fill=GREEN,width=3)
    elif kind=="house":
        d.polygon([(x-r,y),(x,y-r),(x+r,y)],fill=ORANGE,outline=INK)
        d.rectangle((x-r*.75,y,x+r*.75,y+r),fill="white",outline=INK,width=3)
        d.rectangle((x-r*.15,y+r*.35,x+r*.15,y+r),fill=BLUE)
def chart(d,x,y,t,down=False):
    d.rounded_rectangle((x,y,x+220,y+190),radius=16,fill="white",outline=INK,width=3)
    for k in range(4): d.line((x+18,y+35+k*38,x+202,y+35+k*38),fill=(229,231,224),width=1)
    vals=[125,100,112,72,48] if down else [38,62,88,120,155]
    pts=[]
    for i,v in enumerate(vals):
        px=x+24+i*42; py=y+164-int(v*min(1,max(.08,t/1.3)))
        pts.append((px,py))
        d.rounded_rectangle((px-10,py,px+10,y+165),radius=5,fill=RED if down else GREEN)
    if len(pts)>1: d.line(pts,fill=ORANGE,width=5,joint="curve")
def label(d,text,x,y,t,color=GREEN):
    f=ft(22,True); w=d.textbbox((0,0),text,font=f)[2]+30
    xx=x+int(9*math.sin(t*3))
    d.rounded_rectangle((xx,y,xx+w,y+48),radius=13,fill="white",outline=color,width=3)
    d.text((xx+15,y+10),text,font=f,fill=color)
def render_motion_scene(output,audio,phrase,index,total,duration,kind):
    out=Path(output); out.parent.mkdir(parents=True,exist_ok=True)
    frames=max(1,int(math.ceil(duration*RATE))); low=phrase.lower(); tcat=low
    category=("shopping" if any(k in tcat for k in ("prix","panier","courses","inflation","achat","consomm","magasin")) else
      "bank" if any(k in tcat for k in ("banque","crédit","prêt","taux","dette","intérêt")) else
      "growth" if any(k in tcat for k in ("invest","épargne","capital","rendement","bourse","placement")) else
      "work" if any(k in tcat for k in ("salaire","emploi","travail","entreprise","revenu","production")) else
      "risk" if any(k in tcat for k in ("risque","perte","crise","baisse","danger","inflation")) else
      "public" if any(k in tcat for k in ("état","service public","impôt","taxe","administration","mairie")) else "general")
    # Keep the spoken subtitle as the only full sentence on screen; use a short visual tag above.
    tags={"shopping":"LE PANIER","bank":"LA BANQUE","growth":"LE CAPITAL","work":"LE TRAVAIL","risk":"LE RISQUE","public":"SERVICE PUBLIC","general":"EN CLAIR"}
    tag=tags[category]
    proc=subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{SW}x{SH}","-r",str(RATE),"-i","-","-i",str(audio),
      "-vf","scale=1080:1920:flags=lanczos,fps=30,format=yuv420p","-map","0:v","-map","1:a","-frames:v",str(frames*2),
      "-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(out)],
      stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    for n in range(frames):
        t=n/RATE; p=min(1,t/1.25); drift=math.sin(t*2.4)
        im=Image.new("RGB",(SW,SH),BG); d=ImageDraw.Draw(im)
        # Alternating locations: shop, office, town hall, studio, and graphic stage.
        scene=index%5
        if category=="shopping" or (category=="general" and scene==0):
            d.rectangle((0,640,SW,SH),fill=(239,233,218))
            variant=index%4
            if variant==0:
                d.rectangle((24,220,516,650),fill=(255,255,255),outline=INK,width=4)
                for x in (65,190,315,440):
                    d.rectangle((x,265,x+82,580),fill=(238,242,231),outline=(190,197,185),width=2)
                    for yy in range(290,550,58): d.rectangle((x+10,yy,x+70,yy+28),fill=[MINT,(250,220,171),(227,174,165)][(yy//58)%3])
                tx=260+int(22*math.sin(t*2))
                d.line((tx-75,560,tx-55,635,tx+75,635,tx+95,560),fill=INK,width=6)
                d.line((tx-75,560,tx+95,560),fill=INK,width=6)
                for k in range(3):
                    xx=tx-48+k*48; yy=520-int((p*65+k*7)%65)
                    d.ellipse((xx,yy,xx+35,yy+42),fill=[RED,GREEN,ORANGE][k],outline=INK,width=2)
                d.ellipse((tx-48,632,tx-20,660),fill=INK); d.ellipse((tx+55,632,tx+83,660),fill=INK)
                label(d,"+ PRIX",315,360,t,RED)
            elif variant==1:
                d.rectangle((45,420,495,575),fill=(185,145,105),outline=INK,width=4)
                d.rectangle((305,300,485,415),fill=(255,255,255),outline=INK,width=4)
                d.text((330,325),"CAISSE",font=ft(24,True),fill=INK)
                d.rectangle((85,470,250,535),fill=(232,238,230),outline=INK,width=3)
                for k in range(4):
                    xx=100+k*38; yy=450-int((p*55+k*11)%55)
                    d.rectangle((xx,yy,xx+25,yy+42),fill=[RED,GREEN,ORANGE,BLUE][k],outline=INK,width=2)
                d.line((330,420,350,505,475,505),fill=INK,width=5)
                label(d,"TICKET",330,535,t,RED)
            elif variant==2:
                d.ellipse((50,315,490,630),fill=(221,194,158),outline=INK,width=5)
                d.rectangle((80,465,460,585),fill=(255,255,255),outline=INK,width=4)
                for k in range(5):
                    xx=105+k*72; yy=400-int((p*40+k*9)%40)
                    d.ellipse((xx,yy,xx+48,yy+58),fill=[RED,GREEN,ORANGE,BLUE,MINT][k],outline=INK,width=2)
                d.text((120,330),"BUDGET DU MOIS",font=ft(25,True),fill=INK)
                label(d,"DÉPENSES",315,250,t,RED)
            else:
                d.polygon([(35,385),(270,230),(505,385)],fill=ORANGE,outline=INK)
                d.rectangle((45,385,495,610),fill=(255,255,255),outline=INK,width=4)
                for k in range(6):
                    xx=75+k*70
                    d.ellipse((xx,430,xx+48,485),fill=[RED,GREEN,ORANGE,BLUE,MINT,RED][k],outline=INK,width=2)
                    d.rectangle((xx,490,xx+48,570),fill=[GREEN,RED,BLUE,ORANGE,MINT,GREEN][k],outline=INK,width=2)
                label(d,"MARCHÉ",315,270,t,RED)
            coin(d,440,230,25,t)
            person(d,115,600,t,.82,index)
        elif category in ("growth","bank") or (category=="general" and scene==1):
            d.rectangle((0,650,SW,SH),fill=(229,238,232))
            # desk, laptop and animated growth chart
            d.rectangle((35,570,505,610),fill=(151,111,78),outline=INK,width=3)
            d.rectangle((275,310,500,565),fill=(255,255,255),outline=INK,width=4)
            chart(d,285,325,t,False)
            d.polygon([(65,550),(100,410),(190,410),(225,550)],fill=(220,231,220),outline=INK)
            coin(d,145,330,38,t); label(d,"ÉPARGNE",45,245,t)
            person(d,135,585,t,.95,index+1)
        elif category=="work" or (category=="general" and scene==2):
            d.rectangle((0,650,SW,SH),fill=(231,235,239))
            # office/factory conveyor with moving packages
            d.rectangle((205,545,520,590),fill=(105,116,122),outline=INK,width=3)
            for k in range(4):
                xx=225+((k*90+int(t*48))%300)
                d.rectangle((xx,490,xx+48,545),fill=[ORANGE,BLUE,MINT][k%3],outline=INK,width=2)
            d.rectangle((300,275,500,455),fill="white",outline=INK,width=4)
            d.text((325,305),"SALAIRE",font=ft(23,True),fill=INK)
            for k in range(3): d.line((325,360+k*28,470,360+k*28),fill=GREEN,width=4)
            coin(d,420,220,28,t); person(d,120,600,t,1.0,index)
        elif category=="public" or (category=="general" and scene==3):
            d.rectangle((0,650,SW,SH),fill=(237,235,224))
            # public building and document hand-off
            d.polygon([(230,300),(370,220),(510,300)],fill=GREEN,outline=INK)
            d.rectangle((245,300,495,565),fill="white",outline=INK,width=4)
            for x in (270,340,410): d.rectangle((x,345,x+38,510),fill=(224,232,223),outline=INK,width=2)
            d.rectangle((40,380,190,560),fill="white",outline=INK,width=3)
            for k in range(4): d.line((60,415+k*30,170,415+k*30),fill=GREEN,width=3)
            d.line((175,465,250,430),fill=ORANGE,width=7)
            icon(d,"document",170+int(18*math.sin(t*3)),335,35)
            person(d,100,610,t,.85,index+2)
        else:
            d.rectangle((0,650,SW,SH),fill=(238,232,225))
            # risk / downturn: warning sign, falling chart and moving alert pulse
            chart(d,275,365,t,True)
            pulse=1+0.08*math.sin(t*5)
            d.polygon([(125,300),(230,485),(20,485)],fill=ORANGE,outline=INK)
            d.text((94,340),"!",font=ft(int(100*pulse),True),fill=INK)
            label(d,"ATTENTION",285,255,t,RED); person(d,125,610,t,.92,index)
        # Animated scene marker and progress, without repeating the full narration.
        d.text((28,24),"WEALTH FACTORY",font=ft(14,True),fill=(90,94,88))
        d.rounded_rectangle((28,55,512,62),radius=3,fill=(218,220,210))
        d.rounded_rectangle((28,55,28+int(484*index/max(total,1)),62),radius=3,fill=GREEN)
        d.text((28,105),tag,font=ft(30,True),fill=INK)
        # Accent sweep gives each shot a visible motion cue.
        sweep=int((t*95)%580)
        d.rounded_rectangle((sweep-55,690,sweep,698),radius=4,fill=GREEN)
        proc.stdin.write(im.tobytes())
    proc.stdin.close(); err=proc.stderr.read().decode("utf-8","replace"); code=proc.wait()
    if code: raise RuntimeError("FFmpeg motion scene failed: "+err[-2500:])
    return frames
