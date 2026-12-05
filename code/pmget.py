"""Minimal JSON GET with retries, used by the Polymarket collectors (standard library only)."""
import json, time, urllib.request


def get(u, tries=3):
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            err = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"bad response {u} :: {err}")
