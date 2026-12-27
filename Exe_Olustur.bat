@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% -m pip install --quiet --user pyinstaller -r requirements.txt || goto :hata
%PY% -m PyInstaller --noconfirm --onefile --windowed --name YinelenenTemizleyici --hidden-import send2trash run_app.py || goto :hata
echo.
echo Hazir: dist\YinelenenTemizleyici.exe
pause
exit /b 0
:hata
echo Hata olustu.
pause
exit /b 1
