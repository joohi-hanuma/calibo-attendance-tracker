from datetime import date, timedelta
from app.models import Attendance, AttendanceAuditLog
from tests.conftest import login_client


def test_attendance_mark_duplicate_prevention_and_audit(client, seed_fixtures):
    b1 = seed_fixtures['b1']
    lr1 = seed_fixtures['lr1']
    lr_off = seed_fixtures['lr_off']
    today = date.today().isoformat()

    # Trainer marks attendance
    tr_csrf = login_client(client, 'tr1@test.local', 'Trainer@123')
    res = client.post('/api/trainer/attendance/mark', json={
        'batch_id': b1.id,
        'date': today,
        'entries': [
            {'learner_id': lr1.id, 'status': 'present', 'remarks': 'On time'},
            {'learner_id': lr_off.id, 'status': 'present'},  # inactive must error
        ],
    }, headers={'X-CSRF-Token': tr_csrf})
    assert res.status_code == 200
    rr = res.get_json()['results']
    assert rr['created'] == 1
    assert len(rr['errors']) == 1

    # Re-submitting identical record does not create duplicate row
    res2 = client.post('/api/trainer/attendance/mark', json={
        'batch_id': b1.id,
        'date': today,
        'entries': [{'learner_id': lr1.id, 'status': 'present', 'remarks': 'On time'}],
    }, headers={'X-CSRF-Token': tr_csrf})
    assert res2.status_code == 200
    assert res2.get_json()['results']['unchanged'] == 1
    assert Attendance.query.filter_by(learner_id=lr1.id, batch_id=b1.id).count() == 1

    # Trainer cannot mark outside correction window (default 7 days)
    old_date = (date.today() - timedelta(days=20)).isoformat()
    res3 = client.post('/api/trainer/attendance/mark', json={
        'batch_id': b1.id,
        'date': old_date,
        'entries': [{'learner_id': lr1.id, 'status': 'absent'}],
    }, headers={'X-CSRF-Token': tr_csrf})
    assert res3.status_code == 400

    # Trainer cannot forge 'on_leave' without an approved leave application
    forge = client.post('/api/trainer/attendance/mark', json={
        'batch_id': b1.id,
        'date': today,
        'entries': [{'learner_id': lr1.id, 'status': 'on_leave'}],
    }, headers={'X-CSRF-Token': tr_csrf})
    assert forge.status_code == 400
    assert len(forge.get_json()['results']['errors']) == 1

    # Admin corrects attendance with audit log
    ad_csrf = login_client(client, 'admin@test.local', 'Admin@123')
    att = Attendance.query.filter_by(learner_id=lr1.id, batch_id=b1.id).first()
    corr = client.put(f'/api/admin/attendance/{att.id}', json={
        'status': 'late',
        'reason': 'Biometric log confirmed late entry',
    }, headers={'X-CSRF-Token': ad_csrf})
    assert corr.status_code == 200
    logs = AttendanceAuditLog.query.filter_by(attendance_id=att.id).all()
    assert len(logs) == 1
    assert logs[0].previous_status == 'present'
    assert logs[0].new_status == 'late'
