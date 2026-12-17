@echo off
cd /d "%~dp0"
py -c "import media_watch as m; p=m.window_platforms(); print(len(p), p[:6]); print(m.status_text())" > test_finestre.log 2>&1
