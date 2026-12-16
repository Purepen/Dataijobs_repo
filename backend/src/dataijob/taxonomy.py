"""Alias kept for existing imports and `python -m` commands (Day 7R). New home: dataijob.core.taxonomy."""
import sys

from .core import taxonomy as _real

if __name__ == "__main__":
    raise SystemExit(_real.main())

sys.modules[__name__] = _real
