"""Offline unit tests for security hardening, validators, rate limiting, and exports (no MySQL required)."""
import io
import zipfile
from types import SimpleNamespace
import pytest
from app import create_app
from app.config import _resolve_secret_key
from app.rate_limit import SlidingWindowRateLimiter
from app.services.report_service import export_individual_csv, export_individual_excel
from app.validators import is_valid_db_name, is_valid_email, is_valid_phone, parse_date_strict, parse_int_param


def test_secret_key_fails_fast_in_production(monkeypatch):
    monkeypatch.delenv('SECRET_KEY', raising=False)
    with pytest.raises(RuntimeError):
        _resolve_secret_key('production')
    monkeypatch.setenv('SECRET_KEY', 'dev-only-change-this-secret-key-in-env')
    with pytest.raises(RuntimeError):
        _resolve_secret_key('production')
    # Dev returns non-static CSPRNG fallback
    k1 = _resolve_secret_key('development')
    k2 = _resolve_secret_key('development')
    assert len(k1) >= 32 and k1 != k2


def test_secure_defaults_and_login_html_has_no_passwords():
    app = create_app({'TESTING': True})
    assert app.config['DEMO_RESET_LINKS'] is False
    assert app.config['SHOW_DEMO_CREDENTIALS'] is False
    c = app.test_client()
    html = c.get('/login').data.decode('utf-8')
    assert 'Admin@123' not in html
    assert 'Trainer@123' not in html
    assert 'Learner@123' not in html
    assert 'demo-role-pills' not in html


def test_demo_quick_fill_renders_email_only_when_enabled():
    app = create_app({'TESTING': True, 'SHOW_DEMO_CREDENTIALS': True})
    html = app.test_client().get('/login').data.decode('utf-8')
    assert 'data-email="admin@calibo.ai"' in html
    assert 'Admin@123' not in html
    assert 'data-pwd=' not in html


def test_rate_limiter_enforces_window():
    rl = SlidingWindowRateLimiter()
    for _ in range(3):
        allowed, _ = rl.check_and_record('login:127.0.0.1:a@b.com', 3, 60)
        assert allowed is True
    allowed, retry = rl.check_and_record('login:127.0.0.1:a@b.com', 3, 60)
    assert allowed is False
    assert retry >= 1


def test_validators():
    assert is_valid_email('user@calibo.ai')
    assert not is_valid_email('not-an-email')
    assert not is_valid_email('a@b')
    assert is_valid_phone('+91-98765-43210')
    assert is_valid_phone('')  # optional
    assert not is_valid_phone('abc<script>')
    assert is_valid_db_name('calibo_attendance')
    assert not is_valid_db_name('calibo; DROP TABLE users;--')
    assert parse_date_strict('2026-12-23').isoformat() == '2026-12-23'
    with pytest.raises(ValueError):
        parse_date_strict('not-a-date')
    assert parse_int_param('15', min_val=1, max_val=50) == 15
    with pytest.raises(ValueError):
        parse_int_param('abc', field_name='limit')
    with pytest.raises(ValueError):
        parse_int_param('99', max_val=50)


def test_individual_report_csv_and_excel_include_summary_and_leaves():
    sample_report = {
        'title': 'Individual Learner Report - Ritesh (All Time)',
        'period': 'All Time',
        'learner': {
            'learner_code': 'CA-LRN-001',
            'full_name': 'Ritesh Kumar',
            'email': 'ritesh@example.local',
            'current_batch_name': 'DIET Path-1 Batch-1',
            'course_name': 'Generative AI',
        },
        'summary': {
            'total_working_days': 22.0,
            'countable_working_days': 20.0,
            'present_days': 16.0,
            'late_days': 2.0,
            'absent_days': 2.0,
            'approved_leave_days': 2.0,
            'attendance_percentage': 90.0,
        },
        'attendance_history': [
            {'attendance_date': '2026-12-01', 'batch_name': 'DIET Path-1 Batch-1', 'status': 'present', 'half_day_other_status': None, 'remarks': '=SUM(1,2)', 'marked_by_name': 'Rahul'},
        ],
        'leave_history': [
            {'from_date': '2026-12-05', 'to_date': '2026-12-06', 'duration_type': 'full_day', 'total_days': 2.0, 'status': 'approved', 'reason': 'Medical', 'reviewer_remarks': 'Approved'},
        ],
    }
    csv_buf, csv_name = export_individual_csv(sample_report, 'test.csv')
    csv_text = csv_buf.getvalue().decode('utf-8-sig')
    assert csv_name == 'test.csv'
    assert 'Attendance %' in csv_text and '90.0' in csv_text
    assert 'Leave History' in csv_text and 'Medical' in csv_text
    assert "'=SUM(1,2)" in csv_text

    xlsx_buf, xlsx_name = export_individual_excel(sample_report, 'test.xlsx')
    assert xlsx_name == 'test.xlsx'
    with zipfile.ZipFile(io.BytesIO(xlsx_buf.getvalue())) as zf:
        assert 'xl/workbook.xml' in zf.namelist()
        wb_xml = zf.read('xl/workbook.xml').decode('utf-8')
        assert 'Summary' in wb_xml
        assert 'Attendance History' in wb_xml
        assert 'Leave History' in wb_xml


def test_remember_flag_controls_session_persistence():
    app = create_app({'TESTING': True})
    from app.auth import login_user_session
    u = SimpleNamespace(id=1, role='learner', session_version=2)
    with app.test_request_context('/'):
        from flask import session
        login_user_session(u, remember=False)
        assert session.permanent is False
        assert session['sv'] == 2
        login_user_session(u, remember=True)
        assert session.permanent is True
        assert session['sv'] == 2
