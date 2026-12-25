from types import SimpleNamespace
from app.services.attendance_service import calculate_attendance_percentage, summarize_attendance_records


def test_brd_exact_example():
    """BRD Section 5.6: 22 working, 16 present, 2 late, 2 absent, 2 approved leave -> 90.0%."""
    res = calculate_attendance_percentage(
        present_days=16,
        late_days=2,
        absent_days=2,
        approved_leave_days=2,
        total_working_days=22,
        late_counts_as_present=True,
    )
    assert res['countable_working_days'] == 20.0
    assert res['attended_days'] == 18.0
    assert res['attendance_percentage'] == 90.0


def test_late_excluded_when_disabled():
    res = calculate_attendance_percentage(
        present_days=16,
        late_days=2,
        absent_days=2,
        approved_leave_days=2,
        total_working_days=22,
        late_counts_as_present=False,
    )
    assert res['countable_working_days'] == 20.0
    assert res['attended_days'] == 16.0
    assert res['attendance_percentage'] == 80.0


def test_zero_countable_working_days_no_division_error():
    res = calculate_attendance_percentage(
        present_days=0,
        late_days=0,
        absent_days=0,
        approved_leave_days=5,
        total_working_days=5,
        late_counts_as_present=True,
    )
    assert res['countable_working_days'] == 0.0
    assert res['attendance_percentage'] == 0.0


def test_all_zero_inputs():
    res = calculate_attendance_percentage(0, 0, 0, 0, total_working_days=0, late_counts_as_present=True)
    assert res['attendance_percentage'] == 0.0


def test_summarize_records_half_day_present_and_absent():
    records = [
        SimpleNamespace(status='present', is_half_day_leave=False, half_day_other_status=None),
        SimpleNamespace(status='late', is_half_day_leave=False, half_day_other_status=None),
        SimpleNamespace(status='on_leave', is_half_day_leave=True, half_day_other_status='present'),
        SimpleNamespace(status='on_leave', is_half_day_leave=True, half_day_other_status='absent'),
    ]
    # Total=4, Leave=1.0 (0.5+0.5), Present=1.5, Late=1.0, Absent=0.5, Countable=3.0
    res_with_late = summarize_attendance_records(records, late_counts_as_present=True)
    assert res_with_late['approved_leave_days'] == 1.0
    assert res_with_late['present_days'] == 1.5
    assert res_with_late['absent_days'] == 0.5
    assert res_with_late['countable_working_days'] == 3.0
    assert res_with_late['attended_days'] == 2.5
    assert res_with_late['attendance_percentage'] == 83.3

    # With late excluded, attended = 1.5 / 3.0 = 50.0%
    res_no_late = summarize_attendance_records(records, late_counts_as_present=False)
    assert res_no_late['attended_days'] == 1.5
    assert res_no_late['attendance_percentage'] == 50.0
