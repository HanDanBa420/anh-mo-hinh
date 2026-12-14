@echo off
rem Cach 1: nhap dup file nay -> rua TAT CA file .dng trong thu muc "anh lam edit"
rem Cach 2: keo tha 1 hoac nhieu file .dng vao file nay -> chi rua nhung file do
rem Truoc khi chay se hoi: lam net, khu nhieu, khu suong. Bam Enter = dung mac dinh.
rem Ket qua: ket qua\raw\<ten>_<tuy chon>.jpg
set "PY=C:\Users\teo`\AppData\Local\Programs\Python\Python39\python.exe"
set "OUT=%~dp0ket qua\raw"

echo ==================== RUA RAW ====================
echo.
echo LAM NET:   0 = tat   1 = nhe   2 = vua   3 = manh
set "N=0"
set /p "N=  Chon (Enter = 0 tat): "
echo.
echo KHU NHIEU: 0 = tat   1 = tu dong theo do day sang   2 = manh
set "K=1"
set /p "K=  Chon (Enter = 1 tu dong): "
echo.
echo KHU SUONG: 0 = tat   1 = nhe   2 = vua   3 = manh
set "S=2"
set /p "S=  Chon (Enter = 2 vua): "
echo.

set LAM_NET=0
if "%N%"=="1" set LAM_NET=0.5
if "%N%"=="2" set LAM_NET=0.9
if "%N%"=="3" set LAM_NET=1.4

set KHU_NHIEU=-1
if "%K%"=="0" set KHU_NHIEU=0
if "%K%"=="2" set KHU_NHIEU=1.2

set KHU_SUONG=0.6
if "%S%"=="0" set KHU_SUONG=0
if "%S%"=="1" set KHU_SUONG=0.3
if "%S%"=="3" set KHU_SUONG=0.9

rem ten file theo tuy chon de khong ghi de ban khac: vd _net2_nhieu1_suong2
set "DUOI=_net%N%_nhieu%K%_suong%S%"
echo Lam net=%LAM_NET%  Khu nhieu=%KHU_NHIEU%  Khu suong=%KHU_SUONG%  ^(duoi file: %DUOI%^)
echo.

if not "%~1"=="" (
  "%PY%" "%~dp0_tools\rua_raw.py" "%OUT%" %*
  goto xong
)

if not exist "%~dp0anh lam edit\*.dng" (
  echo Khong co file .dng nao trong "anh lam edit".
  goto xong
)
echo Dang rua tat ca file .dng trong "anh lam edit"...
for %%F in ("%~dp0anh lam edit\*.dng") do "%PY%" "%~dp0_tools\rua_raw.py" "%OUT%" "%%~fF"

:xong
echo.
echo Xong. Anh nam trong: %OUT%
pause
