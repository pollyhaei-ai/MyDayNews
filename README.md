# 雙網頁導航架構（news-nav）

全部用 Python 腳本抓 RSS 同生成網頁，唔使開瀏覽器逐頁睇。時間一律係 Asia/Taipei（UTC+8）。

## 檔案

| 檔案 | 用途 |
|---|---|
| `fetch_rss.py` | 抓香港及國際媒體 RSS，輸出 `rss_items.json`（標題、摘要、原文連結、時間）同 `rss_status.json`（每個來源成功／失敗同原因）；原始 XML 存 `rss_raw/` |
| `build_daily_news.py` | 將 RSS 條目按同一單新聞合併，分「香港焦點」「國際大事」，生成 `daily_candidates.json`、主頁 `index.html`（頂部有按鈕跳去 `leaks.html`）、同步副本 `daily_news.html` 同 `daily_news_日期.html` |
| `daily_selection.json` | 當日人手精選（可選）。`match` 用 RSS 原標題片段搵群組，`merge` 合併未自動併埋嘅同一單新聞，`title` 只可以用 RSS 出現過嘅原標題。日期唔係當日就自動改用自動精選 |
| `build_leaks_db.py` | 由 `/workspace/hk-data-breaches/incidents.json`（已核實清單）建立 `leaks_db.json` 同 `leaks.html`（舊檔名 `leaks_tracker.html` 同步保留，返回連結指向 `index.html`）。`--page-only` 只用現有 `leaks_db.json` 重新生成網頁（追加新資料後用呢個） |
| `scan_leak_candidates.py` | 每日用關鍵字從 RSS 篩選資料外洩相關新聞，輸出 `leak_candidates.json`。**唔會改 leaks_db.json** |
| `leaks_db.json` | 香港個人資料外洩專題庫（結構化） |
| `leaks_tracker.html` | 專題庫網頁：按時間倒序（最新在上）、按機構分類、按機構類別；可搜尋機構、摘要、資料類型；可按類別、機構、年份篩選 |

## 每日流程

```bash
cd /workspace/news-nav
python3 fetch_rss.py                 # 1. 抓 RSS
python3 build_daily_news.py          # 2. 生成 daily_news.html
python3 scan_leak_candidates.py --no-fetch   # 3. 篩選外洩候選（唔加 --no-fetch 會先重新抓 RSS）
```

## 系統二更新規則（重要）

1. `scan_leak_candidates.py` 只負責搵候選，寫入 `leak_candidates.json`，**永遠唔會自動改寫專題庫已核實內容**。
2. 冇候選時，腳本會明確輸出：`無新外洩候選，專題庫不改`。
3. 有候選時，要人手（或由整理新聞嘅助手）逐條核實：
   - 係**新事件**，或者**舊事件有新進展**（例如人數上調、暗網出售、公署調查結果、機構回應）→ 先核實來源，再將新資料**追加（Append）**落 `leaks_db.json`：新事件加新紀錄；舊事件新進展加入該紀錄嘅 `updates` 同 `links`，唔刪改原本已核實內容。之後執行 `python3 build_leaks_db.py --page-only` 更新 `leaks.html`。
   - 候選只係已收錄事件、冇新進展，或者係一般評論、非香港事件 → 唔改專題庫。
4. 冇新消息就唔需要改動專題庫。
5. 未經核實嘅 RSS 標題唔可以直接寫入 `leaks_db.json`。
6. `/workspace/hk-data-breaches/` 係原有已核實清單（網頁同 PDF），本系統只讀取，唔會改動。

## 本地打開

直接用瀏覽器打開 `leaks_tracker.html`（file://）都可以見到全部資料：生成時已將 `leaks_db.json` 內容嵌入頁面，而且頁面本身已寫好靜態卡片（就算停用 JavaScript 都睇到）。經 http(s) 開啟時，頁面會優先讀取同目錄嘅 `leaks_db.json`，讀唔到就用嵌入資料。

## leaks_db.json 欄位

- `date`：最早公開報道日期（YYYY-MM-DD）
- `organization`：機構名稱（`organization_short` 係簡稱，用嚟按機構分類）
- `data_types` / `data_types_text`：外洩資料類型，由原清單 affected／summary 抽出；抽唔到就寫「報道未列明」
- `summary`：事件摘要
- `links`：相關新聞連結
- 保留：`news_date`、`news_date_note`、`incident_date`、`affected`、`affected_note`、`suspected`（涉疑標記）、`related_ids`、`updates`
- `category`：原清單嘅機構類別（私營、公營等）

## RSS 來源備註（2026-12-14）

- 成功：香港電台（港聞、國際）、政府新聞網、政府新聞公報、SCMP（Hong Kong、News）、星島頭條、巴士的報、BBC World、BBC 中文繁體、The Guardian World、Al Jazeera、New York Times World、CNA World、France 24、UN News。
- 失敗：東方日報（RSS 停喺 2020 年）、明報（HTTP 403）、香港01（HTTP 404，搵唔到公開 RSS）、Reuters（HTTP 404）、AP（HTTP 403）。
- Google News RSS 有 HK01、明報、東方標題，但連結係 news.google.com 轉址，唔係原文 URL，所以冇用嚟做連結來源。

## 純文字來源（2026-12-14 新增）

| 檔案 | 用途 |
|---|---|
| fetch_text_sources.py | 為冇可用 RSS 嘅媒體，用一般 HTTP 請求抓公開新聞 sitemap／列表頁，抽出標題、時間、原文連結，輸出 text_items.json 同 text_status.json；原始檔存 text_raw/。遇到人機驗證或 robots.txt 禁止自動抓取就記低原因，唔繞過 |
| text_items.json | 純文字來源條目，格式同 rss_items.json 一樣（via: "text"） |

- 東方日報：RSS 停喺 2020 年，改用 on.cc 東網新聞 sitemap https://hk.on.cc/hk/sitemap/sitemap_bkn_news.xml 同 https://hk.on.cc/hk/sitemap/sitemap_bkn_intnews.xml，再用列表頁 https://hk.on.cc/hk/news/index.html 同 https://hk.on.cc/hk/intnews/index.html 補地區同摘要。
- 香港01：RSS 404，改用新聞 sitemap https://www.hk01.com/sitemap.xml（有標題、時間、原文連結），首頁 https://www.hk01.com/ 內嵌資料補部分摘要。只保留港聞／國際新聞版。
- 明報、AP：網頁、sitemap、robots.txt 都係 Cloudflare 人機驗證（HTTP 403）。
- Reuters：網頁同 news sitemap 係 DataDome 驗證（HTTP 401）；robots.txt 寫明未經書面同意禁止自動收集，User-agent: * Disallow: /。
- build_daily_news.py 會自動合併 text_items.json；scan_leak_candidates.py 亦會連同純文字來源一齊篩選。
- daily_selection.json 新增可選欄位 prefer_links：同一媒體有多篇時，用來源原標題片段指定用邊一篇。

每日流程：

    cd /workspace/news-nav
    python3 fetch_rss.py
    python3 fetch_text_sources.py
    python3 build_daily_news.py
    python3 scan_leak_candidates.py --no-fetch

## GitHub 發佈（2026-12-14 新增）

- Repo：https://github.com/pollyhaei-ai/MyDayNews ，分支 `main`。每日新聞主頁係 `index.html`，外洩專題庫係 `leaks.html`。
- 每日流程最後一步：`bash publish.sh`。佢會執行 `git add .`；有改動先 `git commit -m "update news"`（冇改動唔會造空 commit）；遠端如有新 commit 會先合併（唔會 force push）；之後 `git push`。
- Token 唔存喺 repo：由環境變數 `GITHUB_TOKEN`，或者 repo 以外嘅 `/home/box/.config/mydaynews/github_token`（權限 600）讀取，經 `/home/box/.config/mydaynews/askpass.sh`（GIT_ASKPASS）臨時傳畀 git。remote URL 唔含 token。
- `publish.sh` 提交前會檢查檔案有冇疑似 GitHub token，有就停止。
- `.gitignore` 排除 `__pycache__/`、`*.bak`、`text_probe/` 同任何 token 檔。

完整每日流程：

    cd /workspace/news-nav
    python3 fetch_rss.py
    python3 fetch_text_sources.py
    python3 build_daily_news.py            # 產出 index.html
    python3 scan_leak_candidates.py --no-fetch
    # 只有核實到新外洩事件或舊事件新進展，先追加 leaks_db.json，再：
    # python3 build_leaks_db.py --page-only   # 產出 leaks.html
    bash publish.sh
