import csv
import io
from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from app.extensions import db
from app.models import Attendance, Batch, Learner, LeaveApplication
from app.services.attendance_service import (
    compute_learner_summary,
    get_batch_attendance_sheet,
    get_learners_assigned_to_batch_on_date,
    month_bounds,
    summarize_attendance_records,
)


def _sanitize_csv_cell(value):
    """Prevent CSV / Excel formula injection."""
    if value is None:
        return ''
    text = str(value)
    if text and text[0] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + text
    return text


def build_daily_report(batch_id: int, target_date: date) -> dict:
    sheet = get_batch_attendance_sheet(batch_id, target_date)
    counts = {'present': 0, 'absent': 0, 'late': 0, 'on_leave': 0, 'unmarked': 0}
    rows = []
    for item in sheet['learners']:
        st = item['status'] or 'unmarked'
        counts[st] = counts.get(st, 0) + 1
        rows.append({
            'learner_id': item['learner_id'],
            'learner_code': item['learner_code'],
            'learner_name': item['full_name'],
            'email': item['email'],
            'status': st,
            'remarks': item['remarks'],
            'has_pending_leave': item['has_pending_leave'],
        })
    return {
        'report_type': 'daily',
        'title': f"Daily Attendance Report - {sheet['batch']['batch_name']} ({target_date.isoformat()})",
        'batch': sheet['batch'],
        'date': target_date.isoformat(),
        'is_holiday': sheet['is_holiday'],
        'holiday_name': sheet['holiday_name'],
        'summary': {
            'total_learners': len(rows),
            'present': counts['present'],
            'absent': counts['absent'],
            'late': counts['late'],
            'on_leave': counts['on_leave'],
            'unmarked': counts['unmarked'],
        },
        'rows': rows,
    }


def build_monthly_report(batch_id: int, year: int, month: int) -> dict:
    batch = db.session.get(Batch, batch_id)
    if not batch:
        raise ValueError('Batch not found.')
    start_date, end_date = month_bounds(year, month)

    # All learners who had attendance or active assignment in this batch during the month
    learners = get_learners_assigned_to_batch_on_date(batch_id, end_date)
    seen_ids = {l.id for l in learners}
    extra_learner_ids = {
        r[0] for r in db.session.query(Attendance.learner_id)
        .filter(
            Attendance.batch_id == batch_id,
            Attendance.attendance_date >= start_date,
            Attendance.attendance_date <= end_date,
        )
        .distinct()
        .all()
    }
    for lid in extra_learner_ids - seen_ids:
        l = db.session.get(Learner, lid)
        if l:
            learners.append(l)

    learners.sort(key=lambda x: x.learner_code)

    rows = []
    pct_sum = 0.0
    total_present = 0.0
    total_late = 0.0
    total_absent = 0.0
    total_leave = 0.0

    for learner in learners:
        summary = compute_learner_summary(
            learner.id,
            start_date=start_date,
            end_date=end_date,
            batch_id=batch_id,
            use_calendar_working_days=True,
        )
        rows.append({
            'learner_id': learner.id,
            'learner_code': learner.learner_code,
            'learner_name': learner.user.full_name if learner.user else '',
            'total_working_days': summary['total_working_days'],
            'recorded_days': summary['recorded_days'],
            'unmarked_days': summary['unmarked_days'],
            'countable_working_days': summary['countable_working_days'],
            'present_days': summary['present_days'],
            'late_days': summary['late_days'],
            'absent_days': summary['absent_days'],
            'approved_leave_days': summary['approved_leave_days'],
            'attendance_percentage': summary['attendance_percentage'],
        })
        pct_sum += summary['attendance_percentage']
        total_present += summary['present_days']
        total_late += summary['late_days']
        total_absent += summary['absent_days']
        total_leave += summary['approved_leave_days']

    avg_pct = round(pct_sum / len(rows), 1) if rows else 0.0
    return {
        'report_type': 'monthly',
        'title': f'Monthly Attendance Report - {batch.batch_name} ({year}-{month:02d})',
        'batch': batch.to_dict(include_counts=False),
        'year': year,
        'month': month,
        'summary': {
            'total_learners': len(rows),
            'total_present': round(total_present, 1),
            'total_late': round(total_late, 1),
            'total_absent': round(total_absent, 1),
            'total_approved_leave': round(total_leave, 1),
            'average_attendance_percentage': avg_pct,
        },
        'rows': rows,
    }


def build_individual_report(learner_id: int, year: int | None = None, month: int | None = None) -> dict:
    learner = db.session.get(Learner, learner_id)
    if not learner:
        raise ValueError('Learner not found.')

    start_date = None
    end_date = None
    if year and month:
        start_date, end_date = month_bounds(year, month)

    summary = compute_learner_summary(learner_id, start_date=start_date, end_date=end_date)

    att_q = Attendance.query.filter_by(learner_id=learner_id)
    if start_date and end_date:
        att_q = att_q.filter(Attendance.attendance_date >= start_date, Attendance.attendance_date <= end_date)
    attendance_rows = [a.to_dict() for a in att_q.order_by(Attendance.attendance_date.desc()).all()]

    leave_q = LeaveApplication.query.filter_by(learner_id=learner_id)
    if start_date and end_date:
        leave_q = leave_q.filter(LeaveApplication.from_date <= end_date, LeaveApplication.to_date >= start_date)
    leaves = [lv.to_dict() for lv in leave_q.order_by(LeaveApplication.submitted_at.desc()).all()]

    period_label = f'{year}-{month:02d}' if (year and month) else 'All Time'
    return {
        'report_type': 'individual',
        'title': f'Individual Learner Report - {learner.user.full_name} ({period_label})',
        'learner': learner.to_dict(include_history=True),
        'period': period_label,
        'summary': summary,
        'attendance_history': attendance_rows,
        'leave_history': leaves,
    }


def build_batch_wise_report(batch_ids: list[int] | None = None, year: int | None = None, month: int | None = None) -> dict:
    q = Batch.query.order_by(Batch.batch_name.asc())
    if batch_ids is not None:
        if not batch_ids:
            return {'report_type': 'batch_wise', 'title': 'Batch-wise Attendance Report', 'rows': [], 'summary': {}}
        q = q.filter(Batch.id.in_(batch_ids))
    batches = q.all()

    start_date = None
    end_date = None
    if year and month:
        start_date, end_date = month_bounds(year, month)

    rows = []
    for batch in batches:
        att_q = Attendance.query.filter_by(batch_id=batch.id)
        if start_date and end_date:
            att_q = att_q.filter(Attendance.attendance_date >= start_date, Attendance.attendance_date <= end_date)
        recs = att_q.all()
        agg = summarize_attendance_records(recs)

        active_learners = sum(
            1 for lb in batch.learner_assignments
            if lb.is_active and lb.learner and lb.learner.status == 'active'
            and lb.learner.user and lb.learner.user.is_active
        )
        trainer_names = ', '.join(
            tb.trainer.user.full_name
            for tb in batch.trainer_assignments
            if tb.is_active and tb.trainer and tb.trainer.user and tb.trainer.status == 'active'
        )
        rows.append({
            'batch_id': batch.id,
            'batch_code': batch.batch_code,
            'batch_name': batch.batch_name,
            'course_name': batch.course_name,
            'status': batch.status,
            'trainers': trainer_names or 'Unassigned',
            'total_learners': active_learners,
            'total_present': agg['present_days'],
            'total_late': agg['late_days'],
            'total_absent': agg['absent_days'],
            'total_approved_leave': agg['approved_leave_days'],
            'average_attendance_percentage': agg['attendance_percentage'],
        })

    overall_avg = round(sum(r['average_attendance_percentage'] for r in rows) / len(rows), 1) if rows else 0.0
    period_label = f'{year}-{month:02d}' if (year and month) else 'All Time'
    return {
        'report_type': 'batch_wise',
        'title': f'Batch-wise Attendance Report ({period_label})',
        'period': period_label,
        'summary': {
            'total_batches': len(rows),
            'total_learners': sum(r['total_learners'] for r in rows),
            'average_attendance_percentage': overall_avg,
        },
        'rows': rows,
    }


def export_csv(headers: list[str], data_rows: list[list], filename: str) -> tuple[io.BytesIO, str]:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([_sanitize_csv_cell(h) for h in headers])
    for row in data_rows:
        writer.writerow([_sanitize_csv_cell(cell) for cell in row])
    byte_buf = io.BytesIO(buf.getvalue().encode('utf-8-sig'))
    byte_buf.seek(0)
    return byte_buf, filename


def export_excel(title: str, headers: list[str], data_rows: list[list], filename: str) -> tuple[io.BytesIO, str]:
    wb = Workbook()
    ws = wb.active
    ws.title = 'Attendance Report'

    header_fill = PatternFill(start_color='1E2257', end_color='1E2257', fill_type='solid')
    zebra_fill = PatternFill(start_color='F4F6FC', end_color='F4F6FC', fill_type='solid')
    title_font = Font(name='Calibri', size=14, bold=True, color='1E2257')
    header_font = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
    thin = Side(border_style='thin', color='D8DCE8')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # Title row
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(1, len(headers)))
    title_cell = ws.cell(row=1, column=1, value=title)
    title_cell.font = title_font
    title_cell.alignment = Alignment(horizontal='left', vertical='center')
    ws.row_dimensions[1].height = 28

    # Header row
    ws.row_dimensions[3].height = 22
    for col_idx, h in enumerate(headers, start=1):
        c = ws.cell(row=3, column=col_idx, value=_sanitize_csv_cell(h))
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal='center', vertical='center')
        c.border = border

    # Data rows
    for row_idx, r in enumerate(data_rows, start=4):
        for col_idx, val in enumerate(r, start=1):
            cell_val = val if isinstance(val, (int, float)) else _sanitize_csv_cell(val)
            c = ws.cell(row=row_idx, column=col_idx, value=cell_val)
            c.border = border
            if row_idx % 2 == 1:
                c.fill = zebra_fill
            c.alignment = Alignment(horizontal='left' if col_idx <= 3 else 'center', vertical='center')

    # Auto-fit columns
    for col_idx, h in enumerate(headers, start=1):
        max_len = len(str(h))
        for r in data_rows:
            if col_idx - 1 < len(r):
                max_len = max(max_len, len(str(r[col_idx - 1])))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(40, max(12, max_len + 4))

    ws.freeze_panes = 'A4'
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return out, filename


def export_individual_csv(report: dict, filename: str) -> tuple[io.BytesIO, str]:
    """Export Individual Learner Report including summary KPIs, attendance history, and leave history."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    lrn = report['learner']
    sm = report['summary']

    writer.writerow([_sanitize_csv_cell(report['title'])])
    writer.writerow(['Learner ID', _sanitize_csv_cell(lrn['learner_code']), 'Learner Name', _sanitize_csv_cell(lrn['full_name']), 'Batch', _sanitize_csv_cell(lrn.get('current_batch_name') or 'Unassigned')])
    writer.writerow([])
    writer.writerow(['Summary Metric', 'Value'])
    for label, val in [
        ('Total Working Days', sm['total_working_days']),
        ('Countable Working Days', sm['countable_working_days']),
        ('Present Days', sm['present_days']),
        ('Late Days', sm['late_days']),
        ('Absent Days', sm['absent_days']),
        ('Approved Leave Days', sm['approved_leave_days']),
        ('Attendance %', sm['attendance_percentage']),
    ]:
        writer.writerow([label, val])
    writer.writerow([])
    writer.writerow(['Attendance History'])
    writer.writerow(['Date', 'Batch', 'Status', 'Half-Day Other Half', 'Remarks', 'Marked By'])
    for r in report['attendance_history']:
        writer.writerow([
            _sanitize_csv_cell(r['attendance_date']),
            _sanitize_csv_cell(r['batch_name']),
            _sanitize_csv_cell(r['status'].replace('_', ' ').title()),
            _sanitize_csv_cell(r.get('half_day_other_status') or ''),
            _sanitize_csv_cell(r['remarks']),
            _sanitize_csv_cell(r['marked_by_name']),
        ])
    writer.writerow([])
    writer.writerow(['Leave History'])
    writer.writerow(['From Date', 'To Date', 'Type', 'Days', 'Status', 'Reason', 'Reviewer Remarks'])
    for lv in report['leave_history']:
        writer.writerow([
            _sanitize_csv_cell(lv['from_date']),
            _sanitize_csv_cell(lv['to_date']),
            _sanitize_csv_cell(lv['duration_type'].replace('_', ' ').title()),
            lv['total_days'],
            _sanitize_csv_cell(lv['status'].title()),
            _sanitize_csv_cell(lv['reason']),
            _sanitize_csv_cell(lv['reviewer_remarks']),
        ])

    byte_buf = io.BytesIO(buf.getvalue().encode('utf-8-sig'))
    byte_buf.seek(0)
    return byte_buf, filename


def export_individual_excel(report: dict, filename: str) -> tuple[io.BytesIO, str]:
    """Export Individual Learner Report as a multi-sheet Excel workbook (Summary, Attendance, Leaves)."""
    wb = Workbook()
    header_fill = PatternFill(start_color='1E2257', end_color='1E2257', fill_type='solid')
    header_font = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
    title_font = Font(name='Calibri', size=14, bold=True, color='1E2257')
    thin = Side(border_style='thin', color='D8DCE8')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    lrn = report['learner']
    sm = report['summary']

    ws1 = wb.active
    ws1.title = 'Summary'
    ws1.cell(row=1, column=1, value=_sanitize_csv_cell(report['title'])).font = title_font
    meta = [
        ('Learner ID', lrn['learner_code']),
        ('Learner Name', lrn['full_name']),
        ('Email', lrn['email']),
        ('Current Batch', lrn.get('current_batch_name') or 'Unassigned'),
        ('Course', lrn.get('course_name') or ''),
        ('Period', report['period']),
        ('Total Working Days', sm['total_working_days']),
        ('Countable Working Days', sm['countable_working_days']),
        ('Present Days', sm['present_days']),
        ('Late Days', sm['late_days']),
        ('Absent Days', sm['absent_days']),
        ('Approved Leave Days', sm['approved_leave_days']),
        ('Attendance %', sm['attendance_percentage']),
    ]
    for i, (k, v) in enumerate(meta, start=3):
        c1 = ws1.cell(row=i, column=1, value=k)
        c1.font = Font(bold=True)
        c1.border = border
        c2 = ws1.cell(row=i, column=2, value=v if isinstance(v, (int, float)) else _sanitize_csv_cell(v))
        c2.border = border
    ws1.column_dimensions['A'].width = 26
    ws1.column_dimensions['B'].width = 32

    # Attendance sheet
    ws2 = wb.create_sheet('Attendance History')
    att_headers = ['Date', 'Batch', 'Status', 'Half-Day Other Half', 'Remarks', 'Marked By']
    for ci, h in enumerate(att_headers, start=1):
        c = ws2.cell(row=1, column=ci, value=h)
        c.fill = header_fill
        c.font = header_font
        c.border = border
    for ri, r in enumerate(report['attendance_history'], start=2):
        vals = [r['attendance_date'], r['batch_name'], r['status'].replace('_', ' ').title(), r.get('half_day_other_status') or '', r['remarks'], r['marked_by_name']]
        for ci, v in enumerate(vals, start=1):
            cell = ws2.cell(row=ri, column=ci, value=_sanitize_csv_cell(v))
            cell.border = border
    for ci in range(1, len(att_headers) + 1):
        ws2.column_dimensions[get_column_letter(ci)].width = 20

    # Leave history sheet
    ws3 = wb.create_sheet('Leave History')
    lv_headers = ['From Date', 'To Date', 'Type', 'Days', 'Status', 'Reason', 'Reviewer Remarks']
    for ci, h in enumerate(lv_headers, start=1):
        c = ws3.cell(row=1, column=ci, value=h)
        c.fill = header_fill
        c.font = header_font
        c.border = border
    for ri, lv in enumerate(report['leave_history'], start=2):
        vals = [lv['from_date'], lv['to_date'], lv['duration_type'].replace('_', ' ').title(), lv['total_days'], lv['status'].title(), lv['reason'], lv['reviewer_remarks']]
        for ci, v in enumerate(vals, start=1):
            cell = ws3.cell(row=ri, column=ci, value=v if isinstance(v, (int, float)) else _sanitize_csv_cell(v))
            cell.border = border
    for ci in range(1, len(lv_headers) + 1):
        ws3.column_dimensions[get_column_letter(ci)].width = 22

    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return out, filename
