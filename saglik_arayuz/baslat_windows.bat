@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 set "PYTHON_CMD=py"
if not defined PYTHON_CMD (
    where python >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=python"
)
if not defined PYTHON_CMD (
    echo HATA: Python bulunamadi. Python 3.9 veya ustunu kurup PATH'e ekleyin.
    pause
    exit /b 1
)

"%PYTHON_CMD%" -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)"
if errorlevel 1 (
    echo HATA: Python 3.9 veya ustu gerekli.
    "%PYTHON_CMD%" --version
    pause
    exit /b 1
)

if not exist ayarlar.ini (
    if not exist ayarlar.ornek.ini (
        echo HATA: ayarlar.ornek.ini bulunamadi.
        pause
        exit /b 1
    )
    copy ayarlar.ornek.ini ayarlar.ini >nul
    if errorlevel 1 (
        echo HATA: ayarlar.ini olusturulamadi.
        pause
        exit /b 1
    )
    echo ayarlar.ini olusturuldu. SQL Server baglanti bilgilerini kontrol edin.
)

"%PYTHON_CMD%" -m pip --version >nul 2>nul
if errorlevel 1 (
    echo HATA: pip bulunamadi. Python kurulumunu pip ile tamamlayin.
    pause
    exit /b 1
)

echo Gerekli Python paketleri kontrol ediliyor...
"%PYTHON_CMD%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo HATA: requirements.txt paketleri kurulamadi. Internet ve Python pip kurulumunu kontrol edin.
    pause
    exit /b 1
)

"%PYTHON_CMD%" app.py %*
set "APP_EXIT=%ERRORLEVEL%"
if not "%APP_EXIT%"=="0" echo Uygulama hata koduyla kapandi: %APP_EXIT%
pause
exit /b %APP_EXIT%
