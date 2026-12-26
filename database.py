import sqlite3, os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
DB = os.getenv('DB_PATH', str(Path(__file__).with_name('smartserve.db')))
TZ = ZoneInfo('Asia/Amman')
TIMES = ['10:00','11:00','12:00','12:30','15:00']
SERVICES = [('consultation','استشارة تقنية',25),('website','تصميم موقع إلكتروني',300),('mobile','تصميم تطبيق موبايل',500),('design','تصميم جرافيك',100),('maintenance','صيانة تقنية',50)]
def today(): return datetime.now(TZ).date()
def connect():
    c=sqlite3.connect(DB, timeout=10); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c

def init():
    with connect() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY,name TEXT NOT NULL,phone TEXT UNIQUE NOT NULL,email TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS services(id TEXT PRIMARY KEY,name TEXT,price REAL);
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,customer_id INTEGER REFERENCES customers(id),service_id TEXT REFERENCES services(id),status TEXT);
        CREATE TABLE IF NOT EXISTS appointments(id INTEGER PRIMARY KEY,customer_id INTEGER REFERENCES customers(id),service_id TEXT REFERENCES services(id),datetime TEXT,status TEXT DEFAULT 'booked');
        CREATE UNIQUE INDEX IF NOT EXISTS occupied ON appointments(service_id,datetime) WHERE status='booked';
        CREATE TABLE IF NOT EXISTS slots(day TEXT,time TEXT,PRIMARY KEY(day,time));
        CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY,customer_id INTEGER REFERENCES customers(id),description TEXT,related TEXT,status TEXT DEFAULT 'open');
        CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY,customer_id INTEGER REFERENCES customers(id),message TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS handoffs(id INTEGER PRIMARY KEY,customer_id INTEGER REFERENCES customers(id),reason TEXT,status TEXT DEFAULT 'pending');
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT);''')
        if not c.execute("SELECT 1 FROM meta WHERE key='seed'").fetchone():
            c.executemany('INSERT INTO customers VALUES (?,?,?,?)',[(i,'عميل تجريبي '+str(i),'0791234567' if i==1 else f'079000{i:04d}',f'customer{i}@example.com') for i in range(1,11)])
            c.executemany('INSERT INTO services VALUES (?,?,?)',SERVICES)
            ids=[1024]+list(range(1001,1015))
            c.executemany('INSERT INTO orders VALUES (?,?,?,?)',[(n,1 if j==0 else (j%10)+1,SERVICES[j%5][0],['Pending','In progress','Completed','Cancelled'][j%4]) for j,n in enumerate(ids)])
            d=today(); next_day=d+timedelta(days=1)
            while next_day.weekday()==5: next_day+=timedelta(days=1)
            c.execute("INSERT INTO appointments(customer_id,service_id,datetime) VALUES(1,'consultation',?)",(f'{next_day}T10:00',))
            c.execute("INSERT INTO meta VALUES('seed','1')")
        for i in range(15):
            d=today()+timedelta(days=i)
            c.executemany('INSERT OR IGNORE INTO slots VALUES(?,?)',[(str(d),t) for t in TIMES])

def rows(cursor): return [dict(r) for r in cursor.fetchall()]
def one(cursor):
    r=cursor.fetchone(); return dict(r) if r else None
