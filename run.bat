@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist venv (
    echo [1/3] Creating virtual environment...
    python -m venv venv || (echo Python not found. Install it from python.org and tick "Add Python to PATH". & pause & exit /b)
    call venv\Scripts\activate
    echo Installing libraries - first time only...
    pip install -r requirements.txt
) else (
    call venv\Scripts\activate
    echo Checking libraries...
    pip install -q -r requirements.txt
)

set TRAINED=0
if exist models\model_version.txt findstr /x /c:"4" models\model_version.txt >nul && set TRAINED=1
if "%TRAINED%"=="0" (
    echo [2/3] Cleaning data and training the new model version - takes 2-4 minutes, one time only...
    python src\clean.py data\raw.csv
    python src\train.py
    python src\forecast.py
    python src\detect.py
) else (
    echo [2/3] Models already trained. To retrain run: retrain.bat
)

echo [3/3] Opening the app...
streamlit run app.py --server.headless false
pause
