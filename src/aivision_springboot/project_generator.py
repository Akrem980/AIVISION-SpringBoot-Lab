
"""Generate the workshop starter project using the official Spring Initializr."""
from __future__ import annotations

from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request
import zipfile


INITIALIZR_URL = "https://start.spring.io/starter.zip"
DOWNLOAD_TIMEOUT = 90

PARAMS = {
    "type": "maven-project",
    "language": "java",
    "groupId": "tn.aivision",
    "artifactId": "aivision-workshop",
    "name": "AIVISION Workshop",
    "packageName": "tn.aivision.workshop",
    "packaging": "jar",
    "javaVersion": "25",
    "dependencies": "web",
}

REQUIRED_FILES = (
    "pom.xml",
    "mvnw",
    "mvnw.cmd",
    ".mvn/wrapper/maven-wrapper.properties",
)


def _validate_archive(archive: Path) -> tuple[bool, str]:
    """Verify the downloaded archive and reject unsafe paths."""
    if not archive.is_file():
        return False, "Downloaded archive was not created."

    if not zipfile.is_zipfile(archive):
        return False, "Spring Initializr did not return a valid ZIP archive."

    try:
        with zipfile.ZipFile(archive) as zf:
            members = zf.infolist()

            if not members:
                return False, "Spring Initializr returned an empty archive."

            for member in members:
                target = (Path("/") / member.filename).resolve()

                # Reject absolute paths and parent-directory traversal.
                if Path(member.filename).is_absolute() or ".." in Path(member.filename).parts:
                    return False, "Unsafe path detected in downloaded archive."

            names = {
                member.filename.replace("\\", "/").lstrip("/")
                for member in members
            }

            missing = [
                name for name in REQUIRED_FILES
                if name not in names
            ]

            if missing:
                return False, (
                    "Generated archive is missing required files: "
                    + ", ".join(missing)
                )

    except (zipfile.BadZipFile, OSError) as exc:
        return False, f"Could not inspect downloaded archive: {exc}"

    return True, "Archive validation passed."


def _extract_archive(archive: Path, destination: Path) -> None:
    """Extract a validated archive without allowing path traversal."""
    base = destination.resolve()

    with zipfile.ZipFile(archive) as zf:
        for member in zf.infolist():
            target = (destination / member.filename).resolve()

            if base not in target.parents and target != base:
                raise ValueError(
                    f"Unsafe archive entry detected: {member.filename}"
                )

        zf.extractall(destination)


def generate_project(workspace: Path) -> tuple[bool, str]:
    """Download and generate the AIVISION Spring Boot starter project."""
    workspace = Path(workspace).expanduser().resolve()
    destination = workspace / "aivision-workshop"
    archive = workspace / "aivision-workshop-initializr.zip"

    # Do not overwrite an existing project.
    if destination.exists():
        if not destination.is_dir():
            return False, (
                f"Project destination exists but is not a directory: "
                f"{destination}"
            )

        if any(destination.iterdir()):
            return False, (
                f"Project already exists at {destination}; "
                "nothing was overwritten."
            )

    try:
        workspace.mkdir(parents=True, exist_ok=True)

        url = (
            INITIALIZR_URL
            + "?"
            + urllib.parse.urlencode(PARAMS)
        )

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "AIVISION-SpringBoot-Lab/0.1",
                "Accept": "application/zip",
            },
        )

        # Download the project archive.
        with urllib.request.urlopen(
            request,
            timeout=DOWNLOAD_TIMEOUT,
        ) as response:

            content_type = response.headers.get("Content-Type", "")

            with archive.open("wb") as output:
                while True:
                    chunk = response.read(1024 * 1024)

                    if not chunk:
                        break

                    output.write(chunk)

        # Validate before extraction.
        valid, message = _validate_archive(archive)

        if not valid:
            return False, message

        destination.mkdir(parents=True, exist_ok=True)

        _extract_archive(archive, destination)

        # Verify extracted project files.
        missing = [
            name
            for name in REQUIRED_FILES
            if not (destination / name).is_file()
        ]

        if missing:
            return False, (
                "Project extraction completed, but required files "
                "are missing: " + ", ".join(missing)
            )

        return True, (
            "Spring Boot project generated successfully.\n"
            f"Location: {destination}\n"
            "Java: 25\n"
            "Build tool: Maven Wrapper\n"
            "Dependency: Spring Web"
        )

    except urllib.error.HTTPError as exc:
        return False, (
            f"Spring Initializr returned HTTP {exc.code}: {exc.reason}"
        )

    except urllib.error.URLError as exc:
        return False, (
            f"Could not connect to Spring Initializr: {exc.reason}"
        )

    except TimeoutError:
        return False, (
            "Spring Initializr request timed out. Check your internet connection."
        )

    except (OSError, zipfile.BadZipFile, ValueError) as exc:
        return False, f"Project generation failed: {exc}"

    except Exception as exc:
        return False, f"Unexpected project generation error: {exc}"

    finally:
        archive.unlink(missing_ok=True)
