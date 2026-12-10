# AIVISION Spring Boot Lab: Preparation Toolkit

A Windows toolkit that prepares student laptops for the AIVISION Spring Boot workshop. It checks the machine, sets up a **portable JDK 25 and Maven** that ship with the toolkit, installs IntelliJ IDEA, generates a Spring Boot starter project and writes a readiness report.

Students run it as a single `.exe`. **They do not need Python, Java or Maven installed.**

The terminal interface follows the AIVISION-DEVOPS-LAB style: gradient wordmark, 86-column bordered boxes, status badges, progress bars and a System Brief.

---

## For students

1. Download the zip and **right-click → Extract All** to a short path such as `C:\AIVISION\`.
   - Do not run the exe from inside the zip.
   - Avoid OneDrive-synced folders (Desktop and Documents are often synced) and very long paths.
2. Open the folder and double-click **`AIVISION-SPRINGBOOT-LAB.exe`**.
3. If Windows shows *"Windows protected your PC"*, click **More info → Run anyway**. The app is not digitally signed, which is what triggers this warning.
4. Run the menu options **1 → 5 in order**.
5. Open a **new** terminal and run `java -version`. It should report version 25.

You need about **5 GB of free disk space** and an internet connection (Spring Initializr, Winget, and Maven dependencies on the first build).

If any step shows a red `[FAIL]`, take a screenshot and send it to the organizers.

### Menu options

| # | Option | What it does |
|---|--------|--------------|
| 1 | Check prerequisites | Checks the bundled JDK 25 and Maven, the user PATH, Winget, IntelliJ IDEA and the workspace folder |
| 2 | Setup portable environment | Adds the bundled JDK and Maven `bin` folders to the **current user's** PATH. It does not create or change `JAVA_HOME`, and existing PATH entries are kept |
| 3 | Install IntelliJ IDEA | Installs IntelliJ IDEA Community with Winget. If IntelliJ is already installed, it is detected and left untouched |
| 4 | Generate Spring Boot project | Downloads a starter project from the official Spring Initializr into `workspace\`. Existing non-empty project folders are never overwritten |
| 5 | Generate readiness report | Shows the full report in the terminal and saves `readiness-report.txt` and `readiness-report.json` in `reports\` |
| 6 | Exit | Closes the toolkit |

The **System Brief** at the bottom of the menu shows the bundled Java and Maven status, whether IntelliJ was detected, and whether the PATH is `Configured` or `Not Set`.

> The JDK and Maven are "Ready" as soon as they exist in `tools\`. The PATH entries are only added by option 2, so a new terminal will find `java` and `mvn` only after that step.

---

## Package layout

This is the layout students receive:

```text
AIVISION-SPRINGBOOT-LAB/
├── AIVISION-SPRINGBOOT-LAB.exe
├── config/
│   └── settings.toml
├── tools/
│   ├── jdk-25/
│   ├── apache-maven/
│   └── maven-repository/
├── workspace/
├── reports/
└── logs/
```

The exe finds `tools\` and `config\` **next to itself**, so keep it in the top-level folder. Paths that contain spaces (for example `C:\Users\first last\Desktop\3 GL\...`) are supported.

---

## For maintainers

### Repository layout

The Git repository contains the source only. The JDK and Maven are too large for GitHub (single files are limited to 100 MB), so they are supplied separately.

```text
AIVISION-SPRINGBOOT-LAB/
├── main.py
├── requirements.txt
├── config/settings.toml
├── src/aivision_springboot/
│   ├── cli.py                # menu, commands and box rendering
│   ├── ui.py                 # colors, banner, progress bar, display-width helpers
│   ├── paths.py              # toolkit root (works from source and from the exe)
│   ├── prerequisites.py      # prerequisite checks
│   ├── environment.py        # user PATH setup
│   ├── maven_manager.py      # runs the bundled Maven
│   ├── intellij_manager.py   # IntelliJ detection and Winget install
│   ├── project_generator.py  # Spring Initializr download
│   └── readiness.py          # readiness report (txt + json)
├── docs/implementation-notes.md
├── tools/                    # empty in Git (.gitkeep)
├── workspace/                # empty in Git (.gitkeep)
├── reports/
└── logs/
```

### Getting the portable tools

Place these in `tools\` before running or packaging:

| Tool | Version used | Folder |
|------|--------------|--------|
| JDK (Windows x64) | 25.0.4.1 LTS | `tools\jdk-25\` (must contain `bin\java.exe`) |
| Apache Maven | 3.9.16 | `tools\apache-maven\` (must contain `bin\mvn.cmd`) |

A versioned Maven folder name such as `apache-maven-3.9.16` is also detected. Do not nest an extra folder level (for example `tools\apache-maven\apache-maven-3.9.16\bin`). `tools\maven-repository\` is reserved for pre-loading Maven dependencies and is currently empty.

### Run from source

Requirements: Windows 10/11 x64 and Python 3.11+ (developers only). The runtime uses the Python standard library only.

```powershell
python main.py            # interactive menu
python main.py check      # option 1
python main.py setup      # option 2
python main.py intellij   # option 3
python main.py generate   # option 4
python main.py status     # option 5 (readiness report)
```

### Build the executable

```powershell
python -m pip install pyinstaller
pyinstaller --onefile --clean --name AIVISION-SPRINGBOOT-LAB --paths src --console main.py
```

The result is `dist\AIVISION-SPRINGBOOT-LAB.exe`. Rebuild it after **every** change to the Python code. The exe does not read the `.py` files.

### Prepare and publish a release

1. Copy `dist\AIVISION-SPRINGBOOT-LAB.exe` into the toolkit folder, next to `tools\` and `config\`.
2. Remove everything students should not receive:
   `build\`, `dist\`, `*.spec`, `__pycache__\`, `.gitignore`, `docs\`, the generated project in `workspace\`, and the files in `reports\` and `logs\` (keep the empty folders).
3. Test the zip on a clean machine or Windows Sandbox with no Python or Java, from a path that contains spaces. Run options 1 to 5.
4. Zip the folder. Expect roughly 250-300 MB.
5. Publish the zip as a **GitHub Release** asset (up to 2 GB) or share it through the club's classroom. Do not commit the zip or the exe to the repository.

---

## Spring Initializr configuration

| Setting | Value |
|---------|-------|
| Group | `tn.aivision` |
| Artifact | `aivision-workshop` |
| Name | `AIVISION Workshop` |
| Package | `tn.aivision.workshop` |
| Packaging | JAR |
| Build / Language | Maven / Java |
| Java | 25 |
| Dependency | Spring Web |
| Spring Boot version | chosen by Spring Initializr (not hardcoded) |

The generated project includes the Maven Wrapper (`mvnw`, `mvnw.cmd`).

---

## Troubleshooting

| Problem | Likely cause and fix |
|---------|----------------------|
| *Windows protected your PC* | Expected for an unsigned exe. Click **More info → Run anyway**. You can also tick **Unblock** in the zip's Properties before extracting |
| `Bundled JDK` or `Bundled Maven` fails | The folders in `tools\` are missing or nested. Re-extract to a short path such as `C:\AIVISION\` and check `tools\jdk-25\bin\java.exe` and `tools\apache-maven\bin\mvn.cmd` |
| Paths point into `AppData\Local\Temp` | An old exe build that predates the root-path fix. Rebuild the exe |
| `java -version` shows an older version | Another Java is on the system PATH, which is searched before the user PATH. Open a **new** terminal after option 2, and remove or reorder the older entry |
| `PATH: Not Set` after option 2 | Check the messages in the setup box. If you moved the folder after running option 2, run option 2 again |
| Option 3 fails | `winget` is missing, slow or needs approval. Install IntelliJ IDEA Community manually from jetbrains.com |
| Option 4 fails | No internet, or `start.spring.io` is blocked by the network |
| Maven command timed out | A slow first start on a machine with active antivirus scanning. Run the check again |
| First build is slow | Maven downloads dependencies on the first build. Many students on one network can be slow, so try to pre-load `tools\maven-repository` |

---

## Design notes

- The toolkit intentionally does not use `JAVA_HOME`.
- PATH changes apply to the **current Windows user**, not the machine-wide system PATH.
- The JDK and Maven are portable distributions bundled with the toolkit, not installed globally.
- IntelliJ IDEA is installed separately through Winget.
- Colors are plain ANSI escape codes and need no extra Python package. Windows Terminal or PowerShell gives the best result.

More background is in `docs/implementation-notes.md`.
