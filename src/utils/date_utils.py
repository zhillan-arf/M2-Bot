"""Date parsing and utility functions."""
from datetime import datetime, date, timedelta
from typing import Optional
import re


def parse_date(date_str: str) -> Optional[date]:
    """Parse a date string in YYYY-MM-DD format."""
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_datetime(datetime_str: str) -> Optional[datetime]:
    """Parse a datetime string in YYYY-MM-DDTHH:MM:SS format."""
    try:
        return datetime.strptime(datetime_str, "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None


def format_date(d: date) -> str:
    """Format a date to YYYY-MM-DD string."""
    return d.strftime("%Y-%m-%d")


def format_datetime(dt: datetime) -> str:
    """Format a datetime to YYYY-MM-DDTHH:MM:SS string."""
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def get_today() -> date:
    """Get today's date."""
    return date.today()


def get_week_start(d: Optional[date] = None) -> date:
    """Get the start of the week (Monday) for the given date or today."""
    if d is None:
        d = get_today()
    days_since_monday = d.weekday()
    return d - timedelta(days=days_since_monday)


def get_week_end(d: Optional[date] = None) -> date:
    """Get the end of the week (Sunday) for the given date or today."""
    if d is None:
        d = get_today()
    days_until_sunday = 6 - d.weekday()
    return d + timedelta(days=days_until_sunday)


def extract_date_from_log_start(text: str) -> Optional[date]:
    """Extract date from LOG-START YYYY-MM-DD pattern."""
    match = re.search(r"LOG-START\s+(\d{4}-\d{2}-\d{2})", text, re.IGNORECASE)
    if match:
        return parse_date(match.group(1))
    return None


def extract_date_from_balance_start(text: str) -> Optional[date]:
    """Extract date from BALANCE-START or BALANCES-START YYYY-MM-DD pattern."""
    match = re.search(r"BALANCES?-START\s+(\d{4}-\d{2}-\d{2})", text, re.IGNORECASE)
    if match:
        return parse_date(match.group(1))
    return None

