"""Reusable server-side input validators."""
import re
from datetime import date

_EMAIL_RE = re.compile(r'^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$')
_PHONE_RE = re.compile(r'^[0-9+\-\s()]{7,20}$')
_DB_NAME_RE = re.compile(r'^[A-Za-z0-9_]{1,64}$')


def is_valid_email(value: str | None) -> bool:
    if not value:
        return False
    s = value.strip()
    return len(s) <= 160 and bool(_EMAIL_RE.match(s))


def is_valid_phone(value: str | None) -> bool:
    if not value:
        return True  # phone is optional
    return bool(_PHONE_RE.match(value.strip()))


def is_valid_db_name(name: str | None) -> bool:
    return bool(name and _DB_NAME_RE.match(name))


def parse_date_strict(value, field_name: str = 'date') -> date | None:
    if value is None or value == '':
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError(f'Invalid {field_name} format. Use YYYY-MM-DD.') from exc


def parse_int_param(value, default: int | None = None, field_name: str = 'parameter', min_val: int | None = None, max_val: int | None = None) -> int | None:
    if value is None or value == '':
        return default
    try:
        num = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f'{field_name} must be an integer.') from exc
    if min_val is not None and num < min_val:
        raise ValueError(f'{field_name} must be at least {min_val}.')
    if max_val is not None and num > max_val:
        raise ValueError(f'{field_name} must be at most {max_val}.')
    return num
