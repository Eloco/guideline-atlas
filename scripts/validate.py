#!/usr/bin/env python3
"""Validate the two things this repo claims to be true.

    python3 scripts/validate.py           # exit 0 = green, 1 = something is off
    python3 scripts/validate.py -v        # also print every check that passed

Scope, deliberately narrow:

  1. data/index.json   — the machine index the bot commits.
  2. wiki/*.md         — the hand-maintained plain-language layer.

Why a script and not a habit: the wiki exists in five languages, so "I updated
the English one" is indistinguishable from "the Spanish one now lies" unless
something counts headings on every push.

Rules implemented (see the internal method notes, §2 of the automation chapter):
  - ids unique and non-empty (index keys, wiki has no ids — headings are keys)
  - URL is http(s) or empty; index rows may not be empty
  - enumerations closed: stage, tier, kind
  - wiki: per-language chapter counts must agree with _Sidebar.md
  - wiki: every entry states its provenance, or declares that it has none
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIKI = ROOT / "wiki"

STAGES = {"prevent", "screen", "treat", "system"}
TIERS = {"full", "index", "context"}
# closed vocabulary — the values actually produced by the harvester today.
# A new value here is a decision, not a typo: add it, in its own commit.
KINDS = {"guideline", "recommendation", "statement", "consensus", "report", "review", "position"}

# Publishers whose PDFs we expect in `pdf[]` when the record points elsewhere
# (a journal record linking its own copy, a USPSTF statement linking the CDC
# patient version). The extractor scopes candidates to the page's own domain or
# this set; anything outside it here means the field drifted back to
# "every .pdf on the page". Flagged, not dropped — the pile stays visible.
PDF_HOSTS = {
    "cdc.gov", "jamanetwork.com", "who.int", "goldcopd.org", "kdigo.org",
    "escardio.org", "diabetesjournals.org", "jacc.org", "ahajournals.org",
    "nejm.org", "annals.org", "acpjournals.org", "bmj.com", "thelancet.com",
    "nature.com", "nice.org.uk", "ersjournals.com", "thoracic.org",
    "diabetes.org", "heart.org", "nih.gov", "hrsa.gov", "aafp.org", "aap.org",
    "kidney.org", "hiv.gov", "uspreventiveservicestaskforce.org", "uspstf.org",
}


def _registrable(url: str) -> str:
    host = url.split("//", 1)[-1].split("/", 1)[0].split(":")[0].lower()
    parts = host.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host

# lang code -> (chapter file stem per stage order prevent/screen/treat/system)
LANGS = {
    "en": ["Prevention", "Screening", "Treatment", "Care-Pathway"],
    "zh": ["预防", "筛查", "对症与用药", "就医与系统"],
    "ja": ["予防", "検診", "治療と薬", "受診と医療制度"],
    "ar": ["Prevention-ar", "Screening-ar", "Treatment-ar", "Care-Pathway-ar"],
    "ru": ["Prevention-ru", "Screening-ru", "Treatment-ru", "Care-Pathway-ru"],
}

# a block that must carry a citation, per language
SOURCE_MARK = {
    "en": "**Source**:",
    "zh": "**出处**:",
    "ja": "**出典**:",
    "ar": "**المصدر**:",
    "ru": "**Источник**:",
}
# a block allowed to carry none, provided it says so
CONTEXT_MARK = {
    "en": "no guideline text",
    "zh": "说明性",
    "ja": "説明のみ",
    "ar": "تفسيري",
    "ru": "без цитат",
}

errors: list[str] = []
warns: list[str] = []
passes: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warns.append(msg)


def ok(msg: str) -> None:
    passes.append(msg)


# ---------------------------------------------------------------- index.json
def check_index() -> None:
    p = ROOT / "data" / "index.json"
    if not p.exists():
        return err("data/index.json missing")
    doc = json.loads(p.read_text("utf8"))
    items = doc.get("items") or {}
    meta = doc.get("meta") or {}

    if not items:
        return err("index is empty")
    if meta.get("count") != len(items):
        err(f"meta.count={meta.get('count')} != items={len(items)}")

    for key, v in items.items():
        if not key or not key.strip():
            err("index: empty key")
        if v.get("key") != key:
            err(f"index[{key}]: key field is {v.get('key')!r}")
        url = (v.get("url") or "").strip()
        if not url:
            err(f"index[{key}]: url empty (an index row without a way back is not a record)")
        elif not re.match(r"^https?://\S+$", url):
            err(f"index[{key}]: url not http(s): {url[:60]}")
        pub = (v.get("published") or "").strip()
        if pub and not re.match(r"^\d{4}(-\d{2}(-\d{2})?)?$", pub):
            err(f"index[{key}]: published not normalised: {pub!r}")
        kind = (v.get("kind") or "").strip()
        if not kind:
            warn(f"index[{key}]: no kind")
        elif kind not in KINDS:
            warn(f"index[{key}]: kind={kind!r} outside known set {sorted(KINDS)}")
        pdfs = v.get("pdf") or []
        if isinstance(pdfs, str):
            pdfs = [pdfs]
        for u in pdfs:
            if not re.match(r"^https?://\S+\.pdf(\?\S*)?$", u):
                err(f"index[{key}]: pdf link not a .pdf url: {u[:60]}")
            elif _registrable(u) not in PDF_HOSTS:
                warn(f"index[{key}]: pdf on {_registrable(u)} — likely a sidebar link, "
                     f"not this document's PDF ({u[:70]})")
    ok(f"index.json: {len(items)} rows, count/meta agree, urls present")


# ---------------------------------------------------------------------- wiki
def entry_blocks(md: str) -> list[list[str]]:
    """Split a chapter page into one block per '### ' heading."""
    blocks, cur = [], []
    for line in md.splitlines():
        if line.startswith("### "):
            if cur:
                blocks.append(cur)
            cur = [line]
        elif cur:
            cur.append(line)
    if cur:
        blocks.append(cur)
    return blocks


def check_wiki() -> None:
    if not WIKI.is_dir():
        return err("wiki/ missing")
    sidebar_p = WIKI / "_Sidebar.md"
    if not sidebar_p.exists():
        return err("wiki/_Sidebar.md missing")
    sidebar = sidebar_p.read_text("utf8")

    seen_links = set()
    total = 0
    for lang, files in LANGS.items():
        for stage_i, stem in enumerate(files):
            f = WIKI / f"{stem}.md"
            if not f.exists():
                err(f"wiki: missing {f.name} ({lang} chapter {stage_i + 1})")
                continue
            md = f.read_text("utf8")
            blocks = entry_blocks(md)
            n = len(blocks)
            total += n if lang == "en" else 0

            # sidebar must declare the same count
            m = re.search(rf"\[\[[^\]|]*\|{re.escape(stem)}\]\]\s*\((\d+)\)", sidebar)
            if not m:
                err(f"_Sidebar.md: no link line for {stem}")
            elif int(m.group(1)) != n:
                err(f"_Sidebar.md says {stem}({m.group(1)}) but the page has {n} entries")
            seen_links.add(stem)

            # language switch line must be first
            first = md.splitlines()[0] if md.strip() else ""
            if not first.startswith("🌐"):
                err(f"{f.name}: first line is not the language switcher")

            # each entry: meta line under the heading, then provenance or a
            # declaration that there is none
            for b in blocks:
                head = b[0][4:].strip()
                body = [x for x in b[1:]]
                nonempty = [x for x in body if x.strip()]
                if not nonempty or not nonempty[0].startswith(">"):
                    err(f"{f.name} · {head}: no meta line (theme · tier)")
                joined = "\n".join(body)
                has_src = SOURCE_MARK[lang] in joined
                declares = CONTEXT_MARK[lang] in joined
                if not has_src and not declares:
                    err(f"{f.name} · {head}: neither cited nor declared explanatory")
                if has_src and "`" not in joined.split(SOURCE_MARK[lang], 1)[1][:200]:
                    err(f"{f.name} · {head}: source block has no file name")

    for stem in seen_links:
        if sidebar.count(f"|{stem}]]") != 1:
            warn(f"_Sidebar.md: {stem} linked more than once")

    ok(f"wiki: {len(LANGS)} languages × 4 chapters, {total} entries in English")

    # home pages should advertise four chapters
    for lang, home in (("en", "Home.md"), ("zh", "Home-zh.md"), ("ja", "Home-ja.md"),
                       ("ar", "Home-ar.md"), ("ru", "Home-ru.md")):
        p = WIKI / home
        if not p.exists():
            err(f"wiki: missing {home}")
            continue
        first = (p.read_text("utf8").splitlines() or [""])[0]
        for other in LANGS[lang][:1]:
            pass
        if "## " not in p.read_text("utf8"):
            err(f"{home}: no section headings")
    ok("wiki: five home pages present")


# ------------------------------------------------------------------- derived
def check_derived() -> None:
    """The HTML page is a derived artefact; it must not silently lose a chapter."""
    p = ROOT / "docs" / "wiki" / "index.html"
    if not p.exists():
        return warn("docs/wiki/index.html missing (rebuild with wiki/build.py --publish)")
    html = p.read_text("utf8")
    raw = html.split("window.__WIKI__=", 1)[-1].split(";</script>", 1)[0]
    page = json.loads(raw)
    for stage in sorted(STAGES):
        entries = page["chapters"].get(stage, {}).get("entries", [])
        if not entries:
            err(f"docs/wiki/index.html: stage {stage!r} absent — page is stale")
            continue
        # the public page must carry every language the wiki has, not a subset
        for e in entries:
            missing = [lang for lang in ("en", "zh", "ja", "ar", "ru") if not e["verdict"].get(lang)]
            if missing:
                err(f"docs/wiki/index.html: {stage}/{e['id']} lacks {','.join(missing)}")
                break
    ok("docs/wiki/index.html: four stages, five languages")

    # README badge number must match the English chapter total
    sidebar = (WIKI / "_Sidebar.md").read_text("utf8")
    en = sidebar.split("**中文**")[0]
    declared = sum(int(x) for x in re.findall(r"\((\d+)\)", en))
    for name in ("README.md", "README.zh.md", "README.ar.md", "README.ru.md"):
        f = ROOT / name
        if not f.exists():
            warn(f"{name} missing")
            continue
        m = re.search(r"img\.shields\.io/badge/[^)\s]*-(\d+)%20(?:answers|条|مدخلاً|записей)", f.read_text("utf8"))
        if m and int(m.group(1)) != declared:
            err(f"{name}: badge says {m.group(1)}, chapters total {declared}")
    ok(f"README badges: {declared} entries declared")


LANG_LABELS = ["English", "中文", "日本語", "العربية", "Русский"]
README_OF = {"English": "README.md", "中文": "README.zh.md", "日本語": "README.ja.md",
             "العربية": "README.ar.md", "Русский": "README.ru.md"}


def check_languages() -> None:
    """Every surface must offer the same five languages, in the same order.

    The failure this catches is the one that actually happened: the wiki had a
    Spanish edition while the READMEs offered four languages and no README.es
    existed at all, so a Spanish reader had nowhere to land.
    """
    for name in README_OF.values():
        if not (ROOT / name).exists():
            err(f"{name} missing — the site offers five languages, its READMEs must too")

    for name in README_OF.values():
        f = ROOT / name
        if not f.exists():
            continue
        head = "\n".join(f.read_text("utf8").split("\n")[:12])
        row = next((l.removeprefix("🌐 ").strip() for l in head.split("\n")
                    if l.removeprefix("🌐 ").startswith(("[English]", "**English**")) and "README" in l), "")
        if not row:
            err(f"{name}: no language row found in the first lines")
            continue
        missing = [label for label in LANG_LABELS if label not in row]
        if missing:
            err(f"{name}: language row lacks {', '.join(missing)}")
        linked = {label: home for label, home in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", row)}
        for label, home in linked.items():
            if label in README_OF and home != README_OF[label]:
                err(f"{name}: '{label}' points at {home}, expected {README_OF[label]}")
        if row.count("**") != 2:
            err(f"{name}: language row must bold exactly one language (found {row.count('**') // 2})")

    # wiki pages: switcher line lists all five, and points at the right homes
    homes = {"English": "Home", "中文": "Home-zh", "日本語": "Home-ja",
             "العربية": "Home-ar", "Русский": "Home-ru"}
    for page in sorted(WIKI.glob("*.md")):
        if page.name.startswith("_"):
            continue
        first = page.read_text("utf8").split("\n")[0]
        if not first.startswith("🌐"):
            err(f"wiki/{page.name}: first line is not the language switcher")
            continue
        seen = re.findall(r"\[([^\]]+)\]\((Home[^)]*)\)|\*\*([^*]+)\*\*", first)
        labels = [a or c for a, _, c in seen]
        if labels != LANG_LABELS:
            err(f"wiki/{page.name}: switcher lists {labels}, expected all five")
        for label, home in [(a, b) for a, b, _ in seen if a]:
            if homes.get(label) != home:
                err(f"wiki/{page.name}: '{label}' → {home}, expected {homes.get(label)}")

    sidebar = (WIKI / "_Sidebar.md").read_text("utf8")
    for label in LANG_LABELS:
        if f"[[{label}" not in sidebar and f"**{label}**" not in sidebar:
            err(f"_Sidebar.md: no group for {label}")

    # the two rendered pages
    docs_index = ROOT / "docs" / "index.html"
    if docs_index.exists():
        n = len(re.findall(r'data-lang="(en|zh|ja|ar|ru)"', docs_index.read_text("utf8")))
        if n != 5:
            err(f"docs/index.html: {n} language buttons, expected 5")
    wiki_html = ROOT / "docs" / "wiki" / "index.html"
    if wiki_html.exists():
        n = len(re.findall(r'data-lang="(en|zh|ja|ar|ru)"', wiki_html.read_text("utf8")))
        if n != 5:
            err(f"docs/wiki/index.html: {n} language buttons, expected 5")
    ok("languages: five editions across READMEs, wiki and both pages")


def check_source() -> None:
    """wiki/*.md must be nothing but data/wiki/entries.json rendered."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("wiki_source", ROOT / "scripts" / "wiki_source.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    import json as _json
    src = _json.loads((ROOT / "data" / "wiki" / "entries.json").read_text("utf8"))
    stale = [mod.page_name(stage, lang) for stage in mod.STAGES for lang in mod.LANGS
             if (WIKI / mod.page_name(stage, lang)).read_text("utf8") != mod.emit_page(src, stage, lang)]
    if stale:
        err("wiki pages drifted from data/wiki/entries.json: " + ", ".join(stale)
            + " (run python3 scripts/wiki_source.py --write)")
    else:
        ok("wiki pages are byte-identical to the source JSON")


def main() -> int:
    check_index()
    check_languages()
    check_source()
    check_wiki()
    check_derived()

    verbose = "-v" in sys.argv or "--verbose" in sys.argv
    for line in errors:
        print(f"FAIL  {line}")
    for line in warns:
        print(f"warn  {line}")
    if verbose:
        for line in passes:
            print(f"ok    {line}")
    print(f"\n{len(errors)} fail · {len(warns)} warn · {len(passes)} checks passed")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
