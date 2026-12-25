from datetime import date
from app.models import LearnerBatch
from tests.conftest import login_client


def test_batch_crud_and_status(client, seed_fixtures):
    csrf = login_client(client, 'admin@test.local', 'Admin@123')
    h = {'X-CSRF-Token': csrf}

    res = client.post('/api/admin/batches', json={
        'batch_name': 'AI Academy Batch-9',
        'course_name': 'Agentic AI',
        'start_date': date.today().isoformat(),
    }, headers=h)
    assert res.status_code == 201
    bid = res.get_json()['batch']['id']

    # Duplicate batch name rejected
    dup = client.post('/api/admin/batches', json={
        'batch_name': 'AI Academy Batch-9',
        'course_name': 'Agentic AI',
        'start_date': date.today().isoformat(),
    }, headers=h)
    assert dup.status_code == 409

    # Deactivate batch
    tog = client.patch(f'/api/admin/batches/{bid}/status', json={'status': 'inactive'}, headers=h)
    assert tog.status_code == 200
    assert tog.get_json()['batch']['status'] == 'inactive'


def test_learner_transfer_preserves_history(client, seed_fixtures):
    csrf = login_client(client, 'admin@test.local', 'Admin@123')
    h = {'X-CSRF-Token': csrf}
    lr1 = seed_fixtures['lr1']
    b2 = seed_fixtures['b2']

    res = client.post('/api/admin/assignments/learners', json={
        'learner_id': lr1.id,
        'batch_id': b2.id,
        'effective_date': date.today().isoformat(),
        'reason': 'Track upgrade',
    }, headers=h)
    assert res.status_code == 201

    rows = LearnerBatch.query.filter_by(learner_id=lr1.id).all()
    assert len(rows) == 2
    assert sum(1 for r in rows if r.is_active) == 1
    assert sum(1 for r in rows if not r.is_active and r.end_date is not None) == 1
