#!/usr/bin/env python3
"""Render a continuous 2D cartoon story for preschool audiences."""
from __future__ import annotations
import argparse, json, math, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 720, 1280
FPS = 24
BG = {"meadow": (158, 220, 239), "sunset": (255, 190, 145)}

def font(size: int):
    for candidate in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                     "/Library/Fonts/Arial.ttf", "C:/Windows/Fonts/arial.ttf"):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()

def smooth(t: float) -> float:
    return t*t*(3-2*t)

def draw_character(draw, name, animal, color, x, y, t, scale=1.0, action="idle"):
    """Reusable cartoon actor with continuous bobbing, blinking and mouth motion."""
    c = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
    phase = t * (7.5 if action in ("run", "dance") else 3.2)
    bob = math.sin(phase) * (25 if action in ("jump", "dance") else 13 if action in ("run", "walk") else 5)
    if action == "jump":
        bob -= abs(math.sin(t * 2.1)) * 65
    cx, cy = int(x), int(y + bob)
    r = int(112 * scale)
    # soft shadow
    draw.ellipse((cx-r*.8, cy+r*1.25, cx+r*.8, cy+r*1.48), fill=(91,150,111))
    # Animated limbs: arm and leg cycles respond to the selected action.
    swing = math.sin(phase) * (38 if action in ("walk", "run", "dance") else 8)
    if action == "wave":
        draw.line((cx+int(r*.55),cy+int(r*.35),cx+int(r*.95),cy-int(r*.55)-int(abs(math.sin(t*5))*18)),fill=(95,73,55),width=17)
    else:
        draw.line((cx-int(r*.52),cy+int(r*.38),cx-int(r*.9),cy+int(r*.55)+int(swing)),fill=(95,73,55),width=17)
        draw.line((cx+int(r*.52),cy+int(r*.38),cx+int(r*.9),cy+int(r*.55)-int(swing)),fill=(95,73,55),width=17)
    leg = int(math.sin(phase) * (25 if action in ("walk","run","dance") else 5))
    draw.line((cx-int(r*.25),cy+int(r*1.05),cx-int(r*.34)+leg,cy+int(r*1.42)),fill=(95,73,55),width=19)
    draw.line((cx+int(r*.25),cy+int(r*1.05),cx+int(r*.34)-leg,cy+int(r*1.42)),fill=(95,73,55),width=19)
    # body and head
    draw.ellipse((cx-r*.72, cy-r*.05, cx+r*.72, cy+r*1.35), fill=c, outline=(95,73,55), width=5)
    if animal == "lion":
        draw.ellipse((cx-r*1.02, cy-r*1.18, cx+r*1.02, cy+r*.75), fill=(183,111,42), outline=(95,73,55), width=5)
        head=(cx-r*.76,cy-r*.98,cx+r*.76,cy+r*.62)
        draw.ellipse(head, fill=c, outline=(95,73,55), width=4)
        draw.ellipse((cx-r*.78,cy-r*1.0,cx-r*.36,cy-r*.60),fill=c)
        draw.ellipse((cx+r*.36,cy-r*1.0,cx+r*.78,cy-r*.60),fill=c)
    else:
        draw.ellipse((cx-r*.68,cy-r*1.65,cx-r*.12,cy-r*.55),fill=c,outline=(95,73,55),width=4)
        draw.ellipse((cx+r*.12,cy-r*1.65,cx+r*.68,cy-r*.55),fill=c,outline=(95,73,55),width=4)
        draw.ellipse((cx-r*.72,cy-r*1.0,cx+r*.72,cy+r*.62),fill=c,outline=(95,73,55),width=4)
    # eyes blink briefly every few seconds
    blink = (t % 4.1) > 3.92
    for ex in (-.28,.28):
        xx=cx+int(r*ex); yy=cy-int(r*.42)
        if blink: draw.line((xx-9,yy,xx+9,yy),fill=(45,42,40),width=6)
        else: draw.ellipse((xx-9,yy-13,xx+9,yy+13),fill=(255,255,255)); draw.ellipse((xx-4,yy-7,xx+5,yy+8),fill=(35,35,42))
    # muzzle and animated talking mouth
    draw.ellipse((cx-r*.25,cy-r*.12,cx+r*.25,cy+r*.22),fill=(255,220,190))
    mouth_h = 5 + (12 if math.sin(t*11)>0.25 else 0)
    draw.ellipse((cx-13,cy+int(r*.08),cx+13,cy+int(r*.08)+mouth_h),fill=(105,45,48))
    # actor name tag
    draw.rounded_rectangle((cx-75,cy+int(r*1.48),cx+75,cy+int(r*1.82)),radius=18,fill=(255,255,255))
    draw.text((cx-65,cy+int(r*1.5)),name,font=font(22),fill=(65,65,75))

def frame(story, scene, scene_index, local_t, total_t):
    bg = BG.get(scene.get("setting"), BG["meadow"])
    im = Image.new("RGB",(W,H),bg); d=ImageDraw.Draw(im)
    # drifting clouds: motion is continuous across the entire scene
    for i in range(3):
        x=((i*285 + total_t*18) % (W+180))-90
        y=150+i*105
        d.ellipse((x,y,x+150,y+55),fill=(255,255,255))
        d.ellipse((x+35,y-30,x+105,y+45),fill=(255,255,255))
    # sun and layered hills
    d.ellipse((520,95,640,215),fill=(255,225,115))
    d.ellipse((-130,790,480,1120),fill=(116,194,126))
    d.ellipse((250,760,900,1130),fill=(91,177,112))
    d.rectangle((0,1000,W,H),fill=(102,177,105))
    # scene title
    d.rounded_rectangle((55,55,665,132),radius=28,fill=(255,255,255))
    d.text((82,76),scene.get("name","Notre histoire"),font=font(30),fill=(55,75,85))
    actors=scene.get("characters",[])
    for idx,actor in enumerate(actors):
        base_x=float(actor.get("x",.5))*W
        # gentle travel across the scene, with small alternating steps
        travel=math.sin(local_t*1.05+idx)*22
        action = actor.get("action", scene.get("action", "idle"))
        speed = float(actor.get("speed", 1.0))
        if action in ("walk", "run"):
            travel += math.sin(local_t * speed * (2.0 if action == "run" else 1.0) + idx) * (48 if action == "run" else 24)
        draw_character(d,actor.get("name","Ami"),actor.get("animal","rabbit"),
                       actor.get("color","#E9A23B"),base_x+travel,820,local_t*speed+idx*.7,
                       action=action)
    # subtitle/narration cue in a readable safe-area panel
    line=scene.get("line","")
    d.rounded_rectangle((38,1080,682,1225),radius=32,fill=(255,255,255))
    words=line.split(); rows=[]; row=""
    for word in words:
        test=(row+" "+word).strip()
        if d.textbbox((0,0),test,font=font(27))[2] > 590:
            rows.append(row); row=word
        else: row=test
    if row: rows.append(row)
    for i,txt in enumerate(rows[:3]):
        d.text((65,1100+i*38),txt,font=font(27),fill=(45,65,75))
    # floating sparkles / hearts on positive moments
    for i in range(5):
        sx=int((i*151+total_t*32)%(W-30))+15
        sy=int(390+math.sin(total_t*1.6+i)*22)
        d.text((sx,sy),"✦",font=font(25),fill=(255,245,190))
    # Gentle animated camera push/pull across the scene.
    zoom = 1.0 + 0.018 * math.sin(total_t * 0.22)
    if abs(zoom - 1.0) > 0.001:
        nw, nh = int(W / zoom), int(H / zoom)
        left, top = (W - nw) // 2, (H - nh) // 2
        im = im.crop((left, top, left + nw, top + nh)).resize((W, H), Image.Resampling.BICUBIC)
    return im

def validate(data):
    if not isinstance(data, dict):
        raise ValueError("The story root must be a JSON object.")
    duration = data.get("duration_seconds")
    if isinstance(duration, bool) or not isinstance(duration, int) or not 300 <= duration <= 600:
        raise ValueError("The children's long-form format must be 300–600 seconds (5–10 minutes).")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("A story must contain at least one scene.")
    total = 0
    for index, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} must be an object.")
        seconds = scene.get("duration_seconds")
        if isinstance(seconds, bool) or not isinstance(seconds, int) or seconds <= 0:
            raise ValueError(f"Scene {index} must have a positive integer duration_seconds.")
        total += seconds
        actors = scene.get("characters", [])
        if not isinstance(actors, list):
            raise ValueError(f"Scene {index} characters must be a list.")
        for actor in actors:
            if not isinstance(actor, dict):
                raise ValueError(f"Every character in scene {index} must be an object.")
            action = actor.get("action", scene.get("action", "idle"))
            if action not in ("idle", "walk", "run", "jump", "wave", "dance"):
                raise ValueError(f"Unsupported character action: {action}")
            color = actor.get("color", "#E9A23B")
            if not isinstance(color, str) or len(color) != 7 or not color.startswith("#"):
                raise ValueError(f"Character colors must use #RRGGBB format: {color}")
            try:
                int(color[1:], 16)
            except ValueError as exc:
                raise ValueError(f"Character colors must use #RRGGBB format: {color}") from exc
            x = actor.get("x", 0.5)
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x <= 1:
                raise ValueError("Character x positions must be between 0 and 1.")
    if total != duration:
        raise ValueError("Scene durations must add up exactly to duration_seconds.")
    if data.get("target_age") not in ("2-5", "2–5", "3-5", "3–5"):
        raise ValueError("Set target_age to an approved preschool range such as '2-5'.")
    resolution = data.get("resolution", [W, H])
    if (not isinstance(resolution, list) or len(resolution) != 2 or
            any(isinstance(v, bool) or not isinstance(v, int) or v < 64 or v > 4096 for v in resolution)):
        raise ValueError("resolution must be [width, height] with integer dimensions from 64 to 4096.")
    return scenes

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("story",type=Path)
    ap.add_argument("--output",type=Path,default=Path("kids-story.mp4"))
    ap.add_argument("--audio",type=Path)
    ap.add_argument("--fps",type=int,default=FPS)
    ap.add_argument("--engine",choices=("2d","3d"),default="2d",
                    help="2D Pillow renderer or 3D Blender renderer.")
    ap.add_argument("--blender",default="blender",
                    help="Blender executable (used only with --engine 3d).")
    args=ap.parse_args()
    if not 1 <= args.fps <= 60:
        ap.error("--fps must be between 1 and 60.")
    try:
        data = json.loads(args.story.read_text(encoding="utf-8"))
        scenes = validate(data)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        ap.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.audio and not args.audio.is_file():
        ap.error(f"Audio file not found: {args.audio}")
    if args.engine == "3d":
        blender = shutil.which(args.blender)
        if not blender:
            sys.exit("Blender is required for --engine 3d. Install Blender and ensure its executable is on PATH.")
        backend = Path(__file__).with_name("render_story_3d.py")
        command = [blender, "-b", "-P", str(backend), "--",
                   str(args.story), "--output", str(args.output), "--fps", str(args.fps)]
        if args.audio:
            # Blender renders the video first; FFmpeg then adds the supplied narration.
            subprocess.run(command, check=True)
            ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                sys.exit("FFmpeg is required to mux narration into the 3D render.")
            temp = args.output.with_name(args.output.stem + "-audio.mp4")
            duration = int(data["duration_seconds"])
            subprocess.run([ffmpeg, "-y", "-i", str(args.output), "-i", str(args.audio),
                            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
                            "-af", "apad", "-t", str(duration), "-movflags", "+faststart", str(temp)],
                           check=True)
            temp.replace(args.output)
        else:
            subprocess.run(command, check=True)
        return
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: sys.exit("FFmpeg is required and must be available on PATH.")
    fps=args.fps
    width,height=data.get("resolution",[W,H])
    cmd=[ffmpeg,"-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{width}x{height}",
         "-r",str(fps),"-i","-","-an","-c:v","libx264","-pix_fmt","yuv420p",
         "-movflags","+faststart",str(args.output)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    elapsed=0
    try:
        for si,scene in enumerate(scenes):
            seconds=int(scene["duration_seconds"])
            for frame_no in range(seconds*fps):
                t=frame_no/fps
                im=frame(data,scene,si,t,elapsed+t).resize((width,height),Image.Resampling.LANCZOS)
                proc.stdin.write(im.tobytes())
            elapsed += seconds
        proc.stdin.close()
        code=proc.wait()
    except Exception:
        proc.kill(); raise
    if code: sys.exit(f"FFmpeg failed with exit code {code}.")
    if not args.output.is_file() or args.output.stat().st_size == 0:
        sys.exit("FFmpeg reported success but did not create a non-empty video file.")
    if args.audio:
        if not args.audio.exists(): sys.exit(f"Audio file not found: {args.audio}")
        temp=args.output.with_name(args.output.stem+"-muxed.mp4")
        subprocess.run([ffmpeg,"-y","-i",str(args.output),"-i",str(args.audio),
                        "-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac",
                        "-af","apad","-t",str(elapsed),"-movflags","+faststart",str(temp)],check=True)
        temp.replace(args.output)
    print(f"Rendered {args.output} ({elapsed}s, {len(scenes)} animated scenes).")

if __name__=="__main__":
    main()
