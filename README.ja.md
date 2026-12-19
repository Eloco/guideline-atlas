# Guideline Atlas

🌐 [English](README.md) · [中文](README.zh.md) · **日本語** · [العربية](README.ar.md) · [Русский](README.ru.md)

![screenshot](docs/screenshot.png)

[![Health wiki](https://img.shields.io/badge/%E5%81%A5%E5%BA%B7%E3%82%AC%E3%82%A4%E3%83%89%20wiki-36%20%E9%A0%85%E7%9B%AE-1f4d3d?style=for-the-badge&logo=gitbook&logoColor=white)](https://github.com/Eloco/guideline-atlas/wiki/Home-ja)

権威ある臨床ガイドライン——循環器、代謝、呼吸器、予防サービスなど——を毎日更新する索引です。検索できる静的カタログと RSS フィードとして公開しています。

**Health wiki** — 平易な言葉の答え、どの結論にも原文の一句が付きます：[English](https://github.com/Eloco/guideline-atlas/wiki) · [中文](https://github.com/Eloco/guideline-atlas/wiki/Home-zh) · [日本語](https://github.com/Eloco/guideline-atlas/wiki/Home-ja) · [العربية](https://github.com/Eloco/guideline-atlas/wiki/Home-ar) · [Русский](https://github.com/Eloco/guideline-atlas/wiki/Home-ru)

ガイドラインを置くのではなく、追いかけます。誰が、いつ、何を出し、公式の全文がどこにあるか。PDF のミラーは出版者が許す範囲でのみ行います。

## 何を生成するか

- `data/index.json` — 構造化インデックス（タイトル、団体、公開日、DOI、公式 URL、入手可能な PDF）
- `docs/index.html` — GitHub Pages が配信する静的検索ページ
- `docs/feed.xml` — 直近 20 件の追加分。どの RSS クライアントでも読めます
- 任意の `pdf/*.pdf` — リリースアセットとして公開し、git 履歴には決して入れません

## 構成：エンジンとデータを分ける

```
guideline-atlas/            # 公開リポジトリ — データ、ページ、薄いワークフロー1本
├── .github/workflows/harvest.yml
├── data/index.json         # ボットがコミットする
├── docs/                   # GitHub Pages
└── pdf/                    # 任意、リリースアセットのみ

guideline-engine/           # 非公開リポジトリ — 収集コードはすべてここ
├── run.py
└── harvester/
    ├── net.py              HTTP、レート制限、robots
    ├── robots.py
    ├── extract.py          軽量な HTML 抽出
    ├── pubmed.py           E-utilities アダプタ
    ├── hubs.py             汎用の機関ページアダプタ
    ├── store.py            DOI による重複排除、増分マージ
    ├── site.py             静的ページ / RSS 生成
    ├── sources.json        ソース設定
    └── seed.json           厳選した必須リスト
```

実行時、ワークフローは**読み取り専用のデプロイキー**で非公開エンジンを clone し、収集したデータをこのリポジトリに書き、ジョブ終了前にエンジンのチェックアウトを削除します。公開リポジトリに収集ロジックはなく、git 履歴にも一度も入っていません。

この分離が不要なら、`harvester/` をこのリポジトリに置いたままで構いません。`ENGINE_KEY` が無ければ、ワークフローは自動的に単一リポジトリ方式に切り替わります。

## セットアップ

1. `guideline-atlas`（公開）と `guideline-engine`（非公開）を作成します。
2. `run.py` と `harvester/` をエンジン側へ push：`bash scripts/split_engine.sh git@github.com:<you>/guideline-engine.git`
3. `guideline-atlas` → Settings → Secrets and variables → Actions：
   - シークレット `ENGINE_KEY`（**推奨**）：専用のデプロイキーペアを作り、公開鍵を `guideline-engine` → Settings → Deploy keys に *read-only* をチェックして登録、秘密鍵をこのシークレットに入れます。
   - 代替のシークレット `HARVESTER_PAT`：エンジンリポジトリだけに絞った `Contents: Read` の fine-grained トークン。
   - 変数 `HARVESTER_REPO`：`<you>/guideline-engine`。
4. Settings → Pages → Source：**GitHub Actions**。
5. ワークフローを一度手動で実行し、`data/index.json` がコミットされ Pages が公開されたことを確認します。

単一リポジトリ方式：手順 2〜3 を飛ばし、`harvester/` をここにコミットし、シークレットを削除します。

## ローカル実行

```bash
python3 run.py --data-dir data --docs-dir docs            # 増分
python3 run.py --only pubmed --pubmed-limit 30            # 単一ソースのみ
python3 run.py --download-pdf --pdf-dir pdf --max-pdf-mb 30
```

サードパーティ依存はありません。Python 3.11 以上で足り、素の GitHub Actions ランナーで動きます。

## ソースとアダプタ

| id | ソース | 方法 | 備考 |
|---|---|---|---|
| `pubmed` | NCBI E-utilities | 公式 API | 背骨。`practice guideline[pt]` ＋ ジャーナル許可リスト ＋ 直近3年：JACC、Circulation、Eur Heart J、Diabetes Care、Chest、JAMA、BMJ など |
| `uspstf` | USPSTF | HTML | A/B グレードの予防サービス勧告——予防領域で最も固い根拠 |
| `esc` | ESC | HTML | ESC 現行ガイドラインのランディングページ |
| `who` | WHO | HTML | WHO ガイドライン公開リスト |
| `gold` | GOLD | HTML | 年次 COPD レポート |
| `nice` / `gina` | NICE / GINA | 既定で無効 | どちらも非ブラウザの UA をサイト全体で 403 にします。規約を尊重して無効のままにしています。有効化は自己責任で |

機関ページの追加は `harvester/sources.json` に 1 ブロック書くだけです：

```json
{
  "id": "kdigo", "name": "KDIGO", "org": "KDIGO",
  "index": ["https://kdigo.org/guidelines/"],
  "include": ["kdigo.org/guidelines/.*/"],
  "exclude": ["/guidelines/$"],
  "title_match": "guideline"
}
```

`include` / `exclude` は絶対 URL に当てる正規表現、`title_match` はアンカーテキストの絞り込みです。その後、各項目ページを取得してタイトル、公開日、`.pdf` リンクを埋めます。

## これでできること

- **検索**：`docs/index.html` は団体・トピック・年で絞り込め、各行は出版者自身のページへ、ライセンスが許す場合はミラー PDF へリンクします。
- **追う**：`docs/feed.xml` は直近 20 件を載せ、ガイドラインの更新が他のフィードと同じように届きます。
- **平易な言葉で読む**：wiki はよくある問いに答え、各結論の背後にある原文の一句を引用します。異論は要約ではなく、その引用まで遡って確認してください。
- **引用する**：各レコードは DOI と公式 URL を持ちます。引用するのは出版者の文書で、この索引ではありません。
- **レコードを検証する**：公式 URL を開き、タイトル・日付・団体を比べます。食い違えばバグです。そのレコードの DOI を添えて issue を立ててください。
- **セルフホスト**：fork し、自分のエンジン用のデプロイキーを追加すれば、ワークフローは我々のデータではなくあなたのデータで動きます。

## 索引の消費

入口は三つ、いずれも読み取り専用：

- **静的ページ**：<https://eloco.github.io/guideline-atlas/>
- **RSS**：<https://eloco.github.io/guideline-atlas/feed.xml>
- **MCP**：`mcp/server.py` — 依存ゼロの stdio サーバで、公開索引を4つのツールとして見せます。MCP クライアント（Claude Desktop、Cursor、Continue など）から直接ガイドラインを引けます。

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

公開ツール：`search_guidelines`（タイトル / 団体 / 年で絞り込み）、`get_guideline`（key、DOI、slug、PubMed ID で取得）、`list_organizations`、`stats`。ホスト版ではなくローコピーを読むには `--index ./data/index.json`、環境変数なら `GUIDELINE_ATLAS_INDEX`。

## コンプライアンス

- `robots.txt` は既定で尊重し、ホストごとに 2 秒間隔の直列アクセス。NCBI は API 規約（毎秒3リクエスト以下、`tool` と `email` の識別子付き）に従って呼びます。
- Cloudflare 背後のサイト（JACC の `doi/pdf` リンク）は叩きません。メタデータは PubMed から取り、全文は公式ページに残します。
- リポジトリが保存するのはメタデータと公式 URL のみ。PDF のミラーは収集が許される場合だけで、git オブジェクトではなくリリースアセットとして置きます。
- ガイドライン本文の著作権は ACC/AHA、ESC、WHO などに帰属します。これはナビゲーションの層であり、代替ではありません。

## データ規約

このリポジトリには、コードではなく「主張」が二つあり、どちらも誰かが信じる前にスクリプトで検証されます。

```bash
python3 scripts/validate.py        # 構造：push のたびに実行
python3 scripts/check_links.py     # 到達性：毎週、報告のみ
```

`validate.py` は、口約束になりがちな規約を強制します。索引の行は使える URL と正規化された日付を持つこと、`kind` は閉じた語彙から出ないこと、wiki の章の件数が `_Sidebar.md` と一致すること、そして**wiki の各項目は出典の一句を引くか、無いと明言するか**のどちらかであること。wiki の五つの言語版は見出し数で相互比較されます。スペイン語版でこっそり2件消えても、レビューでは見えないからです。

`check_links.py` は公開中の 120 URL を掃き、`data/links.csv`（gitignore 済み）を書きます。判定は二値ではなく三値です：

| 判定 | 意味 | 対応 |
|---|---|---|
| `ok` | 2xx/3xx | なし |
| `warn` | 403/405/429/449/451/503、タイムアウト、または別経路で解決するもの | なし——ネットワークやボット防御についての事実で、死んだリンクではない |
| `fail` | 404/410、または両経路で到達不能 | レコードを直す |

運用规約が二つ埋め込まれています。**全体並列ではなくホスト単位の間隔**（1社に対して8ワーカーを向けると、死リンクに見える接続リセットを自分で作ります）、そして**タイムアウトは判定ではない**——URL を再試行し、プロキシが与えられていればプロキシ経由で再試行します（`--proxy http://127.0.0.1:7890`）。

複数マシンの規約：clone は同時に一つ。最初の編集前に `git pull --rebase`、最後の push 前に `python3 scripts/validate.py`。古い clone が `docs/wiki/index.html` を再生成して push すると、他人の章を静かに巻き戻します。

## メンテナンスメモ

- `seed.json` は必須リストで、毎回マージされるため、すべてのクローラが失敗しても索引が空になることはありません。
- 重複排除のキーはまず DOI、無ければ正規化したタイトルの指紋。既存項目は上書きせず、空欄だけを埋めます。
- 翻訳版、患者向け版、スライドを追加するには、`run.py` の enrich 段にフィールドを足せば `site.py` が自動で描画します。
- 収集は毎日 05:17 UTC。実行サマリをコミットメッセージに残し、追跡できるようにしています。

## ライセンスと免責

索引データと生成ページ：CC BY 4.0（`LICENSE` 参照）。ガイドラインの全文は各出版者の著作権に帰属します。このカタログはナビゲーションと調査のためのもので、医療アドバイスではありません。
