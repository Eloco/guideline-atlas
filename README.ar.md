# Guideline Atlas (أطلس الإرشادات)

🌐 [English](README.md) · [中文](README.zh.md) · [日本語](README.ja.md) · **العربية** · [Русский](README.ru.md)

![screenshot](docs/screenshot.png)

[![ويكي الأدلة الصحية](https://img.shields.io/badge/%D8%A7%D9%81%D8%AA%D8%AD%20%D9%88%D9%8A%D9%83%D9%8A%20%D8%A7%D9%84%D8%A3%D8%AF%D9%84%D8%A9-36%20%D9%85%D8%AF%D8%AE%D9%84%D8%A7%D9%8B-1f4d3d?style=for-the-badge&logo=gitbook&logoColor=white)](https://github.com/Eloco/guideline-atlas/wiki/Home-ar)

فهرس يُحدَّث يوميًا للإرشادات السريرية الموثوقة — القلب والأوعية الدموية، والأيض، والجهاز التنفسي، والخدمات الوقائية وغيرها — يُنشر ككتالوج ثابت قابل للبحث مع خلاصة RSS.
**ويكي الأدلة الصحية** — خلاصات بلغة مفهومة وكل استنتاج يذكر جمله الأصلي: [English](https://github.com/Eloco/guideline-atlas/wiki) · [中文](https://github.com/Eloco/guideline-atlas/wiki/Home-zh) · [日本語](https://github.com/Eloco/guideline-atlas/wiki/Home-ja) · [العربية](https://github.com/Eloco/guideline-atlas/wiki/Home-ar) · [Русский](https://github.com/Eloco/guideline-atlas/wiki/Home-ru)

هو لا يستضيف الإرشادات، بل يتتبعها: من نشر ماذا، ومتى، وأين يوجد النص الكامل الرسمي. تُنسخ ملفات PDF فقط حيث يسمح الناشر بذلك.

## ما ينتجه

- `data/index.json` — فهرس منظم (العنوان، المنظمة، تاريخ النشر، DOI، الرابط الرسمي، PDF المتاح)
- `docs/index.html` — صفحة بحث ثابتة، تخدمها GitHub Pages
- `docs/feed.xml` — أحدث 20 إضافة، قابلة للقراءة في أي عميل RSS
- اختياريًا `pdf/*.pdf` — تُنشر كمرفقات إصدار، ولا تُحفظ أبدًا في سجل git

## المعمارية: المحرك والبيانات منفصلان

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

عند التشغيل، يستنسخ سير العمل المحرك الخاص عبر **مفتاح نشر للقراءة فقط**، ويكتب البيانات المحصودة في هذا المستودع، ويحذف نسخة المحرك قبل انتهاء المهمة. المستودع العام لا يحتوي على أي منطق زحف، ولم يحتوِ سجل git الخاص به على ذلك أبدًا.

إذا لم تكن بحاجة إلى هذا الفصل، أبقِ `harvester/` في هذا المستودع — فبدون `ENGINE_KEY` يعود سير العمل تلقائيًا إلى وضع المستودع الواحد.

## الإعداد

1. أنشئ `guideline-atlas` (عام) و`guideline-engine` (خاص).
2. ادفع `run.py` و`harvester/` إلى مستودع المحرك: `bash scripts/split_engine.sh git@github.com:<you>/guideline-engine.git`
3. في `guideline-atlas` ← Settings ← Secrets and variables ← Actions:
   - السر `ENGINE_KEY` (**موصى به**): أنشئ زوج مفاتيح نشر مخصصًا، وأضف المفتاح العام إلى `guideline-engine` ← Settings ← Deploy keys مع تحديد *للقراءة فقط*، وخزّن المفتاح الخاص كهذا السر.
   - السر البديل `HARVESTER_PAT`: رمز دقيق الصلاحيات بصلاحية `Contents: Read`، مقتصر على مستودع المحرك فقط.
   - المتغير `HARVESTER_REPO`: `<you>/guideline-engine`.
4. Settings ← Pages ← Source: **GitHub Actions**.
5. شغّل سير العمل مرة يدويًا وتأكد من حفظ `data/index.json` وأن Pages تعمل.

وضع المستودع الواحد: تخطَّ الخطوتين 2–3، واحفظ `harvester/` هنا، واحذف السر.

## التشغيل محليًا

```bash
python3 run.py --data-dir data --docs-dir docs            # incremental
python3 run.py --only pubmed --pubmed-limit 30            # one source only
python3 run.py --download-pdf --pdf-dir pdf --max-pdf-mb 30
```

لا توجد تبعيات خارجية. يكفي Python 3.11+؛ ويعمل على مشغّل GitHub Actions مجرد.

## المصادر والمحولات

| المعرف | المصدر | الطريقة | ملاحظات |
|---|---|---|---|
| `pubmed` | NCBI E-utilities | واجهة برمجة رسمية | العمود الفقري. `practice guideline[pt]` + قائمة مجلات مسموحة + آخر 3 سنوات: JACC وCirculation وEur Heart J وDiabetes Care وChest وJAMA وBMJ وغيرها |
| `uspstf` | USPSTF | HTML | توصيات الخدمات الوقائية من الدرجة A/B — أقوى الأدلة في الوقاية |
| `esc` | ESC | HTML | صفحات إرشادات ESC الحالية |
| `who` | WHO | HTML | قائمة منشورات إرشادات منظمة الصحة العالمية |
| `gold` | GOLD | HTML | التقرير السنوي لمرض الانسداد الرئوي المزمن (COPD) |
| `nice` / `gina` | NICE / GINA | معطّل افتراضيًا | كلاهما يعيد 403 لوكلاء المستخدم غير المتصفح على مستوى الموقع. تُرك معطلًا احترامًا لشروطهما؛ فعّله على مسؤوليتك |

إضافة صفحة مؤسسة تتطلب كتلة واحدة في `harvester/sources.json`:

```json
{
  "id": "kdigo", "name": "KDIGO", "org": "KDIGO",
  "index": ["https://kdigo.org/guidelines/"],
  "include": ["kdigo.org/guidelines/.*/"],
  "exclude": ["/guidelines/$"],
  "title_match": "guideline"
}
```

`include` / `exclude` تعبيرات نمطية تُطبق على الروابط المطلقة؛ و`title_match` يصفّي نص الرابط. ثم تُجلب صفحات العناصر لملء العنوان وتاريخ النشر وروابط `.pdf`.

## استخدام الفهرس

ثلاث طرق للدخول، كلها للقراءة فقط:

- **الصفحة الثابتة**: <https://eloco.github.io/guideline-atlas/>
- **RSS**: <https://eloco.github.io/guideline-atlas/feed.xml>
- **MCP**: `mcp/server.py` — خادم stdio بلا تبعيات يعرض الفهرس المنشور كأربع أدوات، بحيث يمكن لأي عميل MCP (Claude Desktop أو Cursor أو Continue...) الاستعلام عن الإرشادات مباشرة.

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

الأدوات المعروضة: `search_guidelines` (تصفية حسب العنوان / المنظمة / السنة)، و`get_guideline` (حسب المفتاح أو DOI أو slug أو معرف PubMed)، و`list_organizations`، و`stats`. مرّر `--index ./data/index.json` لقراءة نسخة محلية بدل المستضافة؛ و`GUIDELINE_ATLAS_INDEX` يفعل الشيء نفسه عبر البيئة.

## الامتثال

- يُحترم `robots.txt` افتراضيًا، مع إيقاع تسلسلي مدته ثانيتان لكل مضيف. يُستدعى NCBI بموجب شروط واجهته (≤3 طلبات في الثانية، مع معرفي `tool` و`email`).
- المواقع خلف Cloudflare (روابط `doi/pdf` الخاصة بـ JACC) لا تُهاجم: تأتي البيانات الوصفية من PubMed، ويبقى النص الكامل على الصفحة الرسمية.
- يخزن المستودع البيانات الوصفية والروابط الرسمية فقط. تُنسخ ملفات PDF فقط حيث يُسمح بالزحف، وتعيش كمرفقات إصدار لا ككائنات git.
- نص الإرشادات محمي بحقوق نشر ACC/AHA وESC وWHO وغيرها. هذه طبقة تنقل، وليست بديلًا.

## قواعد البيانات

هناك نوعان من الأشياء في هذا المستودع يُعدّان «ادعاءً» لا «كوداً»، وكلاهما يُفحص بسكربت قبل أن يثق به أحد:

```bash
python3 scripts/validate.py        # قواعد البنية: يعمل عند كل push
python3 scripts/check_links.py     # إمكانية الوصول: أسبوعيًا، تقرير فقط
```

يفرض `validate.py` ما تكتفي الوثائق بذكره: كل صف في الفهرس يجب أن يحمل رابطًا صالحًا وتاريخًا موحّدًا، و`kind` داخل مفردات مغلقة، وعدد مداخل كل فصل في الويكي يجب أن يطابق `_Sidebar.md`، و**كل مدخل في الويكي إما يقتبس جملة من المصدر أو يعلن صراحةً أنه بلا اقتباس**. وتُقارن النسخ الخمس باللغات بعدد العناوين، لأن فصلًا فقد مدخلين في الإسبانية لا يظهر في المراجعة.

يمسح `check_links.py` الروابط المنشورة (120) ويكتب النتيجة في `data/links.csv` (غير مُودَع). والأحكام ثلاثة لا اثنان:

| الحكم | المعنى | الإجراء |
|---|---|---|
| `ok` | 2xx/3xx | لا شيء |
| `warn` | 403/405/429/449/451/503 أو مهلة أو نجاح عبر مسار آخر | لا شيء — هذه حقيقة عن الشبكة أو عن مكافحة الروبوتات، ليست رابطًا ميتًا |
| `fail` | 404/410 أو فشل في المسارين | أصلح السجل |

قاعدتان عمليتان مبنيتان في السكربت: **تقييد المعدّل لكل مضيف بدل التوازي الشامل** (ثمانية عمال على ناشر واحد يصنعون انقطاعات تشبه الروابط الميتة)، و**المهلة ليست حكماً** — يُعاد المحاولة، ثم يُعاد عبر وسيط إن وُجد (`--proxy http://127.0.0.1:7890`).

قاعدة الأجهزة المتعددة: نسخة عمل واحدة في وقت واحد. `git pull --rebase` قبل أول تعديل، و`python3 scripts/validate.py` قبل آخر دفع — نسخة قديمة تدفع `docs/wiki/index.html` مُعاد بناؤه ستحذف فصل غيرك بصمت.

## ملاحظات الصيانة

- `seed.json` هي قائمة العناصر الضرورية، تُدمج في كل تشغيل بحيث لا يكون الفهرس فارغًا أبدًا حتى لو فشلت كل الزواحف.
- مفتاح إزالة التكرار هو DOI أولًا، وإلا بصمة عنوان مُطبَّعة. لا تُستبدل الإدخالات الموجودة أبدًا — تُملأ الحقول الفارغة فقط.
- لإضافة طبعات مترجمة أو نسخ للمرضى أو عروض تقديمية، أضف حقلًا في خطوة الإثراء في `run.py` وسيعرضه `site.py` تلقائيًا.
- يعمل الحصاد يوميًا في 05:17 UTC، مع ملخص التشغيل في رسالة الحفظ لقابلية التتبع.

## الترخيص وإخلاء المسؤولية

بيانات الفهرس والصفحات المُولّدة: CC BY 4.0 (انظر `LICENSE`). تبقى النصوص الكاملة للإرشادات © ناشريها. هذا الكتالوج مخصص للتنقل والبحث فقط وليس نصيحة طبية.
