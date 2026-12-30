@echo off
rem Close CodeMate Backend/Web console windows
taskkill /f /fi "WINDOWTITLE eq CodeMate*" 2>nul
echo Tried to close CodeMate windows.
