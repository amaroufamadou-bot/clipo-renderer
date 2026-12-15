"""Dynamic 2D explainer scene renderer with animated staging and semantic visual beats."""
from PIL import Image, ImageDraw, ImageFont
import math, re, subprocess, wave, array, sys
from functools import lru_cache
from pathlib import Path

SW, SH, RATE = 540, 960, 30
DRAW_SCALE = 2
ACTIVE_EMOTION = "warm"
ACTIVE_SPEAKING = True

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
    # Slightly larger staging gives the host the screen presence of the supplied reference.
    s=scale*1.55
    x=float(x)+math.sin(t*.92+pose)*8*s
    y=float(y)+bounce
    ink=(25,32,39); navy=(25,48,70); navy_hi=(43,72,96)
    orange=(247,143,54); cream=(250,247,235); skin=(238,184,148)
    hair=(48,35,34); sole=(232,126,55)
    head=22.5*s
    hip_y=y+91*s; foot_y=y+150*s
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
               (head_x-10*s,head_y-31*s),(head_x+1*s,head_y-27*s),
               (head_x+12*s,head_y-34*s),(head_x+head+1*s,head_y-13*s),
               (head_x+head-3*s,head_y-3*s),(head_x+10*s,head_y-10*s),
               (head_x-5*s,head_y-7*s)],fill=hair)
    # Permanent orange accent lock: the mascot remains recognizable in every shot.
    d.polygon([(head_x-4*s,head_y-28*s),(head_x+5*s,head_y-33*s),
               (head_x+12*s,head_y-22*s),(head_x+4*s,head_y-17*s)],fill=orange)
    for k in range(5):
        hx=head_x+(-15+k*7)*s
        d.arc((hx-5*s,head_y-30*s,hx+9*s,head_y-9*s),195,285,fill=(91,66,59),width=max(1,int(.9*s)))
    # Natural eye proportions, visible eyelids and small catchlights.
    blink=abs(math.sin(t*2.5+pose))>.982
    eye_y=head_y+1*s
    eye_w=7.2*s
    eye_h=7.4*s
    for side in (-1,1):
        ex=head_x+side*9*s
        d.arc((ex-eye_w-1*s,eye_y-5*s,ex+eye_w+1*s,eye_y+5*s),185,355,fill=(91,61,54),width=max(1,int(1.2*s)))
        if blink:
            d.arc((ex-eye_w,eye_y-2*s,ex+eye_w,eye_y+4*s),5,175,fill=(91,61,54),width=max(1,int(1.5*s)))
        else:
            d.ellipse((ex-eye_w,eye_y-eye_h/2,ex+eye_w,eye_y+eye_h),fill=(247,239,222),outline=(105,75,64),width=1)
            iris_y=eye_y+(1.2*s if worried else .3*s)
            d.ellipse((ex-2.7*s,iris_y-3*s,ex+2.7*s,iris_y+3*s),fill=(103,73,55))
            d.ellipse((ex-1.6*s,iris_y-2.2*s,ex+1.6*s,iris_y+2.3*s),fill=(38,35,33))
            d.ellipse((ex-1.2*s,iris_y-2*s,ex-.1*s,iris_y-.8*s),fill=(255,250,238))
    # Three subtle cheek freckles are part of the locked Wealth Factory design.
    for side in (-1, 1):
        for k in range(3):
            fx=head_x+side*(17+k*2)*s
            fy=head_y+12*s+(k%2)*3*s
            d.ellipse((fx-0.8*s,fy-0.8*s,fx+0.8*s,fy+0.8*s),fill=(156,94,77))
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
    # Speech-cycle mouth animation: the mascot visibly articulates while each narration beat plays.
    # Mouth opening follows the actual narration waveform, not a free-running timer.
    speaking = ACTIVE_SPEAKING
    if speaking:
        mouth_top=head_y+15*s
        mouth_bottom=head_y+(23 if hopeful else 22)*s
        d.ellipse((head_x-3.8*s,mouth_top,head_x+3.8*s,mouth_bottom),
                  fill=(105,48,48),outline=(133,76,68),width=max(1,int(1.2*s)))
        d.line((head_x-2*s,mouth_top+1.4*s,head_x+2*s,mouth_top+1.4*s),
               fill=(250,229,208),width=max(1,int(.9*s)))
    elif worried:
        d.arc((head_x-5*s,head_y+15*s,head_x+5*s,head_y+24*s),195,345,
              fill=(112,61,58),width=max(2,int(1.8*s)))
    elif hopeful:
        d.arc((head_x-7*s,head_y+12*s,head_x+7*s,head_y+23*s),8,172,
              fill=(125,65,58),width=max(2,int(1.8*s)))
    else:
        d.line((head_x-4*s,head_y+18*s,head_x+4*s,head_y+18*s),
               fill=(133,76,68),width=max(1,int(1.3*s)))
    # Fine facial detail: lower-lip highlight and a restrained cheek light.
    d.line((head_x-3*s,head_y+24*s,head_x+2*s,head_y+24*s),
           fill=(244,198,168),width=max(1,int(.8*s)))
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
def semantic(phrase, context=""):
    """Classify a spoken beat while using the full video topic to resolve ambiguous words."""
    s=phrase.lower()
    c=context.lower()

    def classify(value):
        if any(k in value for k in ("intérêts composés","interets composes","compound interest")): return "growth"
        if any(k in value for k in ("prix","panier","courses","inflation","achat","consomm","magasin","ticket")): return "shopping"
        if any(k in value for k in ("client","commerce","boutique","site web","site internet","maquette","prospect","devis","artisan","vente","vitrine","service client")): return "business"
        if any(k in value for k in ("banque","crédit","prêt","taux","dette","emprunt","intérêt","interet")): return "bank"
        if any(k in value for k in ("invest","épargne","capital","rendement","bourse","placement","action")): return "growth"
        if any(k in value for k in ("salaire","emploi","travail","entreprise","revenu","production","salari")): return "work"
        if any(k in value for k in ("risque","perte","crise","baisse","danger","chute")): return "risk"
        if any(k in value for k in ("état","service public","impôt","taxe","administration","mairie","collectivité")): return "public"
        return "general"

    category=classify(s)
    contextual=classify(c)
    # Generic verbs ("faire travailler son argent") and isolated mentions of interest
    # must not override a clear topic such as compound interest or investing.
    if contextual in ("growth","business","shopping","risk","public") and category in ("general","work","bank"):
        return contextual
    return category

def draw_reference_layout(d, phrase, index, total, kind, category, t, title, context):
    """Anime-inspired editorial staging based on the user's vertical reference."""
    ink=(35,34,32); cream=(249,246,235); burgundy=(126,43,53)
    green=(52,133,91); mustard=(222,168,75); muted=(226,219,201)
    d.rectangle((0,0,SW,SH),fill=cream)
    for yy in range(18,SH,34):
        for xx in range(14,SW,34):
            d.ellipse((xx,yy,xx+2,yy+2),fill=(226,220,207))
    rounded(d,(25,24,208,64),(226,239,222),green,15,2)
    text(d,("LE GRAND RÉCIT" if "guerre" in context.lower() or "histoire" in context.lower() else "À COMPRENDRE"),(39,35),15,green)
    words=phrase.split()
    headline=" ".join(words[:6]).upper()
    if len(headline)>28: headline=" ".join(words[:4]).upper()
    text(d,headline[:34],(26,91),25,ink)
    d.rectangle((27,132,165,139),fill=burgundy)
    text(d,f"{index:02d} / {total:02d}",(450,35),13,(105,98,87))
    rounded(d,(24,174,516,598),(255,253,247),muted,25,3)
    d.ellipse((355,205,474,324),fill=(247,224,177))
    d.rectangle((42,500,498,570),fill=(239,231,214))
    for k in range(5):
        d.line((55+k*95,195,55+k*95,560),fill=(235,229,216),width=1)
    if any(w in context.lower() for w in ("histoire","guerre","1939","shoah")):
        rounded(d,(58,238,330,475),(239,232,212),(151,127,99),12,2)
        d.polygon([(105,284),(146,263),(177,287),(214,273),(257,311),(239,355),(202,368),(185,414),(143,393),(118,350)],fill=(204,194,169),outline=(125,111,91))
        for k in range(4): d.line((95,420+k*8,292,420+k*8),fill=(169,153,126),width=2)
        text(d,"1939–1945",(90,245),18,burgundy)
        d.line((82,535,455,535),fill=burgundy,width=4)
        for x,lab in [(95,"1939"),(210,"1942"),(325,"1944"),(440,"1945")]:
            d.ellipse((x-6,529,x+6,541),fill=mustard,outline=burgundy,width=1)
            text(d,lab,(x-18,548),10,ink)
    elif category=="shopping":
        rounded(d,(70,265,300,455),(247,242,230),ink,12,2)
        for row in range(2):
            for k in range(4):
                x=88+k*48; y=292+row*75
                rounded(d,(x,y,x+30,y+48),[MINT,ORANGE,(232,174,164),BLUE][(k+row)%4],ink,5,1)
        text(d,"PRIX",(128,470),16,burgundy)
    elif category in ("bank","growth"):
        chart(d,70,260,260,185,t,down=category=="risk")
        text(d,"ÉVOLUTION",(112,465),15,green)
        coin(d,275,260,27,t)
    elif category=="work":
        rounded(d,(75,270,312,435),(227,237,232),green,14,2)
        d.rectangle((105,310,280,327),fill=green)
        d.rectangle((105,350,245,363),fill=(173,191,177))
        d.rectangle((105,385,265,398),fill=(173,191,177))
        text(d,"ACTIVITÉ",(116,455),15,green)
    else:
        rounded(d,(82,260,310,440),(239,235,222),mustard,18,3)
        d.ellipse((145,292,245,392),fill=(255,225,143),outline=mustard,width=5)
        text(d,"IDÉE",(166,325),24,burgundy)
    rounded(d,(25,755,350,905),(255,253,247),muted,20,2)
    text(d,kind.upper()[:22],(45,778),13,green)
    caption=" ".join(words[6:13]) if len(words)>6 else phrase
    if len(caption)>29: caption=caption[:26].rsplit(" ",1)[0]+"…"
    text(d,caption,(45,814),15,ink,True)
    d.rectangle((45,875,325,882),fill=(232,226,211))
    d.rectangle((45,875,45+int(280*index/max(total,1)),882),fill=burgundy)
    person(d,425,660,t,.78,index,BLUE)
def _speech_activity(audio_path, frame_count):
    """Return one voice-activity flag per animation frame from the actual WAV."""
    try:
        with wave.open(str(audio_path), "rb") as wav:
            rate=wav.getframerate()
            channels=wav.getnchannels()
            width=wav.getsampwidth()
            if width != 2:
                return [True]*frame_count
            per_frame=max(1,round(rate/RATE))
            flags=[]
            levels=[]
            for _ in range(frame_count):
                raw=wav.readframes(per_frame)
                if not raw:
                    levels.append(0.0)
                    continue
                samples=array.array("h")
                samples.frombytes(raw)
                if samples and sys.byteorder != "little":
                    samples.byteswap()
                rms=math.sqrt(sum(v*v for v in samples)/max(1,len(samples)))
                levels.append(rms)
            peak=max(levels,default=0.0)
            threshold=max(260.0,peak*0.105)
            flags=[level>=threshold for level in levels]
            return flags + [False]*max(0,frame_count-len(flags))
    except Exception:
        return [True]*frame_count


def render_motion_scene(output,audio,phrase,index,total,duration,kind,context=""):
    global ACTIVE_EMOTION, ACTIVE_SPEAKING
    out=Path(output); out.parent.mkdir(parents=True,exist_ok=True)
    # Emotion is derived from the current spoken beat, never the entire script.
    # This prevents one negative word elsewhere in the video from making every scene worried.
    emotional_text=phrase.lower()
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
    category=semantic(phrase,context)
    low=phrase.lower()
    labels={"shopping":"LE PRIX EN ACTION","business":"DU PROSPECT AU CLIENT","bank":"DANS LES BANQUES","growth":"FAIRE GRANDIR","work":"LE MONDE DU TRAVAIL","risk":"LE SIGNAL D'ALERTE","public":"L'ACTION PUBLIQUE","general":"EN CLAIR"}
    # Every beat gets a distinct shot language, not just a different title on the same backdrop.
    shot=(index*5 + sum(ord(c) for c in phrase[:12])*3 + len(kind)*7)%12
    frames=max(1,int(math.ceil(duration*RATE)))
    speech_flags=_speech_activity(audio,frames)
    # Never leave FFmpeg stderr unread while streaming raw frames into stdin:
    # a full PIPE can deadlock both processes on long scenes.
    proc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{SW*DRAW_SCALE}x{SH*DRAW_SCALE}","-r",str(RATE),"-i","-","-i",str(audio),
      "-vf",f"zoompan=z='1.012+0.052*on/{frames}+0.006*sin(on/30*1.15+{index}*0.4)':x='(iw-iw/zoom)/2+(iw-iw/zoom)*0.22*sin(on/30*0.72+{index})':y='(ih-ih/zoom)/2+(ih-ih/zoom)*0.12*cos(on/30*0.61+{index}*0.3)':d=1:s={SW*DRAW_SCALE}x{SH*DRAW_SCALE}:fps={RATE},format=yuv420p","-map","0:v","-map","1:a","-frames:v",str(frames),
      "-c:v","libx264","-preset","ultrafast","-tune","fastdecode","-profile:v","main","-level:v","4.1","-crf","18","-maxrate","8M","-bufsize","16M","-c:a","aac","-b:a","160k","-shortest",str(out)],
      stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for n in range(frames):
        ACTIVE_SPEAKING=speech_flags[n] if n<len(speech_flags) else False
        t=n/RATE; p=min(1,t/1.1); pulse=1+.06*math.sin(t*7)
        im=Image.new("RGB",(SW*DRAW_SCALE,SH*DRAW_SCALE),BG); d=HiResDraw(im)
        # Continue into the full animated scene compositor; the old early exit
        # skipped every purpose-built background, prop animation and character beat.
        # Six distinct environments replace the repeated city skyline.
        shift=int(38*math.sin(t*3.1))
        # Warm cream stage and subtle pastel accents echo the supplied retro-anime reference.
        scenes=[
            ((247,241,225),(235,224,202),(218,229,218)),
            ((247,241,225),(235,224,202),(205,220,232)),
            ((247,241,225),(235,224,202),(225,207,181)),
            ((247,241,225),(235,224,202),(208,211,230)),
            ((247,241,225),(235,224,202),(215,198,187)),
            ((247,241,225),(235,224,202),(195,219,207))
        ]
        wall,floor,accent_bg=scenes[shot%6]
        d.rectangle((0,0,SW,SH),fill=wall)
        # Quiet geometric/music-note wallpaper, a signature feature of the supplied reference.
        pattern=(226,218,196)
        for gy in range(72,690,92):
            for gx in range(24+(gy//92%2)*38,SW,104):
                d.ellipse((gx,gy,gx+8,gy+8),outline=pattern,width=2)
                d.rectangle((gx+27,gy+18,gx+43,gy+25),outline=pattern,width=2)
                d.line((gx+61,gy+3,gx+61,gy+20),fill=pattern,width=2)
                d.ellipse((gx+57,gy+16,gx+65,gy+24),fill=pattern)
        # Subtle moving foreground particles create depth without cluttering captions.
        for k in range(4):
            px=(k*173+int(t*54+index*19))%(SW+36)-18
            py=205+k*92+int(7*math.sin(t*2.5+k))
            d.ellipse((px,py,px+9,py+9),fill=(255,255,255,115))
        # Background motifs vary by shot: store windows, office panels, home interior,
        # abstract studio, factory windows or civic columns.
        if shot%6==0:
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
        elif category=="growth":
            # Six distinct visual metaphors prevent compound-interest explainers from
            # collapsing into the same chart shot. The presenter stays foregrounded.
            variant=shot%6
            if variant==0:
                # A coin stack grows one level at a time beside the host.
                for k in range(7):
                    height=min(6,k+int(t*1.5)%7)
                    if k<height:
                        yy=620-(k+1)*34
                        d.ellipse((300,yy,410,yy+38),fill=ORANGE,outline=INK,width=3)
                        d.arc((300,yy,410,yy+38),180,360,fill=(255,224,155),width=3)
                person(d,155,505,t,1.22,index,GREEN)
                tag(d,"LE CAPITAL GRANDIT",245,690,t,GREEN)
            elif variant==1:
                # A seed becomes a young plant: growth is visible rather than abstract.
                d.ellipse((285,565,465,625),fill=(151,111,77),outline=INK,width=3)
                d.line((375,565,375,345-int(22*math.sin(t*2))),fill=GREEN,width=13)
                d.ellipse((300,365,382,430),fill=MINT,outline=GREEN,width=3)
                d.ellipse((370,420,455,485),fill=(139,198,151),outline=GREEN,width=3)
                for k in range(5):
                    yy=540-k*42
                    d.ellipse((325+k*9,yy,335+k*9,yy+10),fill=ORANGE)
                person(d,145,515,t,1.20,index,BLUE)
                tag(d,"AVEC DU TEMPS",280,675,t,GREEN)
            elif variant==2:
                # A snowball rolls downhill and gets larger with every beat.
                for k in range(5):
                    rr=18+k*15
                    xx=300+k*43
                    yy=520-k*42+int(5*math.sin(t*4+k))
                    d.ellipse((xx-rr,yy-rr,xx+rr,yy+rr),fill=(235,242,238),outline=BLUE,width=4)
                person(d,125,535,t,1.18,index,BLUE)
                tag(d,"LES GAINS PRODUISENT DES GAINS",220,690,t,ORANGE)
            elif variant==3:
                # A calendar and recurring deposits communicate regularity.
                rounded(d,(275,265,500,570),(255,255,255),INK,18,4)
                d.rectangle((275,265,500,335),fill=GREEN)
                for row in range(3):
                    for col in range(4):
                        xx=300+col*48; yy=365+row*58
                        d.rounded_rectangle((xx,yy,xx+32,yy+32),radius=6,
                                            fill=ORANGE if (row*4+col)<int(t*2)%13 else (231,237,228))
                person(d,135,515,t,1.20,index,GREEN)
                tag(d,"LA RÉGULARITÉ",295,625,t,GREEN)
            elif variant==4:
                # A staircase of increasingly large coins makes compounding legible.
                for k in range(5):
                    x=270+k*43; y=590-k*62
                    rounded(d,(x,y,x+72,y+48),ORANGE,INK,9,3)
                    text(d,"€",(x+22,y+7),25,INK)
                person(d,120,520,t,1.18,index,BLUE)
                tag(d,"PROGRESSION",305,680,t,GREEN)
            else:
                # The host compares a small initial sum with its accumulated result.
                rounded(d,(270,365,365,535),(255,255,255),BLUE,16,4)
                rounded(d,(405,275,515,535),(255,255,255),GREEN,16,4)
                for k in range(2):
                    coin(d,315+k*2,435-k*36,25,t)
                for k in range(6):
                    coin(d,430+(k%2)*42,465-(k//2)*55,19,t)
                d.line((365,450,400,450),fill=ORANGE,width=9)
                d.polygon([(400,450),(382,435),(382,465)],fill=ORANGE)
                person(d,125,520,t,1.18,index,GREEN)
                tag(d,"PETIT DÉPART, EFFET CUMULÉ",260,640,t,ORANGE)
        elif category=="bank":
            variant=shot%3
            if variant==0:
                d.polygon([(285,330),(405,225),(525,330)],fill=ORANGE,outline=INK)
                d.rectangle((300,330,510,590),fill=(255,255,255),outline=INK,width=4)
                for x in (325,390,455): rounded(d,(x,375,x+42,555),(210,224,219),INK,8,2)
                person(d,135,520,t,1.15,index,BLUE)
                coin(d,390+int(65*math.sin(t*3.4)),410,27,t)
                tag(d,"LA BANQUE",330,630,t)
            elif variant==1:
                rounded(d,(285,295,505,590),(255,255,255),INK,18,4)
                text(d,"TAUX",(340,340),25)
                text(d,"%",(350,410),100,GREEN)
                chart(d,285,500,220,150,t,False)
                person(d,135,525,t,1.12,index,GREEN)
            else:
                # A borrower and an advisor exchange a signed agreement.
                rounded(d,(285,325,505,535),(255,255,255),INK,16,3)
                text(d,"CONTRAT",(325,355),22,BLUE)
                for k in range(4): d.line((315,410+k*27,470-(k%2)*45,410+k*27),fill=(170,181,173),width=3)
                person(d,115,525,t,1.08,index,BLUE)
                person(d,430,535,t,1.02,index+1,GREEN)
                tag(d,"ACCORD",335,610,t,GREEN)
        elif category=="business":
            if shot%3==0:
                # A local storefront: the hero spots an opportunity and approaches it.
                d.rectangle((35,255,505,610),fill=(244,232,210),outline=INK,width=4)
                d.rectangle((55,285,485,365),fill=(126,43,53),outline=INK,width=3)
                text(d,"COMMERCE",(145,302),27,(255,255,255))
                d.rectangle((75,385,465,595),fill=(220,235,229),outline=INK,width=3)
                d.rectangle((105,410,245,565),fill=(173,205,204),outline=INK,width=3)
                d.rectangle((280,410,435,565),fill=(248,247,241),outline=INK,width=3)
                for k in range(3):
                    d.rectangle((300,430+k*39,410,438+k*39),fill=(180,193,181))
                person(d,115,625,t,.88,index,BLUE)
                tag(d,"OPPORTUNITÉ LOCALE",245,665,t,GREEN)
            elif shot%3==1:
                # A responsive website mock-up, with elements animating into place.
                rounded(d,(80,265,470,555),(34,43,53),INK,22,4)
                rounded(d,(98,285,452,525),(250,249,242),INK,10,2)
                d.rectangle((98,285,452,330),fill=(33,48,68))
                for k in range(3): d.ellipse((112+k*18,300,120+k*18,308),fill=[RED,ORANGE,GREEN][k])
                d.rounded_rectangle((125,355,425,405),radius=10,fill=(229,237,226))
                d.rectangle((130,370,310,380),fill=GREEN)
                d.rectangle((130,390,260,397),fill=(180,190,181))
                for k in range(3):
                    xx=130+k*96
                    d.rounded_rectangle((xx,425,xx+78,485),radius=8,fill=[(224,236,227),(245,228,207),(225,232,240)][k],outline=(190,198,188),width=1)
                progress=int(190*(.25+.75*abs(math.sin(t*1.1))))
                d.rounded_rectangle((130,500,130+progress,510),radius=5,fill=ORANGE)
                person(d,270,625,t,.82,index,BLUE)
                tag(d,"SITE VITRINE",180,675,t,BLUE)
            else:
                # A client presentation: two people, a proposal and a clear agreement.
                rounded(d,(95,285,445,505),(255,255,255),INK,18,3)
                text(d,"PROPOSITION",(135,310),24,GREEN)
                for k in range(3):
                    d.line((140,365+k*35,395-(k%2)*65,365+k*35),fill=(170,181,173),width=4)
                rounded(d,(190,520,350,600),(246,231,201),ORANGE,12,3)
                text(d,"DEVIS",(220,543),21,INK)
                person(d,100,650,t,.76,index,BLUE)
                person(d,440,650,t,.76,index+1,GREEN)
                tag(d,"ACCORD",195,710,t,GREEN)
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
        # Intentional 8-bit treatment: reduce the vector frame to a compact pixel grid,
        # quantize the palette, then enlarge with nearest-neighbour interpolation.
        # This reproduces the blocky illustrated language of the user's reference clip.
        pixel=im.resize((270,480),Image.Resampling.BILINEAR)
        pixel=pixel.quantize(colors=64,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE).convert("RGB")
        im=pixel.resize((SW*DRAW_SCALE,SH*DRAW_SCALE),Image.Resampling.NEAREST)
        proc.stdin.write(im.tobytes())
    proc.stdin.close(); code=proc.wait()
    if code: raise RuntimeError(f"FFmpeg motion scene failed with exit code {code}.")
    return frames
