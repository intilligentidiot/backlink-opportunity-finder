@echo off
title Backlink Opportunity Finder
echo ========================================
echo   Backlink Opportunity Finder v1.0.0
echo ========================================
echo.

cd /d "%~dp0"

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH.
    echo Please install Python 3.9+ from https://python.org
    pause
    exit /b 1
)

:: Create virtual environment if it doesn't exist
if not exist "venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo Virtual environment created successfully.
    
    :: Install dependencies
    echo Installing dependencies...
    venv\Scripts\pip.exe install customtkinter requests beautifulsoup4
    if %errorlevel% neq 0 (
        echo ERROR: Failed to install dependencies.
        pause
        exit /b 1
    )
)

:: Create data and logs directories
if not exist "data" mkdir data
if not exist "logs" mkdir logs

echo.
echo Starting application...
echo.

:: Run the application
venv\Scripts\python.exe app.py

:: Always pause on exit so user can see any errors
echo.
echo Application closed.
pause
