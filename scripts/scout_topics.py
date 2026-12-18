#!/usr/bin/env python3
"""Run the local RSS/Atom topic discovery scout."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wealth_factory.scout import main

if __name__ == "__main__":
    raise SystemExit(main())
