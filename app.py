import sqlite3
import os
import re
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from collections import defaultdict

app = Flask(__name__, static_folder='static', static_url_path='')
DB_PATH = os.path.join(os.path.dirname(__file__), 'expenses.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            description TEXT NOT NULL,
            amount REAL NOT NULL,
            currency TEXT DEFAULT 'INR',
            category TEXT DEFAULT 'General',
            paid_by TEXT NOT NULL,
            participants TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    # Seed demo data if empty
    c.execute("SELECT COUNT(*) as cnt FROM users")
    if c.fetchone()['cnt'] == 0:
        demo_users = ['Aarav', 'Diya', 'Kabir', 'Meera']
        for u in demo_users:
            c.execute("INSERT OR IGNORE INTO users (name) VALUES (?)", (u,))
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        demo_expenses = [
            ("Group Dinner at Spice Garden", 2400.0, "INR", "Food", "Aarav", "Aarav,Diya,Kabir,Meera", now),
            ("Cab to Airport", 1200.0, "INR", "Travel", "Diya", "Aarav,Diya,Kabir", now),
            ("Netflix & Spotify Shared", 600.0, "INR", "Subscriptions", "Kabir", "Aarav,Diya,Kabir,Meera", now),
            ("Groceries & Snacks", 1600.0, "INR", "Groceries", "Meera", "Aarav,Diya,Kabir,Meera", now),
        ]
        c.executemany(
            "INSERT INTO expenses (description, amount, currency, category, paid_by, participants, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            demo_expenses
        )
    conn.commit()
    conn.close()

# Multi-currency rates relative to INR (for demo conversion)
CURRENCY_TO_INR = {
    "INR": 1.0,
    "USD": 84.0,
    "EUR": 91.0,
    "GBP": 106.0
}

def simplify_debts(balances):
    """
    Debt simplification algorithm using min-cash-flow greedy approach.
    balances: dict of {person: net_amount} (+ means owed money, - means owes money)
    Returns list of {"from": debtor, "to": creditor, "amount": float}
    """
    debtors = []
    creditors = []
    for person, amt in balances.items():
        amt = round(amt, 2)
        if amt < -0.01:
            debtors.append([person, -amt])
        elif amt > 0.01:
            creditors.append([person, amt])

    debtors.sort(key=lambda x: x[1], reverse=True)
    creditors.sort(key=lambda x: x[1], reverse=True)

    settlements = []
    i, j = 0, 0
    while i < len(debtors) and j < len(creditors):
        d_name, d_amt = debtors[i]
        c_name, c_amt = creditors[j]
        settle = round(min(d_amt, c_amt), 2)
        if settle > 0:
            settlements.append({
                "from": d_name,
                "to": c_name,
                "amount": settle
            })
        debtors[i][1] -= settle
        creditors[j][1] -= settle
        if debtors[i][1] < 0.01:
            i += 1
        if creditors[j][1] < 0.01:
            j += 1

    return settlements

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/api/state', methods=['GET'])
def get_state():
    conn = get_db()
    users = [r['name'] for r in conn.execute("SELECT name FROM users ORDER BY name").fetchall()]
    expenses_rows = conn.execute("SELECT * FROM expenses ORDER BY id DESC").fetchall()
    conn.close()

    expenses = [dict(r) for r in expenses_rows]
    balances = defaultdict(float)
    category_totals = defaultdict(float)
    total_spend_inr = 0.0

    for exp in expenses:
        rate = CURRENCY_TO_INR.get(exp['currency'], 1.0)
        amt_inr = round(exp['amount'] * rate, 2)
        total_spend_inr += amt_inr
        category_totals[exp['category']] += amt_inr

        parts = [p.strip() for p in exp['participants'].split(',') if p.strip()]
        if not parts:
            continue
        share = amt_inr / len(parts)
        balances[exp['paid_by']] += amt_inr
        for p in parts:
            balances[p] -= share

    for u in users:
        balances.setdefault(u, 0.0)

    rounded_balances = {k: round(v, 2) for k, v in balances.items()}
    settlements = simplify_debts(rounded_balances)

    # Forecast next month recurring/total estimate
    forecast_inr = round(total_spend_inr * 1.05, 2)

    return jsonify({
        "users": users,
        "expenses": expenses,
        "balances": rounded_balances,
        "settlements": settlements,
        "category_totals": {k: round(v, 2) for k, v in category_totals.items()},
        "total_spend_inr": round(total_spend_inr, 2),
        "forecast_inr": forecast_inr,
        "currencies": list(CURRENCY_TO_INR.keys())
    })

@app.route('/api/users', methods=['POST'])
def add_user():
    data = request.json or {}
    name = data.get('name', '').strip()
    if not name:
        return jsonify({"error": "Name is required"}), 400
    conn = get_db()
    try:
        conn.execute("INSERT INTO users (name) VALUES (?)", (name,))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Member already exists"}), 400
    conn.close()
    return jsonify({"status": "ok", "name": name})

@app.route('/api/expenses', methods=['POST'])
def add_expense():
    data = request.json or {}
    desc = data.get('description', '').strip()
    try:
        amount = float(data.get('amount', 0))
    except ValueError:
        return jsonify({"error": "Invalid amount"}), 400
    currency = data.get('currency', 'INR').upper()
    category = data.get('category', 'General').strip() or 'General'
    paid_by = data.get('paid_by', '').strip()
    participants = data.get('participants', [])

    if not desc or amount <= 0 or not paid_by or not participants:
        return jsonify({"error": "Please fill all required fields and select participants"}), 400

    parts_str = ",".join(participants) if isinstance(participants, list) else str(participants)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn = get_db()
    conn.execute(
        "INSERT INTO expenses (description, amount, currency, category, paid_by, participants, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (desc, amount, currency, category, paid_by, parts_str, now)
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

@app.route('/api/expenses/<int:exp_id>', methods=['DELETE'])
def delete_expense(exp_id):
    conn = get_db()
    conn.execute("DELETE FROM expenses WHERE id = ?", (exp_id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

@app.route('/api/parse-receipt', methods=['POST'])
def parse_receipt():
    """Lightweight regex-based receipt text parser (OCR mock/assistant)."""
    data = request.json or {}
    text = data.get('text', '')
    # Look for total amounts like Total: 1234.50 or Rs. 500 or ₹450
    matches = re.findall(r'(?:total|amount|grand total|net|₹|rs\.?|\$)\s*[:\-]?\s*([0-9]+(?:\.[0-9]{1,2})?)', text, re.IGNORECASE)
    detected_amount = float(matches[-1]) if matches else None
    if not detected_amount:
        nums = re.findall(r'([0-9]+\.[0-9]{2})', text)
        if nums:
            detected_amount = max(float(n) for n in nums)

    category = "General"
    lower = text.lower()
    if any(w in lower for w in ['restaurant', 'cafe', 'food', 'dinner', 'pizza', 'swiggy', 'zomato']):
        category = "Food"
    elif any(w in lower for w in ['uber', 'ola', 'flight', 'train', 'fuel', 'cab', 'petrol']):
        category = "Travel"
    elif any(w in lower for w in ['mart', 'grocery', 'supermarket', 'milk', 'vegetables']):
        category = "Groceries"
    elif any(w in lower for w in ['netflix', 'spotify', 'prime', 'subscription']):
        category = "Subscriptions"

    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "Receipt Expense")
    return jsonify({
        "description": first_line[:50],
        "amount": detected_amount,
        "category": category
    })

if __name__ == '__main__':
    init_db()
    print("\n==================================================")
    print(" Smart Expense & Split Ledger is running!")
    print(" Open in browser: http://127.0.0.1:5000")
    print("==================================================\n")
    app.run(debug=False, host='127.0.0.1', port=5000)
