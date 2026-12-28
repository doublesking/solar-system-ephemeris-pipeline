"""Unit tests for PykepBackend, SkyfieldBackend, and pykep -> Skyfield fallback."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from ephemeris_pipeline.backends.pykep_backend import PykepBackend
from ephemeris_pipeline.backends.skyfield_backend import SkyfieldBackend
from ephemeris_pipeline.factory import create_backend
from ephemeris_pipeline.interface import BodyState, EphemerisBackend


class _FakePykepPlanet:
    def __init__(self, target: str, observer: str, frame: str, abcorr: str) -> None:
        self.target = target
        self.observer = observer
        self.frame = frame
        self.abcorr = abcorr
        self.last_epoch: str | None = None

    def eph(self, epoch: str) -> tuple[list[float], list[float]]:
        self.last_epoch = epoch
        return (
            [1.495978707e11, 0.0, 0.0],
            [0.0, 29784.8, 0.0],
        )


class _FakePykepModule:
    def __init__(self) -> None:
        self.loaded_kernels: list[str] = []
        self.created_planets: list[_FakePykepPlanet] = []
        self.util = SimpleNamespace(load_spice_kernel=self._load_kernel)
        self.planet = SimpleNamespace(spice=self._make_planet)

    def _load_kernel(self, path: str) -> None:
        self.loaded_kernels.append(path)

    def _make_planet(
        self, target: str, observer: str, frame: str, abcorr: str
    ) -> _FakePykepPlanet:
        p = _FakePykepPlanet(target, observer, frame, abcorr)
        self.created_planets.append(p)
        return p

    @staticmethod
    def epoch_from_string(s: str) -> str:
        return f"EPOCH({s})"


class _FakeSkyfieldBody:
    def __init__(self, target_id: int) -> None:
        self.target_id = target_id
        self.last_t: tuple[int, ...] | None = None
        self.last_frame: object | None = None

    def at(self, t: tuple[int, ...]) -> "_FakeSkyfieldBody":
        self.last_t = t
        return self

    def frame_xyz_and_velocity(self, frame: object) -> tuple[SimpleNamespace, SimpleNamespace]:
        self.last_frame = frame
        pos = SimpleNamespace(m=np.array([7.785e11, -1.2e10, 3.4e9], dtype=np.float64))
        vel = SimpleNamespace(m_per_s=np.array([1000.0, 13070.0, -250.0], dtype=np.float64))
        return pos, vel


class TestBackendsAndFallback(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.fake_kernel_path = Path(self._tmpdir.name) / "de440s.bsp"
        self.fake_kernel_path.write_bytes(b"DAF/SPK fake kernel for unit test")

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_pykep_backend_contract_and_barycenter_mapping(self) -> None:
        fake_pk = _FakePykepModule()
        backend = PykepBackend(
            kernel_path=self.fake_kernel_path,
            _pykep_module=fake_pk,
        )
        self.assertIsInstance(backend, EphemerisBackend)
        self.assertEqual(fake_pk.loaded_kernels, [str(self.fake_kernel_path)])

        # Earth (399) -> kernel target "399"
        earth_state = backend.state("399", "2026-01-01")
        self.assertIsInstance(earth_state, BodyState)
        self.assertEqual(earth_state.position_m.shape, (3,))
        self.assertEqual(earth_state.velocity_ms.shape, (3,))
        self.assertEqual(earth_state.position_m.dtype, np.float64)
        self.assertEqual(earth_state.velocity_ms.dtype, np.float64)

        earth_planet = fake_pk.created_planets[0]
        self.assertEqual(earth_planet.target, "399")
        self.assertEqual(earth_planet.observer, "SSB")
        self.assertEqual(earth_planet.frame, "ECLIPJ2000")
        self.assertEqual(earth_planet.abcorr, "NONE")
        self.assertEqual(earth_planet.last_epoch, "EPOCH(2026-01-01 00:00:00)")

        # Jupiter (599) -> kernel barycenter target "5"
        backend.state("599", "2026-01-01T12:30:00")
        jupiter_planet = fake_pk.created_planets[1]
        self.assertEqual(jupiter_planet.target, "5")
        self.assertEqual(jupiter_planet.observer, "SSB")
        self.assertEqual(jupiter_planet.frame, "ECLIPJ2000")
        self.assertEqual(jupiter_planet.last_epoch, "EPOCH(2026-01-01 12:30:00)")

    def test_skyfield_backend_contract_and_barycenter_mapping(self) -> None:
        fake_bodies: dict[int, _FakeSkyfieldBody] = {}

        class _FakeKernel:
            def __getitem__(self, key: int) -> _FakeSkyfieldBody:
                if key not in fake_bodies:
                    fake_bodies[key] = _FakeSkyfieldBody(key)
                return fake_bodies[key]

        fake_ts = SimpleNamespace(utc=lambda y, m, d, H, M, S: (y, m, d, H, M, S))
        fake_frame = object()

        backend = SkyfieldBackend(
            kernel_path=self.fake_kernel_path,
            _kernel=_FakeKernel(),
            _timescale=fake_ts,
            _frame=fake_frame,
        )
        self.assertIsInstance(backend, EphemerisBackend)

        state = backend.state("599", "2026-06-15T06:00:00")
        self.assertIsInstance(state, BodyState)
        self.assertEqual(state.position_m.dtype, np.float64)
        self.assertEqual(state.velocity_ms.dtype, np.float64)
        self.assertEqual(state.position_m.shape, (3,))
        self.assertEqual(state.velocity_ms.shape, (3,))

        # Verified Jupiter ("599") resolved to barycenter 5 in de440s.bsp.
        self.assertIn(5, fake_bodies)
        self.assertEqual(fake_bodies[5].last_t, (2026, 6, 15, 6, 0, 0))
        self.assertIs(fake_bodies[5].last_frame, fake_frame)

    def test_factory_falls_back_from_pykep_to_skyfield(self) -> None:
        fake_sf_instance = mock.MagicMock(spec=EphemerisBackend)

        with (
            mock.patch(
                "ephemeris_pipeline.factory.PykepBackend",
                side_effect=ImportError("pykep not installed"),
            ) as mock_pykep,
            mock.patch(
                "ephemeris_pipeline.factory.SkyfieldBackend",
                return_value=fake_sf_instance,
            ) as mock_sf,
        ):
            backend = create_backend(kernel_path=self.fake_kernel_path)

        mock_pykep.assert_called_once_with(kernel_path=self.fake_kernel_path)
        mock_sf.assert_called_once_with(kernel_path=self.fake_kernel_path)
        self.assertIs(backend, fake_sf_instance)

    def test_incompatible_pykep_is_rejected_before_native_import(self) -> None:
        with (
            mock.patch("ephemeris_pipeline.backends.pykep_backend.metadata.version",
                       return_value="3.1.0"),
            mock.patch("ephemeris_pipeline.factory.SkyfieldBackend") as fallback,
        ):
            with self.assertRaisesRegex(RuntimeError, "2.x API"):
                create_backend(kernel_path=self.fake_kernel_path, allow_fallback=False)
            self.assertIs(create_backend(kernel_path=self.fake_kernel_path), fallback.return_value)
            fallback.assert_called_once_with(kernel_path=self.fake_kernel_path)

    def test_missing_kernel_raises_file_not_found(self) -> None:
        missing = Path(self._tmpdir.name) / "missing_de440s.bsp"
        with self.assertRaises(FileNotFoundError):
            PykepBackend(kernel_path=missing, _pykep_module=_FakePykepModule())
        with self.assertRaises(FileNotFoundError):
            SkyfieldBackend(kernel_path=missing)


if __name__ == "__main__":
    unittest.main()
