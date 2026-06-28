import sqlite3
import os
import hashlib
import secrets
from datetime import datetime, timedelta

DATABASE_PATH = os.path.join(os.path.dirname(__file__), 'crm.db')

def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Users table (for admin login)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 2. Leads table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT,
            company TEXT,
            message TEXT,
            source TEXT,
            status TEXT DEFAULT 'new',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 3. Notes table (chronological updates)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (lead_id) REFERENCES leads (id) ON DELETE CASCADE
        )
    ''')
    
    # 4. Sessions table (for auth tokens)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE NOT NULL,
            username TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TEXT NOT NULL
        )
    ''')
    
    conn.commit()
    conn.close()

# ----------------- SECURITY & PASSWORD HASHING -----------------

def hash_password(password, salt_hex):
    salt_bytes = bytes.fromhex(salt_hex)
    pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt_bytes, 100000)
    return pwd_hash.hex()

def generate_salt():
    return os.urandom(16).hex()

def create_admin_user(username, password):
    conn = get_db_connection()
    cursor = conn.cursor()
    salt = generate_salt()
    pwd_hash = hash_password(password, salt)
    try:
        cursor.execute('''
            INSERT INTO users (username, password_hash, salt)
            VALUES (?, ?, ?)
        ''', (username, pwd_hash, salt))
        conn.commit()
        success = True
    except sqlite3.IntegrityError:
        success = False
    conn.close()
    return success

def verify_admin_user(username, password):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        pwd_hash = hash_password(password, user['salt'])
        if pwd_hash == user['password_hash']:
            return {'id': user['id'], 'username': user['username']}
    return None

def change_admin_password(username, new_password):
    conn = get_db_connection()
    cursor = conn.cursor()
    salt = generate_salt()
    pwd_hash = hash_password(new_password, salt)
    cursor.execute('''
        UPDATE users 
        SET password_hash = ?, salt = ? 
        WHERE username = ?
    ''', (pwd_hash, salt, username))
    conn.commit()
    conn.close()

# ----------------- SESSION MANAGEMENT -----------------

def create_session(username, duration_hours=24):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Generate secure random token
    token = secrets.token_urlsafe(32)
    expires_at = (datetime.now() + timedelta(hours=duration_hours)).isoformat()
    
    cursor.execute('''
        INSERT INTO sessions (token, username, expires_at)
        VALUES (?, ?, ?)
    ''', (token, username, expires_at))
    conn.commit()
    conn.close()
    return token

def verify_session(token):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Clean up expired sessions on check to keep DB small
    now_str = datetime.now().isoformat()
    cursor.execute('DELETE FROM sessions WHERE expires_at < ?', (now_str,))
    conn.commit()
    
    cursor.execute('SELECT * FROM sessions WHERE token = ?', (token,))
    session_row = cursor.fetchone()
    conn.close()
    
    if session_row:
        if session_row['expires_at'] > now_str:
            return session_row['username']
    return None

def delete_session(token):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM sessions WHERE token = ?', (token,))
    conn.commit()
    conn.close()

# ----------------- LEADS CRUD OPERATIONS -----------------

def create_lead(name, email, phone=None, company=None, message=None, source=None, status='new', created_at=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    created_time = created_at if created_at else now_str
    
    cursor.execute('''
        INSERT INTO leads (name, email, phone, company, message, source, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (name, email, phone, company, message, source, status, created_time, created_time))
    lead_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return lead_id

def get_leads(search=None, status=None, source=None, sort_by='created_at', sort_order='desc'):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = 'SELECT * FROM leads WHERE 1=1'
    params = []
    
    if search:
        query += ' AND (name LIKE ? OR email LIKE ? OR company LIKE ? OR message LIKE ?)'
        search_param = f'%{search}%'
        params.extend([search_param, search_param, search_param, search_param])
        
    if status:
        query += ' AND status = ?'
        params.append(status)
        
    if source:
        query += ' AND source = ?'
        params.append(source)
        
    # Whitelist sorting columns to avoid SQL injection
    allowed_sort_cols = {
        'id': 'id',
        'name': 'name',
        'email': 'email',
        'company': 'company',
        'status': 'status',
        'source': 'source',
        'created_at': 'created_at',
        'updated_at': 'updated_at'
    }
    sort_col = allowed_sort_cols.get(sort_by, 'created_at')
    direction = 'DESC' if sort_order.lower() == 'desc' else 'ASC'
    
    query += f' ORDER BY {sort_col} {direction}'
    
    cursor.execute(query, params)
    leads = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return leads

def get_lead_by_id(lead_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM leads WHERE id = ?', (lead_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def update_lead_details(lead_id, name, email, phone, company, message, source, status):
    conn = get_db_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cursor.execute('''
        UPDATE leads
        SET name = ?, email = ?, phone = ?, company = ?, message = ?, source = ?, status = ?, updated_at = ?
        WHERE id = ?
    ''', (name, email, phone, company, message, source, status, now_str, lead_id))
    conn.commit()
    conn.close()

def update_lead_status(lead_id, status):
    conn = get_db_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cursor.execute('''
        UPDATE leads
        SET status = ?, updated_at = ?
        WHERE id = ?
    ''', (status, now_str, lead_id))
    conn.commit()
    conn.close()

def delete_lead(lead_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM leads WHERE id = ?', (lead_id,))
    conn.commit()
    conn.close()

# ----------------- LEAD NOTES OPERATIONS -----------------

def get_notes_for_lead(lead_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM notes WHERE lead_id = ? ORDER BY created_at ASC', (lead_id,))
    notes = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return notes

def add_note_to_lead(lead_id, content, created_at=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    created_time = created_at if created_at else now_str
    cursor.execute('''
        INSERT INTO notes (lead_id, content, created_at)
        VALUES (?, ?, ?)
    ''', (lead_id, content, created_time))
    note_id = cursor.lastrowid
    
    # Update lead's updated_at timestamp
    cursor.execute('UPDATE leads SET updated_at = ? WHERE id = ?', (now_str, lead_id))
    
    conn.commit()
    conn.close()
    return note_id

# ----------------- DASHBOARD METRICS -----------------

def get_dashboard_metrics():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Total Leads
    cursor.execute('SELECT COUNT(*) FROM leads')
    total_leads = cursor.fetchone()[0] or 0
    
    # 2. Status Counts
    cursor.execute("SELECT COUNT(*) FROM leads WHERE status = 'new'")
    new_leads = cursor.fetchone()[0] or 0
    
    cursor.execute("SELECT COUNT(*) FROM leads WHERE status = 'contacted'")
    contacted_leads = cursor.fetchone()[0] or 0
    
    cursor.execute("SELECT COUNT(*) FROM leads WHERE status = 'converted'")
    converted_leads = cursor.fetchone()[0] or 0
    
    # 3. Conversion Rate
    conversion_rate = round((converted_leads / total_leads * 100), 1) if total_leads > 0 else 0.0
    
    # 4. Daily Leads Trend (last 7 days counts)
    daily_counts = []
    daily_labels = []
    for i in range(6, -1, -1):
        day = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
        # match date ignoring time
        cursor.execute("SELECT COUNT(*) FROM leads WHERE date(created_at) = ?", (day,))
        count = cursor.fetchone()[0] or 0
        daily_counts.append(count)
        
        day_label = (datetime.now() - timedelta(days=i)).strftime('%b %d')
        daily_labels.append(day_label)
        
    # 5. Lead Sources breakdown
    cursor.execute('''
        SELECT source, COUNT(*) as count 
        FROM leads 
        GROUP BY source 
        ORDER BY count DESC
    ''')
    sources = [dict(row) for row in cursor.fetchall()]
    
    conn.close()
    
    return {
        'total_leads': total_leads,
        'new_leads': new_leads,
        'contacted_leads': contacted_leads,
        'converted_leads': converted_leads,
        'conversion_rate': conversion_rate,
        'chart_trend_data': daily_counts,
        'chart_trend_labels': daily_labels,
        'sources_data': sources
    }
