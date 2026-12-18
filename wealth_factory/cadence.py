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



def next_assignment_from_review_issues(sequence_offset: int, issues: list[dict], run_id: str) -> dict[str, int | str]:
    """Assign the next slot from successful QA handoffs; block reruns of an already handed-off run."""
    if isinstance(sequence_offset, bool) or not isinstance(sequence_offset, int) or sequence_offset < 0:
        raise ValueError("sequence_offset must be a non-negative integer")
    if not isinstance(issues, list) or not isinstance(run_id, str) or not run_id.isdigit():
        raise ValueError("issues must be a list and run_id must be numeric")
    prefix = "Human review required: video #"
    marker = f"<!-- wf-run-id: {run_id} -->"
    completed = 0
    for issue in issues:
        if not isinstance(issue, dict):
            continue
        if str(issue.get("title", "")).startswith(prefix):
            completed += 1
            if marker in str(issue.get("body", "")):
                raise ValueError("This production run already has a review issue; refusing duplicate rendering on rerun.")
    assignment = next_video_assignment(sequence_offset + completed)
    return {**assignment, "completed_episodes": completed}

def validate_assignment(video_number: int, creative_mode: str) -> None:
    expected = mode_for_video_number(video_number)
    if creative_mode != expected:
        raise ValueError(f"Video #{video_number} must use {expected}, not {creative_mode!r}")
