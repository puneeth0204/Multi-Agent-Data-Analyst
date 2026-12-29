@echo off
cd /d "%~dp0"
py -3.12 -m unittest -v
if errorlevel 1 goto end
py -3.12 app.py
:end
pause
