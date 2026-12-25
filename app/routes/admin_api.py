from datetime import date, timedelta
from flask import Blueprint, jsonify, request
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from app.auth import get_current_user, hash_password, roles_required_api
from app.extensions import db
from app.models import (
    Attendance,
    AttendanceAuditLog,
    Batch,
    Holiday,
    Learner,
    LearnerBatch,
    LeaveApplication,
    Trainer,
    TrainerBatch,
    User,
)
from app.services.attendance_service import (
    get_batch_attendance_sheet,
    mark_or_update_attendance,
    month_bounds,
    summarize_attendance_records,
)
from app.services.leave_service import review_leave_application
from app.services.notification_service import notify_user
from app.services.settings_service import get_all_settings, update_settings
from app.validators import is_valid_email, is_valid_phone, parse_date_strict, parse_int_param

admin_api_bp = Blueprint('admin_api', __name__, url_prefix='/api/admin')


def _next_code(model, column, prefix: str) -> str:
    last = model.query.order_by(model.id.desc()).first()
    num = (last.id + 1) if last else 1
    while model.query.filter(column == f'{prefix}-{num:03d}').first():
        num += 1
    return f'{prefix}-{num:03d}'


def _unique_username(base: str) -> str:
    candidate = (base or 'user').strip()[:60]
    if not User.query.filter_by(username=candidate).first():
        return candidate
    suffix = 1
    while User.query.filter_by(username=f'{candidate}_{suffix}').first():
        suffix += 1
    return f'{candidate}_{suffix}'[:64]


# ---------------- DASHBOARD ----------------
@admin_api_bp.route('/dashboard', methods=['GET'])
@roles_required_api('admin')
def dashboard():
    today = date.today()
    total_learners = Learner.query.join(User, User.id == Learner.user_id).filter(
        Learner.status == 'active', User.is_active.is_(True)
    ).count()
    total_trainers = Trainer.query.join(User, User.id == Trainer.user_id).filter(
        Trainer.status == 'active', User.is_active.is_(True)
    ).count()
    active_batches = Batch.query.filter_by(status='active').count()

    today_records = Attendance.query.filter_by(attendance_date=today).all()
    today_agg = summarize_attendance_records(today_records)
    pending_leaves = LeaveApplication.query.filter_by(status='pending').count()

    all_att = Attendance.query.all()
    overall_calc = summarize_attendance_records(all_att)

    months_range = request.args.get('months', default=6, type=int)
    months_range = 12 if months_range == 12 else 6
    trend = []
    cur_y, cur_m = today.year, today.month
    pairs = []
    for _ in range(months_range):
        pairs.append((cur_y, cur_m))
        cur_m -= 1
        if cur_m == 0:
            cur_m = 12
            cur_y -= 1
    pairs.reverse()

    for y, m in pairs:
        s_date, e_date = month_bounds(y, m)
        m_recs = Attendance.query.filter(
            Attendance.attendance_date >= s_date,
            Attendance.attendance_date <= e_date,
        ).all()
        pct = summarize_attendance_records(m_recs)['attendance_percentage'] if m_recs else 0.0
        trend.append({
            'label': s_date.strftime('%b'),
            'year': y,
            'month': m,
            'percentage': pct,
            'total_records': len(m_recs),
        })

    pending_list = (
        LeaveApplication.query.filter_by(status='pending')
        .order_by(LeaveApplication.submitted_at.desc())
        .limit(5)
        .all()
    )

    total_batches_count = Batch.query.count()
    batches_overview = []
    for b in Batch.query.order_by(Batch.status.asc(), Batch.batch_name.asc()).limit(8).all():
        b_recs = Attendance.query.filter_by(batch_id=b.id).all()
        pct = summarize_attendance_records(b_recs)['attendance_percentage'] if b_recs else 0.0
        b_dict = b.to_dict(include_counts=True)
        b_dict['attendance_percentage'] = pct
        batches_overview.append(b_dict)

    return jsonify({
        'stats': {
            'total_learners': total_learners,
            'total_trainers': total_trainers,
            'active_batches': active_batches,
            'total_batches': total_batches_count,
            'present_today': today_agg['attended_days'],
            'absent_today': today_agg['absent_days'],
            'on_leave_today': today_agg['approved_leave_days'],
            'pending_leaves': pending_leaves,
            'overall_attendance_percentage': overall_calc['attendance_percentage'],
        },
        'trend': trend,
        'pending_leaves': [lv.to_dict() for lv in pending_list],
        'batches_overview': batches_overview,
        'today': today.isoformat(),
    })


# ---------------- BATCHES ----------------
@admin_api_bp.route('/batches', methods=['GET'])
@roles_required_api('admin')
def list_batches():
    search = (request.args.get('search') or '').strip()
    status = (request.args.get('status') or '').strip()
    q = Batch.query
    if search:
        like = f'%{search}%'
        q = q.filter(or_(Batch.batch_name.ilike(like), Batch.course_name.ilike(like), Batch.batch_code.ilike(like)))
    if status in ('active', 'completed', 'inactive'):
        q = q.filter_by(status=status)
    batches = q.order_by(Batch.created_at.desc()).all()
    return jsonify({'batches': [b.to_dict(include_counts=True) for b in batches]})


@admin_api_bp.route('/batches', methods=['POST'])
@roles_required_api('admin')
def create_batch():
    data = request.get_json(silent=True) or {}
    batch_name = (data.get('batch_name') or '').strip()
    course_name = (data.get('course_name') or '').strip()
    description = (data.get('description') or '').strip()[:255]
    status = (data.get('status') or 'active').strip()

    if not batch_name or not course_name:
        return jsonify({'error': 'Batch name and course name are required.'}), 400
    if status not in ('active', 'completed', 'inactive'):
        return jsonify({'error': 'Invalid batch status.'}), 400
    if Batch.query.filter_by(batch_name=batch_name).first():
        return jsonify({'error': 'A batch with this name already exists.'}), 409

    try:
        start_date = parse_date_strict(data.get('start_date'), 'start_date')
        end_date = parse_date_strict(data.get('end_date'), 'end_date')
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    if not start_date:
        return jsonify({'error': 'Batch start date is required.'}), 400
    if end_date and end_date < start_date:
        return jsonify({'error': 'End date cannot be earlier than start date.'}), 400

    batch = Batch(
        batch_code=(data.get('batch_code') or '').strip() or _next_code(Batch, Batch.batch_code, 'CA-BTH'),
        batch_name=batch_name,
        course_name=course_name,
        description=description or None,
        start_date=start_date,
        end_date=end_date,
        status=status,
    )
    db.session.add(batch)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': 'A batch with this code or name already exists.'}), 409
    return jsonify({'message': 'Batch created successfully.', 'batch': batch.to_dict(include_counts=True)}), 201


@admin_api_bp.route('/batches/<int:batch_id>', methods=['PUT'])
@roles_required_api('admin')
def update_batch(batch_id: int):
    batch = db.session.get(Batch, batch_id)
    if not batch:
        return jsonify({'error': 'Batch not found.'}), 404
    data = request.get_json(silent=True) or {}

    if 'batch_name' in data:
        name = (data['batch_name'] or '').strip()
        if not name:
            return jsonify({'error': 'Batch name cannot be empty.'}), 400
        dup = Batch.query.filter(Batch.batch_name == name, Batch.id != batch.id).first()
        if dup:
            return jsonify({'error': 'Another batch already uses that name.'}), 409
        batch.batch_name = name
    if 'course_name' in data:
        cn = (data['course_name'] or '').strip()
        if not cn:
            return jsonify({'error': 'Course name cannot be empty.'}), 400
        batch.course_name = cn
    if 'description' in data:
        batch.description = (data['description'] or '').strip()[:255] or None
    try:
        if 'start_date' in data:
            batch.start_date = parse_date_strict(data['start_date'], 'start_date') or batch.start_date
        if 'end_date' in data:
            batch.end_date = parse_date_strict(data['end_date'], 'end_date')
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    if batch.end_date and batch.end_date < batch.start_date:
        return jsonify({'error': 'End date cannot be earlier than start date.'}), 400
    if 'status' in data and data['status'] in ('active', 'completed', 'inactive'):
        batch.status = data['status']

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': 'Duplicate batch name or code.'}), 409
    return jsonify({'message': 'Batch updated successfully.', 'batch': batch.to_dict(include_counts=True)})


@admin_api_bp.route('/batches/<int:batch_id>/status', methods=['PATCH'])
@roles_required_api('admin')
def toggle_batch_status(batch_id: int):
    batch = db.session.get(Batch, batch_id)
    if not batch:
        return jsonify({'error': 'Batch not found.'}), 404
    data = request.get_json(silent=True) or {}
    new_status = data.get('status')
    if new_status not in ('active', 'completed', 'inactive'):
        return jsonify({'error': 'Status must be active, completed, or inactive.'}), 400
    batch.status = new_status
    db.session.commit()
    return jsonify({'message': f'Batch marked as {new_status}.', 'batch': batch.to_dict(include_counts=True)})


@admin_api_bp.route('/batches/<int:batch_id>/learners', methods=['GET'])
@roles_required_api('admin')
def batch_learners(batch_id: int):
    batch = db.session.get(Batch, batch_id)
    if not batch:
        return jsonify({'error': 'Batch not found.'}), 404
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


# ---------------- TRAINERS ----------------
@admin_api_bp.route('/trainers', methods=['GET'])
@roles_required_api('admin')
def list_trainers():
    search = (request.args.get('search') or '').strip()
    q = Trainer.query.join(User, User.id == Trainer.user_id)
    if search:
        like = f'%{search}%'
        q = q.filter(or_(User.full_name.ilike(like), User.email.ilike(like), Trainer.trainer_code.ilike(like)))
    trainers = q.order_by(Trainer.created_at.desc()).all()
    return jsonify({'trainers': [t.to_dict(include_batches=True) for t in trainers]})


@admin_api_bp.route('/trainers', methods=['POST'])
@roles_required_api('admin')
def create_trainer():
    data = request.get_json(silent=True) or {}
    full_name = (data.get('full_name') or '').strip()
    email = (data.get('email') or '').strip().lower()
    raw_username = (data.get('username') or (email.split('@')[0] if email else '')).strip()
    password = data.get('password') or ''
    phone = (data.get('phone') or '').strip()[:20]
    specialization = (data.get('specialization') or '').strip()[:150]

    if not full_name or not email or len(password) < 8:
        return jsonify({'error': 'Full name, email, and a password (min 8 chars) are required.'}), 400
    if not is_valid_email(email):
        return jsonify({'error': 'Please enter a valid email address.'}), 400
    if not is_valid_phone(phone):
        return jsonify({'error': 'Please enter a valid mobile number.'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'An account with this email already exists.'}), 409
    username = _unique_username(raw_username)

    try:
        joining_date = parse_date_strict(data.get('joining_date'), 'joining_date') or date.today()
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
        role='trainer',
        full_name=full_name,
        phone=phone or None,
        is_active=True,
    )
    db.session.add(user)
    db.session.flush()

    trainer = Trainer(
        user_id=user.id,
        trainer_code=_next_code(Trainer, Trainer.trainer_code, 'CA-TRN'),
        specialization=specialization or None,
        joining_date=joining_date,
        status='active',
    )
    db.session.add(trainer)
    db.session.commit()
    return jsonify({'message': 'Trainer added successfully.', 'trainer': trainer.to_dict(include_batches=True)}), 201


@admin_api_bp.route('/trainers/<int:trainer_id>', methods=['PUT'])
@roles_required_api('admin')
def update_trainer(trainer_id: int):
    trainer = db.session.get(Trainer, trainer_id)
    if not trainer:
        return jsonify({'error': 'Trainer not found.'}), 404
    data = request.get_json(silent=True) or {}

    if 'full_name' in data and (data['full_name'] or '').strip():
        trainer.user.full_name = data['full_name'].strip()[:150]
    if 'email' in data:
        new_email = (data['email'] or '').strip().lower()
        if not is_valid_email(new_email):
            return jsonify({'error': 'Please enter a valid email address.'}), 400
        dup = User.query.filter(User.email == new_email, User.id != trainer.user_id).first()
        if dup:
            return jsonify({'error': 'Email is already registered.'}), 409
        trainer.user.email = new_email
    if 'phone' in data:
        ph = (data['phone'] or '').strip()[:20]
        if not is_valid_phone(ph):
            return jsonify({'error': 'Please enter a valid mobile number.'}), 400
        trainer.user.phone = ph or None
    if 'specialization' in data:
        trainer.specialization = (data['specialization'] or '').strip()[:150] or None
    if 'joining_date' in data:
        try:
            trainer.joining_date = parse_date_strict(data['joining_date'], 'joining_date') or trainer.joining_date
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
    if data.get('password'):
        if len(data['password']) < 8:
            return jsonify({'error': 'Password must be at least 8 characters.'}), 400
        trainer.user.password_hash = hash_password(data['password'])
        trainer.user.session_version = (trainer.user.session_version or 1) + 1
    if 'status' in data and data['status'] in ('active', 'inactive'):
        trainer.status = data['status']
        trainer.user.is_active = (data['status'] == 'active')

    db.session.commit()
    return jsonify({'message': 'Trainer updated successfully.', 'trainer': trainer.to_dict(include_batches=True)})


# ---------------- LEARNERS ----------------
@admin_api_bp.route('/learners', methods=['GET'])
@roles_required_api('admin')
def list_learners():
    search = (request.args.get('search') or '').strip()
    batch_id = request.args.get('batch_id', type=int)
    status = (request.args.get('status') or '').strip()
    page = max(1, request.args.get('page', default=1, type=int))
    per_page = min(100, max(5, request.args.get('per_page', default=25, type=int)))

    q = Learner.query.join(User, User.id == Learner.user_id)
    if search:
        like = f'%{search}%'
        q = q.filter(or_(User.full_name.ilike(like), User.email.ilike(like), Learner.learner_code.ilike(like)))
    if status in ('active', 'inactive'):
        q = q.filter(Learner.status == status)
    if batch_id:
        q = q.join(LearnerBatch, LearnerBatch.learner_id == Learner.id).filter(
            LearnerBatch.batch_id == batch_id, LearnerBatch.is_active.is_(True)
        )

    pagination = q.order_by(Learner.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        'learners': [l.to_dict(include_history=False) for l in pagination.items],
        'total': pagination.total,
        'page': page,
        'pages': pagination.pages,
        'per_page': per_page,
    })


@admin_api_bp.route('/learners/options', methods=['GET'])
@roles_required_api('admin')
def list_learner_options():
    """Unpaginated lightweight lookup list for dropdowns (avoids 100-row truncation)."""
    rows = (
        Learner.query.join(User, User.id == Learner.user_id)
        .order_by(User.full_name.asc())
        .all()
    )
    return jsonify({
        'learners': [
            {
                'id': l.id,
                'learner_code': l.learner_code,
                'full_name': l.user.full_name if l.user else '',
                'status': l.status,
            }
            for l in rows
        ]
    })


@admin_api_bp.route('/learners/<int:learner_id>', methods=['GET'])
@roles_required_api('admin')
def get_learner(learner_id: int):
    learner = db.session.get(Learner, learner_id)
    if not learner:
        return jsonify({'error': 'Learner not found.'}), 404
    return jsonify({'learner': learner.to_dict(include_history=True)})


@admin_api_bp.route('/learners', methods=['POST'])
@roles_required_api('admin')
def create_learner():
    data = request.get_json(silent=True) or {}
    full_name = (data.get('full_name') or '').strip()
    email = (data.get('email') or '').strip().lower()
    raw_username = (data.get('username') or (email.split('@')[0] if email else '')).strip()
    password = data.get('password') or ''
    phone = (data.get('phone') or '').strip()[:20]
    batch_id = data.get('batch_id')

    if not full_name or not email or len(password) < 8:
        return jsonify({'error': 'Full name, email, and a password (min 8 chars) are required.'}), 400
    if not is_valid_email(email):
        return jsonify({'error': 'Please enter a valid email address.'}), 400
    if not is_valid_phone(phone):
        return jsonify({'error': 'Please enter a valid mobile number.'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'An account with this email already exists.'}), 409
    username = _unique_username(raw_username)

    try:
        joining_date = parse_date_strict(data.get('joining_date'), 'joining_date') or date.today()
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
        role='learner',
        full_name=full_name,
        phone=phone or None,
        is_active=True,
    )
    db.session.add(user)
    db.session.flush()

    learner = Learner(
        user_id=user.id,
        learner_code=_next_code(Learner, Learner.learner_code, 'CA-LRN'),
        joining_date=joining_date,
        status='active',
    )
    db.session.add(learner)
    db.session.flush()

    if batch_id:
        batch = db.session.get(Batch, int(batch_id))
        if not batch:
            db.session.rollback()
            return jsonify({'error': 'Selected batch not found.'}), 404
        db.session.add(LearnerBatch(
            learner_id=learner.id,
            batch_id=batch.id,
            start_date=joining_date,
            is_active=True,
            transfer_reason='Initial enrollment',
        ))

    db.session.commit()
    return jsonify({'message': 'Learner registered successfully.', 'learner': learner.to_dict(include_history=True)}), 201


@admin_api_bp.route('/learners/<int:learner_id>', methods=['PUT'])
@roles_required_api('admin')
def update_learner(learner_id: int):
    learner = db.session.get(Learner, learner_id)
    if not learner:
        return jsonify({'error': 'Learner not found.'}), 404
    data = request.get_json(silent=True) or {}

    if 'full_name' in data and (data['full_name'] or '').strip():
        learner.user.full_name = data['full_name'].strip()[:150]
    if 'email' in data:
        new_email = (data['email'] or '').strip().lower()
        if not is_valid_email(new_email):
            return jsonify({'error': 'Please enter a valid email address.'}), 400
        dup = User.query.filter(User.email == new_email, User.id != learner.user_id).first()
        if dup:
            return jsonify({'error': 'Email is already registered.'}), 409
        learner.user.email = new_email
    if 'phone' in data:
        ph = (data['phone'] or '').strip()[:20]
        if not is_valid_phone(ph):
            return jsonify({'error': 'Please enter a valid mobile number.'}), 400
        learner.user.phone = ph or None
    if 'joining_date' in data:
        try:
            learner.joining_date = parse_date_strict(data['joining_date'], 'joining_date') or learner.joining_date
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
    if data.get('password'):
        if len(data['password']) < 8:
            return jsonify({'error': 'Password must be at least 8 characters.'}), 400
        learner.user.password_hash = hash_password(data['password'])
        learner.user.session_version = (learner.user.session_version or 1) + 1
    if 'status' in data and data['status'] in ('active', 'inactive'):
        learner.status = data['status']
        learner.user.is_active = (data['status'] == 'active')

    db.session.commit()
    return jsonify({'message': 'Learner updated successfully.', 'learner': learner.to_dict(include_history=True)})


# ---------------- ASSIGNMENTS & TRANSFERS ----------------
@admin_api_bp.route('/assignments/trainers', methods=['GET'])
@roles_required_api('admin')
def list_trainer_assignments():
    rows = TrainerBatch.query.filter_by(is_active=True).order_by(TrainerBatch.assigned_date.desc()).all()
    return jsonify({'assignments': [r.to_dict() for r in rows]})


@admin_api_bp.route('/assignments/trainers', methods=['POST'])
@roles_required_api('admin')
def assign_trainer_to_batch():
    data = request.get_json(silent=True) or {}
    trainer_id = data.get('trainer_id')
    batch_id = data.get('batch_id')
    if not trainer_id or not batch_id:
        return jsonify({'error': 'trainer_id and batch_id are required.'}), 400

    trainer = db.session.get(Trainer, int(trainer_id))
    batch = db.session.get(Batch, int(batch_id))
    if not trainer or not batch:
        return jsonify({'error': 'Trainer or batch not found.'}), 404

    try:
        assigned_dt = parse_date_strict(data.get('assigned_date'), 'assigned_date') or date.today()
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    existing = TrainerBatch.query.filter_by(trainer_id=trainer.id, batch_id=batch.id).first()
    if existing:
        if existing.is_active:
            return jsonify({'error': 'Trainer is already assigned to this batch.'}), 409
        existing.is_active = True
        existing.assigned_date = assigned_dt
        existing.unassigned_date = None
    else:
        existing = TrainerBatch(
            trainer_id=trainer.id,
            batch_id=batch.id,
            assigned_date=assigned_dt,
            is_active=True,
        )
        db.session.add(existing)

    notify_user(
        trainer.user_id,
        'New Batch Assigned',
        f'You have been assigned to batch {batch.batch_name} ({batch.course_name}).',
        category='assignment',
        link='/trainer#batches',
    )
    db.session.commit()
    return jsonify({'message': 'Trainer assigned to batch.', 'assignment': existing.to_dict()}), 201


@admin_api_bp.route('/assignments/trainers/<int:assignment_id>', methods=['DELETE'])
@roles_required_api('admin')
def unassign_trainer(assignment_id: int):
    row = db.session.get(TrainerBatch, assignment_id)
    if not row:
        return jsonify({'error': 'Assignment not found.'}), 404
    row.is_active = False
    row.unassigned_date = date.today()
    db.session.commit()
    return jsonify({'message': 'Trainer removed from batch.'})


@admin_api_bp.route('/assignments/learners', methods=['GET'])
@roles_required_api('admin')
def list_learner_assignments():
    include_history = request.args.get('include_history', 'false').lower() == 'true'
    q = LearnerBatch.query
    if not include_history:
        q = q.filter_by(is_active=True)
    rows = q.order_by(LearnerBatch.start_date.desc(), LearnerBatch.id.desc()).all()
    return jsonify({'assignments': [r.to_dict() for r in rows]})


@admin_api_bp.route('/assignments/learners', methods=['POST'])
@roles_required_api('admin')
def assign_or_transfer_learner():
    """Assigns learner to a batch or atomically transfers them while preserving full history."""
    data = request.get_json(silent=True) or {}
    learner_id = data.get('learner_id')
    new_batch_id = data.get('batch_id')
    reason = (data.get('reason') or 'Batch assignment / transfer').strip()[:255]
    if not learner_id or not new_batch_id:
        return jsonify({'error': 'learner_id and batch_id are required.'}), 400

    try:
        learner = db.session.get(Learner, int(learner_id))
        new_batch = db.session.get(Batch, int(new_batch_id))
    except (TypeError, ValueError):
        return jsonify({'error': 'learner_id and batch_id must be integers.'}), 400
    if not learner or not new_batch:
        return jsonify({'error': 'Learner or batch not found.'}), 404
    if learner.status != 'active' or not learner.user or not learner.user.is_active:
        return jsonify({'error': 'Cannot assign or transfer an inactive learner.'}), 400
    if new_batch.status != 'active':
        return jsonify({'error': f'Cannot assign learner to an {new_batch.status} batch.'}), 400

    try:
        effective_date = parse_date_strict(data.get('effective_date'), 'effective_date') or date.today()
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    current_active = LearnerBatch.query.filter_by(learner_id=learner.id, is_active=True).all()

    if any(lb.batch_id == new_batch.id for lb in current_active):
        return jsonify({'error': 'Learner is already actively assigned to this batch.'}), 409

    # Guard against pending/approved leaves spanning past the transfer date in the old batch
    if current_active:
        old_batch_ids = [lb.batch_id for lb in current_active]
        conflicting_leave = LeaveApplication.query.filter(
            LeaveApplication.learner_id == learner.id,
            LeaveApplication.batch_id.in_(old_batch_ids),
            LeaveApplication.status.in_(('pending', 'approved')),
            LeaveApplication.to_date >= effective_date,
        ).first()
        if conflicting_leave:
            return jsonify({
                'error': (
                    f'Learner has a {conflicting_leave.status} leave application '
                    f'({conflicting_leave.from_date.isoformat()} to {conflicting_leave.to_date.isoformat()}) '
                    'overlapping the transfer date. Please resolve or choose a later effective date.'
                )
            }), 409

    # Close previous active assignment(s) preserving history
    old_batch_name = None
    for lb in current_active:
        old_batch_name = lb.batch.batch_name if lb.batch else None
        lb.is_active = False
        lb.end_date = effective_date - timedelta(days=1) if effective_date > lb.start_date else effective_date

    new_lb = LearnerBatch(
        learner_id=learner.id,
        batch_id=new_batch.id,
        start_date=effective_date,
        is_active=True,
        transfer_reason=reason,
    )
    db.session.add(new_lb)

    msg = (
        f'You have been transferred from {old_batch_name} to {new_batch.batch_name} effective {effective_date.isoformat()}.'
        if old_batch_name
        else f'You have been enrolled in {new_batch.batch_name} effective {effective_date.isoformat()}.'
    )
    notify_user(learner.user_id, 'Batch Assignment Updated', msg, category='assignment', link='/learner')
    db.session.commit()
    return jsonify({
        'message': 'Learner transferred successfully (history preserved).' if old_batch_name else 'Learner assigned to batch.',
        'assignment': new_lb.to_dict(),
    }), 201


# ---------------- ATTENDANCE & AUDIT LOGS ----------------
@admin_api_bp.route('/attendance/sheet', methods=['GET'])
@roles_required_api('admin')
def admin_attendance_sheet():
    batch_id = request.args.get('batch_id', type=int)
    date_str = request.args.get('date')
    if not batch_id:
        return jsonify({'error': 'batch_id is required.'}), 400
    try:
        target_date = parse_date_strict(date_str, 'date') or date.today()
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    try:
        sheet = get_batch_attendance_sheet(batch_id, target_date)
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    return jsonify(sheet)


@admin_api_bp.route('/attendance', methods=['GET'])
@roles_required_api('admin')
def list_attendance():
    batch_id = request.args.get('batch_id', type=int)
    learner_id = request.args.get('learner_id', type=int)
    date_str = request.args.get('date')
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    status = (request.args.get('status') or '').strip()

    q = Attendance.query
    if batch_id:
        q = q.filter_by(batch_id=batch_id)
    if learner_id:
        q = q.filter_by(learner_id=learner_id)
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
    elif year:
        q = q.filter(db.extract('year', Attendance.attendance_date) == year)
    if status in ('present', 'absent', 'late', 'on_leave'):
        q = q.filter_by(status=status)

    page = max(1, request.args.get('page', default=1, type=int))
    per_page = min(100, max(10, request.args.get('per_page', default=25, type=int)))
    pag = q.order_by(Attendance.attendance_date.desc(), Attendance.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        'records': [r.to_dict() for r in pag.items],
        'total': pag.total,
        'page': page,
        'pages': pag.pages,
    })


@admin_api_bp.route('/attendance/mark', methods=['POST'])
@roles_required_api('admin')
def admin_mark_attendance():
    actor = get_current_user()
    data = request.get_json(silent=True) or {}
    batch_id = data.get('batch_id')
    try:
        target_date = parse_date_strict(data.get('date'), 'date')
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    entries = data.get('entries') or []
    allow_override = bool(data.get('allow_override_leave', False))
    reason = (data.get('reason') or 'Admin attendance update').strip()

    if not batch_id or not target_date or not isinstance(entries, list) or not entries:
        return jsonify({'error': 'batch_id, date, and non-empty entries list are required.'}), 400
    if allow_override and len(reason) < 5:
        return jsonify({'error': 'A reason (min 5 characters) is required when overriding approved leave.'}), 400

    results = {'created': 0, 'updated': 0, 'unchanged': 0, 'errors': []}
    for entry in entries:
        try:
            _, action = mark_or_update_attendance(
                learner_id=int(entry['learner_id']),
                batch_id=int(batch_id),
                attendance_date=target_date,
                status=entry['status'],
                actor=actor,
                remarks=entry.get('remarks', ''),
                correction_reason=reason,
                allow_override_leave=allow_override,
                half_day_other_status=entry.get('half_day_other_status'),
                source='manual_correction' if allow_override else 'attendance_mark',
            )
            results[action] += 1
        except (ValueError, PermissionError, KeyError, TypeError) as e:
            results['errors'].append({'learner_id': entry.get('learner_id') if isinstance(entry, dict) else None, 'error': str(e)})

    if results['errors']:
        db.session.rollback()
        return jsonify({'error': results['errors'][0]['error'], 'results': results}), 400

    db.session.commit()
    return jsonify({'message': 'Attendance saved.', 'results': results})


@admin_api_bp.route('/attendance/<int:attendance_id>', methods=['PUT'])
@roles_required_api('admin')
def admin_correct_attendance(attendance_id: int):
    actor = get_current_user()
    rec = db.session.get(Attendance, attendance_id)
    if not rec:
        return jsonify({'error': 'Attendance record not found.'}), 404
    data = request.get_json(silent=True) or {}
    new_status = data.get('status')
    reason = (data.get('reason') or '').strip()
    if len(reason) < 5:
        return jsonify({'error': 'A clear correction reason (min 5 characters) is mandatory for audit logging.'}), 400

    try:
        updated, action = mark_or_update_attendance(
            learner_id=rec.learner_id,
            batch_id=rec.batch_id,
            attendance_date=rec.attendance_date,
            status=new_status,
            actor=actor,
            remarks=data.get('remarks', rec.remarks or ''),
            correction_reason=reason,
            allow_override_leave=bool(data.get('override_leave', True)),
            half_day_other_status=data.get('half_day_other_status'),
            source='manual_correction',
        )
        db.session.commit()
    except (ValueError, PermissionError) as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400

    return jsonify({'message': f'Attendance {action} and audit logged.', 'record': updated.to_dict()})


@admin_api_bp.route('/attendance/audit-logs', methods=['GET'])
@roles_required_api('admin')
def list_audit_logs():
    try:
        limit = parse_int_param(request.args.get('limit'), default=100, field_name='limit', min_val=10, max_val=250)
        from_date = parse_date_strict(request.args.get('from_date'), 'from_date')
        to_date = parse_date_strict(request.args.get('to_date'), 'to_date')
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    batch_id = request.args.get('batch_id', type=int)
    learner_id = request.args.get('learner_id', type=int)
    changed_by = request.args.get('changed_by', type=int)

    q = AttendanceAuditLog.query.join(Attendance, Attendance.id == AttendanceAuditLog.attendance_id)
    if batch_id:
        q = q.filter(Attendance.batch_id == batch_id)
    if learner_id:
        q = q.filter(Attendance.learner_id == learner_id)
    if changed_by:
        q = q.filter(AttendanceAuditLog.changed_by == changed_by)
    if from_date:
        q = q.filter(Attendance.attendance_date >= from_date)
    if to_date:
        q = q.filter(Attendance.attendance_date <= to_date)

    logs = q.order_by(AttendanceAuditLog.changed_at.desc()).limit(limit).all()
    return jsonify({'logs': [l.to_dict() for l in logs]})


# ---------------- LEAVES ----------------
@admin_api_bp.route('/leaves', methods=['GET'])
@roles_required_api('admin')
def list_leaves():
    status = (request.args.get('status') or '').strip()
    batch_id = request.args.get('batch_id', type=int)
    learner_id = request.args.get('learner_id', type=int)
    date_str = request.args.get('date')

    q = LeaveApplication.query
    if status in ('pending', 'approved', 'rejected', 'cancelled'):
        q = q.filter_by(status=status)
    if batch_id:
        q = q.filter_by(batch_id=batch_id)
    if learner_id:
        q = q.filter_by(learner_id=learner_id)
    if date_str:
        try:
            d = parse_date_strict(date_str, 'date')
        except ValueError as e:
            return jsonify({'error': str(e)}), 400
        q = q.filter(LeaveApplication.from_date <= d, LeaveApplication.to_date >= d)

    items = q.order_by(LeaveApplication.submitted_at.desc()).all()
    return jsonify({'leaves': [lv.to_dict() for lv in items]})


@admin_api_bp.route('/leaves/<int:leave_id>/review', methods=['POST'])
@roles_required_api('admin')
def admin_review_leave(leave_id: int):
    actor = get_current_user()
    leave = db.session.get(LeaveApplication, leave_id)
    if not leave:
        return jsonify({'error': 'Leave application not found.'}), 404
    data = request.get_json(silent=True) or {}
    try:
        updated = review_leave_application(
            leave=leave,
            reviewer=actor,
            decision=(data.get('decision') or '').strip().lower(),
            remarks=data.get('remarks', ''),
        )
    except (ValueError, PermissionError) as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    return jsonify({'message': f'Leave application {updated.status}.', 'leave': updated.to_dict()})


# ---------------- HOLIDAYS ----------------
@admin_api_bp.route('/holidays', methods=['GET'])
@roles_required_api('admin')
def admin_list_holidays():
    items = Holiday.query.order_by(Holiday.holiday_date.asc()).all()
    return jsonify({'holidays': [h.to_dict() for h in items]})


@admin_api_bp.route('/holidays', methods=['POST'])
@roles_required_api('admin')
def create_holiday():
    actor = get_current_user()
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    h_type = (data.get('holiday_type') or 'academy').strip()
    description = (data.get('description') or '').strip()[:255]
    try:
        h_date = parse_date_strict(data.get('holiday_date'), 'holiday_date')
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    if not h_date or not name:
        return jsonify({'error': 'Holiday date and name are required.'}), 400
    if h_type not in ('national', 'academy', 'non_working'):
        return jsonify({'error': 'Invalid holiday type.'}), 400
    if Holiday.query.filter_by(holiday_date=h_date).first():
        return jsonify({'error': 'A holiday is already configured on that date.'}), 409

    h = Holiday(
        holiday_date=h_date,
        name=name,
        holiday_type=h_type,
        description=description or None,
        created_by=actor.id,
    )
    db.session.add(h)
    db.session.commit()
    return jsonify({'message': 'Holiday added.', 'holiday': h.to_dict()}), 201


@admin_api_bp.route('/holidays/<int:holiday_id>', methods=['DELETE'])
@roles_required_api('admin')
def delete_holiday(holiday_id: int):
    h = db.session.get(Holiday, holiday_id)
    if not h:
        return jsonify({'error': 'Holiday not found.'}), 404
    db.session.delete(h)
    db.session.commit()
    return jsonify({'message': 'Holiday removed.'})


# ---------------- SYSTEM SETTINGS ----------------
@admin_api_bp.route('/settings', methods=['GET'])
@roles_required_api('admin')
def admin_get_settings():
    return jsonify({'settings': get_all_settings()})


@admin_api_bp.route('/settings', methods=['PUT'])
@roles_required_api('admin')
def admin_update_settings():
    actor = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        updated = update_settings(data, actor.id)
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    return jsonify({'message': 'Settings updated successfully.', 'settings': updated})
