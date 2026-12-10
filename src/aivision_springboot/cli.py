from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

from .environment import configure_environment
from .paths import app_root
from .intellij_manager import detect_intellij, install_intellij
from .prerequisites import _tool_paths, _user_path_has, collect_checks
from .project_generator import generate_project
from .readiness import write_report
from .ui import (RESET, BOLD, CYAN, LIGHT_CYAN, WHITE, DIM, GREEN, YELLOW, RED,
                 enable_windows_ansi, pad_line)

ROOT = app_root()


def _gradient_fill(filled_length: int, total_length: int, fill: str) -> str:
    if filled_length <= 0:
        return ""
    start_rgb, end_rgb = (91, 158, 164), (80, 200, 120)
    denom = max(total_length - 1, 1)
    parts = []
    for idx in range(filled_length):
        t = idx / denom
        rgb = [round(start_rgb[i] + (end_rgb[i] - start_rgb[i]) * t) for i in range(3)]
        parts.append(f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m{fill}")
    return "".join(parts) + RESET


def show_progress_bar(total=50, prefix="", length=30, fill="█"):
    print()
    for i in range(total + 1):
        pct = 100.0 * (i / float(total))
        filled = int(length * i // total)
        colored = _gradient_fill(filled, length, fill)
        empty = f"{DIM}{'-' * (length - filled)}{RESET}"
        pct_color = GREEN if i == total else LIGHT_CYAN
        sys.stdout.write(
            f"\r  {WHITE}{prefix}{RESET} {CYAN}|{RESET}{colored}{empty}{CYAN}|{RESET} "
            f"{BOLD}{pct_color}{pct:.1f}%{RESET}"
        )
        sys.stdout.flush()
        time.sleep(0.012)
    print("\n")


def _intellij_status() -> str:
    return "Detected" if detect_intellij() else "Not Found"


def _java_status() -> str:
    java = ROOT / "tools" / "jdk-25" / "bin" / ("java.exe" if os.name == "nt" else "java")
    if java.exists():
        try:
            p = subprocess.run([str(java), "-version"], capture_output=True, text=True, timeout=8)
            return "JDK 25 Ready" if p.returncode == 0 and "25" in (p.stderr + p.stdout) else "Check Version"
        except Exception:
            return "Error"
    return "Not Bundled"


def _maven_status() -> str:
    mvn = ROOT / "tools" / "apache-maven" / "bin" / ("mvn.cmd" if os.name == "nt" else "mvn")
    return "Ready" if mvn.exists() else "Not Bundled"


def _path_status() -> str:
    jdk, maven = _tool_paths(ROOT)
    return "Configured" if _user_path_has([jdk / "bin", maven / "bin"]) else "Not Set"


def _system_brief() -> tuple[str, str, str, str, str, str]:
    return (platform.system() or "Unknown", _java_status(), _maven_status(),
            _intellij_status(), _path_status(), (ROOT / "workspace").name)


def _print_result(ok: bool, success_msg: str, fail_msg: str) -> None:
    print()
    print(f"{GREEN if ok else RED}>> {success_msg if ok else fail_msg}{RESET}")
    print()


def _clip(text: str, limit: int, keep_end: bool = False) -> str:
    if len(text) <= limit:
        return text
    return ("..." + text[-(limit - 3):]) if keep_end else (text[:limit - 3] + "...")


def _box(title: str, rows: list[str], width: int = 86) -> list[str]:
    inner = width - 2
    dashes = width - (1 + 3 + len(title) + 1 + 1)
    top = f"{CYAN}┌── {RESET}{BOLD}{LIGHT_CYAN}{title}{RESET} {CYAN}{'─' * dashes}┐{RESET}"
    lines = [top]
    for row in rows:
        lines.append(f"{CYAN}│{RESET}{pad_line(row, '', inner)}{CYAN}│{RESET}")
    lines.append(f"{CYAN}└{'─' * inner}┘{RESET}")
    return lines


def _status_row(status: str, name: str, details: str = "", inner: int = 84) -> str:
    color = {"PASS": GREEN, "FAIL": RED, "WARN": YELLOW}.get(status, LIGHT_CYAN)
    prefix_len = 2 + len(status) + 2 + 1              # "  [STATUS] "
    if name:
        prefix_len += len(name) + 2                   # "name: "
    room = inner - prefix_len - 1
    is_path = details[1:3] == ":\\" or (" " not in details and "\\" in details)
    details = _clip(details, max(12, room), keep_end=is_path)
    row = f"  {color}[{status}]{RESET} "
    if name:
        row += f"{WHITE}{name}{RESET}: "
    return row + f"{DIM}{details}{RESET}"


def _format_setup(messages: list[str]) -> list[str]:
    rows: list[str] = []
    for msg in messages:
        if msg.startswith("User PATH updated: "):
            body = msg[len("User PATH updated: "):]
            body, _, note = body.partition(". Open a new terminal")
            rows.append(_status_row("PASS", "User PATH", "updated"))
            for path in body.split(", "):
                rows.append(f"      {CYAN}+{RESET} {DIM}{_clip(path, 74, keep_end=True)}{RESET}")
            if note:
                rows.append(_status_row("INFO", "", "Open a new terminal for the change to take effect."))
        elif msg.startswith("  "):                       # indented info line (Maven's Java)
            label, _, value = msg.strip().partition(": ")
            rows.append(_status_row("INFO", label, value))
        elif ": OK" in msg or ": FAILED" in msg:
            name, _, rest = msg.partition(": ")
            state, _, details = rest.partition(" — ")
            rows.append(_status_row("PASS" if state == "OK" else "FAIL", name, details))
        elif msg.startswith("Using "):
            rows.append(_status_row("INFO", "", msg))
        else:                                            # errors
            rows.append(_status_row("FAIL", "", msg))
    return _box("SETTING UP ENVIRONMENT", rows)


def _format_readiness(report_dir: Path) -> list[str]:
    """Return the full readiness report (header, check details, overall banner)."""
    text_path = report_dir / "readiness-report.txt"
    return [""] + text_path.read_text(encoding="utf-8").splitlines()


def _format_intellij(ok: bool, message: str) -> list[str]:
    rows: list[str] = []
    for i, line in enumerate(message.splitlines()):
        key, sep, value = line.partition(": ")
        if i == 0:
            rows.append(_status_row("PASS" if ok else "FAIL", "Status", line))
        elif sep and key in ("Edition", "Version", "Location"):
            rows.append(_status_row("INFO", key, value))
        else:
            rows.append(_status_row("INFO", "", line))
    return _box("INTELLIJ IDEA", rows)


def _format_checks() -> list[str]:
    checks = collect_checks(ROOT)
    width = 86
    inner = width - 2
    title = "CHECKING PREREQUISITES"
    # ┌ + "── " + title + " " + dashes + ┐  ==  width
    dashes = width - (1 + 3 + len(title) + 1 + 1)
    prefix = f"{CYAN}┌── {RESET}{BOLD}{LIGHT_CYAN}{title}{RESET} {CYAN}"
    lines = ["", f"{prefix}{'─' * dashes}┐{RESET}"]
    for item in checks:
        color = GREEN if item.status == "PASS" else RED if item.status == "FAIL" else YELLOW if item.status == "WARNING" else LIGHT_CYAN
        row = f"  {color}[{item.status}]{RESET} {WHITE}{item.name}{RESET}: {DIM}{item.details}{RESET}"
        # Keep the original box geometry; truncate only excessively long detail strings.
        plain_len = len(item.name) + len(item.details) + len(item.status) + 8
        if plain_len > inner - 1:
            detail_limit = max(12, inner - len(item.name) - len(item.status) - 10)
            detail = item.details[:detail_limit - 3] + "..."
            row = f"  {color}[{item.status}]{RESET} {WHITE}{item.name}{RESET}: {DIM}{detail}{RESET}"
        lines.append(f"{CYAN}│{RESET}{pad_line(row, '', inner)}{CYAN}│{RESET}")
    lines.append(f"{CYAN}└{'─' * inner}┘{RESET}")
    return lines


def check() -> int:
    show_progress_bar(prefix="Checking Prerequisites:")
    for line in _format_checks():
        print(line)
    checks = collect_checks(ROOT)
    failed = [c for c in checks if c.required and c.status == "FAIL"]
    _print_result(not failed, "Prerequisites Verified: All required checks passed.",
                  f"Prerequisites Failed: {len(failed)} required check(s) need attention.")
    return 1 if failed else 0


def setup() -> int:
    print(f"\n{YELLOW}This will add the bundled JDK and Maven bin directories to your user PATH.{RESET}")
    print(f"{DIM}JAVA_HOME will not be created or modified. Existing PATH entries are preserved.{RESET}")
    if input(f"\n{YELLOW}Continue? [y/N]: {RESET}").strip().lower() != "y":
        print(f"{DIM}Setup cancelled.{RESET}")
        return 1
    show_progress_bar(prefix="Setting Up Environment:")
    ok, messages = configure_environment(ROOT)
    for line in _format_setup(messages):
        print(line)
    _print_result(ok, "Environment Ready: Portable Java and Maven are configured.",
                  "Environment Setup Incomplete: Review the messages above.")
    return 0 if ok else 1


def intellij() -> int:
    if not detect_intellij():
        print(f"\n{DIM}IntelliJ IDEA will be installed using Windows Package Manager (winget).{RESET}")
        if input(f"{YELLOW}Continue? [y/N]: {RESET}").strip().lower() != "y":
            return 1
    ok, message = install_intellij()
    print()
    for line in _format_intellij(ok, message):
        print(line)
    _print_result(ok, "IntelliJ IDEA Ready: Installation verified.",
                  "IntelliJ IDEA Setup Incomplete: Review the messages above.")
    return 0 if ok else 1


def generate() -> int:
    print(f"\n{DIM}The project will be generated in the toolkit workspace using Spring Initializr.{RESET}")
    if input(f"{YELLOW}Continue? [y/N]: {RESET}").strip().lower() != "y":
        return 1
    show_progress_bar(prefix="Generating Spring Boot Project:")
    ok, message = generate_project(ROOT / "workspace")
    _print_result(ok, message, message)
    return 0 if ok else 1


def readiness() -> int:
    show_progress_bar(prefix="Generating Readiness Report:")
    code, location = write_report(ROOT)
    for line in _format_readiness(Path(location)):
        print(line)
    _print_result(code == 0, f"Readiness Report Generated: {location}",
                  f"Readiness Report Generated with warnings: {location}")
    return code


def menu() -> int:
    enable_windows_ansi()
    statuses = {
        "1": ("READY TO RUN", GREEN),
        "2": ("READY TO RUN", GREEN),
        "3": ("PENDING", YELLOW),
        "4": ("PENDING", YELLOW),
        "5": ("PENDING", YELLOW),
    }
    actions = {
        "1": ("📋", "Check prerequisites", check),
        "2": ("⚙️", "Setup portable environment", setup),
        "3": ("🧩", "Install IntelliJ IDEA", intellij),
        "4": ("📦", "Generate Spring Boot project", generate),
        "5": ("📊", "Generate readiness report", readiness),
        "6": ("❌", "Exit", lambda: 0),
    }
    while True:
        width = 86
        inner = width - 2
        title = " AIVISION SPRING BOOT LAB PREPARATION "
        left_dashes = (inner - len(title)) // 2
        right_dashes = inner - len(title) - left_dashes
        os_name, java_state, maven_state, idea_state, path_state, workspace = _system_brief()
        java_color = GREEN if "Ready" in java_state else RED
        maven_color = GREEN if maven_state == "Ready" else RED
        idea_color = GREEN if idea_state == "Detected" else YELLOW
        path_color = GREEN if path_state == "Configured" else YELLOW
        print()
        print(f"{CYAN}┌{'─' * left_dashes}{RESET}{BOLD}{WHITE}{title}{RESET}{CYAN}{'─' * right_dashes}┐{RESET}")
        for key, (icon, label, _) in actions.items():
            left = f"  {CYAN}[{key}]{RESET}  {icon}  {WHITE}{label}{RESET}"
            if key in statuses:
                badge_text, badge_color = statuses[key]
                right = f"{CYAN}[{RESET} {BOLD}{badge_color}{badge_text}{RESET} {CYAN}]{RESET}  "
            else:
                right = ""
            print(f"{CYAN}│{RESET}{pad_line(left, right, inner)}{CYAN}│{RESET}")
        brief_label = " SYSTEM BRIEF "
        print(f"{CYAN}├─{RESET}{LIGHT_CYAN}{brief_label}{RESET}{CYAN}{'─' * (inner - 1 - len(brief_label))}┤{RESET}")
        brief = (f"  {DIM}OS:{RESET} {WHITE}{os_name}{RESET}  {CYAN}|{RESET}  "
                 f"{DIM}Java:{RESET} {java_color}{java_state}{RESET}  {CYAN}|{RESET}  "
                 f"{DIM}Maven:{RESET} {maven_color}{maven_state}{RESET}")
        print(f"{CYAN}│{RESET}{pad_line(brief, '', inner)}{CYAN}│{RESET}")
        brief2 = (f"  {DIM}IntelliJ:{RESET} {idea_color}{idea_state}{RESET}  {CYAN}|{RESET}  "
                  f"{DIM}PATH:{RESET} {path_color}{path_state}{RESET}  {CYAN}|{RESET}  "
                  f"{DIM}Workspace:{RESET} {WHITE}{workspace}{RESET}")
        print(f"{CYAN}│{RESET}{pad_line(brief2, '', inner)}{CYAN}│{RESET}")
        print(f"{CYAN}└{'─' * inner}┘{RESET}\n")
        choice = input(f" {YELLOW}👉{RESET} {WHITE}Select an option [1-6]:{RESET} ").strip()
        if choice not in actions:
            print(f"\n{RED}>> Invalid Option: Please choose a number between 1 and 6.{RESET}")
            input(f"\n{DIM}Press Enter to continue...{RESET}")
            continue
        code = actions[choice][2]()
        if choice == "6":
            print(f"\n{DIM}>> Session Closed: Exiting AIVISION Spring Boot Lab Preparation.{RESET}\n")
            return code
        if choice in statuses:
            statuses[choice] = ("COMPLETED", GREEN) if code == 0 else ("FAILED", RED)
        input(f"{DIM}Press Enter to continue...{RESET}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Prepare a student computer for the AIVISION Spring Boot workshop.")
    sub = parser.add_subparsers(dest="command")
    for name in ("check", "setup", "intellij", "generate", "status"):
        sub.add_parser(name)
    args = parser.parse_args(argv)
    if not args.command:
        return menu()
    return {"check": check, "setup": setup, "intellij": intellij,
            "generate": generate, "status": readiness}[args.command]()