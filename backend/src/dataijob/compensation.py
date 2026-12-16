"""Alias kept for existing imports and `python -m` commands (Day 7R). New home: dataijob.normalise.salary."""
import sys

from .normalise import salary as _real

sys.modules[__name__] = _real
