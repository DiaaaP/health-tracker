import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from test_api import client, register, auth_headers
from backend import database


def log_payload(notes='Original diary'):
    return dict(entry_date=date.today().isoformat(), mood='calm', energy='medium', symptoms=['none'], notes=notes)


def pregnancy():
    return dict(mode='pregnancy', confirmed=True, last_period_date=(date.today()-timedelta(days=114)).isoformat())


def test_independent_guest_browsers_and_owner_clear(client):
    client.post('/api/logs', json=log_payload())
    client.post('/api/periods', json={'start_date': date.today().isoformat()})
    client.put('/api/tracking', json=pregnancy())
    assert client.cookies.get('sana_guest')
    with TestClient(client.app) as other:
        assert other.get('/api/logs').json() == []
        assert other.get('/api/periods').json() == []
        assert other.get('/api/tracking').json()['mode'] == 'cycle'
        assert other.cookies.get('sana_guest') != client.cookies.get('sana_guest')
        other.post('/api/logs', json=log_payload('Another browser'))
        assert other.delete('/api/data').status_code == 204
    assert client.get('/api/logs').json()[0]['notes'] == 'Original diary'
    assert client.get('/api/tracking').json()['mode'] == 'pregnancy'


def test_account_tracking_survives_new_client_and_logout(client):
    headers = auth_headers(register(client, 'persist@example.com'))
    client.put('/api/tracking', headers=headers, json=pregnancy())
    with TestClient(client.app) as restarted:
        assert restarted.get('/api/tracking', headers=headers).json()['mode'] == 'pregnancy'
        assert restarted.get('/api/calendar', headers=headers).json()['pregnancy']['weeks'] == 16
    assert client.post('/api/auth/logout', headers=headers).status_code == 204
    login = client.post('/api/auth/login', json=dict(email='persist@example.com', password='strong-pass-123')).json()
    assert client.get('/api/tracking', headers=auth_headers(login)).json()['mode'] == 'pregnancy'


def test_backup_validation_never_deletes_existing_records(client):
    client.post('/api/logs', json=log_payload())
    backup = client.get('/api/backup').json()
    backup['logs'][0]['mood'] = 'invalid'
    assert client.post('/api/backup/restore', json=backup).status_code == 422
    assert client.get('/api/logs').json()[0]['notes'] == 'Original diary'
    backup['logs'][0]['mood'] = 'calm'
    start = (date.today()-timedelta(days=5)).isoformat()
    backup['periods'] = [dict(start_date=start), dict(start_date=start)]
    assert client.post('/api/backup/restore', json=backup).status_code == 422
    assert client.get('/api/logs').json()[0]['notes'] == 'Original diary'


def test_backup_rolls_back_a_database_failure(client):
    client.post('/api/logs', json=log_payload())
    backup = client.get('/api/backup').json()
    backup['logs'][0]['notes'] = 'ROLLBACK_TEST'
    with database.get_connection() as connection:
        connection.execute("CREATE TRIGGER fail_restore BEFORE INSERT ON daily_logs WHEN NEW.notes='ROLLBACK_TEST' BEGIN SELECT RAISE(ABORT, 'injected failure'); END")
    with pytest.raises(sqlite3.IntegrityError):
        client.post('/api/backup/restore', json=backup)
    assert client.get('/api/logs').json()[0]['notes'] == 'Original diary'


def test_restore_pregnancy_and_full_export_are_owner_scoped(client):
    first = auth_headers(register(client, 'backup-first@example.com'))
    second = auth_headers(register(client, 'backup-second@example.com'))
    for i in range(105):
        log = log_payload()
        log['entry_date'] = (date.today()-timedelta(days=i)).isoformat()
        assert client.post('/api/logs', headers=first, json=log).status_code == 201
    client.put('/api/tracking', headers=first, json=pregnancy())
    backup = client.get('/api/backup', headers=first).json()
    assert len(backup['logs']) == 105
    assert all('guest_key' not in log and 'user_id' not in log for log in backup['logs'])
    backup['tracking']['confirmed'] = True
    assert client.post('/api/backup/restore', headers=second, json=backup).status_code == 200
    assert client.get('/api/tracking', headers=second).json()['mode'] == 'pregnancy'
    assert client.post('/api/periods', headers=second, json={'start_date': date.today().isoformat()}).status_code == 409
    assert client.get('/api/summary', headers=second).json()['logs_count'] == 105
    client.delete('/api/data', headers=second)
    assert client.get('/api/summary', headers=first).json()['logs_count'] == 105
    assert client.get('/api/logs').json() == []


def test_version_one_backup_and_health(client):
    payload = dict(format='sana-backup', version=1, logs=[log_payload()], periods=[])
    assert client.post('/api/backup/restore', json=payload).status_code == 200
    assert client.get('/api/tracking').json()['mode'] == 'cycle'
    health = client.get('/api/health')
    assert health.json()['storage'] == 'sqlite'
    assert health.headers['Cache-Control'] == 'no-store'
