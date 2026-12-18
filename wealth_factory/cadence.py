"""Deterministic creative cadence for Wealth Factory videos."""
from __future__ import annotations


def mode_for_video_number(video_number: int) -> str:
    if isinstance(video_number, bool) or not isinstance(video_number, int) or video_number < 1:
        raise ValueError("video_number must be a positive integer")
    return "EXPERIMENTAL" if video_number % 3 == 0 else "STANDARD"


def next_video_assignment(completed_episode_count: int) -> dict[str, int | str]:
    if isinstance(completed_episode_count, bool) or not isinstance(completed_episode_count, int) or completed_episode_count < 0:
        raise ValueError("completed_episode_count must be a non-negative integer")
    number = completed_episode_count + 1
    return {"video_number": number, "creative_mode": mode_for_video_number(number)}


def validate_assignment(video_number: int, creative_mode: str) -> None:
    expected = mode_for_video_number(video_number)
    if creative_mode != expected:
        raise ValueError(f"Video #{video_number} must use {expected}, not {creative_mode!r}")
