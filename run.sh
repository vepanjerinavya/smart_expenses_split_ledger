#!/usr/bin/env bash
set -e
echo "Checking Python environment..."
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi
source venv/bin/activate
echo "Installing dependencies..."
pip install -r requirements.txt --quiet
echo "Starting Smart Expense & Split Ledger..."
(sleep 1 && (xdg-open http://127.0.0.1:5000 || open http://127.0.0.1:5000) 2>/dev/null) &
python app.py
