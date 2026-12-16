@echo off
setlocal
chcp 65001 >nul
title PCB光学检测工作台
cd /d "%~dp0"
echo 正在启动PCB光学检测工作台，请保留此窗口。
echo 如果浏览器没有自动打开，请访问 http://127.0.0.1:8793/
powershell.exe -NoProfile -Command "try { $r=Invoke-RestMethod 'http://127.0.0.1:8793/samples' -TimeoutSec 2; if ($r[0].Count -eq 500) { Start-Process 'http://127.0.0.1:8793'; exit 0 } } catch {}; exit 1"
if not errorlevel 1 exit /b 0
set "PCB_PY="
if exist ".venv\Scripts\python.exe" (
  set "PCB_PY=.venv\Scripts\python.exe"
  goto launch
)
if exist "D:\Anaconda\python.exe" (
  "D:\Anaconda\python.exe" -c "import cv2, numpy" >nul 2>&1
  if not errorlevel 1 set "PCB_PY=D:\Anaconda\python.exe"
)
if defined PCB_PY goto launch
for /d %%D in ("%ProgramFiles%\WindowsApps\OpenAI.CodexPrimaryRuntime.v*") do (
  if exist "%%D\dependencies\python\python.exe" set "PCB_PY=%%D\dependencies\python\python.exe"
)
if not defined PCB_PY set "PCB_PY=python"
:launch
"%PCB_PY%" server.py --open
if errorlevel 1 (
  echo 启动失败。请保留上方的错误信息。
  pause
  exit /b 1
)
