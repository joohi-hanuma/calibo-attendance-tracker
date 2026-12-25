import io
from datetime import date, timedelta
from app.models import Attendance
from tests.conftest import login_client


def _next_weekday(d: date) -> date:
    cur = d
    while cur.weekday() >= 5:
        cur += timedelta(days=1)
    return cur


def test_leave_apply_approve_sync_and_lock(client, seed_fixtures):
    lr1 = seed_fixtures['lr1']
    b1 = seed_fixtures['b1']
    target = _next_weekday(date.today() + timedelta(days=1))

    # Learner applies with valid PDF attachment (magic bytes %PDF)
    l_csrf = login_client(client, 'lr1@test.local', 'Learner@123')
    res = client.post('/api/learner/leaves', data={
        'duration_type': 'full_day',
        'from_date': target.isoformat(),
        'to_date': target.isoformat(),
        'reason': 'Medical appointment',
        'document': (io.BytesIO(b'%PDF-1.4 sample doctor note'), 'note.pdf'),
    }, content_type='multipart/form-data', headers={'X-CSRF-Token': l_csrf})
    assert res.status_code == 201
    lv_id = res.get_json()['leave']['id']
    assert res.get_json()['leave']['status'] == 'pending'

    # Overlapping pending leave blocked
    dup = client.post('/api/learner/leaves', json={
        'duration_type': 'full_day',
        'from_date': target.isoformat(),
        'to_date': target.isoformat(),
        'reason': 'Duplicate attempt',
    }, headers={'X-CSRF-Token': l_csrf})
    assert dup.status_code == 400

    # Learner cannot self-approve
    assert client.post(f'/api/trainer/leaves/{lv_id}/review', json={'decision': 'approved'}, headers={'X-CSRF-Token': l_csrf}).status_code == 403

    # Trainer approves leave -> attendance auto-marked on_leave
    t_csrf = login_client(client, 'tr1@test.local', 'Trainer@123')
    rev = client.post(f'/api/trainer/leaves/{lv_id}/review', json={
        'decision': 'approved',
        'remarks': 'Get well soon',
    }, headers={'X-CSRF-Token': t_csrf})
    assert rev.status_code == 200
    assert rev.get_json()['leave']['status'] == 'approved'

    att = Attendance.query.filter_by(learner_id=lr1.id, batch_id=b1.id, attendance_date=target).first()
    assert att is not None
    assert att.status == 'on_leave'
    assert att.leave_application_id == lv_id

    # Learner document download allowed for trainer of that batch, blocked for lr2
    assert client.get(f'/api/leaves/{lv_id}/document').status_code == 200
    login_client(client, 'lr2@test.local', 'Learner@123')
    assert client.get(f'/api/leaves/{lv_id}/document').status_code == 403


def test_cancel_pending_leave_and_admin_only_authority(client, seed_fixtures):
    target = _next_weekday(date.today() + timedelta(days=3))
    l_csrf = login_client(client, 'lr1@test.local', 'Learner@123')
    res = client.post('/api/learner/leaves', json={
        'duration_type': 'full_day',
        'from_date': target.isoformat(),
        'to_date': target.isoformat(),
        'reason': 'Personal errand',
    }, headers={'X-CSRF-Token': l_csrf})
    lv_id = res.get_json()['leave']['id']

    # Admin switches leave authority to admin_only
    a_csrf = login_client(client, 'admin@test.local', 'Admin@123')
    assert client.put('/api/admin/settings', json={'leave_approval_authority': 'admin_only'}, headers={'X-CSRF-Token': a_csrf}).status_code == 200

    # Trainer blocked from approving
    t_csrf = login_client(client, 'tr1@test.local', 'Trainer@123')
    assert client.post(f'/api/trainer/leaves/{lv_id}/review', json={'decision': 'approved'}, headers={'X-CSRF-Token': t_csrf}).status_code == 403

    # Learner cancels pending request
    l_csrf2 = login_client(client, 'lr1@test.local', 'Learner@123')
    c_res = client.post(f'/api/learner/leaves/{lv_id}/cancel', headers={'X-CSRF-Token': l_csrf2})
    assert c_res.status_code == 200
    assert c_res.get_json()['leave']['status'] == 'cancelled'
