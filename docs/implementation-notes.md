# Implementation notes

## UI provenance

The following design choices were carried over from AIVISION-DEVOPS-LAB v3:

- RGB palette: cyan `(91,158,164)`, light cyan `(168,216,220)`, white `(235,245,246)`, dim `(140,155,160)`, green `(80,200,120)`, yellow `(230,190,90)`, red `(235,95,95)`.
- ANSI truecolor rendering and Windows ANSI initialization.
- Unicode-aware terminal display-width and padding logic.
- 86-character bordered menu geometry.
- Gradient progress bar from cyan to green.
- Status badges and a bordered System Brief.

The original DevOps project is not modified. DevOps-specific Docker operations were not copied into this new project.

## Next development stages

1. Add and validate the portable JDK 25 and Maven distributions.
2. Test current-user PATH persistence and fresh-terminal detection on Windows.
3. Improve IntelliJ detection across common install locations and verify Winget outcomes.
4. Verify Spring Initializr's Java 25 compatibility and generated Maven Wrapper.
5. Pre-populate a Maven dependency/plugin cache for offline builds if required.
6. Package as a Windows console executable using PyInstaller and test on a clean Windows machine without Python.
