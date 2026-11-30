"""Shared HTTP session with retries and a polite delay between requests."""
import time

import requests

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)

_session = requests.Session()
_session.headers.update({"User-Agent": UA, "Accept-Language": "pl-PL,pl;q=0.9,en;q=0.8"})
_last = [0.0]
DELAY = 0.4  # seconds between requests


def _wait():
    gap = time.time() - _last[0]
    if gap < DELAY:
        time.sleep(DELAY - gap)
    _last[0] = time.time()


def request(method, url, retries=2, **kw):
    kw.setdefault("timeout", 30)
    for attempt in range(retries + 1):
        _wait()
        try:
            r = _session.request(method, url, **kw)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            return r
        except requests.RequestException:
            if attempt == retries:
                raise
            time.sleep(2 * (attempt + 1))


def get_text(url, **kw):
    r = request("GET", url, **kw)
    r.raise_for_status()
    return r.text


def get_json(url, **kw):
    r = request("GET", url, **kw)
    r.raise_for_status()
    return r.json()


def post_json(url, payload, **kw):
    r = request("POST", url, json=payload, **kw)
    r.raise_for_status()
    return r.json()
