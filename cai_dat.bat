@echo off
chcp 65001 >nul
rem Nhap dup 1 lan de cai: tao Python rieng trong .venv, cai goi, tai mau AI. Khong dung toi phan khac cua may.
cd /d "%~dp0"
set "TIM="
for %%V in (3.9 3.10 3.11 3.12) do if not defined TIM py -%%V -c "import sys" >nul 2>nul && set "TIM=py -%%V"
if not defined TIM python -c "import sys; sys.exit(not (3,9) <= sys.version_info[:2] <= (3,12))" >nul 2>nul && set "TIM=python"
if not defined TIM (
  echo Chua thay Python 3.9 - 3.12. Tai o https://www.python.org/downloads/windows/ roi chay lai file nay.
  goto het
)
echo Dung %TIM%
if not exist ".venv\Scripts\python.exe" %TIM% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto loi
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto loi
".venv\Scripts\python.exe" "_tools\tai_mau.py"
if errorlevel 1 goto loi
echo.
echo XONG. Nhap dup mo_phan_mem.bat de mo phan mem.
goto het
:loi
echo.
echo CHUA XONG. Doc dong loi o tren, kiem tra mang roi nhap dup lai file nay.
:het
pause
