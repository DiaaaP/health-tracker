"""Fictional presentation records in a separate SQLite database."""
import json
from datetime import date, timedelta
from pathlib import Path

from . import database
from .auth import hash_password

DEMO_PATH = Path(__file__).with_name('sana_demo.db').resolve()
DEMO_PASSWORD = 'SanaDemo2026!'
ACCOUNTS = [('Aigerim', 'aigerim@example.com', 'cycle', 42),
            ('Dana', 'dana@example.com', 'pregnancy', 35)]


def seed_demo(reset: bool = False) -> None:
    if database.DATABASE_PATH.resolve() != DEMO_PATH:
        raise ValueError('Demo seeding is allowed only in backend/sana_demo.db')
    database.init_db()
    today = date.today()
    output = DEMO_PATH.parent.parent / 'demo-backups'
    output.mkdir(exist_ok=True)
    with database.get_connection() as connection:
        for name, email, mode, count in ACCOUNTS:
            row = connection.execute('SELECT id FROM users WHERE email=?', (email,)).fetchone()
            if row and not reset:
                continue
            if row:
                user_id = row['id']
                for table in ('daily_logs', 'periods', 'sessions', 'chat_messages'):
                    connection.execute(f'DELETE FROM {table} WHERE user_id=?', (user_id,))
                connection.execute('UPDATE users SET name=?, password_hash=? WHERE id=?', (name, hash_password(DEMO_PASSWORD), user_id))
            else:
                user_id = connection.execute('INSERT INTO users (name,email,password_hash) VALUES (?,?,?)',
                                             (name, email, hash_password(DEMO_PASSWORD))).lastrowid
            lmp = today - timedelta(days=114)
            starts = [lmp - timedelta(days=57), lmp - timedelta(days=28), lmp] if mode == 'pregnancy' else [today-timedelta(days=days) for days in ([89,61,32,4] if name == 'Aigerim' else [98,69,40,12])]
            periods = [dict(start_date=start.isoformat(), end_date=(start+timedelta(days=4)).isoformat(), flow='medium') for start in starts]
            logs = []
            for index in range(count):
                day = today - timedelta(days=count-index-1)
                logs.append(dict(entry_date=day.isoformat(), mood=['calm','happy','sensitive','calm','sad','happy','calm'][index % 7],
                                 energy=['medium','high','medium','low','medium','high','high'][index % 7],
                                 symptoms=[['none'],['none'],['headache'],['bloating'],['none'],['back'],['none']][index % 7],
                                 notes=f'Fictional demo diary for {name}. '+(['Rested well and took a short walk.','A quieter day; noted my mood and energy.','Recorded symptoms and stayed hydrated.'][index % 3])))
            connection.executemany('INSERT INTO periods (start_date,end_date,flow,user_id) VALUES (?,?,?,?)',
                                   [(p['start_date'],p['end_date'],p['flow'],user_id) for p in periods])
            connection.executemany('INSERT INTO daily_logs (entry_date,mood,energy,symptoms,notes,user_id) VALUES (?,?,?,?,?,?)',
                                   [(log['entry_date'],log['mood'],log['energy'],json.dumps(log['symptoms']),log['notes'],user_id) for log in logs])
            tracking = dict(mode=mode,last_period_date=lmp.isoformat() if mode == 'pregnancy' else None,cycle_resume_date=None)
            connection.execute('INSERT INTO tracking_settings (owner_key,mode,last_period_date,cycle_resume_date) VALUES (?,?,?,NULL) '
                               'ON CONFLICT(owner_key) DO UPDATE SET mode=excluded.mode,last_period_date=excluded.last_period_date,cycle_resume_date=NULL',
                               (f'user:{user_id}',mode,tracking['last_period_date']))
            backup = dict(format='sana-backup',version=2,logs=logs,periods=periods,tracking=tracking)
            (output / f'{name.lower()}-demo-backup.json').write_text(json.dumps(backup,ensure_ascii=False,indent=2),encoding='utf-8')
