"""Dataijob backend: job ingestion pipeline and public API.

Packages: core (config, db, dates, taxonomy), sources (ATS and aggregator fetchers), normalise (location, description,
salary), classify (rules + Claude), pipeline (run, store, expire, worker), discovery (finding company boards), api.
"""
