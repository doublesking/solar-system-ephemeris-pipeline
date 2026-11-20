"""Human-gatekeeper contract tests for Workstream A.

Verifies that Coordinator-locked conventions (coordinate frame, origin, units,
NAIF ID mapping, EphemerisBackend ABC signature, BodyState dtype/shape, and
kernel .gitignore policy) have not been modified.
"""

from __future__ import annotations

import inspect
import unittest
from abc import ABC
from pathlib import Path

import numpy as np

from ephemeris_pipeline.constants import (
    BODY_NAIF_IDS,
    COORDINATE_FRAME,
    DE440S_BARYCENTER_KERNEL_IDS,
    ORIGIN,
    ORIGIN_NAIF_ID,
    POSITION_UNIT,
    SUPPORTED_NAIF_IDS,
    VELOCITY_UNIT,
)
from ephemeris_pipeline.interface import BodyState, EphemerisBackend, validate_naif_id

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestCoordinatorLockedContract(unittest.TestCase):
    """Gatekeeper checks that fail immediately if locked specs drift."""

    def test_coordinate_frame_and_origin_locked(self) -> None:
        self.assertEqual(COORDINATE_FRAME, "ECLIPJ2000")
        self.assertEqual(ORIGIN, "SSB")
        self.assertEqual(ORIGIN_NAIF_ID, "0")

    def test_units_locked(self) -> None:
        self.assertEqual(POSITION_UNIT, "m")
        self.assertEqual(VELOCITY_UNIT, "m/s")

    def test_naif_id_mapping_locked(self) -> None:
        expected = {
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
        self.assertEqual(BODY_NAIF_IDS, expected)
        self.assertEqual(SUPPORTED_NAIF_IDS, frozenset(expected.values()))

    def test_de440s_barycenter_resolution_covers_all_locked_ids(self) -> None:
        self.assertEqual(
            set(DE440S_BARYCENTER_KERNEL_IDS.keys()),
            set(BODY_NAIF_IDS.values()),
        )
        # Inner bodies + Sun + Moon map directly to their body segment IDs.
        self.assertEqual(DE440S_BARYCENTER_KERNEL_IDS["10"], 10)
        self.assertEqual(DE440S_BARYCENTER_KERNEL_IDS["199"], 199)
        self.assertEqual(DE440S_BARYCENTER_KERNEL_IDS["299"], 299)
        self.assertEqual(DE440S_BARYCENTER_KERNEL_IDS["399"], 399)
        self.assertEqual(DE440S_BARYCENTER_KERNEL_IDS["301"], 301)
        # Mars & outer planets resolve to planetary system barycenter IDs in de440s.bsp.
        self.assertEqual(DE440S_BARYCENTER_KERNEL_IDS["499"], 4)
        self.assertEqual(DE440S_BARYCENTER_KERNEL_IDS["599"], 5)
        self.assertEqual(DE440S_BARYCENTER_KERNEL_IDS["699"], 6)
        self.assertEqual(DE440S_BARYCENTER_KERNEL_IDS["799"], 7)
        self.assertEqual(DE440S_BARYCENTER_KERNEL_IDS["899"], 8)

    def test_ephemeris_backend_abc_and_signature(self) -> None:
        self.assertTrue(issubclass(EphemerisBackend, ABC))
        self.assertIn("state", EphemerisBackend.__abstractmethods__)

        sig = inspect.signature(EphemerisBackend.state)
        params = list(sig.parameters.keys())
        self.assertEqual(params, ["self", "naif_id", "epoch_utc"])

        with self.assertRaises(TypeError):
            EphemerisBackend()  # type: ignore[abstract]

    def test_body_state_contract(self) -> None:
        st = BodyState(
            position_m=np.array([1, 2, 3], dtype=np.int64),
            velocity_ms=np.array([4.0, 5.0, 6.0], dtype=np.float32),
        )
        self.assertEqual(st.position_m.shape, (3,))
        self.assertEqual(st.velocity_ms.shape, (3,))
        self.assertEqual(st.position_m.dtype, np.float64)
        self.assertEqual(st.velocity_ms.dtype, np.float64)

        with self.assertRaises(ValueError):
            BodyState(
                position_m=np.array([1.0, 2.0]),
                velocity_ms=np.array([1.0, 2.0, 3.0]),
            )
        with self.assertRaises(ValueError):
            BodyState(
                position_m=np.array([np.nan, 0.0, 0.0]),
                velocity_ms=np.array([0.0, 0.0, 0.0]),
            )

    def test_validate_naif_id_rejects_unknown_or_non_string(self) -> None:
        for naif_id in BODY_NAIF_IDS.values():
            self.assertEqual(validate_naif_id(naif_id), naif_id)

        with self.assertRaises(TypeError):
            validate_naif_id(399)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            validate_naif_id("5")  # Public contract requires "599", not raw "5"
        with self.assertRaises(ValueError):
            validate_naif_id("999")

    def test_gitignore_excludes_kernels_directory(self) -> None:
        gitignore_path = REPO_ROOT / ".gitignore"
        self.assertTrue(gitignore_path.is_file(), ".gitignore must exist")
        lines = [
            line.strip()
            for line in gitignore_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertIn("kernels/", lines)


if __name__ == "__main__":
    unittest.main()
