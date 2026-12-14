#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
archive_news.py — 往日新聞存檔（2026-12-14 新增）

每次每日更新生成好最新 index.html 之後執行：
1. 將當日生成好嘅 index.html 完整內容備份到 archive/YYYY-MM-DD.html（日期用 Asia/Taipei 當日；
   同一日朝早同夜晚都會再備份，夜晚版本會覆蓋朝早版本）。
   存檔頁放喺 archive/ 子目錄，所以入面嘅相對連結（leaks.html、archive.html）會改成 ../ 開頭，
   喺存檔頁撳都指得返正確位置。
2. 刪除 archive/ 入面超過 14 日嘅 YYYY-MM-DD.html（只刪符合呢個檔名格式嘅檔案，其他一律唔郁）。
3. 生成 archive.html 目錄頁：只列最近 14 日（包括今日）嘅存檔，新到舊，沿用共用介面
   （淺色／深色切換、返回頂部箭嘴），並有返 index.html 嘅連結。

用法：python3 archive_news.py [--date YYYY-MM-DD]
安全：只會讀 index.html，唔會讀 archive.html 或 archive/ 入面嘅檔案嚟做備份，所以存檔唔會循環備份。
"""
import os, re, sys, html, argparse
from datetime import datetime, timezone, timedelta, date

BASE = os.path.dirname(os.path.abspath(__file__))
TZ = timezone(timedelta(hours=8))
KEEP_DAYS = 14
ARCHIVE_DIR = os.path.join(BASE, "archive")
NAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.html$")
WEEKDAY = "一二三四五六日"


def parse_name(fn):
    m = NAME_RE.match(fn)
    if not m:
        return None
    try:
        return date.fromisoformat(m.group(1))
    except ValueError:
        return None


def archive_links(names):
    """列出 archive/ 入面所有符合 YYYY-MM-DD.html 格式嘅檔案 → {date: filename}"""
    out = {}
    if os.path.isdir(ARCHIVE_DIR):
        for fn in os.listdir(ARCHIVE_DIR):
            d = parse_name(fn)
            if d and os.path.isfile(os.path.join(ARCHIVE_DIR, fn)):
                out[d] = fn
    return out


def make_snapshot(page):
    """將首頁嘅相對連結改成由 archive/ 子目錄出發。"""
    def fix(m):
        attr, url = m.group(1), m.group(2)
        if re.match(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//|/|#|\.\./)", url) or url == "":
            return m.group(0)
        return f'{attr}="../{url}"'
    snap = re.sub(r'\b(href|src)="([^"]*)"', fix, page)
    snap = snap.replace("<title>每日新聞導航 ", "<title>往日新聞存檔｜每日新聞導航 ", 1)
    return snap


def render_archive_page(today, entries):
    e = html.escape
    if entries:
        lis = []
        for d, fn in entries:
            wd = WEEKDAY[d.weekday()]
            tag = '<span class="badge">今日</span>' if d == today else ""
            lis.append(f'    <li class="arc"><a href="archive/{e(fn)}">{d.isoformat()}（星期{wd}）</a>{tag}</li>')
        body = '<ul class="arclist">\n' + "\n".join(lis) + "\n  </ul>"
    else:
        body = '<p class="warn">暫時未有存檔。</p>'
    gen = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    page = f'''<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>往日新聞存檔</title>
<style>
body{{font-family:-apple-system,"PingFang TC","Noto Sans TC","Microsoft JhengHei",sans-serif;margin:0;background:#f5f6f8;color:#1f2328;line-height:1.55}}
header{{background:#1f3a5f;color:#fff;padding:20px 16px}}
header h1{{margin:0 0 6px;font-size:24px}}
header p{{margin:2px 0;font-size:14px;opacity:.9}}
.topbtns{{margin:12px 0 4px!important}}
.btn-leaks{{display:inline-block;background:#ffb703;color:#1f2328;font-weight:700;font-size:15px;padding:8px 18px;border-radius:8px;text-decoration:none;box-shadow:0 2px 4px rgba(0,0,0,.25)}}
.btn-leaks:hover{{background:#ffc933}}
main{{max-width:980px;margin:0 auto;padding:16px}}
section{{background:#fff;border-radius:10px;padding:14px 18px;margin:16px 0;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
h2{{font-size:20px;margin:4px 0 12px;border-left:5px solid #1f3a5f;padding-left:10px}}
.badge{{font-size:13px;background:#e8eef6;color:#1f3a5f;border-radius:10px;padding:2px 8px;margin-left:8px;vertical-align:middle}}
ul.arclist{{list-style:none;padding:0;margin:0}}
li.arc{{padding:11px 0;border-top:1px solid #eee;font-size:17px}}
li.arc a{{color:#0b3d91;text-decoration:none;font-weight:600}}
li.arc a:hover{{text-decoration:underline}}
.warn{{color:#a15c00}}
footer{{max-width:980px;margin:0 auto;padding:8px 16px 30px;color:#666;font-size:13px}}
</style>
</head>
<body>
<header>
  <h1>往日新聞存檔</h1>
  <p>保留最近 {KEEP_DAYS} 日嘅每日新聞頁面，新到舊排列。更新時間：{e(gen)}（Asia/Taipei）</p>
  <p class="topbtns"><a class="btn-leaks" href="index.html">← 返回今日新聞</a></p>
</header>
<main>
<section>
  <h2>最近 {KEEP_DAYS} 日<span class="badge">{len(entries)} 日</span></h2>
  {body}
</section>
</main>
<footer>存檔由每日更新腳本自動生成；超過 {KEEP_DAYS} 日嘅舊存檔會自動刪除。</footer>
</body>
</html>
'''
    from page_ui import apply_ui  # 返回頂部箭嘴＋淺色／深色切換
    return apply_ui(page)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="存檔日期 YYYY-MM-DD（預設 Asia/Taipei 今日）")
    args = ap.parse_args()
    today = date.fromisoformat(args.date) if args.date else datetime.now(TZ).date()
    oldest = today - timedelta(days=KEEP_DAYS - 1)

    idx = os.path.join(BASE, "index.html")
    page = open(idx, encoding="utf-8").read()
    if "<title>每日新聞導航 " not in page or 'id="hk"' not in page or 'id="intl"' not in page:
        print("錯誤：index.html 唔似每日新聞頁，唔做存檔", file=sys.stderr)
        return 1
    if 'href="archive.html"' not in page:
        print("錯誤：index.html 冇『往日新聞存檔』按鈕，唔做存檔", file=sys.stderr)
        return 1

    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    snap_path = os.path.join(ARCHIVE_DIR, f"{today.isoformat()}.html")
    tmp = snap_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(make_snapshot(page))
    os.replace(tmp, snap_path)
    print(f"已存檔：archive/{today.isoformat()}.html（來自 index.html）")

    removed = []
    for d, fn in sorted(archive_links({}).items()):
        if d < oldest:
            os.remove(os.path.join(ARCHIVE_DIR, fn))
            removed.append(fn)
    if removed:
        print("已刪除超過 14 日嘅舊存檔：" + "、".join(removed))
    else:
        print("冇超過 14 日嘅舊存檔需要刪除")

    entries = sorted(((d, fn) for d, fn in archive_links({}).items() if oldest <= d <= today), reverse=True)
    out = render_archive_page(today, entries)
    tmp = os.path.join(BASE, "archive.html.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(out)
    os.replace(tmp, os.path.join(BASE, "archive.html"))
    print(f"已生成 archive.html：列出 {len(entries)} 日（" + "、".join(d.isoformat() for d, _ in entries) + "）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
