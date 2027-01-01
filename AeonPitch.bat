@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PYLAUNCHER_ALLOW_INSTALL="
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_NO_INPUT=1"
set "mode="
if /i "%~1"=="--check" set "mode=--check"
pushd "%~dp0" || goto :folder
set "pyenv=.venv\Scripts\python.exe"
if exist "%pyenv%" goto :run
echo Aeon Pitch - Buscando CPython 3.12 x64...
set "probe=import sys,sysconfig; sys.exit(0 if sys.implementation.name=='cpython' and sys.version_info[:2]==(3,12) and sysconfig.get_platform()=='win-amd64' else 1)"
py -3.12 -I -c "%probe%" >nul 2>&1
if not errorlevel 1 goto :launcher
python -I -c "%probe%" >nul 2>&1
if errorlevel 1 goto :python
python -I -m venv .venv
goto :created

:launcher
py -3.12 -I -m venv .venv
:created
if errorlevel 1 goto :venv
:run
"%pyenv%" -I tools\launch.py %mode%
if errorlevel 1 goto :failed
popd
exit /b 0

:python
echo Falta CPython 3.12 x64 con Tcl/Tk. Comprueba py -3.12 o python en PATH.
goto :failed
:venv
echo No se pudo crear .venv. Comprueba que la carpeta permita escritura.
:failed
popd
echo Aeon Pitch no pudo iniciar. Si .venv es incompatible, renombrala y vuelve a abrir.
goto :stop
:folder
echo No se pudo abrir la carpeta del proyecto. Extrae el ZIP completo antes de iniciar.
:stop
if not defined mode pause
exit /b 1
