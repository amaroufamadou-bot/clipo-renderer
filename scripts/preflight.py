#!/usr/bin/env python3
"""Run local render environment checks."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wealth_factory.preflight import main

if __name__ == "__main__":
    raise SystemExit(main())
