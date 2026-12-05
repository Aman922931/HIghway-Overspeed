import sqlite3
from pathlib import Path
from typing import Any
from datetime import datetime, timezone


def connect(db_path: str):
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(conn, table: str, column: str, ddl: str):
    cols = {r['name'] for r in conn.execute(f'PRAGMA table_info({table})').fetchall()}
    if column not in cols:
        conn.execute(f'ALTER TABLE {table} ADD COLUMN {column} {ddl}')


def init_db(db_path: str) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS vehicles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        track_id INTEGER NOT NULL,
        vehicle_type TEXT NOT NULL,
        plate TEXT DEFAULT '',
        first_seen TEXT NOT NULL,
        last_seen TEXT NOT NULL,
        max_speed REAL DEFAULT 0,
        overspeed INTEGER DEFAULT 0,
        owner_name TEXT DEFAULT '',
        email TEXT DEFAULT '',
        mobile TEXT DEFAULT ''
    );
    CREATE UNIQUE INDEX IF NOT EXISTS idx_vehicle_track ON vehicles(track_id);
    CREATE TABLE IF NOT EXISTS violations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        track_id INTEGER NOT NULL,
        vehicle_type TEXT NOT NULL,
        plate TEXT DEFAULT '',
        speed REAL NOT NULL,
        speed_limit REAL NOT NULL,
        fine REAL NOT NULL,
        timestamp TEXT NOT NULL,
        owner_name TEXT DEFAULT '',
        email TEXT DEFAULT '',
        mobile TEXT DEFAULT '',
        challan_path TEXT DEFAULT '',
        email_sent INTEGER DEFAULT 0,
        sms_sent INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS sms_outbox (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        violation_id INTEGER NOT NULL,
        mobile TEXT NOT NULL,
        message TEXT NOT NULL,
        created_at TEXT NOT NULL,
        sent_at TEXT DEFAULT '',
        status TEXT DEFAULT 'pending',
        error TEXT DEFAULT ''
    );
    ''')
    # Safe migration for the previous ZIP the user may already have run.
    _ensure_column(conn, 'vehicles', 'plate', "TEXT DEFAULT ''")
    _ensure_column(conn, 'violations', 'plate', "TEXT DEFAULT ''")
    _ensure_column(conn, 'violations', 'email_sent', 'INTEGER DEFAULT 0')
    _ensure_column(conn, 'violations', 'sms_sent', 'INTEGER DEFAULT 0')
    defaults = {
        'speed_limit': '60',
        'distance_meters': '15',
        'line1_percent': '45',
        'line2_percent': '60',
        'fine_amount': '1000',
    }
    for k, v in defaults.items():
        conn.execute('INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)', (k, v))
    conn.commit(); conn.close()


def get_settings(db_path: str) -> dict[str, str]:
    conn = connect(db_path)
    rows = conn.execute('SELECT key,value FROM settings').fetchall()
    conn.close()
    return {r['key']: r['value'] for r in rows}


def set_settings(db_path: str, values: dict[str, Any]) -> None:
    conn = connect(db_path)
    for k, v in values.items():
        conn.execute('INSERT INTO settings(key,value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (k, str(v)))
    conn.commit(); conn.close()


def upsert_vehicle(db_path: str, track_id: int, vehicle_type: str, max_speed: float, overspeed: bool, plate: str = '') -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn = connect(db_path)
    row = conn.execute('SELECT id FROM vehicles WHERE track_id=?', (track_id,)).fetchone()
    if row:
        conn.execute('''UPDATE vehicles SET last_seen=?, vehicle_type=?, plate=CASE WHEN ?<>'' THEN ? ELSE plate END,
                       max_speed=MAX(max_speed, ?), overspeed=MAX(overspeed, ?) WHERE track_id=?''',
                     (now, vehicle_type, plate, plate, max_speed, int(overspeed), track_id))
    else:
        conn.execute('''INSERT INTO vehicles(track_id, vehicle_type, plate, first_seen, last_seen, max_speed, overspeed)
                        VALUES (?, ?, ?, ?, ?, ?, ?)''',
                     (track_id, vehicle_type, plate, now, now, max_speed, int(overspeed)))
    conn.commit(); conn.close()


def update_vehicle_owner(db_path: str, track_id: int, owner_name: str, email: str, mobile: str, plate: str = '') -> None:
    conn = connect(db_path)
    conn.execute('UPDATE vehicles SET owner_name=?, email=?, mobile=?, plate=? WHERE track_id=?',
                 (owner_name, email, mobile, plate, track_id))
    conn.commit(); conn.close()


def get_vehicle(db_path: str, track_id: int):
    conn = connect(db_path)
    row = conn.execute('SELECT * FROM vehicles WHERE track_id=?', (track_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_violation(db_path: str, track_id: int, vehicle_type: str, speed: float, speed_limit: float, fine: float,
                     owner_name: str = '', email: str = '', mobile: str = '', challan_path: str = '', plate: str = '') -> int:
    now = datetime.now(timezone.utc).isoformat()
    conn = connect(db_path)
    cur = conn.execute('''INSERT INTO violations(track_id, vehicle_type, plate, speed, speed_limit, fine, timestamp, owner_name, email, mobile, challan_path)
                          VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
                      (track_id, vehicle_type, plate, speed, speed_limit, fine, now, owner_name, email, mobile, challan_path))
    vid = cur.lastrowid
    conn.commit(); conn.close()
    return int(vid)


def mark_notification_sent(db_path: str, violation_id: int, email: bool = False, sms: bool = False) -> None:
    conn = connect(db_path)
    conn.execute('UPDATE violations SET email_sent=MAX(email_sent, ?), sms_sent=MAX(sms_sent, ?) WHERE id=?',
                 (int(email), int(sms), violation_id))
    conn.commit(); conn.close()


def list_vehicles(db_path: str, limit: int = 200):
    conn = connect(db_path)
    rows = conn.execute('SELECT * FROM vehicles ORDER BY last_seen DESC LIMIT ?', (limit,)).fetchall()
    conn.close(); return [dict(r) for r in rows]


def list_violations(db_path: str, limit: int = 200):
    conn = connect(db_path)
    rows = conn.execute('SELECT * FROM violations ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
    conn.close(); return [dict(r) for r in rows]


def stats(db_path: str) -> dict:
    conn = connect(db_path)
    total = conn.execute('SELECT COUNT(*) c FROM vehicles').fetchone()['c']
    overspeed = conn.execute('SELECT COUNT(*) c FROM vehicles WHERE overspeed=1').fetchone()['c']
    violations = conn.execute('SELECT COUNT(*) c FROM violations').fetchone()['c']
    fines = conn.execute('SELECT COALESCE(SUM(fine),0) s FROM violations').fetchone()['s']
    conn.close()
    return {'total_vehicles': total, 'overspeed_vehicles': overspeed, 'violations': violations, 'total_fine': fines}


def update_pending_violations_contacts(db_path: str, track_id: int, owner_name: str, email: str, mobile: str, plate: str):
    conn = connect(db_path)
    rows = conn.execute('SELECT id FROM violations WHERE track_id=? AND sms_sent=0 ORDER BY id DESC', (track_id,)).fetchall()
    conn.execute('UPDATE violations SET owner_name=?, email=?, mobile=?, plate=? WHERE track_id=? AND sms_sent=0',
                 (owner_name, email, mobile, plate, track_id))
    conn.commit(); conn.close()
    return [int(r['id']) for r in rows]


def get_violation(db_path: str, violation_id: int):
    conn = connect(db_path)
    row = conn.execute('SELECT * FROM violations WHERE id=?', (violation_id,)).fetchone()
    conn.close(); return dict(row) if row else None


def update_violation_challan(db_path: str, violation_id: int, challan_path: str):
    conn = connect(db_path)
    conn.execute('UPDATE violations SET challan_path=? WHERE id=?', (challan_path, violation_id))
    conn.commit(); conn.close()


def enqueue_sms(db_path: str, violation_id: int, mobile: str, message: str) -> int:
    now = datetime.now(timezone.utc).isoformat()
    conn = connect(db_path)
    cur = conn.execute('''INSERT INTO sms_outbox(violation_id,mobile,message,created_at,status)
                          VALUES(?,?,?,?, 'pending')''', (violation_id, mobile, message, now))
    outbox_id = int(cur.lastrowid)
    conn.commit(); conn.close(); return outbox_id


def list_pending_sms(db_path: str, limit: int = 20):
    conn = connect(db_path)
    rows = conn.execute("SELECT * FROM sms_outbox WHERE status='pending' ORDER BY id LIMIT ?", (limit,)).fetchall()
    conn.close(); return [dict(r) for r in rows]


def set_sms_status(db_path: str, outbox_id: int, status: str, error: str = ''):
    conn = connect(db_path)
    sent_at = datetime.now(timezone.utc).isoformat() if status == 'sent' else ''
    conn.execute('UPDATE sms_outbox SET status=?, sent_at=?, error=? WHERE id=?', (status, sent_at, error, outbox_id))
    row = conn.execute('SELECT violation_id FROM sms_outbox WHERE id=?', (outbox_id,)).fetchone()
    if row and status == 'sent':
        conn.execute('UPDATE violations SET sms_sent=1 WHERE id=?', (row['violation_id'],))
    conn.commit(); conn.close()
    return int(row['violation_id']) if row else None
