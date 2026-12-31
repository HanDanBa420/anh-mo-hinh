@echo off
chcp 65001 >nul
rem Nhap dup de cai: hoi noi luu, tao Python rieng, cai goi, tai mau AI. Tat ca nam trong thu muc ban chon.
cd /d "%~dp0"
set "TIM="
for %%V in (3.9 3.10 3.11 3.12) do if not defined TIM py -%%V -c "import sys" >nul 2>nul && set "TIM=py -%%V"
if not defined TIM python -c "import sys; sys.exit(not (3,9) <= sys.version_info[:2] <= (3,12))" >nul 2>nul && set "TIM=python"
if not defined TIM (
  echo Chua thay Python 3.9 - 3.12. Tai o https://www.python.org/downloads/windows/ roi chay lai file nay.
  goto het
)
echo Dung %TIM%
echo Chon noi luu do tai ve trong bang vua hien...
powershell -NoProfile -STA -ExecutionPolicy Bypass -File "_tools\chon_noi_luu.ps1" -Goc "%~dp0." -Thu "%NOI_LUU%"
if errorlevel 1 goto het
call "_tools\moi_truong.bat"
if not defined DL goto loi
rem file tam luc tai cung de o do, khong dung o C
if not exist "%DL%\tam" mkdir "%DL%\tam"
set "TEMP=%DL%\tam"
set "TMP=%DL%\tam"
set "PIP_NO_CACHE_DIR=1"
set "PY=%DL%\venv\Scripts\python.exe"
if not exist "%PY%" %TIM% -m venv "%DL%\venv"
if not exist "%PY%" goto loi
"%PY%" -m pip install --upgrade pip
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto loi
"%PY%" "_tools\tai_mau.py"
if errorlevel 1 goto loi
echo.
echo Phan tu nghe loi bai hat can tai them khoang 2 GB, khong bat buoc.
set "TL="
set /p "TL=Go C roi Enter de tai, Enter khong de bo qua: "
if /i "%TL%"=="C" "%PY%" "_tools\tai_mau.py" --lyric
echo.
echo XONG. Nhap dup mo_phan_mem.bat de mo phan mem.
goto don
:loi
echo.
echo CHUA XONG. Doc dong loi o tren, kiem tra mang roi nhap dup lai file nay.
:don
if defined DL if exist "%DL%\tam" rmdir /s /q "%DL%\tam"
:het
pause
