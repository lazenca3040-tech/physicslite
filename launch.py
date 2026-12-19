# SPDX-License-Identifier: MPL-2.0
"""One portable entry point. Exit 86 tells the Windows launcher to try another runtime."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def runtime():
    for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[variable] = "1"
    if sys.version_info < (3, 10) or sys.maxsize <= 2**32:
        return False
    try:
        import numpy as np
    except (ImportError, OSError, RuntimeError, AttributeError, ValueError):
        return False
    print("Python", sys.version.split()[0], "64 bit | NumPy", np.__version__, flush=True)
    return True


def check():
    import hashlib
    import unittest
    index = ROOT / "SHA256SUMS.txt"
    if index.exists():
        errors = []
        entries = index.read_text(encoding="utf-8").splitlines()
        for line in entries:
            digest, _, filename = line.partition("  ")
            file = (ROOT / filename).resolve()
            if (not file.is_relative_to(ROOT) or not file.is_file()
                    or digest != hashlib.sha256(file.read_bytes()).hexdigest()):
                errors.append(filename)
        if errors or not entries:
            print("Integrity check failed:", *errors, sep="\n")
            return 2
        print("Verified", len(entries), "SHA-256 entries.", flush=True)
    else:
        print("Source tree without a manifest; integrity not checked.", flush=True)

    suite = unittest.defaultTestLoader.discover(str(ROOT), pattern="test_*.py")
    if not suite.countTestCases():
        print("No tests found.")
        return 2
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() and not result.skipped else 1


if __name__ == "__main__":
    if not runtime():
        if not os.environ.get("PL_PROBE"):
            print("Requires 64-bit Python 3.10+ and NumPy. See README.md.", file=sys.stderr)
        sys.exit(86)
    if sys.argv[1:] == ["--check"]:
        sys.exit(check())
    from app import ASSETS, serve
    for name in {x[0] for x in ASSETS.values()} | {"bridge_knn.json"}:
        if not (ROOT / name).is_file():
            sys.exit("Missing " + name + ". Extract all files before starting.")
    serve()
