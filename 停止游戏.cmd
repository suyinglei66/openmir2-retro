@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0retro\run-local.ps1" stop
if errorlevel 1 pause
