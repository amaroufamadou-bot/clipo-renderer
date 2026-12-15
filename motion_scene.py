"""Dynamic 2D explainer scene renderer with animated staging and semantic visual beats."""
from PIL import Image, ImageDraw, ImageFont
import math, re, subprocess
from pathlib import Path

SW, SH, RATE = 540, 960, 15
INK=(27,31,34); BG=(248,247,241); GREEN=(32,151,94); MINT=(185,224,202)
ORANGE=(245,171,76); RED=(211,79,73); BLUE=(76,139,184); SKIN=(238,184,148)
def font(n,b=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if b else "")+".ttf",n)
def text(d,s,xy,n=24,color=INK,b=True):
    d.text(xy,s,font=font(n,b),fill=color)
def rounded(d,xy,fill,outline=INK,r=16,w=3):
    d.rounded_rectangle(xy,radius=r,fill=fill,outline=outline,width=w)
def person(d,x,y,t,scale=1,pose=0,color=BLUE):
    s=scale*1.22; bob=math.sin(t*9+pose)*8; x=float(x)+math.sin(t*1.8+pose)*30*s; y=float(y+bob)
    dark=(31,38,43); head=24*s
    stride=math.sin(t*10+pose)*18*s
    d.ellipse((x-32*s,y+120*s,x+33*s,y+136*s),fill=(0,0,0,35))
    d.line((x-10*s,y+73*s,x-19*s+stride,y+121*s),fill=dark,width=max(5,int(10*s)))
    d.line((x+10*s,y+73*s,x+19*s-stride,y+121*s),fill=dark,width=max(5,int(10*s)))
    d.ellipse((x-32*s+stride,y+113*s,x-8*s+stride,y+130*s),fill=dark)
    d.ellipse((x+8*s-stride,y+113*s,x+32*s-stride,y+130*s),fill=dark)
    # Clothing has individual details rather than a plain coloured block.
    rounded(d,(x-28*s,y+10*s,x+28*s,y+87*s),color,INK,int(12*s),2)
    d.polygon([(x-12*s,y+13*s),(x,y+32*s),(x+12*s,y+13*s)],fill=(248,245,232))
    d.line((x,y+34*s,x,y+76*s),fill=(255,255,255,145),width=max(2,int(3*s)))
    d.ellipse((x-4*s,y+48*s,x+4*s,y+52*s),fill=(255,255,255,190))
    # Face, changing hair silhouette and expression between characters.
    d.ellipse((x-head,y-42*s,x+head,y+7*s),fill=SKIN,outline=INK,width=2)
    hair=(43,34,37) if pose%3 else (73,47,37)
    d.pieslice((x-head-3*s,y-49*s,x+head+3*s,y+10*s),180,360,fill=hair)
    if pose%3==1:
        d.ellipse((x-26*s,y-34*s,x-5*s,y-9*s),fill=hair)
    elif pose%3==2:
        d.polygon([(x-23*s,y-35*s),(x-7*s,y-49*s),(x+8*s,y-38*s),(x+25*s,y-31*s),(x+22*s,y-13*s),(x-22*s,y-10*s)],fill=hair)
    blink=abs(math.sin(t*2.7+pose))>.985
    eye_y=y-15*s
    if blink:
        d.line((x-12*s,eye_y,x-5*s,eye_y),fill=INK,width=max(2,int(2*s)))
        d.line((x+5*s,eye_y,x+12*s,eye_y),fill=INK,width=max(2,int(2*s)))
    else:
        d.ellipse((x-12*s,eye_y-3*s,x-6*s,eye_y+4*s),fill=INK)
        d.ellipse((x+6*s,eye_y-3*s,x+12*s,eye_y+4*s),fill=INK)
    d.arc((x-8*s,y-8*s,x+9*s,y+6*s),5,170,fill=(139,66,65),width=2)
    # Arms gesture toward the object or audience, with independent movement.
    swing=math.sin(t*8+pose)*34*s
    if pose%4==0:
        left=(x-49*s,y+57*s+swing); right=(x+50*s,y+4*s-swing)
    elif pose%4==1:
        left=(x-55*s,y+4*s-swing); right=(x+54*s,y+57*s+swing)
    elif pose%4==2:
        left=(x-50*s,y+43*s+swing*.5); right=(x+50*s,y+43*s-swing*.5)
    else:
        left=(x-49*s,y+60*s-swing*.5); right=(x+50*s,y+60*s+swing*.5)
    d.line((x-22*s,y+28*s,left[0],left[1]),fill=SKIN,width=max(6,int(11*s)))
    d.line((x+22*s,y+28*s,right[0],right[1]),fill=SKIN,width=max(6,int(11*s)))
    for hx,hy in (left,right):
        d.ellipse((hx-7*s,hy-7*s,hx+7*s,hy+7*s),fill=SKIN,outline=(202,145,119),width=1)
def coin(d,x,y,r,t):
    y+=math.sin(t*5+x)*9
    d.ellipse((x-r,y-r,x+r,y+r),fill=ORANGE,outline=INK,width=3)
    text(d,"€",(x-r*.37,y-r*.73),max(13,int(r*1.1)),INK)
def chart(d,x,y,w,h,t,down=False):
    rounded(d,(x,y,x+w,y+h),(255,255,255),INK,14,3)
    for k in range(1,5):
        yy=y+int(h*k/5); d.line((x+14,yy,x+w-12,yy),fill=(225,229,224),width=1)
    vals=[.82,.65,.73,.43,.28,.18] if down else [.2,.31,.26,.48,.61,.88]
    pts=[]
    for i,v in enumerate(vals):
        px=x+20+i*(w-42)/(len(vals)-1)
        py=y+h-18-v*(h-42)+math.sin(t*4.5+i)*5
        pts.append((int(px),int(py)))
    for i,(px,py) in enumerate(pts):
        d.line((px,py,px,y+h-18),fill=(RED if down else MINT),width=8)
        d.ellipse((px-5,py-5,px+5,py+5),fill=(RED if down else GREEN))
    d.line(pts,fill=RED if down else GREEN,width=5,joint="curve")
def tag(d,s,x,y,t,color=GREEN):
    f=font(19,True); w=d.textbbox((0,0),s,font=f)[2]+26
    xx=x+int(5*math.sin(t*4))
    rounded(d,(xx,y,xx+w,y+42),(255,255,255),color,12,3); text(d,s,(xx+13,y+8),19,color)
def semantic(phrase):
    s=phrase.lower()
    if any(k in s for k in ("prix","panier","courses","inflation","achat","consomm","magasin","ticket")): return "shopping"
    if any(k in s for k in ("banque","crédit","prêt","taux","dette","intérêt","emprunt")): return "bank"
    if any(k in s for k in ("invest","épargne","capital","rendement","bourse","placement","action")): return "growth"
    if any(k in s for k in ("salaire","emploi","travail","entreprise","revenu","production","salari")): return "work"
    if any(k in s for k in ("risque","perte","crise","baisse","danger","chute")): return "risk"
    if any(k in s for k in ("état","service public","impôt","taxe","administration","mairie","collectivité")): return "public"
    return "general"
def render_motion_scene(output,audio,phrase,index,total,duration,kind,context=""):
    out=Path(output); out.parent.mkdir(parents=True,exist_ok=True)
    category=semantic(phrase)
    # Use the narration first; when a sentence is only a connector, inherit the topic motif.
    if category=="general":
        contextual=semantic(context)
        if contextual!="general": category=contextual
    low=phrase.lower()
    labels={"shopping":"LE PRIX EN ACTION","bank":"DANS LES BANQUES","growth":"FAIRE GRANDIR","work":"LE MONDE DU TRAVAIL","risk":"LE SIGNAL D'ALERTE","public":"L'ACTION PUBLIQUE","general":"EN CLAIR"}
    # Every beat gets a distinct shot language, not just a different title on the same backdrop.
    shot=(index + sum(ord(c) for c in phrase[:8]))%6
    frames=max(1,int(math.ceil(duration*RATE)))
    proc=subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{SW}x{SH}","-r",str(RATE),"-i","-","-i",str(audio),
      "-vf","scale=1080:1920:flags=lanczos,fps=30,format=yuv420p","-map","0:v","-map","1:a","-frames:v",str(frames*2),
      "-c:v","libx264","-preset","veryfast","-crf","18","-c:a","aac","-b:a","160k","-shortest",str(out)],
      stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    for n in range(frames):
        t=n/RATE; p=min(1,t/1.1); pulse=1+.06*math.sin(t*7)
        im=Image.new("RGB",(SW,SH),BG); d=ImageDraw.Draw(im)
        # Background uses moving architectural layers and a strong foreground plane.
        shift=int(26*math.sin(t*2.4))
        d.rectangle((0,0,SW,690),fill=(247,246,239))
        for bx,bw,bh,col in [(12,105,260,(224,233,225)),(145,118,340,(232,237,228)),(390,135,285,(222,232,224))]:
            d.rectangle((bx+shift,350-bh,bx+bw+shift,350),fill=col,outline=(200,211,202),width=2)
            for wx in range(bx+15,bx+bw-8,30):
                for wy in range(350-bh+20,330,42): d.rectangle((wx+shift,wy,wx+shift+12,wy+20),fill=(255,255,255))
        d.rectangle((0,680,SW,SH),fill=(230,238,232) if shot%2 else (239,233,220))
        # Story beats get their own visual grammar: opening, explanation, consequence and close.
        if kind=="ACCROCHE":
            d.ellipse((145,225,395,475),fill=(255,255,255),outline=ORANGE,width=8)
            text(d,"?",(215,230),190,ORANGE)
            person(d,270,565,t,1.35,index,BLUE)
            tag(d,"LA QUESTION CLÉ",145,720,t,ORANGE)
        elif kind=="APPEL À L'ACTION":
            # A clean end card with a strong focal point and a clear brand signature.
            for rr in (190,150,110):
                d.ellipse((270-rr,430-rr,270+rr,430+rr),outline=(GREEN if rr!=150 else ORANGE),width=5)
            person(d,270,510,t,1.35,index,GREEN)
            rounded(d,(55,710,485,835),(255,255,255),GREEN,24,4)
            text(d,"WEALTH FACTORY",(91,742),31,GREEN)
            text(d,"COMPRENDRE • DÉCRYPTER • AGIR",(75,790),16,INK)
        elif category=="shopping":
            if shot in (0,3):
                # Deep supermarket aisle with a moving trolley and clearly staged product shelves.
                for row in range(3):
                    yy=230+row*122
                    d.rectangle((22,yy,518,yy+82),fill=(255,255,255),outline=INK,width=3)
                    for k in range(6):
                        xx=40+k*79+int(math.sin(t*3.2+row)*18)
                        rounded(d,(xx,yy+11,xx+48,yy+70),[MINT,(249,218,172),(231,175,166),BLUE][(k+row)%4],INK,7,2)
                tx=245+int(t*58)%110
                d.line((tx-80,590,tx-55,665,tx+90,665,tx+112,590),fill=INK,width=7)
                for k in range(3):
                    coin_y=520-int((t*105+k*24)%62)
                    d.ellipse((tx-48+k*45,coin_y,tx-18+k*45,coin_y+40),fill=[RED,GREEN,ORANGE][k],outline=INK,width=2)
                person(d,100,590,t,.82,index,BLUE)
                tag(d,"PANIER",355,205,t)
            elif shot in (1,4):
                # Checkout scanner, belt moves products, receipt unrolls.
                d.rectangle((30,500,510,610),fill=(171,132,97),outline=INK,width=4)
                d.rectangle((55,455,290,500),fill=(48,58,60),outline=INK,width=3)
                for k in range(5):
                    xx=65+((k*78+int(t*112))%360)
                    rounded(d,(xx,390,xx+48,455),[ORANGE,BLUE,MINT,RED][k%4],INK,7,2)
                d.rectangle((350,260,480,455),fill="white",outline=INK,width=4)
                for k in range(5): d.line((370,295+k*25,455-(k%2)*30,295+k*25),fill=INK,width=2)
                tag(d,"TICKET",355,480,t,RED); person(d,115,585,t,.85,index,BLUE)
            elif shot==2:
                # Household budget: animated cash, receipts and a calculator-like total.
                rounded(d,(35,330,505,610),(220,194,158),INK,20,4)
                rounded(d,(75,390,465,570),"white",INK,12,3)
                for k in range(5):
                    xx=100+k*76; yy=445+int(10*math.sin(t*6+k))
                    d.ellipse((xx,yy,xx+44,yy+48),fill=[RED,GREEN,ORANGE,BLUE,MINT][k],outline=INK,width=2)
                text(d,"BUDGET DU MOIS",(110,350),24)
                tag(d,"DÉPENSES",315,250,t,RED); person(d,105,590,t,.8,index,BLUE)
            else:
                # Before/after comparison: identical cash, visibly smaller basket after price rises.
                for bx,label,count,col in [(35,"AVANT",5,GREEN),(285,"APRÈS",3,RED)]:
                    rounded(d,(bx,315,bx+220,610),"white",INK,16,3)
                    text(d,label,(bx+48,340),25,col)
                    for k in range(count):
                        xx=bx+25+(k%3)*58; yy=410+(k//3)*76
                        rounded(d,(xx,yy,xx+45,yy+58),[MINT,ORANGE,BLUE,RED][k%4],INK,7,2)
                    tag(d,"100 €",bx+55,540,t,col)
                person(d,105,640,t,.72,index,BLUE)
                person(d,435,640,t,.72,index+1,GREEN)
            coin(d,440,230,25,t)
        elif category in ("growth","bank"):
            if shot%3==0:
                chart(d,245,275,260,300,t,False); person(d,100,570,t,.9,index,GREEN)
                for k in range(4): coin(d,280+k*58,220-int((t*70+k*42)%90),18,t)
                tag(d,"ÉPARGNE",45,245,t)
            elif shot%3==1:
                # Bank façade and animated transaction between customer and advisor.
                d.polygon([(230,330),(370,220),(510,330)],fill=ORANGE,outline=INK)
                d.rectangle((245,330,495,600),fill=(255,255,255),outline=INK,width=4)
                for x in (270,340,410): rounded(d,(x,375,x+42,560),(210,224,219),INK,8,2)
                person(d,95,585,t,.85,index,BLUE); person(d,440,585,t,.82,index+1,GREEN)
                coin(d,270+int(110*math.sin(t*3.4)),410,29,t)
                tag(d,"TRANSACTION",175,250,t)
            else:
                chart(d,35,330,300,270,t,category=="bank")
                rounded(d,(355,365,510,590),(255,255,255),INK,15,4)
                text(d,"TAUX",(385,405),22); text(d,"%",(390,470),70,GREEN)
                person(d,420,600,t,.7,index,BLUE)
        elif category=="work":
            if shot%3==0:
                # Conveyor belt: packages move continuously across a factory.
                d.rectangle((30,570,510,635),fill=(91,103,109),outline=INK,width=4)
                for k in range(5):
                    xx=35+((k*112+int(t*95))%480)
                    rounded(d,(xx,490,xx+58,570),[ORANGE,BLUE,MINT,RED][k%4],INK,8,3)
                person(d,105,585,t,.95,index,GREEN); tag(d,"PRODUCTION",300,300,t)
            elif shot%3==1:
                rounded(d,(230,300,505,565),(255,255,255),INK,15,4)
                text(d,"FICHE DE PAIE",(255,335),23)
                for k in range(5): d.line((260,395+k*30,470-(k%2)*55,395+k*30),fill=GREEN,width=4)
                coin(d,430,245,32,t); person(d,110,590,t,.9,index,BLUE)
            else:
                person(d,150,560,t,1.05,index,BLUE); person(d,385,575,t,.9,index+1,GREEN)
                rounded(d,(235,300,500,455),(255,255,255),INK,14,3)
                text(d,"OBJECTIF",(275,335),24); tag(d,"ÉQUIPE",315,465,t)
        elif category=="public":
            d.polygon([(210,345),(370,220),(520,345)],fill=GREEN,outline=INK)
            d.rectangle((230,345,500,600),fill="white",outline=INK,width=4)
            for x in (260,340,420): rounded(d,(x,395,x+42,565),(225,233,226),INK,5,2)
            if shot%2:
                rounded(d,(25,380,190,570),"white",INK,12,3)
                for k in range(5): d.line((48,420+k*27,165,420+k*27),fill=GREEN,width=3)
                iconx=190+int(35*math.sin(t*3)); coin(d,iconx,330,25,t)
            else:
                person(d,95,590,t,.85,index,BLUE); person(d,425,590,t,.85,index+1,GREEN)
                tag(d,"SERVICE PUBLIC",255,250,t)
        elif category=="risk":
            chart(d,265,350,240,240,t,True)
            pulse_r=int(78*pulse)
            d.polygon([(125,280),(225,475),(25,475)],fill=ORANGE,outline=INK)
            text(d,"!",(91,330),100,INK)
            person(d,115,590,t,.9,index,BLUE); tag(d,"ALERTE",315,265,t,RED)
        else:
            # General concept: split-screen metaphor with animated arrows and changing values.
            rounded(d,(25,300,255,585),(255,255,255),INK,16,3)
            rounded(d,(285,300,515,585),(255,255,255),INK,16,3)
            text(d,"AVANT",(75,330),24,BLUE); text(d,"APRÈS",(340,330),24,GREEN)
            for k in range(3):
                yy=410+k*48
                d.rectangle((65,yy,205,yy+20),fill=(215,222,215),outline=INK,width=1)
                d.rectangle((325,yy,325+int(150*(.4+.5*p)),yy+20),fill=GREEN,outline=INK,width=1)
            d.line((235,445,300,445),fill=ORANGE,width=9); d.polygon([(300,445),(275,425),(275,465)],fill=ORANGE)
            person(d,105,610,t,.8,index,BLUE)
        # A foreground kinetic object sweeps across the shot to create depth and motion.
        if shot in (1,4):
            x=int((t*125+index*47)%(SW+90))-45
            d.ellipse((x,190,x+34,224),fill=ORANGE,outline=INK,width=2)
        # Narrative chapter marker: the viewer always knows where the explanation is.
        role_colors={"ACCROCHE":ORANGE,"CONTEXTE":BLUE,"CONCEPT":GREEN,"EXEMPLE":ORANGE,
                     "MÉCANISME":BLUE,"EXPLICATION":GREEN,"CONSÉQUENCE":RED,"À RETENIR":GREEN,
                     "APPEL À L'ACTION":ORANGE}
        role_color=role_colors.get(kind,GREEN)
        text(d,"WEALTH FACTORY",(26,22),13,(90,94,88))
        d.rectangle((26,52,514,59),fill=(220,222,213))
        d.rectangle((26,52,26+int(488*index/max(total,1)),59),fill=role_color)
        # Five chapter ticks make the progression visible without a cluttered timeline.
        for mark in (0.18,0.38,0.70,0.88):
            mx=26+int(488*mark)
            d.line((mx,48,mx,64),fill=(120,125,115),width=2)
        text(d,labels[category],(27,100),23,INK)
        f=font(15,True); role_width=d.textbbox((0,0),kind,font=f)[2]+24
        rounded(d,(27,142,27+role_width,174),role_color,role_color,10,1)
        text(d,kind,(39,149),15,(255,255,255))
        # The narration is shown only in synchronized subtitles; no duplicated sentence banner.
        # Tiny animated accents on the floor underline character movement.
        sx=int((t*185+index*29)%560)-20
        d.rounded_rectangle((sx,700,sx+42,708),radius=4,fill=GREEN)
        proc.stdin.write(im.tobytes())
    proc.stdin.close(); err=proc.stderr.read().decode("utf-8","replace"); code=proc.wait()
    if code: raise RuntimeError("FFmpeg motion scene failed: "+err[-2500:])
    return frames
