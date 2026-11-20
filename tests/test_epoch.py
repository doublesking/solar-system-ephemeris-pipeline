"""Unit tests for strict UTC epoch parsing and DE440s range validation."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from ephemeris_pipeline.epoch import (
    EpochFormatError,
    EpochOutOfRangeError,
    parse_utc_epoch,
)


class TestEpochParsing(unittest.TestCase):
    def test_date_only_format(self) -> None:
        dt = parse_utc_epoch("2026-11-21")
        self.assertEqual(dt, datetime(2026, 11, 21, 0, 0, 0, tzinfo=timezone.utc))

    def test_datetime_format(self) -> None:
        dt = parse_utc_epoch("2000-01-01T12:00:00")
        self.assertEqual(dt, datetime(2000, 1, 1, 12, 0, 0, tzinfo=timezone.utc))

    def test_coverage_boundaries(self) -> None:
        self.assertEqual(
            parse_utc_epoch("1849-12-26"),
            datetime(1849, 12, 26, 0, 0, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(
            parse_utc_epoch("2150-01-22T00:00:00"),
            datetime(2150, 1, 22, 0, 0, 0, tzinfo=timezone.utc),
        )

    def test_out_of_range_epochs_rejected(self) -> None:
        for epoch in ("1849-12-25", "1800-01-01", "2150-01-23", "2200-06-01T00:00:00"):
            with self.subTest(epoch=epoch):
                with self.assertRaises(EpochOutOfRangeError):
                    parse_utc_epoch(epoch)

    def test_invalid_formats_rejected(self) -> None:
        invalid_inputs = [
            "2026/11/21",
            "2026-11-21 12:00:00",
            "2026-11-21T12:00:00Z",
            "2026-11-21T12:00:00+00:00",
            "2026-11-21T12:00:00.500",
            "2026-02-30",
            "",
        ]
        for bad in invalid_inputs:
            with self.subTest(bad=bad):
                with self.assertRaises(EpochFormatError):
                    parse_utc_epoch(bad)

        with self.assertRaises(EpochFormatError):
            parse_utc_epoch(20261121)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
