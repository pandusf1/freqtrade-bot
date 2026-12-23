@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0user_data\bin\bot-ctl.ps1" autostart-off %*
