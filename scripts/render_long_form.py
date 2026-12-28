#!/usr/bin/env python3
"""Punchy chapter-based 16:9 French renderer for Wealth Factory."""
from __future__ import annotations
import argparse, asyncio, json, os, re, shutil, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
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

def performance_for(text, base_rate="+10%", base_pitch="+2Hz"):
    """Expressive but intelligible French delivery by rhetorical intent."""
    count = len(words(text))
    lower = text.lower()
    if "?" in text: return "+7%", "+5Hz"
    if "!" in text or any(term in lower for term in ("attention", "pourtant", "résultat", "erreur", "jamais", "immédiatement", "voici")): return "+17%", "+4Hz"
    if count > 25: return "+5%", "+1Hz"
    if count < 8: return "+13%", "+3Hz"
    if any(term in lower for term in ("premièrement", "deuxièmement", "en revanche", "par exemple")): return "+8%", "+2Hz"
    return base_rate, base_pitch


def split_performance_beats(text):
    """Split long sentences into short, readable editorial beats."""
    beats = []
    max_words = 18
    for sentence in split_sentences(text):
        if len(words(sentence)) <= 22:
            beats.append(sentence)
            continue
        # Split at natural pauses first, then hard-wrap any unusually long clause.
        clauses = re.split(r"(?<=[,;:])\\s+|\\s+[—–]\\s+", sentence)
        current = []
        for clause in clauses:
            clause_words = clause.split()
            while clause_words:
                room = max_words - len(current)
                if room <= 0:
                    beats.append(" ".join(current))
                    current = []
                    room = max_words
                take = min(room, len(clause_words))
                current.extend(clause_words[:take])
                clause_words = clause_words[take:]
                if clause_words:
                    beats.append(" ".join(current))
                    current = []
        if current:
            beats.append(" ".join(current))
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

def fitted_lines(draw, text, max_width, max_height, start=64, minimum=30, spacing=1.2):
    for size in range(start, minimum - 1, -2):
        f = font(size, True); lines = wrap_text(draw, text, f, max_width)
        if len(lines) * int(size * spacing) <= max_height:
            return f, lines, int(size * spacing)
    f = font(minimum, True)
    return f, wrap_text(draw, text, f, max_width)[:max(1, max_height // int(minimum*spacing))], int(minimum*spacing)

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
        d.text((1480, 815), keyword[:13], font=font(31, True), fill=accent)
    else:
        d.rectangle((0, 190, 580, 1080), fill=(12, 27, 47))
        d.text((78, 245), "DÉCRYPTAGE", font=font(24, True), fill=accent)
        d.text((78, 325), keyword, font=font(49, True), fill=GOLD)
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

def make_srt(text, duration, target):
    tokens=words(text)
    groups=[" ".join(tokens[i:i+7]) for i in range(0,len(tokens),7)]
    def stamp(t):
        ms=int(round(t*1000)); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); sec,ms=divmod(ms,1000)
        return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"
    total=max(1,len(tokens)); cursor=0.0; blocks=[]
    for n,group in enumerate(groups,1):
        end=duration*min(total,n*7)/total
        blocks.append(f"{n}\\n{stamp(cursor)} --> {stamp(end)}\\n{group}")
        cursor=end
    Path(target).write_text("\\n\\n".join(blocks)+"\\n",encoding="utf-8")

def make_timed_srt(entries, target):
    def stamp(t):
        ms=int(round(t*1000)); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); sec,ms=divmod(ms,1000)
        return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"
    cursor=0.0; blocks=[]; number=0
    for text, seconds in entries:
        tokens=words(text)
        chunks=[" ".join(tokens[i:i+10]) for i in range(0,len(tokens),10)] or [text]
        count=sum(max(1,len(words(chunk))) for chunk in chunks)
        for chunk in chunks:
            number+=1
            span=seconds*max(1,len(words(chunk)))/count
            blocks.append(f"{number}\\n{stamp(cursor)} --> {stamp(cursor+span)}\\n{chunk}")
            cursor+=span
    Path(target).write_text("\\n\\n".join(blocks)+"\\n",encoding="utf-8")

def run(cmd):
    subprocess.run(cmd, check=True)

def probe_duration(path):
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","json",str(path)],text=True))
    return float(data["format"]["duration"])

async def tts(text, path, voice, rate, pitch):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(path))

def video_clip(image_path, duration, output, index):
    direction=1 if index%2==0 else -1
    x_expr="iw/2-(iw/zoom/2)" if direction==1 else "iw/2-(iw/zoom/2)+((iw-iw/zoom)/4)"
    z="min(zoom+0.0012,1.12)"
    vf=(f"zoompan=z='{z}':x='{x_expr}':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps=30,"
        f"eq=contrast=1.08:saturation=1.12,format=yuv420p")
    run(["ffmpeg","-y","-hide_banner","-loglevel","error","-loop","1","-framerate","30","-i",str(image_path),
         "-t",f"{duration:.3f}","-vf",vf,"-an","-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p",str(output)])

def add_audio_and_fx(video_path, narration_path, output, chapter_start=False):
    # Synthesized original impact + short noise whoosh; no copyrighted sound library.
    fx_filter="anoisesrc=color=white:duration=0.55:amplitude=0.18,highpass=f=500,lowpass=f=7000,afade=t=out:st=0.18:d=0.37,volume=0.75[whoosh];sine=frequency=72:duration=0.32:sample_rate=48000,afade=t=out:st=0.05:d=0.27,volume=0.9[hit];[whoosh][hit]amix=inputs=2:duration=longest[sfx]"
    if chapter_start:
        run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(narration_path),"-f","lavfi","-i",fx_filter,
             "-filter_complex","[0:a]highpass=f=75,acompressor=threshold=-18dB:ratio=3:attack=8:release=90:makeup=4,loudnorm=I=-14:TP=-1.5:LRA=7[voice];[voice][sfx]amix=inputs=2:duration=first:dropout_transition=0[out]",
             "-map","0:v","-map","[out]","-c:v","copy","-c:a","aac","-b:a","224k","-ar","48000","-shortest",str(output)])
    else:
        run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(narration_path),"-i",str(video_path),
             "-filter_complex","[0:a]highpass=f=75,acompressor=threshold=-18dB:ratio=3:attack=8:release=90:makeup=4,loudnorm=I=-12.5:TP=-1.2:LRA=7[a]",
             "-map","1:v","-map","[a]","-c:v","copy","-c:a","aac","-b:a","224k","-ar","48000","-shortest",str(output)])

def render(item, index):
    validate_item(item); OUT.mkdir(parents=True, exist_ok=True)
    folder=OUT/f"video-{index:02d}"
    if folder.exists(): shutil.rmtree(folder)
    folder.mkdir(parents=True)
    voice=os.environ.get("CLIPO_VOICE_ID","fr-FR-RemyMultilingualNeural")
    rate=os.environ.get("CLIPO_VOICE_RATE","+12%")
    pitch=os.environ.get("CLIPO_VOICE_PITCH","+2Hz")
    chapters=split_chapters(item["script"], item.get("chapter_titles"))
    parts=[]
    subtitle_entries=[]
    narration_text=item["hook"].strip()
    intro_audio=folder/"intro.mp3"
    intro_rate, intro_pitch = performance_for(narration_text, rate, pitch)
    asyncio.run(tts(narration_text,intro_audio,voice,intro_rate,intro_pitch))
    parts.append(("speech",narration_text,intro_audio,None))
    subtitle_entries.append((narration_text,probe_duration(intro_audio)))
    scene_index=0
    for ci,chapter in enumerate(chapters,1):
        card=folder/f"chapter-{ci:02d}.png"; draw_chapter_card(card,chapter["title"],ci,len(chapters))
        card_video=folder/f"chapter-{ci:02d}.mp4"; video_clip(card,3.2,card_video,scene_index); scene_index+=1
        parts.append(("card",chapter["title"],None,card_video))
        for paragraph in chapter["paragraphs"]:
            for sentence in split_sentences(paragraph):
                audio=folder/f"speech-{scene_index:03d}.mp3"
                scene_rate, scene_pitch = performance_for(sentence, rate, pitch)
                asyncio.run(tts(sentence,audio,voice,scene_rate,scene_pitch))
                still=folder/f"scene-{scene_index:03d}.png"
                draw_scene(still,sentence,scene_index,1000,item.get("series","WEALTH FACTORY"),chapter["title"])
                dur=probe_duration(audio)
                clip=folder/f"scene-{scene_index:03d}.mp4"; video_clip(still,dur,clip,scene_index)
                parts.append(("speech",sentence,audio,clip)); subtitle_entries.append((sentence,dur)); scene_index+=1
    outro=folder/"outro.mp3"
    outro_text = item["cta"].strip()
    outro_rate, outro_pitch = performance_for(outro_text, rate, pitch)
    asyncio.run(tts(outro_text,outro,voice,outro_rate,outro_pitch))
    parts.append(("speech",item["cta"].strip(),outro,None))
    subtitle_entries.append((item["cta"].strip(),probe_duration(outro)))
    # Every segment carries its own audio; chapter cards get an original impact/whoosh transition.
    final_entries=[]
    for pi,(kind,label,audio,clip) in enumerate(parts):
        if kind=="card":
            silent=clip
            sfx=folder/f"chapter-sfx-{pi:03d}.mp4"
            # short synthesized transition layered over the chapter card
            whoosh = AUDIO_LIBRARY / "transition-whoosh.wav"
            impact = AUDIO_LIBRARY / "impact-deep.wav"
            sting = AUDIO_LIBRARY / "chapter-sting.wav"
            run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(silent),
                 "-i",str(whoosh),"-i",str(impact),"-i",str(sting),
                 "-filter_complex","[1:a]afade=t=out:st=0.18:d=0.85,volume=0.78[w];[2:a]afade=t=out:st=0.08:d=0.58,volume=0.82[h];[3:a]afade=t=out:st=0.35:d=0.55,volume=0.34[t];[w][h][t]amix=inputs=3:duration=longest,apad=pad_dur=2.1[s]",
                 "-map","0:v","-map","[s]","-c:v","copy","-c:a","aac","-b:a","160k","-shortest",str(sfx)])
            final_entries.append(sfx)
        else:
            if clip is None:
                still=folder/f"end-{pi:03d}.png"; draw_scene(still,label,scene_index,1000,item.get("series","WEALTH FACTORY"),"CONCLUSION")
                dur=probe_duration(audio); clip=folder/f"end-{pi:03d}.mp4"; video_clip(still,dur,clip,scene_index)
            mux=folder/f"mux-{pi:03d}.mp4"
            # Add restrained editorial accents every third spoken beat, not on every sentence.
            if pi % 3 == 1:
                whoosh = AUDIO_LIBRARY / "transition-whoosh.wav"
                impact = AUDIO_LIBRARY / "impact-deep.wav"
                run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(clip),"-i",str(audio),
                     "-i",str(whoosh),"-i",str(impact),
                     "-filter_complex","[1:a]highpass=f=75,acompressor=threshold=-18dB:ratio=3:attack=8:release=90:makeup=4,loudnorm=I=-14:TP=-1.5:LRA=7[v];[2:a]afade=t=out:st=0.10:d=0.75,volume=0.22[w];[3:a]afade=t=out:st=0.04:d=0.48,volume=0.28[h];[v][w][h]amix=inputs=3:duration=first:dropout_transition=0[out]",
                     "-map","0:v","-map","[out]","-c:v","copy","-c:a","aac","-b:a","224k","-ar","48000","-shortest",str(mux)])
            else:
                run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(clip),"-i",str(audio),
                     "-filter_complex","[1:a]highpass=f=75,acompressor=threshold=-18dB:ratio=3:attack=8:release=90:makeup=4,loudnorm=I=-14:TP=-1.5:LRA=7[a]",
                     "-map","0:v","-map","[a]","-c:v","copy","-c:a","aac","-b:a","224k","-ar","48000","-shortest",str(mux)])
            final_entries.append(mux)
    concat=folder/"concat.txt"
    concat.write_text("".join(f"file '{p.resolve()}'\n" for p in final_entries),encoding="utf-8")
    dry_video=folder/"clipo-video-dry.mp4"
    video=folder/"clipo-video.mp4"
    run(["ffmpeg","-y","-hide_banner","-loglevel","error","-f","concat","-safe","0","-i",str(concat),
         "-c","copy","-movflags","+faststart",str(dry_video)])
    # Add a continuous original ambient bed after assembly; keep narration clearly in front.
    bed=AUDIO_LIBRARY/"music-finance-dynamic.wav"
    run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(dry_video),
         "-stream_loop","-1","-i",str(bed),
         "-filter_complex","[1:a]volume=0.38[bed];[bed][0:a]sidechaincompress=threshold=0.025:ratio=5:attack=25:release=420:makeup=1[ducked];[0:a][ducked]amix=inputs=2:duration=first:dropout_transition=2:weights='1 0.42':normalize=0[a]",
         "-map","0:v","-map","[a]","-c:v","copy","-c:a","aac","-b:a","224k","-ar","48000","-shortest","-movflags","+faststart",str(video)])
    duration=probe_duration(video)
    if not 300 <= duration <= 600: raise ValueError(f"Durée finale hors cible : {duration:.1f}s.")
    thumb=folder/"thumbnail.jpg"; draw_chapter_card(thumb,item["title"],1,1)
    with Image.open(thumb) as image: image.resize((1280,720),Image.Resampling.LANCZOS).save(thumb,quality=94)
    # Align subtitles to the real duration of each generated voice segment.
    make_timed_srt(subtitle_entries, folder/"subtitles.srt")
    metadata={"title":item["title"],"description":item.get("description",""),"format":"Native 16:9 chapter-based editorial video",
      "resolution":"1920x1080","aspect_ratio":"16:9","fps":30,"duration_seconds":round(duration,2),
      "voice":voice,"voice_rate":rate,"voice_pitch":pitch,"audio_mix":"voice target -14 LUFS; original synthesized chapter whoosh, sub impact and tonal sting; restrained whoosh/impact accents on selected narration cuts",
      "chapters":[c["title"] for c in chapters],"chapter_count":3,"visual_method":"responsive typography, frequent sentence cuts, animated camera moves, chapter title cards, approved Student Hustler mascot overlays using official poses",
      "mascot":"Student Hustler; official HD sprites preferred with legacy pose fallback; identity preserved",
      "publication":"draft release only; never uploaded to YouTube by this workflow."}
    (folder/"metadata.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf-8")
    (folder/"credits.txt").write_text("Visuels : compositions graphiques originales générées par Clipo.\nVoix : Edge TTS.\nEffets : bruitages synthétiques originaux générés par FFmpeg.\n",encoding="utf-8")
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_name,width,height,sample_rate","-of","json",str(video)],text=True))
    streams=probe.get("streams",[]); v=next((x for x in streams if x.get("codec_name")=="h264"),None); a=next((x for x in streams if x.get("codec_name")=="aac"),None)
    if not v or (v.get("width"),v.get("height"))!=(1920,1080) or not a or a.get("sample_rate")!="48000":
        raise ValueError("Contrôle final du master refusé.")
    return {"title":item["title"],"folder":folder.name,"duration_seconds":round(duration,2),"resolution":"1920x1080","chapters":len(chapters)}

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--input",default=os.environ.get("LONG_FORM_JSON","")); args=parser.parse_args()
    if args.input.strip(): batch=json.loads(args.input)
    else:
        default=ROOT/"briefs"/"default_long_form_fr.json"
        if not default.is_file(): raise SystemExit("Brief par défaut introuvable.")
        batch=json.loads(default.read_text(encoding="utf-8"))
    if not isinstance(batch,list) or not 1<=len(batch)<=2: raise SystemExit("Le lot doit contenir 1 ou 2 vidéos longues.")
    results=[render(item,i) for i,item in enumerate(batch,1)]
    (OUT/"index.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(results,ensure_ascii=False,indent=2))

if __name__=="__main__": main()
