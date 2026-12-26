@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% -m pip install --upgrade anthropic psutil pyautogui pyperclip pillow pyinstaller
if errorlevel 1 goto hata
%PY% -m PyInstaller --onefile --name JARVIS --collect-all anthropic jarvis.py
if errorlevel 1 goto hata
echo.
echo Hazir: dist\JARVIS.exe
pause
exit /b
:hata
echo Bir hata oldu. Yukaridaki yaziyi ekran goruntusu al.
pause
