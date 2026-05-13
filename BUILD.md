# Building FaithChartMaker.exe (for Tim)

Plain Python source goes in; a single `.exe` comes out that dad can run on his
Windows 11 PC without installing anything else.

## On a Windows machine

You'll need a Windows machine — PyInstaller produces a binary for the OS it
runs on, so you can't build a Windows `.exe` from your Mac. Options:

- An actual Windows 11 PC
- A Windows 11 VM (UTM / Parallels / VMware on Mac)
- A free Windows GitHub Actions runner (see "Build in CI" below)

### One-time setup

1. Install Python 3.11 (or newer) from python.org. Check **"Add Python to PATH"** during install.
2. Copy this `FaithChartMaker` folder to the Windows machine — USB stick, OneDrive, anything.

### Build

Double-click `build_windows.bat`. It will:

1. Create a `.venv` virtual environment
2. Install dependencies (`anthropic`, `python-docx`, `matplotlib`, `pyinstaller`)
3. Run PyInstaller with `--onefile --windowed --name FaithChartMaker`
4. Print the path to the built `.exe`

The build takes 2–5 minutes. The result is `dist\FaithChartMaker.exe` (~50 MB).
It's a single self-contained file — no install needed on the target machine.

### Smoke-test on the build machine

Double-click `dist\FaithChartMaker.exe`. The app window should open.

Click **Settings…** → paste a test Anthropic API key → **Save**.

Choose a `.docx` (e.g., the memoir after a Save-As from `.doc`), pick a chapter,
click **Read this chapter**. Wait 10–30 seconds. The people list should fill in.

Pick a subject, choose 4 or 5 generations, click **Generate chart**. The PNG
should land in the same folder as the Word document.

## Deploying to dad's PC

1. Copy `dist\FaithChartMaker.exe` to his Desktop (USB, OneDrive, email
   attachment — whatever you prefer).
2. The first time he runs it, **Windows SmartScreen** will warn him with
   "Windows protected your PC." This is normal for unsigned executables.
   Tell him to click **More info → Run anyway**. After that one click,
   it won't warn again.
3. Open the app once for him, click **Settings…**, paste his API key, **Save**.
   Now he never has to touch the key again.
4. Hand him the `USAGE.md` printout (or its contents in an email).

### Optional: avoid the SmartScreen warning permanently

Buy a code-signing certificate (~$100/year from a CA like Sectigo or DigiCert),
sign the `.exe` with `signtool.exe`. Worth it if you plan to update the app
often; overkill for a one-and-done family project.

## Build in CI (alternative)

If you don't have easy access to a Windows machine, push this folder to GitHub
and use a Windows runner. Minimal workflow:

```yaml
# .github/workflows/build-windows.yml
name: Build Windows
on:
  push: { branches: [main] }
  workflow_dispatch:
jobs:
  build:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.11" }
      - run: pip install -r FaithChartMaker/requirements.txt pyinstaller
      - run: pyinstaller --noconfirm --clean --onefile --windowed --name FaithChartMaker FaithChartMaker/app.py
      - uses: actions/upload-artifact@v4
        with:
          name: FaithChartMaker
          path: dist/FaithChartMaker.exe
```

GitHub builds the `.exe` in ~3 minutes; download from the Actions tab.

## What's in this folder

| File | Purpose |
|---|---|
| `app.py` | Tkinter GUI — the program's entry point |
| `extract.py` | Reads `.docx`, detects chapters, calls Claude to produce structured family JSON |
| `render.py` | Generic pedigree-chart renderer (matplotlib → PNG + PDF) |
| `schema.py` | `FamilyData` dataclass + validation |
| `config.py` | Reads/writes the API key in `%APPDATA%\FaithChartMaker\config.json` |
| `sample_smith_family.json` | Fictional sample family JSON for offline testing the renderer |
| `requirements.txt` | Python deps |
| `build_windows.bat` | The build script |
| `BUILD.md` | This file |
| `USAGE.md` | Plain-language instructions for dad |

## API cost note

Each "Read this chapter" call costs roughly **$0.02–$0.10** depending on chapter
length (Sonnet 4.6 pricing as of build time, with prompt caching on the system
prompt). Dad would have to read 100+ chapters in a month to spend $10 on the
API. Set a usage budget cap on the Anthropic console for safety.

## Updating the app later

1. Edit the Python files on your Mac
2. Push to git (or copy the folder back to Windows)
3. Re-run `build_windows.bat`
4. Email dad the new `FaithChartMaker.exe` — he just drops it on his Desktop,
   replacing the old one

No installer, no migration, no version conflicts.
