@echo off
title Smart Expense & Split Ledger
echo Checking Python environment...
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
)
call venv\Scripts\activate
echo Installing dependencies...
pip install -r requirements.txt --quiet
echo Starting Smart Expense & Split Ledger...
start http://127.0.0.1:5000
python app.py
pause
