#!/usr/bin/env python3
"""Guideline Atlas MCP server (stdio, JSON-RPC 2.0, no third-party deps).

Exposes the published index at https://eloco.github.io/guideline-atlas/index.json
to any MCP client (Claude Desktop, Cursor, Continue, ...).

Run:
    python3 server.py                       # uses the hosted index
    python3 server.py --index ./data/index.json

Client config (Claude Desktop / Cursor):
    {"command": "python3", "args": ["/abs/path/server.py"]}

Tools:
    search_guidelines  full-text-ish search over title / organisation / journal
    get_guideline      one record by key, DOI, slug, or PubMed id
    list_organizations organisation counts
    stats              index size and freshness
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

INDEX_URL = os.environ.get("GUIDELINE_ATLAS_INDEX", "https://eloco.github.io/guideline-atlas/index.json")
PROTOCOL = "2025-06-18"
CACHE = Path.home() / ".cache" / "guideline-atlas" / "index.json"
TTL = 3600  # refresh hosted index at most hourly

TOOLS = [
    {
        "name": "search_guidelines",
        "description": "Search clinical guidelines by title words, organisation or journal. Returns metadata and the official URL.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Words to match, e.g. 'cholesterol prevention'"},
                "org": {"type": "string", "description": "Restrict to one organisation or journal, e.g. 'WHO', 'USPSTF', 'Circulation'"},
                "year_from": {"type": "integer", "description": "Only guidelines published in or after this year"},
                "limit": {"type": "integer", "description": "Maximum results, default 10"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_guideline",
        "description": "Fetch a single guideline record by key, DOI, slug or PubMed id.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string", "description": "Record key, DOI, slug or PubMed id"}},
            "required": ["id"],
        },
    },
    {
        "name": "list_organizations",
        "description": "List organisations and journals in the index with their item counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "stats",
        "description": "Index size, generation time and per-source counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


class Atlas:
    def __init__(self, path: str | None):
        self.path = path
        self.loaded_at = 0.0
        self.data = self._load()
        self.loaded_at = time.time()

    def _load(self) -> dict:
        if self.path:
            with open(self.path, encoding="utf8") as fh:
                return json.load(fh)
        try:
            with urllib.request.urlopen(INDEX_URL, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf8"))
            try:
                CACHE.parent.mkdir(parents=True, exist_ok=True)
                CACHE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
            except OSError:
                pass
            return data
        except Exception:
            if CACHE.exists():  # cold-start network failure: serve last good copy
                return json.loads(CACHE.read_text(encoding="utf8"))
            raise

    def refresh(self) -> None:
        if not self.path and time.time() - self.loaded_at > TTL:
            try:
                self.data = self._load()
            except Exception:
                pass  # keep serving the previous copy
            self.loaded_at = time.time()

    def items(self) -> list[dict]:
        raw = self.data.get("items", {})
        return list(raw.values()) if isinstance(raw, dict) else raw

    def search(self, query: str, org: str | None, year_from: int | None, limit: int) -> list[dict]:
        terms = [t for t in re.split(r"[^a-z0-9]+", query.lower()) if len(t) > 1]
        hits = []
        for it in self.items():
            if org and org.lower() not in f"{it.get('org','')} {it.get('journal','')} {it.get('source','')}".lower():
                continue
            if year_from:
                try:
                    if int(str(it.get("published", "0000"))[:4]) < year_from:
                        continue
                except ValueError:
                    continue
            hay = " ".join(str(it.get(k, "")) for k in ("title", "org", "journal", "source", "doi", "kind")).lower()
            score = sum(3 if t in str(it.get("title", "")).lower() else 1 for t in terms if t in hay)
            if terms and score == 0:
                continue
            hits.append((score, it))
        hits.sort(key=lambda x: (x[0], str(x[1].get("published", ""))), reverse=True)
        return [h[1] for h in hits[:max(1, min(limit, 50))]]

    def get(self, ident: str) -> dict | None:
        ident = ident.strip()
        lowered = ident.lower()
        for it in self.items():
            cands = {str(it.get("key", "")).lower(), str(it.get("slug", "")).lower()}
            if ident in {str(it.get("key", "")), str(it.get("slug", ""))}:
                return it
            if lowered in cands:
                return it
            if it.get("doi", "").lower() == lowered.replace("https://doi.org/", ""):
                return it
            if lowered.isdigit():
                m = re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", str(it.get("url", "")))
                if m and m.group(1) == lowered:
                    return it
        return None


def brief(it: dict) -> dict:
    return {
        "key": it.get("key"),
        "title": it.get("title"),
        "org": it.get("org"),
        "published": it.get("published"),
        "url": it.get("url"),
        "doi": it.get("doi"),
        "journal": it.get("journal"),
        "kind": it.get("kind"),
        "pdf": it.get("pdf") or [],
    }


def call_tool(atlas: Atlas, name: str, args: dict) -> str:
    if name == "search_guidelines":
        res = atlas.search(
            args.get("query", ""),
            args.get("org"),
            args.get("year_from"),
            int(args.get("limit", 10)),
        )
        return json.dumps({"count": len(res), "results": [brief(r) for r in res]}, ensure_ascii=False, indent=1)
    if name == "get_guideline":
        rec = atlas.get(args.get("id", ""))
        if not rec:
            return json.dumps({"error": "not found", "id": args.get("id")}, ensure_ascii=False)
        return json.dumps(rec, ensure_ascii=False, indent=1)
    if name == "list_organizations":
        counts: dict[str, int] = {}
        for it in atlas.items():
            counts[str(it.get("org", "unknown"))] = counts.get(str(it.get("org", "unknown")), 0) + 1
        rows = [{"org": k, "count": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]
        return json.dumps({"count": len(rows), "organizations": rows}, ensure_ascii=False, indent=1)
    if name == "stats":
        by_source: dict[str, int] = {}
        for it in atlas.items():
            by_source[str(it.get("source", "?"))] = by_source.get(str(it.get("source", "?")), 0) + 1
        return json.dumps(
            {"meta": atlas.data.get("meta", {}), "by_source": by_source, "count": len(atlas.items())},
            ensure_ascii=False,
            indent=1,
        )
    raise ValueError(f"unknown tool: {name}")


def reply(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def serve(atlas: Atlas) -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        mid = msg.get("id")
        method = msg.get("method", "")
        if method == "initialize":
            reply({
                "jsonrpc": "2.0", "id": mid,
                "result": {
                    "protocolVersion": msg.get("params", {}).get("protocolVersion", PROTOCOL),
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "guideline-atlas", "version": "1.0.0"},
                },
            })
        elif method == "ping":
            reply({"jsonrpc": "2.0", "id": mid, "result": {}})
        elif method == "tools/list":
            reply({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            atlas.refresh()
            params = msg.get("params", {})
            try:
                text = call_tool(atlas, params.get("name", ""), params.get("arguments", {}) or {})
                result = {"content": [{"type": "text", "text": text}], "isError": False}
            except Exception as exc:  # noqa: BLE001
                result = {"content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}], "isError": True}
            reply({"jsonrpc": "2.0", "id": mid, "result": result})
        elif method.startswith("notifications/"):
            continue
        elif mid is not None:
            reply({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}})
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", default=None, help="local index.json; omitted means fetch the published one")
    a = ap.parse_args()
    return serve(Atlas(a.index))


if __name__ == "__main__":
    raise SystemExit(main())
