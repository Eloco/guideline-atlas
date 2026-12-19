#!/usr/bin/env python3
"""Reachability check for the links this repo publishes.

    python3 scripts/check_links.py                 # all rows in data/index.json
    python3 scripts/check_links.py --limit 30      # smoke test
    python3 scripts/check_links.py --only pubmed   # one source family
    python3 scripts/check_links.py --proxy http://127.0.0.1:7890

Writes data/links.csv (gitignored) and prints a one-line summary.

Three verdicts, not two. A link only becomes `fail` when the server answered
with an error that another route would not fix:

    ok    — 2xx/3xx
    warn  — 403/405/429/449/451/503 (anti-bot or transient), timeouts, and
            anything that a second route (proxy) resolves
    fail  — 404/410, or an error that survives a retry on both routes

Two rules learned the hard way:

  * **Per-host concurrency, not global.** Eight workers against one publisher
    produces connection resets that look like dead links. This script keeps two
    requests in flight per host and spaces them out.
  * **A timeout is a fact about the route.** Before calling it dead, the URL is
    retried through the proxy if one is given.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener, urlopen

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = DATA / "links.csv"

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.8",
    "Accept-Language": "en;q=0.9,zh;q=0.8",
}

TIMEOUT = 15
HOST_WORKERS = 6      # distinct hosts in flight
PER_HOST_GAP = 0.4    # seconds between two requests to the same host

SOFT_STATUS = {403, 405, 429, 449, 451, 503}
SKIP_HOSTS = {"127.0.0.1", "localhost", "0.0.0.0"}
# Hosts known to be unreachable from some networks even when the link is fine.
SOFT_HOSTS = {"www.cdc.gov", "cdc.gov", "www.ahrq.gov", "ahrq.gov"}


def host_of(url: str) -> str:
    return url.split("//", 1)[-1].split("/", 1)[0].split(":")[0].lower()


def fetch(url: str, proxy: str | None) -> tuple[str, int | str, str]:
    """One attempt. Returns (status, code, note)."""
    req = Request(quote(url, safe=":/?&=#%[]@!$'()*+,;~"), headers=HEADERS)
    opener = build_opener(ProxyHandler({"http": proxy, "https": proxy})) if proxy else None
    call = opener.open if opener else urlopen
    try:
        with call(req, timeout=TIMEOUT) as r:
            return ("ok", r.status, "")
    except HTTPError as e:
        if e.code in (404, 410):
            return ("fail", e.code, "gone")
        if e.code in SOFT_STATUS:
            return ("warn", e.code, "anti-bot or transient")
        return ("fail", e.code, "http error")
    except URLError as e:
        return ("retry", "unreachable", str(e.reason)[:60])
    except Exception as e:  # noqa: BLE001 - a sweep must never crash
        return ("retry", "exc", f"{type(e).__name__}: {e}"[:60])


def probe(url: str, proxy: str | None) -> tuple[str, int | str, str]:
    host = host_of(url) if url else ""
    if not url:
        return ("fail", "", "empty url")
    if host in SKIP_HOSTS:
        return ("skip", "", "local address")

    status, code, note = fetch(url, None)
    if status != "retry":
        return (status, code, note)

    # second attempt: same route, small backoff (beats per-host rate limits)
    time.sleep(1.5)
    status2, code2, note2 = fetch(url, None)
    if status2 == "ok":
        return ("warn", code2, f"ok on retry ({note})")

    # third attempt: another route, if one is available
    if proxy:
        status3, code3, note3 = fetch(url, proxy)
        if status3 == "ok":
            return ("warn", code3, f"direct failed ({note}), proxy ok")
        if status3 == "fail":
            return ("fail", code3, f"both routes failed ({note3})")

    if host in SOFT_HOSTS:
        return ("warn", code2, f"known-blocked host ({note2})")
    return ("fail", code2, f"unreachable on this route ({note2})")


def sweep_host(items: list[tuple], proxy: str | None) -> list[tuple]:
    out = []
    for row in items:
        out.append((row, probe(row[2], proxy)))
        time.sleep(PER_HOST_GAP)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="", help="restrict to one source family, e.g. pubmed")
    ap.add_argument("--include-pdf", action="store_true", help="also probe mirrored pdf urls")
    ap.add_argument("--proxy", default="", help="fallback route, e.g. http://127.0.0.1:7890")
    a = ap.parse_args()

    doc = json.loads((DATA / "index.json").read_text("utf8"))
    rows: list[tuple[str, str, str]] = []
    for key, v in doc["items"].items():
        if a.only and (v.get("source") or "") != a.only:
            continue
        rows.append((key, v.get("org", ""), v.get("url", "")))
        if a.include_pdf:
            pdfs = v.get("pdf") or []
            if isinstance(pdfs, str):
                pdfs = [pdfs]
            for u in pdfs:
                rows.append((key + "#pdf", v.get("org", ""), u))
    if a.limit:
        rows = rows[: a.limit]

    by_host: dict[str, list[tuple]] = defaultdict(list)
    for r in rows:
        by_host[host_of(r[2])].append(r)

    t0 = time.time()
    results: list[tuple] = []
    with ThreadPoolExecutor(max_workers=HOST_WORKERS) as ex:
        for chunk in ex.map(lambda h: sweep_host(by_host[h], a.proxy or None), by_host):
            results.extend(chunk)

    tally = defaultdict(int)
    DATA.mkdir(exist_ok=True)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(OUT, "w", newline="", encoding="utf8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(["key", "org", "url", "status", "code", "note", "checked_at"])
        for (key, org, url), (status, code, note) in results:
            tally[status] += 1
            w.writerow([key, org, url, status, code, note, stamp])

    print(f"{len(results)} links in {time.time() - t0:.0f}s over {len(by_host)} hosts  "
          f"ok={tally['ok']} warn={tally['warn']} fail={tally['fail']} skip={tally['skip']}")
    print(f"detail -> {OUT.relative_to(ROOT)}")
    for (key, _, url), (status, code, note) in results:
        if status == "fail":
            print(f"  fail {str(code):>9}  {key}  {url[:80]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
