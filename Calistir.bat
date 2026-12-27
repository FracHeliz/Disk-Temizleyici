@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (where python >nul 2>nul && (set PY=python) || (set PY=))
if "%PY%"=="" (
  echo Python bulunamadi. https://www.python.org/downloads/ adresinden kurun
  echo ve kurulumda "Add python.exe to PATH" kutusunu isaretleyin.
  pause
  exit /b 1
)
%PY% -c "import send2trash, PIL, cv2" >nul 2>nul || %PY% -m pip install --quiet --user -r requirements.txt
where pyw >nul 2>nul && (start "" pyw -m yinelenen_temizleyici) || (start "" %PY% -m yinelenen_temizleyici)
