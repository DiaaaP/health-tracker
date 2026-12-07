"""Run the full SANA app, including FastAPI and SQLite, from PyCharm or a shortcut."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import sqlite3
import threading
import time
import urllib.error
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent


def running_sana(port, database_path, demo):
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=0.5) as response:
            info = json.load(response)
        instance = hashlib.sha256(database_path.resolve().as_posix().encode()).hexdigest()[:16]
        return info.get('service') == 'sana-api' and info.get('instance') == instance and info.get('version') == '0.4.0' and info.get('demo_mode') == demo
    except (OSError, ValueError):
        return False


def select_port(first, database_path, demo):
    for port in range(first, min(first + 20, 65536)):
        if running_sana(port, database_path, demo):
            return port, True
        with socket.socket() as listener:
            try:
                listener.bind(('127.0.0.1', port))
                return port, False
            except OSError:
                continue
    raise RuntimeError('No available SANA port. Choose another --port.')


def open_when_ready(port, database_path, demo):
    for _ in range(80):
        if running_sana(port, database_path, demo):
            webbrowser.open(f'http://127.0.0.1:{port}/')
            return
        time.sleep(0.25)


def main():
    parser = argparse.ArgumentParser(description='Start the complete SANA application')
    parser.add_argument('--demo', action='store_true', help='Use the separate fictional presentation database')
    parser.add_argument('--reset-demo', action='store_true', help='Reset the two fictional demo accounts only')
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65515:
        parser.error('--port must be between 1024 and 65515')
    if args.reset_demo and not args.demo:
        parser.error('--reset-demo requires --demo')
    os.chdir(ROOT)
    selected_db = ROOT / 'backend' / ('sana_demo.db' if args.demo else 'sana.db')
    os.environ['SANA_DB_PATH'] = str(selected_db)
    os.environ['SANA_DEMO'] = '1' if args.demo else '0'
    port, existing = select_port(args.port, selected_db, args.demo)
    if args.reset_demo and existing:
        parser.error('Stop the running demo before resetting its accounts.')
    if not existing:
        if args.demo:
            from backend.demo import seed_demo
            seed_demo(reset=args.reset_demo)
        elif selected_db.exists():
            backups = ROOT / 'database-backups'
            backups.mkdir(exist_ok=True)
            destination = backups / f'sana-before-start-{time.time_ns()}.db'
            with sqlite3.connect(selected_db) as source, sqlite3.connect(destination) as target:
                source.backup(target)
    print(f'SANA {"DEMO (fictional data)" if args.demo else "LOCAL"}: http://127.0.0.1:{port}/', flush=True)
    print(f'SQLite: {selected_db}', flush=True)
    if args.demo:
        print('Demo password: SanaDemo2026! | aigerim@example.com | dana@example.com', flush=True)
    if not args.no_browser:
        threading.Thread(target=open_when_ready,args=(port,selected_db,args.demo),daemon=not existing).start()
    if existing:
        print('Reusing this SANA instance; other projects were left running.')
        return
    import uvicorn
    uvicorn.run('backend.main:app', host='127.0.0.1', port=port)


if __name__ == '__main__':
    main()
