from datetime import date, timedelta

from test_api import client, register, auth_headers  # Reuse the isolated SQLite fixture.
from backend.cycle import build_calendar


def pregnancy_payload(**changes):
    return dict(mode='pregnancy', confirmed=True,
                last_period_date=(date.today() - timedelta(days=84)).isoformat(), **changes)


def test_mode_is_persistent_and_isolated(client):
    first = auth_headers(register(client, 'mode-first@example.com'))
    second = auth_headers(register(client, 'mode-second@example.com'))
    assert client.get('/api/tracking', headers=first).json()['mode'] == 'cycle'
    assert client.put('/api/tracking', headers=first, json=pregnancy_payload()).status_code == 200
    assert client.get('/api/tracking', headers=first).json()['mode'] == 'pregnancy'
    assert client.get('/api/tracking', headers=second).json()['mode'] == 'cycle'
    assert client.get('/api/tracking').json()['mode'] == 'cycle'
    assert client.get('/api/tracking', headers={'Authorization': 'Bearer invalid'}).status_code == 401


def test_activation_requires_confirmation_and_valid_date(client):
    payload = pregnancy_payload()
    payload['confirmed'] = False
    assert client.put('/api/tracking', json=payload).status_code == 422
    payload['confirmed'] = True
    for invalid in [None, '2026-02-30', (date.today() + timedelta(days=1)).isoformat(),
                    (date.today() - timedelta(days=302)).isoformat()]:
        payload['last_period_date'] = invalid
        assert client.put('/api/tracking', json=payload).status_code == 422
    assert client.get('/api/tracking').json()['mode'] == 'cycle'


def test_pregnancy_pauses_periods_but_keeps_history_and_diary(client):
    start = (date.today() - timedelta(days=84)).isoformat()
    period = client.post('/api/periods', json={'start_date': start}).json()
    assert client.put('/api/tracking', json=pregnancy_payload()).status_code == 200
    assert client.post('/api/periods', json={'start_date': date.today().isoformat()}).status_code == 409
    assert client.patch(f"/api/periods/{period['id']}", json={'flow': 'light'}).status_code == 409
    assert client.delete(f"/api/periods/{period['id']}").status_code == 409
    assert client.get('/api/periods').json()[0]['id'] == period['id']
    log = dict(entry_date=date.today().isoformat(), mood='calm', energy='medium', notes='Test note')
    assert client.post('/api/logs', json=log).status_code == 201
    calendar = client.get('/api/calendar').json()
    assert calendar['tracking_mode'] == 'pregnancy'
    assert calendar['pregnancy']['weeks'] == 12
    assert calendar['pregnancy']['days'] == 0
    assert calendar['pregnancy_dates']
    assert calendar['recorded_period_dates'] == []  # History lies in an earlier month.
    assert calendar['predicted_period_dates'] == calendar['fertile_dates'] == calendar['ovulation_dates'] == []
    assert calendar['next_period_start'] is None
    assert calendar['next_fertile_start'] is None
    assert calendar['is_late'] is False and calendar['late_days'] == 0
    summary = client.get('/api/summary').json()
    assert summary['cycle_length'] is None
    assert summary['logs_count'] == 1 and summary['status'] == 'ready'


def test_return_to_cycle_avoids_a_false_pregnancy_gap(client):
    start = (date.today() - timedelta(days=84)).isoformat()
    client.post('/api/periods', json={'start_date': start})
    client.put('/api/tracking', json=pregnancy_payload())
    response = client.put('/api/tracking', json={'mode': 'cycle'})
    assert response.json()['cycle_resume_date'] == date.today().isoformat()
    calendar = client.get('/api/calendar').json()
    assert not calendar['has_data'] and not calendar['is_late']
    assert calendar['next_period_start'] is None
    assert len(client.get('/api/periods').json()) == 1
    assert client.post('/api/periods', json={'start_date': date.today().isoformat()}).status_code == 201
    calendar = client.get('/api/calendar').json()
    assert calendar['has_data'] and calendar['current_cycle_day'] == 1
    assert calendar['next_period_start'] == (date.today() + timedelta(days=28)).isoformat()


def test_clear_data_resets_only_current_owners_mode(client):
    first = auth_headers(register(client, 'clear-mode-first@example.com'))
    second = auth_headers(register(client, 'clear-mode-second@example.com'))
    for headers in [first, second]:
        client.put('/api/tracking', headers=headers, json=pregnancy_payload())
    assert client.delete('/api/data', headers=first).status_code == 204
    assert client.get('/api/tracking', headers=first).json()['mode'] == 'cycle'
    assert client.get('/api/tracking', headers=second).json()['mode'] == 'pregnancy'


def test_late_period_does_not_invent_future_cycles():
    calendar = build_calendar([{'start_date': '2026-08-01', 'end_date': '2026-08-05'}],
                              2026, 11, today=date(2026, 10, 15))
    assert calendar['is_late']
    assert calendar['expected_period_start'] == '2026-08-29'
    assert calendar['predicted_period_dates'] == calendar['fertile_dates'] == calendar['ovulation_dates'] == []
    assert calendar['next_fertile_start'] is None


def test_period_validation_prevents_future_overlapping_and_long_entries(client):
    today = date.today()
    start = today - timedelta(days=10)
    first = client.post('/api/periods', json={'start_date': start.isoformat(), 'end_date': (start + timedelta(days=4)).isoformat()})
    assert first.status_code == 201
    overlap = client.post('/api/periods', json={'start_date': (start + timedelta(days=1)).isoformat()})
    assert overlap.status_code == 409 and overlap.json()['detail'] == 'period_overlap'
    assert client.post('/api/periods', json={'start_date': (today + timedelta(days=1)).isoformat()}).status_code == 422
    assert client.patch(f"/api/periods/{first.json()['id']}", json={'end_date': today.isoformat()}).status_code == 422
    assert len(client.get('/api/periods').json()) == 1


def test_pregnancy_calendar_retains_preexisting_last_period():
    settings = dict(mode='pregnancy', last_period_date='2026-09-01', cycle_resume_date=None)
    calendar = build_calendar([{'start_date': '2026-09-01', 'end_date': '2026-09-05'}],
                              2026, 9, today=date(2026, 11, 22), tracking=settings)
    assert len(calendar['recorded_period_dates']) == 5
    assert calendar['pregnancy_dates'][0] == '2026-09-01'
    assert calendar['pregnancy']['due_date'] == '2027-06-08'
