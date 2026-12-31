@echo off
chcp 65001 >nul
rem Go nhung thu cai_dat.bat da tai ve. KHONG dung toi anh, nhac, video, du an cua ban.
cd /d "%~dp0"
if not exist "da_cai.txt" goto khong
call "_tools\moi_truong.bat"
if not defined DL goto khong
if not exist "%DL%\cua_xuong_mo_hinh.txt" goto khong
echo ==================== GO CAI DAT ====================
echo Hay dong phan mem truoc (dong cua so den cua no).
echo.
echo SE XOA Python rieng, cac goi va mau AI trong:
echo   "%DL%"
echo.
echo GIU NGUYEN: anh lam edit, clip lam edit, anh goc RAW, nhac, ket qua, _work
echo.
set "TL="
set /p "TL=Go chu XOA roi Enter de xoa, Enter khong de thoi: "
if /i not "%TL%"=="XOA" goto thoi
for %%F in (venv models u2net goi_whisper tam) do if exist "%DL%\%%F" rmdir /s /q "%DL%\%%F"
for %%F in (venv models u2net goi_whisper tam) do if exist "%DL%\%%F" goto ket
del /q "%DL%\cua_xuong_mo_hinh.txt" "da_cai.txt"
rmdir "%DL%" 2>nul
echo.
echo DA XOA. Muon bo han thi chep anh, nhac, ket qua ra cho khac roi xoa ca thu muc nay.
echo Muon dung lai thi nhap dup cai_dat.bat.
goto het
:ket
echo.
echo CHUA XOA HET: co file dang mo. Dong phan mem roi nhap dup lai file nay.
goto het
:khong
echo Khong thay dau vet cua cai_dat.bat trong thu muc nay, nen khong xoa gi.
goto het
:thoi
echo Khong xoa gi.
:het
pause
