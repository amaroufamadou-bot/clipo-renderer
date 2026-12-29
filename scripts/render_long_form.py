#!/usr/bin/env python3
"""Punchy chapter-based 16:9 French renderer for Wealth Factory."""
from __future__ import annotations
import argparse, asyncio, json, os, re, shutil, subprocess, wave, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import motion_scene
OUT = ROOT / "long-form-output"
AUDIO_LIBRARY = ROOT / "assets" / "audio" / "generated"
W, H = 1920, 1080
NAVY, PANEL = (7, 15, 30), (18, 35, 59)
WHITE, MUTED = (248, 250, 255), (170, 190, 215)
ORANGE, BLUE, GOLD, RED = (255, 139, 38), (54, 166, 244), (255, 205, 76), (244, 76, 82)
CHAPTER_NAMES = ["LE VRAI PROBLÈME", "REPRENDRE LE CONTRÔLE", "LES CHIFFRES À SURVEILLER",
                 "LA MÉTHODE CONCRÈTE", "PASSER À L’ACTION", "CE QU’IL FAUT RETENIR"]

def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)

def words(text):
    return re.findall(r"\b[\wÀ-ÿ'-]+\b", text or "")

def split_sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]

def performance_for(text, base_rate="-3%", base_pitch="+0Hz"):
    """Calmer French delivery: intelligibility first, restrained emphasis only."""
    count = len(words(text))
    lower = text.lower()
    if "?" in text: return "-4%", "+1Hz"
    if "!" in text or any(term in lower for term in ("attention", "pourtant", "résultat", "erreur", "jamais", "immédiatement", "voici")): return "-1%", "+1Hz"
    if count > 18: return "-5%", "+0Hz"
    if count < 8: return "-2%", "+0Hz"
    if any(term in lower for term in ("premièrement", "deuxièmement", "en revanche", "par exemple")): return "-3%", "+0Hz"
    return base_rate, base_pitch


def split_performance_beats(text):
    """Split at natural punctuation where possible, preserving every spoken word and pause."""
    beats=[]
    for sentence in split_sentences(text):
        remaining=sentence.split()
        while len(remaining)>18:
            cut=18
            # Prefer a natural pause in the final third without exceeding eighteen words.
            for i in range(17,11,-1):
                if remaining[i].endswith((",", ";", ":", "—", "–")):
                    cut=i+1
                    break
            beats.append(" ".join(remaining[:cut]))
            remaining=remaining[cut:]
        if remaining:
            beats.append(" ".join(remaining))
    return beats

def split_chapters(script, titles=None):
    paragraphs = [p.strip() for p in script.split("\n") if p.strip()]
    if len(paragraphs) < 4:
        sentences = split_sentences(script)
        size = max(1, (len(sentences) + 4) // 5)
        paragraphs = [" ".join(sentences[i:i+size]) for i in range(0, len(sentences), size)]
    # This format is deliberately structured in exactly three editorial acts.
    count = 3
    buckets = [[] for _ in range(count)]
    total = sum(len(words(p)) for p in paragraphs)
    target = total / count
    idx, running = 0, 0
    for p in paragraphs:
        if idx < count - 1 and running >= target * (idx + 1):
            idx += 1
        buckets[idx].append(p)
        running += len(words(p))
    titles = titles or CHAPTER_NAMES
    if len(titles) != 3:
        titles = ["LE CONSTAT : CE QUI SE PASSE VRAIMENT",
                  "LE DÉCRYPTAGE : CE QUI CHANGE TOUT",
                  "LE PLAN : COMMENT PASSER À L’ACTION"]
    return [{"title": titles[i], "paragraphs": b}
            for i, b in enumerate(buckets) if b]

def make_scenes(item):
    return [s for p in item["script"].split("\n") if p.strip() for s in split_sentences(p)]

def validate_item(item):
    if not isinstance(item, dict):
        raise ValueError("Chaque vidéo doit être un objet JSON.")
    for key in ("title", "hook", "script", "cta"):
        if not isinstance(item.get(key), str) or not item[key].strip():
            raise ValueError(f"Champ obligatoire absent ou vide : {key}")
    body = len(words(item["script"]))
    if body < 680 or body > 1350:
        raise ValueError(f"Le script doit contenir 680 à 1 350 mots (actuellement {body}).")
    if len(item["title"]) > 90 or len(item["hook"].split()) < 8:
        raise ValueError("Titre trop long ou accroche trop courte.")
    return len(words(item["hook"] + " " + item["script"] + " " + item["cta"]))

def wrap_text(draw, text, fnt, max_width):
    result, line = [], ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=fnt)[2] <= max_width:
            line = candidate
        else:
            if line: result.append(line)
            line = word
    if line: result.append(line)
    return result

def fitted_lines(draw, text, max_width, max_height, start=64, minimum=24, spacing=1.16):
    """Fit every spoken word; fail loudly rather than silently truncating captions."""
    for size in range(start, minimum - 1, -2):
        f=font(size,True); lines=wrap_text(draw,text,f,max_width)
        if lines and len(lines)*int(size*spacing)<=max_height:
            return f,lines,int(size*spacing)
    f=font(minimum,True); lines=wrap_text(draw,text,f,max_width)
    if not lines or len(lines)*int(minimum*spacing)>max_height:
        raise ValueError(f"Texte impossible à afficher sans coupure : {text[:100]}")
    return f,lines,int(minimum*spacing)

def mascot_asset(pose):
    """Prefer the approved HD Student Hustler sprites; retain legacy sprites as fallback."""
    hd = ROOT / "assets" / f"student-hustler-{pose}-hd.webp"
    legacy = ROOT / "assets" / f"student-hustler-{pose}.webp"
    return hd if hd.is_file() else (legacy if legacy.is_file() else None)


def paste_mascot(canvas, pose="standing", height=360, x=None, y=None):
    """Composite the real approved mascot without redrawing or altering its identity."""
    source = mascot_asset(pose)
    if source is None:
        return False
    with Image.open(source) as opened:
        sprite = opened.convert("RGBA")
    ratio = height / max(1, sprite.height)
    sprite = sprite.resize((max(1, int(sprite.width * ratio)), height), Image.Resampling.LANCZOS)
    if x is None:
        x = W - sprite.width - 54
    if y is None:
        y = H - height - 86
    alpha = sprite.getchannel("A")
    shadow = alpha.filter(ImageFilter.GaussianBlur(13)).point(lambda p: int(p * 0.62))
    shadow_layer = Image.new("RGBA", sprite.size, (0, 0, 0, 0))
    shadow_layer.putalpha(shadow)
    canvas_rgba = canvas.convert("RGBA")
    canvas_rgba.alpha_composite(shadow_layer, (x + 8, y + 10))
    canvas_rgba.alpha_composite(sprite, (x, y))
    canvas.paste(canvas_rgba.convert("RGB"))
    return True


def draw_finance_motif(draw, x, y, kind, accent):
    """Use symbolic, explicitly non-quantitative illustrations instead of fabricated metrics."""
    if kind in ("budget","dépense","argent","épargne","revenu","prix","coût"):
        for i in range(3):
            yy=y+i*28
            draw.rounded_rectangle((x+12,yy,x+142,yy+22),radius=10,fill=(32,55,82),outline=accent,width=2)
            draw.ellipse((x+22,yy+3,x+38,yy+19),outline=GOLD,width=2)
            draw.line((x+50,yy+11,x+124,yy+11),fill=WHITE,width=3)
    elif kind in ("investissement","action","bourse","placement","capital"):
        draw.line((x+4,y+150,x+4,y+8),fill=MUTED,width=3)
        draw.line((x+4,y+150,x+170,y+150),fill=MUTED,width=3)
        bars=[46,78,104,142]
        for i,h in enumerate(bars):
            bx=x+20+i*38
            draw.rounded_rectangle((bx,y+150-h,bx+22,y+150),radius=5,fill=accent)
        draw.line((x+25,y+92,x+75,y+70,x+112,y+82,x+160,y+24),fill=GOLD,width=6)
    else:
        draw.ellipse((x+24,y+18,x+150,y+144),outline=accent,width=8)
        draw.arc((x+24,y+18,x+150,y+144),start=205,end=330,fill=GOLD,width=12)
        draw.line((x+87,y+82,x+152,y+18),fill=WHITE,width=5)
        draw.polygon([(x+152,y+18),(x+130,y+23),(x+148,y+41)],fill=WHITE)

def draw_scene(path, text, index, total, series, chapter):
    im = Image.new("RGB", (W, H), NAVY); d = ImageDraw.Draw(im)
    accent = [ORANGE, BLUE, GOLD, RED][index % 4]
    # Strong editorial frame, safe margins, responsive typography.
    d.rectangle((0, 0, W, 18), fill=accent)
    d.text((76, 48), "WEALTH FACTORY", font=font(25, True), fill=GOLD)
    d.text((76, 91), chapter.upper()[:54], font=font(20, True), fill=MUTED)
    d.rounded_rectangle((76, 142, 1844, 151), radius=4, fill=(37, 54, 76))
    d.rounded_rectangle((76, 142, 76 + int(1768 * (index+1) / max(total,1)), 151), radius=4, fill=accent)
    clean = re.sub(r"[^A-Za-zÀ-ÿ0-9€% ]", " ", text)
    tokens = clean.split()
    keyword = max(tokens, key=len).upper()[:16] if tokens else "ARGENT"
    # Alternating layouts, no arbitrary fake financial figures.
    if index % 2 == 0:
        d.text((78, 225), f"{index+1:02d}", font=font(100, True), fill=accent)
        d.text((82, 355), "À RETENIR", font=font(24, True), fill=GOLD)
        f, lines, step = fitted_lines(d, text, 1230, 470, 58, 32, 1.2)
        y = 430
        for line in lines:
            d.text((82, y), line, font=f, fill=WHITE, stroke_width=0); y += step
        d.rounded_rectangle((1450, 780, 1830, 900), radius=22, fill=PANEL, outline=accent, width=4)
        d.text((1480, 798), keyword[:13], font=font(25, True), fill=accent)
        for bar_index, bar_height in enumerate((20, 34, 48, 62)):
            bx=1480+bar_index*72
            d.rounded_rectangle((bx, 886-bar_height, bx+38, 886), radius=5, fill=(accent if bar_index==3 else BLUE))
    else:
        d.rectangle((0, 190, 580, 1080), fill=(12, 27, 47))
        d.text((78, 245), "DÉCRYPTAGE", font=font(24, True), fill=accent)
        d.text((78, 325), keyword, font=font(49, True), fill=GOLD)
        motif_kind = next((w.lower() for w in tokens if w.lower() in ("budget","dépense","argent","épargne","revenu","prix","coût","investissement","action","bourse","placement","capital")), "décision")
        draw_finance_motif(d, 90, 420, motif_kind, accent)
        d.rounded_rectangle((660, 220, 1830, 900), radius=28, fill=PANEL, outline=(58, 87, 118), width=3)
        f, lines, step = fitted_lines(d, text, 760, 560, 56, 30, 1.2)
        y = 300
        for line in lines:
            d.text((730, y), line, font=f, fill=WHITE); y += step
    d.text((78, 1000), "BUSINESS • ARGENT • DÉCISIONS", font=font(18, True), fill=MUTED)
    d.text((1730, 1000), f"{index+1:02d}/{total:02d}", font=font(20, True), fill=GOLD)
    if index % 2 == 0:
        paste_mascot(im, ("standing", "pointing", "presenting")[index % 3], height=350, x=1510, y=650)
    else:
        paste_mascot(im, ("pointing", "presenting", "standing")[index % 3], height=315, x=82, y=650)
    im.save(path)

def draw_chapter_card(path, title, number, total):
    im=Image.new("RGB",(W,H),(4,8,19)); d=ImageDraw.Draw(im)
    accent=[ORANGE,BLUE,GOLD,RED][(number-1)%4]
    d.rectangle((0,0,W,18),fill=accent)
    d.ellipse((1390,-260,2140,490),outline=accent,width=9)
    d.ellipse((1510,-140,2020,370),outline=(55,75,105),width=3)
    d.polygon([(0,780),(W,540),(W,1080),(0,1080)],fill=(9,22,42))
    d.text((112,170),"WEALTH FACTORY  /  DOSSIER",font=font(24,True),fill=GOLD)
    d.rounded_rectangle((112,245,126,785),radius=6,fill=accent)
    f,lines,step=fitted_lines(d,title,1050,450,112,48,1.12)
    y=330
    for line in lines:
        d.text((174,y),line,font=f,fill=WHITE,stroke_width=1,stroke_fill=(4,8,19)); y+=step
    d.text((174,825),"LE DÉCRYPTAGE CONTINUE",font=font(22,True),fill=MUTED)
    d.text((1730,825),f"{number:02d} / {total:02d}",font=font(20,True),fill=accent)
    paste_mascot(im, "presenting", height=390)
    im.save(path)


def make_timed_srt(entries, target):
    """Empty text entries advance time over silent chapter cards without displaying captions."""
    def stamp(t):
        ms=int(round(t*1000)); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); sec,ms=divmod(ms,1000)
        return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"
    cursor=0.0; blocks=[]; number=0
    for text,seconds in entries:
        tokens=words(text)
        if not tokens:
            cursor+=seconds
            continue
        chunks=[" ".join(tokens[i:i+10]) for i in range(0,len(tokens),10)]
        total=len(tokens)
        for chunk in chunks:
            span=seconds*len(words(chunk))/total
            number+=1
            blocks.append(f"{number}\n{stamp(cursor)} --> {stamp(cursor+span)}\n{chunk}")
            cursor+=span
    Path(target).write_text("\n\n".join(blocks)+"\n",encoding="utf-8")

def run(cmd):
    subprocess.run(cmd, check=True)

def probe_duration(path):
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","json",str(path)],text=True))
    return float(data["format"]["duration"])

def validate_srt_file(path, media_duration):
    """Reject malformed, overlapping or out-of-range subtitle cues."""
    content=Path(path).read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError("Fichier SRT vide.")
    pattern=re.compile(r"(?m)^\d+\n(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})\n(.+?)(?=\n\n|\Z)",re.S)
    matches=list(pattern.finditer(content))
    if not matches:
        raise ValueError("Aucun sous-titre SRT valide.")
    def seconds(stamp):
        hh,mm,rest=stamp.split(":"); ss,ms=rest.split(",")
        return int(hh)*3600+int(mm)*60+int(ss)+int(ms)/1000
    previous_end=0.0
    for match in matches:
        start,end=seconds(match.group(1)),seconds(match.group(2))
        if start < previous_end-0.01 or end <= start or end > media_duration+0.15:
            raise ValueError(f"Chronologie SRT invalide : {match.group(0)[:80]}")
        if not match.group(3).strip():
            raise ValueError("Cue SRT vide.")
        previous_end=end
    return len(matches)

def speech_to_pcm(source,target,duration=None):
    af="highpass=f=75,acompressor=threshold=-20dB:ratio=2:attack=12:release=140:makeup=2"
    if duration is not None: af+=f",apad,atrim=duration={duration:.6f}"
    run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(source),
         "-af",af,"-ar","48000","-ac","2","-c:a","pcm_s16le",str(target)])

def card_to_pcm(whoosh,target,duration=3.2):
    """Audible but restrained transition sting; no silent chapter-card gaps."""
    run(["ffmpeg","-y","-hide_banner","-loglevel","error",
         "-f","lavfi","-i",f"anullsrc=r=48000:cl=stereo:d={duration}","-i",str(whoosh),
         "-filter_complex",f"[1:a]atrim=duration=0.95,afade=t=out:st=0.48:d=0.42,volume=0.72,adelay=70|70[fx];[0:a][fx]amix=inputs=2:duration=first:dropout_transition=0,atrim=duration={duration}[a]",
         "-map","[a]","-ar","48000","-ac","2","-c:a","pcm_s16le",str(target)])

def concatenate_pcm_wavs(sources,target):
    if not sources: raise ValueError("Aucun segment audio.")
    with wave.open(str(sources[0]),"rb") as first: params=first.getparams()
    if (params.nchannels,params.sampwidth,params.framerate)!=(2,2,48000):
        raise ValueError("Format PCM inattendu.")
    with wave.open(str(target),"wb") as out:
        out.setparams(params)
        for source in sources:
            with wave.open(str(source),"rb") as seg:
                p=seg.getparams()
                if (p.nchannels,p.sampwidth,p.framerate)!=(2,2,48000): raise ValueError(f"PCM incompatible: {source}")
                while True:
                    frames=seg.readframes(65536)
                    if not frames: break
                    out.writeframesraw(frames)
        out.writeframes(b"")

async def tts(text, path, voice, rate, pitch):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(path))

def video_clip(image_path, duration, output, index):
    """Animate each editorial frame with camera drift, moving light and progress rail."""
    direction=1 if index%2==0 else -1
    x_expr=("iw/2-(iw/zoom/2)+((iw-iw/zoom)*0.18)" if direction==1
            else "iw/2-(iw/zoom/2)+((iw-iw/zoom)*0.82)")
    z="min(zoom+0.00075,1.055)"
    vf=(f"zoompan=z='{z}':x='{x_expr}':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps=30,"
        f"drawbox=x='mod(t*620,2200)-220':y=0:w=110:h=1080:color=white@0.035:t=fill,"
        f"drawbox=x=76:y=1036:w='min(1768,1768*t/{max(duration,0.1):.4f})':h=5:color=0xFF8B26@0.92:t=fill,"
        f"eq=contrast=1.10:saturation=1.16,format=yuv420p")
    run(["ffmpeg","-y","-hide_banner","-loglevel","error","-loop","1","-framerate","30","-i",str(image_path),
         "-t",f"{duration:.3f}","-vf",vf,"-an","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(output)])


def should_add_transition_sfx(kind):
    """Only chapter title cards receive a transition cue; speech scenes stay clean."""
    return kind == "card"


def motion_landscape_clip(source, output):
    """Place an animated illustrated scene into a clean 16:9 composition."""
    graph=(
        "[0:v]split=2[bg][fg];"
        "[bg]scale=1920:1080:force_original_aspect_ratio=increase,"
        "crop=1920:1080,boxblur=32:18,eq=brightness=0.07:contrast=1.03:saturation=1.08[background];"
        "[fg]scale=608:1080:force_original_aspect_ratio=decrease,"
        "eq=brightness=0.03:contrast=1.04:saturation=1.06[foreground];"
        "[background][foreground]overlay=(W-w)/2:(H-h)/2,"
        "drawbox=x=654:y=0:w=612:h=1080:color=0xE2B864@0.48:t=3,format=yuv420p[out]"
    )
    run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(source),
         "-filter_complex",graph,"-map","[out]","-an","-c:v","libx264",
         "-preset","veryfast","-crf","18","-r","30","-pix_fmt","yuv420p",
         "-movflags","+faststart",str(output)])


def render(item,index):
    validate_item(item); OUT.mkdir(parents=True,exist_ok=True)
    motion_scene.ACTIVE_TIME_OFFSET=0.0
    motion_scene.LAST_SCENE_FRAME=None
    motion_scene.LAST_ACTIVE_SHOT=None
    motion_scene.ACTIVE_SCENE_INDEX=0
    folder=OUT/f"video-{index:02d}"
    if folder.exists(): shutil.rmtree(folder)
    folder.mkdir(parents=True)
    voice=os.environ.get("CLIPO_VOICE_ID","fr-FR-RemyMultilingualNeural")
    rate=os.environ.get("CLIPO_VOICE_RATE","-3%"); pitch=os.environ.get("CLIPO_VOICE_PITCH","+0Hz")
    chapters=split_chapters(item["script"],item.get("chapter_titles"))
    specs=[(item["hook"].strip(),"intro")]
    chapter_specs=[]
    scene_no=1
    for ci,chapter in enumerate(chapters,1):
        entries=[]
        for paragraph in chapter["paragraphs"]:
            for sentence in split_performance_beats(paragraph):
                label=f"speech-{scene_no:03d}"
                entries.append((sentence,label,scene_no))
                specs.append((sentence,label)); scene_no+=1
        chapter_specs.append((ci,chapter,entries))
    specs.append((item["cta"].strip(),"outro"))
    # Edge TTS is network-bound: bounded concurrency cuts waiting time without flooding it.
    asyncio.run(generate_tts_batch(specs,voice,rate,pitch,folder,concurrency=3))

    video_parts=[]; audio_parts=[]; subtitle_entries=[]
    total_visual_scenes=scene_no+1
    visual_context=item["title"]+" "+item["script"][:1800]
    def add_speech(text,label,chapter,number,scene_kind):
        audio=folder/f"{label}.mp3"; duration=probe_duration(audio)
        pcm=folder/f"{label}.wav"; speech_to_pcm(audio,pcm,duration)
        portrait_motion=folder/f"{label}-motion-portrait.mp4"
        motion_scene.render_motion_scene(portrait_motion,pcm,text,number,total_visual_scenes,
                                         duration,scene_kind,context=visual_context)
        clip=folder/f"{label}.mp4"
        motion_landscape_clip(portrait_motion,clip)
        clip_duration=probe_duration(clip)
        if abs(clip_duration-duration)>0.02:
            aligned_pcm=folder/f"{label}-aligned.wav"
            speech_to_pcm(audio,aligned_pcm,clip_duration)
            pcm=aligned_pcm
        video_parts.append(clip); audio_parts.append(pcm)
        subtitle_entries.append((text,clip_duration))
    add_speech(item["hook"].strip(),"intro","INTRODUCTION",0,"HOOK")
    for ci,chapter,entries in chapter_specs:
        card=folder/f"chapter-{ci:02d}.png"
        draw_chapter_card(card,chapter["title"],ci,len(chapters))
        clip=folder/f"chapter-{ci:02d}.mp4"; video_clip(card,3.2,clip,ci)
        pcm=folder/f"chapter-{ci:02d}.wav"
        card_to_pcm(AUDIO_LIBRARY/"transition-whoosh.wav",pcm,3.2)
        video_parts.append(clip); audio_parts.append(pcm); subtitle_entries.append(("",3.2))
        for text,label,number in entries:
            add_speech(text,label,chapter["title"],number,"EXPLICATION")
    add_speech(item["cta"].strip(),"outro","CONCLUSION",scene_no,"CALL TO ACTION")

    # Silent video segments are concatenated independently; all speech is decoded to
    # 48 kHz stereo PCM, concatenated without AAC padding, then encoded to AAC once.
    concat=folder/"video-concat.txt"
    concat.write_text("".join(f"file '{p.resolve()}'\n" for p in video_parts),encoding="utf-8")
    silent=folder/"video-silent.mp4"
    run(["ffmpeg","-y","-hide_banner","-loglevel","error","-f","concat","-safe","0","-i",str(concat),
         "-an","-c:v","copy","-movflags","+faststart",str(silent)])
    timeline=folder/"audio-timeline.wav"; concatenate_pcm_wavs(audio_parts,timeline)
    video=folder/"clipo-video.mp4"
    run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(silent),"-i",str(timeline),
         "-filter_complex","[1:a]loudnorm=I=-16:TP=-1.5:LRA=7[a]",
         "-map","0:v","-map","[a]","-c:v","copy","-c:a","aac","-b:a","192k","-ar","48000",
         "-shortest","-movflags","+faststart",str(video)])
    duration=probe_duration(video)
    if not 300<=duration<=600: raise ValueError(f"Durée finale hors cible : {duration:.1f}s.")
    thumb=folder/"thumbnail.jpg"; draw_chapter_card(thumb,item["title"],1,1)
    with Image.open(thumb) as im: im.resize((1280,720),Image.Resampling.LANCZOS).save(thumb,quality=94)
    make_timed_srt(subtitle_entries,folder/"subtitles.srt")
    subtitle_count=validate_srt_file(folder/"subtitles.srt",duration)
    metadata={"title":item["title"],"description":item.get("description",""),
      "format":"Native 16:9 chapter-based editorial video","resolution":"1920x1080","aspect_ratio":"16:9",
      "fps":30,"duration_seconds":round(duration,2),"voice":voice,"voice_rate":rate,"voice_pitch":pitch,
      "audio_mix":"continuous 48 kHz stereo PCM timeline; one final AAC encode; slower narration; audible chapter transition sting; no continuous ticking or ambience",
      "chapters":[c["title"] for c in chapters],"chapter_count":3,"subtitle_cues":subtitle_count,
      "visual_method":"full-frame animated illustrated scenes with topic-specific cutaways, moving props, speech-reactive approved mascot, eased scene changes, 16:9 cinematic side-fill and chapter cards",
      "mascot":"Student Hustler; official HD sprites preferred with legacy pose fallback",
      "publication":"draft release only; never uploaded to YouTube by this workflow."}
    (folder/"metadata.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf-8")
    (folder/"credits.txt").write_text("Visuels : compositions graphiques originales générées par Clipo.\nVoix : Edge TTS.\nMusique : aucune musique de fond dans ce master de diagnostic.\nEffets : un whoosh court et audible aux changements de chapitre uniquement.\n",encoding="utf-8")
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_type,codec_name,width,height,sample_rate,duration","-of","json",str(video)],text=True))
    streams=probe.get("streams",[])
    v=next((x for x in streams if x.get("codec_name")=="h264"),None)
    aud=next((x for x in streams if x.get("codec_name")=="aac"),None)
    if not v or (v.get("width"),v.get("height"))!=(1920,1080) or not aud or aud.get("sample_rate")!="48000":
        raise ValueError("Contrôle final du master refusé.")
    if v.get("duration") and aud.get("duration") and abs(float(v["duration"])-float(aud["duration"]))>0.15:
        raise ValueError("Décalage entre la durée des flux audio et vidéo.")
    if abs(sum(sec for _,sec in subtitle_entries)-duration)>1.0:
        raise ValueError("Durée des sous-titres incohérente avec le master.")
    return {"title":item["title"],"folder":folder.name,"duration_seconds":round(duration,2),
            "resolution":"1920x1080","chapters":len(chapters),"audio":"PCM continu / AAC encodé une seule fois"}

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--input",default=os.environ.get("LONG_FORM_JSON","")); args=parser.parse_args()
    if args.input.strip(): batch=json.loads(args.input)
    else:
        default=ROOT/"briefs"/"default_long_form_fr.json"
        if not default.is_file(): raise SystemExit("Brief par défaut introuvable.")
        batch=json.loads(default.read_text(encoding="utf-8"))
    if not isinstance(batch,list) or not 1<=len(batch)<=2: raise SystemExit("Le lot doit contenir 1 ou 2 vidéos longues.")
    print("Optimisation active : rendu basse résolution interne, sortie 16:9.", flush=True)
    results=[render(item,i) for i,item in enumerate(batch,1)]
    (OUT/"index.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(results,ensure_ascii=False,indent=2))

async def generate_tts_batch(specs, voice, base_rate, base_pitch, folder, concurrency=3):
    """Generate narration concurrently with a small cap to reduce cloud-render time safely."""
    semaphore=asyncio.Semaphore(concurrency)
    async def one(spec):
        text,label=spec
        rate,pitch=performance_for(text,base_rate,base_pitch)
        async with semaphore:
            await tts(text,folder/f"{label}.mp3",voice,rate,pitch)
    await asyncio.gather(*(one(spec) for spec in specs))

if __name__=="__main__":
    main()
