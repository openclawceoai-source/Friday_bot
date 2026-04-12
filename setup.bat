@echo off
setlocal EnableDelayedExpansion

echo.
echo  ====================================================
echo   RichLogic Automation - Windows Setup
echo  ====================================================
echo.

:: ── Check Python ─────────────────────────────────────────────────────────────
echo [1/6] Checking Python installation...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo  ERROR: Python is not installed or not in your PATH.
    echo.
    echo  Please install Python 3.9 or newer from:
    echo    https://www.python.org/downloads/
    echo.
    echo  IMPORTANT: During installation, check the box that says
    echo  "Add Python to PATH"
    echo.
    pause
    exit /b 1
)

for /f "tokens=*" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo   Found: %PYVER%

:: ── Create virtual environment ────────────────────────────────────────────────
echo.
echo [2/6] Creating virtual environment (venv)...
if exist venv (
    echo   Virtual environment already exists, skipping creation.
) else (
    python -m venv venv
    if %errorlevel% neq 0 (
        echo.
        echo  ERROR: Failed to create virtual environment.
        echo  Make sure the 'venv' module is available (it ships with Python 3.3+).
        pause
        exit /b 1
    )
    echo   Created: venv\
)

:: ── Activate and install requirements ────────────────────────────────────────
echo.
echo [3/6] Installing requirements (this may take a minute)...
call venv\Scripts\activate.bat

python -m pip install --upgrade pip --quiet
if %errorlevel% neq 0 (
    echo.
    echo  WARNING: Could not upgrade pip, continuing anyway...
)

pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo.
    echo  ERROR: Failed to install one or more packages.
    echo  Check your internet connection and try again.
    pause
    exit /b 1
)
echo   All packages installed successfully.

:: ── Create .env file ──────────────────────────────────────────────────────────
echo.
echo [4/6] Setting up configuration file...
if exist .env (
    echo   .env already exists, skipping. Edit it to update your API keys.
) else (
    copy .env.example .env >nul
    echo   Created .env from .env.example
    echo   IMPORTANT: Open .env in Notepad and fill in your API keys!
)

:: ── Create folders ────────────────────────────────────────────────────────────
echo.
echo [5/6] Creating required folders...
if not exist data (
    mkdir data
    echo   Created: data\
) else (
    echo   data\ already exists.
)

if not exist downloads (
    mkdir downloads
    echo   Created: downloads\
) else (
    echo   downloads\ already exists.
)

:: ── Final message ─────────────────────────────────────────────────────────────
echo.
echo [6/6] Setup complete!
echo.
echo  ====================================================
echo   NEXT STEPS:
echo  ====================================================
echo.
echo   1. Open the .env file in Notepad and add your API keys.
echo      (Right-click .env, choose "Open with" > Notepad)
echo.
echo   2. To run the full automation pipeline:
echo        venv\Scripts\activate
echo        python run.py
echo.
echo   3. To run individual agents:
echo        python run.py --scout       (find viral videos)
echo        python run.py --download    (download them)
echo        python run.py --analyze     (analyze trends)
echo        python run.py --monitor     (watch competitors)
echo.
echo   4. To schedule automatic runs every 6 hours:
echo        python run.py --schedule
echo.
echo  ====================================================
echo.
pause
