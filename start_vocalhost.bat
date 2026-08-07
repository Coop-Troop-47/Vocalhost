@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Creating Vocalhost's private Python environment...
  py -3.11 -m venv .venv || goto :error
)

call ".venv\Scripts\activate.bat" || goto :error
python -c "import gradio, requests" >nul 2>&1
if errorlevel 1 (
  echo Installing the Vocalhost interface. This may take a moment...
  python -m pip install -r requirements.txt || goto :error
)

python app.py
if errorlevel 1 goto :error
exit /b 0

:error
echo.
echo Vocalhost could not start. Read the message above, then see README.md.
pause
exit /b 1
