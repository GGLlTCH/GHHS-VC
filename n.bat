@echo off
chcp 65001 >nul

echo 🚀 Сборка GHHS-VC (standalone, без консоли)...

set "PYTHON=C:\Users\Евгений\AppData\Local\Programs\Python\Python313\python.exe"

if not exist "%PYTHON%" (
    echo ❌ Python 3.13 не найден!
    pause
    exit /b 1
)

echo ✅ Используется: %PYTHON%

:: Установка зависимостей (если нужно)
"%PYTHON%" -c "import PyQt6, vosk, sounddevice, imageio" >nul 2>&1
if errorlevel 1 (
    echo ⚠️ Устанавливаю зависимости...
    "%PYTHON%" -m pip install PyQt6 vosk sounddevice imageio nuitka
)

:: Проверка файлов
for %%f in (beep.wav icon.png icon.ico swear_words.txt) do (
    if not exist "%%f" (
        echo ❌ Не найден файл: %%f
        pause
        exit /b 1
    )
)
if not exist "vosk-model-small-ru-0.22\" (
    echo ❌ Не найдена папка модели VOSK!
    pause
    exit /b 1
)

echo.
echo 📦 Сборка (5–10 минут)...

"%PYTHON%" -m nuitka ^
    --standalone ^
    --windows-disable-console ^
    --enable-plugin=pyqt6 ^
    --include-data-file=beep.wav=beep.wav ^
    --include-data-file=icon.png=icon.png ^
    --include-data-file=swear_words.txt=swear_words.txt ^
    --include-data-dir=vosk-model-small-ru-0.22=vosk-model-small-ru-0.22 ^
    --windows-icon-from-ico=icon.ico ^
    --output-dir=dist ^
    main.py

echo.
if exist "dist\main.exe" (
    echo ✅ Готово!
    echo Запускай: dist\main.exe
    echo Размер папки: ~150–250 МБ
) else (
    echo ❌ Сборка не удалась.
)
pause