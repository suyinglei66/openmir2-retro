@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0retro\run-local.ps1" start
if errorlevel 1 pause
