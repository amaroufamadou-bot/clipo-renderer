"""Dynamic 2D explainer scene renderer with animated staging and semantic visual beats."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import math, re, subprocess, wave, array, sys
from functools import lru_cache
from pathlib import Path

SW, SH, RATE = 540, 960, 30
DRAW_SCALE = 2
ACTIVE_EMOTION = "warm"
ACTIVE_SPEAKING = True
ACTIVE_SCENE_INDEX = 0
ACTIVE_PERSON_DRAWN = False
ACTIVE_POSE = "standing"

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

def fit_headline_lines(d, phrase, max_width=488, size=25, max_lines=3):
    """Wrap the scene headline without clipping words at the right edge."""
    words=(phrase or "").upper().split()
    current_size=size
    while current_size >= 15:
        f=font(current_size,True)
        lines=[]; line=""
        for word in words:
            candidate=(line+" "+word).strip()
            if d.textbbox((0,0),candidate,font=f)[2] <= max_width:
                line=candidate
            else:
                if line: lines.append(line)
                line=word
        if line: lines.append(line)
        if len(lines) <= max_lines:
            return lines, current_size
        current_size -= 1
    return [" ".join(words[:5]) + ("…" if len(words)>5 else "")], 15
def rounded(d,xy,fill,outline=INK,r=16,w=3):
    d.rounded_rectangle(xy,radius=r,fill=fill,outline=outline,width=w)
@lru_cache(maxsize=3)
def approved_student_sprite(pose="standing"):
    """Load a complete approved mascot sprite; fall back to another approved pose if one file is damaged."""
    files={"standing":"student-hustler-standing-hd.webp","pointing":"student-hustler-pointing-hd.webp","presenting":"student-hustler-presenting-hd.webp"}
    legacy_files={"standing":"student-hustler-standing.webp","pointing":"student-hustler-pointing.webp","presenting":"student-hustler-presenting.webp"}
    assets_dir=Path(__file__).parent/"assets"
    preferred=files.get(pose,files["standing"])
    candidates=[preferred]+[name for name in files.values() if name != preferred]
    # Keep older checked-in sprites as a safe fallback until the HD files are uploaded.
    candidates += [legacy_files.get(pose,legacy_files["standing"])] + [name for name in legacy_files.values() if name != legacy_files.get(pose,legacy_files["standing"])]
    errors=[]
    for name in candidates:
        asset=assets_dir/name
        try:
            with Image.open(asset) as source:
                source.load()
                return source.convert("RGBA")
        except Exception as exc:
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
    raise OSError("No valid approved mascot sprite found. " + " | ".join(errors))

def select_student_pose(kind, phrase, index=0):
    """Choose only among the three approved poses, following the spoken beat."""
    s=(phrase or "").lower()
    if kind=="HOOK" or any(k in s for k in (
        "look", "notice", "ask", "find one", "choose", "pick one",
        "first client", "one customer", "one owner", "start with",
    )):
        return "pointing"
    if kind=="CALL TO ACTION" or any(k in s for k in (
        "show", "example", "result", "step", "deliver", "feedback",
        "repeat", "website", "booking", "offer", "before", "after",
        "improve", "present",
    )):
        return "presenting"
    if any(k in s for k in ("because", "means", "works", "compare", "difference", "here is", "here's")):
        return "presenting" if index % 2 == 0 else "standing"
    return "standing"


def person(d,x,y,t,scale=1,pose=0,color=BLUE,emotion=None):
    """Render the approved mascot with speech-reactive, restrained whole-body motion."""
    global ACTIVE_PERSON_DRAWN, ACTIVE_POSE, ACTIVE_SPEAKING, ACTIVE_SCENE_INDEX
    if ACTIVE_PERSON_DRAWN:
        return
    ACTIVE_PERSON_DRAWN=True
    sprite=approved_student_sprite(ACTIVE_POSE)
    # Preserve the approved sprite's native proportions and alpha. Apply
    # edge restoration before enlargement, with a separate detail pass on the
    # face region so eyes, brows and hairline remain legible at phone size.
    # Keep the approved source pixels intact. The previous stacked sharpening
    # (whole sprite + face + enlarged frame) created bright/dark halos that
    # looked like blur at phone size rather than adding real detail.
    sprite=sprite.convert("RGBA")
    # The approved mascot is the story's lead, not a tiny decorative sticker.
    # Keep its source silhouette/proportions exact while giving it enough screen
    # area to read on a phone; composition retains the lower subtitle safe zone.
    effective_scale=max(0.42, min(scale, 0.80))
    talking=1.0 if ACTIVE_SPEAKING else 0.0
    breath_phase=math.sin(t*1.05 + ACTIVE_SCENE_INDEX*.17)
    # Lock the raster dimensions for every frame: per-frame resizing caused
    # repeated resampling and visible softness/flicker around facial details.
    h=max(1,int(680*effective_scale))
    w=max(1,int(h*sprite.width/sprite.height))
    frame=sprite.resize((w*DRAW_SCALE,h*DRAW_SCALE),Image.Resampling.LANCZOS)
    # One high-quality resize only; do not apply synthetic sharpening.
    # Preserve the source alpha edge exactly at the rendered output size.
    frame.putalpha(sprite.resize(frame.size,Image.Resampling.LANCZOS).getchannel("A"))
    # Subtle shoulder/torso sway and breathing continue through pauses; speech
    # adds a restrained rhythmic emphasis to the whole figure, not just the legs.
    sway=math.sin(t*.72 + ACTIVE_SCENE_INDEX*.31)*1.8
    breath=breath_phase*1.45 + talking*math.sin(t*7.2)*.45
    # Avoid rotating the full raster on every frame: even sub-degree
    # rotations force another interpolation pass and soften the face/edges.
    # Motion remains through restrained positional sway and breathing.
    px=int((x-w/2+sway)*DRAW_SCALE)
    py=int((y+breath-(h-250*effective_scale))*DRAW_SCALE)
    # Soft contact shadow makes the approved 2D mascot sit inside the scene.
    shadow_alpha=frame.getchannel("A").filter(ImageFilter.GaussianBlur(10*DRAW_SCALE))
    shadow=Image.new("RGBA",frame.size,(18,24,31,0))
    shadow.putalpha(shadow_alpha.point(lambda a:int(a*.28)))
    d.image.paste(shadow,(px+5*DRAW_SCALE,py+9*DRAW_SCALE),shadow)
    d.image.paste(frame,(px,py),frame)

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
    headline_lines, headline_size = fit_headline_lines(d, phrase)
    for line_index, headline_line in enumerate(headline_lines):
        text(d,headline_line,(26,91+line_index*(headline_size+7)),headline_size,ink)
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



def finance_visual_kind(phrase):
    """Detect financial beats that must not fall through to generic business art."""
    s = re.sub(r"[^a-z0-9$ ]+", " ", (phrase or "").lower())
    terms = ("revenue", "sales", "sells", "sold", "products", "cost", "costs", "expenses", "materials", "shipping", "wages", "salary", "rent", "profit", "cash flow", "cashflow", "pay late", "paid late", "bills", "before tax", "track all three", "measures sales", "measures performance", "stronger business")
    return "finance" if any(term in s for term in terms) else None


def finance_scene_values(context):
    """Extract narrated figures and derive totals only from explicit source values."""
    s = re.sub(r"[^a-z0-9$,. ]+", " ", (context or "").lower())
    number_words = {
        "one thousand seven hundred": 1700, "two thousand": 2000,
        "eight hundred": 800, "four hundred": 400, "three hundred": 300,
        "two hundred": 200, "one hundred": 100, "twenty": 20,
    }
    found = {}
    for words, value in sorted(number_words.items(), key=lambda item: -len(item[0])):
        if re.search(r"\b" + re.escape(words) + r"\b", s):
            found[words] = value

    def numeric(pattern):
        match = re.search(pattern, s)
        return int(match.group(1).replace(",", "").replace(".", "")) if match else None

    units = found.get("one hundred") or numeric(r"\b(\d{1,4})\s+(?:products|units)\b")
    unit_price = found.get("twenty") or numeric(r"\$?\s*(\d{1,5})\s*(?:dollars?\s*)?(?:each|per unit)\b")
    revenue = found.get("two thousand") or numeric(r"\brevenue\D{0,24}\$?\s*(\d[\d,]*)")
    materials = found.get("eight hundred") or numeric(r"\bmaterials?\D{0,20}\$?\s*(\d[\d,]*)")
    shipping = found.get("three hundred") or numeric(r"\bshipping\D{0,20}\$?\s*(\d[\d,]*)")
    wages = found.get("four hundred") or numeric(r"\bwages?\D{0,20}\$?\s*(\d[\d,]*)")
    rent = found.get("two hundred") or numeric(r"\brent\D{0,20}\$?\s*(\d[\d,]*)")
    total_costs = found.get("one thousand seven hundred") or numeric(r"\btotal costs?\D{0,24}\$?\s*(\d[\d,]*)")

    if revenue is None and units is not None and unit_price is not None:
        revenue = units * unit_price
    cost_items = (materials, shipping, wages, rent)
    if total_costs is None and all(value is not None for value in cost_items):
        total_costs = sum(cost_items)
    profit = revenue - total_costs if revenue is not None and total_costs is not None else None
    return {
        "units": units, "unit_price": unit_price, "revenue": revenue,
        "materials": materials, "shipping": shipping, "wages": wages,
        "rent": rent, "total_costs": total_costs, "profit": profit,
    }


def validate_finance_context(context):
    """Fail the render instead of publishing a numerical example with missing figures."""
    s = (context or "").lower()
    values = finance_scene_values(context)
    if all(term in s for term in ("materials", "shipping", "wages", "rent")):
        required = ("units", "unit_price", "revenue", "materials", "shipping", "wages", "rent", "total_costs", "profit")
        missing = [key for key in required if values[key] is None]
        if missing:
            raise ValueError("Finance visual QA blocked: missing narrated values: " + ", ".join(missing))
    return values


def finance_summary_metric(card_index, values):
    """Return a truthful metric for each finance summary card.

    Revenue and profit are amounts; cash flow is about timing, so never
    reuse profit as a cash-flow amount when payment timing is unknown.
    """
    if card_index == 0:
        value = values.get("revenue")
        return f"${value:,}" if value is not None else "—"
    if card_index == 1:
        value = values.get("profit")
        return f"${value:,}" if value is not None else "—"
    return "WHEN PAID"


def draw_finance_scene(d, t, phrase, index, context=""):
    """Show explicit narrated figures in progressive, readable finance scenes."""
    s=(phrase or "").lower()
    values=validate_finance_context(context or phrase)
    ink=(27,35,43); navy=(25,48,70); orange=(247,143,54); green=(69,151,117)
    blue=(92,139,178); paper=(255,253,247); pale=(231,239,228)
    money=lambda value: f"${value:,}" if value is not None else "—"
    if any(k in s for k in ("track all three", "measures sales", "measures performance", "stronger business")):
        heading="THREE NUMBERS. THREE JOBS."
        for i,(label,sub,col) in enumerate((("REVENUE","SALES",blue),("PROFIT","RESULT",green),("CASH FLOW","TIMING",orange))):
            x=22+i*174
            # Stagger each card with a short eased upward settle instead of a
            # hard visibility threshold. No crossfade: text and mascot stay crisp.
            reveal_start=.20+i*.28
            reveal_progress=max(0.0,min(1.0,(t-reveal_start)/.32))
            if reveal_progress>0:
                reveal_ease=1.0-(1.0-reveal_progress)**3
                reveal_offset=int((1.0-reveal_ease)*16)
                y=300+reveal_offset
                rounded(d,(x,y,x+158,y+210),paper,col,16,3)
                text(d,label,(x+10,345+reveal_offset),20,col)
                text(d,sub,(x+10,410+reveal_offset),20,ink)
                if reveal_progress>=.72:
                    metric=finance_summary_metric(i,values)
                    text(d,metric,(x+10,462+reveal_offset),20 if i==2 else 23,ink)
    elif any(k in s for k in ("cash flow", "cashflow", "pay late", "paid late", "bills", "money today")):
        heading="PROFIT IS NOT CASH FLOW"
        rounded(d,(35,285,245,565),paper,blue,22,4); text(d,"CUSTOMER PAYS",(57,310),21,blue)
        text(d,"PAYMENT",(83,385),24,ink)
        if t > .45: text(d,"LATER",(100,430),28,orange)
        rounded(d,(295,285,505,565),(229,242,233),green,22,4)
        text(d,"EXPENSES DUE",(315,310),21,green); text(d,"TODAY",(350,385),35,ink)
        # These are opposing cash-flow timings, not a transfer from an unpaid
        # invoice into cash already available. Keep them side by side.
        text(d,"CASH OUTFLOW",(330,470),19,ink)
        text(d,"TIMING GAP",(203,600),20,orange)
    elif any(k in s for k in ("profit", "before tax", "performance", "leaves")):
        heading="WHAT REMAINS IS PROFIT"
        rounded(d,(40,285,500,585),paper,blue,22,3)
        text(d,"REVENUE",(75,320),19,blue)
        if values["revenue"] is not None:
            text(d,money(values["revenue"]),(335,320),21,ink)
        text(d,"− COSTS",(75,385),23,orange)
        if values["total_costs"] is not None:
            text(d,money(values["total_costs"]),(335,385),21,ink)
        d.line((65,440,465,440),fill=ink,width=4)
        if values["revenue"] is not None and values["total_costs"] is not None and values["profit"] is not None:
            text(d,"= PROFIT",(75,465),25,green)
            text(d,money(values["profit"]),(335,465),25,green)
            # Keep the complete arithmetic visible for the full profit beat.
            equation=f"{money(values['revenue'])} - {money(values['total_costs'])} = {money(values['profit'])}"
            text(d,equation,(88,525),19,green)
    elif any(k in s for k in ("materials", "shipping", "wages", "salary", "rent", "expense", "cost")):
        heading="FOLLOW THE COSTS"
        rows=(("MATERIALS","materials",blue),("SHIPPING","shipping",orange),("WAGES","wages",green),("RENT","rent",(190,115,105)))
        for i,(label,key,col) in enumerate(rows):
            y=265+i*82; rounded(d,(65,y,475,y+64),paper,col,13,3)
            d.ellipse((82,y+17,110,y+47),fill=col); text(d,label,(130,y+18),20,ink)
            amount_progress=max(0.0,min(1.0,(t-(.28+i*.27))/.30))
            if amount_progress>0:
                amount_ease=1.0-(1.0-amount_progress)**3
                amount_y=y+18+int((1.0-amount_ease)*9)
                text(d,money(values[key]),(355,amount_y),22,ink)
        if t > 1.45 and values["total_costs"] is not None:
            tag(d,f"TOTAL {money(values['total_costs'])}",155,620,t,orange)
    elif any(k in s for k in ("revenue", "sales", "sells", "sold", "products")):
        heading="REVENUE = PRICE × QUANTITY"
        rounded(d,(45,300,495,570),paper,blue,20,3)
        text(d,"PRICE PER UNIT",(75,335),19,blue)
        text(d,"×",(235,385),30,orange)
        text(d,"UNITS SOLD",(285,335),19,green)
        if t > .35 and values["unit_price"] is not None:
            text(d,money(values["unit_price"]),(80,430),27,ink)
        if t > .75 and values["units"] is not None:
            text(d,str(values["units"]),(315,430),27,ink)
        if t > 1.15:
            text(d,"= REVENUE",(130,505),26,navy)
            if values["revenue"] is not None: text(d,money(values["revenue"]),(315,505),26,green)
    else:
        heading="SALES ARE NOT PROFIT"
        rounded(d,(45,300,495,520),paper,blue,20,3)
        for i in range(5):
            x=82+i*76; rounded(d,(x,365,x+48,455),pale,green,8,2)
        text(d,"REVENUE ≠ PROFIT",(95,475),22,navy)
    text(d,heading,(34,190),21,paper)
    # Keep the approved mascot in a clear lower-right zone, outside every data panel.
    person(d,475,900,t,.42,index,BLUE)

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

def specific_visual_kind(phrase, context=""):
    """Map each beat to a concrete visual, prioritising explicit financial concepts."""
    s=phrase.lower()
    c=(context or "").lower()
    # Inflation is a dedicated topic family: the audience string may mention business,
    # but it must never redirect an inflation lesson into storefront/customer visuals.
    if any(k in c for k in ("inflation", "purchasing power", "grocery basket", "price levels")):
        return "inflation"
    if finance_visual_kind(phrase): return "finance"
    if any(k in s for k in ("first $100","one hundred dollars","first one hundred","first payment","first income","revenue","profit","expenses","expense","tax","supplies","software","platform fee","payment fee","reinvest","pay yourself","your own pay","money left","record the sale","business money","costs linked","customer pays","record the amount","list every cost","upcoming costs","review the numbers","every dollar","track every dollar","keep your costs low")): return "money"
    if any(k in s for k in ("first client","first customer","one customer","one owner","potential customer","contact","outreach","send a message","personalized message","reply","follow up","paid customer","paying customers","talk to one","local shop","ask what wastes")): return "client"
    if any(k in s for k in ("deliver","delivery","deadline","reliably","carefully","show the owner","what changed")): return "delivery"
    if any(k in s for k in ("one clear offer","one specific result","one price","agree on the price","offer:","one deadline","clear offer")): return "offer"
    if any(k in s for k in ("feedback","what still needs improvement","ask what could be improved","improve the next","still needs","what could be improved")): return "feedback"
    if any(k in s for k in ("repeat","consistently","before adding","next delivery","make the next")): return "process"
    if any(k in s for k in ("website","bookings","product photos","outdated website","confusing bookings","weak product photos","local business")): return "service"
    if any(k in s for k in ("worth nothing until","someone pays","paying customer","real validation","validate the idea","prove the idea","compliments","people say they love","actual payment","first sale","idea is worth")): return "validation"
    if any(k in s for k in ("boring problem","boring","flashy idea","complicated app","viral product","trends fade","trend","problem people already have","solve a problem")): return "problem"
    if any(k in s for k in ("tutoring","editing","designing","design","portfolio","skill","service","video editing","online presence")): return "skill"
    if any(k in s for k in ("student","studies","studying","school","college","university","class","exam","homework","study session")): return "student"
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
    global ACTIVE_EMOTION, ACTIVE_SPEAKING, ACTIVE_SCENE_INDEX, ACTIVE_PERSON_DRAWN, ACTIVE_POSE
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
    ACTIVE_POSE=select_student_pose(kind,phrase,index)
    specific_visual=specific_visual_kind(phrase,context)
    low=phrase.lower()
    labels={"shopping":"PRICES IN ACTION","business":"BUSINESS BASICS","bank":"INSIDE BANKING","growth":"GROWING YOUR MONEY","work":"THE WORLD OF WORK","risk":"WARNING SIGNS","public":"PUBLIC ACTION","general":"IN PLAIN ENGLISH"}
    # A specific visual family overrides broad topic labels: the header must describe
    # the current lesson, not a generic customer-acquisition category.
    # Keep every on-screen headline anchored to the actual spoken beat.
    # Avoid generic money hooks that can contradict the title or narration.
    scene_words = phrase.split()
    # Use a short editorial headline, not a clipped fragment of the narration.
    # The full spoken sentence remains available in synchronized subtitles.
    scene_label = " ".join(scene_words[:6]).upper().strip(" .,!?:;")
    # Every beat gets a distinct shot language, not just a different title on the same backdrop.
    shot_base=(index*5 + sum(ord(c) for c in phrase[:12])*3 + len(kind)*7)%12
    frames=max(1,int(math.ceil(duration*RATE)))
    speech_flags=_speech_activity(audio,frames)
    # Never leave FFmpeg stderr unread while streaming raw frames into stdin:
    # a full PIPE can deadlock both processes on long scenes.
    own_writer = writer is None
    if own_writer:
        proc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{SW*DRAW_SCALE}x{SH*DRAW_SCALE}","-r",str(RATE),"-i","-","-i",str(audio),
          "-vf","format=yuv420p","-map","0:v","-map","1:a","-frames:v",str(frames),
          "-c:v","libx264","-preset","ultrafast","-tune","fastdecode","-profile:v","main","-level:v","4.1","-crf","18","-maxrate","8M","-bufsize","16M","-c:a","aac","-b:a","160k","-shortest",str(out)],
          stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    else:
        proc=writer
    for n in range(frames):
        ACTIVE_SPEAKING=speech_flags[n] if n<len(speech_flags) else False
        ACTIVE_PERSON_DRAWN=False
        t=n/RATE; p=min(1,t/1.1); pulse=1+.06*math.sin(t*7)
        # Introduce a new illustrated cutaway every 1.8 seconds inside each narration beat.
        # This increases visual density without changing the approved mascot or brand palette.
        shot=(shot_base + int(t/1.8))%12
        im=Image.new("RGB",(SW*DRAW_SCALE,SH*DRAW_SCALE),BG); d=HiResDraw(im)
        # Continue into the full animated scene compositor; the old early exit
        # skipped every purpose-built background, prop animation and character beat.
        # Six distinct environments replace the repeated city skyline.
        shift=int(38*math.sin(t*3.1))
        # Warm cream stage and subtle pastel accents echo the supplied retro-anime reference.
        scenes=[
            ((10,19,34),(7,13,25),(29,62,88)),
            ((13,22,38),(8,15,28),(39,68,91)),
            ((18,24,34),(10,15,25),(67,75,88)),
            ((11,20,35),(8,14,26),(35,54,78)),
            ((19,23,31),(10,14,22),(73,78,88)),
            ((10,24,37),(7,16,27),(34,73,83)),
            ((17,24,37),(9,15,27),(78,69,57)),
            ((18,22,30),(10,14,22),(55,68,78))
        ]
        wall,floor,accent_bg=scenes[shot%8]
        d.rectangle((0,0,SW,SH),fill=wall)
        # Quiet geometric/music-note wallpaper, a signature feature of the supplied reference.
        pattern=(39,53,72)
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
        if shot%8==0:
            d.rectangle((0,185,SW,610),fill=(20,34,51),outline=(57,78,101),width=3)
            for x in (35+shift,205+shift,375+shift):
                d.rectangle((x,215,x+125,590),fill=(29,47,66),outline=(65,91,115),width=3)
                for yy in (255,355,455):
                    d.line((x+12,yy,x+112,yy),fill=(67,91,113),width=2)
        elif shot%8==1:
            for x in range(25+shift,SW,105):
                d.rounded_rectangle((x,100,x+78,570),radius=12,fill=(27,43,61),outline=(68,91,115),width=3)
                d.line((x+39,110,x+39,560),fill=(68,91,115),width=2)
        elif shot%8==2:
            d.rectangle((0,520,SW,610),fill=(28,34,43))
            d.rectangle((28,155,512,520),fill=(24,39,56),outline=(67,85,105),width=3)
            d.ellipse((390,185,475,270),fill=(105,91,68))
        elif shot%8==3:
            for rr in (95,165,235):
                d.arc((270-rr,260-rr,270+rr,260+rr),190,350,fill=accent_bg,width=5)
        elif shot%8==4:
            for x in (55+shift,190+shift,325+shift,460+shift):
                d.rectangle((x,155,x+55,590),fill=(39,43,51),outline=(78,86,99),width=2)
                d.rectangle((x+12,185,x+43,275),fill=(63,70,82))
        elif shot%8==5:
            d.rectangle((0,150,SW,590),fill=(20,34,49))
            for x in (65,205,345):
                d.rounded_rectangle((x,205,x+95,560),radius=18,fill=(29,48,65),outline=(65,91,115),width=3)
        elif shot%8==6:
            # Editorial archway and offset display panels in charcoal and navy.
            d.rectangle((0,170,SW,610),fill=(24,34,48))
            d.rounded_rectangle((65,205,475,625),radius=175,fill=(36,47,61),outline=(92,103,119),width=4)
            d.rounded_rectangle((115,250,425,625),radius=145,fill=(25,39,56),outline=(77,91,109),width=3)
            d.ellipse((340,235,465,360),fill=(105,91,68))
        else:
            # Perspective corridor: converging lines imply a wider, cinematic space.
            d.rectangle((0,165,SW,610),fill=(22,35,51))
            d.polygon([(0,180),(SW,180),(430,610),(110,610)],fill=(31,46,63),outline=(69,86,106))
            for x in (75,185,355,465):
                d.line((270,180,x,610),fill=(69,86,106),width=3)
            d.line((0,420,SW,420),fill=(57,73,91),width=3)
        d.rectangle((0,690,SW,SH),fill=floor)
        d.rectangle((0,760,SW,SH),fill=wall)
        # Story beats get their own visual grammar: opening, explanation, consequence and close.
        if kind=="HOOK":
            # Strong editorial cold-open: a large measured headline, a moving
            # accent and the approved mascot staged as the lead character.
            d.ellipse((35,205,505,675),outline=(231,216,188),width=5)
            d.arc((55,225,485,655),190,345,fill=ORANGE,width=9)
            # Concrete topic cue in the opening: a small visual metaphor accompanies
            # the hook instead of relying on the headline and mascot alone.
            if category=="business":
                rounded(d,(34,535,155,675),(16,34,52),BLUE,16,3)
                d.rectangle((55,570,134,652),fill=(222,231,231)); d.polygon([(49,570),(94,540),(140,570)],fill=ORANGE)
                d.rectangle((86,612,105,652),fill=(25,48,70))
            elif category in ("growth","bank"):
                chart(d,28,535,145,132,t,down=False); coin(d,130,548,22,t)
            elif category=="work":
                rounded(d,(28,545,160,650),(18,36,55),BLUE,12,3)
                d.rectangle((42,558,146,625),fill=(222,231,231)); d.line((52,579,133,579),fill=GREEN,width=5)
                d.line((52,594,118,594),fill=BLUE,width=5); d.polygon([(20,650),(168,650),(151,665),(38,665)],fill=(135,151,164))
            elif category=="shopping":
                d.polygon([(32,568),(158,568),(143,654),(49,654)],fill=(30,72,76),outline=ORANGE)
                for bx in (58,88,118): d.rectangle((bx,535,bx+19,594),fill=[GREEN,ORANGE,BLUE][(bx//30)%3])
            else:
                rounded(d,(34,545,155,665),(16,34,52),ORANGE,16,3)
                d.ellipse((63,565,126,628),outline=ORANGE,width=6); text(d,"?",(82,572),38,(245,244,235))
            # Reveal the opening card with a restrained 0.55s upward settle.
            # This adds motion without a crossfade that could ghost the mascot or text.
            intro_progress=min(1.0,max(0.0,t/0.55))
            intro_ease=1.0-(1.0-intro_progress)**3
            intro_offset=int((1.0-intro_ease)*24)
            rounded(d,(28,235+intro_offset,512,505+intro_offset),(255,253,247),ORANGE,28,5)
            hook_lines,hook_size=fit_headline_lines(d,phrase,max_width=410,size=29,max_lines=3)
            for line_no,line in enumerate(hook_lines):
                if line:
                    line_width=d.textbbox((0,0),line,font=font(hook_size,True))[2]
                    left=max(48,(SW-line_width)//2)
                    text(d,line,(left,278+intro_offset+line_no*(hook_size+15)),hook_size,ORANGE if line_no==0 else INK)
            accent_x=48+int(380*min(1.0,t/1.1))
            d.rounded_rectangle((48,466+intro_offset,accent_x,475+intro_offset),radius=5,fill=GREEN)
            person(d,475,900,t,.42,index,BLUE)
            tag(d,"WEALTH FACTORY",165,680,t,ORANGE)
        elif kind=="CALL TO ACTION":
            # Keep the end card brand-led; the spoken CTA remains in subtitles.
            # A short descriptor avoids duplicating the full narration on screen.
            rounded(d,(42,270,498,535),(255,253,247),GREEN,26,4)
            text(d,"WEALTH FACTORY",(78,318),32,GREEN)
            d.line((78,390,462,390),fill=ORANGE,width=4)
            text(d,"MONEY MADE",(78,425),22,INK)
            text(d,"CLEAR",(78,466),22,INK)
            person(d,475,900,t,.42,index,GREEN)

        elif specific_visual == "inflation":
            # Dedicated inflation storyboard: keep the same grocery basket while its
            # price tag changes. Never fall through to unrelated business cutaways.
            text(d,"PRICE CHANGES OVER TIME",(28,190),19,(245,244,235))
            rounded(d,(42,260,330,610),(255,253,247),INK,20,4)
            # Basket rim and woven body.
            d.rounded_rectangle((76,430,292,570),radius=18,fill=(222,231,220),outline=INK,width=4)
            d.line((90,448,278,448),fill=INK,width=3)
            for xx in range(102,282,30):
                d.line((xx,450,xx-12,560),fill=(145,164,151),width=3)
            for yy in (478,510,542):
                d.line((82,yy,286,yy),fill=(145,164,151),width=3)
            # Everyday groceries remain visually consistent between price beats.
            d.rounded_rectangle((92,340,143,438),radius=8,fill=(239,180,83),outline=INK,width=3)
            d.ellipse((154,350,214,410),fill=(201,76,67),outline=INK,width=3)
            d.ellipse((220,365,273,418),fill=(101,164,102),outline=INK,width=3)
            d.rounded_rectangle((126,300,188,380),radius=8,fill=(239,239,225),outline=INK,width=3)
            d.line((137,320,177,320),fill=BLUE,width=4)
            phrase_low=phrase.lower()
            if "one hundred and sixteen" in phrase_low or "five years" in phrase_low:
                amount="$116"
            elif "one hundred and three" in phrase_low or "next year" in phrase_low:
                amount="$103"
            elif "one hundred dollars" in phrase_low or "today" in phrase_low:
                amount="$100"
            else:
                amount="$100"
            rounded(d,(350,300,510,485),(255,255,255),ORANGE,20,4)
            text(d,"BASKET PRICE",(368,326),14,BLUE)
            text(d,amount,(365,375),35,GREEN)
            if any(k in phrase_low for k in ("three percent","illustration","illustrative")):
                tag(d,"ILLUSTRATIVE 3%",335,530,t,ORANGE)
            else:
                tag(d,"REAL VALUE",350,530,t,GREEN)
            person(d,455,900,t,.48,index,BLUE)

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
            # Three distinct customer-interaction shots prevent repeated message-card scenes.
            variant=(index + int(t/1.8))%3
            if variant==0:
                rounded(d,(38,245,238,620),(255,255,255),INK,20,4)
                d.rounded_rectangle((58,268,218,588),radius=15,fill=(238,244,240),outline=(180,194,184),width=2)
                text(d,"LOCAL SHOP",(77,290),16,INK); d.ellipse((111,333,165,387),fill=(235,201,158),outline=INK,width=2)
                rounded(d,(76,405,200,474),(255,255,255),BLUE,10,2); text(d,"NEEDS HELP",(87,427),13,BLUE)
                rounded(d,(270,265,500,425),(255,255,255),GREEN,18,3); text(d,"YOUR MESSAGE",(290,285),16,GREEN)
                for k in range(3): d.line((292,333+k*23,465-(k%2)*30,333+k*23),fill=(165,179,170),width=4)
                rounded(d,(270,455,500,555),(230,245,235),GREEN,18,3); text(d,"LET'S TALK",(298,490),23,GREEN)
                person(d,130,650,t,.76,index,BLUE)
            elif variant==1:
                text(d,"FIND ONE OWNER",(42,190),21,INK)
                rounded(d,(58,285,482,600),(255,255,255),BLUE,22,4)
                for k,(lab,detail) in enumerate((("LOCAL CAFE","Slow weekday bookings"),("BARBER SHOP","Missed appointments"),("SMALL STORE","Outdated product page"))):
                    yy=320+k*82; rounded(d,(85,yy,455,yy+62),(241,246,241),GREEN,12,2)
                    text(d,lab,(105,yy+8),15,INK); text(d,detail,(105,yy+33),12,BLUE)
                tag(d,"ASK BEFORE YOU SELL",130,635,t,GREEN); person(d,440,700,t,.68,index,BLUE)
            else:
                text(d,"A REAL CONVERSATION",(42,190),21,INK)
                rounded(d,(48,290,492,590),(255,255,255),GREEN,22,4)
                rounded(d,(75,330,355,410),(229,241,232),GREEN,16,2); text(d,"WHAT WASTES YOUR TIME?",(92,350),14,GREEN)
                rounded(d,(190,435,465,515),(238,241,247),BLUE,16,2); text(d,"BOOKINGS ARE MESSY.",(210,458),15,BLUE)
                tag(d,"LISTEN FIRST",175,630,t,ORANGE); person(d,95,700,t,.68,index,BLUE)
        elif specific_visual == "service":
            if "booking" in low:
                variant=(index + int(t/1.8))%3
                if variant==0:
                    text(d,"BOOKING FLOW",(42,190),21,INK)
                    rounded(d,(48,270,492,620),(255,255,255),BLUE,22,4)
                    text(d,"APPOINTMENTS",(78,295),19,BLUE)
                    for row,(day,hour,name) in enumerate((("MON","09:00","CUT"),("TUE","11:30","CONSULT"),("WED","14:00","OPEN"))):
                        yy=355+row*76; rounded(d,(76,yy,462,yy+58),(240,246,241),GREEN,12,2)
                        text(d,day,(94,yy+17),14,INK); text(d,hour,(176,yy+17),15,BLUE); text(d,name,(300,yy+17),14,GREEN)
                    tag(d,"LESS CONFUSION",145,650,t,GREEN)
                elif variant==1:
                    text(d,"MOBILE BOOKING",(42,190),21,INK)
                    d.rounded_rectangle((175,245,365,665),radius=30,fill=(36,46,57),outline=INK,width=5)
                    d.rounded_rectangle((190,275,350,625),radius=16,fill=(250,250,244),outline=BLUE,width=2)
                    text(d,"CHOOSE A TIME",(207,300),15,BLUE)
                    for row,hour in enumerate(("09:00","10:30","13:00","15:30")):
                        yy=355+row*55
                        rounded(d,(208,yy,332,yy+39),(232,242,234),GREEN if row==1 else (185,198,188),9,2)
                        text(d,hour,(232,yy+9),16,INK)
                    tag(d,"BOOK IN THREE TAPS",140,690,t,GREEN)
                else:
                    text(d,"FEWER MISSED BOOKINGS",(35,190),19,INK)
                    d.rectangle((0,590,SW,690),fill=(225,217,199))
                    rounded(d,(55,285,485,560),(255,255,255),ORANGE,20,4)
                    text(d,"WEEKLY SCHEDULE",(92,310),19,INK)
                    for col,day in enumerate(("MON","TUE","WED","THU")):
                        xx=82+col*100
                        text(d,day,(xx,365),13,BLUE)
                        for row in range(3):
                            yy=395+row*43
                            d.rounded_rectangle((xx,yy,xx+70,yy+28),radius=6,fill=(220,239,226) if (row+col)%3 else (249,225,204))
                    tag(d,"NO DOUBLE BOOKINGS",135,620,t,ORANGE)
            elif "photo" in low:
                text(d,"PRODUCT PHOTOS",(42,190),21,INK); d.rectangle((0,580,SW,690),fill=(227,218,201))
                rounded(d,(62,280,478,590),(255,255,255),ORANGE,22,4)
                d.ellipse((185,340,355,510),fill=(237,225,205),outline=INK,width=4)
                d.rectangle((220,390,320,500),fill=(76,139,184),outline=INK,width=3)
                d.ellipse((245,415,295,465),fill=(247,171,76),outline=INK,width=3)
                d.ellipse((365,300,435,370),fill=(247,171,76),outline=INK,width=3)
                tag(d,"CLEARER PRODUCT",145,650,t,ORANGE)
            else:
                variant=(index + int(t/1.8))%3
                if variant==0:
                    text(d,"WEBSITE: BEFORE / AFTER",(34,190),19,INK)
                    rounded(d,(35,280,250,610),(255,255,255),RED,18,3); rounded(d,(290,280,505,610),(255,255,255),GREEN,18,3)
                    text(d,"BEFORE",(85,300),15,RED); text(d,"AFTER",(355,300),15,GREEN)
                    d.rectangle((55,345,230,390),fill=(226,231,229)); d.rectangle((310,345,485,390),fill=(214,237,221))
                    for yy in (420,465,510): d.line((58,yy,220,yy),fill=(185,190,185),width=7); d.line((315,yy,465,yy),fill=GREEN,width=7)
                    tag(d,"ONE CLEAR IMPROVEMENT",100,650,t,GREEN)
                elif variant==1:
                    text(d,"DESKTOP TO MOBILE",(42,190),20,INK)
                    rounded(d,(55,300,390,540),(36,48,59),INK,18,4)
                    rounded(d,(72,318,373,515),(250,250,244),BLUE,8,2)
                    for row in range(3):
                        d.rounded_rectangle((95,350+row*48,350,380+row*48),radius=6,fill=(221,237,225))
                    d.polygon([(200,540),(250,540),(270,600),(180,600)],fill=(175,184,184),outline=INK)
                    d.rounded_rectangle((405,335,500,600),radius=15,fill=(36,48,59),outline=INK,width=4)
                    d.rounded_rectangle((416,355,489,575),radius=7,fill=(250,250,244))
                    tag(d,"WORKS ON EVERY SCREEN",105,650,t,BLUE)
                else:
                    text(d,"CLEARER FIRST IMPRESSION",(34,190),19,INK)
                    d.rectangle((0,590,SW,690),fill=(225,217,199))
                    rounded(d,(65,285,475,575),(255,255,255),GREEN,20,4)
                    d.rectangle((90,315,450,395),fill=(222,238,226))
                    d.ellipse((115,420,205,510),fill=(245,190,135))
                    d.line((235,445,420,445),fill=(150,165,155),width=7)
                    d.line((235,480,390,480),fill=(190,200,190),width=6)
                    tag(d,"ONE MESSAGE. ONE ACTION.",120,625,t,GREEN)
            person(d,440,700,t,.70,index,BLUE)
        elif specific_visual == "offer":
            text(d,"ONE CLEAR OFFER",(42,190),21,INK)
            d.polygon([(90,275),(430,260),(470,630),(120,650)],fill=(232,224,208),outline=INK)
            d.polygon([(75,260),(415,245),(455,615),(105,635)],fill=(255,253,247),outline=INK)
            text(d,"PROJECT PROPOSAL",(145,295),19,BLUE)
            for yy,lab in ((365,"RESULT"),(440,"PRICE"),(515,"DEADLINE")): text(d,lab,(135,yy),15,GREEN); d.line((235,yy+12,390,yy+12),fill=(171,183,173),width=4)
            d.ellipse((365,540,430,605),fill=(220,241,225),outline=GREEN,width=3); d.line((380,572,397,588,418,557),fill=GREEN,width=6)
            person(d,90,700,t,.67,index,BLUE)
        elif specific_visual == "delivery":
            variant=(index + int(t/1.8))%3
            text(d,"DELIVER WHAT YOU PROMISED",(34,190),19,INK)
            if variant==0:
                d.rectangle((0,590,SW,690),fill=(225,217,199)); rounded(d,(260,300,485,555),(255,255,255),GREEN,20,4)
                d.rectangle((286,330,460,470),fill=(226,240,229),outline=GREEN,width=2); text(d,"LIVE",(340,365),25,GREEN)
                d.line((305,425,340,450,420,385),fill=GREEN,width=8)
                d.polygon([(95,390),(215,350),(250,520),(125,555)],fill=(232,190,137),outline=INK)
                tag(d,"ON TIME. DONE WELL.",125,650,t,GREEN); person(d,95,700,t,.68,index,BLUE)
            elif variant==1:
                rounded(d,(58,285,482,610),(255,255,255),BLUE,20,4); text(d,"FINAL CHECK",(95,310),21,BLUE)
                for k,lab in enumerate(("LINKS WORK","MOBILE VIEW","BOOKING TEST")):
                    yy=375+k*66; d.ellipse((95,yy,130,yy+35),fill=(225,241,229),outline=GREEN,width=2)
                    d.line((103,yy+18,113,yy+27,124,yy+10),fill=GREEN,width=4); text(d,lab,(155,yy+7),16,INK)
                tag(d,"QUALITY BEFORE SEND",115,650,t,ORANGE); person(d,440,700,t,.66,index,BLUE)
            else:
                rounded(d,(60,285,480,590),(255,255,255),ORANGE,20,4); text(d,"HANDOVER",(105,315),21,ORANGE)
                d.rectangle((105,370,430,515),fill=(226,240,229),outline=GREEN,width=3)
                for yy in (405,445,485): d.line((130,yy,400,yy),fill=GREEN,width=5)
                d.ellipse((360,520,440,600),fill=(225,241,229),outline=GREEN,width=3)
                d.line((380,560,395,575,423,540),fill=GREEN,width=7)
                tag(d,"SHOW THE RESULT",155,635,t,GREEN); person(d,95,700,t,.66,index,BLUE)
        elif specific_visual == "feedback":
            text(d,"LISTEN. IMPROVE. REPEAT.",(34,190),20,INK); rounded(d,(52,280,488,550),(255,255,255),BLUE,24,4)
            rounded(d,(85,315,455,455),(231,241,234),GREEN,16,2); text(d,"MUCH EASIER NOW",(112,355),20,GREEN)
            for k in range(5):
                x=170+k*43; d.polygon([(x,480),(x+10,502),(x+33,502),(x+15,516),(x+21,540),(x,526),(x-21,540),(x-15,516),(x-33,502),(x-10,502)],fill=ORANGE,outline=INK)
            tag(d,"USE REAL FEEDBACK",150,620,t,BLUE); person(d,440,700,t,.66,index,BLUE)
        elif specific_visual == "process":
            text(d,"A SIMPLE REPEATABLE SYSTEM",(30,190),19,INK); steps=[("1","FIND",BLUE),("2","DELIVER",GREEN),("3","IMPROVE",ORANGE)]
            for k,(num,lab,col) in enumerate(steps):
                x=28+k*174; rounded(d,(x,330,x+150,545),(255,255,255),col,18,3)
                d.ellipse((x+48,365,x+102,419),fill=col,outline=INK,width=2); text(d,num,(x+67,378),22,(255,255,255)); text(d,lab,(x+20,455),15,INK)
                if k<2: d.line((x+150,438,x+171,438),fill=INK,width=5); d.polygon([(x+171,438),(x+160,429),(x+160,447)],fill=INK)
            tag(d,"REPEAT WHAT WORKS",145,610,t,GREEN); person(d,270,720,t,.58,index,BLUE)
        elif specific_visual == "validation":
            # Contrast empty praise with a real customer transaction.
            # Keep the centre band clear for the large, word-by-word captions.
            text(d,"PRAISE IS NOT PROOF",(34,190),21,(220,229,238))
            rounded(d,(35,255,245,420),(27,43,59),(104,126,148),18,3)
            text(d,"“GREAT IDEA!”",(62,282),20,(205,215,226))
            text(d,"“I WOULD USE IT.”",(62,330),16,(167,184,201))
            text(d,"$0",(142,365),31,(229,112,105))
            d.line((270,265,270,420),fill=(83,103,124),width=3)
            rounded(d,(295,255,505,420),(24,63,61),(82,176,139),18,3)
            text(d,"ORDER PAID",(325,282),18,(123,219,174))
            text(d,"+$100",(335,329),31,(242,248,244))
            d.ellipse((355,375,385,405),outline=(123,219,174),width=4)
            d.line((362,389,371,398,389,378),fill=(123,219,174),width=4)
            tag(d,"PAYMENT = EVIDENCE",125,585,t,GREEN)
            person(d,440,815,t,.48,index,BLUE)
        elif specific_visual == "problem":
            variant=(index + int(t/1.8))%3
            text(d,"START WITH A REAL PROBLEM",(34,190),20,INK)
            if variant==0:
                d.rectangle((0,580,SW,690),fill=(225,217,199)); rounded(d,(55,300,485,575),(255,255,255),ORANGE,20,4)
                d.rectangle((90,350,450,470),fill=(232,236,231),outline=INK,width=3); text(d,"LOCAL SHOP",(165,375),23,INK)
                d.rectangle((90,470,450,530),fill=(205,218,207)); tag(d,"FIX ONE THING FIRST",130,620,t,ORANGE)
            elif variant==1:
                rounded(d,(55,285,485,610),(255,255,255),RED,20,4); text(d,"MISSED BOOKINGS",(105,315),21,RED)
                for k,lab in enumerate(("MON  9:00  —  MISSED","TUE  11:30 —  MISSED","WED  14:00 —  MISSED")):
                    yy=380+k*65; rounded(d,(85,yy,455,yy+48),(250,235,232),RED,9,2); text(d,lab,(105,yy+13),13,INK)
                tag(d,"A PROBLEM PEOPLE FEEL",105,650,t,RED)
            else:
                rounded(d,(60,285,480,600),(255,255,255),ORANGE,20,4); text(d,"HARD TO FIND PRODUCTS",(90,315),18,INK)
                for k in range(3):
                    x=95+k*118; d.rectangle((x,375,x+82,490),fill=(231,235,228),outline=INK,width=2)
                    d.ellipse((x+18,390,x+64,438),fill=[BLUE,ORANGE,GREEN][k])
                    d.line((x+12,460,x+70,460),fill=INK,width=3)
                tag(d,"MAKE IT EASIER TO BUY",110,640,t,GREEN)
            person(d,440,710,t,.66,index,BLUE)
        elif specific_visual == "finance":
            draw_finance_scene(d,t,phrase,index,context)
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
            if shot%5==0:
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
            elif shot%5==1:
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
            elif shot%5==2:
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
            elif shot%5==3:
                # Consultant desk close-up: layered laptop, notebook and phone.
                d.ellipse((55,520,490,700),fill=(216,204,184))
                d.polygon([(65,355),(355,300),(405,515),(105,560)],fill=(39,53,66),outline=INK)
                d.polygon([(88,370),(337,330),(375,495),(125,525)],fill=(247,249,242),outline=BLUE)
                text(d,"CLIENT PLAN",(145,365),20,GREEN)
                for k in range(3):
                    d.line((145,420+k*30,330-(k%2)*45,420+k*30),fill=(160,175,164),width=4)
                d.rounded_rectangle((390,400,485,585),radius=14,fill=(38,49,60),outline=INK,width=4)
                d.rounded_rectangle((400,420,475,560),radius=8,fill=(245,248,241))
                tag(d,"PREPARE THE MEETING",115,650,t,ORANGE)
                person(d,105,690,t,.78,index,BLUE)
            else:
                # A service hand-off shown as a physical delivery, not another browser card.
                d.rectangle((0,575,SW,700),fill=(220,211,194))
                d.polygon([(85,350),(330,315),(360,535),(105,565)],fill=(229,187,133),outline=INK)
                d.line((105,390,340,370),fill=(255,244,220),width=5)
                d.line((220,360,235,550),fill=INK,width=3)
                rounded(d,(345,325,500,500),(255,253,247),GREEN,18,3)
                text(d,"DONE",(382,365),25,GREEN)
                d.line((375,435,400,460,465,400),fill=GREEN,width=8)
                tag(d,"RESULT DELIVERED",140,635,t,GREEN)
                person(d,440,690,t,.76,index,BLUE)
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
        # Render the soft light field at half resolution, blur there, then
        # upscale. This keeps the cinematic glow without multiplying per-frame
        # Gaussian-blur cost across a full 1080x1920 sequence.
        glow=Image.new("RGBA",(SW,SH),(0,0,0,0)); gd=ImageDraw.Draw(glow)
        gx=int((SW*.22)+(SW*.56)*(0.5+0.5*math.sin(t*.42+index)))
        gd.ellipse((gx-265,105,gx+265,665),fill=(255,250,231,34))
        glow=glow.filter(ImageFilter.GaussianBlur(17))
        glow=glow.resize(im.size,Image.Resampling.BICUBIC)
        im=Image.alpha_composite(im.convert("RGBA"),glow).convert("RGB"); d=HiResDraw(im)
        # Recessed edge frame and a moving foreground accent establish three
        # planes: environment, illustrated action and foreground.
        d.rounded_rectangle((9,9,SW-9,SH-9),radius=24,outline=(224,214,193),width=2)
        sweep_x=int((t*92+index*71)%(SW+110))-55
        d.ellipse((sweep_x,205,sweep_x+22,227),fill=(245,171,76))
        d.ellipse((SW-sweep_x-28,610,SW-sweep_x-8,630),fill=(76,139,184))
        # A foreground kinetic object sweeps across the shot to create depth and motion.
        if shot in (1,4):
            x=int((t*125+index*47)%(SW+90))-45
            d.ellipse((x,190,x+34,224),fill=ORANGE,outline=INK,width=2)
        # Narrative chapter marker: the viewer always knows where the explanation is.
        role_colors={"HOOK":ORANGE,"CONTEXT":BLUE,"CONCEPT":GREEN,"EXAMPLE":ORANGE,
                     "MECHANISM":BLUE,"EXPLANATION":GREEN,"CONSEQUENCE":RED,"REMEMBER THIS":GREEN,
                     "CALL TO ACTION":ORANGE}
        role_color=role_colors.get(kind,GREEN)
        text(d,"WEALTH FACTORY",(26,22),13,(225,225,220))
        d.rectangle((26,52,514,59),fill=(220,222,213))
        d.rectangle((26,52,26+int(488*index/max(total,1)),59),fill=role_color)
        # Five chapter ticks make the progression visible without a cluttered timeline.
        for mark in (0.18,0.38,0.70,0.88):
            mx=26+int(488*mark)
            d.line((mx,48,mx,64),fill=(120,125,115),width=2)
        # Finance scenes already carry a dedicated semantic heading inside their data panel.
        # Do not paint the spoken sentence over it: that second layer caused the ghost/double-title effect.
        if specific_visual != "finance" and kind != "CALL TO ACTION":
            # Wrap spoken-beat headings into two safe lines instead of clipping them.
            header_words=scene_label.split()
            header_lines=[]; header_size=17
            # Fit the complete short headline into at most two lines using measured
            # pixel widths. Never append an ellipsis that hides missing words.
            while header_size >= 12:
                header_lines=[]; current=""
                for word in header_words:
                    candidate=(current+" "+word).strip()
                    if d.textbbox((0,0),candidate,font=font(header_size,True))[2] <= 475:
                        current=candidate
                    else:
                        if current: header_lines.append(current)
                        current=word
                if current: header_lines.append(current)
                if len(header_lines) <= 2:
                    break
                header_size -= 1
            if len(header_lines) > 2:
                # Defensive fallback for unusually long unbroken words.
                header_lines=[header_words[0][:22]]
                header_size=12
            for line_no,line in enumerate(header_lines):
                text(d,line,(27,91+line_no*max(20,header_size+7)),header_size,(245,244,235))
            # The opening hook should feel like a natural opening, not a production label.
            # Keep chapter labels for the other beats, but never print the word "HOOK".
            # Do not print editorial chapter labels (CONTEXT, EXAMPLE, CONCEPT, etc.).
            # The narration and scene-specific headline carry the explanation.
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
