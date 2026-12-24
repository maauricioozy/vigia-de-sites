@echo off
setlocal
title Vigia de Sites
cd /d "%~dp0"
if not exist "iniciar.pyw" (
  echo.
  echo Extraia a pasta inteira do arquivo zip antes de abrir o Vigia de Sites.
  echo.
  pause
  exit /b 1
)
echo Abrindo o Vigia de Sites. Na primeira vez pode levar um minuto.
call :procurar
if defined PY goto abrir

echo.
echo Falta o Python 3.11 ou mais novo, a linguagem em que o Vigia de Sites foi escrito.
echo Ele vem de python.org, sem custo.
where winget >nul 2>nul || goto na_mao
choice /c SN /m "Instalar o Python agora"
if errorlevel 2 goto na_mao
call winget install -e --id Python.Python.3.14 --scope user
call :procurar
if defined PY goto abrir

:na_mao
echo.
echo Vou abrir python.org. Baixe e instale o Python, depois abra o Vigia de Sites de novo.
echo.
pause
start "" "https://www.python.org/downloads/"
exit /b 1

:abrir
%PY% "%~dp0iniciar.pyw" --soltar %*
if errorlevel 1 pause
exit /b

:procurar
set "PY="
set "SERVE=import sys; sys.exit(sys.version_info < (3, 11))"
for %%P in ("py -3" "python" "python3") do if not defined PY %%~P -c "%SERVE%" >nul 2>nul && set "PY=%%~P"
rem Esta janela ainda tem o PATH de antes da instalacao, por isso a procura na pasta
for /d %%D in ("%LocalAppData%\Programs\Python\Python3*") do if not defined PY "%%~D\python.exe" -c "%SERVE%" >nul 2>nul && set PY="%%~D\python.exe"
exit /b
