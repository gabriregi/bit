@echo off
rem Crea dist\DesktopPet.exe (non serve Python sul PC di destinazione)
cd /d "%~dp0"
py -m pip install -r requirements.txt pyinstaller || goto :err
py -m PyInstaller --noconfirm --noconsole --onefile --name DesktopPet --hidden-import anthropic --collect-submodules winrt --hidden-import media_watch pet.py || goto :err
if exist sprites xcopy /E /I /Y sprites dist\sprites >nul
if exist sounds xcopy /E /I /Y sounds dist\sounds >nul
if exist config.json copy /Y config.json dist\ >nul
echo.
echo Fatto! Trovi DesktopPet.exe nella cartella dist\ (tienilo insieme a sprites\, sounds\ e config.json)
pause
exit /b 0
:err
echo Qualcosa e' andato storto: leggi l'errore qui sopra.
pause
exit /b 1
