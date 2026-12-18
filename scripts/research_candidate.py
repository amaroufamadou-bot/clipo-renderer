#!/usr/bin/env python3
"""Fetch one allowlisted official HTML source and preserve a hashed research snapshot."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wealth_factory.research import build_research_package, save_research_package


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--publisher", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "editorial-feeds.json")
    parser.add_argument("--output", type=Path, default=ROOT / "work" / "research" / "source.json")
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        package = build_research_package(args.url, args.publisher, args.title, config)
        save_research_package(package, args.output)
        print(json.dumps({
            "status": package["status"],
            "publisher": package["publisher"],
            "title": package["title"],
            "url": package["source"]["url"],
            "retrieved_at": package["source"]["retrieved_at"],
            "sha256": package["source"]["sha256"],
            "characters": len(package["source"]["text"]),
            "output": str(args.output),
        }, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"RESEARCH BLOCKED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
