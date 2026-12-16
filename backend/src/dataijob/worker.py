"""Alias kept for existing imports and `python -m` commands (Day 7R). New home: dataijob.pipeline.worker."""
import sys

from .pipeline import worker as _real

if __name__ == "__main__":
    raise SystemExit(_real.main())

sys.modules[__name__] = _real
