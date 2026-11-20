#!/usr/bin/env python3
"""Download and cache JPL DE440s SPICE kernel (de440s.bsp) into kernels/.

The downloaded kernel is intentionally excluded from Git via `.gitignore` and
fetched on demand in local development or CI environments.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import urllib.request
from pathlib import Path

DE440S_URL = (
    "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp"
)
DEFAULT_OUTPUT_DIR = Path("kernels")
DEFAULT_FILENAME = "de440s.bsp"
MIN_EXPECTED_BYTES = 20 * 1024 * 1024  # de440s.bsp is ~31-32 MB
SPK_MAGIC_PREFIX = b"DAF/SPK"


def verify_spk_file(path: Path) -> bool:
    """Verify that a cached file exists, has a plausible size, and has a DAF/SPK header."""
    if not path.is_file():
        return False
    if path.stat().st_size < MIN_EXPECTED_BYTES:
        return False
    with path.open("rb") as fh:
        header = fh.read(len(SPK_MAGIC_PREFIX))
    return header == SPK_MAGIC_PREFIX


def download_de440s(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    *,
    url: str = DE440S_URL,
    force: bool = False,
) -> Path:
    """Download ``de440s.bsp`` from NAIF into ``output_dir`` if not already cached."""
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / DEFAULT_FILENAME

    if not force and verify_spk_file(target):
        print(f"[kernels] Using cached {target} ({target.stat().st_size:,} bytes)")
        return target

    tmp_path = target.with_suffix(".bsp.part")
    print(f"[kernels] Downloading {url} -> {target} ...")
    try:
        with urllib.request.urlopen(url, timeout=120) as response, tmp_path.open("wb") as out:
            shutil.copyfileobj(response, out, length=1024 * 1024)
        if not verify_spk_file(tmp_path):
            raise RuntimeError(
                f"Downloaded file at {tmp_path} failed DAF/SPK header or size verification."
            )
        tmp_path.replace(target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise

    print(f"[kernels] Cached {target} ({target.stat().st_size:,} bytes)")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download and cache JPL DE440s SPICE kernel (de440s.bsp)."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Target cache directory (default: kernels/)",
    )
    parser.add_argument(
        "--url",
        default=DE440S_URL,
        help="Source URL for de440s.bsp",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download even if a valid cached kernel already exists.",
    )
    args = parser.parse_args(argv)
    download_de440s(output_dir=args.output_dir, url=args.url, force=args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
