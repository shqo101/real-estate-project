@echo off
chcp 65001 >nul
cd /d "%~dp0"
call venv\Scripts\activate
python src\clean.py data\raw.csv
python src\train.py
python src\forecast.py
python src\detect.py
echo Done. Now run run.bat
pause
