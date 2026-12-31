@echo off
chcp 65001 >nul
rem Nhap dup de mo phan mem edit (trang web tren may, http://127.0.0.1:8765). Dong cua so nay de tat phan mem.
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\teo\AppData\Local\Programs\Python\Python39\python.exe"
if not exist "%PY%" set "PY=python"
set "PYTHONPATH=%~dp0_tools\_du_phong"
"%PY%" "%~dp0_tools\phan_mem.py"
pause
