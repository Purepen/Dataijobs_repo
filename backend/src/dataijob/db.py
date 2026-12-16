"""Alias kept for existing imports and `python -m` commands (Day 7R). New home: dataijob.core.db."""
import sys

from .core import db as _real

if __name__ == "__main__":
    raise SystemExit(_real.main(sys.argv))

sys.modules[__name__] = _real
