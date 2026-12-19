# Guideline Atlas（指南图谱）

🌐 [English](README.md) · **中文** · [日本語](README.ja.md) · [العربية](README.ar.md) · [Русский](README.ru.md)

![screenshot](docs/screenshot.png)

[![健康指南 wiki](https://img.shields.io/badge/%E6%89%93%E5%BC%80%E5%81%A5%E5%BA%B7%E6%8C%87%E5%8D%97%20wiki-36%20%E6%9D%A1-1f4d3d?style=for-the-badge&logo=gitbook&logoColor=white)](https://github.com/Eloco/guideline-atlas/wiki/Home-zh)

一个每日更新的权威临床指南索引——心血管、代谢、呼吸、预防服务等——以可检索的静态目录和 RSS 订阅形式发布。

**健康指南 wiki**——人话版结论，每条都挂着英文原句：[English](https://github.com/Eloco/guideline-atlas/wiki) · [中文](https://github.com/Eloco/guideline-atlas/wiki/Home-zh) · [日本語](https://github.com/Eloco/guideline-atlas/wiki/Home-ja) · [العربية](https://github.com/Eloco/guideline-atlas/wiki/Home-ar) · [Русский](https://github.com/Eloco/guideline-atlas/wiki/Home-ru)

它不托管指南，只追踪指南：谁在何时发布了什么，官方全文在哪里。仅在出版方允许时才镜像 PDF。

## 产出什么

- `data/index.json` — 结构化索引（标题、机构、发布日期、DOI、官方链接、可用 PDF）
- `docs/index.html` — 静态检索页，由 GitHub Pages 提供服务
- `docs/feed.xml` — 最新 20 条新增，可在任意 RSS 客户端阅读
- 可选 `pdf/*.pdf` — 作为 release 附件发布，永不提交进 git 历史

## 架构：引擎与数据分离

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

运行时，workflow 通过**只读 deploy key** 克隆私有引擎，把采集到的数据写入本仓库，并在任务结束前删除引擎的检出。公开仓库不含任何采集逻辑，其 git 历史中也从未有过。

如果你不需要这种分离，把 `harvester/` 留在本仓库即可——没有 `ENGINE_KEY` 时，workflow 会自动回退到单仓库模式。

## 安装配置

1. 创建 `guideline-atlas`（公开）和 `guideline-engine`（私有）。
2. 把 `run.py` 和 `harvester/` 推送到引擎仓库：`bash scripts/split_engine.sh git@github.com:<you>/guideline-engine.git`
3. 在 `guideline-atlas` → Settings → Secrets and variables → Actions 中：
   - Secret `ENGINE_KEY`（**推荐**）：生成一对专用 deploy key，公钥添加到 `guideline-engine` → Settings → Deploy keys 并勾选*只读*，私钥存为此 secret。
   - 备选 Secret `HARVESTER_PAT`：一个仅限引擎仓库、具有 `Contents: Read` 权限的细粒度 token。
   - Variable `HARVESTER_REPO`：`<you>/guideline-engine`。
4. Settings → Pages → Source：**GitHub Actions**。
5. 手动运行一次 workflow，确认 `data/index.json` 已提交且 Pages 已上线。

单仓库模式：跳过第 2–3 步，把 `harvester/` 提交到本仓库，删除 secret。

## 本地运行

```bash
python3 run.py --data-dir data --docs-dir docs            # incremental
python3 run.py --only pubmed --pubmed-limit 30            # one source only
python3 run.py --download-pdf --pdf-dir pdf --max-pdf-mb 30
```

无第三方依赖。Python 3.11+ 足够；可在裸 GitHub Actions runner 上运行。

## 数据源与适配器

| id | 数据源 | 方式 | 说明 |
|---|---|---|---|
| `pubmed` | NCBI E-utilities | 官方 API | 主干。`practice guideline[pt]` + 期刊白名单 + 近 3 年：JACC、Circulation、Eur Heart J、Diabetes Care、Chest、JAMA、BMJ 等 |
| `uspstf` | USPSTF | HTML | A/B 级预防服务推荐——预防领域最硬的证据 |
| `esc` | ESC | HTML | ESC 现行指南落地页 |
| `who` | WHO | HTML | WHO 指南出版列表 |
| `gold` | GOLD | HTML | 年度 COPD 报告 |
| `nice` / `gina` | NICE / GINA | 默认禁用 | 两者对非浏览器 UA 全站返回 403。为尊重其条款保持禁用；启用风险自负 |

新增一个机构页面只需在 `harvester/sources.json` 中加一个配置块：

```json
{
  "id": "kdigo", "name": "KDIGO", "org": "KDIGO",
  "index": ["https://kdigo.org/guidelines/"],
  "include": ["kdigo.org/guidelines/.*/"],
  "exclude": ["/guidelines/$"],
  "title_match": "guideline"
}
```

`include` / `exclude` 是应用于绝对 URL 的正则；`title_match` 过滤锚文本。随后抓取条目页以补全标题、发布日期和 `.pdf` 链接。

## 使用索引

三种只读入口：

- **静态页**：<https://eloco.github.io/guideline-atlas/>
- **RSS**：<https://eloco.github.io/guideline-atlas/feed.xml>
- **MCP**：`mcp/server.py` — 一个无依赖的 stdio 服务器，把已发布索引暴露为四个工具，任意 MCP 客户端（Claude Desktop、Cursor、Continue 等）可直接查询指南。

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

暴露的工具：`search_guidelines`（按标题/机构/年份过滤）、`get_guideline`（按 key、DOI、slug 或 PubMed id）、`list_organizations`、`stats`。传 `--index ./data/index.json` 可读取本地副本而非托管版；`GUIDELINE_ATLAS_INDEX` 环境变量效果相同。

## 合规

- 默认遵守 `robots.txt`，每个主机串行间隔两秒。NCBI 按其 API 条款调用（≤3 请求/秒，带 `tool` 和 `email` 标识）。
- 不强攻 Cloudflare 之后的站点（JACC 的 `doi/pdf` 链接）：元数据来自 PubMed，全文留在官方页面。
- 仓库仅存储元数据和官方链接。PDF 仅在允许抓取时镜像，并作为 release 附件存在而非 git 对象。
- 指南文本版权归 ACC/AHA、ESC、WHO 等所有。这是一个导航层，不是替代品。

## 数据规则

这个仓库里有两种东西是"主张"而不是"代码"，两者都由脚本先检查过：

```bash
python3 scripts/validate.py        # 结构规则：每次 push 都跑
python3 scripts/check_links.py     # 可达性：每周一次，只出报告
```

`validate.py` 把本来只写在文档里的规则变成会失败的检查：索引行必须有可用 URL 和规范日期、`kind` 必须在封闭词表内、wiki 每章条数必须与 `_Sidebar.md` 一致，并且**每条 wiki 条目要么给出原文引用，要么明确声明自己没有引用**。wiki 的五个语言版本按标题数互相比对——某一语言悄悄少了两条，评审是看不出来的。

`check_links.py` 巡检 120 条已发布链接，结果写进 `data/links.csv`（不入库）。它给三种判定，而不是两种：

| 判定 | 含义 | 处理 |
|---|---|---|
| `ok` | 2xx/3xx | 无 |
| `warn` | 403/405/429/449/451/503、超时、或换条路能通的 | 无 —— 这是网络或反爬的事实，不是死链 |
| `fail` | 404/410，或两条路都不通 | 修记录 |

内置两条操作规则：**按主机限速，而不是全局并发**（八个 worker 打同一个出版方，会制造出看起来像死链的连接重置）；**超时从来不是结论**——先重试，再走代理重试（`--proxy http://127.0.0.1:7890`）。

多机协作规则：同一时间只在一台机器上有工作副本。第一次编辑前 `git pull --rebase`，最后一次推送前跑 `python3 scripts/validate.py`——一个过期的克隆如果把重建的 `docs/wiki/index.html` 推上去，会静默回滚掉别人的章节。

## 维护说明

- `seed.json` 是必备清单，每次运行都会合并，即使所有爬虫失败索引也不会为空。
- 去重键优先 DOI，否则用规范化标题指纹。已有条目永不覆盖——只回填空白字段。
- 要添加译本、患者版或幻灯片，在 `run.py` 的 enrich 步骤加一个字段，`site.py` 会自动渲染。
- 采集每天 05:17 UTC 运行，运行摘要写入 commit message 以便追溯。

## 许可与免责声明

索引数据与生成页面：CC BY 4.0（见 `LICENSE`）。指南全文版权归其出版方所有。本目录仅供导航与研究，不是医疗建议。
