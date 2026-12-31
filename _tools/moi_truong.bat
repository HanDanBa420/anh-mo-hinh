rem Cac file .bat goi file nay de biet PY (Python) va DL (noi luu do tai ve).
set "DL="
if not exist "%~dp0..\da_cai.txt" goto cu
set /p "DL="<"%~dp0..\da_cai.txt"
if not defined DL goto cu
pushd "%~dp0.."
for %%I in ("%DL%") do set "DL=%%~fI"
popd
set "U2NET_HOME=%DL%\u2net"
set "PY=%DL%\venv\Scripts\python.exe"
if exist "%PY%" goto :eof
:cu
set "PY=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\teo\AppData\Local\Programs\Python\Python39\python.exe"
if not exist "%PY%" set "PY=python"
