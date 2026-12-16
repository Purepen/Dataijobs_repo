"""Alias kept for existing imports and `python -m` commands (Day 7R). New home: dataijob.core.dates."""
import sys

from .core import dates as _real

sys.modules[__name__] = _real
