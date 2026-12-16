"""Dynamic 2D explainer scene renderer with animated staging and semantic visual beats."""
from PIL import Image, ImageDraw, ImageFont
import math, re, subprocess, wave, array, sys
from functools import lru_cache
from pathlib import Path

SW, SH, RATE = 540, 960, 30
DRAW_SCALE = 2
ACTIVE_EMOTION = "warm"
ACTIVE_SPEAKING = True
ACTIVE_SCENE_INDEX = 0

class HiResDraw:
    def __init__(self, image):
        self.image = image
        self.draw = ImageDraw.Draw(image)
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
@lru_cache(maxsize=1)
def approved_student_sprite():
    """The exact approved Student Hustler standing pose from the character sheet."""
    asset=Path(__file__).parent/"assets"/"student-hustler-standing.webp"
    return Image.open(asset).convert("RGBA")

def person(d,x,y,t,scale=1,pose=0,color=BLUE,emotion=None):
    """Render the approved Student Hustler cutout with restrained idle motion."""
    # Only one canonical Student Hustler per shot. Secondary actor calls in legacy
    # layouts are suppressed so the approved mascot is never duplicated.
    if pose != ACTIVE_SCENE_INDEX:
        return
    sprite=approved_student_sprite()
    # Larger, grounded presence; preserve the original baseline while growing upward.
    h=max(1,int(380*scale))
    w=max(1,int(h*sprite.width/sprite.height))
    frame=sprite.resize((w*DRAW_SCALE,h*DRAW_SCALE),Image.Resampling.LANCZOS)
    sway=math.sin(t*.72)*1.2
    breath=math.sin(t*1.35)*1.0
    px=int((x-w/2+sway)*DRAW_SCALE)
    py=int((y+breath-(h-270*scale))*DRAW_SCALE)
    d.image.paste(frame,(px,py),frame)
    return
    emotion=emotion or ACTIVE_EMOTION
    # Character acting: grounded idle first, with short purposeful step bursts.
    # Avoid the constant treadmill-like leg loop that makes the mascot feel synthetic.
    phase=t*6.8+pose*.83
    gait_gate=max(0.0,min(1.0,(math.sin(t*.72+pose*.9)-.72)/.22))
    stride=math.sin(phase)*gait_gate
    idle_sway=math.sin(t*1.05+pose*.7)
    breath=math.sin(t*1.65+pose*.4)
    bounce=abs(stride)*2.0 + abs(breath)*.65
    worried=emotion in ("worried","sad","overwhelmed")
    hopeful=emotion in ("hopeful","relieved")
    if worried: bounce*=.55
    # Slightly larger on-screen presence; keep proportions and existing staging intact.
    s=scale*1.68
    # Keep feet planted during dialogue; weight shifts are subtle, not lateral sliding.
    x=float(x)+idle_sway*.65*s
    y=float(y)+bounce
    body_lean=idle_sway*1.15 + (1.8 if hopeful else 0.0) - (1.6 if worried else 0.0)
    head_nod=math.sin(t*1.25+pose*.6)*1.25
    ink=(28,29,34); hoodie=(25,27,34); hoodie_hi=(47,50,59)
    seam=(78,80,87); orange=(244,170,59); cream=(248,246,238)
    skin=(190,132,103); skin_light=(211,155,125); skin_shadow=(151,99,79)
    hair=(31,25,25); hair_hi=(66,48,43); sole=(237,164,58)
    head=21*s
    hip_y=y+89*s; foot_y=y+148*s
    d.ellipse((x-34*s,y+151*s,x+34*s,y+159*s),fill=(205,202,192))
    # Dark trousers and modern sneakers.
    for side in (-1,1):
        swing=stride*13*s*side
        ankle_x=x+side*15*s+swing
        knee_x=x+side*12*s+swing*.3
        knee_y=y+118*s-abs(stride)*3*s
        ankle_y=foot_y-abs(stride)*6*s*(1 if side*stride>0 else .2)
        d.line((x+side*10*s,hip_y,knee_x,knee_y),fill=(38,39,47),width=max(5,int(10*s)))
        d.line((knee_x,knee_y,ankle_x,ankle_y),fill=(34,35,43),width=max(5,int(10*s)))
        d.rounded_rectangle((ankle_x-13*s,ankle_y-5*s,ankle_x+20*s,ankle_y+11*s),radius=6*s,fill=cream,outline=ink,width=2)
        d.line((ankle_x-11*s,ankle_y+9*s,ankle_x+18*s,ankle_y+9*s),fill=sole,width=max(3,int(4*s)))
        d.line((ankle_x+10*s,ankle_y-3*s,ankle_x+16*s,ankle_y+5*s),fill=orange,width=max(2,int(3*s)))
    # Backpack sits behind the shoulders and remains a stable character identifier.
    d.rounded_rectangle((x-37*s,y+24*s,x+39*s,y+91*s),radius=13*s,fill=(32,34,43),outline=ink,width=2)
    d.rounded_rectangle((x-31*s,y+34*s,x-24*s,y+79*s),radius=4*s,fill=(62,65,75))
    d.arc((x-28*s,y+13*s,x+28*s,y+67*s),180,355,fill=(91,92,101),width=max(2,int(3*s)))
    # Black hoodie with natural folds, drawstrings and a small gold WF mark.
    lean=(stride*2.0+body_lean)*s
    torso=(x-31*s+lean*.1+body_lean*s*.12,y+14*s,x+31*s+lean*.1+body_lean*s*.12,y+98*s)
    d.rounded_rectangle(torso,radius=13*s,fill=hoodie,outline=ink,width=3)
    d.polygon([(x-26*s,y+26*s),(x-18*s,y+22*s),(x-19*s,y+85*s),(x-27*s,y+89*s)],fill=(36,38,47))
    d.polygon([(x+20*s,y+23*s),(x+28*s,y+29*s),(x+27*s,y+87*s),(x+19*s,y+89*s)],fill=(18,20,27))
    d.arc((x-15*s,y+4*s,x+15*s,y+40*s),180,360,fill=hoodie_hi,width=max(3,int(4*s)))
    d.line((x-5*s,y+31*s,x-8*s,y+50*s),fill=(170,166,157),width=max(1,int(1.3*s)))
    d.line((x+5*s,y+31*s,x+8*s,y+50*s),fill=(170,166,157),width=max(1,int(1.3*s)))
    d.rounded_rectangle((x-18*s,y+71*s,x+18*s,y+88*s),radius=5*s,fill=(31,33,41),outline=seam,width=1)
    # Discreet WF rising-bars chest emblem.
    d.rectangle((x+11*s,y+51*s,x+14*s,y+65*s),fill=orange)
    d.rectangle((x+16*s,y+45*s,x+19*s,y+65*s),fill=orange)
    d.rectangle((x+21*s,y+39*s,x+24*s,y+65*s),fill=orange)
    # Head, neck and softly shaded warm caramel complexion.
    head_x=x+(stride*.7+body_lean*.18)*s; head_y=y-24*s+head_nod*s
    d.rounded_rectangle((head_x-7*s,y+1*s,head_x+7*s,y+27*s),radius=5*s,fill=skin_shadow)
    d.ellipse((head_x-head-4*s,head_y+2*s,head_x-head+5*s,head_y+18*s),fill=skin,outline=(100,69,57),width=1)
    d.ellipse((head_x+head-5*s,head_y+2*s,head_x+head+4*s,head_y+18*s),fill=skin,outline=(100,69,57),width=1)
    d.ellipse((head_x-head,head_y-head,head_x+head,head_y+head*1.08),fill=skin_light,outline=(91,62,53),width=1)
    d.ellipse((head_x+3*s,head_y-8*s,head_x+head-1*s,head_y+head*.95),fill=skin)
    d.ellipse((head_x+10*s,head_y+2*s,head_x+head-1*s,head_y+head*.95),fill=skin_shadow)
    # Dense natural curls: rounded silhouette with individually varied curl highlights.
    d.ellipse((head_x-head-3*s,head_y-head-9*s,head_x+head+3*s,head_y+head*.40),fill=hair)
    curls=[(-18,-28),(-10,-34),(-1,-36),(9,-33),(18,-27),(-24,-19),(-14,-22),(-4,-25),(7,-24),(19,-20),(25,-13),(-25,-8),(-17,-12),(-7,-15),(4,-15),(15,-12),(24,-6)]
    for j,(cx,cy) in enumerate(curls):
        rr=(5.4 if j%3 else 6.4)*s
        d.ellipse((head_x+cx*s-rr,head_y+cy*s-rr,head_x+cx*s+rr,head_y+cy*s+rr),fill=hair_hi if j%4==0 else hair,outline=(48,35,33),width=1)
        if j%2==0:
            d.arc((head_x+cx*s-rr*.65,head_y+cy*s-rr*.65,head_x+cx*s+rr*.65,head_y+cy*s+rr*.65),195,305,fill=(92,65,55),width=max(1,int(.9*s)))
    # Mature, proportionate eyes and restrained facial acting.
    blink=abs(math.sin(t*2.5+pose))>.982
    eye_y=head_y+2*s
    eye_w=6.5*s; eye_h=6.3*s
    for side in (-1,1):
        ex=head_x+side*9*s
        if blink:
            d.arc((ex-eye_w,eye_y-2*s,ex+eye_w,eye_y+4*s),5,175,fill=(67,48,42),width=max(2,int(1.5*s)))
        else:
            d.ellipse((ex-eye_w,eye_y-eye_h/2,ex+eye_w,eye_y+eye_h),fill=(246,238,222),outline=(78,54,46),width=1)
            iris_y=eye_y+(1.1*s if worried else .3*s)
            d.ellipse((ex-2.5*s,iris_y-2.8*s,ex+2.5*s,iris_y+2.8*s),fill=(74,48,35))
            d.ellipse((ex-1.3*s,iris_y-2*s,ex+1.3*s,iris_y+2*s),fill=(28,25,23))
            d.ellipse((ex-1*s,iris_y-1.8*s,ex,iris_y-.8*s),fill=cream)
    brow=(55,38,34)
    if worried:
        d.line((head_x-15*s,eye_y-7*s,head_x-4*s,eye_y-4*s),fill=brow,width=max(2,int(2*s)))
        d.line((head_x+4*s,eye_y-4*s,head_x+15*s,eye_y-7*s),fill=brow,width=max(2,int(2*s)))
    else:
        d.line((head_x-15*s,eye_y-7*s,head_x-4*s,eye_y-8*s),fill=brow,width=max(2,int(2*s)))
        d.line((head_x+4*s,eye_y-8*s,head_x+15*s,eye_y-7*s),fill=brow,width=max(2,int(2*s)))
    d.line((head_x,head_y+3*s,head_x-1.2*s,head_y+11*s),fill=skin_shadow,width=max(1,int(1.1*s)))
    d.arc((head_x-4*s,head_y+8*s,head_x+4*s,head_y+14*s),5,165,fill=skin_shadow,width=max(1,int(1.2*s)))
    if ACTIVE_SPEAKING:
        d.ellipse((head_x-3.5*s,head_y+15*s,head_x+3.5*s,head_y+22*s),fill=(91,42,42),outline=(126,72,65),width=1)
        d.line((head_x-2*s,head_y+16*s,head_x+2*s,head_y+16*s),fill=(249,224,202),width=1)
    elif worried:
        d.arc((head_x-5*s,head_y+16*s,head_x+5*s,head_y+24*s),195,345,fill=(105,57,53),width=max(2,int(1.8*s)))
    elif hopeful:
        d.arc((head_x-6*s,head_y+12*s,head_x+6*s,head_y+23*s),8,172,fill=(105,57,53),width=max(2,int(1.8*s)))
    else:
        d.line((head_x-4*s,head_y+18*s,head_x+4*s,head_y+18*s),fill=(105,57,53),width=max(1,int(1.3*s)))
    # Anatomically connected arms: each sleeve is a continuous shoulder-to-wrist form.
    # Joint caps overlap the segments so there are no visible gaps or floating hands.
    gesture_mode=int((t*0.26+pose*0.61))%5
    if worried:
        gesture_mode=0
    drift=math.sin(t*1.05+pose)*1.0*s

    def draw_arm(side, elbow, wrist, hand, pointing=False, hand_on_chin=False):
        shoulder=(x+side*25*s,y+35*s)
        elbow=(x+elbow[0]*s,y+elbow[1]*s)
        wrist=(x+wrist[0]*s,y+wrist[1]*s)
        hand=(x+hand[0]*s,y+hand[1]*s)
        # Upper sleeve: rounded, overlapping strokes create one solid limb.
        d.line((shoulder,elbow),fill=ink,width=max(9,int(19*s)),joint="curve")
        d.line((shoulder,elbow),fill=hoodie_hi,width=max(8,int(16*s)),joint="curve")
        d.line((shoulder,elbow),fill=hoodie,width=max(5,int(11*s)),joint="curve")
        # Elbow is a soft bend, not a sharp hinge.
        rr=7*s
        d.ellipse((elbow[0]-rr,elbow[1]-rr,elbow[0]+rr,elbow[1]+rr),fill=hoodie_hi,outline=ink,width=1)
        # Forearm sleeve remains connected all the way to a defined cuff.
        d.line((elbow,wrist),fill=ink,width=max(9,int(18*s)),joint="curve")
        d.line((elbow,wrist),fill=hoodie_hi,width=max(7,int(15*s)),joint="curve")
        d.line((elbow,wrist),fill=hoodie,width=max(5,int(10*s)),joint="curve")
        # Cuff sits at the wrist; the hand begins directly beyond it.
        dx,dy=hand[0]-wrist[0],hand[1]-wrist[1]
        mag=max(1.0,math.hypot(dx,dy)); ux,uy=dx/mag,dy/mag
        cuff_r=5.0*s
        d.ellipse((wrist[0]-cuff_r,wrist[1]-cuff_r,wrist[0]+cuff_r,wrist[1]+cuff_r),fill=(59,61,69),outline=ink,width=1)
        palm_c=(wrist[0]+ux*5*s,wrist[1]+uy*5*s)
        palm_r=6.2*s
        d.ellipse((palm_c[0]-palm_r,palm_c[1]-palm_r,palm_c[0]+palm_r,palm_c[1]+palm_r),fill=skin_light,outline=ink,width=1)
        if pointing:
            # Index finger grows from the palm, with the remaining fingers kept curled.
            d.line((palm_c[0],palm_c[1],palm_c[0]+ux*15*s,palm_c[1]+uy*15*s),fill=skin,width=max(3,int(4*s)))
            d.ellipse((palm_c[0]+ux*12*s-2*s,palm_c[1]+uy*12*s-2*s,
                       palm_c[0]+ux*12*s+2*s,palm_c[1]+uy*12*s+2*s),fill=skin_light)
        elif hand_on_chin:
            d.line((palm_c[0],palm_c[1],palm_c[0]+4*s,palm_c[1]-8*s),fill=skin,width=max(3,int(4*s)))
        else:
            # Subtle curled fingers, attached to the palm rather than detached dots.
            for k in (-1,0,1):
                fx=palm_c[0]+ux*3*s+k*2.4*s
                fy=palm_c[1]+uy*3*s+abs(k)*1.2*s
                d.line((fx,fy,fx+ux*2.2*s,fy+uy*2.2*s),fill=skin_shadow,width=max(1,int(1.3*s)))

    if gesture_mode==4:
        # Crossed arms rest against the chest. Draw the far arm first, then the near arm.
        draw_arm(-1,(-15,59),(-3,67),(8,70))
        draw_arm(1,(15,59),(3,72),(-9,69))
    else:
        # Both shoulders stay anchored to the hoodie; only the forearms change pose.
        left_elbow=(-36,64); left_wrist=(-31,85); left_hand=(-30,91)
        right_elbow=(36,64); right_wrist=(31,85); right_hand=(30,91)
        left_wrist=(left_wrist[0],left_wrist[1]+drift/s)
        left_hand=(left_hand[0],left_hand[1]+drift/s)
        right_wrist=(right_wrist[0],right_wrist[1]+drift/s)
        right_hand=(right_hand[0],right_hand[1]+drift/s)
        if gesture_mode==1:
            right_elbow=(39,57); right_wrist=(31,75); right_hand=(29,81)
        elif gesture_mode==2:
            right_elbow=(42,57); right_wrist=(55,45); right_hand=(64,40)
        elif gesture_mode==3:
            left_elbow=(-39,61); left_wrist=(-28,31); left_hand=(-21,22)
        # Draw the arm closer to the body first so overlaps look physically plausible.
        draw_arm(-1,left_elbow,left_wrist,left_hand,hand_on_chin=(gesture_mode==3))
        draw_arm(1,right_elbow,right_wrist,right_hand,pointing=(gesture_mode==2))

def coin(d,x,y,r,t):
    y+=math.sin(t*5+x)*9
    d.ellipse((x-r,y-r,x+r,y+r),fill=ORANGE,outline=INK,width=3)
    text(d,"$",(x-r*.37,y-r*.73),max(13,int(r*1.1)),INK)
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
        # Business context must win over incidental mentions of price or purchasing.
        if any(k in value for k in ("client","commerce","boutique","site web","site internet","maquette","prospect","devis","artisan","vente","vitrine","service client","business","startup","shop","storefront","website","customer","sales","offer","service","first sale","idea","paying customer","local business")): return "business"
        if any(k in value for k in ("prix","panier","courses","inflation","achat","consomm","magasin","ticket","price","groceries","shopping","purchase")): return "shopping"
        if any(k in value for k in ("banque","crédit","prêt","taux","dette","emprunt","intérêt","interet","bank","loan","debt","interest rate")): return "bank"
        if any(k in value for k in ("invest","épargne","capital","rendement","bourse","placement","action","saving","investment","stock","compound")): return "growth"
        if any(k in value for k in ("salaire","emploi","travail","entreprise","revenu","production","salari","salary","job","work","income","student","school","study","budget","money","young people")): return "work"
        if any(k in value for k in ("risque","perte","crise","baisse","danger","chute","risk","loss","crash","scam","fraud")): return "risk"
        if any(k in value for k in ("état","service public","impôt","taxe","administration","mairie","collectivité","government","tax","public service")): return "public"
        return "general"

    category=classify(s)
    contextual=classify(c)
    # Generic verbs ("faire travailler son argent") and isolated mentions of interest
    # must not override a clear topic such as compound interest or investing.
    if contextual == "business" and category in ("general","work","bank","shopping"):
        return "business"
    if contextual in ("growth","shopping","risk","public") and category in ("general","work","bank"):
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
    text(d,("THE BIG STORY" if "war" in context.lower() or "history" in context.lower() else "WHAT TO KNOW"),(39,35),15,green)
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
        text(d,"PRICES",(128,470),16,burgundy)
    elif category in ("bank","growth"):
        chart(d,70,260,260,185,t,down=category=="risk")
        text(d,"GROWTH",(112,465),15,green)
        coin(d,275,260,27,t)
    elif category=="work":
        rounded(d,(75,270,312,435),(227,237,232),green,14,2)
        d.rectangle((105,310,280,327),fill=green)
        d.rectangle((105,350,245,363),fill=(173,191,177))
        d.rectangle((105,385,265,398),fill=(173,191,177))
        text(d,"ACTIVITY",(116,455),15,green)
    else:
        rounded(d,(82,260,310,440),(239,235,222),mustard,18,3)
        d.ellipse((145,292,245,392),fill=(255,225,143),outline=mustard,width=5)
        text(d,"IDEA",(166,325),24,burgundy)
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



def money_visual_index(phrase, index=2):
    """Map a complete narration beat to one concrete money scene."""
    s = re.sub(r"[^a-z0-9$ ]+", " ", phrase.lower())
    rules = [
        (("first $100", "one hundred dollars", "first one hundred", "first payment", "first income", "customer paid", "payment received", "revenue"), 2),
        (("write down", "record", "sales log", "who paid", "how much", "transaction", "date"), 3),
        (("supplies", "software", "transport", "payment fee", "platform fee", "subtract the costs", "job possible", "expenses", "expense", "costs"), 4),
        (("tax", "bills", "set aside", "reserve", "obligations"), 7),
        (("separate", "business account", "personal spending", "envelope"), 6),
        (("pay yourself", "your own pay", "pay yourself", "take-home pay", "pay yourself"), 9),
        (("reinvest", "improve the next job", "upgrade", "tools"), 8),
        (("review", "check the numbers", "explain where", "every dollar", "end of the week"), 10),
        (("profit", "remaining cash", "what remains", "left over"), 5),
    ]
    for terms, visual_index in rules:
        if any(term in s for term in terms):
            return visual_index
    return max(2, min(10, index))

def specific_visual_kind(phrase):
    """Choose a concrete prop-led visual from the current spoken beat."""
    s = phrase.lower()
    if any(k in s for k in ("first $100", "one hundred dollars", "first one hundred", "first payment", "first income", "revenue", "profit", "expenses", "expense", "tax", "supplies", "software", "platform fee", "payment fee", "reinvest", "pay yourself", "your own pay", "money left", "record the sale", "business money", "costs linked", "customer pays", "record the amount", "list every cost", "upcoming costs", "review the numbers", "every dollar went", "save this plan")):
        return "money"
    if any(k in s for k in ("first client", "first customer", "potential customer", "contact", "outreach", "send a message", "personalized message", "reply", "follow up", "paid customer", "first sale", "three people")):
        return "client"
    if any(k in s for k in ("tutoring", "editing", "designing", "design", "website", "portfolio", "skill", "service", "video editing", "online presence")):
        return "skill"
    if any(k in s for k in ("student", "studies", "studying", "school", "college", "university", "class", "exam", "homework", "study session")):
        return "student"
    return None

def draw_money_scene(d,t,index,phrase):
    """Distinct compositions for the hook, each money beat, and the final CTA."""
    ink=(35,39,42); navy=(25,48,70); orange=(247,143,54); green=(69,151,117)
    blue=(92,139,178); pale=(231,239,228); paper=(255,253,247)
    visual_index = index if index in (1,11) else money_visual_index(phrase, index)
    titles={
      1:"YOUR FIRST PAYDAY",2:"THE PAYMENT",3:"THE PAPER TRAIL",4:"THE REAL COST",5:"THE PROFIT SPLIT",
      6:"TWO SEPARATE POTS",7:"MONEY SET ASIDE",8:"UPGRADE YOUR TOOLS",
      9:"PAY YOURSELF",10:"CHECK THE NUMBERS",11:"SAVE THE PLAN"
    }
    text(d,titles.get(visual_index,"YOUR FIRST $100"),(34,190),20,navy)
    # No repeated framed card: the main prop occupies a different part of the frame in every beat.
    if visual_index==1:
        # Hook: a dramatic first-payday reveal, deliberately distinct from the payment receipt scene.
        d.rectangle((0,600,SW,690),fill=(229,226,214))
        d.polygon([(68,300),(390,260),(465,610),(125,660)],fill=(255,253,247),outline=ink)
        d.polygon([(68,300),(245,395),(390,260)],fill=(238,231,211),outline=ink)
        text(d,"YOUR FIRST",(145,350),19,blue)
        text(d,"$100",(155,405),78,green)
        d.ellipse((355,245,485,375),fill=orange,outline=ink,width=4)
        text(d,"!",(397,263),70,paper)
        person(d,270,675,t,.78,index,BLUE)
    elif visual_index==2:
        # Dramatic payment notification close-up.
        d.rounded_rectangle((38,285,502,565),radius=34,fill=(225,241,229),outline=green,width=5)
        d.ellipse((75,335,175,435),fill=green)
        d.line((101,385,124,407,151,365),fill=paper,width=12)
        text(d,"PAYMENT RECEIVED",(195,340),22,green)
        text(d,"$100",(190,390),76,navy)
        for k in range(3):
            d.arc((60-k*13,300-k*13,190+k*13,465+k*13),205,330,fill=(159,207,174),width=3)
        person(d,270,640,t,.76,index,BLUE)
    elif visual_index==3:
        # Overhead ledger and pen: a close-up of recording the transaction.
        d.polygon([(95,260),(435,235),(480,665),(125,690)],fill=(231,224,208),outline=ink)
        d.polygon([(115,245),(455,225),(475,640),(135,665)],fill=paper,outline=ink)
        text(d,"SALES LOG",(165,275),24,navy)
        for k,(lab,val) in enumerate((("DATE","JUN 12"),("CUSTOMER","FIRST CLIENT"),("SERVICE","EDITING"),("PAID","$100"))):
            yy=350+k*65
            text(d,lab,(155,yy),14,blue)
            text(d,val,(280,yy-3),17,ink)
            d.line((150,yy+35,425,yy+35),fill=(215,218,210),width=2)
        d.line((390,610,475,525),fill=orange,width=13)
        d.polygon([(475,525),(486,510),(465,520)],fill=ink)
    elif visual_index==4:
        # Three oversized expense objects, not a repeated grid of mini-cards.
        d.rectangle((0,610,SW,690),fill=(225,218,202))
        # laptop/software subscription
        d.rounded_rectangle((35,320,235,485),radius=18,fill=navy,outline=ink,width=4)
        d.rectangle((55,342,215,455),fill=(237,244,238))
        text(d,"APP",(105,365),25,green); text(d,"$12",(90,405),35,navy)
        d.polygon([(25,490),(245,490),(270,520),(5,520)],fill=(174,184,184),outline=ink)
        # supplies box
        d.rectangle((295,385,480,555),fill=(229,188,135),outline=ink,width=4)
        d.line((295,430,480,430),fill=ink,width=3); d.line((388,385,388,555),fill=ink,width=3)
        text(d,"SUPPLIES",(315,465),17,navy)
        # receipt hanging in foreground
        d.polygon([(355,205),(480,215),(465,365),(340,355)],fill=paper,outline=ink)
        for k in range(4): d.line((360,245+k*25,450-(k%2)*18,250+k*25),fill=(145,151,145),width=3)
        text(d,"COST",(375,330),15,RED)
    elif visual_index==5:
        # Large flowing allocation diagram; animate the money moving into buckets.
        coin(d,270,325,72,t)
        d.line((270,405,270,455),fill=navy,width=8)
        d.polygon([(270,475),(253,450),(287,450)],fill=navy)
        buckets=[(28,"COSTS",blue),(155,"RESERVE",orange),(282,"TOOLS",green),(409,"YOU",navy)]
        for x,label,col in buckets:
            d.rounded_rectangle((x,500,x+102,650),radius=18,fill=paper,outline=col,width=4)
            d.rectangle((x+12,570,x+90,635),fill=col)
            text(d,label,(x+8,520),12,navy)
            d.ellipse((x+40,580,x+62,602),fill=paper)
    elif visual_index==6:
        # Hard split composition: personal and business money cannot be confused.
        d.rectangle((0,255,270,690),fill=(224,239,230))
        d.rectangle((270,255,SW,690),fill=(249,230,210))
        text(d,"BUSINESS",(45,290),21,green); text(d,"PERSONAL",(315,290),21,orange)
        d.rounded_rectangle((48,375,225,590),radius=26,fill=paper,outline=green,width=5)
        d.rounded_rectangle((315,375,492,590),radius=26,fill=paper,outline=orange,width=5)
        text(d,"$",(103,420),88,green); text(d,"$",(370,420),88,orange)
        d.line((270,270,270,670),fill=navy,width=5)
        d.ellipse((247,445,293,491),fill=paper,outline=navy,width=4)
        text(d,"KEEP THEM APART",(142,625),14,navy)
    elif visual_index==7:
        # Tax / obligations envelope with money visibly reserved.
        d.polygon([(55,390),(485,390),(450,645),(90,645)],fill=(236,221,190),outline=ink)
        d.polygon([(55,390),(270,535),(485,390)],fill=(250,239,216),outline=ink)
        d.rounded_rectangle((145,280,395,465),radius=20,fill=paper,outline=orange,width=5)
        text(d,"SET ASIDE",(190,315),20,orange)
        text(d,"TAX + BILLS",(177,365),27,navy)
        for k in range(4):
            d.ellipse((115+k*85,565,165+k*85,615),fill=orange,outline=ink,width=2)
    elif visual_index==8:
        # Before/after tool upgrade: phone editing screen replaces primitive coin grid.
        d.rounded_rectangle((55,280,225,590),radius=28,fill=(40,53,64),outline=ink,width=5)
        d.rounded_rectangle((72,310,208,545),radius=12,fill=(231,238,231))
        text(d,"OLD",(110,385),24,RED); text(d,"BASIC",(94,430),17,navy)
        d.polygon([(245,420),(295,380),(295,460)],fill=orange)
        d.rounded_rectangle((325,260,485,585),radius=26,fill=navy,outline=ink,width=5)
        d.rounded_rectangle((341,280,469,555),radius=12,fill=(237,245,238))
        text(d,"NEW",(370,340),24,green); text(d,"PRO",(370,390),34,navy)
        for k in range(3):
            d.rounded_rectangle((360,455+k*25,450,465+k*25),radius=5,fill=[green,blue,orange][k])
        tag(d,"REINVEST WITH A REASON",105,660,t,green)
    elif visual_index==9:
        # Wallet / envelope metaphor, framed as a personal payout rather than a chart.
        d.rounded_rectangle((72,340,468,590),radius=34,fill=(112,75,54),outline=ink,width=5)
        d.rounded_rectangle((95,365,445,565),radius=25,fill=(157,111,76),outline=(85,57,43),width=3)
        d.rounded_rectangle((270,405,485,505),radius=18,fill=(239,231,211),outline=ink,width=4)
        text(d,"YOUR PAY",(292,432),20,navy)
        coin(d,355,520,32,t)
        for k in range(3):
            d.line((110,390+k*35,220,390+k*35),fill=(196,155,119),width=3)
    elif visual_index==11:
        # CTA: a large save/bookmark action, visually distinct from the review dashboard.
        d.rounded_rectangle((70,275,470,655),radius=34,fill=(229,241,231),outline=green,width=5)
        d.rounded_rectangle((165,325,375,590),radius=22,fill=paper,outline=navy,width=4)
        d.polygon([(225,325),(315,325),(315,485),(270,450),(225,485)],fill=orange,outline=navy)
        text(d,"SAVE",(210,505),34,navy)
        text(d,"THIS PLAN",(178,550),22,green)
        person(d,95,680,t,.62,index,BLUE)
    else:
        # Review dashboard: full-width chart, checklist and a moving cursor.
        d.rounded_rectangle((38,285,502,640),radius=22,fill=(29,47,62),outline=ink,width=4)
        d.rounded_rectangle((58,310,482,615),radius=12,fill=(246,248,241))
        text(d,"PROJECT REVIEW",(88,335),20,navy)
        vals=[.35,.58,.48,.77,.68,.9]
        pts=[]
        for k,v in enumerate(vals):
            x=95+k*67; y=510-int(v*115)+math.sin(t*2+k)*5
            pts.append((x,y))
        d.line(pts,fill=green,width=7,joint="curve")
        for x,y in pts: d.ellipse((x-6,y-6,x+6,y+6),fill=orange)
        for k,lab in enumerate(("INCOME","COSTS","PROFIT")):
            yy=550+k*20
            d.ellipse((360,yy,373,yy+13),fill=[green,orange,blue][k])
            text(d,lab,(385,yy-1),10,navy)
        person(d,110,650,t,.72,index,BLUE)

def render_motion_scene(output,audio,phrase,index,total,duration,kind,context="",writer=None):
    global ACTIVE_EMOTION, ACTIVE_SPEAKING, ACTIVE_SCENE_INDEX
    ACTIVE_SCENE_INDEX = index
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
    elif kind=="CALL TO ACTION" or any(k in emotional_text for k in ("solution","espoir","progrès","réussite","épargne")):
        ACTIVE_EMOTION="hopeful"
    else:
        ACTIVE_EMOTION="warm"
    category=semantic(phrase,context)
    specific_visual=specific_visual_kind(phrase)
    low=phrase.lower()
    labels={"shopping":"PRICES IN ACTION","business":"BUSINESS BASICS","bank":"INSIDE BANKING","growth":"GROWING YOUR MONEY","work":"THE WORLD OF WORK","risk":"WARNING SIGNS","public":"PUBLIC ACTION","general":"IN PLAIN ENGLISH"}
    # A specific visual family overrides broad topic labels: the header must describe
    # the current lesson, not a generic customer-acquisition category.
    # Keep every on-screen headline anchored to the actual spoken beat.
    # Avoid generic money hooks that can contradict the title or narration.
    scene_label = " ".join(phrase.split()[:6]).upper().strip(" .,!?:;")
    if len(scene_label) > 34:
        scene_label = scene_label[:31].rsplit(" ", 1)[0] + "…"
    # Every beat gets a distinct shot language, not just a different title on the same backdrop.
    shot=(index*5 + sum(ord(c) for c in phrase[:12])*3 + len(kind)*7)%12
    frames=max(1,int(math.ceil(duration*RATE)))
    speech_flags=_speech_activity(audio,frames)
    # Never leave FFmpeg stderr unread while streaming raw frames into stdin:
    # a full PIPE can deadlock both processes on long scenes.
    own_writer = writer is None
    if own_writer:
        proc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{SW*DRAW_SCALE}x{SH*DRAW_SCALE}","-r",str(RATE),"-i","-","-i",str(audio),
          "-vf",f"zoompan=z='1.006+0.026*on/{frames}+0.0025*sin(on/30*0.85+{index}*0.4)':x='(iw-iw/zoom)/2+(iw-iw/zoom)*0.12*sin(on/30*0.52+{index})':y='(ih-ih/zoom)/2+(ih-ih/zoom)*0.06*cos(on/30*0.46+{index}*0.3)':d=1:s={SW*DRAW_SCALE}x{SH*DRAW_SCALE}:fps={RATE},format=yuv420p","-map","0:v","-map","1:a","-frames:v",str(frames),
          "-c:v","libx264","-preset","ultrafast","-tune","fastdecode","-profile:v","main","-level:v","4.1","-crf","18","-maxrate","8M","-bufsize","16M","-c:a","aac","-b:a","160k","-shortest",str(out)],
          stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    else:
        proc=writer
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
        if kind=="HOOK":
            # The opening visual repeats the real hook, not a hard-coded money promise.
            rounded(d,(42,230,498,500),(255,253,247),ORANGE,28,5)
            hook_words=phrase.split()
            hook_lines=[" ".join(hook_words[:4])," ".join(hook_words[4:8])," ".join(hook_words[8:12])]
            for line_no,line in enumerate(hook_lines):
                if line:
                    text(d,line.upper(),(72,280+line_no*58),23 if len(line)<27 else 19,GREEN if line_no==0 else INK)
            d.line((72,455,455,455),fill=(218,211,194),width=4)
            person(d,270,570,t,1.12,index,BLUE)
            tag(d,"WEALTH FACTORY",165,735,t,ORANGE)
        elif kind=="CALL TO ACTION":
            # Close with the exact requested action; do not invent a different CTA.
            rounded(d,(42,230,498,600),(255,253,247),GREEN,26,4)
            text(d,"WEALTH FACTORY",(78,270),30,GREEN)
            cta_words=phrase.split()
            cta_lines=[" ".join(cta_words[i:i+5]) for i in range(0,min(len(cta_words),15),5)]
            for line_no,line in enumerate(cta_lines):
                if line:
                    text(d,line.upper(),(78,345+line_no*48),20 if len(line)<30 else 17,INK if line_no else GREEN)
            person(d,270,555,t,.86,index,GREEN)
            tag(d,"TAKE THE NEXT STEP",155,735,t,ORANGE)

        elif specific_visual == "student":
            # Student workspace: study calendar, laptop and a bounded focus session.
            rounded(d,(65,255,475,555),(255,255,255),INK,24,4)
            d.rounded_rectangle((88,278,452,505),radius=15,fill=(27,43,59),outline=(13,25,36),width=4)
            d.rounded_rectangle((105,296,435,484),radius=8,fill=(239,245,239),outline=(179,196,185),width=2)
            text(d,"THIS WEEK",(128,312),19,BLUE)
            for k,(lab,col) in enumerate((("STUDY",BLUE),("CLIENT WORK",GREEN),("REST",ORANGE))):
                yy=356+k*39
                rounded(d,(125,yy,410,yy+28),(255,255,255),col,8,2)
                text(d,lab,(139,yy+5),14,col)
                d.rounded_rectangle((315,yy+9,390,yy+18),radius=5,fill=(224,229,222))
                d.rounded_rectangle((315,yy+9,315+int(75*(.35+.3*abs(math.sin(t*1.2+k)))),yy+18),radius=5,fill=col)
            d.polygon([(55,510),(485,510),(450,548),(90,548)],fill=(176,188,190),outline=INK)
            rounded(d,(340,575,485,690),(255,255,255),ORANGE,16,3)
            text(d,"30 MIN",(358,592),20,ORANGE)
            text(d,"FOCUS",(363,628),16,INK)
            person(d,105,600,t,.78,index,BLUE)
            tag(d,"STUDY FIRST",315,720,t,ORANGE)
        elif specific_visual == "skill":
            # Three practical starter skills shown as a visual service portfolio.
            rounded(d,(48,245,492,635),(255,255,255),INK,24,4)
            text(d,"YOUR FIRST OFFER",(82,270),23,INK)
            cards=[(75,"EDIT",BLUE),(218,"DESIGN",ORANGE),(361,"TUTOR",GREEN)]
            for x,label,col in cards:
                rounded(d,(x,335,x+112,520),(247,248,243),col,16,3)
                if label=="EDIT":
                    d.rounded_rectangle((x+18,365,x+94,420),radius=7,fill=(28,43,58))
                    for k in range(4):
                        d.rectangle((x+19+k*19,435,x+33+k*19,451),fill=[BLUE,ORANGE,GREEN,RED][k])
                    d.line((x+20,465,x+90,465),fill=col,width=4)
                elif label=="DESIGN":
                    d.rectangle((x+20,365,x+92,470),fill=(234,241,234),outline=INK,width=2)
                    d.rectangle((x+29,377,x+83,393),fill=col)
                    d.ellipse((x+42,407,x+70,435),fill=ORANGE)
                    d.line((x+30,450,x+82,450),fill=INK,width=3)
                else:
                    d.rectangle((x+20,366,x+92,468),fill=(255,255,255),outline=INK,width=2)
                    for k in range(3):
                        d.line((x+31,390+k*23,x+80,390+k*23),fill=col,width=4)
                    d.ellipse((x+53,451,x+67,465),fill=ORANGE)
                text(d,label,(x+15,485),15,col)
            person(d,270,650,t,.76,index,BLUE)
            tag(d,"SELL A SKILL",170,735,t,GREEN)
        elif specific_visual == "client":
            # Customer journey: prospect, tailored message, reply and next step.
            rounded(d,(38,245,238,620),(255,255,255),INK,20,4)
            d.rounded_rectangle((58,268,218,588),radius=15,fill=(238,244,240),outline=(180,194,184),width=2)
            text(d,"LOCAL SHOP",(77,290),16,INK)
            d.ellipse((111,333,165,387),fill=(235,201,158),outline=INK,width=2)
            rounded(d,(76,405,200,474),(255,255,255),BLUE,10,2)
            text(d,"NEEDS HELP",(87,427),13,BLUE)
            rounded(d,(270,265,500,425),(255,255,255),GREEN,18,3)
            text(d,"YOUR MESSAGE",(290,285),16,GREEN)
            for k in range(3):
                d.line((292,333+k*23,465-(k%2)*30,333+k*23),fill=(165,179,170),width=4)
            rounded(d,(270,455,500,555),(230,245,235),GREEN,18,3)
            text(d,"LET'S TALK",(298,490),23,GREEN)
            d.line((238,470,260,470),fill=ORANGE,width=7)
            d.polygon([(260,470),(247,459),(247,481)],fill=ORANGE)
            person(d,130,650,t,.72,index,BLUE)
            tag(d,"ONE REAL CUSTOMER",255,650,t,GREEN)
        elif specific_visual == "money":
            visual_index = 1 if kind == "HOOK" else (11 if kind == "CALL TO ACTION" else money_visual_index(phrase, index))
            draw_money_scene(d,t,visual_index,phrase)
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
                tag(d,"AISLE",365,180,t)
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
                tag(d,"RECEIPT",300,485,t,RED)
            elif shot_type==2:
                # Split-screen purchasing power: same budget, fewer goods after the rise.
                for bx,label,count,col in [(22,"BEFORE",5,GREEN),(282,"AFTER",3,RED)]:
                    rounded(d,(bx,250,bx+235,625),"white",INK,16,3)
                    text(d,label,(bx+55,275),25,col)
                    for k in range(count):
                        xx=bx+22+(k%3)*64; yy=355+(k//3)*88
                        rounded(d,(xx,yy,xx+50,yy+68),[MINT,ORANGE,BLUE,RED][k%4],INK,7,2)
                    tag(d,"$100",bx+65,555,t,col)
                person(d,105,620,t,.84,index,BLUE)
                person(d,440,620,t,.84,index+1,GREEN)
            elif shot_type==3:
                # Household budget with an animated spending meter.
                rounded(d,(32,285,508,620),(220,194,158),INK,20,4)
                rounded(d,(70,360,470,570),"white",INK,12,3)
                text(d,"MONTHLY BUDGET",(105,310),24)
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
                text(d,"PRICES",(145,300),35,RED)
                text(d,"+4 %",(145,365),72,RED)
                d.arc((115,190,455,570),190,350,fill=ORANGE,width=8)
                coin(d,275,565,38,t)
                tag(d,"PRICE RISE",200,580,t,RED)
            elif shot_type==5:
                # A home scene: bills and groceries compete for a limited envelope.
                rounded(d,(35,290,250,575),(255,255,255),INK,18,3)
                rounded(d,(285,290,505,575),(255,255,255),INK,18,3)
                text(d,"BILLS",(62,325),23,RED)
                text(d,"GROCERIES",(315,325),23,GREEN)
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
                person(d,105,585,t,.84,index,GREEN); tag(d,"DELIVERY",320,280,t,BLUE)
            elif shot_type==7:
                # Price comparison: two competing labels slide in from opposite sides.
                for bx,price,col in [(35,"$2.40",GREEN),(285,"$3.10",RED)]:
                    rounded(d,(bx,315,bx+220,535),"white",INK,18,4)
                    text(d,"SAME PRODUCT",(bx+20,350),18,INK)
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
                tag(d,"TOTAL COST",185,660,t,RED)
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
                text(d,"$100",(210,430),30,INK); tag(d,"BREAKDOWN",165,650,t,GREEN)
            else:
                # An animated supermarket queue with people, baskets and a moving belt.
                for k in range(3):
                    person(d,100+k*165,500,t,.78,index+k,[BLUE,GREEN,RED][k])
                d.rectangle((25,620,515,665),fill=(90,100,105),outline=INK,width=3)
                for k in range(5):
                    xx=(k*105+int(t*100))%510
                    rounded(d,(xx,570,xx+48,620),[ORANGE,MINT,BLUE][k%3],INK,7,2)
                tag(d,"AT CHECKOUT",185,300,t,ORANGE)
            if shot_type not in (2,4,10): coin(d,465,205,22,t)
        elif category in ("growth","bank"):
            if shot%3==0:
                chart(d,245,275,260,300,t,False); person(d,100,570,t,.98,index,GREEN)
                for k in range(4): coin(d,280+k*58,220-int((t*70+k*42)%90),18,t)
                tag(d,"SAVINGS",45,245,t)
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
                text(d,"RATE",(385,405),22); text(d,"%",(390,470),70,GREEN)
                person(d,420,600,t,.82,index,BLUE)
        elif category=="business":
            if shot%3==0:
                # A local storefront: the hero spots an opportunity and approaches it.
                d.rectangle((35,255,505,610),fill=(244,232,210),outline=INK,width=4)
                d.rectangle((55,285,485,365),fill=(126,43,53),outline=INK,width=3)
                text(d,"SMALL BUSINESS",(145,302),27,(255,255,255))
                d.rectangle((75,385,465,595),fill=(220,235,229),outline=INK,width=3)
                d.rectangle((105,410,245,565),fill=(173,205,204),outline=INK,width=3)
                d.rectangle((280,410,435,565),fill=(248,247,241),outline=INK,width=3)
                for k in range(3):
                    d.rectangle((300,430+k*39,410,438+k*39),fill=(180,193,181))
                person(d,115,625,t,.88,index,BLUE)
                tag(d,"LOCAL OPPORTUNITY",245,665,t,GREEN)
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
                tag(d,"BUSINESS WEBSITE",180,675,t,BLUE)
            else:
                # A client presentation: two people, a proposal and a clear agreement.
                rounded(d,(95,285,445,505),(255,255,255),INK,18,3)
                text(d,"PROPOSAL",(135,310),24,GREEN)
                for k in range(3):
                    d.line((140,365+k*35,395-(k%2)*65,365+k*35),fill=(170,181,173),width=4)
                rounded(d,(190,520,350,600),(246,231,201),ORANGE,12,3)
                text(d,"QUOTE",(220,543),21,INK)
                person(d,100,650,t,.76,index,BLUE)
                person(d,440,650,t,.76,index+1,GREEN)
                tag(d,"DEAL",195,710,t,GREEN)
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
                text(d,"PAYSLIP",(255,335),23)
                for k in range(5): d.line((260,395+k*30,470-(k%2)*55,395+k*30),fill=GREEN,width=4)
                coin(d,430,245,32,t); person(d,110,590,t,.98,index,BLUE)
            else:
                person(d,150,560,t,1.05,index,BLUE); person(d,385,575,t,.98,index+1,GREEN)
                rounded(d,(235,300,500,455),(255,255,255),INK,14,3)
                text(d,"GOAL",(275,335),24); tag(d,"TEAM",315,465,t)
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
                tag(d,"PUBLIC SERVICE",255,250,t)
        elif category=="risk":
            variant=shot%6
            if variant==0:
                chart(d,265,350,240,240,t,True)
                d.polygon([(125,280),(225,475),(25,475)],fill=ORANGE,outline=INK)
                text(d,"!",(91,330),100,INK)
                person(d,115,590,t,.98,index,BLUE); tag(d,"ALERT",315,265,t,RED)
            elif variant==1:
                # A safety gauge swings from green to red.
                d.arc((90,260,450,620),180,360,fill=GREEN,width=34)
                d.arc((90,260,450,620),275,360,fill=RED,width=34)
                angle=math.radians(220+105*abs(math.sin(t*1.3)))
                ex=270+145*math.cos(angle); ey=440+145*math.sin(angle)
                d.line((270,440,ex,ey),fill=INK,width=13); d.ellipse((250,420,290,460),fill=ORANGE,outline=INK,width=3)
                text(d,"RISK",(175,500),29,RED); tag(d,"STAY ALERT",170,650,t,ORANGE)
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
                text(d,"!",(252,252),65,INK); tag(d,"IMBALANCE",135,650,t,RED)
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
                text(d,"BEFORE",(75,330),24,BLUE); text(d,"AFTER",(340,330),24,GREEN)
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
                person(d,115,590,t,.92,index,BLUE); tag(d,"KEY IDEA",315,560,t,GREEN)
            elif variant==2:
                # A process conveyor links three steps.
                d.line((80,470,455,470),fill=INK,width=12)
                for k,(label,col) in enumerate([("1",BLUE),("2",ORANGE),("3",GREEN)]):
                    xx=95+k*170+int(9*math.sin(t*3+k))
                    d.ellipse((xx-48,420,xx+48,520),fill=col,outline=INK,width=4)
                    text(d,label,(xx-14,438),48,(255,255,255))
                tag(d,"STEPS",195,600,t,BLUE)
            elif variant==3:
                # Two forces pull a central balance point.
                d.line((270,310,270,610),fill=INK,width=10)
                d.line((100,390,440,390),fill=INK,width=9)
                for xx,col in [(140,BLUE),(400,ORANGE)]:
                    d.line((xx,390,xx-35,535,xx+35,535,xx,390),fill=col,width=6)
                    coin(d,xx,330,27,t)
                d.polygon([(210,610),(330,610),(270,520)],fill=GREEN,outline=INK)
                tag(d,"BALANCE",180,670,t,GREEN)
            elif variant==4:
                # An animated magnifying glass brings a key figure into focus.
                d.ellipse((155,260,385,490),outline=BLUE,width=18)
                d.line((350,460,465,585),fill=INK,width=25)
                text(d,"?",(215,300),130,ORANGE)
                tag(d,"WHAT TO KNOW",145,660,t,BLUE)
            else:
                # A bridge connects two sides of an idea.
                d.rectangle((35,500,190,560),fill=BLUE,outline=INK,width=3)
                d.rectangle((350,500,505,560),fill=GREEN,outline=INK,width=3)
                d.polygon([(150,500),(390,500),(350,450),(190,450)],fill=ORANGE,outline=INK)
                for k in range(4):
                    xx=180+k*58
                    d.line((xx,450,xx,510),fill=INK,width=3)
                person(d,270,610,t,.92,index,GREEN); tag(d,"THE CONNECTION",150,690,t,ORANGE)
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
        role_colors={"HOOK":ORANGE,"CONTEXT":BLUE,"CONCEPT":GREEN,"EXAMPLE":ORANGE,
                     "MECHANISM":BLUE,"EXPLANATION":GREEN,"CONSEQUENCE":RED,"REMEMBER THIS":GREEN,
                     "CALL TO ACTION":ORANGE}
        role_color=role_colors.get(kind,GREEN)
        text(d,"WEALTH FACTORY",(26,22),13,(90,94,88))
        d.rectangle((26,52,514,59),fill=(220,222,213))
        d.rectangle((26,52,26+int(488*index/max(total,1)),59),fill=role_color)
        # Five chapter ticks make the progression visible without a cluttered timeline.
        for mark in (0.18,0.38,0.70,0.88):
            mx=26+int(488*mark)
            d.line((mx,48,mx,64),fill=(120,125,115),width=2)
        # Wrap spoken-beat headings into two safe lines instead of clipping them.
        header_words=scene_label.split()
        header_lines=[]; current=""
        for word in header_words:
            candidate=(current+" "+word).strip()
            if len(candidate)>23 and current:
                header_lines.append(current); current=word
            else:
                current=candidate
        if current: header_lines.append(current)
        for line_no,line in enumerate(header_lines[:2]):
            text(d,line,(27,91+line_no*25),18,INK)
        f=font(15,True); role_width=d.textbbox((0,0),kind,font=f)[2]+24
        rounded(d,(27,145,27+role_width,177),role_color,role_color,10,1)
        text(d,kind,(39,152),15,(255,255,255))
        # The narration is shown only in synchronized subtitles; no duplicated sentence banner.
        # Tiny animated accents on the floor underline character movement.
        # The virtual camera is applied by FFmpeg after frame input.
        # This avoids resizing and cropping a full 1080x1920 PIL image on every frame.
        # Preserve the native 1080x1920 supersampled render.
        # The previous 270x480 downsample + 64-colour quantization + nearest-neighbour
        # upscale destroyed line detail, facial features, typography and gradients.
        # Keep the full-resolution RGB frame all the way into FFmpeg.
        if im.size != (SW*DRAW_SCALE, SH*DRAW_SCALE):
            raise RuntimeError(f"Unexpected scene frame size: {im.size}")
        proc.stdin.write(im.tobytes())
    if own_writer:
        proc.stdin.close(); code=proc.wait()
        if code: raise RuntimeError(f"FFmpeg motion scene failed with exit code {code}.")
    return frames
