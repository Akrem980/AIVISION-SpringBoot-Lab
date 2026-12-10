"""Initial prerequisite detection for the Spring Boot workshop."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import platform
import shutil
import subprocess

from .maven_manager import check_maven
from .intellij_manager import detect_intellij


@dataclass
class Check:
    name: str
    status: str
    details: str
    required: bool = True


def _run(args: list[str], timeout: int = 12) -> tuple[int, str]:
    """Run a native executable and capture its output."""
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return result.returncode, (
            result.stdout or result.stderr
        ).strip()

    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)


def _tool_paths(root: Path) -> tuple[Path, Path]:
    """Locate the bundled JDK and Maven directories."""
    root = Path(root)

    jdk = root / "tools" / "jdk-25"
    maven = root / "tools" / "apache-maven"

    # Accept versioned extracted folder names.
    if not jdk.exists():
        candidates = sorted(
            (root / "tools").glob("jdk-25*")
        )
        if candidates:
            jdk = candidates[0]

    if not maven.exists():
        candidates = sorted(
            (root / "tools").glob("apache-maven-*")
        )
        if candidates:
            maven = candidates[0]

    return jdk, maven


def _user_path_has(entries: list[Path]) -> bool:
    """True if every entry is in the current user's persistent PATH (Windows)."""
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            current, _ = winreg.QueryValueEx(key, "Path")
    except OSError:
        return False
    parts = {p.strip().rstrip("\\/").casefold() for p in str(current).split(";") if p.strip()}
    return all(str(e).rstrip("\\/").casefold() in parts for e in entries)


def collect_checks(root: Path) -> list[Check]:
    """Collect prerequisite checks for the workshop environment."""
    root = Path(root).resolve()

    checks: list[Check] = []

    # Operating system
    checks.append(
        Check(
            "Operating system",
            "INFO",
            f"{platform.system()} {platform.release()}",
            False,
        )
    )

    # Bundled JDK 25
    jdk_root, _ = _tool_paths(root)

    java_bin = jdk_root / "bin" / (
        "java.exe" if os.name == "nt" else "java"
    )

    javac_bin = jdk_root / "bin" / (
        "javac.exe" if os.name == "nt" else "javac"
    )

    if java_bin.is_file() and javac_bin.is_file():
        code, output = _run(
            [str(java_bin), "-version"]
        )

        version_text = output or "JDK executable found"

        is_25 = (
            "25." in version_text
            or 'version "25' in version_text
        )

        checks.append(
            Check(
                "Bundled JDK 25",
                "PASS" if code == 0 and is_25 else "FAIL",
                version_text.replace("\n", " "),
            )
        )

    else:
        checks.append(
            Check(
                "Bundled JDK 25",
                "FAIL",
                f"Expected JDK executables at {jdk_root}",
            )
        )

    # Bundled Maven
    try:
        maven_ok, maven_details = check_maven(root)

        checks.append(
            Check(
                "Bundled Maven",
                "PASS" if maven_ok else "FAIL",
                maven_details.replace("\n", " "),
            )
        )

    except Exception as exc:
        checks.append(
            Check(
                "Bundled Maven",
                "FAIL",
                f"Maven check failed: {exc}",
            )
        )

    # Persistent user PATH (set by "Setup portable environment")
    jdk_dir, maven_dir = _tool_paths(root)
    in_path = _user_path_has([jdk_dir / "bin", maven_dir / "bin"])
    checks.append(
        Check(
            "User PATH",
            "PASS" if in_path else "WARNING",
            "JDK and Maven bin folders are in your user PATH"
            if in_path else "Not configured; run option 2 (Setup portable environment).",
            False,
        )
    )

    # Windows Package Manager
    winget = shutil.which("winget")

    checks.append(
        Check(
            "Windows Package Manager",
            "PASS" if winget else "WARNING",
            winget or (
                "winget not found; IntelliJ installation "
                "will require manual setup."
            ),
            False,
        )
    )

    # IntelliJ IDEA: Community, Ultimate, or unified edition
    try:
        intellij = detect_intellij()

        if intellij:
            checks.append(
                Check(
                    "IntelliJ IDEA",
                    "PASS",
                    (
                        f"{intellij.edition} "
                        f"{intellij.version} — "
                        f"{intellij.executable}"
                    ),
                    False,
                )
            )
        else:
            checks.append(
                Check(
                    "IntelliJ IDEA",
                    "WARNING",
                    (
                        "Not detected; installation can be "
                        "offered during environment setup."
                    ),
                    False,
                )
            )

    except Exception as exc:
        checks.append(
            Check(
                "IntelliJ IDEA",
                "WARNING",
                f"Detection failed: {exc}",
                False,
            )
        )

    # Workspace
    workspace = root / "workspace"

    checks.append(
        Check(
            "Workspace",
            "PASS" if workspace.exists() else "WARNING",
            str(workspace),
            False,
        )
    )

    return checks