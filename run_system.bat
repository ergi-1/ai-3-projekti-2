@echo off
title EpiSim-Optimizer Launcher Console
color 0B
cls

echo =======================================================================
echo          🧬 EpiSim-Optimizer: Multi-Agent Policy System Launcher 🧬
echo =======================================================================
echo.

:: Check for Python installation
python --version >nul 2>&1
if %errorlevel% neq 0 (
    color 0C
    echo [ERROR] Python is not detected in your system environment PATH.
    echo Please install Python 3.8+ and ensure "Add Python to PATH" is checked.
    echo.
    pause
    exit /b
)

echo [✓] Python is detected successfully.
echo.

:: Prompt for dependency installation
echo Would you like to check and install required library dependencies?
echo (Includes: mcp, rich, openai, chromadb, crewai, pytest)
set /p deps="Enter (y/n): "
if /i "%deps%"=="y" (
    echo [+] Installing dependencies via pip...
    pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo [WARNING] Dependency installation encountered warnings/errors.
        echo Make sure you have an active internet connection or try pip install manually.
    ) else (
        echo [✓] Dependencies installed successfully.
    )
    echo.
    pause
)

:menu
cls
echo =======================================================================
echo          🧬 EpiSim-Optimizer: Multi-Agent Policy System Launcher 🧬
echo =======================================================================
echo.
echo Please select a service to execute:
echo  [1] Run System Automated Tests Suite (Modular Package Tests)
echo  [2] Start Multi-Agent Policy Supervisor Console (State Graph Dashboard)
echo  [3] Start Simulation FastMCP Server (Simulation & RAG API)
echo  [4] Start Policy & Economy FastMCP Server (Economic calculations)
echo  [5] Run Standalone Zero-Dependency Demo Script (Standard Library Only)
echo  [6] Exit
echo.
echo =======================================================================
echo.

set /p choice="Enter choice (1-6): "

if "%choice%"=="1" (
    cls
    echo [+] Launching Test Suite...
    python -m unittest tests/test_system.py
    echo.
    pause
    goto menu
)

if "%choice%"=="2" (
    cls
    echo [+] Starting Multi-Agent Supervisor Dashboard...
    python -m workflows.hitl_supervisor
    echo.
    pause
    goto menu
)

if "%choice%"=="3" (
    cls
    echo [+] Launching Simulation FastMCP Server...
    echo Close this terminal tab to stop the server.
    python -m mcp_servers.simulation_server
    echo.
    pause
    goto menu
)

if "%choice%"=="4" (
    cls
    echo [+] Launching Policy & Economy FastMCP Server...
    echo Close this terminal tab to stop the server.
    python -m mcp_servers.policy_server
    echo.
    pause
    goto menu
)

if "%choice%"=="5" (
    cls
    echo [+] Launching Standalone Zero-Dependency Demo...
    python episim_standalone.py
    echo.
    pause
    goto menu
)

if "%choice%"=="6" (
    echo.
    echo Goodbye! Thank you for using EpiSim-Optimizer.
    timeout /t 2 >nul
    exit
)

echo [!] Invalid selection, try again.
timeout /t 1 >nul
goto menu
