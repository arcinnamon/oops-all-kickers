"""HTTP with retries, on the standard library only."""

import json
import time
import urllib.error
import urllib.request

BACKOFF = (2, 8, 30)
TIMEOUT = 60


def request(url, *, method="GET", headers=None, body=None, sleep=time.sleep):
    """Returns the response body as text. Retries network errors, 429 and 5xx
    with backoff; other HTTP errors raise at once (a bad key should fail fast)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for attempt in range(len(BACKOFF) + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return resp.read().decode()
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500 or attempt == len(BACKOFF):
                detail = e.read().decode(errors="replace")[:500]
                raise RuntimeError(f"{method} {url.split('?')[0]} failed: HTTP {e.code} {detail}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == len(BACKOFF):
                raise
        sleep(BACKOFF[attempt])
