"""Fallback ephemeris backend using Skyfield (jplephem) with local de440s.bsp.

Implements the exact same :class:`~ephemeris_pipeline.interface.EphemerisBackend`
contract as :class:`~ephemeris_pipeline.backends.pykep_backend.PykepBackend`:
- Kernel: local ``kernels/de440s.bsp`` (1849–2150)
- Frame: ``ECLIPJ2000`` (``skyfield.framelib.ecliptic_J2000_frame``)
- Origin: ``SSB`` (Solar System Barycenter, NAIF ID 0)
- Units: meters (``m``) and meters/second (``m/s``), 3D ``float64``
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ..constants import (
    DE440S_BARYCENTER_KERNEL_IDS,
    DEFAULT_KERNEL_DIR,
    DEFAULT_KERNEL_FILENAME,
)
from ..epoch import parse_utc_epoch
from ..interface import BodyState, EphemerisBackend, validate_naif_id


class SkyfieldBackend(EphemerisBackend):
    """JPL DE440s ephemeris backend powered by ``skyfield``."""

    def __init__(
        self,
        kernel_path: str | Path | None = None,
        *,
        _kernel: Any | None = None,
        _timescale: Any | None = None,
        _frame: Any | None = None,
    ) -> None:
        if kernel_path is None:
            kernel_path = Path(DEFAULT_KERNEL_DIR) / DEFAULT_KERNEL_FILENAME
        self._kernel_path = Path(kernel_path)

        if _kernel is not None and _timescale is not None and _frame is not None:
            self._kernel = _kernel
            self._ts = _timescale
            self._frame = _frame
            return

        if not self._kernel_path.is_file():
            raise FileNotFoundError(
                f"SPICE kernel not found at {self._kernel_path}. "
                "Run `python scripts/download_kernels.py` to fetch de440s.bsp."
            )

        try:
            from skyfield.api import load as sf_load  # type: ignore[import-not-found]
            from skyfield.framelib import (  # type: ignore[import-not-found]
                ecliptic_J2000_frame,
            )
            from skyfield.jpllib import SpiceKernel  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ImportError(
                "skyfield is not installed. Install with `pip install skyfield`."
            ) from exc

        # Use built-in timescale tables so execution works fully offline in CI.
        self._ts = sf_load.timescale(builtin=True)
        self._kernel = SpiceKernel(str(self._kernel_path))
        # Locked frame: ECLIPJ2000 (mean ecliptic and equinox at J2000),
        # NOT ecliptic_frame (true ecliptic of date).
        self._frame = ecliptic_J2000_frame

    @property
    def kernel_path(self) -> Path:
        """Path to the loaded DE440s SPICE kernel file."""
        return self._kernel_path

    def state(self, naif_id: str, epoch_utc: str) -> BodyState:
        """Return ECLIPJ2000 state vector relative to SSB in (m, m/s)."""
        normalized_id = validate_naif_id(naif_id)
        dt = parse_utc_epoch(epoch_utc)

        t = self._ts.utc(
            dt.year,
            dt.month,
            dt.day,
            dt.hour,
            dt.minute,
            dt.second,
        )

        # Explicit barycenter comment (Coordinator requirement):
        # For Mars ("499"), Jupiter ("599"), Saturn ("699"), Uranus ("799"),
        # and Neptune ("899"), de440s.bsp only contains planetary system
        # barycenter segments (4, 5, 6, 7, 8) rather than planet-center or
        # satellite segments. Querying the planetary system barycenter ID here
        # is intentional because the simulator renders planetary orbits around
        # SSB, not satellite positions relative to their parent planet.
        kernel_target_id = DE440S_BARYCENTER_KERNEL_IDS[normalized_id]

        # SpiceKernel[target].at(t) returns a Barycentric position (origin = SSB,
        # NAIF ID 0) in ICRS; frame_xyz_and_velocity(ecliptic_J2000_frame) rotates
        # both position and velocity into ECLIPJ2000.
        barycentric = self._kernel[kernel_target_id].at(t)
        pos_xyz, vel_xyz = barycentric.frame_xyz_and_velocity(self._frame)

        return BodyState(
            position_m=np.asarray(pos_xyz.m, dtype=np.float64),
            velocity_ms=np.asarray(vel_xyz.m_per_s, dtype=np.float64),
        )
