@echo off
cd /d "%~dp0"
"%USERPROFILE%\.platformio\penv\Scripts\python.exe" giao_dien\server.py %*
pause
