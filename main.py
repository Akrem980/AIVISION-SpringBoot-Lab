#!/usr/bin/env python3
"""Student-facing AIVISION Spring Boot Lab preparation tool."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from aivision_springboot.cli import main
from aivision_springboot.ui import show_banner, show_description


if __name__ == "__main__":
    show_banner()
    show_description()
    raise SystemExit(main())
