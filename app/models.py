from decimal import Decimal
from app.extensions import db, utcnow


class User(db.Model):
    __tablename__ = 'users'
    __table_args__ = (
        db.Index('idx_users_role_active', 'role', 'is_active'),
    )

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum('admin', 'trainer', 'learner', name='user_role_enum'), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    session_version = db.Column(db.Integer, nullable=False, default=1)
    last_login_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    trainer_profile = db.relationship('Trainer', back_populates='user', uselist=False)
    learner_profile = db.relationship('Learner', back_populates='user', uselist=False)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'full_name': self.full_name,
            'phone': self.phone or '',
            'is_active': bool(self.is_active),
            'last_login_at': self.last_login_at.isoformat() if self.last_login_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class Trainer(db.Model):
    __tablename__ = 'trainers'
    __table_args__ = (
        db.Index('idx_trainers_status', 'status'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT', onupdate='CASCADE'), unique=True, nullable=False)
    trainer_code = db.Column(db.String(32), unique=True, nullable=False)
    specialization = db.Column(db.String(150), nullable=True)
    joining_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.Enum('active', 'inactive', name='trainer_status_enum'), nullable=False, default='active')
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship('User', back_populates='trainer_profile')
    batch_assignments = db.relationship('TrainerBatch', back_populates='trainer', cascade='all, delete-orphan')

    def to_dict(self, include_batches=False):
        data = {
            'id': self.id,
            'user_id': self.user_id,
            'trainer_code': self.trainer_code,
            'full_name': self.user.full_name if self.user else '',
            'username': self.user.username if self.user else '',
            'email': self.user.email if self.user else '',
            'phone': (self.user.phone or '') if self.user else '',
            'specialization': self.specialization or '',
            'joining_date': self.joining_date.isoformat() if self.joining_date else None,
            'status': self.status,
            'is_active': bool(self.user.is_active and self.status == 'active') if self.user else False,
        }
        if include_batches:
            active_batches = [
                {
                    'batch_id': tb.batch_id,
                    'batch_code': tb.batch.batch_code,
                    'batch_name': tb.batch.batch_name,
                    'course_name': tb.batch.course_name,
                    'status': tb.batch.status,
                    'assigned_date': tb.assigned_date.isoformat() if tb.assigned_date else None,
                }
                for tb in self.batch_assignments
                if tb.is_active and tb.batch
            ]
            data['assigned_batches'] = active_batches
        return data


class Learner(db.Model):
    __tablename__ = 'learners'
    __table_args__ = (
        db.Index('idx_learners_status', 'status'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT', onupdate='CASCADE'), unique=True, nullable=False)
    learner_code = db.Column(db.String(32), unique=True, nullable=False)
    joining_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.Enum('active', 'inactive', name='learner_status_enum'), nullable=False, default='active')
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship('User', back_populates='learner_profile')
    batch_history = db.relationship('LearnerBatch', back_populates='learner', cascade='all, delete-orphan')

    def get_active_assignment(self):
        for lb in self.batch_history:
            if lb.is_active:
                return lb
        return None

    def to_dict(self, include_history=False):
        active_lb = self.get_active_assignment()
        data = {
            'id': self.id,
            'user_id': self.user_id,
            'learner_code': self.learner_code,
            'full_name': self.user.full_name if self.user else '',
            'username': self.user.username if self.user else '',
            'email': self.user.email if self.user else '',
            'phone': (self.user.phone or '') if self.user else '',
            'joining_date': self.joining_date.isoformat() if self.joining_date else None,
            'status': self.status,
            'is_active': bool(self.user.is_active and self.status == 'active') if self.user else False,
            'current_batch_id': active_lb.batch_id if active_lb else None,
            'current_batch_name': active_lb.batch.batch_name if active_lb and active_lb.batch else None,
            'current_batch_code': active_lb.batch.batch_code if active_lb and active_lb.batch else None,
            'course_name': active_lb.batch.course_name if active_lb and active_lb.batch else None,
        }
        if include_history:
            sorted_hist = sorted(self.batch_history, key=lambda x: (x.start_date, x.id), reverse=True)
            data['batch_history'] = [lb.to_dict() for lb in sorted_hist]
        return data


class Batch(db.Model):
    __tablename__ = 'batches'
    __table_args__ = (
        db.Index('idx_batches_status', 'status'),
        db.Index('idx_batches_dates', 'start_date', 'end_date'),
    )

    id = db.Column(db.Integer, primary_key=True)
    batch_code = db.Column(db.String(32), unique=True, nullable=False)
    batch_name = db.Column(db.String(120), unique=True, nullable=False)
    course_name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.String(255), nullable=True)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.Enum('active', 'completed', 'inactive', name='batch_status_enum'), nullable=False, default='active')
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    trainer_assignments = db.relationship('TrainerBatch', back_populates='batch')
    learner_assignments = db.relationship('LearnerBatch', back_populates='batch')

    def to_dict(self, include_counts=True):
        data = {
            'id': self.id,
            'batch_code': self.batch_code,
            'batch_name': self.batch_name,
            'course_name': self.course_name,
            'description': self.description or '',
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
        if include_counts:
            active_trainers = [
                {
                    'trainer_id': tb.trainer_id,
                    'trainer_code': tb.trainer.trainer_code,
                    'full_name': tb.trainer.user.full_name if tb.trainer.user else '',
                }
                for tb in self.trainer_assignments
                if tb.is_active and tb.trainer
            ]
            active_learner_count = sum(
                1 for lb in self.learner_assignments
                if lb.is_active and lb.learner and lb.learner.status == 'active'
            )
            data['trainers'] = active_trainers
            data['learner_count'] = active_learner_count
        return data


class TrainerBatch(db.Model):
    __tablename__ = 'trainer_batches'
    __table_args__ = (
        db.UniqueConstraint('trainer_id', 'batch_id', name='uq_trainer_batch'),
        db.Index('idx_tb_batch_active', 'batch_id', 'is_active'),
        db.Index('idx_tb_trainer_active', 'trainer_id', 'is_active'),
    )

    id = db.Column(db.Integer, primary_key=True)
    trainer_id = db.Column(db.Integer, db.ForeignKey('trainers.id', ondelete='CASCADE', onupdate='CASCADE'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('batches.id', ondelete='CASCADE', onupdate='CASCADE'), nullable=False)
    assigned_date = db.Column(db.Date, nullable=False)
    unassigned_date = db.Column(db.Date, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    trainer = db.relationship('Trainer', back_populates='batch_assignments')
    batch = db.relationship('Batch', back_populates='trainer_assignments')

    def to_dict(self):
        return {
            'id': self.id,
            'trainer_id': self.trainer_id,
            'trainer_code': self.trainer.trainer_code if self.trainer else '',
            'trainer_name': self.trainer.user.full_name if self.trainer and self.trainer.user else '',
            'batch_id': self.batch_id,
            'batch_code': self.batch.batch_code if self.batch else '',
            'batch_name': self.batch.batch_name if self.batch else '',
            'course_name': self.batch.course_name if self.batch else '',
            'assigned_date': self.assigned_date.isoformat() if self.assigned_date else None,
            'unassigned_date': self.unassigned_date.isoformat() if self.unassigned_date else None,
            'is_active': bool(self.is_active),
        }


class LearnerBatch(db.Model):
    __tablename__ = 'learner_batches'
    __table_args__ = (
        db.Index('idx_lb_learner_active', 'learner_id', 'is_active'),
        db.Index('idx_lb_batch_dates', 'batch_id', 'start_date', 'end_date'),
    )

    id = db.Column(db.Integer, primary_key=True)
    learner_id = db.Column(db.Integer, db.ForeignKey('learners.id', ondelete='CASCADE', onupdate='CASCADE'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('batches.id', ondelete='RESTRICT', onupdate='CASCADE'), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    transfer_reason = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    learner = db.relationship('Learner', back_populates='batch_history')
    batch = db.relationship('Batch', back_populates='learner_assignments')

    def to_dict(self):
        return {
            'id': self.id,
            'learner_id': self.learner_id,
            'learner_code': self.learner.learner_code if self.learner else '',
            'learner_name': self.learner.user.full_name if self.learner and self.learner.user else '',
            'batch_id': self.batch_id,
            'batch_code': self.batch.batch_code if self.batch else '',
            'batch_name': self.batch.batch_name if self.batch else '',
            'course_name': self.batch.course_name if self.batch else '',
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'is_active': bool(self.is_active),
            'transfer_reason': self.transfer_reason or '',
        }


class LeaveApplication(db.Model):
    __tablename__ = 'leave_applications'
    __table_args__ = (
        db.Index('idx_leave_learner_status', 'learner_id', 'status'),
        db.Index('idx_leave_batch_status', 'batch_id', 'status'),
        db.Index('idx_leave_dates', 'from_date', 'to_date'),
    )

    id = db.Column(db.Integer, primary_key=True)
    learner_id = db.Column(db.Integer, db.ForeignKey('learners.id', ondelete='CASCADE', onupdate='CASCADE'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('batches.id', ondelete='RESTRICT', onupdate='CASCADE'), nullable=False)
    duration_type = db.Column(db.Enum('full_day', 'half_day', name='leave_duration_enum'), nullable=False, default='full_day')
    half_day_session = db.Column(db.Enum('morning', 'afternoon', name='half_day_session_enum'), nullable=True)
    from_date = db.Column(db.Date, nullable=False)
    to_date = db.Column(db.Date, nullable=False)
    total_days = db.Column(db.Numeric(5, 2), nullable=False, default=Decimal('1.00'))
    reason = db.Column(db.Text, nullable=False)
    document_original_name = db.Column(db.String(255), nullable=True)
    document_stored_name = db.Column(db.String(255), nullable=True)
    document_mime_type = db.Column(db.String(100), nullable=True)
    status = db.Column(db.Enum('pending', 'approved', 'rejected', 'cancelled', name='leave_status_enum'), nullable=False, default='pending')
    submitted_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL', onupdate='CASCADE'), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewer_remarks = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    learner = db.relationship('Learner')
    batch = db.relationship('Batch')
    reviewer = db.relationship('User', foreign_keys=[reviewed_by])
    approvals = db.relationship('LeaveApproval', back_populates='leave_application', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'learner_id': self.learner_id,
            'learner_code': self.learner.learner_code if self.learner else '',
            'learner_name': self.learner.user.full_name if self.learner and self.learner.user else '',
            'batch_id': self.batch_id,
            'batch_code': self.batch.batch_code if self.batch else '',
            'batch_name': self.batch.batch_name if self.batch else '',
            'duration_type': self.duration_type,
            'half_day_session': self.half_day_session,
            'from_date': self.from_date.isoformat() if self.from_date else None,
            'to_date': self.to_date.isoformat() if self.to_date else None,
            'total_days': float(self.total_days) if self.total_days is not None else 0.0,
            'reason': self.reason,
            'has_document': bool(self.document_stored_name),
            'document_name': self.document_original_name or None,
            'document_url': f'/api/leaves/{self.id}/document' if self.document_stored_name else None,
            'status': self.status,
            'submitted_at': self.submitted_at.isoformat() if self.submitted_at else None,
            'reviewed_by': self.reviewed_by,
            'reviewer_name': self.reviewer.full_name if self.reviewer else None,
            'reviewed_at': self.reviewed_at.isoformat() if self.reviewed_at else None,
            'reviewer_remarks': self.reviewer_remarks or '',
            'approval_history': [
                a.to_dict() for a in sorted(self.approvals, key=lambda x: x.action_at, reverse=True)
            ],
        }


class LeaveApproval(db.Model):
    __tablename__ = 'leave_approvals'
    __table_args__ = (
        db.Index('idx_la_leave', 'leave_application_id'),
        db.Index('idx_la_reviewer', 'reviewer_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    leave_application_id = db.Column(db.Integer, db.ForeignKey('leave_applications.id', ondelete='CASCADE', onupdate='CASCADE'), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT', onupdate='CASCADE'), nullable=False)
    action = db.Column(db.Enum('approved', 'rejected', 'cancelled', name='leave_action_enum'), nullable=False)
    remarks = db.Column(db.Text, nullable=True)
    action_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    leave_application = db.relationship('LeaveApplication', back_populates='approvals')
    reviewer = db.relationship('User')

    def to_dict(self):
        return {
            'id': self.id,
            'leave_application_id': self.leave_application_id,
            'reviewer_id': self.reviewer_id,
            'reviewer_name': self.reviewer.full_name if self.reviewer else '',
            'reviewer_role': self.reviewer.role if self.reviewer else '',
            'action': self.action,
            'remarks': self.remarks or '',
            'action_at': self.action_at.isoformat() if self.action_at else None,
        }


class Attendance(db.Model):
    __tablename__ = 'attendance'
    __table_args__ = (
        db.UniqueConstraint('learner_id', 'batch_id', 'attendance_date', name='uq_attendance_learner_batch_date'),
        db.Index('idx_att_batch_date', 'batch_id', 'attendance_date'),
        db.Index('idx_att_learner_date', 'learner_id', 'attendance_date'),
        db.Index('idx_att_status', 'status'),
    )

    id = db.Column(db.Integer, primary_key=True)
    learner_id = db.Column(db.Integer, db.ForeignKey('learners.id', ondelete='CASCADE', onupdate='CASCADE'), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey('batches.id', ondelete='RESTRICT', onupdate='CASCADE'), nullable=False)
    attendance_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.Enum('present', 'absent', 'late', 'on_leave', name='attendance_status_enum'), nullable=False)
    leave_application_id = db.Column(db.Integer, db.ForeignKey('leave_applications.id', ondelete='SET NULL', onupdate='CASCADE'), nullable=True)
    is_half_day_leave = db.Column(db.Boolean, nullable=False, default=False)
    half_day_other_status = db.Column(db.Enum('present', 'absent', name='half_day_other_enum'), nullable=True)
    remarks = db.Column(db.String(255), nullable=True)
    marked_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT', onupdate='CASCADE'), nullable=False)
    updated_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL', onupdate='CASCADE'), nullable=True)
    marked_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    learner = db.relationship('Learner')
    batch = db.relationship('Batch')
    marker = db.relationship('User', foreign_keys=[marked_by])
    updater = db.relationship('User', foreign_keys=[updated_by])

    def to_dict(self):
        return {
            'id': self.id,
            'learner_id': self.learner_id,
            'learner_code': self.learner.learner_code if self.learner else '',
            'learner_name': self.learner.user.full_name if self.learner and self.learner.user else '',
            'batch_id': self.batch_id,
            'batch_code': self.batch.batch_code if self.batch else '',
            'batch_name': self.batch.batch_name if self.batch else '',
            'attendance_date': self.attendance_date.isoformat() if self.attendance_date else None,
            'status': self.status,
            'leave_application_id': self.leave_application_id,
            'is_half_day_leave': bool(self.is_half_day_leave),
            'half_day_other_status': self.half_day_other_status,
            'remarks': self.remarks or '',
            'marked_by': self.marked_by,
            'marked_by_name': self.marker.full_name if self.marker else '',
            'updated_by': self.updated_by,
            'updated_by_name': self.updater.full_name if self.updater else None,
            'marked_at': self.marked_at.isoformat() if self.marked_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class AttendanceAuditLog(db.Model):
    __tablename__ = 'attendance_audit_logs'
    __table_args__ = (
        db.Index('idx_audit_attendance', 'attendance_id'),
        db.Index('idx_audit_changed_at', 'changed_at'),
    )

    id = db.Column(db.Integer, primary_key=True)
    attendance_id = db.Column(db.Integer, db.ForeignKey('attendance.id', ondelete='CASCADE', onupdate='CASCADE'), nullable=False)
    changed_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT', onupdate='CASCADE'), nullable=False)
    previous_status = db.Column(db.String(20), nullable=True)
    new_status = db.Column(db.String(20), nullable=False)
    previous_remarks = db.Column(db.String(255), nullable=True)
    new_remarks = db.Column(db.String(255), nullable=True)
    reason = db.Column(db.String(255), nullable=False)
    source = db.Column(db.String(40), nullable=False, default='manual_correction')
    changed_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    attendance = db.relationship('Attendance')
    changer = db.relationship('User')

    def to_dict(self):
        return {
            'id': self.id,
            'attendance_id': self.attendance_id,
            'attendance_date': self.attendance.attendance_date.isoformat() if self.attendance else None,
            'learner_name': self.attendance.learner.user.full_name if self.attendance and self.attendance.learner and self.attendance.learner.user else '',
            'learner_code': self.attendance.learner.learner_code if self.attendance and self.attendance.learner else '',
            'batch_name': self.attendance.batch.batch_name if self.attendance and self.attendance.batch else '',
            'changed_by': self.changed_by,
            'changed_by_name': self.changer.full_name if self.changer else '',
            'changed_by_role': self.changer.role if self.changer else '',
            'previous_status': self.previous_status,
            'new_status': self.new_status,
            'previous_remarks': self.previous_remarks or '',
            'new_remarks': self.new_remarks or '',
            'reason': self.reason,
            'source': self.source,
            'changed_at': self.changed_at.isoformat() if self.changed_at else None,
        }


class Holiday(db.Model):
    __tablename__ = 'holidays'

    id = db.Column(db.Integer, primary_key=True)
    holiday_date = db.Column(db.Date, unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    holiday_type = db.Column(db.Enum('national', 'academy', 'non_working', name='holiday_type_enum'), nullable=False, default='academy')
    description = db.Column(db.String(255), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL', onupdate='CASCADE'), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'holiday_date': self.holiday_date.isoformat() if self.holiday_date else None,
            'name': self.name,
            'holiday_type': self.holiday_type,
            'description': self.description or '',
        }


class Notification(db.Model):
    __tablename__ = 'notifications'
    __table_args__ = (
        db.Index('idx_notif_user_read', 'user_id', 'is_read', 'created_at'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE', onupdate='CASCADE'), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), nullable=False, default='info')
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'message': self.message,
            'category': self.category,
            'link': self.link or '',
            'is_read': bool(self.is_read),
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class SystemSetting(db.Model):
    __tablename__ = 'system_settings'

    setting_key = db.Column(db.String(64), primary_key=True)
    setting_value = db.Column(db.String(255), nullable=False)
    description = db.Column(db.String(255), nullable=False)
    updated_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL', onupdate='CASCADE'), nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_dict(self):
        return {
            'setting_key': self.setting_key,
            'setting_value': self.setting_value,
            'description': self.description,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class PasswordResetToken(db.Model):
    __tablename__ = 'password_reset_tokens'
    __table_args__ = (
        db.Index('idx_reset_expires', 'expires_at'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE', onupdate='CASCADE'), nullable=False)
    token_hash = db.Column(db.String(128), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
