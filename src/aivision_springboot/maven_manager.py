"""Centralized Maven management for the AIVISION Spring Boot Lab.

This module locates the Maven distribution bundled with the project and runs
its launcher using the bundled JDK. It does not create or modify JAVA_HOME.
On Windows, .cmd launchers are invoked through cmd.exe.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
from typing import Sequence

from .paths import app_root


class MavenError(RuntimeError):
    """Raised when Maven cannot be located or a Maven command fails."""


def _project_root(root: Path | str | None = None) -> Path:
    """Return the project root.

    If root is omitted, derive it from this file:
    <project>/src/aivision_springboot/maven_manager.py
    """
    if root is not None:
        return Path(root).expanduser().resolve()
    return app_root()


def get_maven_path(root: Path | str | None = None) -> Path:
    """Return the bundled Maven launcher path or raise FileNotFoundError."""
    project = _project_root(root)
    tools_dir = project / "tools"
    candidates = [
        tools_dir / "apache-maven" / "bin",
        *sorted(tools_dir.glob("apache-maven-*/bin")),
    ]

    launcher_name = "mvn.cmd" if os.name == "nt" else "mvn"
    for bin_dir in candidates:
        launcher = bin_dir / launcher_name
        if launcher.is_file():
            return launcher

    expected = tools_dir / "apache-maven" / "bin" / launcher_name
    raise FileNotFoundError(
        f"Bundled Maven launcher was not found. Expected: {expected}"
    )


def get_java_path(root: Path | str | None = None) -> Path:
    """Return the bundled Java executable path or raise FileNotFoundError."""
    project = _project_root(root)
    tools_dir = project / "tools"
    candidates = [
        tools_dir / "jdk-25",
        *sorted(tools_dir.glob("jdk-25*")),
    ]

    executable_name = "java.exe" if os.name == "nt" else "java"
    for jdk_dir in candidates:
        executable = jdk_dir / "bin" / executable_name
        if executable.is_file():
            return executable

    expected = tools_dir / "jdk-25" / "bin" / executable_name
    raise FileNotFoundError(
        f"Bundled JDK executable was not found. Expected: {expected}"
    )


def get_maven_environment(root: Path | str | None = None) -> dict[str, str]:
    """Build a child-process environment that prioritizes the bundled JDK.

    JAVA_HOME is deliberately removed from the child environment so an
    external JAVA_HOME cannot override the bundled JDK. The user's actual
    environment and persistent settings are not modified.
    """
    project = _project_root(root)
    maven_launcher = get_maven_path(project)
    java_executable = get_java_path(project)

    env = os.environ.copy()
    env.pop("JAVA_HOME", None)

    java_bin = java_executable.parent
    maven_bin = maven_launcher.parent

    existing_path = env.get("PATH", "")
    env["PATH"] = os.pathsep.join(
        part for part in (str(java_bin), str(maven_bin), existing_path) if part
    )
    return env


def _command_for_launcher(
    launcher: Path,
    arguments: Sequence[str],
) -> list[str] | str:
    """Build a platform-appropriate command line for Maven."""
    args = [str(arg) for arg in arguments]

    if os.name == "nt" and launcher.suffix.lower() in {".cmd", ".bat"}:
        # Paths such as "C:\\Users\\first last\\..." contain spaces, so the
        # launcher must stay quoted. Build ONE string for cmd.exe: with /s,
        # cmd strips only the outer pair of quotes and keeps the inner ones.
        # (Passing a list here makes Python escape the quotes as \" , which
        # cmd.exe does not understand.)
        inner = subprocess.list2cmdline([str(launcher), *args])
        return f'cmd.exe /d /s /c "{inner}"'

    return [str(launcher), *args]


def run_maven(
    arguments: Sequence[str],
    root: Path | str | None = None,
    *,
    timeout: int = 120,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run the bundled Maven launcher and return the completed process.

    Example:
        result = run_maven(["-version"], root=project_root)

    When check=True, a non-zero exit status raises MavenError.
    """
    project = _project_root(root)
    launcher = get_maven_path(project)
    env = get_maven_environment(project)
    command = _command_for_launcher(launcher, arguments)

    try:
        result = subprocess.run(
            command,
            cwd=str(project),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise MavenError(
            f"Maven command timed out after {timeout} seconds: "
            f"{' '.join(map(str, arguments))}"
        ) from exc
    except OSError as exc:
        raise MavenError(f"Could not start Maven: {exc}") from exc

    if check and result.returncode != 0:
        output = (result.stdout or "") + (result.stderr or "")
        raise MavenError(
            f"Maven exited with code {result.returncode}.\n{output.strip()}"
        )

    return result


def check_maven(root: Path | str | None = None) -> tuple[bool, str]:
    """Check the bundled Maven installation and return (success, details)."""
    try:
        result = run_maven(["-version"], root=root, timeout=90)
    except (FileNotFoundError, MavenError) as exc:
        return False, str(exc)

    output = (result.stdout or result.stderr or "").strip()
    if result.returncode != 0:
        return False, output or f"Maven exited with code {result.returncode}."

    lines = output.splitlines()
    summary = "\n".join(lines[:4])
    return True, summary or "Maven is available."


def get_maven_version(root: Path | str | None = None) -> str:
    """Return Maven's version output, raising MavenError if unavailable."""
    success, details = check_maven(root)
    if not success:
        raise MavenError(details)
    return details