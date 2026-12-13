@echo off
setlocal
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
where uv >nul 2>nul
if errorlevel 1 goto normal
uv run --no-project --with-requirements requirements.txt --python 3.14 python app.py --organizer
if not errorlevel 1 goto done
:normal
py -3 -m pip install -r requirements.txt && py -3 app.py --organizer
:done
pause
