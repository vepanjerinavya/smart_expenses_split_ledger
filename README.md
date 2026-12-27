# Smart Expense & Split Ledger

A self-contained full-stack CSE project built with **Flask + SQLite + Tailwind CSS** featuring:
- **Debt-Simplification Graph Algorithm** (greedy min-cash-flow to minimize total transfers)
- **Multi-Currency Conversion** (INR, USD, EUR, GBP normalized to INR)
- **Smart Receipt Text Parser** (auto-extracts merchant, total, and category)
- **Spend Forecasting** (+5% projected next-month estimate)
- **Auto-Seeded Demo Data** on first launch

## One-Click Run (Automatic Setup)
- **Windows:** Double-click `run.bat`
- **macOS / Linux:** Run `bash run.sh` (or `chmod +x run.sh && ./run.sh`)

Both scripts automatically create a Python virtual environment, install Flask, start the server on `http://127.0.0.1:5000`, and open your browser.

## Manual Run
```bash
pip install -r requirements.txt
python app.py
```
Then open `http://127.0.0.1:5000`.
