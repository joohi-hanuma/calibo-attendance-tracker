import calendar
from datetime import date, timedelta
from sqlalchemy import and_, or_
from app.extensions import db, utcnow
from app.models import (
    Attendance,
    AttendanceAuditLog,
    Batch,
    Holiday,
    Learner,
    LearnerBatch,
    LeaveApplication,
    User,
)
from app.services.settings_service import (
    get_bool_setting,
    get_int_setting,
    get_weekly_off_days,
)

VALID_ATTENDANCE_STATUSES = {'present', 'absent', 'late', 'on_leave'}


def parse_iso_date(value: str | date | None) -> date | None:
    if value is None or value == '':
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip())


def month_bounds(year: int, month: int) -> tuple[date, date]:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def get_holiday_map(start_date: date, end_date: date) -> dict[date, Holiday]:
    rows = Holiday.query.filter(
        Holiday.holiday_date >= start_date,
        Holiday.holiday_date <= end_date,
    ).all()
    return {h.holiday_date: h for h in rows}


def is_working_day(target_date: date, holiday_dates: set[date], weekly_off_days: set[int]) -> bool:
    if target_date.weekday() in weekly_off_days:
        return False
    if target_date in holiday_dates:
        return False
    return True


def count_working_days(start_date: date, end_date: date, holiday_dates: set[date] | None = None, weekly_off_days: set[int] | None = None) -> int:
    if end_date < start_date:
        return 0
    if holiday_dates is None:
        holiday_dates = set(get_holiday_map(start_date, end_date).keys())
    if weekly_off_days is None:
        weekly_off_days = get_weekly_off_days()
    count = 0
    cur = start_date
    while cur <= end_date:
        if is_working_day(cur, holiday_dates, weekly_off_days):
            count += 1
        cur += timedelta(days=1)
    return count


def get_learner_assignment_on_date(learner_id: int, batch_id: int, target_date: date) -> LearnerBatch | None:
    return LearnerBatch.query.filter(
        LearnerBatch.learner_id == learner_id,
        LearnerBatch.batch_id == batch_id,
        LearnerBatch.start_date <= target_date,
        or_(LearnerBatch.end_date.is_(None), LearnerBatch.end_date >= target_date),
    ).first()


def get_learners_assigned_to_batch_on_date(batch_id: int, target_date: date) -> list[Learner]:
    """Return active learners assigned to a given batch on target_date."""
    rows = (
        db.session.query(Learner)
        .join(LearnerBatch, LearnerBatch.learner_id == Learner.id)
        .join(User, User.id == Learner.user_id)
        .filter(
            LearnerBatch.batch_id == batch_id,
            LearnerBatch.start_date <= target_date,
            or_(LearnerBatch.end_date.is_(None), LearnerBatch.end_date >= target_date),
            Learner.status == 'active',
            User.is_active.is_(True),
        )
        .order_by(Learner.learner_code.asc())
        .all()
    )
    # Deduplicate in case a learner was transferred out and back
    seen = set()
    unique = []
    for l in rows:
        if l.id not in seen:
            seen.add(l.id)
            unique.append(l)
    return unique


def calculate_attendance_percentage(
    present_days: float,
    late_days: float,
    absent_days: float,
    approved_leave_days: float,
    total_working_days: float | None = None,
    late_counts_as_present: bool | None = None,
) -> dict:
    """
    Implements BRD Section 5.6:
      Countable Working Days = Total Working Days - Approved Leave Days
      Attended Days = Present Days + (Late Days if late_counts_as_present else 0)
      Attendance Percentage = (Attended Days / Countable Working Days) * 100

    Guards against division-by-zero cleanly.
    """
    if late_counts_as_present is None:
        late_counts_as_present = get_bool_setting('late_counts_as_present')

    present = float(present_days or 0)
    late = float(late_days or 0)
    absent = float(absent_days or 0)
    approved_leave = float(approved_leave_days or 0)

    recorded_total = present + late + absent + approved_leave
    if total_working_days is None:
        total_working = recorded_total
    else:
        total_working = float(total_working_days)

    countable = max(0.0, total_working - approved_leave)
    attended = present + (late if late_counts_as_present else 0.0)

    if countable <= 0:
        pct = 0.0
    else:
        pct = round(min(100.0, (attended / countable) * 100.0), 1)

    return {
        'total_working_days': round(total_working, 1),
        'countable_working_days': round(countable, 1),
        'present_days': round(present, 1),
        'late_days': round(late, 1),
        'absent_days': round(absent, 1),
        'approved_leave_days': round(approved_leave, 1),
        'attended_days': round(attended, 1),
        'attendance_percentage': pct,
        'late_counts_as_present': late_counts_as_present,
    }


def summarize_attendance_records(records: list[Attendance], late_counts_as_present: bool | None = None) -> dict:
    """
    Single authoritative aggregation helper for Attendance rows.
    Handles half-day approved leaves accurately using half_day_other_status
    ('present' or 'absent'; defaults to 'present' if unset) and respects the
    Admin-configured late_counts_as_present policy everywhere.
    """
    present = 0.0
    late = 0.0
    absent = 0.0
    approved_leave = 0.0

    for rec in records:
        if rec.status == 'present':
            present += 1.0
        elif rec.status == 'late':
            late += 1.0
        elif rec.status == 'absent':
            absent += 1.0
        elif rec.status == 'on_leave':
            if rec.is_half_day_leave:
                approved_leave += 0.5
                if rec.half_day_other_status == 'absent':
                    absent += 0.5
                else:
                    present += 0.5
            else:
                approved_leave += 1.0

    return calculate_attendance_percentage(
        present_days=present,
        late_days=late,
        absent_days=absent,
        approved_leave_days=approved_leave,
        late_counts_as_present=late_counts_as_present,
    )


def compute_learner_summary(
    learner_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
    batch_id: int | None = None,
    use_calendar_working_days: bool = False,
) -> dict:
    """Compute authoritative attendance metrics for a learner over a date range."""
    query = Attendance.query.filter_by(learner_id=learner_id)
    if batch_id is not None:
        query = query.filter_by(batch_id=batch_id)
    if start_date is not None:
        query = query.filter(Attendance.attendance_date >= start_date)
    if end_date is not None:
        query = query.filter(Attendance.attendance_date <= end_date)
    records = query.all()

    base = summarize_attendance_records(records)
    present = base['present_days']
    late = base['late_days']
    absent = base['absent_days']
    approved_leave = base['approved_leave_days']
    recorded_sum = present + late + absent + approved_leave

    # Pending leaves count overlapping the period (never treated as approved)
    pending_q = LeaveApplication.query.filter_by(learner_id=learner_id, status='pending')
    if batch_id is not None:
        pending_q = pending_q.filter_by(batch_id=batch_id)
    if start_date is not None:
        pending_q = pending_q.filter(LeaveApplication.to_date >= start_date)
    if end_date is not None:
        pending_q = pending_q.filter(LeaveApplication.from_date <= end_date)
    pending_count = pending_q.count()

    # Determine total working days
    if use_calendar_working_days and start_date and end_date:
        cap_end = min(end_date, date.today())
        holiday_dates = set(get_holiday_map(start_date, cap_end).keys()) if cap_end >= start_date else set()
        total_working = float(count_working_days(start_date, cap_end, holiday_dates)) if cap_end >= start_date else 0.0
        total_working = max(total_working, recorded_sum)
    else:
        total_working = recorded_sum

    metrics = calculate_attendance_percentage(
        present_days=present,
        late_days=late,
        absent_days=absent,
        approved_leave_days=approved_leave,
        total_working_days=total_working,
    )
    metrics['pending_leave_count'] = pending_count
    metrics['recorded_days'] = len(records)
    metrics['unmarked_days'] = round(max(0.0, total_working - recorded_sum), 1)
    return metrics


def mark_or_update_attendance(
    *,
    learner_id: int,
    batch_id: int,
    attendance_date: date,
    status: str,
    actor: User,
    remarks: str = '',
    correction_reason: str = '',
    allow_override_leave: bool = False,
    leave_application_id: int | None = None,
    is_half_day_leave: bool = False,
    half_day_other_status: str | None = None,
    source: str = 'attendance_mark',
) -> tuple[Attendance, str]:
    """
    Create or update a single attendance record while enforcing every BRD rule:
    - Unique per (learner_id, batch_id, attendance_date)
    - Active learner assigned to active batch on that date
    - Trainers cannot forge 'on_leave' without an approved leave application
    - Future dates rejected except via approved leave auto-sync
    - Trainer edit window enforced unless actor is Admin
    - Approved leave cannot be overwritten without authorized Admin correction
    - Every update is recorded in attendance_audit_logs
    """
    if status not in VALID_ATTENDANCE_STATUSES:
        raise ValueError(f"Invalid attendance status '{status}'. Allowed: present, absent, late, on_leave.")

    learner = db.session.get(Learner, learner_id)
    if not learner or learner.status != 'active' or not learner.user or not learner.user.is_active:
        raise ValueError('Attendance cannot be marked for an inactive or non-existent learner.')

    batch = db.session.get(Batch, batch_id)
    if not batch:
        raise ValueError('Batch not found.')
    if batch.status != 'active' and source != 'manual_correction':
        raise ValueError(f'Attendance cannot be marked for an {batch.status} batch ({batch.batch_name}).')

    assignment = get_learner_assignment_on_date(learner_id, batch_id, attendance_date)
    if not assignment:
        raise ValueError(
            f'Learner {learner.learner_code} is not assigned to batch {batch.batch_name} on {attendance_date.isoformat()}.'
        )

    # Check approved leave covering this date
    approved_leave = LeaveApplication.query.filter(
        LeaveApplication.learner_id == learner_id,
        LeaveApplication.batch_id == batch_id,
        LeaveApplication.status == 'approved',
        LeaveApplication.from_date <= attendance_date,
        LeaveApplication.to_date >= attendance_date,
    ).first()

    # Prevent Trainers from manually marking 'on_leave' without an approved leave
    if status == 'on_leave' and source != 'leave_approval' and actor.role == 'trainer' and approved_leave is None:
        raise PermissionError(
            'Trainers cannot mark a learner as On Leave without an approved leave application.'
        )

    if source != 'leave_approval' and attendance_date > date.today():
        raise ValueError('Attendance cannot be marked for future dates.')

    if actor.role == 'trainer' and source != 'leave_approval':
        window = get_int_setting('attendance_correction_days', 7)
        oldest_allowed = date.today() - timedelta(days=window)
        if attendance_date < oldest_allowed:
            raise PermissionError(
                f'Trainers can only mark or edit attendance within the last {window} days. Contact Admin for older corrections.'
            )

    if half_day_other_status is not None and half_day_other_status not in ('present', 'absent'):
        raise ValueError("half_day_other_status must be 'present' or 'absent'.")

    remarks_clean = (remarks or '').strip()[:255]
    reason_clean = (correction_reason or '').strip()[:255]

    existing = Attendance.query.filter_by(
        learner_id=learner_id,
        batch_id=batch_id,
        attendance_date=attendance_date,
    ).first()

    if existing:
        # Prevent overwriting approved leave without authorized correction
        is_protected_leave = (
            existing.status == 'on_leave'
            and existing.leave_application_id is not None
        ) or (approved_leave is not None and source != 'leave_approval')

        if is_protected_leave and status != 'on_leave' and not allow_override_leave:
            raise PermissionError(
                f'{learner.user.full_name} has approved leave on {attendance_date.isoformat()}. '
                'An authorized Admin correction is required to overwrite it.'
            )

        effective_half_other = (
            half_day_other_status
            if (half_day_other_status is not None and (existing.is_half_day_leave or is_half_day_leave))
            else existing.half_day_other_status
        )
        same_leave_ref = existing.leave_application_id == (
            leave_application_id if source == 'leave_approval' else existing.leave_application_id
        )
        if (
            existing.status == status
            and (existing.remarks or '') == remarks_clean
            and same_leave_ref
            and existing.half_day_other_status == effective_half_other
        ):
            return existing, 'unchanged'

        prev_status = existing.status
        prev_remarks = existing.remarks
        existing.status = status
        existing.remarks = remarks_clean
        existing.updated_by = actor.id
        existing.updated_at = utcnow()
        if source == 'leave_approval':
            existing.leave_application_id = leave_application_id
            existing.is_half_day_leave = is_half_day_leave
            existing.half_day_other_status = (half_day_other_status or 'present') if is_half_day_leave else None
        elif status == 'on_leave' and existing.is_half_day_leave and half_day_other_status in ('present', 'absent'):
            existing.half_day_other_status = half_day_other_status
        elif status != 'on_leave':
            existing.leave_application_id = None
            existing.is_half_day_leave = False
            existing.half_day_other_status = None

        audit_reason = reason_clean or (
            'Auto-updated by approved leave application'
            if source == 'leave_approval'
            else f'Updated by {actor.role}'
        )
        db.session.add(AttendanceAuditLog(
            attendance_id=existing.id,
            changed_by=actor.id,
            previous_status=prev_status,
            new_status=status,
            previous_remarks=prev_remarks,
            new_remarks=remarks_clean,
            reason=audit_reason,
            source=source,
        ))
        return existing, 'updated'

    # New record — if there's an approved leave and this isn't an override, force on_leave
    if approved_leave and status != 'on_leave' and not allow_override_leave:
        status = 'on_leave'
        leave_application_id = approved_leave.id
        is_half_day_leave = approved_leave.duration_type == 'half_day'
        half_day_other_status = (half_day_other_status or 'present') if is_half_day_leave else None

    rec = Attendance(
        learner_id=learner_id,
        batch_id=batch_id,
        attendance_date=attendance_date,
        status=status,
        leave_application_id=leave_application_id if status == 'on_leave' else None,
        is_half_day_leave=is_half_day_leave if status == 'on_leave' else False,
        half_day_other_status=(half_day_other_status or 'present') if (status == 'on_leave' and is_half_day_leave) else None,
        remarks=remarks_clean,
        marked_by=actor.id,
    )
    db.session.add(rec)
    db.session.flush()

    if source in ('manual_correction', 'leave_approval'):
        db.session.add(AttendanceAuditLog(
            attendance_id=rec.id,
            changed_by=actor.id,
            previous_status=None,
            new_status=status,
            previous_remarks=None,
            new_remarks=remarks_clean,
            reason=reason_clean or ('Auto-created by approved leave' if source == 'leave_approval' else 'Initial entry via correction'),
            source=source,
        ))
    return rec, 'created'


def get_batch_attendance_sheet(batch_id: int, target_date: date) -> dict:
    batch = db.session.get(Batch, batch_id)
    if not batch:
        raise ValueError('Batch not found.')

    holiday = Holiday.query.filter_by(holiday_date=target_date).first()
    weekly_off = get_weekly_off_days()
    is_weekend = target_date.weekday() in weekly_off

    learners = get_learners_assigned_to_batch_on_date(batch_id, target_date)
    existing_map = {
        a.learner_id: a
        for a in Attendance.query.filter_by(batch_id=batch_id, attendance_date=target_date).all()
    }
    approved_leaves = {
        lv.learner_id: lv
        for lv in LeaveApplication.query.filter(
            LeaveApplication.batch_id == batch_id,
            LeaveApplication.status == 'approved',
            LeaveApplication.from_date <= target_date,
            LeaveApplication.to_date >= target_date,
        ).all()
    }
    pending_leaves = {
        lv.learner_id: lv
        for lv in LeaveApplication.query.filter(
            LeaveApplication.batch_id == batch_id,
            LeaveApplication.status == 'pending',
            LeaveApplication.from_date <= target_date,
            LeaveApplication.to_date >= target_date,
        ).all()
    }

    rows = []
    for learner in learners:
        att = existing_map.get(learner.id)
        app_lv = approved_leaves.get(learner.id)
        pen_lv = pending_leaves.get(learner.id)
        rows.append({
            'learner_id': learner.id,
            'learner_code': learner.learner_code,
            'full_name': learner.user.full_name if learner.user else '',
            'email': learner.user.email if learner.user else '',
            'attendance_id': att.id if att else None,
            'status': att.status if att else ('on_leave' if app_lv else ''),
            'remarks': att.remarks if att else '',
            'is_marked': att is not None,
            'locked_by_leave': bool(app_lv or (att and att.status == 'on_leave' and att.leave_application_id)),
            'approved_leave_id': app_lv.id if app_lv else (att.leave_application_id if att else None),
            'approved_leave_duration': app_lv.duration_type if app_lv else ('half_day' if (att and att.is_half_day_leave) else None),
            'half_day_other_status': att.half_day_other_status if att else ('present' if (app_lv and app_lv.duration_type == 'half_day') else None),
            'has_pending_leave': bool(pen_lv),
            'pending_leave_id': pen_lv.id if pen_lv else None,
        })

    return {
        'batch': batch.to_dict(include_counts=False),
        'date': target_date.isoformat(),
        'is_holiday': holiday is not None,
        'holiday_name': holiday.name if holiday else None,
        'is_weekend': is_weekend,
        'correction_window_days': get_int_setting('attendance_correction_days', 7),
        'learners': rows,
    }
