#!/usr/bin/env python3
"""Replace one scene visual, reuse its narration, and reassemble the full Short."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

FPS = 30
WIDTH, HEIGHT = 1080, 1920
TRANSITION = 0.24


def safe_asset(folder: Path, name: str) -> Path:
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise ValueError(f"Unsafe asset path: {name}")
    root = folder.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Asset symlink escapes episode folder: {name}")
    if not path.is_file():
        raise FileNotFoundError(f"Scene asset missing: {path}")
    return path


def validate_regeneration_mode(replacement: Path | None, semantic: bool) -> None:
    if semantic == (replacement is not None):
        raise ValueError("Choose exactly one mode: --semantic or --visual")


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def validate_episode_assets(folder: Path, manifest: list[dict]) -> None:
    if not (folder / "subtitles.srt").is_file():
        raise FileNotFoundError("Episode subtitles.srt is required for safe reassembly")
    if not (folder / "subtitles.ass").is_file():
        raise FileNotFoundError("Episode subtitles.ass is required for burned-in captions")
    for item in manifest:
        if not isinstance(item, dict):
            raise ValueError("Scene manifest contains a non-object record")
        duration = float(item.get("duration_seconds", 0))
        if not 0.1 <= duration <= 120:
            raise ValueError(f"Invalid scene duration for {item.get('scene_id', 'unknown')}: {duration}")
        for key in ("voice_file", "rendered_clip_file", "source_visual_file"):
            safe_asset(folder, item[key])


def validate_audio_mix(music_gain: float, voice_gain: float) -> tuple[float, float]:
    """Validate independent music and narration gain controls before rendering."""
    if isinstance(music_gain, bool) or not isinstance(music_gain, (int, float)):
        raise ValueError("Music gain must be a number.")
    if isinstance(voice_gain, bool) or not isinstance(voice_gain, (int, float)):
        raise ValueError("Narration gain must be a number.")
    music_gain, voice_gain = float(music_gain), float(voice_gain)
    if not 0.0 <= music_gain <= 0.12:
        raise ValueError("Music gain must be between 0.000 and 0.120.")
    if not 0.5 <= voice_gain <= 1.5:
        raise ValueError("Narration gain must be between 0.500 and 1.500.")
    return music_gain, voice_gain


def reassemble(folder: Path, manifest: list[dict], music_gain: float = 0.055,
               voice_gain: float = 1.0) -> Path:
    music_gain, voice_gain = validate_audio_mix(music_gain, voice_gain)
    clips = [safe_asset(folder, item["rendered_clip_file"]) for item in manifest]
    if not clips:
        raise ValueError("No scene clips found in manifest")
    music = folder / "work" / "original-music-bed.wav"
    ass = folder / "subtitles.ass"
    output = folder / "clipo-video.mp4"
    temporary = folder / "clipo-video.reassembled.mp4"
    inputs: list[str] = []
    for clip in clips:
        inputs += ["-i", str(clip)]
    music_index = len(clips)
    if music.is_file():
        inputs += ["-i", str(music)]

    filters: list[str] = []
    filters.append(
        "[0:v]settb=AVTB,setpts=PTS-STARTPTS,fps=30,scale=1080:1920,setsar=1,format=yuv420p[v0]"
    )
    filters.append(
        "[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[a0]"
    )
    vprev, aprev = "v0", "a0"
    elapsed = float(manifest[0]["duration_seconds"])
    for index in range(1, len(clips)):
        vout, aout = f"v{index}", f"a{index}"
        vnorm, anorm = f"vn{index}", f"an{index}"
        filters.append(
            f"[{index}:v]settb=AVTB,setpts=PTS-STARTPTS,fps=30,scale=1080:1920,setsar=1,format=yuv420p[{vnorm}]"
        )
        filters.append(
            f"[{index}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[{anorm}]"
        )
        offset = max(0.0, elapsed - TRANSITION)
        effect = ["smoothleft", "wipeleft", "fade", "slideup", "circleopen"][index % 5]
        filters.append(
            f"[{vprev}][{vnorm}]xfade=transition={effect}:duration={TRANSITION}:offset={offset:.3f}[{vout}]"
        )
        filters.append(f"[{aprev}][{anorm}]acrossfade=d={TRANSITION}:c1=tri:c2=tri[{aout}]")
        vprev, aprev = vout, aout
        elapsed += float(manifest[index]["duration_seconds"]) - TRANSITION

    subtitle_filter = f",ass=filename='{ass.as_posix()}'" if ass.is_file() else ""
    filters.append(f"[{vprev}]eq=gamma=1.35:brightness=0.01:contrast=1.04:saturation=1.12{subtitle_filter},format=yuv420p[vout]")
    if music.is_file():
        filters.append(
            f"[{music_index}:a]volume={music_gain:.3f}[music];"
            f"[{aprev}]volume={voice_gain:.3f},highpass=f=75,lowpass=f=14500,acompressor=threshold=0.12:ratio=2.0:attack=22:release=220:makeup=1.5[voice];"
            "[voice][music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.94,loudnorm=I=-16:TP=-1.5:LRA=7[aout]"
        )
    else:
        filters.append(f"[{aprev}]volume={voice_gain:.3f},loudnorm=I=-16:TP=-1.5:LRA=7[aout]")

    command = [
        "ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "fast", "-profile:v", "high",
        "-level:v", "4.1", "-crf", "17", "-maxrate", "12M",
        "-bufsize", "24M", "-g", "60", "-keyint_min", "60",
        "-sc_threshold", "0", "-bf", "0", "-refs", "2",
        "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "192k",
        "-ar", "48000", "-ac", "2", "-movflags", "+faststart",
        str(temporary),
    ]
    run(command)
    temporary.replace(output)
    return output


def regenerate(folder: Path, scene_id: str, replacement: Path | None = None,
               semantic: bool = False) -> Path:
    metadata_path = folder / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = metadata.get("scene_manifest")
    if not isinstance(manifest, list) or not manifest:
        raise ValueError("metadata.json has no scene manifest")
    validate_episode_assets(folder, manifest)
    matches = [item for item in manifest if item.get("scene_id") == scene_id]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one scene {scene_id}; found {len(matches)}")
    scene = matches[0]
    voice = safe_asset(folder, scene["voice_file"])
    original_clip = safe_asset(folder, scene["rendered_clip_file"])
    validate_regeneration_mode(replacement, semantic)

    duration = float(scene["duration_seconds"])
    preview_clip = folder / f"{scene_id}-replacement.mp4"
    if semantic:
        project_root = Path(__file__).resolve().parents[1]
        if str(project_root) not in sys.path:
            sys.path.insert(0, str(project_root))
        from motion_scene import render_motion_scene
        render_motion_scene(
            preview_clip, voice, scene["narration"],
            int(scene.get("scene", 1)), len(manifest), duration,
            scene.get("role", "EXPLICATION"), metadata.get("title", "")
        )
        visual_name = f"{scene_id}-semantic-preview.jpg"
        visual = folder / visual_name
        run(["ffmpeg", "-y", "-ss", f"{duration / 2:.3f}", "-i", str(preview_clip),
             "-frames:v", "1", "-q:v", "2", str(visual)])
        scene["source"] = {
            "description": "Procedural Wealth Factory scene regenerated from its narration",
            "license": "original generated animation",
        }
    else:
        if not replacement.is_file():
            raise FileNotFoundError(replacement)
        suffix = replacement.suffix.lower()
        if suffix not in (".png", ".jpg", ".jpeg", ".webp"):
            raise ValueError("Replacement visual must be PNG, JPG or WebP")
        with Image.open(replacement) as source:
            source.verify()
        visual_name = f"{scene_id}-edited{suffix}"
        visual = folder / visual_name
        shutil.copy2(replacement, visual)
        run([
            "ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS),
            "-i", str(visual), "-i", str(voice), "-t", f"{duration:.3f}",
            "-vf", (
                f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
                f"crop={WIDTH}:{HEIGHT},"
                f"zoompan=z='min(zoom+0.0012,1.08)':"
                f"x='iw/2-(iw/zoom/2)+12*sin(on/27)':"
                f"y='ih/2-(ih/zoom/2)-8*cos(on/34)':"
                f"d=1:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            ),
            "-frames:v", str(max(1, round(duration * FPS))),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-c:a", "aac", "-b:a", "160k", "-shortest", str(preview_clip),
        ])
        scene["source"] = {
            "file": visual_name,
            "license": "user-provided asset; rights confirmation required",
            "sha256": hashlib.sha256(visual.read_bytes()).hexdigest(),
        }

    backup = folder / f"{scene_id}-original-clip.mp4"
    if not backup.exists():
        shutil.copy2(original_clip, backup)
    preview_clip.replace(original_clip)
    scene["source_visual_file"] = visual_name
    scene["visual_type"] = "original_animation"
    scene["editorial_relevance_review"] = "required after scene regeneration"
    metadata["scene_edit_history"] = metadata.get("scene_edit_history", []) + [{
        "scene_id": scene_id,
        "visual_file": visual_name,
        "status": "regenerated; human review required",
    }]
    counts = {"licensed_video": 0, "licensed_photo": 0, "original_animation": 0}
    for item in manifest:
        kind = item.get("visual_type")
        if kind in counts:
            counts[kind] += 1
    metadata["visual_source_counts"] = counts
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    video = reassemble(folder, manifest)
    root = Path(__file__).resolve().parents[1]
    report = folder / "verification-report.json"
    env = os.environ.copy()
    env.update({
        "CLIPO_QA_VIDEO": str(video),
        "CLIPO_QA_SRT": str(folder / "subtitles.srt"),
        "CLIPO_QA_META": str(metadata_path),
        "CLIPO_QA_REPORT": str(report),
        "CLIPO_QA_PROFILE": str(root / "quality" / "wealth-factory-reference.json"),
    })
    qa = subprocess.run([os.sys.executable, str(root / "scripts" / "verify_video.py")],
                        cwd=root, env=env, check=False)
    if not report.is_file():
        raise RuntimeError("Scene was regenerated, but the mandatory QA report is missing.")
    result = json.loads(report.read_text(encoding="utf-8"))
    if qa.returncode != 0 or result.get("status") != "PASS":
        raise RuntimeError(
            f"Scene was regenerated and reassembled, but QA blocks approval: "
            f"{result.get('status', 'INVALID')} — {result.get('score', 'n/a')}/100"
        )
    return video


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", required=True, type=Path, help="Rendered episode folder containing metadata.json")
    parser.add_argument("--scene", required=True, help="Stable scene ID, e.g. scene-003")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--visual", type=Path, help="Replacement PNG/JPG/WebP visual")
    mode.add_argument("--semantic", action="store_true", help="Regenerate a native Wealth Factory animated scene from the narration")
    args = parser.parse_args()
    output = regenerate(args.work_dir.resolve(), args.scene,
                        args.visual.resolve() if args.visual else None,
                        semantic=args.semantic)
    print(f"Scene {args.scene} regenerated and full video reassembled: {output}")
    print("Technical QA and human editorial review are still required; nothing is published.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
