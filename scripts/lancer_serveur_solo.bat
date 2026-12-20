@echo off
cd /d "%~dp0.."
set "PYTHONPATH=%CD%\src;%PYTHONPATH%"
py -m aiematour.server.solo %*
if errorlevel 1 pause
