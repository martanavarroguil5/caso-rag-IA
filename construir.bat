@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
echo ================================================================
echo  La memoria economica - construccion del corpus
echo  Puede tardar mas de una hora la primera vez. No cierres esta ventana.
echo ================================================================

set PY=python
where python >nul 2>nul || set PY=py -3
%PY% -c "import sys; assert sys.version_info >= (3, 10)" 2>nul
if errorlevel 1 (
  echo No encuentro Python 3.10 o superior. Instalalo desde https://www.python.org/downloads/
  echo y marca la casilla "Add python.exe to PATH". Luego vuelve a hacer doble clic aqui.
  pause
  exit /b 1
)

if not exist .venv\Scripts\python.exe (
  echo Creando el entorno virtual...
  %PY% -m venv .venv
)
call .venv\Scripts\activate.bat

echo Instalando dependencias...
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Error instalando las dependencias. Dile a Claude que revise logs.
  python -m pip install -r requirements.txt > logs_instalacion.txt 2>&1
  pause
  exit /b 1
)

python -m src.pipeline --sin-prensa

echo.
echo ================================================================
echo  Terminado. Dile a Claude "ya esta" para que revise el diagnostico.
echo ================================================================
pause
