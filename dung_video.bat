@echo off
chcp 65001 >nul
rem Nhap dup de dung video tu TAT CA anh doc trong "anh lam edit" (theo thu tu ten file).
rem Ket qua: ket qua\video\<TIEU_DE>_<giay>s.mp4 (+ ban _khong_nhac)
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\teo\AppData\Local\Programs\Python\Python39\python.exe"
if not exist "%PY%" set "PY=python"
set "PYTHONPATH=%~dp0_tools\_du_phong"

echo ==================== DUNG VIDEO ====================
echo Anh lay tu thu muc "anh lam edit" (bo anh ngang, dung theo thu tu ten file).
echo.
set "TIEU_DE="
set /p "TIEU_DE=Tieu de tieng Anh (vd TACTICAL MAID): "
set "TIEU_DE_NHAT="
set /p "TIEU_DE_NHAT=Tieu de tieng Nhat (Enter = bo qua): "
set "DO_DAI=20"
set /p "DO_DAI=Do dai giay (Enter = 20): "
echo.
echo Nhac: go ten bai (hoac 1 phan ten) trong thu muc "nhac", "ngau_nhien" = chon bua
set "NHAC="
set /p "NHAC=  (Enter = nhac va nhip video mau 7655): "
echo.
echo CHUYEN CANH: 1 = manh, don dap (cong thuc v7)
echo              2 = manh nhung cham, cat thua hon
echo              3 = nhe nhang (chill)
set "KIEU_CHUYEN=1"
set /p "KIEU_CHUYEN=  Chon (Enter = 1): "
echo.

set "PLAN=%~dp0_work\plan_tu_chay.json"
if exist "%PLAN%" del "%PLAN%"
"%PY%" "%~dp0_tools\tao_plan.py"
if not exist "%PLAN%" (
  echo Khong tao duoc ke hoach, xem loi o tren.
  goto xong
)
echo.
echo Dang dung video, mat vai phut...
"%PY%" "%~dp0_tools\beat_edit2.py" "%PLAN%"

:xong
echo.
echo Xong. Video nam trong: %~dp0ket qua\video
pause
