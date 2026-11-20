"""Strict UTC epoch parsing and DE440s coverage validation.

Accepted UTC string formats (Coordinator-locked):
- "YYYY-MM-DD" (interpreted as 00:00:00 UTC)
- "YYYY-MM-DDTHH:MM:SS" (UTC)
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from .constants import DE440S_MAX_UTC, DE440S_MIN_UTC

_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")


class EpochFormatError(ValueError):
    """Raised when an epoch string does not match the locked UTC formats."""


class EpochOutOfRangeError(ValueError):
    """Raised when a UTC epoch falls outside DE440s coverage (1849–2150)."""


def parse_utc_epoch(epoch_utc: str, *, validate_de440s_range: bool = True) -> datetime:
    """Parse a locked-format UTC epoch string into a timezone-aware UTC datetime.

    Parameters
    ----------
    epoch_utc:
        UTC string strictly formatted as ``"YYYY-MM-DD"`` or
        ``"YYYY-MM-DDTHH:MM:SS"``.
    validate_de440s_range:
        When ``True`` (default), verify that the parsed timestamp lies within
        the JPL DE440s coverage window (1849-12-26 to 2150-01-22 UTC).

    Returns
    -------
    datetime
        Timezone-aware ``datetime`` in UTC.
    """
    if not isinstance(epoch_utc, str):
        raise EpochFormatError(
            f"epoch_utc must be a str, got {type(epoch_utc).__name__}"
        )

    if _DATE_ONLY_RE.match(epoch_utc):
        fmt = "%Y-%m-%d"
    elif _DATETIME_RE.match(epoch_utc):
        fmt = "%Y-%m-%dT%H:%M:%S"
    else:
        raise EpochFormatError(
            f"Invalid epoch_utc {epoch_utc!r}. Expected 'YYYY-MM-DD' or "
            "'YYYY-MM-DDTHH:MM:SS' (UTC)."
        )

    try:
        dt = datetime.strptime(epoch_utc, fmt).replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise EpochFormatError(
            f"Invalid calendar date/time in epoch_utc {epoch_utc!r}: {exc}"
        ) from exc

    if validate_de440s_range and not (DE440S_MIN_UTC <= dt <= DE440S_MAX_UTC):
        raise EpochOutOfRangeError(
            f"Epoch {epoch_utc!r} is outside DE440s coverage "
            f"[{DE440S_MIN_UTC.strftime('%Y-%m-%dT%H:%M:%S')}, "
            f"{DE440S_MAX_UTC.strftime('%Y-%m-%dT%H:%M:%S')}] UTC."
        )

    return dt
