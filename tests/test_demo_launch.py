import importlib.util
import socket
from pathlib import Path

import pytest

from backend import database, demo


def test_demo_seeding_is_separate_repeatable_and_guarded(tmp_path, monkeypatch):
    selected = tmp_path / 'sana_demo.db'
    monkeypatch.setattr(database, 'DATABASE_PATH', selected)
    monkeypatch.setattr(demo, 'DEMO_PATH', selected)
    demo.seed_demo()
    with database.get_connection() as connection:
        assert connection.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 2
        assert connection.execute('SELECT COUNT(*) FROM daily_logs').fetchone()[0] == 77
        assert connection.execute("SELECT COUNT(*) FROM tracking_settings WHERE mode='pregnancy'").fetchone()[0] == 1
        dana = connection.execute("SELECT id FROM users WHERE email='dana@example.com'").fetchone()[0]
        connection.execute("UPDATE daily_logs SET notes='A presentation change' WHERE user_id=?", (dana,))
    demo.seed_demo()
    with database.get_connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM daily_logs WHERE notes='A presentation change'").fetchone()[0] == 35
    monkeypatch.setattr(database, 'DATABASE_PATH', tmp_path / 'personal.db')
    with pytest.raises(ValueError):
        demo.seed_demo(reset=True)
    assert not database.DATABASE_PATH.exists()


def test_launcher_skips_an_occupied_port_without_stopping_it(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location('sana_launcher', Path(__file__).resolve().parents[1] / 'main.py')
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    monkeypatch.setattr(launcher, 'running_sana', lambda *args: False)
    with socket.socket() as occupied:
        occupied.bind(('127.0.0.1', 0))
        occupied.listen()
        port = occupied.getsockname()[1]
        if port > 65515:
            pytest.skip('Ephemeral port is too close to the upper bound')
        selected, existing = launcher.select_port(port, tmp_path / 'demo.db', True)
        assert selected != port and not existing
        # The original listener still owns its port.
        assert occupied.getsockname()[1] == port
