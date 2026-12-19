# Guideline Atlas (Атлас руководств)

🌐 [English](README.md) · [中文](README.zh.md) · [日本語](README.ja.md) · [العربية](README.ar.md) · **Русский**

![screenshot](docs/screenshot.png)

[![Вики здоровья](https://img.shields.io/badge/%D0%9E%D1%82%D0%BA%D1%80%D1%8B%D1%82%D1%8C%20%D0%B2%D0%B8%D0%BA%D0%B8-36%20%D0%B7%D0%B0%D0%BF%D0%B8%D1%81%D0%B5%D0%B9-1f4d3d?style=for-the-badge&logo=gitbook&logoColor=white)](https://github.com/Eloco/guideline-atlas/wiki/Home-ru)

Ежедневно обновляемый индекс авторитетных клинических руководств — сердечно-сосудистые, метаболические, респираторные, профилактические услуги и другое — публикуемый как поисковый статический каталог с RSS-лентой.
**Вики рекомендаций** — понятные ответы, каждый пункт со ссылкой на исходную фразу: [English](https://github.com/Eloco/guideline-atlas/wiki) · [中文](https://github.com/Eloco/guideline-atlas/wiki/Home-zh) · [日本語](https://github.com/Eloco/guideline-atlas/wiki/Home-ja) · [العربية](https://github.com/Eloco/guideline-atlas/wiki/Home-ar) · [Русский](https://github.com/Eloco/guideline-atlas/wiki/Home-ru)

Он не хранит руководства, а отслеживает их: кто что опубликовал, когда и где находится официальный полный текст. PDF зеркалируются только там, где издатель это разрешает.

## Что он производит

- `data/index.json` — структурированный индекс (название, организация, дата публикации, DOI, официальный URL, доступный PDF)
- `docs/index.html` — статическая страница поиска, обслуживается GitHub Pages
- `docs/feed.xml` — последние 20 добавлений, читается в любом RSS-клиенте
- необязательно `pdf/*.pdf` — публикуются как вложения релизов, никогда не коммитятся в историю git

## Архитектура: движок и данные разделены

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

Во время выполнения workflow клонирует приватный движок через **deploy key только для чтения**, записывает собранные данные в этот репозиторий и удаляет checkout движка до завершения задания. Публичный репозиторий не содержит логики сбора, и в его истории git её никогда не было.

Если такое разделение не нужно, оставьте `harvester/` в этом репозитории — без `ENGINE_KEY` workflow автоматически перейдёт в однорепозиторный режим.

## Настройка

1. Создайте `guideline-atlas` (публичный) и `guideline-engine` (приватный).
2. Отправьте `run.py` и `harvester/` в репозиторий движка: `bash scripts/split_engine.sh git@github.com:<you>/guideline-engine.git`
3. В `guideline-atlas` → Settings → Secrets and variables → Actions:
   - Secret `ENGINE_KEY` (**рекомендуется**): сгенерируйте отдельную пару deploy-ключей, добавьте публичный ключ в `guideline-engine` → Settings → Deploy keys с отмеченным *read-only*, сохраните приватный ключ как этот secret.
   - Альтернативный Secret `HARVESTER_PAT`: fine-grained токен с `Contents: Read`, ограниченный только репозиторием движка.
   - Variable `HARVESTER_REPO`: `<you>/guideline-engine`.
4. Settings → Pages → Source: **GitHub Actions**.
5. Запустите workflow один раз вручную и убедитесь, что `data/index.json` закоммичен, а Pages работает.

Однорепозиторный режим: пропустите шаги 2–3, закоммитьте `harvester/` сюда, удалите secret.

## Локальный запуск

```bash
python3 run.py --data-dir data --docs-dir docs            # incremental
python3 run.py --only pubmed --pubmed-limit 30            # one source only
python3 run.py --download-pdf --pdf-dir pdf --max-pdf-mb 30
```

Никаких сторонних зависимостей. Достаточно Python 3.11+; работает на чистом раннере GitHub Actions.

## Источники и адаптеры

| id | Источник | Метод | Примечания |
|---|---|---|---|
| `pubmed` | NCBI E-utilities | официальный API | Основа. `practice guideline[pt]` + белый список журналов + последние 3 года: JACC, Circulation, Eur Heart J, Diabetes Care, Chest, JAMA, BMJ и другие |
| `uspstf` | USPSTF | HTML | Рекомендации профилактических услуг класса A/B — самые твёрдые доказательства в профилактике |
| `esc` | ESC | HTML | Страницы действующих руководств ESC |
| `who` | WHO | HTML | Список публикаций руководств ВОЗ |
| `gold` | GOLD | HTML | Ежегодный отчёт по ХОБЛ |
| `nice` / `gina` | NICE / GINA | отключены по умолчанию | Оба возвращают 403 для небраузерных user agent по всему сайту. Оставлены отключёнными из уважения к их условиям; включайте на свой риск |

Добавление страницы учреждения требует одного блока в `harvester/sources.json`:

```json
{
  "id": "kdigo", "name": "KDIGO", "org": "KDIGO",
  "index": ["https://kdigo.org/guidelines/"],
  "include": ["kdigo.org/guidelines/.*/"],
  "exclude": ["/guidelines/$"],
  "title_match": "guideline"
}
```

`include` / `exclude` — регулярные выражения, применяемые к абсолютным URL; `title_match` фильтрует текст ссылок. Затем страницы элементов загружаются, чтобы заполнить название, дату публикации и ссылки `.pdf`.

## Использование индекса

Три входа, все только для чтения:

- **Статическая страница**: <https://eloco.github.io/guideline-atlas/>
- **RSS**: <https://eloco.github.io/guideline-atlas/feed.xml>
- **MCP**: `mcp/server.py` — stdio-сервер без зависимостей, который предоставляет опубликованный индекс как четыре инструмента, поэтому любой MCP-клиент (Claude Desktop, Cursor, Continue, ...) может запрашивать руководства напрямую.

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

Предоставляемые инструменты: `search_guidelines` (фильтр по названию / организации / году), `get_guideline` (по ключу, DOI, slug или PubMed id), `list_organizations`, `stats`. Передайте `--index ./data/index.json`, чтобы читать локальную копию вместо хостинговой; `GUIDELINE_ATLAS_INDEX` делает то же через окружение.

## Соответствие правилам

- `robots.txt` соблюдается по умолчанию, с двухсекундной последовательной паузой на хост. NCBI вызывается по условиям его API (≤3 запроса в секунду, с идентификаторами `tool` и `email`).
- Сайты за Cloudflare (ссылки `doi/pdf` JACC) не штурмуются: метаданные берутся из PubMed, полный текст остаётся на официальной странице.
- Репозиторий хранит только метаданные и официальные URL. PDF зеркалируются исключительно там, где разрешён краулинг, и живут как вложения релизов, а не объекты git.
- Текст руководств защищён авторским правом ACC/AHA, ESC, WHO и других. Это навигационный слой, а не замена.

## Правила данных

В этом репозитории две вещи являются утверждениями, а не кодом, и обе проверяются скриптом раньше, чем им кто-то поверит:

```bash
python3 scripts/validate.py        # структура: на каждый push
python3 scripts/check_links.py     # доступность: раз в неделю, только отчёт
```

`validate.py` превращает в падающую проверку то, что иначе остаётся словами: у строки индекса должен быть рабочий URL и нормализованная дата, `kind` остаётся внутри закрытого словаря, число записей в главе вики должно совпадать с `_Sidebar.md`, и **каждая запись вики либо цитирует фразу источника, либо прямо объявляет, что цитаты нет**. Пять языковых версий сравниваются по числу заголовков: глава, тихо потерявшая две записи по-испански, при ревью невидима.

`check_links.py` обходит 120 опубликованных ссылок и пишет `data/links.csv` (не коммитится). Вердиктов три, а не два:

| вердикт | значение | действие |
|---|---|---|
| `ok` | 2xx/3xx | нет |
| `warn` | 403/405/429/449/451/503, таймаут или успех по другому маршруту | нет — это факт о сети или о защите от ботов, а не мёртвая ссылка |
| `fail` | 404/410 или недоступность на обоих маршрутах | исправить запись |

Заложены два рабочих правила: **ограничение по хосту вместо общей параллельности** (восемь потоков в одного издателя создают обрывы, похожие на мёртвые ссылки), и **таймаут — не приговор**: сначала повтор, затем повтор через прокси, если он задан (`--proxy http://127.0.0.1:7890`).

Правило нескольких машин: одна рабочая копия в момент времени. `git pull --rebase` перед первой правкой и `python3 scripts/validate.py` перед последним push — устаревший клон, отправивший пересобранный `docs/wiki/index.html`, молча откатит чужую главу.

## Заметки по сопровождению

- `seed.json` — список обязательных элементов, объединяемый при каждом запуске, чтобы индекс никогда не был пуст, даже если все краулеры упадут.
- Ключ дедупликации — сначала DOI, иначе нормализованный отпечаток названия. Существующие записи никогда не перезаписываются — заполняются только пустые поля.
- Чтобы добавить переводные издания, версии для пациентов или слайды, добавьте поле на шаге enrich в `run.py`, и `site.py` отрендерит его автоматически.
- Сбор запускается ежедневно в 05:17 UTC, сводка запуска — в сообщении коммита для отслеживаемости.

## Лицензия и отказ от ответственности

Данные индекса и сгенерированные страницы: CC BY 4.0 (см. `LICENSE`). Полные тексты руководств остаются © их издателей. Этот каталог предназначен только для навигации и исследований и не является медицинской рекомендацией.
