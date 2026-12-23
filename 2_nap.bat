@echo off
cd /d "%~dp0"
echo Dua Black Pill vao che do nap: giu BOOT0, bam NRST, tha BOOT0.
pause
"%USERPROFILE%\.platformio\penv\Scripts\pio.exe" run -t upload
echo.
echo Nap xong thi bam NRST mot lan.
pause
