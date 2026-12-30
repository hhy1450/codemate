@echo off
rem 关闭 CodeMate 前后端窗口
taskkill /f /fi "WINDOWTITLE eq CodeMate*" 2>nul
echo 已尝试关闭 CodeMate 后端/Web 窗口
