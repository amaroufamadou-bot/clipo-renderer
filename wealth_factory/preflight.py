from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any


def find_font_pair(root: Path) -> tuple[Path, Path] | None:
    configured = os.environ.get("WEALTH_FACTORY_FONT_DIR")
    pairs = []
    if configured:
        pairs.append((Path(configured) / "DejaVuSans.ttf", Path(configured) / "DejaVuSans-Bold.ttf"))
    pairs.extend([
        (root / "assets/fonts/DejaVuSans.ttf", root / "assets/fonts/DejaVuSans-Bold.ttf"),
        (root / "fonts/DejaVuSans.ttf", root / "fonts/DejaVuSans-Bold.ttf"),
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
         Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf",
         Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arialbd.ttf"),
        (Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
         Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf")),
    ])
    return next((pair for pair in pairs if all(path.is_file() for path in pair)), None)


def evaluate_environment(root: Path, available_tools: set[str], available_modules: set[str],
                         free_bytes: int, minimum_free_gb: float = 2.0) -> list[dict[str, Any]]:
    font_pair = find_font_pair(root)
    checks = [
        {"name": "Python 3.11+", "ok": sys.version_info >= (3, 11),
         "detail": platform.python_version()},
        {"name": "FFmpeg", "ok": "ffmpeg" in available_tools,
         "detail": "Available" if "ffmpeg" in available_tools else "Install FFmpeg and add it to PATH."},
        {"name": "FFprobe", "ok": "ffprobe" in available_tools,
         "detail": "Available" if "ffprobe" in available_tools else "Install FFprobe and add it to PATH."},
        {"name": "Pillow", "ok": "PIL" in available_modules,
         "detail": "Available" if "PIL" in available_modules else "Install project requirements."},
        {"name": "Piper TTS", "ok": "piper" in available_modules,
         "detail": "Available" if "piper" in available_modules else "Install project requirements."},
        {"name": "Piper voice model", "ok": (root / "models/en_US-lessac-medium.onnx").is_file(),
         "detail": "Found" if (root / "models/en_US-lessac-medium.onnx").is_file() else "Missing models/en_US-lessac-medium.onnx."},
        {"name": "Piper model config", "ok": (root / "models/en_US-lessac-medium.onnx.json").is_file(),
         "detail": "Found" if (root / "models/en_US-lessac-medium.onnx.json").is_file() else "Missing model JSON config."},
        {"name": "Font family (regular + bold)", "ok": font_pair is not None,
         "detail": str(font_pair[0].parent) if font_pair else "Install DejaVu Sans or Arial, or set WEALTH_FACTORY_FONT_DIR."},
        {"name": f"Free disk space ({minimum_free_gb:g} GB minimum)",
         "ok": free_bytes >= minimum_free_gb * 1024**3,
         "detail": f"{free_bytes / 1024**3:.2f} GB available"},
    ]
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="Check local Wealth Factory render prerequisites.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--minimum-free-gb", type=float, default=2.0)
    args = parser.parse_args()
    usage = shutil.disk_usage(args.root if args.root.exists() else Path.cwd())
    tools = {name for name in ("ffmpeg", "ffprobe") if shutil.which(name)}
    modules = {name for name in ("PIL", "piper") if importlib.util.find_spec(name)}
    checks = evaluate_environment(args.root, tools, modules, usage.free, args.minimum_free_gb)
    print(json.dumps(checks, indent=2))
    failed = [check for check in checks if not check["ok"]]
    print(f"\nPREFLIGHT: {'PASS' if not failed else 'BLOCKED'} ({len(checks)-len(failed)}/{len(checks)} checks passed)")
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
