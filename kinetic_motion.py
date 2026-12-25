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
    """Keep the composition completely locked: no zoom, pan, drift or crop."""
    return frame
