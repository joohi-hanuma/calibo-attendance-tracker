import os
import sys
import tempfile
from datetime import date, timedelta
from urllib.parse import quote_plus
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.auth import hash_password
from app.extensions import db
from app.models import Batch, Holiday, Learner, LearnerBatch, SystemSetting, Trainer, TrainerBatch, User
from app.services.settings_service import DEFAULT_SETTINGS


def _test_mysql_uri():
    explicit = os.getenv('TEST_DATABASE_URL', '').strip()
    if explicit:
        return explicit
    host = os.getenv('DB_HOST', '127.0.0.1')
    port = os.getenv('DB_PORT', '3306')
    user = quote_plus(os.getenv('DB_USER', 'root'))
    password = quote_plus(os.getenv('DB_PASSWORD', ''))
    db_name = os.getenv('TEST_DB_NAME', 'calibo_attendance_test')
    return f'mysql+pymysql://{user}:{password}@{host}:{port}/{db_name}?charset=utf8mb4'


@pytest.fixture()
def app():
    upload_dir = tempfile.mkdtemp(prefix='calibo_test_uploads_')
    app = create_app({
        'TESTING': True,
        'SECRET_KEY': 'test-secret-key',
        'SQLALCHEMY_DATABASE_URI': _test_mysql_uri(),
        'UPLOAD_FOLDER': upload_dir,
        'DEMO_RESET_LINKS': True,
    })
    with app.app_context():
        db.drop_all()
        db.create_all()
        for k, (v, d) in DEFAULT_SETTINGS.items():
            db.session.add(SystemSetting(setting_key=k, setting_value=v, description=d))
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def seed_fixtures(app):
    """Creates minimal deterministic fixtures for testing all 3 roles."""
    today = date.today()
    start = today - timedelta(days=30)

    admin_u = User(username='admin_t', email='admin@test.local', password_hash=hash_password('Admin@123'), role='admin', full_name='Test Admin', is_active=True)
    tr1_u = User(username='tr1', email='tr1@test.local', password_hash=hash_password('Trainer@123'), role='trainer', full_name='Trainer One', is_active=True)
    tr2_u = User(username='tr2', email='tr2@test.local', password_hash=hash_password('Trainer@123'), role='trainer', full_name='Trainer Two', is_active=True)
    lr1_u = User(username='lr1', email='lr1@test.local', password_hash=hash_password('Learner@123'), role='learner', full_name='Learner One', is_active=True)
    lr2_u = User(username='lr2', email='lr2@test.local', password_hash=hash_password('Learner@123'), role='learner', full_name='Learner Two', is_active=True)
    lr_inactive_u = User(username='lr_off', email='lroff@test.local', password_hash=hash_password('Learner@123'), role='learner', full_name='Inactive Learner', is_active=False)
    db.session.add_all([admin_u, tr1_u, tr2_u, lr1_u, lr2_u, lr_inactive_u])
    db.session.flush()

    tr1 = Trainer(user_id=tr1_u.id, trainer_code='T-001', joining_date=start, status='active')
    tr2 = Trainer(user_id=tr2_u.id, trainer_code='T-002', joining_date=start, status='active')
    lr1 = Learner(user_id=lr1_u.id, learner_code='L-001', joining_date=start, status='active')
    lr2 = Learner(user_id=lr2_u.id, learner_code='L-002', joining_date=start, status='active')
    lr_off = Learner(user_id=lr_inactive_u.id, learner_code='L-003', joining_date=start, status='inactive')
    b1 = Batch(batch_code='B-001', batch_name='Batch Alpha', course_name='GenAI', start_date=start, status='active')
    b2 = Batch(batch_code='B-002', batch_name='Batch Beta', course_name='Data Science', start_date=start, status='active')
    db.session.add_all([tr1, tr2, lr1, lr2, lr_off, b1, b2])
    db.session.flush()

    db.session.add_all([
        TrainerBatch(trainer_id=tr1.id, batch_id=b1.id, assigned_date=start, is_active=True),
        TrainerBatch(trainer_id=tr2.id, batch_id=b2.id, assigned_date=start, is_active=True),
        LearnerBatch(learner_id=lr1.id, batch_id=b1.id, start_date=start, is_active=True, transfer_reason='Initial'),
        LearnerBatch(learner_id=lr2.id, batch_id=b2.id, start_date=start, is_active=True, transfer_reason='Initial'),
        LearnerBatch(learner_id=lr_off.id, batch_id=b1.id, start_date=start, is_active=True, transfer_reason='Initial'),
        Holiday(holiday_date=date(today.year, 1, 26), name='Republic Day', holiday_type='national', created_by=admin_u.id),
    ])
    db.session.commit()
    return {
        'admin': admin_u, 'tr1': tr1, 'tr2': tr2,
        'lr1': lr1, 'lr2': lr2, 'lr_off': lr_off,
        'b1': b1, 'b2': b2, 'start': start, 'today': today,
    }


def login_client(client, email, password):
    resp = client.post('/api/auth/login', json={'identifier': email, 'password': password})
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()['csrf_token']
