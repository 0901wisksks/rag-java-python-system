@echo off
chcp 65001 > nul

set ROOT=%~dp0

echo ==========================================
echo RAG Java Python System 环境检查
echo ==========================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%check_env.ps1"

echo.
pause