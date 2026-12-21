@echo off
rem Cross-platform toolchain installer launcher for Windows.
rem Prefer the Python launcher (py -3), then python, then python3.
setlocal
where py >nul 2>nul
if not errorlevel 1 goto use_py
where python >nul 2>nul
if not errorlevel 1 goto use_python
where python3 >nul 2>nul
if not errorlevel 1 goto use_python3
echo ERROR: Python 3 not found. Install Python 3 from python.org and reopen the terminal. >&2
exit /b 1

:use_py
py -3 "%~dp0install_toolchain.py" %*
exit /b %ERRORLEVEL%

:use_python
python "%~dp0install_toolchain.py" %*
exit /b %ERRORLEVEL%

:use_python3
python3 "%~dp0install_toolchain.py" %*
exit /b %ERRORLEVEL%
