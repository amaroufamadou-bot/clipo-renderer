from pathlib import Path

import render


def test_ensure_curve_sequence_builds_all_frames(tmp_path):
    folder = tmp_path / "curve"
    first = render.ensure_curve_sequence(folder, seed=42)

    frames = sorted(folder.glob("curve-*.png"))
    assert first == folder / "curve-000.png"
    assert len(frames) == 120
    assert all(frame.stat().st_size > 0 for frame in frames)


def test_ensure_curve_sequence_repairs_missing_frame(tmp_path):
    folder = tmp_path / "curve"
    render.make_curve_sequence(folder, seed=7)
    (folder / "curve-012.png").unlink()

    first = render.ensure_curve_sequence(folder, seed=7)

    assert first.is_file()
    assert len(list(folder.glob("curve-*.png"))) == 120
    assert (folder / "curve-012.png").stat().st_size > 0
