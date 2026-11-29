@echo off
cd /d "%~dp0"
services\api\.venv\Scripts\python.exe scripts\project_dashboard.py --serve --open --port 8765
pause
