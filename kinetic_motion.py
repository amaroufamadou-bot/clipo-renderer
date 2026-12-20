"""Lightweight, deterministic kinetic camera and easing helpers for local video renders.

Inspired by motion-design principles: restrained push-ins, eased movement and readable pacing.
No external API, model, paid service or extra runtime dependency is required.
"""
import math
from PIL import Image


def ease_out_cubic(value: float) -> float:
    """Cubic ease-out clamped to the [0, 1] interval."""
    x = max(0.0, min(1.0, float(value)))
    return 1.0 - (1.0 - x) ** 3


def apply_camera_move(frame: Image.Image, elapsed: float, duration: float, seed: int = 0) -> Image.Image:
    """Apply a subtle eased push-in and deterministic lateral drift to a frame."""
    width, height = frame.size
    if width < 2 or height < 2:
        return frame
    safe_duration = max(0.1, float(duration))
    progress = max(0.0, min(1.0, float(elapsed) / safe_duration))
    # A gentle 1.0x -> 1.035x push-in, eased so it never feels mechanically linear.
    zoom = 1.0 + 0.035 * ease_out_cubic(progress)
    phase = (int(seed) % 7) * 0.73
    drift = math.sin(progress * math.pi + phase) * width * 0.006
    inv_zoom = 1.0 / zoom
    left = (width - width * inv_zoom) * 0.5 - drift * inv_zoom
    top = (height - height * inv_zoom) * 0.5
    return frame.transform(
        (width, height),
        Image.Transform.AFFINE,
        (inv_zoom, 0.0, left, 0.0, inv_zoom, top),
        resample=Image.Resampling.BICUBIC,
    )
