#!/usr/bin/env bash
# daily_update.sh — 每日新聞網頁入口（朝早 9:00 同夜晚 9:00 Asia/Taipei 各跑一次）
#
# 用法：
#   bash daily_update.sh                 # 抓新聞 → 生成 index.html → 存檔 → 篩外洩 → 推送 GitHub
#   bash daily_update.sh --no-publish    # 同上，但唔 commit、唔 push（只更新本地檔案）
#   bash daily_update.sh --slot morning|evening   # 手動標明時段（預設：15:00 前當朝早，之後當夜晚；只影響記錄）
#
# 規則：
# - 全部用 Python 抓 RSS 同純文字（東方日報／東網、香港01），唔開瀏覽器。
# - 一律自動精選（build_daily_news.py --auto），唔用 daily_selection.json 嘅舊人手精選，
#   所以換日之後同夜晚再跑，都會用當時最新新聞重新揀，每板塊 8 至 10 條。
# - 抓取失敗或新聞太少時，還原上一次嘅資料同網頁，唔會用空白／殘缺頁面覆蓋，亦唔推送。
# - 外洩：只篩候選。需要核實嘅候選（可能新事件／可能新進展）會列出，並記喺 logs/daily_update_latest.txt。
#   未經核實唔會寫入 leaks_db.json；冇新消息就唔改專題庫。
# - 往日新聞存檔：生成 index.html 後，archive_news.py 將當日 index.html 備份到 archive/YYYY-MM-DD.html，
#   刪除超過 14 日嘅舊存檔，並重新生成 archive.html 目錄頁。存檔失敗都會還原，唔推送。
# - 最後交畀 publish.sh：git add .、有改動先 git commit -m "update news"、git push（唔會 force push）。
set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export TZ=Asia/Taipei

PUBLISH="yes"; SLOT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --no-publish) PUBLISH="no" ;;
    --slot) SLOT="${2:-}"; shift ;;
    -h|--help) sed -n '2,18p' "$0"; exit 0 ;;
    *) echo "未知參數：$1" >&2; exit 2 ;;
  esac
  shift
done
NOW="$(date '+%Y-%m-%d %H:%M')"
if [ -z "$SLOT" ]; then
  if [ "$(date '+%H')" -lt 15 ]; then SLOT="morning"; else SLOT="evening"; fi
fi
case "$SLOT" in morning|evening) ;; *) echo "--slot 只可以係 morning 或 evening" >&2; exit 2 ;; esac
SLOT_ZH="朝早"; [ "$SLOT" = "evening" ] && SLOT_ZH="夜晚"

mkdir -p logs
LOG="logs/daily_update_$(date '+%Y%m%d_%H%M').log"
exec > >(tee "$LOG") 2>&1
echo "===== 每日更新開始 $NOW（Asia/Taipei）　時段：$SLOT_ZH ====="

DATA_FILES=(rss_items.json rss_status.json text_items.json text_status.json rss_raw text_raw)
PAGE_FILES=(index.html daily_news.html "daily_news_$(date '+%Y-%m-%d').html" daily_candidates.json leak_candidates.json archive.html archive)
BK="$(mktemp -d /tmp/mydaynews-backup.XXXXXX)"
for f in "${DATA_FILES[@]}" "${PAGE_FILES[@]}"; do [ -e "$f" ] && cp -a "$f" "$BK/"; done
HAD_DATED="no"; [ -e "daily_news_$(date '+%Y-%m-%d').html" ] && HAD_DATED="yes"
restore_all() {
  for f in "${DATA_FILES[@]}" "${PAGE_FILES[@]}"; do
    rm -rf "$f"; [ -e "$BK/$f" ] && cp -a "$BK/$f" "$f"
  done
  if [ "$HAD_DATED" = "no" ]; then rm -f "daily_news_$(date '+%Y-%m-%d').html"; fi
}
finish_log() { cp "$LOG" logs/daily_update_latest.txt 2>/dev/null || true; rm -rf "$BK"; }

fail_stop() {
  echo "錯誤：$1"
  echo "已還原上一次嘅資料同網頁，今次唔更新、唔推送。"
  restore_all
  finish_log
  exit 1
}

echo "--- 1. 抓 RSS"
python3 fetch_rss.py || fail_stop "fetch_rss.py 執行失敗"
echo "--- 2. 抓純文字來源（東方日報／東網、香港01）"
python3 fetch_text_sources.py || fail_stop "fetch_text_sources.py 執行失敗"

CHECK="$(python3 - <<'PY'
import json
from datetime import datetime, timezone, timedelta
TZ = timezone(timedelta(hours=8)); now = datetime.now(TZ)
def load(p):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return None
rss, txt = load("rss_items.json"), load("text_items.json")
probs = []
def fresh(d, name):
    if not d: probs.append(f"{name} 讀唔到"); return
    t = datetime.fromisoformat(d["fetched_at"])
    if (now - t).total_seconds() > 3600: probs.append(f"{name} 唔係今次抓取（{d['fetched_at']}）")
fresh(rss, "rss_items.json"); fresh(txt, "text_items.json")
items = (rss or {}).get("items", []) + (txt or {}).get("items", [])
cut = now - timedelta(hours=40)
recent = [i for i in items if i.get("kept") and i.get("published") and datetime.fromisoformat(i["published"]) >= cut]
hk = sum(1 for i in recent if i.get("region") == "hk"); it = sum(1 for i in recent if i.get("region") == "intl")
text_recent = {}
for i in recent:
    if i.get("via") == "text": text_recent[i["source_id"]] = text_recent.get(i["source_id"], 0) + 1
if hk < 8: probs.append(f"最近 40 小時香港新聞只有 {hk} 條")
if it < 8: probs.append(f"最近 40 小時國際新聞只有 {it} 條")
print(f"最近 40 小時可用條目：香港 {hk}、國際 {it}；純文字來源：" + ("、".join(f"{k} {v}" for k, v in text_recent.items()) or "冇"))
for sid, nm in (("oriental", "東方日報／東網"), ("hk01", "香港01")):
    if not text_recent.get(sid): print(f"警告：{nm} 今次冇最近 40 小時嘅條目（來源可能失敗，見 text_status.json）")
print("PROBLEMS=" + "；".join(probs))
PY
)"
echo "$CHECK" | grep -v '^PROBLEMS='
PROBS="$(echo "$CHECK" | sed -n 's/^PROBLEMS=//p')"
[ -z "$PROBS" ] || fail_stop "抓取結果唔可用：$PROBS"

echo "--- 3. 生成 index.html（自動精選）"
python3 build_daily_news.py --auto | sed -n '/^選稿方式/,$p' || fail_stop "build_daily_news.py 執行失敗"
COUNTS="$(python3 - <<'PY'
import re
s = open("index.html", encoding="utf-8").read()
secs = re.findall(r'<section id="(hk|intl)">.*?<span class="badge">(\d+) 條</span>', s, re.S)
print(" ".join(n for _, n in secs))
PY
)"
echo "板塊條數（香港 國際）：$COUNTS"
[ "$(echo $COUNTS | wc -w)" = "2" ] || fail_stop "index.html 搵唔到兩個板塊"
for n in $COUNTS; do
  if [ "$n" -lt 8 ] || [ "$n" -gt 10 ]; then fail_stop "板塊條數唔喺 8 至 10 之間：$COUNTS"; fi
done
grep -q 'href="leaks.html"' index.html || fail_stop "index.html 冇跳去 leaks.html 嘅按鈕"
grep -q 'href="archive.html"' index.html || fail_stop "index.html 冇『往日新聞存檔』按鈕"

echo "--- 3b. 往日新聞存檔（archive/$(date '+%Y-%m-%d').html、archive.html）"
python3 archive_news.py || fail_stop "archive_news.py 執行失敗"
[ -s "archive/$(date '+%Y-%m-%d').html" ] || fail_stop "冇生成今日存檔 archive/$(date '+%Y-%m-%d').html"
[ -s archive.html ] || fail_stop "冇生成 archive.html"
grep -q "archive/$(date '+%Y-%m-%d').html" archive.html || fail_stop "archive.html 冇列出今日存檔"

echo "--- 4. 篩選外洩相關新聞"
python3 scan_leak_candidates.py --no-fetch || fail_stop "scan_leak_candidates.py 執行失敗"
python3 - <<'PY'
import json
d = json.load(open("leak_candidates.json", encoding="utf-8"))
need = [c for c in d["candidates"] if c["status"] in ("可能新事件", "已收錄機構，可能有新進展")]
if not need:
    print("外洩專題庫：冇需要核實嘅新事件或新進展，專題庫不改")
else:
    print(f"外洩專題庫：待核實 {len(need)} 條候選（未經核實唔會寫入 leaks_db.json；核實係新事件或新進展先追加，再 python3 build_leaks_db.py --page-only）")
    for c in need:
        print(f"  - [{c['status']}] {c['published'][:16].replace('T',' ')} {c['source']}｜{c['title']}")
        print(f"      {c['link']}")
PY

echo "--- 5. 推送 GitHub"
if git diff --quiet -- index.html && git diff --cached --quiet -- index.html; then
  echo "index.html 同上次 commit 比較：冇改動"
else
  echo "index.html 同上次 commit 比較：有改動"
fi
RC=0
if [ "$PUBLISH" = "no" ]; then
  echo "指定 --no-publish，唔 commit、唔 push"
else
  bash publish.sh || { RC=$?; echo "錯誤：publish.sh 失敗（exit $RC）"; }
fi
echo "===== 每日更新結束 $(date '+%Y-%m-%d %H:%M')（Asia/Taipei） ====="
finish_log
exit $RC
