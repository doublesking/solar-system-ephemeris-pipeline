"""Primary ephemeris backend using pykep's SPICE interface.

Per Coordinator specification, ``pykep`` is attempted as the primary backend.
If ``pykep`` is unavailable or compiled without SPICE support in the runtime
or CI environment, :func:`ephemeris_pipeline.factory.create_backend` falls
back automatically to :class:`~ephemeris_pipeline.backends.skyfield_backend.SkyfieldBackend`
with the exact same :class:`~ephemeris_pipeline.interface.EphemerisBackend`
contract.
"""

from __future__ import annotations

from importlib import metadata
from pathlib import Path
from typing import Any, Dict

import numpy as np

from ..constants import (
    COORDINATE_FRAME,
    DE440S_BARYCENTER_KERNEL_IDS,
    DEFAULT_KERNEL_DIR,
    DEFAULT_KERNEL_FILENAME,
    ORIGIN,
)
from ..epoch import parse_utc_epoch
from ..interface import BodyState, EphemerisBackend, validate_naif_id


class PykepBackend(EphemerisBackend):
    """JPL DE440s ephemeris backend backed by ``pykep`` SPICE bindings.

    Returns geometric state vectors in ``ECLIPJ2000`` relative to ``SSB``
    in SI units (meters and meters/second).
    """

    def __init__(
        self,
        kernel_path: str | Path | None = None,
        *,
        _pykep_module: Any | None = None,
    ) -> None:
        if kernel_path is None:
            kernel_path = Path(DEFAULT_KERNEL_DIR) / DEFAULT_KERNEL_FILENAME
        self._kernel_path = Path(kernel_path)

        if not self._kernel_path.is_file():
            raise FileNotFoundError(
                f"SPICE kernel not found at {self._kernel_path}. "
                "Run `python scripts/download_kernels.py` to fetch de440s.bsp."
            )

        if _pykep_module is not None:
            pk = _pykep_module
        else:
            try:
                # Avoid loading incompatible native extensions. PyKEP 3 uses
                # utils/udpla instead of the legacy util/planet.spice API.
                try:
                    version = metadata.version("pykep")
                except metadata.PackageNotFoundError:
                    # Some conda installations have no distribution metadata.
                    version = None
                if version and version.split(".")[0] != "2":
                    raise RuntimeError(f"PyKEP {version} lacks the required 2.x API")
                import pykep as pk  # type: ignore[import-not-found]
            except ImportError as exc:
                raise ImportError(
                    "pykep is not installed in this Python environment."
                ) from exc

        if not hasattr(pk, "util") or not hasattr(pk.util, "load_spice_kernel"):
            raise RuntimeError(
                "Installed pykep build does not expose SPICE kernel loading "
                "(pykep.util.load_spice_kernel is unavailable)."
            )
        if not hasattr(pk, "planet") or not hasattr(pk.planet, "spice"):
            raise RuntimeError(
                "Installed pykep build does not expose pykep.planet.spice."
            )

        self._pk = pk
        self._pk.util.load_spice_kernel(str(self._kernel_path))
        self._planets: Dict[str, Any] = {}

    @property
    def kernel_path(self) -> Path:
        """Path to the loaded DE440s SPICE kernel file."""
        return self._kernel_path

    def _get_planet(self, naif_id: str) -> Any:
        if naif_id not in self._planets:
            # Explicit barycenter comment (Coordinator requirement):
            # For Mars ("499"), Jupiter ("599"), Saturn ("699"), Uranus ("799"),
            # and Neptune ("899"), de440s.bsp only provides planetary system
            # barycenter segments (4, 5, 6, 7, 8) rather than planet-center or
            # satellite segments. Using the planetary system barycenter ID here
            # is intentional because the simulator renders planetary orbits around
            # SSB, not satellite positions relative to their parent planet.
            kernel_target_id = str(DE440S_BARYCENTER_KERNEL_IDS[naif_id])
            self._planets[naif_id] = self._pk.planet.spice(
                kernel_target_id,
                ORIGIN,            # "SSB" (Solar System Barycenter)
                COORDINATE_FRAME,  # "ECLIPJ2000"
                "NONE",            # Geometric state (no light-time aberration)
            )
        return self._planets[naif_id]

    def state(self, naif_id: str, epoch_utc: str) -> BodyState:
        """Return ECLIPJ2000 state vector relative to SSB in (m, m/s)."""
        normalized_id = validate_naif_id(naif_id)
        dt = parse_utc_epoch(epoch_utc)

        pk_epoch = self._pk.epoch_from_string(dt.strftime("%Y-%m-%d %H:%M:%S"))
        planet = self._get_planet(normalized_id)
        r_m, v_ms = planet.eph(pk_epoch)

        return BodyState(
            position_m=np.asarray(r_m, dtype=np.float64),
            velocity_ms=np.asarray(v_ms, dtype=np.float64),
        )
