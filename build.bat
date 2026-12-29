@echo off
setlocal
cd /d "%~dp0"

if not exist "ELink.ico" (
    echo FEIL: ELink.ico mangler. Bygging stoppet.
    goto fail
)
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto fail
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt "pyinstaller>=6,<7"
if errorlevel 1 goto fail

echo Bygger Elektra E-Link Manager...
"%PY%" -m PyInstaller --noconfirm --clean --onedir --windowed --name "Elektra E-Link Manager" --icon="ELink.ico" --add-data="ELink.ico;." --hidden-import PySide6.QtWebEngineWidgets --hidden-import PySide6.QtWebEngineCore --collect-all esptool --collect-all serial --collect-all zeroconf --copy-metadata esptool main.py
if errorlevel 1 goto fail

if not exist "dist\Elektra E-Link Manager\Elektra E-Link Manager.exe" (
    echo FEIL: Forventet EXE mangler. Installer bygges ikke.
    goto fail
)
copy /y "ELink.ico" "dist\Elektra E-Link Manager\ELink.ico" >nul
if errorlevel 1 goto fail
echo Ferdig: dist\Elektra E-Link Manager\Elektra E-Link Manager.exe


set "ISCC="
for %%D in ("%ProgramFiles(x86)%" "%ProgramFiles%" "%LOCALAPPDATA%\Programs") do for %%V in (7 6) do if exist "%%~D\Inno Setup %%V\ISCC.exe" set "ISCC=%%~D\Inno Setup %%V\ISCC.exe"
if not defined ISCC for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
if not defined ISCC (
    echo FEIL: Inno Setup ikke funnet. EXE er ferdig, men installer ble ikke bygget.
    goto fail
)
"%ISCC%" "installer.iss"
if errorlevel 1 goto fail
if not exist "Output\E-Link_Manager_Setup.exe" (
    echo FEIL: Forventet installer mangler.
    goto fail
)
echo Ferdig: Output\E-Link_Manager_Setup.exe
:done
if not defined CI pause
exit /b 0
:fail
echo Bygging mislyktes.
if not defined CI pause
exit /b 1
