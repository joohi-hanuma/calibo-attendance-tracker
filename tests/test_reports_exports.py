from datetime import date
from tests.conftest import login_client


def test_reports_and_csv_excel_exports(client, seed_fixtures):
    b1 = seed_fixtures['b1']
    lr1 = seed_fixtures['lr1']
    today = date.today()

    tr_csrf = login_client(client, 'tr1@test.local', 'Trainer@123')
    client.post('/api/trainer/attendance/mark', json={
        'batch_id': b1.id,
        'date': today.isoformat(),
        'entries': [{'learner_id': lr1.id, 'status': 'present', 'remarks': '=SUM(1,2)'}],
    }, headers={'X-CSRF-Token': tr_csrf})

    # Daily JSON & CSV (formula injection neutralized)
    r_daily = client.get(f'/api/reports/daily?batch_id={b1.id}&date={today.isoformat()}')
    assert r_daily.status_code == 200
    assert r_daily.get_json()['summary']['present'] == 1

    r_csv = client.get(f'/api/reports/daily?batch_id={b1.id}&date={today.isoformat()}&export=csv')
    assert r_csv.status_code == 200
    assert "''" not in r_csv.data.decode('utf-8-sig')
    assert "'=SUM(1,2)" in r_csv.data.decode('utf-8-sig')

    # Monthly Excel export (valid PK zip signature)
    r_xlsx = client.get(f'/api/reports/monthly?batch_id={b1.id}&year={today.year}&month={today.month}&export=xlsx')
    assert r_xlsx.status_code == 200
    assert r_xlsx.data[:2] == b'PK'

    # Batch-wise & Individual reports
    assert client.get('/api/reports/batch-wise').status_code == 200
    login_client(client, 'lr1@test.local', 'Learner@123')
    assert client.get('/api/reports/individual').status_code == 200
    assert client.get(f"/api/reports/individual?learner_id={seed_fixtures['lr2'].id}").status_code == 403
    assert client.get('/api/reports/batch-wise').status_code == 403
