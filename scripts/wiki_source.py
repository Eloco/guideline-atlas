"""Wiki chapter pages have one source of truth: data/wiki/entries.json.

The 20 chapter pages under `wiki/` used to be the only copy of the answers —
five hand-translated files per chapter, with the Arabic and Russian pages
edited in place. That makes the table and the wiki disagree as soon as one of
them is touched, and it makes every new surface (a page, a feed, an app) a
fresh translation job.

So the structure moved to JSON and the Markdown is generated from it:

    python3 scripts/wiki_source.py --check     # pages must equal the source
    python3 scripts/wiki_source.py --write     # regenerate wiki/*.md

`--check` is what CI runs; a page that was hand-edited without the JSON fails.
Quotes are stored once per entry, not per language: the guideline sentence is
English in all five versions, only the explanation is translated.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIKI = ROOT / "wiki"
SOURCE = ROOT / "data" / "wiki" / "entries.json"

LANGS = ["en", "zh", "ja", "ar", "ru"]

# Chapter order is the reading order: prevention, then screening, then what to
# do once something is found, then how the care system itself works.
STAGES = ["prevent", "screen", "treat", "system"]

HOME = {"en": ("Home", "English"), "zh": ("Home-zh", "中文"), "ja": ("Home-ja", "日本語"),
        "ar": ("Home-ar", "العربية"), "ru": ("Home-ru", "Русский")}

FILES = {
    "prevent": {"en": "Prevention", "zh": "预防", "ja": "予防", "ar": "Prevention-ar", "ru": "Prevention-ru"},
    "screen": {"en": "Screening", "zh": "筛查", "ja": "検診", "ar": "Screening-ar", "ru": "Screening-ru"},
    "treat": {"en": "Treatment", "zh": "对症与用药", "ja": "治療と薬", "ar": "Treatment-ar", "ru": "Treatment-ru"},
    "system": {"en": "Care-Pathway", "zh": "就医与系统", "ja": "受診と医療制度", "ar": "Care-Pathway-ar", "ru": "Care-Pathway-ru"},
}

LABELS = {
    "en": {"topic": "Topic", "verdict": "Conclusion", "do": "What to do",
           "flags": "Seek care now", "source": "Source"},
    "zh": {"topic": "主题", "verdict": "结论", "do": "怎么做",
           "flags": "出现这些立刻就医", "source": "出处"},
    "ja": {"topic": "テーマ", "verdict": "結論", "do": "やること",
           "flags": "今すぐ受診", "source": "出典"},
    "ar": {"topic": "الموضوع", "verdict": "الخلاصة", "do": "ما تفعله",
           "flags": "راجع الطبيب فوراً", "source": "المصدر"},
    "ru": {"topic": "Тема", "verdict": "Вывод", "do": "Что делать",
           "flags": "Срочно к врачу", "source": "Источник"},
}


def page_name(stage: str, lang: str) -> str:
    return FILES[stage][lang] + ".md"


def _label_for(line: str, lang: str, key: str) -> str | None:
    prefix = f"**{LABELS[lang][key]}**:"
    return line[len(prefix):].lstrip() if line.startswith(prefix) else None


def parse_page(text: str, lang: str) -> dict:
    lines = text.rstrip("\n").split("\n")
    if lines and lines[-1].startswith("⚠️"):
        lines = lines[:-1]
    while lines and (not lines[-1].strip() or lines[-1].strip() == "---"):
        lines.pop()
    if not lines or not lines[0].startswith("🌐"):
        raise ValueError(f"{lang}: page must open with the language switcher")
    i = 1
    title = intro = ""
    while i < len(lines):
        if lines[i].startswith("# "):
            title = lines[i][2:].strip()
            i += 1
            break
        i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines):
        intro = lines[i].strip()
        i += 1

    entries, cur = [], None
    section = None
    for line in lines[i:]:
        if line.startswith("### "):
            cur = {"title": line[4:].strip(), "topic": "", "tier": "", "verdict": "",
                   "points": [], "flags": [], "sources": [], "note": []}
            entries.append(cur)
            section = None
            continue
        if cur is None:
            continue
        if line.startswith("> "):
            meta = line[2:].strip()
            head = LABELS[lang]["topic"] + ": "
            rest = meta[len(head):] if meta.startswith(head) else meta
            topic, _, tier = rest.partition(" · ")
            cur["topic"], cur["tier"] = topic.strip(), tier.strip()
            section = None
            continue
        for key in ("verdict", "do", "flags", "source"):
            v = _label_for(line, lang, key)
            if v is not None:
                section = key
                if key == "verdict":
                    cur["verdict"] = v
                break
        else:
            if line.startswith("- ") and section in ("do", "flags"):
                bullet = line[2:].strip()
                if section == "flags" and bullet.startswith("🚨 "):
                    bullet = bullet[2:].strip()
                cur["points" if section == "do" else "flags"].append(bullet)
            elif section == "source":
                m = re.match(r"^\d+\.\s+`(.+)`$", line.strip())
                if m:
                    cur["sources"].append({"file": m.group(1), "quote": ""})
                else:
                    q = re.match(r"^\s+> “(.+)”$", line)
                    if q and cur["sources"]:
                        cur["sources"][-1]["quote"] = q.group(1)
            elif line.strip() and line.strip() != "---":
                # the explanatory chapters carry a plain paragraph after the
                # bullets: "(This kind of entry explains process ...)"
                cur["note"].append(line.strip())
    return {"title": title, "intro": intro, "entries": entries}


def parse_all() -> dict:
    out = {"version": 1, "languages": LANGS, "ui": {}, "chapters": {}}
    # one disclaimer line per language; read it off whichever chapter still has
    # it (two of the care-pathway pages were published without one)
    footer_of = {}
    for lang in LANGS:
        for stage in STAGES:
            tail = (WIKI / page_name(stage, lang)).read_text("utf8").rstrip("\n").split("\n")
            if tail[-1].startswith("⚠️"):
                footer_of[lang] = tail[-1]
                break
        if lang not in footer_of:
            raise ValueError(f"{lang}: no page carries the disclaimer line")
    for lang in LANGS:
        out["ui"][lang] = {"labels": LABELS[lang], "footer": footer_of[lang]}

    for stage in STAGES:
        pages = {lang: parse_page((WIKI / page_name(stage, lang)).read_text("utf8"), lang) for lang in LANGS}
        counts = {lang: len(p["entries"]) for lang, p in pages.items()}
        if len(set(counts.values())) != 1:
            raise ValueError(f"{stage}: entry counts differ across languages: {counts}")
        entries = []
        for idx, en_entry in enumerate(pages["en"]["entries"]):
            sources = en_entry["sources"]
            for lang in LANGS[1:]:
                other = pages[lang]["entries"][idx]["sources"]
                if [s["quote"] for s in other] != [s["quote"] for s in sources]:
                    raise ValueError(
                        f"{stage}[{idx}] {lang}: citations do not line up with the English page — "
                        f"the pages are in different order, fix before migrating")
            entry = {
                "id": en_entry["title"].lower().replace(" ", "-")[:48],
                "sources": sources,
                "title": {}, "topic": {}, "tier": {}, "verdict": {},
                "points": {}, "flags": {}, "note": {},
            }
            for lang in LANGS:
                e = pages[lang]["entries"][idx]
                entry["title"][lang] = e["title"]
                entry["topic"][lang] = e["topic"]
                entry["tier"][lang] = e["tier"]
                entry["note"][lang] = "\n\n".join(e["note"])
                entry["verdict"][lang] = e["verdict"]
                entry["points"][lang] = e["points"]
                entry["flags"][lang] = e["flags"]
            entries.append(entry)
        out["chapters"][stage] = {
            "title": {lang: pages[lang]["title"] for lang in LANGS},
            "intro": {lang: pages[lang]["intro"] for lang in LANGS},
            "entries": entries,
        }
    return out


def switcher(lang: str) -> str:
    parts = []
    for other in LANGS:
        name, label = HOME[other]
        parts.append(f"**{label}**" if other == lang else f"[{label}]({name})")
    return "🌐 " + " · ".join(parts)


def emit_page(source: dict, stage: str, lang: str) -> str:
    ch = source["chapters"][stage]
    lab = source["ui"][lang]["labels"]
    out = [switcher(lang), "", f"# {ch['title'][lang]}", ""]
    if ch["intro"][lang]:
        out += [ch["intro"][lang], ""]
    for e in ch["entries"]:
        out.append(f"### {e['title'][lang]}")
        out.append("")
        out.append(f"> {lab['topic']}: {e['topic'][lang]} · {e['tier'][lang]}")
        out.append("")
        out.append(f"**{lab['verdict']}**: {e['verdict'][lang]}")
        out.append("")
        if e["points"][lang]:
            out.append(f"**{lab['do']}**:")
            out += [f"- {p}" for p in e["points"][lang]]
            out.append("")
        if e["flags"][lang]:
            out.append(f"**{lab['flags']}**:")
            out += [f"- 🚨 {f}" for f in e["flags"][lang]]
            out.append("")
        if e["note"][lang]:
            out += [e["note"][lang], ""]
        if e["sources"]:
            out.append(f"**{lab['source']}**:")
            for n, s in enumerate(e["sources"], 1):
                out.append(f"{n}. `{s['file']}`")
                out.append(f"   > “{s['quote']}”")
            out.append("")
    out += ["---", source["ui"][lang]["footer"], ""]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="regenerate wiki/*.md from the source")
    ap.add_argument("--migrate", action="store_true", help="one-off: read wiki/*.md into entries.json")
    args = ap.parse_args()

    if args.migrate:
        source = parse_all()
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        SOURCE.write_text(json.dumps(source, ensure_ascii=False, indent=2) + "\n", "utf8")
        print(f"wrote {SOURCE.relative_to(ROOT)}: "
              + ", ".join(f"{s}={len(source['chapters'][s]['entries'])}" for s in STAGES))
        return 0

    source = json.loads(SOURCE.read_text("utf8"))
    drift = []
    for stage in STAGES:
        for lang in LANGS:
            path = WIKI / page_name(stage, lang)
            want = emit_page(source, stage, lang)
            have = path.read_text("utf8") if path.exists() else ""
            if args.write:
                if have != want:
                    path.write_text(want, "utf8")
                    print(f"regenerated {path.name}")
            elif have != want:
                drift.append(path.name)
    if drift:
        print("pages out of sync with data/wiki/entries.json: " + ", ".join(drift))
        print("run: python3 scripts/wiki_source.py --write")
        return 1
    if not args.write:
        print(f"wiki: {len(STAGES) * len(LANGS)} pages match the source")
    return 0


if __name__ == "__main__":
    sys.exit(main())
