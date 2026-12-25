import calendar
from datetime import date
from flask import Blueprint, jsonify, request
from app.auth import get_current_user, roles_required_api
from app.extensions import db
from app.models import Attendance, Holiday, Learner, LeaveApplication
from app.services.attendance_service import (
    compute_learner_summary,
    get_holiday_map,
    month_bounds,
)
from app.services.leave_service import cancel_leave_application, submit_leave_application
from app.services.settings_service import get_weekly_off_days
from app.validators import parse_date_strict

learner_api_bp = Blueprint('learner_api', __name__, url_prefix='/api/learner')


def _get_learner():
    user = get_current_user()
    learner = Learner.query.filter_by(user_id=user.id).first()
    return user, learner


@learner_api_bp.route('/dashboard', methods=['GET'])
@roles_required_api('learner')
def dashboard():
    _, learner = _get_learner()
    if not learner:
        return jsonify({'error': 'Learner profile not found.'}), 404

    today = date.today()
    summary = compute_learner_summary(learner.id)
    recent_records = (
        Attendance.query.filter_by(learner_id=learner.id)
        .order_by(Attendance.attendance_date.desc())
        .limit(8)
        .all()
    )
    pending_leaves = LeaveApplication.query.filter_by(learner_id=learner.id, status='pending').count()
    return jsonify({
        'learner': learner.to_dict(include_history=True),
        'summary': summary,
        'pending_leaves': pending_leaves,
        'recent_attendance': [r.to_dict() for r in recent_records],
        'current_year': today.year,
        'current_month': today.month,
    })


@learner_api_bp.route('/attendance', methods=['GET'])
@roles_required_api('learner')
def my_attendance():
    _, learner = _get_learner()
    if not learner:
        return jsonify({'error': 'Learner profile not found.'}), 404

    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    start_date = None
    end_date = None
    if year and month and 1 <= month <= 12:
        start_date, end_date = month_bounds(year, month)

    summary = compute_learner_summary(learner.id, start_date=start_date, end_date=end_date)
    q = Attendance.query.filter_by(learner_id=learner.id)
    if start_date and end_date:
        q = q.filter(Attendance.attendance_date >= start_date, Attendance.attendance_date <= end_date)
    records = q.order_by(Attendance.attendance_date.desc()).all()

    return jsonify({
        'summary': summary,
        'records': [r.to_dict() for r in records],
    })


@learner_api_bp.route('/calendar', methods=['GET'])
@roles_required_api('learner')
def attendance_calendar():
    _, learner = _get_learner()
    if not learner:
        return jsonify({'error': 'Learner profile not found.'}), 404

    today = date.today()
    year = request.args.get('year', default=today.year, type=int)
    month = request.args.get('month', default=today.month, type=int)
    if month < 1 or month > 12:
        return jsonify({'error': 'Month must be between 1 and 12.'}), 400

    start_date, end_date = month_bounds(year, month)
    holiday_map = get_holiday_map(start_date, end_date)
    weekly_off = get_weekly_off_days()

    att_records = Attendance.query.filter(
        Attendance.learner_id == learner.id,
        Attendance.attendance_date >= start_date,
        Attendance.attendance_date <= end_date,
    ).all()
    att_map = {r.attendance_date: r for r in att_records}

    pending_leaves = LeaveApplication.query.filter(
        LeaveApplication.learner_id == learner.id,
        LeaveApplication.status == 'pending',
        LeaveApplication.from_date <= end_date,
        LeaveApplication.to_date >= start_date,
    ).all()

    days = []
    num_days = calendar.monthrange(year, month)[1]
    for day_num in range(1, num_days + 1):
        d = date(year, month, day_num)
        att = att_map.get(d)
        hol = holiday_map.get(d)
        has_pending = any(lv.from_date <= d <= lv.to_date for lv in pending_leaves)
        if att:
            status = att.status
            label = status.replace('_', ' ').title()
        elif hol:
            status = 'holiday'
            label = hol.name
        elif d.weekday() in weekly_off:
            status = 'weekend'
            label = 'Non-working day'
        else:
            status = 'unmarked'
            label = ''

        days.append({
            'date': d.isoformat(),
            'day': day_num,
            'weekday': d.weekday(),  # 0=Mon .. 6=Sun
            'status': status,
            'label': label,
            'remarks': att.remarks if att else '',
            'has_pending_leave': has_pending,
            'is_today': d == today,
        })

    summary = compute_learner_summary(learner.id, start_date=start_date, end_date=end_date)
    return jsonify({
        'year': year,
        'month': month,
        'month_name': start_date.strftime('%B %Y'),
        'first_weekday_sun0': (start_date.weekday() + 1) % 7,
        'days': days,
        'summary': summary,
    })


@learner_api_bp.route('/leaves', methods=['GET'])
@roles_required_api('learner')
def list_my_leaves():
    _, learner = _get_learner()
    if not learner:
        return jsonify({'error': 'Learner profile not found.'}), 404
    status = (request.args.get('status') or '').strip()
    q = LeaveApplication.query.filter_by(learner_id=learner.id)
    if status in ('pending', 'approved', 'rejected', 'cancelled'):
        q = q.filter_by(status=status)
    items = q.order_by(LeaveApplication.submitted_at.desc()).all()
    return jsonify({'leaves': [lv.to_dict() for lv in items]})


@learner_api_bp.route('/leaves/<int:leave_id>', methods=['GET'])
@roles_required_api('learner')
def get_my_leave(leave_id: int):
    _, learner = _get_learner()
    if not learner:
        return jsonify({'error': 'Learner profile not found.'}), 404
    leave = LeaveApplication.query.filter_by(id=leave_id, learner_id=learner.id).first()
    if not leave:
        return jsonify({'error': 'Leave application not found.'}), 404
    return jsonify({'leave': leave.to_dict()})


@learner_api_bp.route('/leaves', methods=['POST'])
@roles_required_api('learner')
def apply_leave():
    _, learner = _get_learner()
    if not learner:
        return jsonify({'error': 'Learner profile not found.'}), 404

    if request.content_type and 'multipart/form-data' in request.content_type:
        data = request.form
        file_obj = request.files.get('document')
    else:
        data = request.get_json(silent=True) or {}
        file_obj = None

    try:
        from_date = parse_date_strict(data.get('from_date'), 'from_date')
        to_date = parse_date_strict(data.get('to_date'), 'to_date')
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    if not from_date or not to_date:
        return jsonify({'error': 'From Date and To Date are required.'}), 400

    try:
        leave = submit_leave_application(
            learner=learner,
            duration_type=(data.get('duration_type') or 'full_day').strip(),
            half_day_session=(data.get('half_day_session') or None),
            from_date=from_date,
            to_date=to_date,
            reason=data.get('reason', ''),
            file_storage=file_obj,
        )
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400

    return jsonify({'message': 'Leave application submitted and is pending review.', 'leave': leave.to_dict()}), 201


@learner_api_bp.route('/leaves/<int:leave_id>/cancel', methods=['POST'])
@roles_required_api('learner')
def cancel_leave(leave_id: int):
    user, learner = _get_learner()
    leave = db.session.get(LeaveApplication, leave_id)
    if not leave or not learner or leave.learner_id != learner.id:
        return jsonify({'error': 'Leave application not found.'}), 404
    try:
        updated = cancel_leave_application(leave, user)
    except (ValueError, PermissionError) as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    return jsonify({'message': 'Leave request cancelled.', 'leave': updated.to_dict()})
