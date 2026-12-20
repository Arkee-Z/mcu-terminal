@echo off
rem MCU Terminal Kit launcher.
rem Uses a per-process ExecutionPolicy bypass so it works on machines where
rem running .ps1 files is disabled. It does not change the system policy.
setlocal
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0mcu.ps1" %*
exit /b %ERRORLEVEL%
