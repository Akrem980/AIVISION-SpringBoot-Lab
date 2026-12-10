
"""Detect and install IntelliJ IDEA on Windows."""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import urllib.parse
import winreg


PACKAGE_ID = "JetBrains.IntelliJIDEA"
DOWNLOAD_URL = "https://www.jetbrains.com/idea/download/"

REGISTRY_PATHS = (
    (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
)


@dataclass
class IntelliJInstallation:
    executable: Path
    version: str = "Unknown"
    edition: str = "IntelliJ IDEA"


def _version_from_installation(executable: Path) -> str:
    """Read the version from IntelliJ's product-info.json when available."""
    try:
        product_info = executable.parent.parent / "product-info.json"

        if product_info.is_file():
            with product_info.open("r", encoding="utf-8") as file:
                data = json.load(file)

            return str(data.get("version", "Unknown"))

    except (OSError, ValueError, TypeError):
        pass

    return "Unknown"


def _edition_from_path(path: Path) -> str:
    """Determine the edition from its installation directory."""
    name = str(path).lower()

    if "community" in name:
        return "Community Edition"

    if "ultimate" in name:
        return "Ultimate Edition"

    return "IntelliJ IDEA"


def _make_installation(executable: Path) -> IntelliJInstallation | None:
    """Create an installation record if the executable exists."""
    try:
        executable = executable.resolve()

        if not executable.is_file():
            return None

        return IntelliJInstallation(
            executable=executable,
            version=_version_from_installation(executable),
            edition=_edition_from_path(executable),
        )

    except OSError:
        return None


def _registry_installations() -> list[IntelliJInstallation]:
    """Find IntelliJ installations registered in Windows."""
    installations = []

    for hive, registry_path in REGISTRY_PATHS:
        try:
            with winreg.OpenKey(hive, registry_path) as root_key:
                index = 0

                while True:
                    try:
                        subkey_name = winreg.EnumKey(root_key, index)
                        index += 1

                        with winreg.OpenKey(root_key, subkey_name) as subkey:
                            try:
                                display_name = winreg.QueryValueEx(
                                    subkey, "DisplayName"
                                )[0]
                            except OSError:
                                continue

                            if "intellij idea" not in str(display_name).lower():
                                continue

                            try:
                                install_location = winreg.QueryValueEx(
                                    subkey, "InstallLocation"
                                )[0]
                            except OSError:
                                install_location = ""

                            try:
                                display_icon = winreg.QueryValueEx(
                                    subkey, "DisplayIcon"
                                )[0]
                            except OSError:
                                display_icon = ""

                            candidates = []

                            if install_location:
                                candidates.extend([
                                    Path(install_location) / "bin" / "idea64.exe",
                                    Path(install_location) / "idea64.exe",
                                ])

                            if display_icon:
                                icon_path = str(display_icon).strip().strip('"')

                                # Remove an optional executable icon index.
                                if icon_path.lower().endswith(",0"):
                                    icon_path = icon_path[:-2]

                                candidates.append(Path(icon_path))

                            for candidate in candidates:
                                installation = _make_installation(candidate)

                                if installation:
                                    installations.append(installation)
                                    break

                    except OSError:
                        break

        except OSError:
            continue

    return installations


def _common_installations() -> list[IntelliJInstallation]:
    """Check common JetBrains installation directories."""
    roots = []

    local_app_data = os.environ.get("LOCALAPPDATA")
    program_files = os.environ.get("ProgramFiles")
    program_files_x86 = os.environ.get("ProgramFiles(x86)")

    if local_app_data:
        roots.append(Path(local_app_data) / "Programs")

    if program_files:
        roots.append(Path(program_files) / "JetBrains")

    if program_files_x86:
        roots.append(Path(program_files_x86) / "JetBrains")

    installations = []

    for root in roots:
        if not root.is_dir():
            continue

        try:
            for directory in root.iterdir():
                if not directory.is_dir():
                    continue

                if "intellij" not in directory.name.lower():
                    continue

                installation = _make_installation(
                    directory / "bin" / "idea64.exe"
                )

                if installation:
                    installations.append(installation)

        except OSError:
            continue

    return installations


def detect_intellij() -> IntelliJInstallation | None:
    """Detect Community, Ultimate or unified IntelliJ IDEA."""
    # First check PATH.
    executable = shutil.which("idea64.exe") or shutil.which("idea64")

    if executable:
        installation = _make_installation(Path(executable))

        if installation:
            return installation

    # Then check Windows registry entries.
    installations = _registry_installations()

    # Finally check common installation directories.
    installations.extend(_common_installations())

    if not installations:
        return None

    # Avoid reporting the same executable more than once.
    unique = {}

    for installation in installations:
        key = str(installation.executable).lower()
        unique[key] = installation

    # Prefer the first discovered installation.
    return next(iter(unique.values()))


def install_intellij() -> tuple[bool, str]:
    """Install IntelliJ only if it is not already installed."""
    existing = detect_intellij()

    if existing:
        return True, (
            "IntelliJ IDEA is already installed.\n"
            f"Edition: {existing.edition}\n"
            f"Version: {existing.version}\n"
            f"Location: {existing.executable}\n"
            "Installation skipped; existing installation was preserved."
        )

    print("\nINTELLIJ IDEA NOT DETECTED")
    print("IntelliJ IDEA is required for the workshop exercises.")
    print("\nWould you like to install it now? [Y/N]: ", end="", flush=True)

    try:
        answer = input().strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False, "Installation cancelled."

    if answer not in ("y", "yes"):
        return False, (
            "IntelliJ installation skipped.\n"
            f"Download it manually from: {DOWNLOAD_URL}"
        )

    winget = shutil.which("winget")

    if not winget:
        return False, (
            "Winget was not found. Automatic installation is unavailable.\n"
            f"Download IntelliJ IDEA manually from: {DOWNLOAD_URL}"
        )

    print("\nInstalling IntelliJ IDEA...")

    try:
        result = subprocess.run(
            [
                winget,
                "install",
                "--id",
                PACKAGE_ID,
                "--exact",
                "--accept-package-agreements",
                "--accept-source-agreements",
            ],
            check=False,
        )

        if result.returncode != 0:
            return False, (
                f"Winget returned exit code {result.returncode}.\n"
                f"You can install IntelliJ manually from: {DOWNLOAD_URL}"
            )

        installation = detect_intellij()

        if installation:
            return True, (
                "IntelliJ IDEA installation completed.\n"
                f"Edition: {installation.edition}\n"
                f"Version: {installation.version}\n"
                f"Location: {installation.executable}"
            )

        return True, (
            "Winget completed the installation command successfully, "
            "but IntelliJ could not yet be located.\n"
            "A restart or manual verification may be necessary."
        )

    except OSError as exc:
        return False, (
            f"Could not launch Winget: {exc}\n"
            f"Manual download: {DOWNLOAD_URL}"
        )
