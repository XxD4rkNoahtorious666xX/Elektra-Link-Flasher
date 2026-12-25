@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto fail
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt "pyinstaller>=6,<7"
if errorlevel 1 goto fail

set "ICONARGS="
if exist "ELink.ico" (
    set "ICONARGS=--icon=ELink.ico --add-data=ELink.ico;."
) else (
    echo ELink.ico finnes ikke. Bygger med standardikon.
)
"%PY%" -m PyInstaller --noconfirm --clean --onedir --windowed --name "Elektra E-Link Manager" %ICONARGS% --hidden-import PySide6.QtWebEngineWidgets --hidden-import PySide6.QtWebEngineCore --collect-all esptool --collect-all serial --collect-all zeroconf --copy-metadata esptool main.py
if errorlevel 1 goto fail
if exist "ELink.ico" (
    copy /y "ELink.ico" "dist\Elektra E-Link Manager\ELink.ico" >nul
    if errorlevel 1 goto fail
)
echo Ferdig: dist\Elektra E-Link Manager\Elektra E-Link Manager.exe

set "ISCC="
for %%D in ("%ProgramFiles(x86)%" "%ProgramFiles%" "%LOCALAPPDATA%\Programs") do for %%V in (7 6) do if exist "%%~D\Inno Setup %%V\ISCC.exe" set "ISCC=%%~D\Inno Setup %%V\ISCC.exe"
if not defined ISCC for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
if not defined ISCC (
    echo Inno Setup ikke funnet. EXE er ferdig, installer.iss kan bygges separat.
    goto done
)
"%ISCC%" "installer.iss"
if errorlevel 1 goto fail
echo Ferdig: setup\Elektra_E-Link_Manager_Setup.exe
:done
pause
exit /b 0
:fail
echo Bygging mislyktes.
pause
exit /b 1
