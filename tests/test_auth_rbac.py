from tests.conftest import login_client


def test_unauthenticated_blocked(client, seed_fixtures):
    assert client.get('/api/admin/dashboard').status_code == 401
    assert client.get('/api/trainer/dashboard').status_code == 401
    assert client.get('/api/learner/dashboard').status_code == 401


def test_invalid_and_inactive_login(client, seed_fixtures):
    assert client.post('/api/auth/login', json={'identifier': 'admin@test.local', 'password': 'wrong'}).status_code == 401
    assert client.post('/api/auth/login', json={'identifier': 'lroff@test.local', 'password': 'Learner@123'}).status_code == 403


def test_role_boundaries_and_csrf(client, seed_fixtures):
    csrf = login_client(client, 'lr1@test.local', 'Learner@123')
    assert client.get('/api/admin/batches').status_code == 403
    assert client.get('/api/trainer/batches').status_code == 403
    assert client.get('/api/learner/dashboard').status_code == 200
    # Missing CSRF on mutating route rejected
    assert client.post('/api/auth/logout').status_code == 403
    assert client.post('/api/auth/logout', headers={'X-CSRF-Token': csrf}).status_code == 200


def test_trainer_cannot_access_other_trainer_batch(client, seed_fixtures):
    login_client(client, 'tr1@test.local', 'Trainer@123')
    b1_id = seed_fixtures['b1'].id
    b2_id = seed_fixtures['b2'].id
    assert client.get(f'/api/trainer/batches/{b1_id}/learners').status_code == 200
    assert client.get(f'/api/trainer/batches/{b2_id}/learners').status_code == 403
    assert client.get(f'/api/reports/daily?batch_id={b2_id}').status_code == 403


def test_forgot_and_reset_password_flow(client, seed_fixtures):
    resp = client.post('/api/auth/forgot-password', json={'email': 'lr1@test.local'})
    assert resp.status_code == 200
    reset_url = resp.get_json()['demo_reset_url']
    token = reset_url.split('token=')[1]
    r2 = client.post('/api/auth/reset-password', json={
        'token': token,
        'new_password': 'NewPassword@123',
        'confirm_password': 'NewPassword@123',
    })
    assert r2.status_code == 200
    # Old password fails, new password works
    assert client.post('/api/auth/login', json={'identifier': 'lr1@test.local', 'password': 'Learner@123'}).status_code == 401
    login_client(client, 'lr1@test.local', 'NewPassword@123')
