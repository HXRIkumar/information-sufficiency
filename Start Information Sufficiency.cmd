@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
set "PYTHONNOUSERSITE=1"
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "HF_HUB_OFFLINE=1"
if not exist ".venv\Scripts\python.exe" goto setup
".venv\Scripts\python.exe" -c "import arff, sklearn, fastapi, uvicorn, pandas" >nul 2>&1
if not errorlevel 1 goto start
:setup
echo Preparing the local Python environment. First use needs internet access.
where uv >nul 2>&1
if errorlevel 1 goto pip
uv sync --frozen --inexact --extra web --python 3.12
if errorlevel 1 goto fail
goto start
:pip
py -3.12 -m venv .venv
if not errorlevel 1 goto packages
python -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto fail
python -m venv .venv
if errorlevel 1 goto fail
:packages
".venv\Scripts\python.exe" -m pip install ".[web]"
if errorlevel 1 goto fail
:start
".venv\Scripts\python.exe" -m aura_proto.lab.launch
if errorlevel 1 goto fail
exit /b 0
:fail
echo Install Python 3.12 or uv, then try again. See README.md for help.
echo You can open Information-Sufficiency.html without Python.
pause
exit /b 1
