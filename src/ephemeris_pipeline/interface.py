"""Locked interface contract for Workstream A (Planets & Moon Ephemeris Pipeline).

Coordinator-locked contract:
- ``BodyState`` with ``position_m: np.ndarray`` and ``velocity_ms: np.ndarray``,
  both 3-element ``np.float64`` vectors in ECLIPJ2000 relative to SSB.
- ``EphemerisBackend`` abstract base class with method signature:
  ``state(self, naif_id: str, epoch_utc: str) -> BodyState``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np

from .constants import SUPPORTED_NAIF_IDS


@dataclass(frozen=True)
class BodyState:
    """State vector of a celestial body in ECLIPJ2000 relative to SSB.

    Attributes
    ----------
    position_m:
        3D Cartesian position vector ``[x, y, z]`` in meters (``float64``).
    velocity_ms:
        3D Cartesian velocity vector ``[vx, vy, vz]`` in meters/second (``float64``).
    """

    position_m: np.ndarray
    velocity_ms: np.ndarray

    def __post_init__(self) -> None:
        pos = np.asarray(self.position_m, dtype=np.float64)
        vel = np.asarray(self.velocity_ms, dtype=np.float64)

        if pos.shape != (3,):
            raise ValueError(
                f"position_m must have shape (3,), got {pos.shape}"
            )
        if vel.shape != (3,):
            raise ValueError(
                f"velocity_ms must have shape (3,), got {vel.shape}"
            )
        if not np.all(np.isfinite(pos)):
            raise ValueError("position_m must contain only finite float64 values")
        if not np.all(np.isfinite(vel)):
            raise ValueError("velocity_ms must contain only finite float64 values")

        # Keep immutable views so callers cannot mutate cached vectors in place.
        pos = pos.copy()
        vel = vel.copy()
        pos.setflags(write=False)
        vel.setflags(write=False)

        object.__setattr__(self, "position_m", pos)
        object.__setattr__(self, "velocity_ms", vel)


def validate_naif_id(naif_id: str) -> str:
    """Validate that ``naif_id`` is a string in the locked planet/moon ID table."""
    if not isinstance(naif_id, str):
        raise TypeError(
            f"naif_id must be a str (e.g. '399'), got {type(naif_id).__name__}"
        )
    normalized = naif_id.strip()
    if normalized not in SUPPORTED_NAIF_IDS:
        raise ValueError(
            f"Unsupported naif_id {naif_id!r}. Allowed NAIF IDs: "
            f"{sorted(SUPPORTED_NAIF_IDS, key=int)}"
        )
    return normalized


class EphemerisBackend(ABC):
    """Abstract base class for planetary and lunar ephemeris backends."""

    @abstractmethod
    def state(self, naif_id: str, epoch_utc: str) -> BodyState:
        """Compute a body's ECLIPJ2000 state vector relative to SSB.

        Parameters
        ----------
        naif_id:
            Locked NAIF ID string (e.g., ``"10"``, ``"399"``, ``"301"``, ``"599"``).
        epoch_utc:
            UTC epoch string formatted as ``"YYYY-MM-DD"`` or
            ``"YYYY-MM-DDTHH:MM:SS"``.

        Returns
        -------
        BodyState
            Position in meters and velocity in meters/second (both 3D ``float64``)
            in the ``ECLIPJ2000`` frame with origin ``SSB``.
        """
