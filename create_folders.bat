@echo off
REM create_folders.bat - RichLogic Automation
REM Creates all required directories for the AI video generation pipeline.
REM Run this once before using video_generator.py for the first time.

echo.
echo  ================================================
echo   RichLogic - Creating Video Pipeline Folders
echo  ================================================
echo.

REM ── Data folders ──────────────────────────────────────────────────────────
if not exist "data"           mkdir data           && echo  [OK] data\
if not exist "data\scripts"   mkdir data\scripts   && echo  [OK] data\scripts\

REM ── Downloads (existing pipeline) ─────────────────────────────────────────
if not exist "downloads"              mkdir downloads              && echo  [OK] downloads\
if not exist "downloads\youtube"      mkdir downloads\youtube      && echo  [OK] downloads\youtube\
if not exist "downloads\instagram"    mkdir downloads\instagram    && echo  [OK] downloads\instagram\

REM ── Video generation folders ───────────────────────────────────────────────
if not exist "videos"                 mkdir videos                 && echo  [OK] videos\
if not exist "videos\output"          mkdir videos\output          && echo  [OK] videos\output\
if not exist "videos\audio"           mkdir videos\audio           && echo  [OK] videos\audio\
if not exist "videos\footage"         mkdir videos\footage         && echo  [OK] videos\footage\
if not exist "videos\youtube"         mkdir videos\youtube         && echo  [OK] videos\youtube\

echo.
echo  ================================================
echo   All folders ready!
echo.
echo   Next steps:
echo     1. Copy .env.example to .env
echo     2. Add your OPENAI_API_KEY and PEXELS_API_KEY
echo     3. Run: pip install -r requirements.txt
echo     4. Run: python run.py --generate
echo  ================================================
echo.
pause
