@echo off
chcp 65001 >nul
rem Nhap dup de mo phan mem edit (trang web tren may, http://127.0.0.1:8765). Dong cua so nay de tat phan mem.
call "%~dp0_tools\moi_truong.bat"
set "PYTHONPATH=%~dp0_tools\_du_phong"
rem XUONG_BAT: cho phan mem biet co the tu mo lai (ma thoat 75) sau khi cap nhat
set "XUONG_BAT=1"
set "MO="
:lai
"%PY%" "%~dp0_tools\phan_mem.py" %MO%
if not "%errorlevel%"=="75" goto het
set "MO=--khong_mo"
goto lai
:het
pause
