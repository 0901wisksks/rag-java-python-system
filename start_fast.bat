@echo off
chcp 65001 > nul

set ROOT=%~dp0

echo ==========================================
echo Fast Start - RAG Java Python System
echo Skip environment check
echo ==========================================
echo.

echo [1/3] Starting Python RAG service on port 8000...
start "Python RAG Service" /D "%ROOT%python-rag-service" cmd /k ".venv\Scripts\python.exe -m uvicorn app:app --reload"

timeout /t 5 > nul

echo [2/3] Starting Java Spring Boot service on port 8080...
start "Java Spring Boot" /D "%ROOT%java-backend" cmd /k "mvnw.cmd spring-boot:run"

timeout /t 8 > nul

echo [3/3] Opening frontend page...
start "" "%ROOT%frontend\index.html"

echo.
echo Fast startup commands have been sent.
echo.
echo Keep these two windows open:
echo - Python RAG Service
echo - Java Spring Boot
echo.
echo If the frontend cannot ask questions, check:
echo http://127.0.0.1:8000/
echo http://localhost:8080/ping
echo.
pause