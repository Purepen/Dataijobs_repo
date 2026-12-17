"""Aggregator feeds (PLAN 8.2). Only sources whose terms were reviewed and ALLOW display are here
(backend/data/aggregator_terms.md). Every aggregator job is stored with content_policy "snippet" (D10)."""
from __future__ import annotations

from .himalayas import himalayas
from .remoteok import remoteok

AGGREGATORS = {"himalayas": himalayas, "remoteok": remoteok}
