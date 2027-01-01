"""Dynamic 2D explainer scene renderer with animated staging and semantic visual beats."""
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageOps
import math, re, subprocess, wave, array, sys, os
from functools import lru_cache
from pathlib import Path

SW, SH, RATE = 540, 960, 30
DRAW_SCALE = 2
ACTIVE_EMOTION = "warm"
ACTIVE_SPEAKING = True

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
    def paste(self, image, xy): self.image.paste(image, self._xy(xy), image if image.mode == "RGBA" else None)
    def textbbox(self, xy, value, **kw):
        return tuple(round(v/DRAW_SCALE) for v in self.draw.textbbox(self._xy(xy), value, **kw))
INK=(255,255,255); BG=(6,20,47); GREEN=(255,151,0); MINT=(36,87,165)
ORANGE=(255,151,0); RED=(211,79,73); BLUE=(24,63,130); SKIN=(238,184,148)
def font_path(bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    candidates = []
    configured = os.environ.get("WEALTH_FACTORY_FONT_DIR")
    if configured:
        candidates.append(Path(configured) / name)
    root = Path(__file__).resolve().parent
    candidates.extend([
        root / "assets" / "fonts" / name,
        root / "fonts" / name,
        Path("/usr/share/fonts/truetype/dejavu") / name,
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / ("arialbd.ttf" if bold else "arial.ttf"),
        Path("/System/Library/Fonts/Supplemental") / ("Arial Bold.ttf" if bold else "Arial.ttf"),
    ])
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError("No compatible regular/bold font found. Install DejaVu Sans or Arial, or set WEALTH_FACTORY_FONT_DIR.")


@lru_cache(maxsize=64)
def font(n,b=False):
    return ImageFont.truetype(str(font_path(b)),n*DRAW_SCALE)

def d_text_width(value, size=24, bold=True):
    """Measure text in logical scene pixels, independent of the 2x render scale."""
    return font(size, bold).getlength(str(value or "")) / DRAW_SCALE


def wrap_display_text(value, max_width, font_size=24, max_lines=2, bold=True):
    """Wrap display copy by measured glyph width and ellipsize without clipping words."""
    text_value = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text_value:
        return []
    if max_width <= 0 or max_lines <= 0:
        raise ValueError("max_width and max_lines must be positive")
    words = text_value.split()
    lines = []
    current = ""
    for word in words:
        candidate = (current + " " + word).strip()
        if d_text_width(candidate, font_size, bold) <= max_width:
            current = candidate
        elif current:
            lines.append(current)
            current = word
        else:
            # An individual token wider than the line is retained and clipped
            # only by the explicit line-limit fallback below, never mid-token.
            lines.append(word)
            current = ""
        if len(lines) == max_lines:
            break
    if current and len(lines) < max_lines:
        lines.append(current)
    consumed = " ".join(lines).split()
    if len(consumed) < len(words):
        last = lines[-1] if lines else ""
        ellipsis = "…"
        while last and d_text_width(last + ellipsis, font_size, bold) > max_width:
            last = " ".join(last.split()[:-1])
        lines[-1] = (last + ellipsis) if last else ellipsis
    return lines
def text(d,s,xy,n=24,color=INK,b=True):
    d.text(xy,s,font=font(n,b),fill=color)
def rounded(d,xy,fill,outline=INK,r=16,w=3):
    d.rounded_rectangle(xy,radius=r,fill=fill,outline=outline,width=w)
def composite_mascot(d,sprite,x,y,t,scale=1,pose=0):
    """Place a transparent HD mascot sprite into the logical 540x960 scene."""
    if sprite.mode != "RGBA":
        sprite=sprite.convert("RGBA")
    if sprite.getchannel("A").getbbox() is None:
        raise ValueError("Mascot sprite must contain visible non-transparent pixels.")
    # Keep the entire approved mascot inside a generous title-safe frame.
    # Clamp both size and anchor before compositing; a pose or future staging
    # change must never place the head, feet or hands beyond the canvas.
    safe_margin=28
    max_h=SH-2*safe_margin
    target_h=min(max_h,max(280,int(340*max(0.9,scale))))
    target_w=max(1,int(sprite.width*target_h/sprite.height))
    if target_w>SW-2*safe_margin:
        target_w=SW-2*safe_margin
        target_h=max(1,int(sprite.height*target_w/sprite.width))
    sprite=sprite.resize((target_w*DRAW_SCALE,target_h*DRAW_SCALE),Image.Resampling.LANCZOS)
    bob=int(2*math.sin(t*3.2+pose))
    cx=max(target_w//2+safe_margin,min(SW-target_w//2-safe_margin,int(x)))
    bottom=max(target_h+safe_margin,min(SH-safe_margin,int(y)+bob))
    d.paste(sprite,(cx-target_w//2,bottom-target_h))


def person(d,x,y,t,scale=1,pose=0,color=BLUE,emotion=None):
    """Composite one of the approved transparent HD Student Hustler poses."""
    root=Path(__file__).resolve().parent
    poses=(
        root/"assets"/"student-hustler-standing-hd.webp",
        root/"assets"/"student-hustler-pointing-hd.webp",
        root/"assets"/"student-hustler-presenting-hd.webp",
    )
    missing=[str(path.relative_to(root)) for path in poses if not path.is_file()]
    if missing:
        raise RuntimeError("Official Wealth Factory mascot HD assets missing: "+", ".join(missing))
    source=poses[int(pose)%len(poses)]
    with Image.open(source) as opened:
        sprite=opened.convert("RGBA")
    if sprite.getchannel("A").getbbox() is None:
        raise RuntimeError("Official Wealth Factory mascot pose is fully transparent: "+source.name)
    composite_mascot(d,sprite,x,y,t,scale,pose)

def coin(d,x,y,r,t):
    y+=math.sin(t*5+x)*9
    d.ellipse((x-r,y-r,x+r,y+r),fill=ORANGE,outline=INK,width=3)
    text(d,"€",(x-r*.37,y-r*.73),max(13,int(r*1.1)),INK)
def chart(d,x,y,w,h,t,down=False):
    rounded(d,(x,y,x+w,y+h),(28,48,62),INK,14,3)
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
    rounded(d,(xx,y,xx+w,y+42),(28,48,62),color,12,3); text(d,s,(xx+13,y+8),19,color)
def semantic(phrase, context=""):
    """Classify a spoken beat while using the full video topic to resolve ambiguous words."""
    s=phrase.lower()
    c=context.lower()

    def classify(value):
        # Specific personal-finance concepts must be resolved before generic money terms.
        if any(k in value for k in ("épargne de précaution","epargne de precaution","filet de sécurité","filet de securite","réserve de sécurité","reserve de securite","dépense imprévue","depense imprevue","dépenses imprévues","depenses imprevues","virement automatique","capacité d'épargne","capacite d'epargne")): return "safety_fund"
        if any(k in value for k in ("budget","dépenses essentielles","depenses essentielles","charges fixes","reste à vivre","reste a vivre","revenus et dépenses","revenus et depenses")): return "budget"
        if any(k in value for k in ("abonnement","abonnements","prélèvement","prelevement","paiement récurrent","paiements récurrents","mensuel","mensualité","mensualite","par mois","€/mois","résiliation","resiliation","offre gratuite","essai gratuit")): return "subscription"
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
    # A clear episode-level topic must govern every spoken beat. Without this,
    # beats such as "le total surprend" or "regarde tes relevés" fall back to
    # shopping/bank and reuse unrelated basket or growth visuals.
    if contextual in ("safety_fund", "subscription", "budget"):
        return contextual
    # Generic verbs ("faire travailler son argent") and isolated mentions of interest
    # must not override a clear topic such as compound interest or investing.
    if contextual in ("growth","business","shopping","risk","public") and category in ("general","work","bank"):
        return contextual
    return category

CHARACTER_PORTRAITS = {
    "naya": ("assets/characters/naya/portrait.jpg", "NAYA"),
    "max": ("assets/characters/max/portrait.jpg", "MAX"),
    "monsieur_frais": ("assets/characters/monsieur-frais/portrait.jpg", "MONSIEUR FRAIS"),
    "elias": ("assets/characters/elias/portrait.jpg", "ELIAS"),
}

def draw_supporting_character(d, character_id):
    """Show one silent secondary character portrait; never assign or synthesize speech."""
    if character_id not in CHARACTER_PORTRAITS:
        raise ValueError(f"Unknown supporting character_id: {character_id!r}")
    root = Path(__file__).resolve().parent
    relative, label = CHARACTER_PORTRAITS[character_id]
    path = (root / relative).resolve()
    path.relative_to(root)
    if not path.is_file():
        raise RuntimeError(f"Supporting character portrait is missing: {relative}")
    with Image.open(path) as source:
        source.load()
        if source.format != "JPEG" or source.width < 512 or source.height < 512:
            raise RuntimeError(f"Invalid supporting character portrait: {relative}")
        portrait = ImageOps.fit(source.convert("RGB"), (156 * DRAW_SCALE, 208 * DRAW_SCALE),
                                method=Image.Resampling.LANCZOS, centering=(0.5, 0.42))
    # Silent guest portrait only: no voice is synthesized or routed here.
    d.rounded_rectangle((354, 610, 526, 844), radius=16, fill=(6, 20, 47),
                        outline=ORANGE, width=3)
    d.paste(portrait, (362, 616))
    text(d, label, (366, 825), 10, ORANGE, True)


def draw_reference_layout(d, phrase, index, total, kind, category, t, title, context, character_id=None):
    """Anime-inspired editorial staging based on the user's vertical reference."""
    ink=(255,255,255); cream=(6,20,47); burgundy=(255,151,0)
    green=(255,151,0); mustard=(36,87,165); muted=(12,31,58)
    d.rectangle((0,0,SW,SH),fill=cream)
    for yy in range(18,SH,34):
        for xx in range(14,SW,34):
            d.ellipse((xx,yy,xx+2,yy+2),fill=(18,45,82))
    rounded(d,(25,24,208,64),(28,48,62),green,15,2)
    text(d,("THE BIG PICTURE" if "guerre" in context.lower() or "histoire" in context.lower() else "KEY TAKEAWAY"),(39,35),15,green)
    words=phrase.split()
    headline=" ".join(words[:6]).upper()
    if len(headline)>28: headline=" ".join(words[:4]).upper()
    text(d,headline[:34],(26,91),25,ink)
    d.rectangle((27,132,165,139),fill=burgundy)
    text(d,f"{index:02d} / {total:02d}",(450,35),13,(105,98,87))
    rounded(d,(24,174,516,598),(22,35,49),muted,25,3)
    d.ellipse((355,205,474,324),fill=(255,151,0))
    d.rectangle((42,500,498,570),fill=(28,42,56))
    for k in range(5):
        d.line((55+k*95,195,55+k*95,560),fill=(38,54,70),width=1)
    if any(w in context.lower() for w in ("histoire","guerre","1939","shoah")):
        rounded(d,(58,238,330,475),(28,42,56),(151,127,99),12,2)
        d.polygon([(105,284),(146,263),(177,287),(214,273),(257,311),(239,355),(202,368),(185,414),(143,393),(118,350)],fill=(58,78,96),outline=(125,111,91))
        for k in range(4): d.line((95,420+k*8,292,420+k*8),fill=(58,78,96),width=2)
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
                rounded(d,(x,y,x+30,y+48),[MINT,ORANGE,(255,255,255),BLUE][(k+row)%4],ink,5,1)
        text(d,"PRICE",(128,470),16,burgundy)
    elif category in ("bank","growth"):
        chart(d,70,260,260,185,t,down=category=="risk")
        text(d,"GROWTH",(112,465),15,green)
        coin(d,275,260,27,t)
    elif category=="work":
        rounded(d,(75,270,312,435),(28,48,62),green,14,2)
        d.rectangle((105,310,280,327),fill=green)
        d.rectangle((105,350,245,363),fill=(58,78,96))
        d.rectangle((105,385,265,398),fill=(58,78,96))
        text(d,"ACTIVITY",(116,455),15,green)
    else:
        rounded(d,(82,260,310,440),(28,42,56),mustard,18,3)
        d.ellipse((145,292,245,392),fill=(217,174,85),outline=mustard,width=5)
        text(d,"IDEA",(166,325),24,burgundy)
    rounded(d,(25,755,350,905),(22,35,49),muted,20,2)
    text(d,{"ACCROCHE":"HOOK","CONTEXTE":"CONTEXT","CONCEPT":"CONCEPT","EXEMPLE":"EXAMPLE","MÉCANISME":"MECHANISM","EXPLICATION":"EXPLANATION","CONSÉQUENCE":"CONSEQUENCE","À RETENIR":"KEY TAKEAWAY","APPEL À L'ACTION":"CALL TO ACTION"}.get(kind,kind.upper())[:22],(45,778),13,green)
    caption=" ".join(words[6:13]) if len(words)>6 else phrase
    if len(caption)>29: caption=caption[:26].rsplit(" ",1)[0]+"…"
    text(d,caption,(45,814),15,ink,True)
    d.rectangle((45,875,325,882),fill=(232,226,211))
    d.rectangle((45,875,45+int(280*index/max(total,1)),882),fill=burgundy)
    if character_id is None:
        person(d,425,660,t,.78,index,BLUE)
    else:
        if character_id not in CHARACTER_PORTRAITS:
            raise ValueError(f"Unknown supporting character_id: {character_id!r}")
        person(d,210,660,t,.70,index,BLUE)
        draw_supporting_character(d, character_id)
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


def shot_for_scene(index: int) -> int:
    """Choose a stable shot sequence that forces adjacent scenes to change staging."""
    if isinstance(index, bool) or not isinstance(index, int) or index < 1:
        raise ValueError("scene index must be a positive integer")
    return index - 1


def apply_editorial_framing(image: Image.Image, scene_index: int) -> Image.Image:
    """Apply a subtle full-frame camera reframe so adjacent shots change composition."""
    if isinstance(scene_index, bool) or not isinstance(scene_index, int) or scene_index < 1:
        raise ValueError("scene index must be a positive integer")
    width, height = image.size
    # Use only a very small full-frame reframe. The previous 18% crop,
    # followed by a second animated zoom/pan in FFmpeg, could cut off the
    # mascot's head or feet. Scene diversity comes from staging and props,
    # not from aggressive crops of the character.
    zoom = 1.02
    scaled_width = int(round(width * zoom))
    scaled_height = int(round(height * zoom))
    scaled = image.resize((scaled_width, scaled_height), Image.Resampling.LANCZOS)
    extra_x = scaled_width - width
    extra_y = scaled_height - height
    x_mid = extra_x // 2
    y_mid = extra_y // 2
    # Six tiny deterministic offsets keep consecutive frames distinct while
    # retaining almost the entire source canvas and the mascot's safe margins.
    positions = (
        (0, 0), (x_mid, 0), (extra_x, 0),
        (extra_x, extra_y), (x_mid, extra_y), (0, extra_y),
    )
    left, top = positions[(scene_index - 1) % len(positions)]
    return scaled.crop((left, top, left + width, top + height))


def render_motion_scene(output,audio,phrase,index,total,duration,kind,context="",character_id=None):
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
    labels={"safety_fund":"BÂTIR SON FILET DE SÉCURITÉ","budget":"PILOTER SON BUDGET","subscription":"SUIVRE SES ABONNEMENTS","shopping":"LES PRIX EN ACTION","business":"DU CONTACT AU CLIENT","bank":"COMPRENDRE LA BANQUE","growth":"LA CROISSANCE EN ACTION","work":"LE MONDE DU TRAVAIL","risk":"SIGNAL DE RISQUE","public":"POLITIQUES PUBLIQUES","general":"EN CLAIR"}
    # Every beat gets a distinct shot language, not just a different title on the same backdrop.
    shot=shot_for_scene(index)%12
    frames=max(1,int(math.ceil(duration*RATE)))
    speech_flags=_speech_activity(audio,frames)
    # Never leave FFmpeg stderr unread while streaming raw frames into stdin:
    # a full PIPE can deadlock both processes on long scenes.
    proc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{SW*DRAW_SCALE}x{SH*DRAW_SCALE}","-r",str(RATE),"-i","-","-i",str(audio),
      "-vf",f"zoompan=z='1.0+0.004*on/{frames}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s={SW*DRAW_SCALE}x{SH*DRAW_SCALE}:fps={RATE},format=yuv420p","-map","0:v","-map","1:a","-frames:v",str(frames),
      "-c:v","libx264","-preset","fast","-profile:v","high","-level:v","4.1","-crf","17","-maxrate","12M","-bufsize","24M","-c:a","aac","-b:a","160k","-shortest",str(out)],
      stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for n in range(frames):
        ACTIVE_SPEAKING=speech_flags[n] if n<len(speech_flags) else False
        t=n/RATE; p=min(1,t/1.1); pulse=1+.06*math.sin(t*7)
        im=Image.new("RGB",(SW*DRAW_SCALE,SH*DRAW_SCALE),BG); d=HiResDraw(im)
        draw_reference_layout(d,phrase,index,total,kind,category,t,labels.get(category, 'EN CLAIR'),context,character_id)
        # Continue into the full animated scene compositor; the old early exit
        # skipped every purpose-built background, prop animation and character beat.
        # Six distinct environments replace the repeated city skyline.
        shift=int(38*math.sin(t*3.1))
        # Wealth Factory brand system: deep navy / anthracite foundations with a visible orange signature.
        # Rotate restrained dark environments; keep the orange rails present in every sampled frame.
        # Six genuinely distinct, phone-readable environments. The orange rails
        # retain the Wealth Factory signature while lighter walls lift the exposure.
        scenes=[
            ((6,20,47),(12,31,58),(255,151,0)),          # studio / Wealth Factory navy
            ((8,28,58),(14,39,76),(255,151,0)),          # home / deep cobalt
            ((9,35,72),(18,48,88),(255,151,0)),          # shop / cobalt navy
            ((12,25,48),(18,35,62),(255,151,0)),         # office / anthracite navy
            ((8,32,68),(15,42,82),(255,151,0)),          # analysis / midnight cobalt
            ((10,24,52),(16,33,66),(255,151,0))          # civic / dark navy
        ]
        wall,floor,accent_bg=scenes[shot%6]
        d.rectangle((0,0,SW,SH),fill=wall)
        # Persistent brand rails make the orange identity legible without overwhelming the scene.
        d.rectangle((0,0,SW,18),fill=ORANGE)
        d.rectangle((0,18,12,SH),fill=ORANGE)
        # Subtle navy-on-navy geometric wallpaper preserves depth while keeping the frame calm.
        pattern=(48,78,108)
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
            d.rectangle((0,185,SW,610),fill=(22,35,49),outline=(58,78,96),width=3)
            for x in (35+shift,205+shift,375+shift):
                d.rectangle((x,215,x+125,590),fill=(28,48,62),outline=(58,78,96),width=3)
                for yy in (255,355,455):
                    d.line((x+12,yy,x+112,yy),fill=(205,217,204),width=2)
        elif shot%6==1:
            for x in range(25+shift,SW,105):
                d.rounded_rectangle((x,100,x+78,570),radius=12,fill=(27,42,58),outline=(58,78,96),width=3)
                d.line((x+39,110,x+39,560),fill=(58,78,96),width=2)
        elif shot%6==2:
            d.rectangle((0,520,SW,610),fill=(20,34,51))
            d.rectangle((28,155,512,520),fill=(28,43,59),outline=(58,78,96),width=3)
            d.ellipse((390,185,475,270),fill=(217,174,85))
        elif shot%6==3:
            for rr in (95,165,235):
                d.arc((270-rr,260-rr,270+rr,260+rr),190,350,fill=accent_bg,width=5)
        elif shot%6==4:
            for x in (55+shift,190+shift,325+shift,460+shift):
                d.rectangle((x,155,x+55,590),fill=(28,43,59),outline=(58,78,96),width=2)
                d.rectangle((x+12,185,x+43,275),fill=(48,78,108))
        else:
            d.rectangle((0,150,SW,590),fill=(22,38,53))
            for x in (65,205,345):
                d.rounded_rectangle((x,205,x+95,560),radius=18,fill=(28,48,62),outline=(58,78,96),width=3)
        d.rectangle((0,690,SW,SH),fill=floor)
        d.rectangle((0,760,SW,SH),fill=wall)
        # Story beats get their own visual grammar: opening, explanation, consequence and close.
        if kind=="ACCROCHE":
            hook_variant=(index-1)%3
            if hook_variant==0:
                d.ellipse((145,225,395,475),fill=(24,34,48),outline=ORANGE,width=8)
                text(d,"?",(215,230),190,ORANGE)
                person(d,270,565,t,1.35,index,BLUE)
                tag(d,"LA QUESTION CLÉ",145,720,t,ORANGE)
            elif hook_variant==1:
                person(d,145,610,t,1.05,index,BLUE)
                for k,(label,col) in enumerate((("ARGENT",GREEN),("TEMPS",ORANGE),("ÉNERGIE",BLUE))):
                    yy=275+k*125
                    rounded(d,(265,yy,500,yy+88),(24,34,48),col,16,3)
                    text(d,label,(292,yy+25),22,INK)
                d.line((220,330,265,330),fill=ORANGE,width=8)
                d.line((220,455,265,455),fill=GREEN,width=8)
                d.line((220,580,265,580),fill=BLUE,width=8)
                tag(d,"TROIS LEVIERS",285,690,t,ORANGE)
            else:
                rounded(d,(55,245,485,610),(24,34,48),ORANGE,18,4)
                text(d,"2027",(150,275),92,INK)
                for k,label in enumerate(("UNE PRIORITÉ","UN PLAN","UN RYTHME")):
                    yy=405+k*58
                    d.ellipse((95,yy,130,yy+35),fill=(GREEN,ORANGE,BLUE)[k],outline=INK,width=2)
                    text(d,label,(155,yy+5),21,INK)
                person(d,405,650,t,.82,index,GREEN)
                tag(d,"REPRENDRE LE CONTRÔLE",85,700,t,ORANGE)
        elif kind=="APPEL À L'ACTION":
            # A clean end card with a strong focal point and a clear brand signature.
            for rr in (190,150,110):
                d.ellipse((270-rr,430-rr,270+rr,430+rr),outline=(GREEN if rr!=150 else ORANGE),width=5)
            person(d,270,510,t,1.35,index,GREEN)
            rounded(d,(55,710,485,835),(28,48,62),GREEN,24,4)
            text(d,"WEALTH FACTORY",(91,742),31,GREEN)
            text(d,"COMPRENDRE • DÉCODER • AGIR",(75,790),16,INK)
        elif category=="safety_fund":
            # A visual sequence dedicated to emergency savings, not generic investing charts.
            # Ten distinct editorial beats reduce visual looping in longer explainers.
            variant=(index-1)%10
            if variant==0:
                rounded(d,(55,255,485,610),(28,48,62),INK,22,4)
                text(d,"IMPRÉVU",(145,285),30,RED)
                rounded(d,(100,365,440,510),(48,78,108),RED,14,3)
                text(d,"FACTURE",(145,390),24,INK)
                text(d,"À PAYER",(150,445),36,RED)
                tag(d,"SANS RÉSERVE : FRAGILE",85,680,t,RED)
            elif variant==1:
                rounded(d,(42,255,498,615),(28,48,62),INK,20,3)
                text(d,"TON BUDGET",(150,280),28,INK)
                for k,(lab,wid) in enumerate((("LOGEMENT",300),("ALIMENTATION",220),("TRANSPORT",145))):
                    yy=365+k*75
                    text(d,lab,(72,yy),16,INK)
                    rounded(d,(245,yy,245+wid//2,yy+28),(226,233,238),BLUE,8,2)
                tag(d,"IDENTIFIER L'ESSENTIEL",90,680,t,ORANGE)
            elif variant==2:
                rounded(d,(65,255,475,615),(28,48,62),INK,20,3)
                text(d,"OBJECTIF RÉALISTE",(100,285),24,INK)
                d.rounded_rectangle((105,410,435,470),radius=24,fill=(55,72,88),outline=BLUE,width=3)
                d.rounded_rectangle((105,410,105+int(330*(.2+.65*p)),470),radius=24,fill=GREEN)
                text(d,"UN PALIER À LA FOIS",(105,515),21,GREEN)
            elif variant==3:
                rounded(d,(55,250,485,620),(28,48,62),INK,20,3)
                text(d,"VIREMENT AUTOMATIQUE",(78,280),23,INK)
                for k in range(4):
                    yy=365+k*55
                    d.ellipse((92,yy,128,yy+36),fill=GREEN if k<int(4*p) else (55,72,88))
                    text(d,"✓" if k<int(4*p) else "•",(101,yy+3),20,(28,48,62) if k<int(4*p) else BLUE)
                    text(d,("APRÈS LE SALAIRE","CHAQUE MOIS","SOMME SOUTENABLE","SUIVI DU BUDGET")[k],(150,yy+5),17,INK)
            elif variant==4:
                rounded(d,(90,265,450,600),(28,48,62),GREEN,28,4)
                d.rounded_rectangle((185,360,355,505),radius=22,fill=(24,34,48),outline=GREEN,width=5)
                d.arc((220,310,320,425),180,360,fill=GREEN,width=12)
                text(d,"DISPONIBLE",(145,535),23,GREEN)
                tag(d,"SÛRE ET ACCESSIBLE",120,680,t,GREEN)
            elif variant==5:
                for k in range(5):
                    x=55+k*91
                    h=70+int(190*(k+1)/5*p)
                    d.rounded_rectangle((x,600-h,x+58,600),radius=8,fill=GREEN if k<4 else ORANGE,outline=INK,width=2)
                text(d,"PROGRESSER SANS SE METTRE EN DANGER",(48,260),19,INK)
                tag(d,"LA RÉGULARITÉ COMPTE",115,680,t,ORANGE)
            elif variant==6:
                rounded(d,(70,275,470,610),(28,48,62),INK,22,3)
                text(d,"ENVELOPPE DE SÉCURITÉ",(95,305),22,INK)
                d.rounded_rectangle((145,390,395,555),radius=14,fill=(37,54,69),outline=ORANGE,width=4)
                d.polygon([(145,390),(270,485),(395,390)],fill=(48,78,108),outline=ORANGE)
                text(d,"RÉSERVE",(190,505),22,BLUE)
                tag(d,"SÉPARER DU QUOTIDIEN",100,680,t,ORANGE)
            elif variant==7:
                # Switch from the preceding envelope/card to a character-led,
                # open composition: mascot left, rising milestones right.
                person(d,132,610,t,1.12,index,BLUE)
                d.ellipse((300,245,485,430),fill=(28,48,62),outline=ORANGE,width=6)
                text(d,"PROGRÈS",(320,300),24,INK)
                d.line((265,615,505,615),fill=(58,78,96),width=5)
                heights=(82,142,205,270)
                for k,h in enumerate(heights):
                    x=285+k*53
                    y=610-int(h*(.55+.45*p))
                    d.rounded_rectangle((x,y,x+38,615),radius=8,fill=GREEN if k<int(1+3*p) else (55,72,88),outline=INK,width=2)
                d.line((286,515,465,360),fill=ORANGE,width=7)
                d.polygon([(465,360),(432,368),(455,392)],fill=ORANGE)
                text(d,"CHAQUE MOIS",(300,655),18,INK)
                tag(d,"AVANCER À SON RYTHME",100,710,t,GREEN)
            elif variant==8:
                rounded(d,(55,260,485,615),(28,48,62),INK,20,3)
                text(d,"OBJECTIF DE RÉSERVE",(90,290),23,INK)
                d.arc((135,365,405,635),180,360,fill=(55,72,88),width=24)
                d.arc((135,365,405,635),180,180+int(180*p),fill=GREEN,width=24)
                text(d,f"{int(100*p)} %",(205,455),54,GREEN)
                tag(d,"SUIVRE SANS SE PRESSER",90,680,t,GREEN)
            else:
                rounded(d,(55,260,485,615),(28,48,62),INK,20,3)
                text(d,"AVANT DE TOUCHER À LA RÉSERVE",(80,290),21,INK)
                for k,(lab,col) in enumerate((("URGENCE",RED),("DÉPENSE PRÉVUE",BLUE),("ENVIE",ORANGE))):
                    yy=375+k*66
                    d.ellipse((90,yy,125,yy+35),fill=col,outline=INK,width=2)
                    text(d,lab,(150,yy+5),18,INK)
                tag(d,"GARDER LE BON RÉFLEXE",105,680,t,ORANGE)
        elif category=="budget":
            # Seventeen genuinely different budget visual metaphors: never recycle
            # the same four-row dashboard under new subtitles.
            variant=(index-1)%17
            if variant==0:
                rounded(d,(45,260,495,615),(28,48,62),INK,20,3)
                text(d,"REVENUS / DÉPENSES",(80,285),24,INK)
                for k,(lab,col) in enumerate((("REVENUS",GREEN),("CHARGES FIXES",BLUE),("VARIABLES",ORANGE),("RESTE À VIVRE",RED))):
                    yy=365+k*58
                    text(d,lab,(75,yy),16,INK)
                    d.rounded_rectangle((270,yy,435,yy+25),radius=8,fill=(55,72,88),outline=col,width=2)
                    d.rounded_rectangle((270,yy,270+int((70+((k+variant)%4)*22)*p),yy+25),radius=8,fill=col)
                tag(d,"TABLEAU DE BORD",90,680,t,ORANGE)
            elif variant==1:
                for x,label,col,width in ((35,"ENTRÉES",GREEN,185),(285,"SORTIES",RED,155)):
                    rounded(d,(x,285,x+220,570),(28,48,62),col,18,4)
                    text(d,label,(x+35,320),22,INK)
                    d.rounded_rectangle((x+25,410,x+195,450),radius=12,fill=(55,72,88),outline=col,width=2)
                    d.rounded_rectangle((x+25,410,x+25+int(width*p),450),radius=12,fill=col)
                    text(d,"€",(x+90,490),48,INK)
                d.line((255,425,285,425),fill=ORANGE,width=9)
                tag(d,"ÉQUILIBRER LES FLUX",100,650,t,ORANGE)
            elif variant==2:
                cx,cy=270,440
                for a,b,col in ((0,130,GREEN),(130,235,BLUE),(235,300,ORANGE),(300,360,RED)):
                    d.pieslice((cx-155,cy-155,cx+155,cy+155),a+int(t*8),b+int(t*8),fill=col,outline=INK,width=3)
                d.ellipse((cx-68,cy-68,cx+68,cy+68),fill=(24,34,48),outline=INK,width=3)
                text(d,"100 €",(215,420),30,INK)
                for k,(lab,col) in enumerate((("FIXES",BLUE),("COURSES",GREEN),("LOISIRS",ORANGE),("ÉPARGNE",RED))):
                    yy=620+k*30
                    d.ellipse((70,yy,88,yy+18),fill=col)
                    text(d,lab,(105,yy),15,INK)
                tag(d,"RÉPARTIR CHAQUE EURO",115,760,t,ORANGE)
            elif variant==3:
                rounded(d,(45,255,495,625),(28,48,62),INK,18,3)
                text(d,"CALENDRIER DU MOIS",(90,280),25,INK)
                for k in range(28):
                    x=78+(k%7)*61; y=350+(k//7)*62
                    col=GREEN if k%4==0 else (ORANGE if k%5==0 else (55,72,88))
                    rounded(d,(x,y,x+46,y+42),col,INK,6,1)
                    text(d,str(k+1),(x+13,y+10),15,INK)
                tag(d,"ANTICIPER LES ÉCHÉANCES",80,700,t,BLUE)
            elif variant==4:
                for k,(lab,col) in enumerate((("LOGEMENT",BLUE),("COURSES",GREEN),("PROJETS",ORANGE))):
                    x=38+k*172
                    rounded(d,(x,310,x+150,575),(28,48,62),col,18,3)
                    d.ellipse((x+40,355,x+110,425),fill=col,outline=INK,width=4)
                    text(d,lab,(x+15,470),17,INK)
                    text(d,"€",(x+52,515),35,INK)
                person(d,270,660,t,.72,index,BLUE)
                tag(d,"DONNER UN RÔLE À L'ARGENT",60,730,t,ORANGE)
            elif variant==5:
                d.polygon([(65,300),(475,300),(365,610),(175,610)],fill=(28,48,62),outline=ORANGE)
                for k,(lab,col) in enumerate((("REVENUS",GREEN),("DÉPENSES",RED),("SOLDE",BLUE))):
                    yy=340+k*95
                    rounded(d,(115,yy,425,yy+62),col,INK,12,2)
                    text(d,lab,(155,yy+18),22,INK)
                d.line((270,610,270,665),fill=ORANGE,width=8)
                tag(d,"SUIVRE LE SOLDE",145,700,t,ORANGE)
            elif variant==6:
                rounded(d,(45,275,495,615),(28,48,62),INK,20,3)
                text(d,"POSTES DE DÉPENSES",(85,300),23,INK)
                for k,(lab,col) in enumerate((("LOGEMENT",BLUE),("ALIMENTATION",GREEN),("TRANSPORT",ORANGE),("ABONNEMENTS",RED))):
                    yy=375+k*58
                    text(d,lab,(72,yy),15,INK)
                    d.rounded_rectangle((255,yy,455,yy+25),radius=8,fill=(55,72,88))
                    d.rounded_rectangle((255,yy,255+int((45+k*33)*p),yy+25),radius=8,fill=col)
                tag(d,"REPÉRER LES PRIORITÉS",90,690,t,GREEN)
            elif variant==7:
                person(d,120,620,t,1.02,index,BLUE)
                d.arc((260,275,505,520),180,360,fill=(55,72,88),width=30)
                d.arc((260,275,505,520),180,180+int(180*p),fill=GREEN,width=30)
                text(d,f"{int(100*p)} %",(330,380),58,INK)
                text(d,"OBJECTIF DU MOIS",(280,555),19,INK)
                tag(d,"MESURER SA PROGRESSION",80,700,t,ORANGE)
            elif variant==8:
                d.rectangle((95,250,445,650),fill=(238,235,220),outline=INK,width=5)
                text(d,"REÇU DU MOIS",(165,275),25,(28,48,62))
                for k,(lab,val) in enumerate((("LOYER","650 €"),("COURSES","180 €"),("TRANSPORT","55 €"),("LOISIRS","40 €"))):
                    yy=350+k*58
                    text(d,lab,(125,yy),17,(28,48,62))
                    text(d,val,(320,yy),18,RED if k==3 else (28,48,62))
                    d.line((120,yy+32,420,yy+32),fill=(125,135,140),width=2)
                tag(d,"LIRE SES DÉPENSES",125,700,t,ORANGE)
            elif variant==9:
                for x,label,col in ((35,"BESOINS",GREEN),(285,"ENVIES",ORANGE)):
                    rounded(d,(x,285,x+220,590),(28,48,62),col,18,3)
                    text(d,label,(x+40,315),23,INK)
                    for k in range(3):
                        yy=390+k*55
                        d.ellipse((x+28,yy,x+52,yy+24),fill=col)
                        d.line((x+75,yy+12,x+185,yy+12),fill=INK,width=4)
                person(d,270,650,t,.7,index,BLUE)
                tag(d,"DISTINGUER L'ESSENTIEL",105,730,t,GREEN)
            elif variant==10:
                d.line((65,590,485,590),fill=INK,width=6)
                d.line((65,310,65,590),fill=INK,width=6)
                points=[]
                for k in range(8):
                    x=75+k*56; y=540-int((65+35*math.sin(k*.8+t))*p)
                    points.append((x,y))
                d.line(points,fill=GREEN,width=9,joint="curve")
                for x,y in points: d.ellipse((x-8,y-8,x+8,y+8),fill=ORANGE,outline=INK,width=2)
                text(d,"SUIVI HEBDOMADAIRE",(90,265),23,INK)
                tag(d,"AJUSTER CHAQUE SEMAINE",100,660,t,ORANGE)
            elif variant==11:
                person(d,125,630,t,1.0,index,BLUE)
                rounded(d,(245,280,505,620),(28,48,62),GREEN,18,3)
                text(d,"PLAN DU MOIS",(275,310),22,INK)
                for k,label in enumerate(("PRÉVOIR","SUIVRE","AJUSTER","ÉPARGNER")):
                    yy=375+k*55
                    d.ellipse((270,yy,300,yy+30),fill=(GREEN,BLUE,ORANGE,RED)[k])
                    text(d,label,(320,yy+5),17,INK)
                tag(d,"UN PLAN RÉALISTE",100,710,t,GREEN)
            elif variant==12:
                d.polygon([(270,255),(465,365),(465,555),(270,665),(75,555),(75,365)],fill=(28,48,62),outline=ORANGE)
                text(d,"BUDGET",(170,400),38,INK)
                text(d,"= PLAN",(180,470),31,GREEN)
                person(d,270,680,t,.72,index,BLUE)
                tag(d,"CHOISIR AVANT DE DÉPENSER",70,750,t,ORANGE)
            elif variant==13:
                for k in range(5):
                    x=55+k*95
                    h=95+int(220*(k+1)/5*p)
                    d.rounded_rectangle((x,610-h,x+58,610),radius=8,fill=(BLUE,GREEN,ORANGE,RED,GREEN)[k],outline=INK,width=2)
                d.line((35,610,515,610),fill=INK,width=6)
                text(d,"RÉPARTITION DES SOMMES",(70,280),22,INK)
                tag(d,"VISUALISER LES POSTES",115,680,t,BLUE)
            elif variant==14:
                rounded(d,(55,275,485,620),(28,48,62),INK,20,3)
                text(d,"OBJECTIF D'ÉPARGNE",(90,305),24,INK)
                for k in range(4):
                    x=105+k*85
                    d.ellipse((x,405,x+55,460),fill=(GREEN,BLUE,ORANGE,RED)[k],outline=INK,width=2)
                    text(d,"€",(x+15,413),24,INK)
                d.line((105,520,430,520),fill=GREEN,width=8)
                tag(d,"MÊME PETIT MONTANT",105,680,t,GREEN)
            elif variant==15:
                d.rectangle((55,290,485,600),fill=(28,48,62),outline=INK,width=4)
                for k in range(4):
                    yy=330+k*62
                    d.line((95,yy,445,yy),fill=(58,78,96),width=3)
                    d.ellipse((115,yy-14,143,yy+14),fill=(GREEN,BLUE,ORANGE,RED)[k])
                    text(d,("FIXE","VARIABLE","PROJET","MARGE")[k],(175,yy-10),19,INK)
                tag(d,"GARDER UNE MARGE",130,670,t,ORANGE)
            else:
                person(d,390,620,t,.92,index,BLUE)
                d.polygon([(55,580),(210,320),(365,580)],fill=(28,48,62),outline=GREEN)
                for k in range(3):
                    x=105+k*75
                    d.rectangle((x,500-k*60,x+48,560),fill=(BLUE,ORANGE,GREEN)[k],outline=INK,width=2)
                text(d,"PROGRESSION",(85,270),23,INK)
                tag(d,"CONSTRUIRE DANS LA DURÉE",75,700,t,GREEN)
        elif category=="subscription":
            # Six topic-specific shots: subscription, annualisation, accumulation,
            # bank statement, trial terms and a keep/review decision.
            variant=(index-1)%6
            if variant==0:
                rounded(d,(72,260,468,590),(28,48,62),INK,24,4)
                rounded(d,(100,290,440,360),BG,ORANGE,16,3)
                text(d,"ABONNEMENT",(130,310),22,(28,48,62))
                text(d,"9,99 €",(120,400),76,ORANGE)
                text(d,"PAR MOIS",(150,500),24,INK)
                tag(d,"PAIEMENT RÉCURRENT",115,690,t,ORANGE)
            elif variant==1:
                rounded(d,(38,245,502,620),(28,48,62),INK,20,4)
                text(d,"12 MOIS",(180,270),30,INK)
                for k in range(12):
                    col=k%4; row=k//4; x=70+col*110; y=335+row*78
                    rounded(d,(x,y,x+88,y+58),ORANGE if k<int(12*p) else (225,231,235),INK,8,2)
                    text(d,str(k+1),(x+31,y+12),22,(28,48,62) if k<int(12*p) else INK)
                text(d,"12 × 9,99 € = 119,88 €",(65,600),25,ORANGE)
            elif variant==2:
                for k in range(3):
                    x=35+k*165
                    rounded(d,(x,300,x+145,520),(28,48,62),INK,16,3)
                    text(d,f"OFFRE {k+1}",(x+18,325),17,BLUE)
                    text(d,"9,99 €",(x+9,395),27,ORANGE)
                    text(d,"/ MOIS",(x+18,445),17,INK)
                rounded(d,(80,565,460,660),BG,ORANGE,18,3)
                text(d,"359,64 € / AN",(105,592),31,(28,48,62))
            elif variant==3:
                rounded(d,(55,245,485,650),(28,48,62),INK,14,3)
                text(d,"RELEVÉ BANCAIRE",(95,270),24,INK)
                for k,(label,amount) in enumerate((("STREAMING","− 9,99 €"),("MUSIQUE","− 9,99 €"),("APPLICATION","− 9,99 €"))):
                    yy=350+k*82
                    d.line((85,yy+58,455,yy+58),fill=(205,214,220),width=2)
                    text(d,label,(90,yy),17,INK)
                    text(d,amount,(310,yy),18,RED)
                    d.rounded_rectangle((78,yy-7,460,yy+63),radius=10,outline=ORANGE,width=2)
                tag(d,"REPÉRER LES DOUBLONS",105,700,t,ORANGE)
            elif variant==4:
                rounded(d,(50,255,490,630),(28,48,62),INK,18,3)
                rounded(d,(78,285,462,365),(220,239,229),GREEN,12,2)
                text(d,"ESSAI GRATUIT",(135,310),28,GREEN)
                text(d,"Puis abonnement payant",(100,405),23,INK)
                for k in range(3):
                    d.line((105,480+k*42,435-(k%2)*45,480+k*42),fill=(150,163,170),width=4)
                tag(d,"LIRE LES CONDITIONS",110,665,t,RED)
            else:
                for x,label,col in ((35,"UTILE",GREEN),(280,"À VÉRIFIER",ORANGE)):
                    rounded(d,(x,280,x+225,590),(28,48,62),INK,18,3)
                    text(d,label,(x+30,310),23,col)
                    for k in range(3):
                        yy=390+k*55
                        d.ellipse((x+28,yy,x+52,yy+24),fill=col)
                        d.line((x+72,yy+12,x+190,yy+12),fill=(160,170,175),width=4)
                tag(d,"DÉCIDER AVANT DE RÉSILIER",85,665,t,ORANGE)
        elif category=="shopping":
            shot_type=shot%12
            if shot_type==0:
                # Wide supermarket shelves with a trolley crossing the frame.
                for row in range(3):
                    yy=205+row*125
                    d.rectangle((18,yy,522,yy+86),fill=(24,34,48),outline=INK,width=3)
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
                d.rectangle((345,205,505,475),fill=(24,34,48),outline=INK,width=4)
                for k in range(7): d.line((365,245+k*29,480-(k%2)*36,245+k*29),fill=INK,width=2)
                tag(d,"TICKET DE CAISSE",300,485,t,RED)
            elif shot_type==2:
                # Split-screen purchasing power: same budget, fewer goods after the rise.
                for bx,label,count,col in [(22,"BEFORE",5,GREEN),(282,"AFTER",3,RED)]:
                    rounded(d,(bx,250,bx+235,625),(28,43,59),INK,16,3)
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
                rounded(d,(70,360,470,570),(28,43,59),INK,12,3)
                text(d,"BUDGET DU MOIS",(105,310),24)
                for k in range(5):
                    xx=100+k*76; yy=430+int(9*math.sin(t*6+k))
                    d.ellipse((xx,yy,xx+44,yy+48),fill=[RED,GREEN,ORANGE,BLUE,MINT][k],outline=INK,width=2)
                d.rounded_rectangle((105,520,420,548),radius=12,fill=(225,229,224))
                d.rounded_rectangle((105,520,105+int(315*(.35+.5*abs(math.sin(t*1.6)))),548),radius=12,fill=RED)
                person(d,90,620,t,.76,index,BLUE)
            elif shot_type==4:
                # A giant price tag swings while the displayed amount rises.
                d.polygon([(90,250),(420,250),(485,380),(420,510),(90,510)],fill=(24,34,48),outline=INK)
                d.ellipse((390,285,425,320),fill=wall,outline=INK,width=3)
                text(d,"PRICE",(145,300),35,RED)
                text(d,"+4 %",(145,365),72,RED)
                d.arc((115,190,455,570),190,350,fill=ORANGE,width=8)
                coin(d,275,565,38,t)
                tag(d,"HAUSSE",200,580,t,RED)
            elif shot_type==5:
                # A home scene: bills and groceries compete for a limited envelope.
                rounded(d,(35,290,250,575),(28,48,62),INK,18,3)
                rounded(d,(285,290,505,575),(28,48,62),INK,18,3)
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
                    rounded(d,(bx,315,bx+220,535),(28,43,59),INK,18,4)
                    text(d,"SAME PRODUCT",(bx+20,350),18,INK)
                    text(d,price,(bx+18,420),42,col)
                d.line((270,390,270,520),fill=ORANGE,width=7)
                person(d,270,610,t,.84,index,BLUE)
            elif shot_type==8:
                # A receipt unfurls vertically as each line item is added.
                receipt_y=245+int(35*abs(math.sin(t*1.7)))
                d.rectangle((125,receipt_y,415,640),fill=(24,34,48),outline=INK,width=4)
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
                d.ellipse((cx-72,cy-72,cx+72,cy+72),fill=(24,34,48),outline=INK,width=3)
                text(d,"100 €",(210,430),30,INK); tag(d,"BREAKDOWN",165,650,t,GREEN)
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
                tag(d,"SAVINGS",45,245,t)
            elif shot%3==1:
                # Bank façade and animated transaction between customer and advisor.
                d.polygon([(230,330),(370,220),(510,330)],fill=ORANGE,outline=INK)
                d.rectangle((245,330,495,600),fill=(24,34,48),outline=INK,width=4)
                for x in (270,340,410): rounded(d,(x,375,x+42,560),(210,224,219),INK,8,2)
                person(d,95,585,t,.92,index,BLUE); person(d,440,585,t,.82,index+1,GREEN)
                coin(d,270+int(110*math.sin(t*3.4)),410,29,t)
                tag(d,"TRANSACTION",175,250,t)
            else:
                chart(d,35,330,300,270,t,category=="bank")
                rounded(d,(355,365,510,590),(28,48,62),INK,15,4)
                text(d,"TAUX",(385,405),22); text(d,"%",(390,470),70,GREEN)
                person(d,420,600,t,.82,index,BLUE)
        elif category=="business":
            if shot%3==0:
                # A local storefront: the hero spots an opportunity and approaches it.
                d.rectangle((35,255,505,610),fill=(28,43,59),outline=INK,width=4)
                d.rectangle((55,285,485,365),fill=(126,43,53),outline=INK,width=3)
                text(d,"COMMERCE",(145,302),27,(28,48,62))
                d.rectangle((75,385,465,595),fill=(37,54,69),outline=INK,width=3)
                d.rectangle((105,410,245,565),fill=(173,205,204),outline=INK,width=3)
                d.rectangle((280,410,435,565),fill=(37,54,69),outline=INK,width=3)
                for k in range(3):
                    d.rectangle((300,430+k*39,410,438+k*39),fill=(180,193,181))
                person(d,115,625,t,.88,index,BLUE)
                tag(d,"LOCAL OPPORTUNITY",245,665,t,GREEN)
            elif shot%3==1:
                # A responsive website mock-up, with elements animating into place.
                rounded(d,(80,265,470,555),(34,43,53),INK,22,4)
                rounded(d,(98,285,452,525),(28,43,59),INK,10,2)
                d.rectangle((98,285,452,330),fill=(33,48,68))
                for k in range(3): d.ellipse((112+k*18,300,120+k*18,308),fill=[RED,ORANGE,GREEN][k])
                d.rounded_rectangle((125,355,425,405),radius=10,fill=(48,78,108))
                d.rectangle((130,370,310,380),fill=GREEN)
                d.rectangle((130,390,260,397),fill=(180,190,181))
                for k in range(3):
                    xx=130+k*96
                    d.rounded_rectangle((xx,425,xx+78,485),radius=8,fill=[(37,54,69),(48,78,108),(55,72,88)][k],outline=(190,198,188),width=1)
                progress=int(190*(.25+.75*abs(math.sin(t*1.1))))
                d.rounded_rectangle((130,500,130+progress,510),radius=5,fill=ORANGE)
                person(d,270,625,t,.82,index,BLUE)
                tag(d,"SITE VITRINE",180,675,t,BLUE)
            else:
                # A client presentation: two people, a proposal and a clear agreement.
                rounded(d,(95,285,445,505),(28,48,62),INK,18,3)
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
                rounded(d,(230,300,505,565),(28,48,62),INK,15,4)
                text(d,"FICHE DE PAIE",(255,335),23)
                for k in range(5): d.line((260,395+k*30,470-(k%2)*55,395+k*30),fill=GREEN,width=4)
                coin(d,430,245,32,t); person(d,110,590,t,.98,index,BLUE)
            else:
                person(d,150,560,t,1.05,index,BLUE); person(d,385,575,t,.98,index+1,GREEN)
                rounded(d,(235,300,500,455),(28,48,62),INK,14,3)
                text(d,"GOAL",(275,335),24); tag(d,"TEAM",315,465,t)
        elif category=="public":
            d.polygon([(210,345),(370,220),(520,345)],fill=GREEN,outline=INK)
            d.rectangle((230,345,500,600),fill=(24,34,48),outline=INK,width=4)
            for x in (260,340,420): rounded(d,(x,395,x+42,565),(225,233,226),INK,5,2)
            if shot%2:
                rounded(d,(25,380,190,570),(28,43,59),INK,12,3)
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
                text(d,"RISK",(175,500),29,RED); tag(d,"CAUTION",170,650,t,ORANGE)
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
                rounded(d,(25,300,255,585),(28,48,62),INK,16,3)
                rounded(d,(285,300,515,585),(28,48,62),INK,16,3)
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
                    text(d,label,(xx-14,438),48,(28,48,62))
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
                tag(d,"KEY TAKEAWAY",145,660,t,BLUE)
            else:
                # A bridge connects two sides of an idea.
                d.rectangle((35,500,190,560),fill=BLUE,outline=INK,width=3)
                d.rectangle((350,500,505,560),fill=GREEN,outline=INK,width=3)
                d.polygon([(150,500),(390,500),(350,450),(190,450)],fill=ORANGE,outline=INK)
                for k in range(4):
                    xx=180+k*58
                    d.line((xx,450,xx,510),fill=INK,width=3)
                person(d,270,610,t,.92,index,GREEN); tag(d,"LIEN LOGIQUE",150,690,t,ORANGE)
        # Alternate the visual stage framing so adjacent beats change composition,
        # not merely their background colour or animated accents.
        im=apply_editorial_framing(im,index)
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
        text(d,kind,(39,149),15,(28,48,62))
        # The narration is shown only in synchronized subtitles; no duplicated sentence banner.
        # Tiny animated accents on the floor underline character movement.
        # Keep the native 1080x1920 render intact: downscaling to 270x480 and
        # enlarging with nearest-neighbour interpolation destroyed fine detail and text.
        # Lift exposure and colour saturation for stronger phone-first cartoon readability.
        # Apply after all overlays so the complete composition receives consistent grading.
        im=ImageEnhance.Brightness(im).enhance(1.16)
        im=ImageEnhance.Color(im).enhance(1.12)
        # Feed the full-resolution RGB frame directly to FFmpeg.
        proc.stdin.write(im.tobytes())
    proc.stdin.close(); code=proc.wait()
    if code: raise RuntimeError(f"FFmpeg motion scene failed with exit code {code}.")
    return frames
