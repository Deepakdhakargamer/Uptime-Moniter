import sqlite3
from datetime import datetime, timedelta

import requests
from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, request, jsonify, render_template, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash

# --- Configuration ---
DATABASE = 'uptime_monitor.db'
CHECK_INTERVAL_MINUTES = 1
app = Flask(__name__)
app.secret_key = 'super-secret-key-change-this-in-production'

# ============================================================
# DATABASE
# ============================================================
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users 
                 (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS websites 
                 (id INTEGER PRIMARY KEY, url TEXT UNIQUE, name TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS logs 
                 (id INTEGER PRIMARY KEY, website_id INTEGER, status INTEGER, timestamp DATETIME)''')
    c.execute("SELECT * FROM users WHERE username = 'admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)",
                  ('admin', generate_password_hash('Deepak123@')))
    conn.commit()
    conn.close()

init_db()

# ============================================================
# AUTH HELPERS
# ============================================================
def login_required(f):
    """Sirf logged-in users ke liye. Warna /login par redirect."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login_page', next=request.path))
        return f(*args, **kwargs)
    return decorated

def api_login_required(f):
    """API ke liye: JSON 401 return karta hai agar login nahi hai."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized. Please login.'}), 401
        return f(*args, **kwargs)
    return decorated

# ============================================================
# MONITORING LOGIC
# ============================================================
def check_websites():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, url FROM websites")
    websites = c.fetchall()
    for site in websites:
        try:
            response = requests.get(site['url'], timeout=10, headers={
                'User-Agent': 'Mozilla/5.0 (UptimeMonitor/1.0)'
            })
            status = 1 if 200 <= response.status_code < 400 else 0
        except Exception:
            status = 0
        c.execute("INSERT INTO logs (website_id, status, timestamp) VALUES (?, ?, ?)",
                  (site['id'], status, datetime.now()))
    conn.commit()
    conn.close()
    print(f"[{datetime.now()}] Checked {len(websites)} websites.")

scheduler = BackgroundScheduler()
scheduler.add_job(func=check_websites, trigger="interval", minutes=CHECK_INTERVAL_MINUTES)
scheduler.start()

# ============================================================
# HELPERS
# ============================================================
def get_uptime_percentage(website_id, days=30):
    conn = get_db()
    since = datetime.now() - timedelta(days=days)
    row = conn.execute(
        "SELECT COUNT(*) as total, SUM(status) as up FROM logs WHERE website_id=? AND timestamp>=?",
        (website_id, since)
    ).fetchone()
    conn.close()
    if not row or row['total'] == 0:
        return 0.0
    return round((row['up'] / row['total']) * 100, 2)

def get_recent_status(website_id):
    conn = get_db()
    row = conn.execute(
        "SELECT status, timestamp FROM logs WHERE website_id=? ORDER BY timestamp DESC LIMIT 1",
        (website_id,)
    ).fetchone()
    conn.close()
    if row:
        return row['status'], row['timestamp']
    return None, None

def get_hourly_stats(website_id, hours=24):
    """Pichle `hours` ghanton ka har 1-hour bucket mein up/down count."""
    conn = get_db()
    since = datetime.now() - timedelta(hours=hours)
    rows = conn.execute(
        "SELECT status, timestamp FROM logs WHERE website_id=? AND timestamp>=? ORDER BY timestamp",
        (website_id, since)
    ).fetchall()
    conn.close()

    # buckets: {hour_index: {'up': n, 'down': n}}
    buckets = {}
    for i in range(hours):
        buckets[i] = {'up': 0, 'down': 0, 'label': ''}

    now = datetime.now()
    for r in rows:
        try:
            ts = datetime.fromisoformat(r['timestamp']) if isinstance(r['timestamp'], str) else r['timestamp']
        except Exception:
            continue
        delta_hours = int((now - ts).total_seconds() // 3600)
        if 0 <= delta_hours < hours:
            idx = hours - 1 - delta_hours  # 0 = oldest, hours-1 = newest
            if r['status'] == 1:
                buckets[idx]['up'] += 1
            else:
                buckets[idx]['down'] += 1

    result = []
    for i in range(hours):
        hour_dt = now - timedelta(hours=hours - i)
        b = buckets[i]
        total = b['up'] + b['down']
        uptime = round((b['up'] / total) * 100, 1) if total > 0 else None
        result.append({
            'hour': hour_dt.strftime('%H:00'),
            'up': b['up'],
            'down': b['down'],
            'total': total,
            'uptime': uptime,
        })
    return result

# ============================================================
# PAGE ROUTES
# ============================================================
@app.route('/')
def dashboard_page():
    """PUBLIC dashboard — koi login nahi chahiye."""
    return render_template('dashboard.html')

@app.route('/login', methods=['GET', 'POST'])
def login_page():
    """Sirf admin login ke liye."""
    # Agar already logged in hai to admin panel bhej do
    if 'user_id' in session:
        return redirect(url_for('admin_page'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        conn = get_db()
        row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        conn.close()
        if row and check_password_hash(row['password_hash'], password):
            session['user_id'] = row['id']
            session['username'] = row['username']
            next_url = request.args.get('next') or url_for('admin_page')
            return redirect(next_url)
        flash('❌ Invalid username or password')
    return render_template('login.html')

@app.route('/logout')
def logout_page():
    session.clear()
    return redirect(url_for('dashboard_page'))

@app.route('/admin')
@login_required
def admin_page():
    """Sirf login ke baad. Bina login /login par redirect."""
    return render_template('admin.html', username=session.get('username'))

# ============================================================
# API ENDPOINTS
# ============================================================
# --- PUBLIC API (koi login nahi) ---
@app.route('/api/status')
def api_public_status():
    """Public API: sabhi websites ka status + hourly breakdown bina login ke."""
    conn = get_db()
    rows = conn.execute("SELECT id, name, url FROM websites").fetchall()
    conn.close()
    result = []
    for r in rows:
        status, last_check = get_recent_status(r['id'])
        result.append({
            'id': r['id'],
            'name': r['name'],
            'url': r['url'],
            'status': 'online' if status == 1 else ('offline' if status == 0 else 'pending'),
            'uptime_30d': get_uptime_percentage(r['id'], 30),
            'uptime_7d': get_uptime_percentage(r['id'], 7),
            'uptime_1d': get_uptime_percentage(r['id'], 1),
            'last_check': last_check,
            'hourly': get_hourly_stats(r['id'], 24),
        })
    return jsonify({'sites': result, 'checked_at': datetime.now().isoformat()})

# --- ADMIN APIs (login required) ---
@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json() or {}
    username = data.get('username')
    password = data.get('password')
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()
    if row and check_password_hash(row['password_hash'], password):
        session['user_id'] = row['id']
        session['username'] = row['username']
        return jsonify({'success': True, 'username': row['username']})
    return jsonify({'success': False, 'error': 'Invalid credentials'}), 401

@app.route('/api/sites', methods=['GET'])
@api_login_required
def api_get_sites():
    conn = get_db()
    rows = conn.execute("SELECT id, name, url FROM websites ORDER BY id DESC").fetchall()
    conn.close()
    result = []
    for r in rows:
        status, last_check = get_recent_status(r['id'])
        result.append({
            'id': r['id'],
            'name': r['name'],
            'url': r['url'],
            'status': 'online' if status == 1 else ('offline' if status == 0 else 'pending'),
            'uptime_30d': get_uptime_percentage(r['id'], 30),
            'uptime_7d': get_uptime_percentage(r['id'], 7),
            'uptime_1d': get_uptime_percentage(r['id'], 1),
            'last_check': last_check
        })
    return jsonify(result)

@app.route('/api/sites', methods=['POST'])
@api_login_required
def api_add_site():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    url = (data.get('url') or '').strip()
    if not name or not url:
        return jsonify({'error': 'Name and URL required'}), 400
    if not url.startswith('http'):
        url = 'https://' + url
    try:
        conn = get_db()
        conn.execute("INSERT INTO websites (name, url) VALUES (?, ?)", (name, url))
        conn.commit()
        conn.close()
        return jsonify({'success': True}), 201
    except sqlite3.IntegrityError:
        return jsonify({'error': 'URL already exists'}), 409

@app.route('/api/sites/<int:site_id>', methods=['DELETE'])
@api_login_required
def api_delete_site(site_id):
    conn = get_db()
    conn.execute("DELETE FROM websites WHERE id=?", (site_id,))
    conn.execute("DELETE FROM logs WHERE website_id=?", (site_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

# ============================================================
# RUN
# ============================================================
if __name__ == '__main__':
    print("Server: http://127.0.0.1:5000")
    print("Public Dashboard: http://127.0.0.1:5000/")
    print("Admin Login:      http://127.0.0.1:5000/admin  (admin / admin)")
    app.run(debug=True, use_reloader=False, host='0.0.0.0', port=5000)
