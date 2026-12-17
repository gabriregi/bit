@echo off
cd /d "%~dp0"
title Bit
py -c "import PyQt6" 2>nul || (
    echo Installo PyQt6, serve solo la prima volta...
    py -m pip install PyQt6 || (echo Installazione fallita: hai Python da python.org? & pause & exit /b 1)
)
py -c "import winrt.windows.media.control, winrt.windows.foundation.collections" 2>nul || (
    echo Installo il rilevamento musica/video, serve solo la prima volta...
    py -m pip install winrt-runtime winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control
)
start "" pyw pet.py
