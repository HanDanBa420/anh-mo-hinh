@echo off
chcp 65001 >nul
rem Nhap dup de mo phan mem edit (trang web tren may, http://127.0.0.1:8765). Dong cua so nay de tat phan mem.
call "%~dp0_tools\moi_truong.bat"
set "PYTHONPATH=%~dp0_tools\_du_phong"
"%PY%" "%~dp0_tools\phan_mem.py"
pause
