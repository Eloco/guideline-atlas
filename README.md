# Guideline Atlas

🌐 **English** · [中文](README.zh.md) · [日本語](README.ja.md) · [العربية](README.ar.md) · [Русский](README.ru.md)

![screenshot](docs/screenshot.png)

[![Health wiki](https://img.shields.io/badge/Open%20the%20health%20wiki-36%20answers-1f4d3d?style=for-the-badge&logo=gitbook&logoColor=white)](https://github.com/Eloco/guideline-atlas/wiki)

A daily-updated index of authoritative clinical guidelines — cardiovascular, metabolic, respiratory, preventive services and more — published as a searchable static catalog with an RSS feed.

**Health wiki** — plain-language answers, every claim cites the source sentence: [English](https://github.com/Eloco/guideline-atlas/wiki) · [中文](https://github.com/Eloco/guideline-atlas/wiki/Home-zh) · [日本語](https://github.com/Eloco/guideline-atlas/wiki/Home-ja) · [العربية](https://github.com/Eloco/guideline-atlas/wiki/Home-ar) · [Русский](https://github.com/Eloco/guideline-atlas/wiki/Home-ru)

It does not host guidelines, it tracks them: who published what, when, and where the official full text lives. PDFs are mirrored only where the publisher allows it.

## What it produces

- `data/index.json` — structured index (title, organization, publication date, DOI, official URL, available PDF)
- `docs/index.html` — static search page, served by GitHub Pages
- `docs/feed.xml` — the latest 20 additions, readable in any RSS client
- optional `pdf/*.pdf` — published as release assets, never committed to git history

## Architecture: engine and data are separated

```
guideline-atlas/            # public repo — data, pages, one thin workflow
├── .github/workflows/harvest.yml
├── data/index.json         # committed by the bot
├── docs/                   # GitHub Pages
└── pdf/                    # optional, release assets only

guideline-engine/           # private repo — all crawling code lives here
├── run.py
└── harvester/
    ├── net.py              HTTP, rate limiting, robots
    ├── robots.py
    ├── extract.py          light HTML extraction
    ├── pubmed.py           E-utilities adapter
    ├── hubs.py             generic institution-page adapter
    ├── store.py            DOI-based dedup, incremental merge
    ├── site.py             static page / RSS generation
    ├── sources.json        source configuration
    └── seed.json           curated must-have list
```

At run time the workflow clones the private engine through a **read-only deploy key**, writes harvested data into this repo, and deletes the engine checkout before the job ends. The public repository contains no harvesting logic, and its git history never has.

If you do not need that separation, keep `harvester/` in this repo — without `ENGINE_KEY` the workflow falls back to single-repo mode automatically.

## Setup

1. Create `guideline-atlas` (public) and `guideline-engine` (private).
2. Push `run.py` and `harvester/` to the engine repo: `bash scripts/split_engine.sh git@github.com:<you>/guideline-engine.git`
3. In `guideline-atlas` → Settings → Secrets and variables → Actions:
   - Secret `ENGINE_KEY` (**recommended**): generate a dedicated deploy keypair, add the public key to `guideline-engine` → Settings → Deploy keys with *read-only* checked, store the private key as this secret.
   - Alternative Secret `HARVESTER_PAT`: a fine-grained token with `Contents: Read`, scoped to the engine repo only.
   - Variable `HARVESTER_REPO`: `<you>/guideline-engine`.
4. Settings → Pages → Source: **GitHub Actions**.
5. Run the workflow once manually and confirm `data/index.json` is committed and Pages is live.

Single-repo mode: skip steps 2–3, commit `harvester/` here, delete the secret.

## Running locally

```bash
python3 run.py --data-dir data --docs-dir docs            # incremental
python3 run.py --only pubmed --pubmed-limit 30            # one source only
python3 run.py --download-pdf --pdf-dir pdf --max-pdf-mb 30
```

No third-party dependencies. Python 3.11+ is enough; it runs on a bare GitHub Actions runner.

## Sources and adapters

| id | Source | Method | Notes |
|---|---|---|---|
| `pubmed` | NCBI E-utilities | official API | Backbone. `practice guideline[pt]` + journal allowlist + last 3 years: JACC, Circulation, Eur Heart J, Diabetes Care, Chest, JAMA, BMJ and more |
| `uspstf` | USPSTF | HTML | A/B grade preventive service recommendations — the hardest evidence in prevention |
| `esc` | ESC | HTML | ESC current guideline landing pages |
| `who` | WHO | HTML | WHO guideline publication list |
| `gold` | GOLD | HTML | Annual COPD report |
| `nice` / `gina` | NICE / GINA | disabled by default | Both return 403 for non-browser user agents site-wide. Left disabled to respect their terms; enable at your own risk |

Adding an institution page takes one block in `harvester/sources.json`:

```json
{
  "id": "kdigo", "name": "KDIGO", "org": "KDIGO",
  "index": ["https://kdigo.org/guidelines/"],
  "include": ["kdigo.org/guidelines/.*/"],
  "exclude": ["/guidelines/$"],
  "title_match": "guideline"
}
```

`include` / `exclude` are regexes applied to absolute URLs; `title_match` filters anchor text. Item pages are then fetched to fill in title, publication date and `.pdf` links.

## What you can do with it

- **Search**: `docs/index.html` filters by organization, topic and year; every row links to the publisher's own page and, where the licence allows, a mirrored PDF.
- **Follow**: `docs/feed.xml` carries the last 20 additions — guideline updates arrive like any other feed.
- **Read in plain language**: the wiki answers common questions and quotes the source sentence behind each claim; disagreement should be traced back through that quote, not through the summary.
- **Cite**: each record carries DOI and official URL; cite the publisher's document, not this index.
- **Check a record**: open the official URL and compare title, date and organization. A mismatch is a bug — open an issue with the record's DOI.
- **Self-host**: fork, add the deploy key for your own engine, and the workflow will run on your data instead of ours.

## Consuming the index

Three ways in, all read-only:

- **Static page**: <https://eloco.github.io/guideline-atlas/>
- **RSS**: <https://eloco.github.io/guideline-atlas/feed.xml>
- **MCP**: `mcp/server.py` — a dependency-free stdio server that exposes the published index as four tools, so any MCP client (Claude Desktop, Cursor, Continue, ...) can query guidelines directly.

```json
{
  "mcpServers": {
    "guideline-atlas": {
      "command": "python3",
      "args": ["/absolute/path/to/guideline-atlas/mcp/server.py"]
    }
  }
}
```

Tools exposed: `search_guidelines` (title / organisation / year filter), `get_guideline` (by key, DOI, slug or PubMed id), `list_organizations`, `stats`. Pass `--index ./data/index.json` to read a local copy instead of the hosted one; `GUIDELINE_ATLAS_INDEX` does the same via environment.

## Compliance

- `robots.txt` is honored by default, with two-second serial pacing per host. NCBI is called under its API terms (≤3 requests per second, with `tool` and `email` identifiers).
- Sites behind Cloudflare (JACC's `doi/pdf` links) are not hammered: metadata comes from PubMed, full text stays on the official page.
- The repo stores metadata and official URLs only. PDFs are mirrored solely where crawling is permitted, and live as release assets rather than git objects.
- Guideline text is copyright ACC/AHA, ESC, WHO and others. This is a navigation layer, not a substitute.

## Data rules

Two things in this repo are claims rather than code, and both are checked by a script before anyone has to trust them.

```bash
python3 scripts/validate.py        # structure: runs on every push
python3 scripts/check_links.py     # reachability: weekly, reports only
```

`validate.py` enforces the rules this repo would otherwise only state: index rows must carry a usable URL and a normalised date, `kind` stays inside a closed vocabulary, wiki chapter counts must match `_Sidebar.md`, and **every wiki entry either cites a source sentence or declares that it has none**. The five language editions of the wiki are compared against each other by heading count, because a chapter that quietly lost two entries in Spanish is invisible to review.

`check_links.py` sweeps the 120 published URLs and writes `data/links.csv` (gitignored). It uses three verdicts rather than two:

| verdict | meaning | action |
|---|---|---|
| `ok` | 2xx/3xx | none |
| `warn` | 403/405/429/449/451/503, timeouts, or anything a second route resolves | none — this is a fact about the network or about bot defence, not a dead link |
| `fail` | 404/410, or unreachable on both routes | fix the record |

Two operational rules are baked in: **per-host pacing instead of global concurrency** (eight workers against one publisher manufacture connection resets that look like dead links), and **a timeout is never a verdict** — the URL is retried, then retried through a proxy if one is given (`--proxy http://127.0.0.1:7890`).

Multi-machine rule: one clone at a time. `git pull --rebase` before the first edit, and `python3 scripts/validate.py` before the last push — a stale clone that pushes a rebuilt `docs/wiki/index.html` will silently revert someone else's chapter.

## Maintenance notes

- `seed.json` is the must-have list, merged on every run so the index is never empty even if every crawler fails.
- The dedup key is the DOI first, a normalized title fingerprint otherwise. Existing entries are never overwritten — only blank fields are backfilled.
- To add translated editions, patient versions or slide decks, add a field in `run.py`'s enrich step and `site.py` renders it automatically.
- The harvest runs daily at 05:17 UTC, with the run summary in the commit message for traceability.

## License and disclaimer

Index data and generated pages: CC BY 4.0 (see `LICENSE`). Guideline
full texts remain © their publishers. This catalog is for navigation
and research only and is not medical advice.
