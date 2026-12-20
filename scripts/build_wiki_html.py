"""Render docs/wiki/index.html from data/wiki/entries.json.

One file, no build step at runtime: the JSON is inlined so the page works from
a filesystem, a static host, or the Worker alike. Five languages here — the
public page used to be three, which meant a Russian reader who arrived from the
README fell back to English while the wiki tab had all five.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "wiki" / "entries.json"
OUT = ROOT / "docs" / "wiki" / "index.html"

NAMES = {"en": "English", "zh": "中文", "ja": "日本語", "ar": "العربية", "ru": "Русский"}

CHROME = {
    "en": {"title": "Health guideline wiki", "lead": "Plain-language answers, each with the source sentence.",
           "search": "Search", "stages": ["Prevention", "Screening", "Treatment", "Care pathway"],
           "source": "Source", "seeking": "Seek care now", "toc": "Chapters", "lang": "Language",
           "empty": "Nothing matches that.", "index": "Machine-readable index", "feed": "RSS"},
    "zh": {"title": "健康指南 wiki", "lead": "人话版结论，每条都挂着英文原句。",
           "search": "搜索", "stages": ["预防", "筛查", "对症与用药", "就医与系统"],
           "source": "出处", "seeking": "出现这些立刻就医", "toc": "章节", "lang": "语言",
           "empty": "没有匹配的条目。", "index": "机器可读索引", "feed": "RSS"},
    "ja": {"title": "健康ガイド wiki", "lead": "平易な言葉の結論に、英文の原文を一句ずつ添えて。",
           "search": "検索", "stages": ["予防", "検診", "治療と薬", "受診と医療制度"],
           "source": "出典", "seeking": "今すぐ受診", "toc": "章", "lang": "言語",
           "empty": "該当する項目がありません。", "index": "機械可読インデックス", "feed": "RSS"},
    "ar": {"title": "ويكي الأدلة الصحية", "lead": "خلاصات بلغة مفهومة، وكل واحدة مع جملتها الأصلية.",
           "search": "بحث", "stages": ["الوقاية", "الفحص", "العلاج", "مسار الرعاية"],
           "source": "المصدر", "seeking": "راجع الطبيب فوراً", "toc": "الفصول", "lang": "اللغة",
           "empty": "لا شيء مطابق.", "index": "فهرس للآلة", "feed": "RSS"},
    "ru": {"title": "Вики рекомендаций", "lead": "Понятные ответы, каждый с исходной фразой.",
           "search": "Поиск", "stages": ["Профилактика", "Скрининг", "Лечение", "Маршрут помощи"],
           "source": "Источник", "seeking": "Срочно к врачу", "toc": "Главы", "lang": "Язык",
           "empty": "Ничего не найдено.", "index": "Машиночитаемый индекс", "feed": "RSS"},
}

CSS = """
:root{--ink:#14201c;--muted:#5b6b64;--line:#dfe6e2;--bg:#fbfcfb;--card:#fff;--brand:#1f4d3d;--warn:#a3341f;--warnbg:#fdf1ee}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans SC","Noto Naskh Arabic",sans-serif}
a{color:var(--brand)}
header{position:sticky;top:0;z-index:5;background:rgba(251,252,251,.94);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
.wrap{max-width:880px;margin:0 auto;padding:0 20px}
.top{display:flex;flex-wrap:wrap;gap:12px;align-items:baseline;justify-content:space-between;padding:14px 0 10px}
h1{font-size:19px;margin:0;letter-spacing:-.01em}
.lead{color:var(--muted);font-size:13px;margin:2px 0 0}
.langs{display:flex;gap:6px;flex-wrap:wrap}
.langs button{border:1px solid var(--line);background:#fff;color:var(--muted);border-radius:999px;padding:5px 11px;font-size:13px;cursor:pointer}
.langs button[aria-pressed=true]{background:var(--brand);border-color:var(--brand);color:#fff}
nav{display:flex;gap:18px;padding:0 0 12px;overflow-x:auto}
nav button{border:0;background:none;color:var(--muted);font-size:14px;padding:4px 0;border-bottom:2px solid transparent;cursor:pointer;white-space:nowrap}
nav button[aria-pressed=true]{color:var(--ink);border-bottom-color:var(--brand);font-weight:600}
.search{padding:0 0 12px}
.search input{width:100%;padding:9px 12px;border:1px solid var(--line);border-radius:10px;background:#fff;font-size:14px}
main{padding:26px 0 8px}
.intro{color:var(--muted);margin:0 0 22px;max-width:60ch}
article{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 22px;margin:0 0 16px}
article h2{font-size:17px;margin:0 0 8px;letter-spacing:-.01em}
.meta{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 12px}
.chip{font-size:12px;color:var(--muted);border:1px solid var(--line);border-radius:999px;padding:2px 9px}
.chip.context{background:#f4f5f4}
.verdict{margin:0 0 14px}
.sect{margin:14px 0 0}
.sect h3{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:0 0 6px;font-weight:600}
ul{margin:0;padding-inline-start:20px}
li{margin:0 0 6px}
.flags{background:var(--warnbg);border-radius:10px;padding:12px 14px;color:var(--warn)}
.flags h3{color:var(--warn)}
details{margin:14px 0 0;border-top:1px dashed var(--line);padding-top:10px}
summary{cursor:pointer;font-size:13px;color:var(--muted)}
blockquote{margin:8px 0 0;padding:8px 12px;border-inline-start:3px solid var(--line);color:var(--muted);font-size:14px}
code{font-size:12px;background:#f2f4f3;padding:1px 6px;border-radius:6px;word-break:break-all}
.note{color:var(--muted);font-size:14px;margin:12px 0 0}
footer{border-top:1px solid var(--line);color:var(--muted);font-size:13px;padding:20px 0 40px;margin-top:24px}
footer .links{display:flex;gap:16px;margin-top:8px;flex-wrap:wrap}
[dir=rtl] .chip,[dir=rtl] li{line-height:1.9}
.empty{color:var(--muted);padding:30px 0}
""".strip()

JS = """
const S = window.__WIKI__;
const L = S.languages, C = S.chrome;
let lang = (localStorage.getItem('lang') || (navigator.language||'en').slice(0,2));
if (!L.includes(lang)) lang = L.includes('zh') && /zh/i.test(navigator.language) ? 'zh' : 'en';
let stage = localStorage.getItem('stage') || 'prevent';
let q = '';
const el = (t, cls) => { const e = document.createElement(t); if (cls) e.className = cls; return e; };

function renderChrome() {
  const c = C[lang];
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
  document.title = c.title;
  document.getElementById('title').textContent = c.title;
  document.getElementById('lead').textContent = c.lead;
  document.getElementById('q').placeholder = c.search;
  document.querySelectorAll('.langs button').forEach(b => b.setAttribute('aria-pressed', b.dataset.lang === lang));
  document.querySelectorAll('nav button').forEach((b, i) => {
    b.textContent = c.stages[i];
    b.setAttribute('aria-pressed', S.stages[i] === stage);
  });
  document.getElementById('intro').textContent = S.chapters[stage].intro[lang] || '';
  document.getElementById('footer-text').textContent = S.ui[lang].footer;
  document.getElementById('index-link').textContent = c.index;
  document.getElementById('feed-link').textContent = c.feed;
}

function entryNode(e, c) {
  const a = el('article');
  const h = el('h2'); h.textContent = e.title[lang]; a.appendChild(h);
  const m = el('div', 'meta');
  const t1 = el('span', 'chip'); t1.textContent = e.topic[lang]; m.appendChild(t1);
  const ctx = /no guideline|без цитат|بلا اقتباس|无原文引用|sin cita/i.test(e.tier[lang]);
  const t2 = el('span', 'chip' + (ctx ? ' context' : '')); t2.textContent = e.tier[lang]; m.appendChild(t2);
  a.appendChild(m);
  const v = el('p', 'verdict'); v.textContent = e.verdict[lang]; a.appendChild(v);
  if ((e.points[lang] || []).length) {
    const s = el('div', 'sect'); const hh = el('h3'); hh.textContent = S.ui[lang].labels.do;
    const ul = el('ul'); e.points[lang].forEach(p => { const li = el('li'); li.textContent = p; ul.appendChild(li); });
    s.appendChild(hh); s.appendChild(ul); a.appendChild(s);
  }
  if ((e.flags[lang] || []).length) {
    const s = el('div', 'sect flags'); const hh = el('h3'); hh.textContent = c.seeking;
    const ul = el('ul'); e.flags[lang].forEach(p => { const li = el('li'); li.textContent = '\\u{1F6A8} ' + p; ul.appendChild(li); });
    s.appendChild(hh); s.appendChild(ul); a.appendChild(s);
  }
  if (e.note[lang]) { const n = el('p', 'note'); n.textContent = e.note[lang]; a.appendChild(n); }
  if (e.sources.length) {
    const d = el('details'); const sm = el('summary'); sm.textContent = c.source + ' (' + e.sources.length + ')';
    d.appendChild(sm);
    e.sources.forEach(s => {
      const code = el('code'); code.textContent = s.file;
      const bq = el('blockquote'); bq.textContent = '\\u201C' + s.quote + '\\u201D';
      d.appendChild(code); d.appendChild(bq);
    });
    a.appendChild(d);
  }
  return a;
}

function render() {
  renderChrome();
  const box = document.getElementById('entries');
  box.innerHTML = '';
  const c = C[lang];
  const needle = q.trim().toLowerCase();
  const hits = S.chapters[stage].entries.filter(e => !needle ||
    JSON.stringify([e.title[lang], e.verdict[lang], e.points[lang], e.topic[lang]]).toLowerCase().includes(needle));
  if (!hits.length) { const p = el('p', 'empty'); p.textContent = c.empty; box.appendChild(p); return; }
  hits.forEach(e => box.appendChild(entryNode(e, c)));
}

document.querySelectorAll('.langs button').forEach(b => b.onclick = () => { lang = b.dataset.lang; localStorage.setItem('lang', lang); render(); });
document.querySelectorAll('nav button').forEach((b, i) => b.onclick = () => { stage = S.stages[i]; localStorage.setItem('stage', stage); render(); });
document.getElementById('q').oninput = e => { q = e.target.value; render(); };
render();
""".strip()


def build() -> Path:
    src = json.loads(SOURCE.read_text("utf8"))
    chapters = {}
    for stage, ch in src["chapters"].items():
        chapters[stage] = {"title": ch["title"], "intro": ch["intro"], "entries": ch["entries"]}
    payload = {
        "languages": src["languages"],
        "stages": [s for s in ("prevent", "screen", "treat", "system")],
        "ui": {lang: {"labels": src["ui"][lang]["labels"], "footer": src["ui"][lang]["footer"]}
               for lang in src["languages"]},
        "chapters": chapters,
        "chrome": CHROME,
        "stage": "prevent",
    }
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

    langs = "".join(
        f'<button type="button" data-lang="{lang}">{NAMES[lang]}</button>' for lang in src["languages"])
    nav = "".join('<button type="button"></button>' for _ in payload["stages"])
    total = sum(len(c["entries"]) for c in chapters.values())

    html = f"""<!doctype html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Health guideline wiki</title>
<meta name="description" content="Plain-language answers to common health questions, each one citing the guideline sentence it comes from. {total} entries, five languages.">
<meta property="og:title" content="Health guideline wiki">
<meta property="og:description" content="{total} plain-language answers across prevention, screening, treatment and the care pathway — every claim tied to a quotable source.">
<meta property="og:type" content="website">
<meta property="og:url" content="https://eloco.github.io/guideline-atlas/wiki/">
<style>{CSS}</style>
</head>
<body>
<header>
  <div class="wrap">
    <div class="top">
      <div>
        <h1 id="title">Health guideline wiki</h1>
        <p class="lead" id="lead"></p>
      </div>
      <div class="langs" role="group">{langs}</div>
    </div>
    <nav>{nav}</nav>
    <div class="search"><input id="q" type="search" autocomplete="off"></div>
  </div>
</header>
<main class="wrap">
  <p class="intro" id="intro"></p>
  <div id="entries"></div>
</main>
<footer>
  <div class="wrap">
    <div id="footer-text"></div>
    <div class="links">
      <a href="../">Index</a>
      <a href="../index.json" id="index-link"></a>
      <a href="../feed.xml" id="feed-link"></a>
    </div>
  </div>
</footer>
<script>window.__WIKI__={data};</script>
<script>{JS}</script>
</body>
</html>
"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, "utf8")
    return OUT


if __name__ == "__main__":
    p = build()
    print(f"wrote {p.relative_to(ROOT)} ({p.stat().st_size // 1024} KB)")
