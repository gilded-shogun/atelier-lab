@echo off
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 goto python
uv run --python 3.14 --no-project --with-requirements requirements.txt python app.py
if errorlevel 1 pause
exit /b
:python
if not exist .venv\Scripts\python.exe py -3.14 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt && .venv\Scripts\python.exe app.py
if errorlevel 1 pause
