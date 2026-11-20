"""Integration tests against the real JPL DE440s SPICE kernel (kernels/de440s.bsp).

Runs automatically in CI after `scripts/download_kernels.py` caches de440s.bsp.
Skipped cleanly in offline local environments when de440s.bsp or skyfield/pykep
is not installed.
"""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

import numpy as np

from ephemeris_pipeline import BODY_NAIF_IDS, BodyState, create_backend

KERNEL_PATH = Path(__file__).resolve().parent.parent / "kernels" / "de440s.bsp"
HAS_BACKEND = (
    importlib.util.find_spec("pykep") is not None
    or importlib.util.find_spec("skyfield") is not None
)

AU_M = 1.495978707e11


@unittest.skipUnless(
    KERNEL_PATH.is_file() and HAS_BACKEND,
    "Requires cached kernels/de440s.bsp and either pykep or skyfield installed.",
)
class TestDE440sIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.backend = create_backend(kernel_path=KERNEL_PATH)

    def test_all_locked_bodies_return_valid_float64_states(self) -> None:
        for name, naif_id in BODY_NAIF_IDS.items():
            with self.subTest(body=name, naif_id=naif_id):
                st = self.backend.state(naif_id, "2026-01-01T00:00:00")
                self.assertIsInstance(st, BodyState)
                self.assertEqual(st.position_m.shape, (3,))
                self.assertEqual(st.velocity_ms.shape, (3,))
                self.assertEqual(st.position_m.dtype, np.float64)
                self.assertEqual(st.velocity_ms.dtype, np.float64)

    def test_earth_sun_distance_and_orbital_speed_physical_sanity(self) -> None:
        sun = self.backend.state("10", "2000-01-01T12:00:00")
        earth = self.backend.state("399", "2000-01-01T12:00:00")

        rel_pos_m = earth.position_m - sun.position_m
        rel_vel_ms = earth.velocity_ms - sun.velocity_ms

        dist_au = float(np.linalg.norm(rel_pos_m)) / AU_M
        speed_kms = float(np.linalg.norm(rel_vel_ms)) / 1000.0

        # Earth at J2000 (near perihelion): ~0.983 AU, ~30.3 km/s
        self.assertGreater(dist_au, 0.97)
        self.assertLess(dist_au, 1.03)
        self.assertGreater(speed_kms, 29.0)
        self.assertLess(speed_kms, 31.0)

        # In ECLIPJ2000, Earth's z-coordinate relative to Sun is very close to 0.
        self.assertLess(abs(float(rel_pos_m[2])) / AU_M, 1e-3)

    def test_moon_earth_distance_physical_sanity(self) -> None:
        earth = self.backend.state("399", "2026-01-01")
        moon = self.backend.state("301", "2026-01-01")

        dist_km = float(np.linalg.norm(moon.position_m - earth.position_m)) / 1000.0
        # Lunar distance lies between ~356,000 km and ~407,000 km.
        self.assertGreater(dist_km, 350_000.0)
        self.assertLess(dist_km, 415_000.0)


if __name__ == "__main__":
    unittest.main()
