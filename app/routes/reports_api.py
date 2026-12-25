from datetime import date
from flask import Blueprint, jsonify, request, send_file
from app.auth import (
    get_current_user,
    get_trainer_batch_ids,
    is_trainer_assigned_to_batch,
    login_required_api,
)
from app.models import Learner, LearnerBatch, Trainer
from app.services.report_service import (
    build_batch_wise_report,
    build_daily_report,
    build_individual_report,
    build_monthly_report,
    export_csv,
    export_excel,
    export_individual_csv,
    export_individual_excel,
)
from app.validators import parse_date_strict

reports_api_bp = Blueprint('reports_api', __name__, url_prefix='/api/reports')


def _export_response(title: str, headers: list[str], rows: list[list], base_name: str, fmt: str):
    if fmt == 'xlsx':
        buf, fname = export_excel(title, headers, rows, f'{base_name}.xlsx')
        return send_file(
            buf,
            as_attachment=True,
            download_name=fname,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
    buf, fname = export_csv(headers, rows, f'{base_name}.csv')
    return send_file(buf, as_attachment=True, download_name=fname, mimetype='text/csv; charset=utf-8')


def _authorize_batch_for_user(user, batch_id: int) -> bool:
    if user.role == 'admin':
        return True
    if user.role == 'trainer':
        trainer = Trainer.query.filter_by(user_id=user.id).first()
        return bool(trainer and is_trainer_assigned_to_batch(trainer.id, batch_id))
    return False


def _authorize_learner_for_user(user, learner_id: int) -> bool:
    if user.role == 'admin':
        return True
    if user.role == 'learner':
        return bool(user.learner_profile and user.learner_profile.id == learner_id)
    if user.role == 'trainer':
        trainer = Trainer.query.filter_by(user_id=user.id).first()
        if not trainer:
            return False
        batch_ids = get_trainer_batch_ids(trainer)
        if not batch_ids:
            return False
        return LearnerBatch.query.filter(
            LearnerBatch.learner_id == learner_id,
            LearnerBatch.batch_id.in_(batch_ids),
        ).first() is not None
    return False


@reports_api_bp.route('/daily', methods=['GET'])
@login_required_api
def daily_report():
    user = get_current_user()
    batch_id = request.args.get('batch_id', type=int)
    if not batch_id:
        return jsonify({'error': 'batch_id is required.'}), 400
    if not _authorize_batch_for_user(user, batch_id):
        return jsonify({'error': 'Access denied to this batch report.'}), 403

    try:
        target_date = parse_date_strict(request.args.get('date'), 'date') or date.today()
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    report = build_daily_report(batch_id, target_date)

    fmt = (request.args.get('export') or '').lower()
    if fmt in ('csv', 'xlsx'):
        headers = ['Learner ID', 'Learner Name', 'Email', 'Status', 'Remarks']
        rows = [[r['learner_code'], r['learner_name'], r['email'], r['status'].replace('_', ' ').title(), r['remarks']] for r in report['rows']]
        return _export_response(report['title'], headers, rows, f'daily_attendance_{batch_id}_{target_date.isoformat()}', fmt)
    return jsonify(report)


@reports_api_bp.route('/monthly', methods=['GET'])
@login_required_api
def monthly_report():
    user = get_current_user()
    batch_id = request.args.get('batch_id', type=int)
    today = date.today()
    year = request.args.get('year', default=today.year, type=int)
    month = request.args.get('month', default=today.month, type=int)
    if not batch_id:
        return jsonify({'error': 'batch_id is required.'}), 400
    if not _authorize_batch_for_user(user, batch_id):
        return jsonify({'error': 'Access denied to this batch report.'}), 403
    if month < 1 or month > 12:
        return jsonify({'error': 'Month must be between 1 and 12.'}), 400

    report = build_monthly_report(batch_id, year, month)
    fmt = (request.args.get('export') or '').lower()
    if fmt in ('csv', 'xlsx'):
        headers = ['Learner ID', 'Learner Name', 'Total Working Days', 'Present', 'Late', 'Absent', 'Approved Leave', 'Countable Days', 'Attendance %']
        rows = [[
            r['learner_code'], r['learner_name'], r['total_working_days'],
            r['present_days'], r['late_days'], r['absent_days'],
            r['approved_leave_days'], r['countable_working_days'], r['attendance_percentage'],
        ] for r in report['rows']]
        return _export_response(report['title'], headers, rows, f'monthly_attendance_{batch_id}_{year}_{month:02d}', fmt)
    return jsonify(report)


@reports_api_bp.route('/individual', methods=['GET'])
@login_required_api
def individual_report():
    user = get_current_user()
    learner_id = request.args.get('learner_id', type=int)
    if user.role == 'learner' and not learner_id:
        learner = Learner.query.filter_by(user_id=user.id).first()
        learner_id = learner.id if learner else None
    if not learner_id:
        return jsonify({'error': 'learner_id is required.'}), 400
    if not _authorize_learner_for_user(user, learner_id):
        return jsonify({'error': 'Access denied to this learner report.'}), 403

    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    try:
        report = build_individual_report(learner_id, year, month)
    except ValueError as e:
        return jsonify({'error': str(e)}), 404

    fmt = (request.args.get('export') or '').lower()
    if fmt == 'csv':
        buf, fname = export_individual_csv(report, f"learner_report_{report['learner']['learner_code']}.csv")
        return send_file(buf, as_attachment=True, download_name=fname, mimetype='text/csv; charset=utf-8')
    if fmt == 'xlsx':
        buf, fname = export_individual_excel(report, f"learner_report_{report['learner']['learner_code']}.xlsx")
        return send_file(
            buf,
            as_attachment=True,
            download_name=fname,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
    return jsonify(report)


@reports_api_bp.route('/batch-wise', methods=['GET'])
@login_required_api
def batch_wise_report():
    user = get_current_user()
    if user.role == 'learner':
        return jsonify({'error': 'Access denied.'}), 403
    batch_ids = None
    if user.role == 'trainer':
        trainer = Trainer.query.filter_by(user_id=user.id).first()
        batch_ids = get_trainer_batch_ids(trainer) if trainer else []

    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    report = build_batch_wise_report(batch_ids=batch_ids, year=year, month=month)

    fmt = (request.args.get('export') or '').lower()
    if fmt in ('csv', 'xlsx'):
        headers = ['Batch Code', 'Batch Name', 'Course', 'Status', 'Trainer(s)', 'Learners', 'Present', 'Late', 'Absent', 'Approved Leave', 'Avg Attendance %']
        rows = [[
            r['batch_code'], r['batch_name'], r['course_name'], r['status'].title(),
            r['trainers'], r['total_learners'], r['total_present'], r['total_late'],
            r['total_absent'], r['total_approved_leave'], r['average_attendance_percentage'],
        ] for r in report['rows']]
        return _export_response(report['title'], headers, rows, 'batch_wise_attendance_report', fmt)
    return jsonify(report)
