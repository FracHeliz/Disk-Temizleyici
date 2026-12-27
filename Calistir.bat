@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (where python >nul 2>nul && (set PY=python) || (set PY=))
if "%PY%"=="" (
  echo Python bulunamadi.
  echo - Ya https://www.python.org/downloads/ adresinden Python kurun ^(kurulumda "Add python.exe to PATH" kutusunu isaretleyin^),
  echo - ya da Python gerektirmeyen YinelenenTemizleyici.exe dosyasini GitHub "Releases" sayfasindan indirin.
  pause
  exit /b 1
)
%PY% -c "import send2trash, PIL, cv2" >nul 2>nul && goto :baslat
echo Ek paketler kuruluyor ^(internet gerekir, en fazla birkac saniye denenir^)...
%PY% -m pip install --quiet --user --retries 0 --timeout 5 -r requirements.txt >nul 2>nul
if errorlevel 1 (
  echo.
  echo Ek paketler kurulamadi ^(internet yok gibi görünüyor^). Sorun degil:
  echo program yine de aciliyor. Birebir ayni dosyalar bulunur ve silinenler
  echo Geri Donusum Kutusu'na gider. Benzer foto/video eslestirme icin internet
  echo baglantisi olunca bu dosyayi tekrar calistirin.
  echo.
  timeout /t 5 >nul
)
:baslat
where pyw >nul 2>nul && (start "" pyw -m yinelenen_temizleyici) || (start "" %PY% -m yinelenen_temizleyici)
