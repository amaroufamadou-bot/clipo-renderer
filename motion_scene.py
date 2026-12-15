"""Dynamic 2D explainer scene renderer with animated staging and semantic visual beats."""
from PIL import Image, ImageDraw, ImageFont
import math, re, subprocess
from functools import lru_cache
from pathlib import Path

SW, SH, RATE = 540, 960, 30
DRAW_SCALE = 2
ACTIVE_EMOTION = "warm"

class HiResDraw:
    def __init__(self, image): self.draw = ImageDraw.Draw(image)
    def _xy(self, xy):
        if isinstance(xy, (tuple, list)) and xy and isinstance(xy[0], (tuple, list)):
            return [tuple(round(v*DRAW_SCALE) for v in p) for p in xy]
        return tuple(round(v*DRAW_SCALE) for v in xy)
    def rectangle(self, xy, **kw):
        if 'width' in kw: kw['width']=max(1,round(kw['width']*DRAW_SCALE))
        self.draw.rectangle(self._xy(xy), **kw)
    def rounded_rectangle(self, xy, radius=0, **kw):
        if 'width' in kw: kw['width']=max(1,round(kw['width']*DRAW_SCALE))
        self.draw.rounded_rectangle(self._xy(xy), radius=round(radius*DRAW_SCALE), **kw)
    def ellipse(self, xy, **kw):
        if 'width' in kw: kw['width']=max(1,round(kw['width']*DRAW_SCALE))
        self.draw.ellipse(self._xy(xy), **kw)
    def line(self, xy, **kw):
        if 'width' in kw: kw['width']=max(1,round(kw['width']*DRAW_SCALE))
        self.draw.line(self._xy(xy), **kw)
    def polygon(self, xy, **kw):
        if 'width' in kw: kw['width']=max(1,round(kw['width']*DRAW_SCALE))
        self.draw.polygon(self._xy(xy), **kw)
    def pieslice(self, xy, start, end, **kw):
        if 'width' in kw: kw['width']=max(1,round(kw['width']*DRAW_SCALE))
        self.draw.pieslice(self._xy(xy), start, end, **kw)
    def arc(self, xy, start, end, **kw):
        if 'width' in kw: kw['width']=max(1,round(kw['width']*DRAW_SCALE))
        self.draw.arc(self._xy(xy), start, end, **kw)
    def text(self, xy, value, **kw): self.draw.text(self._xy(xy), value, **kw)
    def textbbox(self, xy, value, **kw):
        return tuple(round(v/DRAW_SCALE) for v in self.draw.textbbox(self._xy(xy), value, **kw))
INK=(27,31,34); BG=(248,247,241); GREEN=(32,151,94); MINT=(185,224,202)
ORANGE=(245,171,76); RED=(211,79,73); BLUE=(76,139,184); SKIN=(238,184,148)
@lru_cache(maxsize=64)
def font(n,b=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if b else "")+".ttf",n*DRAW_SCALE)
def text(d,s,xy,n=24,color=INK,b=True):
    d.text(xy,s,font=font(n,b),fill=color)
def rounded(d,xy,fill,outline=INK,r=16,w=3):
    d.rounded_rectangle(xy,radius=r,fill=fill,outline=outline,width=w)
def person(d,x,y,t,scale=1,pose=0,color=BLUE,emotion=None):
    """Expressive WF host with softly shaded features and readable emotional acting."""
    emotion=emotion or ACTIVE_EMOTION
    phase=t*6.8+pose*.83
    stride=math.sin(phase)
    bounce=abs(stride)*4.5
    worried=emotion in ("worried","sad","overwhelmed")
    hopeful=emotion in ("hopeful","relieved")
    if worried: bounce*=.48
    s=scale*1.42
    x=float(x)+math.sin(t*.92+pose)*8*s
    y=float(y)+bounce
    ink=(25,32,39); navy=(25,48,70); navy_hi=(43,72,96)
    orange=(247,143,54); cream=(250,247,235); skin=(238,184,148)
    hair=(48,35,34); sole=(232,126,55)
    head=22.5*s
    hip_y=y+91*s; foot_y=y+150*s
    # Anime acting: stronger silhouette, crisp ink contours and expressive posing.
    bounce*=1.22
    if hopeful: bounce+=abs(math.sin(t*3.1+pose))*2.2

    # Grounded soft shadow.
    d.ellipse((x-34*s,y+151*s,x+34*s,y+160*s),fill=(205,202,192))
    # Signature high-top trainers: cream uppers, orange heel tab and thick sole.
    for side in (-1,1):
        swing=stride*15*s*side
        ankle_x=x+side*16*s+swing
        knee_x=x+side*12*s+swing*.32
        knee_y=y+119*s-abs(stride)*3*s
        ankle_y=foot_y-abs(stride)*7*s*(1 if side*stride>0 else .2)
        d.line((x+side*10*s,hip_y,knee_x,knee_y),fill=navy,width=max(5,int(10*s)))
        d.ellipse((knee_x-5*s,knee_y-5*s,knee_x+5*s,knee_y+5*s),fill=skin,outline=ink,width=1)
        d.line((knee_x,knee_y,ankle_x,ankle_y),fill=navy,width=max(5,int(10*s)))
        d.rounded_rectangle((ankle_x-12*s,ankle_y-5*s,ankle_x+20*s,ankle_y+11*s),radius=6*s,fill=cream,outline=ink,width=2)
        d.line((ankle_x-10*s,ankle_y+9*s,ankle_x+18*s,ankle_y+9*s),fill=sole,width=max(3,int(4*s)))
        d.line((ankle_x+11*s,ankle_y-3*s,ankle_x+17*s,ankle_y+5*s),fill=orange,width=max(2,int(3*s)))
    # Varsity jacket: navy body, contrasting cream sleeves and orange piping.
    lean=stride*3*s
    shoulder_drop=5*s if worried else 0
    torso=(x-30*s+lean*.1,y+14*s+shoulder_drop,x+30*s+lean*.1,y+99*s)
    d.rounded_rectangle(torso,radius=14*s,fill=navy,outline=ink,width=3)
    d.polygon([(x-26*s,y+23*s),(x-17*s,y+19*s),(x-18*s,y+82*s),(x-25*s,y+87*s)],fill=(38,66,88))
    d.polygon([(x+20*s,y+22*s),(x+26*s,y+27*s),(x+25*s,y+84*s),(x+19*s,y+88*s)],fill=(18,39,58))
    d.line((x-21*s,y+78*s,x-10*s,y+82*s),fill=(83,108,124),width=max(1,int(1.5*s)))
    # Cream collar and shoulder panels create a distinct silhouette.
    d.polygon([(x-15*s,y+16*s),(x,y+39*s),(x+15*s,y+16*s),(x+8*s,y+12*s),(x,y+24*s),(x-8*s,y+12*s)],fill=cream,outline=ink)
    d.line((x,y+39*s,x,y+92*s),fill=orange,width=max(3,int(3.5*s)))
    d.line((x-25*s,y+88*s,x+25*s,y+88*s),fill=navy_hi,width=max(2,int(3*s)))
    # Large readable WF shield, not a tiny generic badge.
    d.polygon([(x+10*s,y+48*s),(x+25*s,y+52*s),(x+24*s,y+70*s),(x+17*s,y+78*s),(x+10*s,y+70*s)],fill=orange,outline=cream)
    d.line((x+13*s,y+66*s,x+17*s,y+57*s,x+21*s,y+66*s),fill=navy,width=max(2,int(2*s)))
    # Cream sleeves with orange cuff bands.
    head_x=x+stride*1.5*s; head_y=y-24*s
    # Semi-realistic editorial illustration: smaller facial features, layered skin tones,
    # soft contours and restrained highlights rather than toy-like cartoon features.
    neck_top=y+2*s
    d.rounded_rectangle((head_x-8*s,neck_top,head_x+8*s,y+27*s),radius=5*s,fill=(190,133,109))
    d.ellipse((head_x-head-4*s,head_y+1*s,head_x-head+5*s,head_y+17*s),fill=(184,125,103),outline=(111,76,67),width=1)
    d.ellipse((head_x+head-5*s,head_y+1*s,head_x+head+4*s,head_y+17*s),fill=(184,125,103),outline=(111,76,67),width=1)
    d.ellipse((head_x-head,head_y-head,head_x+head,head_y+head*1.10),fill=(229,174,143),outline=(119,82,70),width=1)
    # Subtle light and shadow planes along the forehead, temples and jaw.
    d.ellipse((head_x-17*s,head_y-17*s,head_x+10*s,head_y+18*s),fill=(237,190,157))
    d.ellipse((head_x+8*s,head_y-8*s,head_x+head-2*s,head_y+22*s),fill=(211,151,126))
    d.ellipse((head_x-17*s,head_y+8*s,head_x-5*s,head_y+17*s),fill=(224,155,137))
    d.ellipse((head_x+7*s,head_y+8*s,head_x+18*s,head_y+17*s),fill=(224,155,137))
    # Hairline and textured dark hair; no oversized graphic spikes.
    d.pieslice((head_x-head-2*s,head_y-head-7*s,head_x+head+2*s,head_y+head*.48),180,360,fill=hair)
    d.polygon([(head_x-head+2*s,head_y-5*s),(head_x-head+4*s,head_y-23*s),
               (head_x-21*s,head_y-37*s),(head_x-11*s,head_y-32*s),
               (head_x-3*s,head_y-45*s),(head_x+5*s,head_y-31*s),
               (head_x+20*s,head_y-40*s),(head_x+head+1*s,head_y-13*s),
               (head_x+head-3*s,head_y-3*s),(head_x+10*s,head_y-10*s),
               (head_x-5*s,head_y-7*s)],fill=hair,outline=ink)
    # Sharp anime fringe locks and rim highlights make the mascot instantly recognisable.
    d.polygon([(head_x-18*s,head_y-22*s),(head_x-7*s,head_y-5*s),
               (head_x-2*s,head_y-25*s)],fill=hair)
    d.polygon([(head_x+1*s,head_y-27*s),(head_x+8*s,head_y-7*s),
               (head_x+17*s,head_y-23*s)],fill=hair)
    d.arc((head_x-head+3*s,head_y-head-4*s,head_x+head-3*s,head_y+head*.55),
          195,330,fill=(113,88,84),width=max(1,int(1.2*s)))
    for k in range(5):
        hx=head_x+(-15+k*7)*s
        d.arc((hx-5*s,head_y-30*s,hx+9*s,head_y-9*s),195,285,fill=(91,66,59),width=max(1,int(.9*s)))
    # Natural eye proportions, visible eyelids and small catchlights.
    blink=abs(math.sin(t*2.5+pose))>.982
    eye_y=head_y+1*s
    eye_w=7.1*s
    eye_h=7.4*s
    for side in (-1,1):
        ex=head_x+side*9*s
        d.arc((ex-eye_w-1*s,eye_y-5*s,ex+eye_w+1*s,eye_y+5*s),185,355,fill=(91,61,54),width=max(1,int(1.2*s)))
        if blink:
            d.arc((ex-eye_w,eye_y-2*s,ex+eye_w,eye_y+4*s),5,175,fill=(91,61,54),width=max(1,int(1.5*s)))
        else:
            d.ellipse((ex-eye_w,eye_y-eye_h/2,ex+eye_w,eye_y+eye_h),fill=(255,250,238),outline=(54,43,48),width=max(1,int(1.3*s)))
            iris_y=eye_y+(1.2*s if worried else .3*s)
            iris=(75,115,145) if hopeful else (112,75,56)
            d.ellipse((ex-3.5*s,iris_y-4.1*s,ex+3.5*s,iris_y+4.3*s),fill=iris,outline=(45,42,49),width=1)
            d.ellipse((ex-2.2*s,iris_y-3.1*s,ex+2.2*s,iris_y+3.4*s),fill=(28,34,48))
            d.ellipse((ex-2.0*s,iris_y-3.2*s,ex-.2*s,iris_y-1.3*s),fill=(255,255,255))
            d.ellipse((ex+1.0*s,iris_y+1.2*s,ex+2.1*s,iris_y+2.8*s),fill=(205,231,247))
    brow_color=(62,45,40)
    if worried:
        d.line((head_x-16*s,eye_y-8*s,head_x-5*s,eye_y-5*s),fill=brow_color,width=max(2,int(2*s)))
        d.line((head_x+5*s,eye_y-5*s,head_x+16*s,eye_y-8*s),fill=brow_color,width=max(2,int(2*s)))
    elif hopeful:
        d.arc((head_x-17*s,eye_y-13*s,head_x-3*s,eye_y-5*s),190,345,fill=brow_color,width=max(2,int(2*s)))
        d.arc((head_x+3*s,eye_y-13*s,head_x+17*s,eye_y-5*s),195,350,fill=brow_color,width=max(2,int(2*s)))
    else:
        d.line((head_x-16*s,eye_y-7*s,head_x-4*s,eye_y-8*s),fill=brow_color,width=max(2,int(2*s)))
        d.line((head_x+4*s,eye_y-8*s,head_x+16*s,eye_y-7*s),fill=brow_color,width=max(2,int(2*s)))
    # Nose bridge, soft nostril shadow and shaped mouth convey emotion without caricature.
    d.line((head_x,head_y+3*s,head_x-1.5*s,head_y+12*s),fill=(178,119,99),width=max(1,int(1.1*s)))
    d.arc((head_x-4*s,head_y+9*s,head_x+4*s,head_y+15*s),5,165,fill=(161,104,89),width=max(1,int(1.2*s)))
    if worried:
        d.arc((head_x-5*s,head_y+15*s,head_x+5*s,head_y+24*s),195,345,fill=(112,61,58),width=max(2,int(1.8*s)))
        if int(t*1.4+pose)%4==0:
            d.ellipse((head_x+13*s,eye_y+5*s,head_x+15*s,eye_y+12*s),fill=(125,177,190))
    elif hopeful:
        d.arc((head_x-7*s,head_y+12*s,head_x+7*s,head_y+23*s),8,172,fill=(125,65,58),width=max(2,int(1.8*s)))
    else:
        d.line((head_x-4*s,head_y+18*s,head_x+4*s,head_y+18*s),fill=(133,76,68),width=max(1,int(1.3*s)))
    # Anime blush hatching and bright cheek highlights add warmth without childish proportions.
    for side in (-1,1):
        cx=head_x+side*14*s
        d.line((cx-3*s,head_y+13*s,cx-1*s,head_y+16*s),fill=(213,116,112),width=max(1,int(1.1*s)))
        d.line((cx+1*s,head_y+12*s,cx+3*s,head_y+15*s),fill=(213,116,112),width=max(1,int(1.1*s)))
    # Fine facial detail: lower-lip highlight and a restrained cheek light.
    d.line((head_x-3*s,head_y+21*s,head_x+2*s,head_y+21*s),fill=(255,218,195),width=max(1,int(1.1*s)))
    # Expressive arms: contrasting sleeves, orange cuffs and clear hand poses.
    arm_cycle=math.sin(phase+math.pi); gesture=math.sin(t*3.4+pose)
    if worried: arm_cycle*=.55; gesture*=.45
    for side in (-1,1):
        shoulder=(x+side*25*s,y+35*s)
        elbow=(x+side*(42+arm_cycle*10)*s,y+(58+gesture*10)*s)
        raised=(side==1 and int(t*1.6+pose)%3==0)
        hand=(x+side*(55 if raised else 48+arm_cycle*10)*s,y+((8+math.sin(t*4.8+pose)*9) if raised else 82-gesture*12)*s)
        d.line((shoulder[0],shoulder[1],elbow[0],elbow[1]),fill=cream,width=max(7,int(14*s)))
        d.line((shoulder[0],shoulder[1],elbow[0],elbow[1]),fill=navy_hi,width=max(3,int(7*s)))
        d.ellipse((elbow[0]-6*s,elbow[1]-6*s,elbow[0]+6*s,elbow[1]+6*s),fill=skin,outline=ink,width=1)
        d.line((elbow[0],elbow[1],hand[0],hand[1]),fill=skin,width=max(6,int(10*s)))
        d.line((elbow[0],elbow[1],elbow[0],elbow[1]+7*s),fill=orange,width=max(3,int(4*s)))
        d.ellipse((hand[0]-8*s,hand[1]-8*s,hand[0]+8*s,hand[1]+8*s),fill=skin,outline=ink,width=2)
        if raised:
            d.line((hand[0],hand[1],hand[0]+13*s,hand[1]-9*s),fill=skin,width=max(3,int(5*s)))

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
    global ACTIVE_EMOTION
    out=Path(output); out.parent.mkdir(parents=True,exist_ok=True)
    # Read the emotion from the spoken beat only; the full script is context, not dialogue.
    emotional_text=phrase.lower()
    full_context=(phrase+" "+context).lower()
    is_history=any(k in full_context for k in ("seconde guerre mondiale","1939–1945","1939-1945","world war ii","shoah","résistance","occupation nazie"))
    # Historical narration: emotion follows the meaning of each beat.
    if any(k in emotional_text for k in ("shoah","génocide","déport","persécution","massacre","camps de concentration","extermination","victimes civiles")):
        ACTIVE_EMOTION="sad"
    elif any(k in emotional_text for k in ("libération","libérés","libérée","fin de la guerre","retour de la paix","reconstruction","espoir retrouvé")):
        ACTIVE_EMOTION="hopeful"
    elif any(k in emotional_text for k in ("résistance","résistants","résister","solidarité","courage","sauver des vies","entraide")):
        ACTIVE_EMOTION="hopeful"
    elif any(k in emotional_text for k in ("invasion","déclenchement de la guerre","occupation","dictature","nazisme","bombard","front","combats","guerre","mobilisation","armistice")):
        ACTIVE_EMOTION="worried"
    elif any(k in emotional_text for k in ("inflation","prix augment","facture","difficile","difficulté","perte","crise","dette","précar","fin de mois","cher","coût de la vie")):
        ACTIVE_EMOTION="worried"
    elif kind=="APPEL À L'ACTION" or any(k in emotional_text for k in ("solution","espoir","progrès","réussite","épargne")):
        ACTIVE_EMOTION="hopeful"
    else:
        ACTIVE_EMOTION="warm"
    category="history" if is_history else semantic(phrase)
    # Use the narration first; when a sentence is only a connector, inherit the topic motif.
    if category=="general":
        contextual=semantic(context)
        if contextual!="general": category=contextual
    low=phrase.lower()
    labels={"shopping":"LE PRIX EN ACTION","bank":"DANS LES BANQUES","growth":"FAIRE GRANDIR","work":"LE MONDE DU TRAVAIL","risk":"LE SIGNAL D'ALERTE","public":"L'ACTION PUBLIQUE","general":"EN CLAIR"}
    # Every beat gets a distinct shot language, not just a different title on the same backdrop.
    shot=(index*5 + sum(ord(c) for c in phrase[:12])*3 + len(kind)*7)%12
    frames=max(1,int(math.ceil(duration*RATE)))
    proc=subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{SW*DRAW_SCALE}x{SH*DRAW_SCALE}","-r",str(RATE),"-i","-","-i",str(audio),
      "-vf",f"zoompan=z='1.012+0.052*on/{frames}+0.006*sin(on/30*1.15+{index}*0.4)':x='(iw-iw/zoom)/2+(iw-iw/zoom)*0.22*sin(on/30*0.72+{index})':y='(ih-ih/zoom)/2+(ih-ih/zoom)*0.12*cos(on/30*0.61+{index}*0.3)':d=1:s={SW*DRAW_SCALE}x{SH*DRAW_SCALE}:fps={RATE},format=yuv420p","-map","0:v","-map","1:a","-frames:v",str(frames),
      "-c:v","libx264","-preset","ultrafast","-tune","fastdecode","-profile:v","main","-level:v","4.1","-crf","18","-maxrate","8M","-bufsize","16M","-c:a","aac","-b:a","160k","-shortest",str(out)],
      stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    for n in range(frames):
        t=n/RATE; p=min(1,t/1.1); pulse=1+.06*math.sin(t*7)
        im=Image.new("RGB",(SW*DRAW_SCALE,SH*DRAW_SCALE),BG); d=HiResDraw(im)
        # Six distinct environments replace the repeated city skyline.
        shift=int(38*math.sin(t*3.1))
        # Japanese animation background palette: luminous skies, warm bounce light and saturated cel colours.
        scenes=[
            ((255,239,225),(245,211,191),(231,178,154)),
            ((222,241,255),(174,216,245),(119,180,224)),
            ((255,245,205),(246,218,145),(231,183,105)),
            ((235,229,255),(207,194,244),(165,156,221)),
            ((255,226,233),(242,185,203),(220,144,176)),
            ((221,249,232),(175,225,199),(122,194,163))
        ]
        wall,floor,accent_bg=scenes[shot%6]
        d.rectangle((0,0,SW,SH),fill=wall)
        # Subtle moving foreground particles create depth without cluttering captions.
        for k in range(4):
            px=(k*173+int(t*54+index*19))%(SW+36)-18
            py=205+k*92+int(7*math.sin(t*2.5+k))
            d.ellipse((px,py,px+9,py+9),fill=(255,255,255,115))
        # Background motifs vary by shot: store windows, office panels, home interior,
        # abstract studio, factory windows or civic columns.
        if is_history:
            # Respectful anime-documentary setting: archival paper, distant rooftops and soft searchlight.
            d.rectangle((0,185,SW,610),fill=(225,218,202),outline=(173,159,139),width=3)
            d.ellipse((355,235,485,365),fill=(245,224,177),outline=(191,158,112),width=2)
            for bx,by,bw in [(0,420,115),(105,365,110),(215,445,100),(315,390,125),(440,430,100)]:
                d.rectangle((bx,by,bx+bw,650),fill=(87,91,100),outline=(46,51,62),width=3)
                d.polygon([(bx-5,by+10),(bx+bw*.48,by-45),(bx+bw+5,by+8)],fill=(69,75,85),outline=(46,51,62))
                for wx in range(int(bx+18),int(bx+bw-10),30):
                    d.rectangle((wx,by+45,wx+12,by+70),fill=(225,190,132))
            d.polygon([(0,590),(90,550),(175,590),(260,540),(355,585),(450,535),(540,585),(540,690),(0,690)],fill=(55,62,73))
            # Delicate film-frame marks, like a hand-painted historical anime background.
            for yy in (220,580):
                d.line((25,yy,515,yy),fill=(148,117,87),width=2)
        elif shot%6==0:
            d.rectangle((0,185,SW,610),fill=(248,250,245),outline=(205,216,205),width=3)
            for x in (35+shift,205+shift,375+shift):
                d.rectangle((x,215,x+125,590),fill=(230,238,228),outline=(192,207,193),width=3)
                for yy in (255,355,455):
                    d.line((x+12,yy,x+112,yy),fill=(205,217,204),width=2)
        elif shot%6==1:
            for x in range(25+shift,SW,105):
                d.rounded_rectangle((x,100,x+78,570),radius=12,fill=(229,238,244),outline=(197,213,224),width=3)
                d.line((x+39,110,x+39,560),fill=(197,213,224),width=2)
        elif shot%6==2:
            d.rectangle((0,520,SW,610),fill=(220,207,189))
            d.rectangle((28,155,512,520),fill=(250,247,239),outline=(215,202,183),width=3)
            d.ellipse((390,185,475,270),fill=(255,224,160))
        elif shot%6==3:
            for rr in (95,165,235):
                d.arc((270-rr,260-rr,270+rr,260+rr),190,350,fill=accent_bg,width=5)
        elif shot%6==4:
            for x in (55+shift,190+shift,325+shift,460+shift):
                d.rectangle((x,155,x+55,590),fill=(224,218,214),outline=(201,188,181),width=2)
                d.rectangle((x+12,185,x+43,275),fill=(248,244,239))
        else:
            d.rectangle((0,150,SW,590),fill=(245,250,246))
            for x in (65,205,345):
                d.rounded_rectangle((x,205,x+95,560),radius=18,fill=(224,238,228),outline=(194,216,199),width=3)
        d.rectangle((0,690,SW,SH),fill=floor)
        d.rectangle((0,760,SW,SH),fill=wall)
        # Anime background staging: radial light, distant atmosphere and moving speed accents.
        horizon=585+int(9*math.sin(t*.7+index))
        d.line((0,horizon,SW,horizon),fill=accent_bg,width=2)
        for k in range(13):
            ang=(k/13)*math.tau+t*.035
            inner=120+(k%3)*26
            outer=420+(k%4)*28
            x1=270+math.cos(ang)*inner; y1=410+math.sin(ang)*inner
            x2=270+math.cos(ang)*outer; y2=410+math.sin(ang)*outer
            d.line((x1,y1,x2,y2),fill=(255,255,255),width=2 if k%3 else 4)
        # Distant stylised cloud streaks create a hand-painted anime-sky impression.
        for k in range(3):
            cx=(k*225+int(t*18+index*31))%(SW+160)-80
            cy=175+k*82
            d.arc((cx-50,cy-12,cx+55,cy+18),190,345,fill=(255,255,255),width=3)
            d.arc((cx-25,cy-24,cx+75,cy+10),195,330,fill=(255,255,255),width=2)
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
        elif category=="history":
            # Historical beats use illustrated archival objects rather than finance metaphors.
            variant=shot%4
            if variant==0:
                rounded(d,(65,255,475,555),(245,235,211),(83,71,65),16,4)
                text(d,"CHRONIQUE",(105,285),24,(91,65,56))
                text(d,"1939—1945",(100,350),49,(55,57,67))
                d.line((105,430,435,430),fill=(145,105,82),width=3)
                for k in range(3): d.line((105,465+k*22,420-(k%2)*35,465+k*22),fill=(133,119,104),width=2)
                person(d,270,650,t,1.05,index,BLUE)
            elif variant==1:
                rounded(d,(85,250,455,575),(244,235,210),(83,71,65),14,4)
                text(d,"TÉMOIGNAGES",(125,285),26,(91,65,56))
                for k in range(5): d.line((125,360+k*34,415-(k%2)*40,360+k*34),fill=(135,116,97),width=3)
                d.ellipse((365,475,410,520),outline=(178,104,91),width=3)
                person(d,105,635,t,.92,index,BLUE)
            elif variant==2:
                # A radio and a printed leaflet evoke information and resistance without depicting violence.
                rounded(d,(70,330,300,520),(54,64,78),(31,38,51),22,4)
                d.rounded_rectangle((95,355,275,445),radius=10,fill=(178,190,185),outline=(25,32,39),width=3)
                for k in range(5): d.line((110,375+k*13,255,375+k*13),fill=(92,111,112),width=2)
                d.ellipse((125,455,180,510),outline=(226,184,100),width=5)
                rounded(d,(325,280,485,570),(244,235,210),(83,71,65),10,3)
                text(d,"PRESSE",(350,315),21,(91,65,56))
                for k in range(6): d.line((350,370+k*25,460-(k%2)*22,370+k*25),fill=(135,116,97),width=2)
                person(d,270,660,t,.9,index,GREEN)
            else:
                # Liberation and rebuilding: a hopeful, non-graphic street scene.
                d.rectangle((0,500,SW,690),fill=(193,174,151))
                for k in range(4):
                    x=35+k*125
                    d.rectangle((x,370-(k%2)*45,x+90,590),fill=(113,111,108),outline=(48,51,59),width=3)
                    for wx in (x+18,x+53):
                        d.rectangle((wx,405,wx+17,445),fill=(247,213,154))
                person(d,270,635,t,1.12,index,GREEN)
                for k in range(5):
                    x=70+k*95+int(5*math.sin(t*2+k))
                    d.ellipse((x,260+(k%2)*32,x+13,273+(k%2)*32),fill=(255,247,224))
        elif category=="shopping":
            shot_type=shot%12
            if shot_type==0:
                # Wide supermarket shelves with a trolley crossing the frame.
                for row in range(3):
                    yy=205+row*125
                    d.rectangle((18,yy,522,yy+86),fill=(255,255,255),outline=INK,width=3)
                    for k in range(6):
                        xx=35+k*80+int(math.sin(t*4.0+row)*17)
                        rounded(d,(xx,yy+10,xx+47,yy+73),[MINT,(249,218,172),(231,175,166),BLUE][(k+row)%4],INK,7,2)
                tx=245+int(t*72)%180
                d.line((tx-72,590,tx-50,655,tx+82,655,tx+105,590),fill=INK,width=7)
                person(d,92,555,t,.84,index,BLUE)
                tag(d,"RAYON",365,180,t)
            elif shot_type==1:
                # Checkout close-up with scanner light and a long animated receipt.
                d.rectangle((25,525,515,635),fill=(171,132,97),outline=INK,width=4)
                d.rectangle((48,470,285,525),fill=(48,58,60),outline=INK,width=3)
                d.line((80,465,255,465),fill=RED,width=5)
                for k in range(5):
                    xx=55+((k*85+int(t*125))%390)
                    rounded(d,(xx,390,xx+48,465),[ORANGE,BLUE,MINT,RED][k%4],INK,7,2)
                d.rectangle((345,205,505,475),fill="white",outline=INK,width=4)
                for k in range(7): d.line((365,245+k*29,480-(k%2)*36,245+k*29),fill=INK,width=2)
                tag(d,"TICKET DE CAISSE",300,485,t,RED)
            elif shot_type==2:
                # Split-screen purchasing power: same budget, fewer goods after the rise.
                for bx,label,count,col in [(22,"AVANT",5,GREEN),(282,"APRÈS",3,RED)]:
                    rounded(d,(bx,250,bx+235,625),"white",INK,16,3)
                    text(d,label,(bx+55,275),25,col)
                    for k in range(count):
                        xx=bx+22+(k%3)*64; yy=355+(k//3)*88
                        rounded(d,(xx,yy,xx+50,yy+68),[MINT,ORANGE,BLUE,RED][k%4],INK,7,2)
                    tag(d,"100 €",bx+65,555,t,col)
                person(d,105,620,t,.84,index,BLUE)
                person(d,440,620,t,.84,index+1,GREEN)
            elif shot_type==3:
                # Household budget with an animated spending meter.
                rounded(d,(32,285,508,620),(220,194,158),INK,20,4)
                rounded(d,(70,360,470,570),"white",INK,12,3)
                text(d,"BUDGET DU MOIS",(105,310),24)
                for k in range(5):
                    xx=100+k*76; yy=430+int(9*math.sin(t*6+k))
                    d.ellipse((xx,yy,xx+44,yy+48),fill=[RED,GREEN,ORANGE,BLUE,MINT][k],outline=INK,width=2)
                d.rounded_rectangle((105,520,420,548),radius=12,fill=(225,229,224))
                d.rounded_rectangle((105,520,105+int(315*(.35+.5*abs(math.sin(t*1.6)))),548),radius=12,fill=RED)
                person(d,90,620,t,.76,index,BLUE)
            elif shot_type==4:
                # A giant price tag swings while the displayed amount rises.
                d.polygon([(90,250),(420,250),(485,380),(420,510),(90,510)],fill=(255,255,255),outline=INK)
                d.ellipse((390,285,425,320),fill=wall,outline=INK,width=3)
                text(d,"PRIX",(145,300),35,RED)
                text(d,"+4 %",(145,365),72,RED)
                d.arc((115,190,455,570),190,350,fill=ORANGE,width=8)
                coin(d,275,565,38,t)
                tag(d,"HAUSSE",200,580,t,RED)
            elif shot_type==5:
                # A home scene: bills and groceries compete for a limited envelope.
                rounded(d,(35,290,250,575),(255,255,255),INK,18,3)
                rounded(d,(285,290,505,575),(255,255,255),INK,18,3)
                text(d,"FACTURES",(62,325),23,RED)
                text(d,"COURSES",(315,325),23,GREEN)
                for k in range(3):
                    coin(d,90+k*62,440+int(12*math.sin(t*4+k)),22,t)
                    rounded(d,(320+k*55,410,360+k*55,500),[MINT,ORANGE,BLUE][k],INK,8,2)
                person(d,270,605,t,.84,index,BLUE)
            elif shot_type==6:
                # A delivery scene: packages travel from a van to a front door.
                d.rectangle((35,445,330,590),fill=BLUE,outline=INK,width=4)
                d.rectangle((245,490,355,590),fill=(205,225,235),outline=INK,width=4)
                d.ellipse((75,565,145,635),fill=INK); d.ellipse((265,565,335,635),fill=INK)
                for k in range(3):
                    xx=355+int((t*85+k*65)%145)
                    rounded(d,(xx,390,xx+55,450),[ORANGE,MINT,RED][k],INK,7,3)
                person(d,105,585,t,.84,index,GREEN); tag(d,"LIVRAISON",320,280,t,BLUE)
            elif shot_type==7:
                # Price comparison: two competing labels slide in from opposite sides.
                for bx,price,col in [(35,"2,40 €",GREEN),(285,"3,10 €",RED)]:
                    rounded(d,(bx,315,bx+220,535),"white",INK,18,4)
                    text(d,"MÊME PRODUIT",(bx+20,350),18,INK)
                    text(d,price,(bx+18,420),42,col)
                d.line((270,390,270,520),fill=ORANGE,width=7)
                person(d,270,610,t,.84,index,BLUE)
            elif shot_type==8:
                # A receipt unfurls vertically as each line item is added.
                receipt_y=245+int(35*abs(math.sin(t*1.7)))
                d.rectangle((125,receipt_y,415,640),fill=(255,255,255),outline=INK,width=4)
                for k in range(8):
                    yy=receipt_y+38+k*39
                    if yy<625:
                        d.line((155,yy,365-(k%3)*32,yy),fill=(135,143,137),width=3)
                text(d,"TOTAL",(165,570),22,INK); text(d,"+ 18 %",(250,570),30,RED)
                tag(d,"ADDITION",185,660,t,RED)
            elif shot_type==9:
                # A shrinking shopping basket makes purchasing power tangible.
                for k in range(5):
                    xx=55+k*88
                    d.rectangle((xx,390,xx+62,520),fill=[MINT,ORANGE,BLUE,RED,GREEN][k],outline=INK,width=3)
                d.line((65,520,475,520),fill=INK,width=8)
                d.line((95,385,445,385),fill=INK,width=7)
                for k in range(3):
                    xx=120+k*135+int(15*math.sin(t*3+k))
                    d.ellipse((xx,300,xx+58,358),fill=ORANGE,outline=INK,width=3)
                person(d,270,610,t,.86,index,BLUE)
            elif shot_type==10:
                # A household budget pie is drawn progressively around a central total.
                cx,cy=270,450
                for k,(start,end,col) in enumerate([(0,105,RED),(105,230,GREEN),(230,360,ORANGE)]):
                    d.pieslice((cx-150,cy-150,cx+150,cy+150),start+int(t*16),end+int(t*16),fill=col,outline=INK,width=3)
                d.ellipse((cx-72,cy-72,cx+72,cy+72),fill="white",outline=INK,width=3)
                text(d,"100 €",(210,430),30,INK); tag(d,"RÉPARTITION",165,650,t,GREEN)
            else:
                # An animated supermarket queue with people, baskets and a moving belt.
                for k in range(3):
                    person(d,100+k*165,500,t,.78,index+k,[BLUE,GREEN,RED][k])
                d.rectangle((25,620,515,665),fill=(90,100,105),outline=INK,width=3)
                for k in range(5):
                    xx=(k*105+int(t*100))%510
                    rounded(d,(xx,570,xx+48,620),[ORANGE,MINT,BLUE][k%3],INK,7,2)
                tag(d,"EN CAISSE",185,300,t,ORANGE)
            if shot_type not in (2,4,10): coin(d,465,205,22,t)
        elif category in ("growth","bank"):
            if shot%3==0:
                chart(d,245,275,260,300,t,False); person(d,100,570,t,.98,index,GREEN)
                for k in range(4): coin(d,280+k*58,220-int((t*70+k*42)%90),18,t)
                tag(d,"ÉPARGNE",45,245,t)
            elif shot%3==1:
                # Bank façade and animated transaction between customer and advisor.
                d.polygon([(230,330),(370,220),(510,330)],fill=ORANGE,outline=INK)
                d.rectangle((245,330,495,600),fill=(255,255,255),outline=INK,width=4)
                for x in (270,340,410): rounded(d,(x,375,x+42,560),(210,224,219),INK,8,2)
                person(d,95,585,t,.92,index,BLUE); person(d,440,585,t,.82,index+1,GREEN)
                coin(d,270+int(110*math.sin(t*3.4)),410,29,t)
                tag(d,"TRANSACTION",175,250,t)
            else:
                chart(d,35,330,300,270,t,category=="bank")
                rounded(d,(355,365,510,590),(255,255,255),INK,15,4)
                text(d,"TAUX",(385,405),22); text(d,"%",(390,470),70,GREEN)
                person(d,420,600,t,.82,index,BLUE)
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
                coin(d,430,245,32,t); person(d,110,590,t,.98,index,BLUE)
            else:
                person(d,150,560,t,1.05,index,BLUE); person(d,385,575,t,.98,index+1,GREEN)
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
                person(d,95,590,t,.92,index,BLUE); person(d,425,590,t,.92,index+1,GREEN)
                tag(d,"SERVICE PUBLIC",255,250,t)
        elif category=="risk":
            variant=shot%6
            if variant==0:
                chart(d,265,350,240,240,t,True)
                d.polygon([(125,280),(225,475),(25,475)],fill=ORANGE,outline=INK)
                text(d,"!",(91,330),100,INK)
                person(d,115,590,t,.98,index,BLUE); tag(d,"ALERTE",315,265,t,RED)
            elif variant==1:
                # A safety gauge swings from green to red.
                d.arc((90,260,450,620),180,360,fill=GREEN,width=34)
                d.arc((90,260,450,620),275,360,fill=RED,width=34)
                angle=math.radians(220+105*abs(math.sin(t*1.3)))
                ex=270+145*math.cos(angle); ey=440+145*math.sin(angle)
                d.line((270,440,ex,ey),fill=INK,width=13); d.ellipse((250,420,290,460),fill=ORANGE,outline=INK,width=3)
                text(d,"RISQUE",(175,500),29,RED); tag(d,"VIGILANCE",170,650,t,ORANGE)
            elif variant==2:
                # Falling blocks show a chain reaction.
                for k in range(5):
                    xx=42+k*92; yy=300+k*43+int(10*math.sin(t*4+k))
                    d.rectangle((xx,yy,xx+64,yy+64),fill=[GREEN,ORANGE,RED,RED,INK][k],outline=INK,width=3)
                d.line((50,280,490,630),fill=RED,width=7)
                person(d,260,610,t,.98,index,BLUE)
            elif variant==3:
                # A protective shield absorbs incoming warning signals.
                d.polygon([(270,270),(430,330),(405,510),(270,640),(135,510),(110,330)],fill=(220,239,229),outline=GREEN)
                d.line((205,445,250,490,345,380),fill=GREEN,width=18)
                for k in range(4):
                    xx=30+int((t*110+k*130)%480); yy=330+k*55
                    d.ellipse((xx,yy,xx+22,yy+22),fill=RED,outline=INK,width=2)
                tag(d,"PROTECTION",160,690,t,GREEN)
            elif variant==4:
                # A warning light pulses over a damaged balance scale.
                d.line((270,330,270,570),fill=INK,width=12)
                d.line((125,390,415,390),fill=INK,width=9)
                d.line((160,390,120,520,205,520,160,390),fill=RED,width=5)
                d.line((380,390,340,520,425,520,380,390),fill=GREEN,width=5)
                d.ellipse((220,245,320,345),fill=ORANGE,outline=INK,width=4)
                text(d,"!",(252,252),65,INK); tag(d,"DÉSÉQUILIBRE",135,650,t,RED)
            else:
                # A countdown ring creates urgency without relying on a text card.
                for rr in (160,125,90):
                    d.arc((270-rr,430-rr,270+rr,430+rr),-90,int(-90+300*p),fill=RED,width=12)
                text(d,str(max(1,5-int(t*1.4)%5)),(230,380),80,RED)
                person(d,270,610,t,.98,index,GREEN)
        else:
            # General concepts use six distinct visual metaphors, not a repeated before/after card.
            variant=shot%6
            if variant==0:
                rounded(d,(25,300,255,585),(255,255,255),INK,16,3)
                rounded(d,(285,300,515,585),(255,255,255),INK,16,3)
                text(d,"AVANT",(75,330),24,BLUE); text(d,"APRÈS",(340,330),24,GREEN)
                for k in range(3):
                    yy=410+k*48
                    d.rectangle((65,yy,205,yy+20),fill=(215,222,215),outline=INK,width=1)
                    d.rectangle((325,yy,325+int(150*(.4+.5*p)),yy+20),fill=GREEN,outline=INK,width=1)
                d.line((235,445,300,445),fill=ORANGE,width=9); d.polygon([(300,445),(275,425),(275,465)],fill=ORANGE)
                person(d,105,610,t,.98,index,BLUE)
            elif variant==1:
                # A large idea bulb illuminates the scene.
                d.ellipse((185,245,355,415),fill=(255,226,137),outline=ORANGE,width=6)
                d.rectangle((230,410,310,455),fill=(180,185,177),outline=INK,width=3)
                for k in range(8):
                    ang=k*math.pi/4+t*.25
                    d.line((270+105*math.cos(ang),330+105*math.sin(ang),270+140*math.cos(ang),330+140*math.sin(ang)),fill=ORANGE,width=6)
                person(d,115,590,t,.92,index,BLUE); tag(d,"IDÉE CLÉ",315,560,t,GREEN)
            elif variant==2:
                # A process conveyor links three steps.
                d.line((80,470,455,470),fill=INK,width=12)
                for k,(label,col) in enumerate([("1",BLUE),("2",ORANGE),("3",GREEN)]):
                    xx=95+k*170+int(9*math.sin(t*3+k))
                    d.ellipse((xx-48,420,xx+48,520),fill=col,outline=INK,width=4)
                    text(d,label,(xx-14,438),48,(255,255,255))
                tag(d,"ÉTAPES",195,600,t,BLUE)
            elif variant==3:
                # Two forces pull a central balance point.
                d.line((270,310,270,610),fill=INK,width=10)
                d.line((100,390,440,390),fill=INK,width=9)
                for xx,col in [(140,BLUE),(400,ORANGE)]:
                    d.line((xx,390,xx-35,535,xx+35,535,xx,390),fill=col,width=6)
                    coin(d,xx,330,27,t)
                d.polygon([(210,610),(330,610),(270,520)],fill=GREEN,outline=INK)
                tag(d,"ÉQUILIBRE",180,670,t,GREEN)
            elif variant==4:
                # An animated magnifying glass brings a key figure into focus.
                d.ellipse((155,260,385,490),outline=BLUE,width=18)
                d.line((350,460,465,585),fill=INK,width=25)
                text(d,"?",(215,300),130,ORANGE)
                tag(d,"À COMPRENDRE",145,660,t,BLUE)
            else:
                # A bridge connects two sides of an idea.
                d.rectangle((35,500,190,560),fill=BLUE,outline=INK,width=3)
                d.rectangle((350,500,505,560),fill=GREEN,outline=INK,width=3)
                d.polygon([(150,500),(390,500),(350,450),(190,450)],fill=ORANGE,outline=INK)
                for k in range(4):
                    xx=180+k*58
                    d.line((xx,450,xx,510),fill=INK,width=3)
                person(d,270,610,t,.92,index,GREEN); tag(d,"LIEN LOGIQUE",150,690,t,ORANGE)
        # Subtle editorial lighting gives the flat vector stage more depth.
        glow=Image.new("RGBA",im.size,(0,0,0,0)); gd=HiResDraw(glow)
        gx=int((SW*.22)+(SW*.56)*(0.5+0.5*math.sin(t*.42+index)))
        gd.ellipse((gx-250,120,gx+250,650),fill=(255,255,255,18))
        im=Image.alpha_composite(im.convert("RGBA"),glow).convert("RGB"); d=HiResDraw(im)
        # Anime action accents: fast diagonal speed lines on hooks and emphatic beats.
        if kind in ("ACCROCHE","CONSÉQUENCE","APPEL À L'ACTION") or ACTIVE_EMOTION in ("worried","hopeful"):
            for k in range(9):
                yy=205+k*48+int(12*math.sin(t*4+k))
                d.line((0,yy,92+int(18*math.sin(t*3+k)),yy-34),fill=(255,255,255),width=3)
                d.line((SW-75,yy+22,SW,yy-12),fill=(255,255,255),width=2)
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
        # The virtual camera is applied by FFmpeg after frame input.
        # This avoids resizing and cropping a full 1080x1920 PIL image on every frame.
        proc.stdin.write(im.tobytes())
    proc.stdin.close(); err=proc.stderr.read().decode("utf-8","replace"); code=proc.wait()
    if code: raise RuntimeError("FFmpeg motion scene failed: "+err[-2500:])
    return frames
