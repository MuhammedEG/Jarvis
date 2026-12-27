@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% -m pip install --upgrade anthropic psutil pyautogui pyperclip pillow mediapipe pyinstaller
if errorlevel 1 goto hata
if not exist el_imleci.py (echo el_imleci.py bu klasorde yok. & goto hata)
if not exist hand_landmarker.task curl -f -L -o hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
if errorlevel 1 goto hata
%PY% -m PyInstaller --noconfirm --clean --onefile --name JARVIS --hidden-import el_imleci --collect-all anthropic --collect-all mediapipe --add-data "hand_landmarker.task;." jarvis.py
if errorlevel 1 goto hata
echo.
echo Hazir: dist\JARVIS.exe
pause
exit /b
:hata
echo Bir hata oldu. Yukaridaki yaziyi ekran goruntusu al.
pause
