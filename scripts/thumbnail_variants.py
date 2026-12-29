#!/usr/bin/env python3
"""Create three review-only 16:9 Wealth Factory thumbnail variants."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SIZE = (1280, 720)
ORANGE = (247, 143, 54)
NAVY = (10, 20, 34)
WHITE = (255, 255, 255)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def font_file(bold: bool = True) -> Path:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    candidates = [
        ROOT / "assets" / "fonts" / name,
        ROOT / "fonts" / name,
        Path("/usr/share/fonts/truetype/dejavu") / name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("DejaVu Sans font is required for thumbnail rendering.")


def fit_title(draw: ImageDraw.ImageDraw, title: str, max_width: int, max_height: int):
    words = title.split()
    for size in range(78, 43, -2):
        font = ImageFont.truetype(str(font_file()), size)
        lines, current = [], ""
        for word in words:
            candidate = (current + " " + word).strip()
            if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        line_height = int(size * 1.18)
        widest = max((draw.textbbox((0, 0), line, font=font)[2] for line in lines), default=0)
        if widest <= max_width and len(lines) <= 4 and len(lines) * line_height <= max_height:
            return font, lines, line_height
    raise ValueError("Thumbnail title is too long to fit legibly; shorten it to four lines.")


def compose_thumbnail(frame_path: Path, mascot_path: Path, title: str, output_path: Path, variant: int):
    with Image.open(frame_path) as source:
        background = ImageOps.fit(source.convert("RGB"), SIZE, method=Image.Resampling.LANCZOS)
    background = background.convert("RGBA")

    # Strong left-side contrast while retaining the selected video frame.
    overlay = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    pixels = overlay.load()
    for x in range(SIZE[0]):
        alpha = int(205 * max(0.0, min(1.0, 1.0 - x / 1120)))
        for y in range(SIZE[1]):
            pixels[x, y] = (*NAVY, alpha)
    background = Image.alpha_composite(background, overlay)
    draw = ImageDraw.Draw(background)

    if variant == 1:
        draw.rounded_rectangle((62, 70, 590, 128), radius=18, fill=ORANGE)
        eyebrow_color = NAVY
        title_x, title_y, max_width = 72, 185, 720
    elif variant == 2:
        draw.rectangle((0, 0, 1280, 18), fill=ORANGE)
        draw.rectangle((62, 70, 76, 650), fill=ORANGE)
        eyebrow_color = ORANGE
        title_x, title_y, max_width = 105, 190, 700
    else:
        draw.rounded_rectangle((52, 48, 810, 655), radius=28, fill=(10, 20, 34, 185), outline=ORANGE, width=4)
        eyebrow_color = ORANGE
        title_x, title_y, max_width = 92, 175, 650

    eyebrow_font = ImageFont.truetype(str(font_file()), 26)
    draw.text((title_x, 82 if variant == 1 else 90), "WEALTH FACTORY", font=eyebrow_font,
              fill=eyebrow_color, stroke_width=0)

    font, lines, line_height = fit_title(draw, title, max_width, 430)
    for index, line in enumerate(lines):
        y = title_y + index * line_height
        draw.text((title_x, y), line, font=font, fill=WHITE,
                  stroke_width=2, stroke_fill=(0, 0, 0, 150))

    with Image.open(mascot_path) as source:
        if source.format != "WEBP" or "A" not in source.getbands() or source.getchannel("A").getbbox() is None:
            raise ValueError("Mascot must be a transparent approved WebP asset.")
        mascot = source.convert("RGBA")
    target_h = 600
    target_w = max(1, int(target_h * mascot.width / mascot.height))
    mascot.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
    background.alpha_composite(mascot, (SIZE[0] - mascot.width - 18, SIZE[1] - mascot.height))
    background.convert("RGB").save(output_path, quality=95, optimize=True)


def extract_frames(video: Path, directory: Path) -> list[Path]:
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video)],
        capture_output=True, text=True, check=True,
    )
    duration = float(json.loads(probe.stdout)["format"]["duration"])
    if duration <= 0:
        raise ValueError("Video duration must be positive.")
    frames = []
    for index, fraction in enumerate((0.16, 0.48, 0.78), start=1):
        frame = directory / f".thumbnail-frame-{index}.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{duration * fraction:.3f}", "-i", str(video),
             "-frames:v", "1", "-q:v", "2", str(frame)],
            capture_output=True, text=True, check=True,
        )
        if not frame.is_file() or frame.stat().st_size < 1000:
            raise RuntimeError(f"Could not extract thumbnail frame {index}.")
        frames.append(frame)
    return frames


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--title", action="append", required=True,
                        help="Provide one to three candidate titles; repeat this option for A/B variants.")
    parser.add_argument("--mascot", type=Path, default=ROOT / "assets" / "student-hustler-standing-hd.webp")
    args = parser.parse_args()
    if not args.video.is_file() or args.video.stat().st_size < 100_000:
        raise SystemExit("Input video is missing or unexpectedly small.")
    if not args.mascot.is_file():
        raise SystemExit("Approved Wealth Factory mascot asset is missing.")
    if not 1 <= len(args.title) <= 3 or any(not t.strip() or len(t) > 100 for t in args.title):
        raise SystemExit("Provide one to three non-empty titles, each no longer than 100 characters.")
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        raise SystemExit("Output directory must be empty; existing files will not be overwritten.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    frames = extract_frames(args.video, args.output_dir)
    titles = args.title if len(args.title) == 3 else args.title * 3
    variants = []
    for index, (frame, title) in enumerate(zip(frames, titles), start=1):
        target = args.output_dir / f"thumbnail-{index:02d}.jpg"
        compose_thumbnail(frame, args.mascot, title.strip(), target, index)
        variants.append({
            "file": target.name, "title": title.strip(), "sha256": sha256_file(target),
            "resolution": "1280x720", "human_review_required": True,
            "upload_status": "NOT_UPLOADED",
        })
        frame.unlink(missing_ok=True)
    manifest = {
        "source_video_sha256": sha256_file(args.video),
        "variants": variants,
        "brand": "Wealth Factory navy/orange",
        "publication": "NOT_PUBLISHED",
        "human_review_required": True,
        "note": "Thumbnail concepts only; inspect mascot identity, mobile readability and title accuracy before use.",
    }
    (args.output_dir / "thumbnail-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"created": len(variants), "output_dir": str(args.output_dir),
                      "publication": "NOT_PUBLISHED"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
