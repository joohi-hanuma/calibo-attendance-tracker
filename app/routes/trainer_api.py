from datetime import date
from flask import Blueprint, jsonify, request
from app.auth import (
    get_current_user,
    get_trainer_batch_ids,
    is_trainer_assigned_to_batch,
    roles_required_api,
)
from app.extensions import db
from app.models import Attendance, Batch, Learner, LearnerBatch, LeaveApplication, Trainer, User
from app.services.attendance_service import (
    get_batch_attendance_sheet,
    mark_or_update_attendance,
    month_bounds,
    summarize_attendance_records,
)
from app.services.leave_service import can_user_review_leave, review_leave_application
from app.services.settings_service import get_int_setting, get_setting
from app.validators import parse_date_strict

trainer_api_bp = Blueprint('trainer_api', __name__, url_prefix='/api/trainer')


def _get_trainer_or_403():
    user = get_current_user()
    trainer = Trainer.query.filter_by(user_id=user.id, status='active').first()
    return user, trainer


@trainer_api_bp.route('/dashboard', methods=['GET'])
@roles_required_api('trainer')
def dashboard():
    user, trainer = _get_trainer_or_403()
    if not trainer:
        return jsonify({'error': 'Trainer profile not found or inactive.'}), 403

    batch_ids = get_trainer_batch_ids(trainer)
    today = date.today()
    batches = Batch.query.filter(Batch.id.in_(batch_ids)).order_by(Batch.batch_name.asc()).all() if batch_ids else []

    total_learners = 0
    batch_cards = []
    for b in batches:
        l_count = (
            LearnerBatch.query.join(Learner, Learner.id == LearnerBatch.learner_id)
            .join(User, User.id == Learner.user_id)
            .filter(
                LearnerBatch.batch_id == b.id,
                LearnerBatch.is_active.is_(True),
                Learner.status == 'active',
                User.is_active.is_(True),
            )
            .count()
        )
        total_learners += l_count
        b_recs = Attendance.query.filter_by(batch_id=b.id).all()
        pct = summarize_attendance_records(b_recs)['attendance_percentage'] if b_recs else 0.0
        card = b.to_dict(include_counts=False)
        card['learner_count'] = l_count
        card['attendance_percentage'] = pct
        batch_cards.append(card)

    today_recs = Attendance.query.filter(
        Attendance.batch_id.in_(batch_ids),
        Attendance.attendance_date == today,
    ).all() if batch_ids else []

    today_agg = summarize_attendance_records(today_recs)

    pending_leaves = LeaveApplication.query.filter(
        LeaveApplication.batch_id.in_(batch_ids),
        LeaveApplication.status == 'pending',
    ).count() if batch_ids else 0

    avg_pct = round(sum(c['attendance_percentage'] for c in batch_cards) / len(batch_cards), 1) if batch_cards else 0.0

    return jsonify({
        'stats': {
            'assigned_batches': len(batches),
            'total_learners': total_learners,
            'average_attendance_percentage': avg_pct,
            'pending_leaves': pending_leaves,
            'present_today': today_agg['attended_days'],
            'late_today': today_agg['late_days'],
            'absent_today': today_agg['absent_days'],
            'on_leave_today': today_agg['approved_leave_days'],
            'today_percentage': today_agg['attendance_percentage'],
        },
        'batches': batch_cards,
        'can_approve_leaves': get_setting('leave_approval_authority', 'both') == 'both',
        'correction_window_days': get_int_setting('attendance_correction_days', 7),
        'today': today.isoformat(),
    })


@trainer_api_bp.route('/batches', methods=['GET'])
@roles_required_api('trainer')
def assigned_batches():
    _, trainer = _get_trainer_or_403()
    if not trainer:
        return jsonify({'error': 'Trainer profile not found.'}), 403
    batch_ids = get_trainer_batch_ids(trainer)
    batches = Batch.query.filter(Batch.id.in_(batch_ids)).order_by(Batch.batch_name.asc()).all() if batch_ids else []
    return jsonify({'batches': [b.to_dict(include_counts=True) for b in batches]})


@trainer_api_bp.route('/batches/<int:batch_id>/learners', methods=['GET'])
@roles_required_api('trainer')
def batch_learners(batch_id: int):
    _, trainer = _get_trainer_or_403()
    if not trainer or not is_trainer_assigned_to_batch(trainer.id, batch_id):
        return jsonify({'error': 'Access denied. You are not assigned to this batch.'}), 403
    batch = db.session.get(Batch, batch_id)
    assignments = (
        LearnerBatch.query.join(Learner, Learner.id == LearnerBatch.learner_id)
        .join(User, User.id == Learner.user_id)
        .filter(
            LearnerBatch.batch_id == batch_id,
            LearnerBatch.is_active.is_(True),
            Learner.status == 'active',
            User.is_active.is_(True),
        )
        .all()
    )
    learners = [lb.learner.to_dict() for lb in assignments if lb.learner]
    return jsonify({'batch': batch.to_dict(include_counts=True), 'learners': learners})


@trainer_api_bp.route('/attendance/sheet', methods=['GET'])
@roles_required_api('trainer')
def attendance_sheet():
    _, trainer = _get_trainer_or_403()
    batch_id = request.args.get('batch_id', type=int)
    if not batch_id:
        return jsonify({'error': 'batch_id is required.'}), 400
    if not trainer or not is_trainer_assigned_to_batch(trainer.id, batch_id):
        return jsonify({'error': 'Access denied. You can only manage attendance for your assigned batches.'}), 403

    try:
        target_date = parse_date_strict(request.args.get('date'), 'date') or date.today()
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    sheet = get_batch_attendance_sheet(batch_id, target_date)
    return jsonify(sheet)


@trainer_api_bp.route('/attendance/mark', methods=['POST'])
@roles_required_api('trainer')
def mark_attendance():
    user, trainer = _get_trainer_or_403()
    data = request.get_json(silent=True) or {}
    batch_id = data.get('batch_id')
    if not batch_id:
        return jsonify({'error': 'batch_id is required.'}), 400
    if not trainer or not is_trainer_assigned_to_batch(trainer.id, int(batch_id)):
        return jsonify({'error': 'Access denied. You are not assigned to this batch.'}), 403

    try:
        target_date = parse_date_strict(data.get('date'), 'date')
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    if not target_date:
        return jsonify({'error': 'Attendance date is required.'}), 400

    entries = data.get('entries') or []
    if not isinstance(entries, list) or not entries:
        return jsonify({'error': 'Attendance entries are required.'}), 400

    results = {'created': 0, 'updated': 0, 'unchanged': 0, 'errors': []}
    for entry in entries:
        try:
            _, action = mark_or_update_attendance(
                learner_id=int(entry['learner_id']),
                batch_id=int(batch_id),
                attendance_date=target_date,
                status=entry['status'],
                actor=user,
                remarks=entry.get('remarks', ''),
                correction_reason=data.get('reason') or f'Marked/updated by trainer {user.full_name}',
                allow_override_leave=False,
                half_day_other_status=entry.get('half_day_other_status'),
                source='attendance_mark',
            )
            results[action] += 1
        except (ValueError, PermissionError, KeyError, TypeError) as e:
            results['errors'].append({'learner_id': entry.get('learner_id') if isinstance(entry, dict) else None, 'error': str(e)})

    db.session.commit()
    status_code = 200 if not results['errors'] or (results['created'] + results['updated'] + results['unchanged']) > 0 else 400
    return jsonify({'message': 'Attendance processed.', 'results': results}), status_code


@trainer_api_bp.route('/attendance/history', methods=['GET'])
@roles_required_api('trainer')
def attendance_history():
    _, trainer = _get_trainer_or_403()
    if not trainer:
        return jsonify({'error': 'Trainer profile not found.'}), 403
    batch_ids = get_trainer_batch_ids(trainer)
    if not batch_ids:
        return jsonify({'records': [], 'total': 0})

    batch_id = request.args.get('batch_id', type=int)
    if batch_id and batch_id not in batch_ids:
        return jsonify({'error': 'Access denied. Batch is not assigned to you.'}), 403

    q = Attendance.query.filter(Attendance.batch_id.in_([batch_id] if batch_id else batch_ids))
    date_str = request.args.get('date')
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    if date_str:
        try:
            q = q.filter_by(attendance_date=parse_date_strict(date_str, 'date'))
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
    elif year and month:
        if month < 1 or month > 12:
            return jsonify({'error': 'month must be between 1 and 12.'}), 400
        s, e = month_bounds(year, month)
        q = q.filter(Attendance.attendance_date >= s, Attendance.attendance_date <= e)

    records = q.order_by(Attendance.attendance_date.desc(), Attendance.id.desc()).limit(250).all()
    return jsonify({'records': [r.to_dict() for r in records], 'total': len(records)})


@trainer_api_bp.route('/leaves', methods=['GET'])
@roles_required_api('trainer')
def list_trainer_leaves():
    _, trainer = _get_trainer_or_403()
    if not trainer:
        return jsonify({'error': 'Trainer profile not found.'}), 403
    batch_ids = get_trainer_batch_ids(trainer)
    if not batch_ids:
        return jsonify({'leaves': [], 'can_approve_leaves': get_setting('leave_approval_authority', 'both') == 'both'})

    status = (request.args.get('status') or '').strip()
    batch_id = request.args.get('batch_id', type=int)
    if batch_id and batch_id not in batch_ids:
        return jsonify({'error': 'Access denied. Batch is not assigned to you.'}), 403

    q = LeaveApplication.query.filter(LeaveApplication.batch_id.in_([batch_id] if batch_id else batch_ids))
    if status in ('pending', 'approved', 'rejected', 'cancelled'):
        q = q.filter_by(status=status)

    items = q.order_by(LeaveApplication.submitted_at.desc()).all()
    return jsonify({
        'leaves': [lv.to_dict() for lv in items],
        'can_approve_leaves': get_setting('leave_approval_authority', 'both') == 'both',
    })


@trainer_api_bp.route('/leaves/<int:leave_id>/review', methods=['POST'])
@roles_required_api('trainer')
def trainer_review_leave(leave_id: int):
    user, _ = _get_trainer_or_403()
    leave = db.session.get(LeaveApplication, leave_id)
    if not leave:
        return jsonify({'error': 'Leave application not found.'}), 404
    if not can_user_review_leave(user, leave):
        return jsonify({'error': 'You are not authorized to approve/reject this leave request.'}), 403

    data = request.get_json(silent=True) or {}
    try:
        updated = review_leave_application(
            leave=leave,
            reviewer=user,
            decision=(data.get('decision') or '').strip().lower(),
            remarks=data.get('remarks', ''),
        )
    except (ValueError, PermissionError) as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    return jsonify({'message': f'Leave request {updated.status}.', 'leave': updated.to_dict()})
