"""Locate the toolkit root folder, both from source and from a PyInstaller exe."""
from __future__ import annotations

import sys
from pathlib import Path


def app_root() -> Path:
    """Folder that contains tools/, config/ and workspace/.

    - Frozen exe: the folder the .exe sits in (NOT PyInstaller's temp folder).
    - From source: <project>/ (two levels above src/aivision_springboot/).
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]
