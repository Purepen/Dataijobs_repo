"""Turning raw source fields into clean, comparable values: location, description, salary."""
from .description import ALLOWED_ATTRS, ALLOWED_TAGS, DROP_WITH_CONTENT, SNIPPET_MAX, clean_html, snippet  # noqa: F401
from .location import Location, location, resolve_country_hint  # noqa: F401
