import os
from flask import Blueprint, current_app, jsonify, request, send_from_directory
from app.auth import get_current_user, is_trainer_assigned_to_batch, login_required_api
from app.extensions import db
from app.models import Holiday, LeaveApplication, Notification, Trainer
from app.services.settings_service import get_all_settings
from app.validators import is_valid_phone, parse_int_param

common_api_bp = Blueprint('common_api', __name__, url_prefix='/api')


@common_api_bp.route('/profile', methods=['GET'])
@login_required_api
def get_profile():
    user = get_current_user()
    data = user.to_dict()
    if user.role == 'trainer' and user.trainer_profile:
        data['profile'] = user.trainer_profile.to_dict(include_batches=True)
    elif user.role == 'learner' and user.learner_profile:
        data['profile'] = user.learner_profile.to_dict(include_history=True)
    return jsonify({'profile': data})


@common_api_bp.route('/profile', methods=['PUT'])
@login_required_api
def update_profile():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    full_name = (data.get('full_name') or '').strip()
    phone = (data.get('phone') or '').strip()[:20]

    if not full_name:
        return jsonify({'error': 'Full name cannot be empty.'}), 400
    if not is_valid_phone(phone):
        return jsonify({'error': 'Please enter a valid mobile number.'}), 400

    user.full_name = full_name[:150]
    user.phone = phone or None
    if user.role == 'trainer' and user.trainer_profile and 'specialization' in data:
        user.trainer_profile.specialization = (data.get('specialization') or '').strip()[:150] or None

    db.session.commit()
    return jsonify({'message': 'Profile updated successfully.', 'user': user.to_dict()})


@common_api_bp.route('/notifications', methods=['GET'])
@login_required_api
def list_notifications():
    user = get_current_user()
    try:
        limit = parse_int_param(request.args.get('limit'), default=20, field_name='limit', min_val=1, max_val=50)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    items = (
        Notification.query.filter_by(user_id=user.id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
        .all()
    )
    unread_count = Notification.query.filter_by(user_id=user.id, is_read=False).count()
    return jsonify({
        'notifications': [n.to_dict() for n in items],
        'unread_count': unread_count,
    })


@common_api_bp.route('/notifications/<int:notif_id>/read', methods=['POST'])
@login_required_api
def mark_notification_read(notif_id: int):
    user = get_current_user()
    notif = Notification.query.filter_by(id=notif_id, user_id=user.id).first()
    if not notif:
        return jsonify({'error': 'Notification not found.'}), 404
    notif.is_read = True
    db.session.commit()
    return jsonify({'message': 'Marked as read.'})


@common_api_bp.route('/notifications/read-all', methods=['POST'])
@login_required_api
def mark_all_read():
    user = get_current_user()
    Notification.query.filter_by(user_id=user.id, is_read=False).update({'is_read': True})
    db.session.commit()
    return jsonify({'message': 'All notifications marked as read.'})


@common_api_bp.route('/holidays', methods=['GET'])
@login_required_api
def list_public_holidays():
    year = request.args.get('year', type=int)
    q = Holiday.query
    if year:
        q = q.filter(db.extract('year', Holiday.holiday_date) == year)
    items = q.order_by(Holiday.holiday_date.asc()).all()
    return jsonify({'holidays': [h.to_dict() for h in items]})


@common_api_bp.route('/settings/public', methods=['GET'])
@login_required_api
def public_settings():
    settings = get_all_settings()
    return jsonify({
        'leave_approval_authority': settings['leave_approval_authority']['setting_value'],
        'attendance_correction_days': int(settings['attendance_correction_days']['setting_value']),
        'late_counts_as_present': settings['late_counts_as_present']['setting_value'] == 'true',
        'allow_past_date_leave': settings['allow_past_date_leave']['setting_value'] == 'true',
        'max_past_leave_days': int(settings['max_past_leave_days']['setting_value']),
        'weekly_off_days': settings['weekly_off_days']['setting_value'],
        'academy_name': settings['academy_name']['setting_value'],
    })


@common_api_bp.route('/leaves/<int:leave_id>/document', methods=['GET'])
@login_required_api
def download_leave_document(leave_id: int):
    user = get_current_user()
    leave = db.session.get(LeaveApplication, leave_id)
    if not leave or not leave.document_stored_name:
        return jsonify({'error': 'Supporting document not found.'}), 404

    allowed = False
    if user.role == 'admin':
        allowed = True
    elif user.role == 'learner' and leave.learner and leave.learner.user_id == user.id:
        allowed = True
    elif user.role == 'trainer':
        trainer = Trainer.query.filter_by(user_id=user.id).first()
        if trainer and is_trainer_assigned_to_batch(trainer.id, leave.batch_id):
            allowed = True

    if not allowed:
        return jsonify({'error': 'Access denied to this document.'}), 403

    upload_dir = current_app.config['UPLOAD_FOLDER']
    safe_name = os.path.basename(leave.document_stored_name)
    full_path = os.path.join(upload_dir, safe_name)
    if not os.path.isfile(full_path):
        return jsonify({'error': 'Stored file is no longer available.'}), 404

    response = send_from_directory(
        upload_dir,
        safe_name,
        mimetype=leave.document_mime_type or 'application/octet-stream',
        as_attachment=False,
        download_name=leave.document_original_name or safe_name,
    )
    response.headers['Content-Security-Policy'] = 'sandbox; default-src \'none\''
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response
