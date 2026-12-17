@echo off
cd /d "%~dp0"
echo === %date% %time% > avvio.log
where py >> avvio.log 2>&1
py --version >> avvio.log 2>&1
py -c "import PyQt6.QtCore as c; print('Qt', c.QT_VERSION_STR)" >> avvio.log 2>&1
py -c "import winrt.windows.media.control; print('winrt ok')" >> avvio.log 2>&1
tasklist /fi "imagename eq pythonw.exe" >> avvio.log 2>&1
echo === avvio pet >> avvio.log
py -X faulthandler pet.py >> avvio.log 2>&1
echo uscito con codice %errorlevel% >> avvio.log
