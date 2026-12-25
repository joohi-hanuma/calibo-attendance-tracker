"""
Seed realistic, safe demo data into the Calibo AI Academy MySQL database.
Idempotent: skips creating records that already exist.

Usage:
    python scripts/seed_data.py
"""
import os
import random
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.auth import hash_password
from app.extensions import db
from app.models import (
    Attendance,
    AttendanceAuditLog,
    Batch,
    Holiday,
    Learner,
    LearnerBatch,
    LeaveApplication,
    LeaveApproval,
    Notification,
    SystemSetting,
    Trainer,
    TrainerBatch,
    User,
)
from app.services.settings_service import DEFAULT_SETTINGS


def _get_or_create_user(username, email, password, role, full_name, phone=None):
    user = User.query.filter_by(email=email).first()
    if user:
        return user
    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
        role=role,
        full_name=full_name,
        phone=phone,
        is_active=True,
    )
    db.session.add(user)
    db.session.flush()
    return user


def _past_weekdays(end_d: date, count: int, holidays: set[date]) -> list[date]:
    out = []
    cur = end_d
    while len(out) < count:
        if cur.weekday() < 5 and cur not in holidays:
            out.append(cur)
        cur -= timedelta(days=1)
    out.reverse()
    return out


def seed():
    app = create_app()
    with app.app_context():
        db.create_all()

        # Default policy settings
        for key, (val, desc) in DEFAULT_SETTINGS.items():
            if not db.session.get(SystemSetting, key):
                db.session.add(SystemSetting(setting_key=key, setting_value=val, description=desc))

        if User.query.filter_by(email='admin@calibo.ai').first() and Attendance.query.count() > 20:
            print('Demo data already seeded. Skipping duplicate seed.')
            return

        today = date.today()
        start_six_months = today - timedelta(days=175)
        random.seed(42)

        # 1. Admin
        admin = _get_or_create_user('admin', 'admin@calibo.ai', 'Admin@123', 'admin', 'Academy Admin', '+91-90000-00001')

        # 2. Holidays
        holiday_specs = [
            (date(today.year, 1, 26), 'Republic Day', 'national', 'National holiday'),
            (date(today.year, 8, 15), 'Independence Day', 'national', 'National holiday'),
            (date(today.year, 10, 2), 'Gandhi Jayanti', 'national', 'National holiday'),
            (date(today.year, 11, 14), 'Calibo AI Day', 'academy', 'Annual academy innovation summit'),
            (date(today.year, 12, 25), 'Winter Holiday', 'national', 'Academy closed'),
        ]
        holiday_dates = set()
        for h_date, h_name, h_type, h_desc in holiday_specs:
            holiday_dates.add(h_date)
            if not Holiday.query.filter_by(holiday_date=h_date).first():
                db.session.add(Holiday(
                    holiday_date=h_date,
                    name=h_name,
                    holiday_type=h_type,
                    description=h_desc,
                    created_by=admin.id,
                ))

        # 3. Trainers
        trainer_specs = [
            ('rahul.s', 'rahul.trainer@calibo.ai', 'Rahul Sharma', '+91-90000-00101', 'CA-TRN-001', 'Generative AI & LLMs'),
            ('priya.m', 'priya.trainer@calibo.ai', 'Priya Menon', '+91-90000-00102', 'CA-TRN-002', 'Data Science & ML'),
            ('karthik.r', 'karthik.trainer@calibo.ai', 'Karthik Reddy', '+91-90000-00103', 'CA-TRN-003', 'AI Engineering & MLOps'),
        ]
        trainers = {}
        for uname, email, fname, phone, code, spec in trainer_specs:
            u = _get_or_create_user(uname, email, 'Trainer@123', 'trainer', fname, phone)
            tr = Trainer.query.filter_by(user_id=u.id).first()
            if not tr:
                tr = Trainer(user_id=u.id, trainer_code=code, specialization=spec, joining_date=start_six_months, status='active')
                db.session.add(tr)
                db.session.flush()
            trainers[code] = tr

        # 4. Batches (BRD examples)
        batch_specs = [
            ('CA-BTH-001', 'DIET Path-1 Batch-1', 'Generative AI', 'Foundations of LLMs and Prompt Engineering', start_six_months, today + timedelta(days=90), 'active'),
            ('CA-BTH-002', 'DIET Path-2 Batch-1', 'Data Science', 'Python, Statistics & Machine Learning', start_six_months, today + timedelta(days=90), 'active'),
            ('CA-BTH-003', 'DIET Path-2 Batch-2', 'Data Analytics', 'SQL, BI Dashboards & Storytelling', start_six_months + timedelta(days=20), today + timedelta(days=110), 'active'),
            ('CA-BTH-004', 'AI Academy Batch-1', 'AI Engineering', 'RAG, Agents & Production Deployment', start_six_months, today + timedelta(days=60), 'active'),
        ]
        batches = {}
        for bcode, bname, course, desc, sdate, edate, st in batch_specs:
            b = Batch.query.filter_by(batch_code=bcode).first()
            if not b:
                b = Batch(batch_code=bcode, batch_name=bname, course_name=course, description=desc, start_date=sdate, end_date=edate, status=st)
                db.session.add(b)
                db.session.flush()
            batches[bcode] = b

        # 5. Trainer-Batch Assignments (multi-batch & multi-trainer)
        tb_pairs = [
            ('CA-TRN-001', 'CA-BTH-001'),
            ('CA-TRN-001', 'CA-BTH-002'),  # Rahul teaches 2 batches
            ('CA-TRN-002', 'CA-BTH-002'),  # Co-trainer on Batch-2
            ('CA-TRN-002', 'CA-BTH-003'),
            ('CA-TRN-003', 'CA-BTH-004'),
        ]
        for tcode, bcode in tb_pairs:
            t, b = trainers[tcode], batches[bcode]
            if not TrainerBatch.query.filter_by(trainer_id=t.id, batch_id=b.id).first():
                db.session.add(TrainerBatch(trainer_id=t.id, batch_id=b.id, assigned_date=start_six_months, is_active=True))

        # 6. Learners (12 realistic demo accounts)
        learner_specs = [
            ('ritesh.k', 'ritesh.learner@calibo.ai', 'Ritesh Kumar', '+91-91000-00001', 'CA-LRN-001', 'CA-BTH-001'),
            ('sneha.p', 'sneha.learner@calibo.ai', 'Sneha Priya', '+91-91000-00002', 'CA-LRN-002', 'CA-BTH-004'),
            ('arjun.v', 'arjun.learner@calibo.ai', 'Arjun Varma', '+91-91000-00003', 'CA-LRN-003', 'CA-BTH-002'),
            ('ananya.r', 'ananya.learner@calibo.ai', 'Ananya Rao', '+91-91000-00004', 'CA-LRN-004', 'CA-BTH-001'),
            ('vikram.s', 'vikram.learner@calibo.ai', 'Vikram Singh', '+91-91000-00005', 'CA-LRN-005', 'CA-BTH-001'),
            ('meera.n', 'meera.learner@calibo.ai', 'Meera Nair', '+91-91000-00006', 'CA-LRN-006', 'CA-BTH-001'),
            ('rohan.d', 'rohan.learner@calibo.ai', 'Rohan Deshmukh', '+91-91000-00007', 'CA-LRN-007', 'CA-BTH-002'),
            ('kavya.i', 'kavya.learner@calibo.ai', 'Kavya Iyer', '+91-91000-00008', 'CA-LRN-008', 'CA-BTH-002'),
            ('dev.p', 'dev.learner@calibo.ai', 'Dev Patel', '+91-91000-00009', 'CA-LRN-009', 'CA-BTH-003'),
            ('pooja.k', 'pooja.learner@calibo.ai', 'Pooja Kulkarni', '+91-91000-00010', 'CA-LRN-010', 'CA-BTH-003'),
            ('siddharth.m', 'siddharth.learner@calibo.ai', 'Siddharth Mehta', '+91-91000-00011', 'CA-LRN-011', 'CA-BTH-004'),
            ('divya.s', 'divya.learner@calibo.ai', 'Divya Sharma', '+91-91000-00012', 'CA-LRN-012', 'CA-BTH-004'),
        ]
        learners = {}
        learner_batch_map = {}
        for uname, email, fname, phone, lcode, bcode in learner_specs:
            u = _get_or_create_user(uname, email, 'Learner@123', 'learner', fname, phone)
            lr = Learner.query.filter_by(user_id=u.id).first()
            if not lr:
                lr = Learner(user_id=u.id, learner_code=lcode, joining_date=start_six_months, status='active')
                db.session.add(lr)
                db.session.flush()
            learners[lcode] = lr
            learner_batch_map[lcode] = bcode

            if not LearnerBatch.query.filter_by(learner_id=lr.id, is_active=True).first():
                if lcode == 'CA-LRN-003':
                    # Historical transfer demonstration: Arjun started in Batch-1, transferred to Batch-2
                    transfer_date = today - timedelta(days=45)
                    db.session.add(LearnerBatch(
                        learner_id=lr.id, batch_id=batches['CA-BTH-001'].id,
                        start_date=start_six_months, end_date=transfer_date - timedelta(days=1),
                        is_active=False, transfer_reason='Initial enrollment',
                    ))
                    db.session.add(LearnerBatch(
                        learner_id=lr.id, batch_id=batches['CA-BTH-002'].id,
                        start_date=transfer_date, is_active=True,
                        transfer_reason='Requested Data Science track transfer',
                    ))
                else:
                    db.session.add(LearnerBatch(
                        learner_id=lr.id, batch_id=batches[bcode].id,
                        start_date=start_six_months, is_active=True,
                        transfer_reason='Initial enrollment',
                    ))

        db.session.flush()

        # 7. Attendance across last ~120 weekdays (6 months)
        working_days = _past_weekdays(today, 120, holiday_dates)
        trainer_user_by_batch = {
            'CA-BTH-001': trainers['CA-TRN-001'].user_id,
            'CA-BTH-002': trainers['CA-TRN-002'].user_id,
            'CA-BTH-003': trainers['CA-TRN-002'].user_id,
            'CA-BTH-004': trainers['CA-TRN-003'].user_id,
        }

        for idx, d in enumerate(working_days):
            # Gradually improve attendance over 6 months (matches clean upward trend chart)
            base_present_prob = 0.78 + (idx / len(working_days)) * 0.14
            for lcode, lr in learners.items():
                if lcode == 'CA-LRN-003' and d < (today - timedelta(days=45)):
                    bcode = 'CA-BTH-001'
                else:
                    bcode = learner_batch_map[lcode]
                batch_obj = batches[bcode]
                if Attendance.query.filter_by(learner_id=lr.id, batch_id=batch_obj.id, attendance_date=d).first():
                    continue
                r = random.random()
                if r < base_present_prob:
                    st = 'present'
                elif r < base_present_prob + 0.06:
                    st = 'late'
                else:
                    st = 'absent'
                db.session.add(Attendance(
                    learner_id=lr.id,
                    batch_id=batch_obj.id,
                    attendance_date=d,
                    status=st,
                    marked_by=trainer_user_by_batch[bcode],
                    remarks='Late arrival' if st == 'late' else '',
                ))
        db.session.flush()

        # 8. Approved, Rejected, Pending & Cancelled Leave Applications
        ritesh = learners['CA-LRN-001']
        sneha = learners['CA-LRN-002']
        arjun = learners['CA-LRN-003']
        ananya = learners['CA-LRN-004']

        recent_days = _past_weekdays(today, 10, holiday_dates)
        next_days = []
        cur = today + timedelta(days=1)
        while len(next_days) < 6:
            if cur.weekday() < 5 and cur not in holiday_dates:
                next_days.append(cur)
            cur += timedelta(days=1)

        if LeaveApplication.query.count() == 0:
            # Approved leave for Ritesh (reflected in attendance as on_leave)
            lv_approved = LeaveApplication(
                learner_id=ritesh.id,
                batch_id=batches['CA-BTH-001'].id,
                duration_type='full_day',
                from_date=recent_days[2],
                to_date=recent_days[3],
                total_days=2.0,
                reason='Medical checkup and recovery',
                status='approved',
                reviewed_by=trainers['CA-TRN-001'].user_id,
                reviewer_remarks='Approved. Please catch up on recorded lecture.',
            )
            db.session.add(lv_approved)
            db.session.flush()
            db.session.add(LeaveApproval(
                leave_application_id=lv_approved.id,
                reviewer_id=trainers['CA-TRN-001'].user_id,
                action='approved',
                remarks=lv_approved.reviewer_remarks,
            ))
            for lv_d in (recent_days[2], recent_days[3]):
                att = Attendance.query.filter_by(
                    learner_id=ritesh.id, batch_id=batches['CA-BTH-001'].id, attendance_date=lv_d
                ).first()
                if att:
                    prev = att.status
                    att.status = 'on_leave'
                    att.leave_application_id = lv_approved.id
                    att.remarks = f'Approved leave (#{lv_approved.id})'
                    db.session.add(AttendanceAuditLog(
                        attendance_id=att.id,
                        changed_by=trainers['CA-TRN-001'].user_id,
                        previous_status=prev,
                        new_status='on_leave',
                        reason=f'Approved leave application #{lv_approved.id}',
                        source='leave_approval',
                    ))

            # Rejected leave for Ananya
            lv_rej = LeaveApplication(
                learner_id=ananya.id,
                batch_id=batches['CA-BTH-001'].id,
                duration_type='full_day',
                from_date=recent_days[6],
                to_date=recent_days[6],
                total_days=1.0,
                reason='Personal outing during capstone review',
                status='rejected',
                reviewed_by=admin.id,
                reviewer_remarks='Mandatory capstone presentation scheduled on this date.',
            )
            db.session.add(lv_rej)
            db.session.flush()
            db.session.add(LeaveApproval(
                leave_application_id=lv_rej.id, reviewer_id=admin.id, action='rejected', remarks=lv_rej.reviewer_remarks
            ))

            # Pending leaves (visible on Admin & Trainer dashboards)
            pending_specs = [
                (ritesh, 'CA-BTH-001', 'full_day', next_days[1], next_days[2], 2.0, 'Medical appointment'),
                (sneha, 'CA-BTH-004', 'full_day', next_days[2], next_days[2], 1.0, 'Family event'),
                (arjun, 'CA-BTH-002', 'half_day', next_days[3], next_days[3], 0.5, 'Travel schedule'),
            ]
            for lr, bcode, dtype, fd, td, tdays, rsn in pending_specs:
                db.session.add(LeaveApplication(
                    learner_id=lr.id, batch_id=batches[bcode].id,
                    duration_type=dtype, half_day_session='morning' if dtype == 'half_day' else None,
                    from_date=fd, to_date=td, total_days=tdays, reason=rsn, status='pending',
                ))

            # Cancelled leave for Ritesh
            lv_can = LeaveApplication(
                learner_id=ritesh.id, batch_id=batches['CA-BTH-001'].id,
                duration_type='half_day', half_day_session='afternoon',
                from_date=next_days[4], to_date=next_days[4], total_days=0.5,
                reason='Errand rescheduled', status='cancelled',
            )
            db.session.add(lv_can)

        # 9. Sample notifications
        if Notification.query.count() == 0:
            db.session.add(Notification(
                user_id=admin.id, title='Pending Leave Requests',
                message='3 learner leave applications are awaiting review.',
                category='leave_pending', link='/admin#leaves',
            ))
            db.session.add(Notification(
                user_id=trainers['CA-TRN-001'].user_id, title='Attendance Reminder',
                message='Please submit daily attendance for DIET Path-1 Batch-1.',
                category='info', link='/trainer#attendance',
            ))
            db.session.add(Notification(
                user_id=ritesh.user_id, title='Leave Approved',
                message='Your recent medical leave request was approved by Rahul Sharma.',
                category='leave_approved', link='/learner#leaves',
            ))

        db.session.commit()
        print('Seed data created successfully!')
        print('Demo credentials:')
        print('  Admin   : admin@calibo.ai / Admin@123')
        print('  Trainer : rahul.trainer@calibo.ai / Trainer@123')
        print('  Learner : ritesh.learner@calibo.ai / Learner@123')


if __name__ == '__main__':
    seed()
