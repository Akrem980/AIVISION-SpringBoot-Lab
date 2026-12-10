"""Terminal presentation helpers adapted from AIVISION-DEVOPS-LAB v3.

The palette, ANSI handling, display-width calculations and gradient banner
rendering intentionally retain the original implementation's design.
"""
from __future__ import annotations

import os
import re
import sys
import unicodedata

RESET = "\033[0m"
BOLD = "\033[1m"
CYAN = "\033[38;2;109;179;63m"
LIGHT_CYAN = "\033[38;2;168;216;220m"
WHITE = "\033[38;2;235;245;246m"
DIM = "\033[38;2;140;155;160m"
GREEN = "\033[38;2;80;200;120m"
YELLOW = "\033[38;2;230;190;90m"
RED = "\033[38;2;235;95;95m"

ANSI_RE = re.compile(r"\033\[[0-9;]*m")
ZERO_WIDTH_CHARS = {"\u200d", "\ufe0e", "\ufe0f"}


def enable_windows_ansi() -> None:
    if os.name == "nt":
        os.system("")
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass


def char_width(ch: str) -> int:
    if ch in ZERO_WIDTH_CHARS:
        return 0
    code = ord(ch)
    if (0x1F300 <= code <= 0x1FAFF or 0x2600 <= code <= 0x27BF
            or 0x2300 <= code <= 0x23FF):
        return 2
    if unicodedata.east_asian_width(ch) in ("F", "W"):
        return 2
    return 1


def display_width(text: str) -> int:
    return sum(char_width(ch) for ch in ANSI_RE.sub("", text))


def pad_line(left: str, right: str, inner_width: int) -> str:
    gap = inner_width - display_width(left) - display_width(right)
    if gap < 1:
        gap = 1
    return f"{left}{' ' * gap}{right}"


RESET = "\033[0m"


def gradient_banner(lines: list[str]) -> None:
    if not lines:
        return
    # Spring Boot green and white from the provided image
    palette = [(109, 179, 63), (255, 255, 255), (109, 179, 63)]
    max_width = max(len(line) for line in lines)
    segments = len(palette) - 1
    for line in lines:
        colored_line = []
        for x, char in enumerate(line):
            if char.isspace():
                colored_line.append(char)
                continue
            t = x / max(max_width - 1, 1)
            scaled = t * segments
            idx = min(int(scaled), segments - 1)
            local_t = scaled - idx
            r1, g1, b1 = palette[idx]
            r2, g2, b2 = palette[idx + 1]
            r = int(r1 + (r2 - r1) * local_t)
            g = int(g1 + (g2 - g1) * local_t)
            b = int(b1 + (b2 - b1) * local_t)
            colored_line.append(f"\033[38;2;{r};{g};{b}m{char}")
        print("".join(colored_line) + RESET)


def show_banner() -> None:
    # Preserve the original AIVISION ASCII wordmark and its gradient treatment.
    lines = ["""
 █████╗ ██╗██╗   ██╗██╗███████╗██╗ ██████╗ ███╗   ██╗                            
██╔══██╗██║██║   ██║██║██╔════╝██║██╔═══██╗████╗  ██║                            
███████║██║██║   ██║██║███████╗██║██║   ██║██╔██╗ ██║                            
██╔══██║██║╚██╗ ██╔╝██║╚════██║██║██║   ██║██║╚██╗██║                            
██║  ██║██║ ╚████╔╝ ██║███████║██║╚██████╔╝██║ ╚████║                            
╚═╝  ╚═╝╚═╝  ╚═══╝  ╚═╝╚══════╝╚═╝ ╚═════╝ ╚═╝  ╚═══╝                            
                                                                                 
███████╗██████╗ ██████╗ ██╗███╗   ██╗ ██████╗ ██████╗  ██████╗  ██████╗ ████████╗
██╔════╝██╔══██╗██╔══██╗██║████╗  ██║██╔════╝ ██╔══██╗██╔═══██╗██╔═══██╗╚══██╔══╝
███████╗██████╔╝██████╔╝██║██╔██╗ ██║██║  ███╗██████╔╝██║   ██║██║   ██║   ██║   
╚════██║██╔═══╝ ██╔══██╗██║██║╚██╗██║██║   ██║██╔══██╗██║   ██║██║   ██║   ██║   
███████║██║     ██║  ██║██║██║ ╚████║╚██████╔╝██████╔╝╚██████╔╝╚██████╔╝   ██║   
╚══════╝╚═╝     ╚═╝  ╚═╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═════╝  ╚═════╝  ╚═════╝    ╚═╝   """]   
    gradient_banner(lines)                                                   
                                                                                


def show_description() -> None:
    desc = (
        f"{DIM}[+] A smart, Python-powered CLI toolkit that prepares student\n"
        "    laptops for the AIVISION Spring Boot workshop. It configures\n"
        "    the portable Java and Maven environment, prepares a Spring Boot\n"
        "    project, and checks workshop readiness with minimal manual setup."
        f"{RESET}\n"
    )
    print(desc)
