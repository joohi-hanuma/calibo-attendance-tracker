import os
import uuid
from datetime import date, timedelta
from decimal import Decimal
from flask import current_app
from werkzeug.utils import secure_filename
from app.auth import is_trainer_assigned_to_batch
from app.extensions import db, utcnow
from app.models import Learner, LeaveApplication, LeaveApproval, Trainer, User
from app.services.attendance_service import (
    count_working_days,
    get_holiday_map,
    is_working_day,
    mark_or_update_attendance,
)
from app.services.notification_service import notify_admins, notify_batch_trainers, notify_user
from app.services.settings_service import (
    get_bool_setting,
    get_int_setting,
    get_setting,
    get_weekly_off_days,
)

# Simple magic-byte validation for uploaded supporting documents
MAGIC_SIGNATURES = {
    'pdf': (b'%PDF',),
    'png': (b'\x89PNG\r\n\x1a\n',),
    'jpg': (b'\xff\xd8\xff',),
    'jpeg': (b'\xff\xd8\xff',),
}

MIME_BY_EXT = {
    'pdf': 'application/pdf',
    'png': 'image/png',
    'jpg': 'image/jpeg',
    'jpeg': 'image/jpeg',
}


def validate_and_save_document(file_storage) -> tuple[str | None, str | None, str | None]:
    if not file_storage or not file_storage.filename:
        return None, None, None

    original = secure_filename(file_storage.filename)
    if not original or '.' not in original:
        raise ValueError('Uploaded file must have a valid extension (PDF, JPG, JPEG, or PNG).')

    ext = original.rsplit('.', 1)[1].lower()
    allowed = current_app.config.get('ALLOWED_UPLOAD_EXTENSIONS', {'pdf', 'jpg', 'jpeg', 'png'})
    if ext not in allowed:
        raise ValueError('Only PDF, JPG, JPEG, and PNG supporting documents are allowed.')

    # Read header bytes for magic signature verification
    stream = file_storage.stream
    pos = stream.tell()
    head = stream.read(16)
    stream.seek(pos)

    valid_sigs = MAGIC_SIGNATURES.get(ext, ())
    if valid_sigs and not any(head.startswith(sig) for sig in valid_sigs):
        raise ValueError('File contents do not match the declared file extension.')

    stored_name = f'{uuid.uuid4().hex}.{ext}'
    upload_dir = current_app.config['UPLOAD_FOLDER']
    os.makedirs(upload_dir, exist_ok=True)
    dest_path = os.path.join(upload_dir, stored_name)
    file_storage.save(dest_path)
    return original[:255], stored_name, MIME_BY_EXT.get(ext, 'application/octet-stream')


def calculate_leave_days(from_date: date, to_date: date, duration_type: str) -> Decimal:
    if duration_type == 'half_day':
        return Decimal('0.50')
    holiday_dates = set(get_holiday_map(from_date, to_date).keys())
    wd = count_working_days(from_date, to_date, holiday_dates)
    if wd <= 0:
        raise ValueError('Selected leave range contains only holidays or non-working days.')
    return Decimal(f'{wd:.2f}')


def has_overlapping_leave(learner_id: int, from_date: date, to_date: date, statuses: tuple[str, ...] = ('approved',)) -> LeaveApplication | None:
    return LeaveApplication.query.filter(
        LeaveApplication.learner_id == learner_id,
        LeaveApplication.status.in_(statuses),
        LeaveApplication.from_date <= to_date,
        LeaveApplication.to_date >= from_date,
    ).first()


def can_user_review_leave(user: User, leave: LeaveApplication) -> bool:
    if user.role == 'admin':
        return True
    if user.role == 'trainer':
        authority = get_setting('leave_approval_authority', 'both')
        if authority != 'both':
            return False
        trainer = Trainer.query.filter_by(user_id=user.id, status='active').first()
        if not trainer:
            return False
        return is_trainer_assigned_to_batch(trainer.id, leave.batch_id)
    return False


def submit_leave_application(
    *,
    learner: Learner,
    duration_type: str,
    half_day_session: str | None,
    from_date: date,
    to_date: date,
    reason: str,
    file_storage=None,
) -> LeaveApplication:
    if learner.status != 'active' or not learner.user or not learner.user.is_active:
        raise ValueError('Inactive learners cannot apply for leave.')

    active_lb = learner.get_active_assignment()
    if not active_lb:
        raise ValueError('You must be assigned to an active batch before applying for leave.')

    if duration_type not in ('full_day', 'half_day'):
        raise ValueError('Leave duration must be full_day or half_day.')

    if duration_type == 'half_day':
        if from_date != to_date:
            raise ValueError('Half-day leave must be for a single date (From Date must equal To Date).')
        if half_day_session not in ('morning', 'afternoon'):
            half_day_session = 'morning'
    else:
        half_day_session = None

    if to_date < from_date:
        raise ValueError('To Date cannot be earlier than From Date.')

    reason_clean = (reason or '').strip()
    if len(reason_clean) < 5:
        raise ValueError('Please provide a clear reason for leave (at least 5 characters).')

    # Past-date leave policy (Admin-configurable per BRD Section 5.4)
    today = date.today()
    if from_date < today:
        allow_past = get_bool_setting('allow_past_date_leave')
        if not allow_past:
            raise ValueError('Past-date leave applications are currently disabled by Admin policy.')
        max_past = get_int_setting('max_past_leave_days', 14)
        if (today - from_date).days > max_past:
            raise ValueError(f'Leave applications cannot be submitted more than {max_past} days in the past.')

    # Prevent overlapping approved or pending leave applications
    overlap_approved = has_overlapping_leave(learner.id, from_date, to_date, ('approved',))
    if overlap_approved:
        raise ValueError(
            f'Overlapping approved leave already exists ({overlap_approved.from_date.isoformat()} to {overlap_approved.to_date.isoformat()}).'
        )

    overlap_pending = has_overlapping_leave(learner.id, from_date, to_date, ('pending',))
    if overlap_pending:
        raise ValueError(
            f'You already have a pending leave request covering {overlap_pending.from_date.isoformat()} to {overlap_pending.to_date.isoformat()}.'
        )

    total_days = calculate_leave_days(from_date, to_date, duration_type)
    orig_name, stored_name, mime_type = validate_and_save_document(file_storage)

    try:
        leave = LeaveApplication(
            learner_id=learner.id,
            batch_id=active_lb.batch_id,
            duration_type=duration_type,
            half_day_session=half_day_session,
            from_date=from_date,
            to_date=to_date,
            total_days=total_days,
            reason=reason_clean,
            document_original_name=orig_name,
            document_stored_name=stored_name,
            document_mime_type=mime_type,
            status='pending',
        )
        db.session.add(leave)
        db.session.flush()

        date_label = from_date.isoformat() if from_date == to_date else f'{from_date.isoformat()} to {to_date.isoformat()}'
        notif_msg = f'{learner.user.full_name} ({active_lb.batch.batch_name}) requested {duration_type.replace("_", " ")} leave for {date_label}.'
        notify_admins('New Leave Request', notif_msg, category='leave_pending', link='/admin#leaves')
        if get_setting('leave_approval_authority', 'both') == 'both':
            notify_batch_trainers(active_lb.batch_id, 'New Leave Request', notif_msg, category='leave_pending', link='/trainer#leaves')

        db.session.commit()
    except Exception:
        db.session.rollback()
        if stored_name:
            orphan = os.path.join(current_app.config['UPLOAD_FOLDER'], os.path.basename(stored_name))
            if os.path.isfile(orphan):
                try:
                    os.remove(orphan)
                except OSError:
                    pass
        raise
    return leave


def review_leave_application(
    *,
    leave: LeaveApplication,
    reviewer: User,
    decision: str,
    remarks: str = '',
) -> LeaveApplication:
    if decision not in ('approved', 'rejected'):
        raise ValueError('Decision must be "approved" or "rejected".')

    if leave.learner and leave.learner.user_id == reviewer.id:
        raise PermissionError('Learners cannot approve or reject their own leave requests.')

    if not can_user_review_leave(reviewer, leave):
        raise PermissionError('You do not have permission to review this leave application.')

    if leave.status != 'pending':
        raise ValueError(f'Only pending leave applications can be reviewed (current status: {leave.status}).')

    # Re-check overlap on approval to prevent race conditions
    if decision == 'approved':
        overlap = LeaveApplication.query.filter(
            LeaveApplication.learner_id == leave.learner_id,
            LeaveApplication.id != leave.id,
            LeaveApplication.status == 'approved',
            LeaveApplication.from_date <= leave.to_date,
            LeaveApplication.to_date >= leave.from_date,
        ).first()
        if overlap:
            raise ValueError(
                f'Cannot approve: overlaps with existing approved leave ({overlap.from_date.isoformat()} to {overlap.to_date.isoformat()}).'
            )

    remarks_clean = (remarks or '').strip()
    leave.status = decision
    leave.reviewed_by = reviewer.id
    leave.reviewed_at = utcnow()
    leave.reviewer_remarks = remarks_clean

    db.session.add(LeaveApproval(
        leave_application_id=leave.id,
        reviewer_id=reviewer.id,
        action=decision,
        remarks=remarks_clean,
    ))

    # Integrate approved leave directly into attendance records
    if decision == 'approved':
        holiday_dates = set(get_holiday_map(leave.from_date, leave.to_date).keys())
        weekly_off = get_weekly_off_days()
        cur = leave.from_date
        while cur <= leave.to_date:
            if is_working_day(cur, holiday_dates, weekly_off):
                mark_or_update_attendance(
                    learner_id=leave.learner_id,
                    batch_id=leave.batch_id,
                    attendance_date=cur,
                    status='on_leave',
                    actor=reviewer,
                    remarks=f'Approved leave (#{leave.id}): {leave.duration_type.replace("_", " ")}',
                    correction_reason=f'Approved leave application #{leave.id} by {reviewer.full_name}',
                    allow_override_leave=True,
                    leave_application_id=leave.id,
                    is_half_day_leave=(leave.duration_type == 'half_day'),
                    half_day_other_status='present' if leave.duration_type == 'half_day' else None,
                    source='leave_approval',
                )
            cur += timedelta(days=1)

    # Notify learner
    date_label = leave.from_date.isoformat() if leave.from_date == leave.to_date else f'{leave.from_date.isoformat()} to {leave.to_date.isoformat()}'
    status_word = 'Approved' if decision == 'approved' else 'Rejected'
    msg = f'Your leave request for {date_label} has been {status_word.lower()} by {reviewer.full_name}.'
    if remarks_clean:
        msg += f' Remarks: {remarks_clean}'
    notify_user(
        leave.learner.user_id,
        f'Leave {status_word}',
        msg,
        category=f'leave_{decision}',
        link='/learner#leaves',
    )

    db.session.commit()
    return leave


def cancel_leave_application(leave: LeaveApplication, actor: User) -> LeaveApplication:
    if not leave.learner or leave.learner.user_id != actor.id:
        raise PermissionError('You can only cancel your own leave applications.')
    if leave.status != 'pending':
        raise ValueError('Only pending leave requests can be cancelled.')

    leave.status = 'cancelled'
    leave.updated_at = utcnow()
    db.session.add(LeaveApproval(
        leave_application_id=leave.id,
        reviewer_id=actor.id,
        action='cancelled',
        remarks='Cancelled by learner',
    ))
    db.session.commit()
    return leave
