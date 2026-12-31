#!/usr/bin/env python3
"""Observe SolidWorks GUI events without changing the GUI or documents."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib'))
from solidworks_wine.observe import main

if __name__ == '__main__':
    raise SystemExit(main(ROOT))
