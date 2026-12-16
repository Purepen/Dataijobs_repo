"""Alias kept for existing imports and `python -m` commands (Day 7R). New home: dataijob.classify.rules."""
import sys

from .classify import rules as _real

sys.modules[__name__] = _real
