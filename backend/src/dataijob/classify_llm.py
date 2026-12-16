"""Alias kept for existing imports and `python -m` commands (Day 7R). New home: dataijob.classify.llm."""
import sys

from .classify import llm as _real

sys.modules[__name__] = _real
