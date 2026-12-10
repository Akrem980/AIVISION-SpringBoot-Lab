"""Generate a readiness report for the Spring Boot workshop."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re

from .prerequisites import collect_checks

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"

# Palette shared with ui.py so every box in the toolkit looks the same
TEAL = "\033[38;2;109;179;63m"           # box border (green, same as ui.CYAN)
BRIGHT_TEAL = "\033[38;2;168;216;220m"   # box titles (same as ui.LIGHT_CYAN)
WHITE = "\033[38;2;235;245;246m"
MUTED = "\033[38;2;140;155;160m"

GREEN = "\033[38;2;80;200;120m"
RED = "\033[38;2;235;95;95m"
YELLOW = "\033[38;2;230;190;90m"
CYAN = "\033[38;2;168;216;220m"          # INFO badges

ANSI_RE = re.compile(r"\033\[[0-9;]*m")


def _visible_len(text: str) -> int:
    return len(ANSI_RE.sub("", text))


def _pad_right(text: str, width: int) -> str:
    return text + (" " * max(0, width - _visible_len(text)))


def _status_style(status: str) -> tuple[str, str]:
    normalized = status.upper()
    if normalized in {"PASS", "PASSED", "OK"}:
        return GREEN, "[PASS]"
    if normalized in {"FAIL", "FAILED", "ERROR"}:
        return RED, "[FAIL]"
    if normalized in {"WARN", "WARNING", "WARNINGS"}:
        return YELLOW, "[WARN]"
    return CYAN, f"[{normalized}]"


def _clip(text: str, limit: int, keep_end: bool = False) -> str:
    if len(text) <= limit:
        return text
    limit = max(limit, 4)
    return ("..." + text[-(limit - 3):]) if keep_end else (text[:limit - 3] + "...")


def _render_box(
    title: str,
    rows: list[str],
    width: int = 86,
    border_color: str = TEAL,
    title_color: str = WHITE,
) -> list[str]:
    inner_width = width - 2
    out: list[str] = []

    if title:
        # ┌ + "── " + title + " " + dashes + ┐  ==  width
        dashes = max(2, width - (1 + 3 + len(title) + 1 + 1))
        out.append(
            f"{border_color}┌── {title_color}{BOLD}{title}{RESET} "
            f"{border_color}{'─' * dashes}┐{RESET}"
        )
    else:
        out.append(f"{border_color}┌{'─' * inner_width}┐{RESET}")

    for row in rows:
        out.append(
            f"{border_color}│{RESET} {_pad_right(row, inner_width - 2)} {border_color}│{RESET}"
        )

    out.append(f"{border_color}└{'─' * inner_width}┘{RESET}")
    return out


def _group_checks(checks: list) -> list[tuple[str, list]]:
    grouped: dict[str, list] = {}
    for check in checks:
        section = (
            getattr(check, "section", None)
            or getattr(check, "category", None)
            or getattr(check, "group", None)
            or "CHECK DETAILS"
        )
        grouped.setdefault(str(section).upper(), []).append(check)
    return list(grouped.items())


def write_report(root: Path) -> tuple[int, str]:
    """Generate JSON and text readiness reports."""
    root = Path(root).resolve()
    checks = collect_checks(root)

    report_dir = root / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)

    passed = sum(c.status.upper() in {"PASS", "PASSED", "OK"} for c in checks)
    failed = sum(c.status.upper() in {"FAIL", "FAILED", "ERROR"} for c in checks)
    warnings = sum(c.status.upper() in {"WARN", "WARNING", "WARNINGS"} for c in checks)
    info = sum(c.status.upper() == "INFO" for c in checks)

    required_failures = [
        c for c in checks
        if getattr(c, "required", False) and c.status.upper() in {"FAIL", "FAILED", "ERROR"}
    ]

    if required_failures or failed > 0 and required_failures:
        overall_status = "NOT READY"
    elif warnings:
        overall_status = "READY WITH WARNINGS"
    else:
        overall_status = "READY"

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "toolkit": "AIVISION-SPRINGBOOT-LAB",
        "operating_system": f"{platform.system()} {platform.release()}",
        "overall_status": overall_status,
        "summary": {
            "passed": passed,
            "failed": failed,
            "warnings": warnings,
            "information": info,
            "total": len(checks),
        },
        "checks": [
            {
                "name": c.name,
                "status": c.status,
                "details": c.details,
                "required": getattr(c, "required", False),
            }
            for c in checks
        ],
    }

    json_path = report_dir / "readiness-report.json"
    text_path = report_dir / "readiness-report.txt"

    json_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    width = 86
    lines: list[str] = []

    # Header box
    generated = payload["generated_at"][:16].replace("T", " ") + " UTC"
    lines.extend(
        _render_box(
            title="AIVISION ENVIRONMENT READINESS",
            rows=[
                f"{MUTED}Generated:{RESET} {WHITE}{generated}{RESET}",
                f"{MUTED}System:   {RESET} {WHITE}{payload['operating_system']}{RESET}",
            ],
            width=width,
            border_color=TEAL,
            title_color=BRIGHT_TEAL,
        )
    )
    lines.append("")

    # Grouped check boxes
    for section_title, section_checks in _group_checks(checks):
        name_col_width = max(
            (len(str(c.name)) for c in section_checks),
            default=12,
        )
        # row = "[BADGE] " + name + " -> " + details, inside (width - 4) columns
        room = (width - 4) - (6 + 1 + name_col_width + 1 + 2 + 1)
        rows: list[str] = []
        for check in section_checks:
            color, badge = _status_style(check.status)
            name_padded = f"{str(check.name):<{name_col_width}}"
            detail_text = " ".join(str(check.details or "").split())
            is_path = " " not in detail_text and "\\" in detail_text
            detail_text = _clip(detail_text, room, keep_end=is_path)
            if detail_text:
                row = (
                    f"{color}{BOLD}{badge}{RESET} "
                    f"{WHITE}{name_padded}{RESET} "
                    f"{MUTED}->{RESET} "
                    f"{color}{detail_text}{RESET}"
                )
            else:
                row = f"{color}{BOLD}{badge}{RESET} {WHITE}{name_padded}{RESET}"
            rows.append(row)

        lines.extend(
            _render_box(
                title=section_title,
                rows=rows,
                width=width,
                border_color=TEAL,
                title_color=BRIGHT_TEAL,
            )
        )
        lines.append("")

    # Final status banner box
    if overall_status == "NOT READY":
        banner_color = RED
        icon = "[X]"
    elif warnings:
        banner_color = YELLOW
        icon = "[!]"
    else:
        banner_color = GREEN
        icon = "[OK]"

    summary_counts = (
        f"{MUTED}({passed} passed, {failed} failed, {warnings} warnings){RESET}"
    )
    final_row = (
        f"{banner_color}{BOLD}{icon} OVERALL: {overall_status}{RESET}  "
        f"{summary_counts}"
    )
    lines.extend(
        _render_box(
            title="",
            rows=[final_row],
            width=width,
            border_color=banner_color,
            title_color=banner_color,
        )
    )

    text_path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    return (
        1 if required_failures else 0,
        str(report_dir),
    )