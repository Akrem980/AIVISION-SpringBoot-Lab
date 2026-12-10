"""Configure the toolkit's portable JDK and Maven without JAVA_HOME."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess

from .prerequisites import _tool_paths
from .maven_manager import MavenError, get_maven_environment, run_maven


def _add_user_path_windows(entries: list[Path]) -> tuple[bool, str]:
    """Add portable tool directories to the current user's PATH."""
    if os.name != "nt":
        return False, "Persistent user PATH configuration is supported on Windows only."

    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            "Environment",
            0,
            winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE,
        ) as key:
            try:
                current, value_type = winreg.QueryValueEx(key, "Path")
            except FileNotFoundError:
                current, value_type = "", winreg.REG_EXPAND_SZ

            current_parts = {
                p.strip().rstrip("\\/").casefold()
                for p in str(current).split(";")
                if p.strip()
            }

            additions = [
                str(entry)
                for entry in entries
                if str(entry).rstrip("\\/").casefold() not in current_parts
            ]

            if additions:
                new_value = ";".join(
                    [str(current).rstrip(";")] + additions
                ).strip(";")

                winreg.SetValueEx(
                    key, "Path", 0, value_type, new_value
                )

        # Update the current Python process PATH as well.
        for entry in entries:
            current_path = os.environ.get("PATH", "")

            existing = {
                p.rstrip("\\/").casefold()
                for p in current_path.split(os.pathsep)
                if p
            }

            if str(entry).rstrip("\\/").casefold() not in existing:
                os.environ["PATH"] = (
                    str(entry) + os.pathsep + current_path
                )

        return True, (
            "User PATH updated: "
            + ", ".join(str(p) for p in entries)
            + ". Open a new terminal for the persistent change to take effect."
        )

    except OSError as exc:
        return False, f"Could not update the current user's PATH: {exc}"


def configure_environment(root: Path) -> tuple[bool, list[str]]:
    """Configure portable Java and Maven and verify their executables."""
    root = root.resolve()

    jdk_root, maven_root = _tool_paths(root)

    java_bin = jdk_root / "bin"
    maven_bin = maven_root / "bin"

    java_exe = java_bin / (
        "java.exe" if os.name == "nt" else "java"
    )
    javac_exe = java_bin / (
        "javac.exe" if os.name == "nt" else "javac"
    )

    # Validate all required executables before changing PATH.
    missing = [
        executable
        for executable in (java_exe, javac_exe)
        if not executable.is_file()
    ]

    if missing:
        return False, [
            f"Required JDK executable not found: {path}"
            for path in missing
        ]

    try:
        # This also verifies that the bundled Maven launcher exists.
        env = get_maven_environment(root)
    except (FileNotFoundError, MavenError) as exc:
        return False, [str(exc)]

    if not maven_bin.is_dir():
        return False, [
            f"Required Maven directory not found: {maven_bin}"
        ]

    if os.name == "nt":
        ok, message = _add_user_path_windows(
            [java_bin, maven_bin]
        )

        if not ok:
            return False, [message]
    else:
        message = "Using bundled Java and Maven executables."

    checks: list[str] = []

    # Verify bundled Java and Java compiler.
    for name, executable in (
        ("java", java_exe),
        ("javac", javac_exe),
    ):
        try:
            result = subprocess.run(
                [str(executable), "-version"],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
                env=env,
            )

            output = (
                result.stdout or result.stderr
            ).strip().splitlines()

            checks.append(
                f"{name}: "
                f"{'OK' if result.returncode == 0 else 'FAILED'}"
                + (f" — {output[0]}" if output else "")
            )

        except (OSError, subprocess.TimeoutExpired) as exc:
            checks.append(f"{name}: FAILED — {exc}")

    # Verify Maven through the centralized Maven manager.
    try:
        result = run_maven(
            ["-version"],
            root=root,
            timeout=90,
        )

        output = (
            result.stdout or result.stderr
        ).strip().splitlines()

        checks.append(
            f"mvn: "
            f"{'OK' if result.returncode == 0 else 'FAILED'}"
            + (f" — {output[0]}" if output else "")
        )

        if result.returncode == 0:
            java_line = next(
                (
                    line.strip()
                    for line in output
                    if "Java version:" in line
                ),
                None,
            )

            if java_line:
                checks.append(f"  {java_line}")

    except (MavenError, FileNotFoundError) as exc:
        checks.append(f"mvn: FAILED — {exc}")

    # Ignore the indented informational Java-version line.
    success = all(
        ": OK" in line
        for line in checks
        if not line.startswith("  ")
    )

    return success, [message, *checks]