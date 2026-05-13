@echo off
REM Build FaithChartMaker.exe on a Windows machine.
REM
REM Prerequisites:
REM   - Python 3.11 or newer installed and on PATH
REM   - Run this from the FaithChartMaker folder
REM
REM Output: dist\FaithChartMaker.exe

setlocal
cd /d "%~dp0"

echo === Creating virtual environment ===
python -m venv .venv || goto :fail
call .venv\Scripts\activate || goto :fail

echo === Installing dependencies ===
python -m pip install --upgrade pip || goto :fail
pip install -r requirements.txt pyinstaller || goto :fail

echo === Building the EXE ===
REM --collect-all matplotlib bundles all the backend modules and data files
REM (fonts, mpl-data) that matplotlib loads dynamically at runtime. Without
REM this, PyInstaller's static analysis misses them and you get
REM "No module named matplotlib.backends.backend_*" when rendering.
REM
REM --collect-all anthropic does the same for the Anthropic SDK, which has
REM its own dynamic imports for streaming, types, and resources.
pyinstaller ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --windowed ^
    --name FaithChartMaker ^
    --collect-all matplotlib ^
    --collect-all anthropic ^
    --collect-all docx ^
    app.py ^
    || goto :fail

echo.
echo === DONE ===
echo Built: %CD%\dist\FaithChartMaker.exe
echo.
pause
exit /b 0

:fail
echo.
echo *** BUILD FAILED ***
echo.
pause
exit /b 1
