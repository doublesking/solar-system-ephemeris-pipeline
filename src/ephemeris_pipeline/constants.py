"""Coordinator-locked constants for Workstream A (Planets & Moon Ephemeris Pipeline).

WARNING (Human Gatekeeper Contract):
The coordinate frame, origin, physical units, and public NAIF ID mapping defined in
this module are locked by the Coordinator and MUST NOT be altered.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict

# ---------------------------------------------------------------------------
# Locked Reference Frame & Units (DO NOT MODIFY)
# ---------------------------------------------------------------------------
COORDINATE_FRAME: str = "ECLIPJ2000"
ORIGIN: str = "SSB"  # Solar System Barycenter (NAIF ID 0)
ORIGIN_NAIF_ID: str = "0"

POSITION_UNIT: str = "m"
VELOCITY_UNIT: str = "m/s"

# ---------------------------------------------------------------------------
# Locked Ephemeris Kernel Metadata
# ---------------------------------------------------------------------------
DEFAULT_KERNEL_FILENAME: str = "de440s.bsp"
DEFAULT_KERNEL_DIR: str = "kernels"
DE440S_NAIF_URL: str = (
    "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp"
)

# DE440s SPICE kernel coverage window (1849–2150).
# Exact DE440s coverage: 1849-12-26T00:00:00 to 2150-01-22T00:00:00 UTC.
DE440S_MIN_UTC: datetime = datetime(1849, 12, 26, 0, 0, 0, tzinfo=timezone.utc)
DE440S_MAX_UTC: datetime = datetime(2150, 1, 22, 0, 0, 0, tzinfo=timezone.utc)

# ---------------------------------------------------------------------------
# Locked Public NAIF ID Mapping (DO NOT MODIFY)
# ---------------------------------------------------------------------------
BODY_NAIF_IDS: Dict[str, str] = {
    "sun": "10",
    "mercury": "199",
    "venus": "299",
    "earth": "399",
    "moon": "301",
    "mars": "499",
    "jupiter": "599",
    "saturn": "699",
    "uranus": "799",
    "neptune": "899",
}

NAIF_ID_TO_BODY_NAME: Dict[str, str] = {v: k for k, v in BODY_NAIF_IDS.items()}

SUPPORTED_NAIF_IDS: frozenset[str] = frozenset(BODY_NAIF_IDS.values())

# ---------------------------------------------------------------------------
# Internal DE440s Segment Resolution (Barycenter Mapping with Explicit Note)
# ---------------------------------------------------------------------------
# IMPORTANT — EXPLICIT BARYCENTER EXPLANATION (Required by Coordinator):
# The public API strictly accepts the locked planet/body NAIF IDs above
# ("10", "199", "299", "399", "301", "499", "599", "699", "799", "899").
#
# However, JPL's de440s.bsp SPK kernel contains 14 segments:
#   - Direct body segments for: Sun (10), Mercury (199), Venus (299),
#     Earth (399), and Moon (301).
#   - Planetary system barycenter segments ONLY for Mars (4), Jupiter (5),
#     Saturn (6), Uranus (7), and Neptune (8) — individual planet centers
#     (499, 599, 699, 799, 899) and planetary satellites are NOT stored in
#     de440s.bsp.
#
# Therefore, when querying de440s.bsp for Mars (499), Jupiter (599),
# Saturn (699), Uranus (799), or Neptune (899), this pipeline resolves the
# kernel lookup to the corresponding planetary system barycenter ID
# (4, 5, 6, 7, 8 respectively). This is intentional because the simulator
# renders planetary orbits around the Solar System Barycenter (SSB), NOT
# natural satellite positions relative to their parent planet.
DE440S_BARYCENTER_KERNEL_IDS: Dict[str, int] = {
    # Body center segments present directly in de440s.bsp:
    "10": 10,    # Sun
    "199": 199,  # Mercury
    "299": 299,  # Venus
    "399": 399,  # Earth
    "301": 301,  # Moon
    # Planetary system barycenter IDs used in de440s.bsp (see comment above):
    "499": 4,    # Mars -> Mars Barycenter (4) in de440s.bsp
    "599": 5,    # Jupiter -> Jupiter Barycenter (5) in de440s.bsp
    "699": 6,    # Saturn -> Saturn Barycenter (6) in de440s.bsp
    "799": 7,    # Uranus -> Uranus Barycenter (7) in de440s.bsp
    "899": 8,    # Neptune -> Neptune Barycenter (8) in de440s.bsp
}
