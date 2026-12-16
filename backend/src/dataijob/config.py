"""Alias kept for existing imports and `python -m` commands (Day 7R). New home: dataijob.core.config."""
import sys

from .core import config as _real

sys.modules[__name__] = _real
