"""HTTP for job sources: one shared TLS context, retries, 429 / Retry-After handling."""
from __future__ import annotations

import ssl
import time

import certifi
import requests
from requests.adapters import HTTPAdapter

from ..core import config
from .types import FetchError, _NotFound


TIMEOUT_S = 30

RETRIES = 3

# One TLS context, CA bundle loaded ONCE. By default every new connection re-ran load_verify_locations, measured at
# ~1.7 s CPU each on this machine (2026-12-16 profile): subdomain ATS (Teamtailor, Recruitee, Personio) need a new
# connection per company, so one not-found candidate took 52 s. Verification is unchanged (CERT_REQUIRED + hostname).
_TLS = ssl.create_default_context(cafile=certifi.where())

class _SharedTLSAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        kwargs["ssl_context"] = _TLS
        return super().init_poolmanager(*args, **kwargs)

    def proxy_manager_for(self, *args, **kwargs):
        kwargs["ssl_context"] = _TLS
        return super().proxy_manager_for(*args, **kwargs)

    def cert_verify(self, conn, url, verify, cert):
        super().cert_verify(conn, url, verify, cert)
        if verify is True:                      # CA already in _TLS; stop urllib3 reloading it per connection
            conn.ca_certs = None
            conn.ca_cert_dir = None

def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = config.user_agent()
    adapter = _SharedTLSAdapter(pool_connections=64, pool_maxsize=16)
    s.mount("https://", adapter)
    return s

RETRIES_429 = 5                 # rate limits get more patience than other errors (Workable: 30 x 429 on 2026-12-16)

MAX_RETRY_AFTER_S = 30

DNS_RETRY_WAITS = (3, 6, 12)    # seconds; Windows getaddrinfo [Errno 11002] = TEMPORARY failure ("try again")


def is_dns_failure(exc: Exception) -> bool:
    """Name resolution failed. On this machine it is mostly transient under load (2026-12-17: 100+ list probes failed
    with 11002 on teamtailor/recruitee subdomains that resolve fine one at a time)."""
    text = repr(exc)
    return "NameResolutionError" in text or "getaddrinfo failed" in text or "Failed to resolve" in text


def get_resolving(s, url: str, **kw):
    """session.get that retries temporary DNS failures with back-off; other errors propagate unchanged."""
    for wait in (*DNS_RETRY_WAITS, None):
        try:
            return s.get(url, **kw)
        except requests.ConnectionError as e:
            if wait is None or not is_dns_failure(e):
                raise
            time.sleep(wait)


def _get(s, url: str, *, allow_redirects: bool = True):
    """200 -> response; 404 -> _NotFound; 429 -> wait Retry-After (capped) and retry; else retried, then FetchError."""
    last, attempt, limited = None, 0, 0
    while True:
        try:
            r = get_resolving(s, url, timeout=TIMEOUT_S, allow_redirects=allow_redirects)
        except requests.RequestException as e:
            last, wait = f"{type(e).__name__}: {e}", 1.5 * (attempt + 1)
        else:
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                raise _NotFound(url)
            last = f"HTTP {r.status_code}"
            if r.status_code == 429 and limited < RETRIES_429:
                limited += 1
                ra = r.headers.get("Retry-After", "")
                given = float(ra) if ra.replace(".", "", 1).isdigit() else 0.0
                # "Retry-After: 0" from Workable while it kept refusing (2026-12-16) means "back off", not "now"
                wait = min(given if given > 0 else 5.0 * limited, MAX_RETRY_AFTER_S)
                time.sleep(wait)
                continue
            wait = 1.5 * (attempt + 1)
        attempt += 1
        if attempt >= RETRIES:
            raise FetchError(f"{url}: {last}")
        time.sleep(wait)

def _json(r):
    try:
        return r.json()
    except ValueError as e:
        raise FetchError(f"{r.url}: body is not JSON ({e})")
