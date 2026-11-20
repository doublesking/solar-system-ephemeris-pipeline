"""Backend factory enforcing pykep-first with transparent Skyfield fallback."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal

from .backends.pykep_backend import PykepBackend
from .backends.skyfield_backend import SkyfieldBackend
from .interface import EphemerisBackend

logger = logging.getLogger(__name__)


def create_backend(
    kernel_path: str | Path | None = None,
    *,
    prefer: Literal["pykep", "skyfield"] = "pykep",
    allow_fallback: bool = True,
) -> EphemerisBackend:
    """Instantiate an :class:`EphemerisBackend` honoring pykep-first priority.

    Parameters
    ----------
    kernel_path:
        Path to ``de440s.bsp``. Defaults to ``kernels/de440s.bsp``.
    prefer:
        Preferred backend (``"pykep"`` by default per Coordinator lock).
    allow_fallback:
        When ``True`` (default) and ``prefer == "pykep"``, transparently fall
        back to :class:`SkyfieldBackend` if ``pykep`` cannot be imported or
        lacks SPICE support.

    Returns
    -------
    EphemerisBackend
        Initialized backend conforming to the locked interface contract.
    """
    if prefer == "skyfield":
        return SkyfieldBackend(kernel_path=kernel_path)

    if prefer != "pykep":
        raise ValueError(f"Unsupported backend preference: {prefer!r}")

    try:
        return PykepBackend(kernel_path=kernel_path)
    except (ImportError, RuntimeError) as exc:
        if not allow_fallback:
            raise
        logger.warning(
            "pykep backend unavailable (%s); falling back to SkyfieldBackend "
            "with identical EphemerisBackend interface.",
            exc,
        )
        return SkyfieldBackend(kernel_path=kernel_path)
