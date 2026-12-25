from app.extensions import db
from app.models import SystemSetting

DEFAULT_SETTINGS = {
    'leave_approval_authority': (
        'both',
        'Who can approve/reject leaves: both (Admin & assigned Trainer) or admin_only',
    ),
    'attendance_correction_days': (
        '7',
        'Number of past days a Trainer is allowed to edit attendance records',
    ),
    'late_counts_as_present': (
        'true',
        'Whether Late attendance status counts as attended in percentage calculation',
    ),
    'allow_past_date_leave': (
        'true',
        'Whether learners are permitted to apply for leave on past dates',
    ),
    'max_past_leave_days': (
        '14',
        'Maximum days in the past allowed when past-date leave is enabled',
    ),
    'weekly_off_days': (
        '5,6',
        'Comma-separated non-working weekday indexes (0=Mon .. 5=Sat, 6=Sun)',
    ),
    'academy_name': (
        'Calibo AI Academy',
        'Displayed organization name across portal and exported reports',
    ),
}


def get_setting(key: str, default: str | None = None) -> str:
    row = db.session.get(SystemSetting, key)
    if row:
        return row.setting_value
    if default is not None:
        return default
    return DEFAULT_SETTINGS.get(key, ('', ''))[0]


def get_all_settings() -> dict[str, dict]:
    rows = {r.setting_key: r for r in SystemSetting.query.all()}
    result = {}
    for key, (default_val, desc) in DEFAULT_SETTINGS.items():
        if key in rows:
            result[key] = rows[key].to_dict()
        else:
            result[key] = {
                'setting_key': key,
                'setting_value': default_val,
                'description': desc,
                'updated_at': None,
            }
    return result


def get_bool_setting(key: str) -> bool:
    return get_setting(key).strip().lower() in ('1', 'true', 'yes', 'on')


def get_int_setting(key: str, fallback: int = 0) -> int:
    try:
        return int(get_setting(key))
    except (TypeError, ValueError):
        return fallback


def get_weekly_off_days() -> set[int]:
    raw = get_setting('weekly_off_days', '5,6')
    days = set()
    for part in raw.split(','):
        part = part.strip()
        if part.isdigit():
            val = int(part)
            if 0 <= val <= 6:
                days.add(val)
    return days


def update_settings(updates: dict, updated_by_user_id: int) -> dict[str, dict]:
    valid_authority = {'both', 'admin_only'}
    for key, value in updates.items():
        if key not in DEFAULT_SETTINGS:
            continue
        str_val = str(value).strip()
        if key == 'leave_approval_authority' and str_val not in valid_authority:
            raise ValueError('leave_approval_authority must be "both" or "admin_only".')
        if key in ('attendance_correction_days', 'max_past_leave_days'):
            num = int(str_val)
            if num < 0 or num > 365:
                raise ValueError(f'{key} must be between 0 and 365.')
            str_val = str(num)
        if key in ('late_counts_as_present', 'allow_past_date_leave'):
            str_val = 'true' if str_val.lower() in ('1', 'true', 'yes', 'on') else 'false'
        if key == 'weekly_off_days':
            cleaned = []
            for p in str_val.split(','):
                p = p.strip()
                if p.isdigit() and 0 <= int(p) <= 6 and p not in cleaned:
                    cleaned.append(p)
            str_val = ','.join(sorted(cleaned))

        row = db.session.get(SystemSetting, key)
        if row:
            row.setting_value = str_val
            row.updated_by = updated_by_user_id
        else:
            db.session.add(SystemSetting(
                setting_key=key,
                setting_value=str_val,
                description=DEFAULT_SETTINGS[key][1],
                updated_by=updated_by_user_id,
            ))
    db.session.commit()
    return get_all_settings()
