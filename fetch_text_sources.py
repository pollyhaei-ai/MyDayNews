#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_text_sources.py — 為冇可用 RSS 嘅媒體，用一般 HTTP 請求抓公開網頁／新聞 sitemap（純文字），
抽出標題、發布時間同原文連結，輸出 text_items.json（格式同 rss_items.json 一樣）同 text_status.json。
唔開瀏覽器；遇到 Cloudflare／DataDome 等人機驗證或者 robots.txt 禁止自動抓取，就記低原因，唔會嘗試繞過。
用法：python3 fetch_text_sources.py
"""
import json, os, re, subprocess, html, time
from datetime import datetime, timezone, timedelta
from urllib.parse import unquote, urljoin
from urllib.request import Request, urlopen

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "text_raw")
TZ = timezone(timedelta(hours=8))
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

def get(url, dest):
    p = subprocess.run(["curl", "-sL", "-m", "25", "--compressed", "-A", UA,
                        "-H", "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "-H", "Accept-Language: zh-HK,zh;q=0.9,en;q=0.8",
                        "-o", dest, "-w", "%{http_code}", url], capture_output=True, text=True)
    code = (p.stdout or "000").strip() or "000"
    body = ""
    if os.path.exists(dest):
        body = open(dest, "rb").read().decode("utf-8", "replace")
    if code != "200":
        try:
            req = Request(url, headers={"User-Agent": UA})
            with urlopen(req, timeout=25) as resp:
                b = resp.read().decode("utf-8", "replace")
                if resp.status == 200:
                    open(dest, "w", encoding="utf-8").write(b)
                    return "200", b
        except Exception as e:
            code = code if code != "000" else str(getattr(e, "code", "000"))
    return code, body

def challenge_reason(code, body):
    if "cf-chl" in body or "Just a moment" in body or "challenge-platform" in body or "challenges.cloudflare.com" in body:
        return f"HTTP {code}：Cloudflare 人機驗證頁（Just a moment...），一般 HTTP 請求攞唔到內容"
    if "Please enable JS" in body or "captcha-delivery" in body or "datadome" in body.lower():
        return f"HTTP {code}：DataDome 機械人驗證頁（要求啟用 JS），一般 HTTP 請求攞唔到內容"
    if code == "000":
        return "連線失敗／逾時"
    return f"HTTP {code}"

def clean(s):
    s = html.unescape(html.unescape(s or ""))
    s = re.sub(r"(?is)<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip()

def iso(s):
    try:
        d = datetime.fromisoformat(s.strip())
        if d.tzinfo is None:
            d = d.replace(tzinfo=TZ)
        return d.astimezone(TZ).isoformat()
    except Exception:
        return None

def parse_news_sitemap(xml):
    out = []
    for u in re.findall(r"<url>(.*?)</url>", xml, re.S):
        loc = re.search(r"<loc>(.*?)</loc>", u)
        t = re.search(r"<news:title>(.*?)</news:title>", u)
        d = re.search(r"<news:publication_date>(.*?)</news:publication_date>", u)
        if not loc or not t:
            continue
        out.append(dict(link=html.unescape(loc.group(1)).strip(), title=clean(t.group(1)),
                        published=iso(d.group(1)) if d else None))
    return out

# ---------------- 東方日報（on.cc 東網） ----------------
ONCC_NEWS = "https://hk.on.cc/hk/sitemap/sitemap_bkn_news.xml"
ONCC_INT = "https://hk.on.cc/hk/sitemap/sitemap_bkn_intnews.xml"
ONCC_LIST_HK = "https://hk.on.cc/hk/news/index.html"
ONCC_LIST_INT = "https://hk.on.cc/hk/intnews/index.html"
ONCC_DROP = re.compile(r"《東方日報》今日要聞|^東方日報[A-Z]\d+：|【東方日報世界視線】|【錢夫人巡舖】|^特稿：")

def oncc_listing(page_html):
    """回傳 {bkn_id: (district, summary)}"""
    info = {}
    for b in re.split(r'(?=<div class="focus )', page_html)[1:]:
        tag = b[:b.find(">") + 1]
        rel = re.search(r'rel="([^"]+)"', tag)
        if not rel:
            continue
        d = re.search(r'district="([^"]*)"', tag)
        p = re.search(r"<p>\s*<a[^>]*>(.*?)</a>", b, re.S)
        info[rel.group(1)] = (d.group(1) if d else "", clean(p.group(1)) if p else "")
    return info

def fetch_oriental(status, items):
    rec = dict(id="oriental_text", name="東方日報／東網（純文字：新聞 sitemap＋列表頁）", method="news sitemap + HTML 列表頁",
               urls=[ONCC_NEWS, ONCC_INT, ONCC_LIST_HK, ONCC_LIST_INT])
    codes = {}
    c1, x1 = get(ONCC_NEWS, os.path.join(RAW, "oncc_sitemap_news.xml")); codes[ONCC_NEWS] = c1
    c2, x2 = get(ONCC_INT, os.path.join(RAW, "oncc_sitemap_intnews.xml")); codes[ONCC_INT] = c2
    c3, h3 = get(ONCC_LIST_HK, os.path.join(RAW, "oncc_list_news.html")); codes[ONCC_LIST_HK] = c3
    c4, h4 = get(ONCC_LIST_INT, os.path.join(RAW, "oncc_list_intnews.html")); codes[ONCC_LIST_INT] = c4
    news = parse_news_sitemap(x1) if c1 == "200" else []
    intl = parse_news_sitemap(x2) if c2 == "200" else []
    listing = {}
    if c3 == "200": listing.update(oncc_listing(h3))
    if c4 == "200": listing.update(oncc_listing(h4))
    if not news and not intl:
        rec.update(ok=False, http="; ".join(f"{v}" for v in codes.values()), items=0, kept=0,
                   reason="sitemap 攞唔到：" + "；".join(f"{k} HTTP {v}" for k, v in codes.items()))
        status.append(rec); return
    # 同一篇文章會同時出現喺港聞同國際 sitemap（網址分別係 /cnt/news/ 同 /cnt/intnews/），用文章編號去重；
    # 只要出現喺國際 sitemap 就歸國際
    def art_key(link):
        m = re.search(r"(bkn-\d+)", link)
        return m.group(1) if m else link
    intl_keys = {art_key(a["link"]) for a in intl}
    seen = {}
    for region_default, arr, sec in (("hk", news, "news"), ("intl", intl, "intnews")):
        for a in arr:
            key = art_key(a["link"])
            if key in seen:
                continue
            seen[key] = True
            bid = re.search(r"(bkn-[\w\-]+)\.html", a["link"])
            district, summ = listing.get(bid.group(1), ("", "")) if bid else ("", "")
            if sec == "intnews" or key in intl_keys:
                region = "intl"
            elif district:
                region = "hk" if district == "香港" else "intl"
            else:
                region = "hk"
            keep, why = True, ""
            if ONCC_DROP.search(a["title"]):
                keep, why = False, "報紙版頭／專欄／非新聞"
            if district == "產經":
                keep, why = False, "產經版"
            items.append(dict(source_id="oriental", source="東方日報／東網", region=region, kept=keep, drop_reason=why,
                              title=a["title"], link=a["link"], summary=summ, published=a["published"],
                              categories=[sec] + ([district] if district else []), via="text"))
    kept = sum(1 for i in items if i["source_id"] == "oriental" and i["kept"])
    total = sum(1 for i in items if i["source_id"] == "oriental")
    newest = max((i["published"] for i in items if i["source_id"] == "oriental" and i["published"]), default=None)
    rec.update(ok=True, http="; ".join(f"{v}" for v in codes.values()), items=total, kept=kept, newest=newest,
               reason=f"港聞 sitemap {len(news)} 條、國際 sitemap {len(intl)} 條；列表頁補地區同摘要 {len(listing)} 條")
    status.append(rec)

# ---------------- 香港01 ----------------
HK01_SITEMAP = "https://www.hk01.com/sitemap.xml"
HK01_HOME = "https://www.hk01.com/"
HK01_HK = {"社會新聞", "突發", "政情", "18區新聞", "深度報道"}
HK01_INTL = {"即時國際", "即時中國", "台灣新聞", "北上廣東"}

def hk01_home_desc(page_html):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page_html, re.S)
    out = {}
    if not m:
        return out
    try:
        d = json.loads(m.group(1))
    except Exception:
        return out
    def walk(o):
        if isinstance(o, dict):
            if "articleId" in o and "title" in o and o.get("description"):
                out[str(o["articleId"])] = clean(o["description"])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(d)
    return out

def fetch_hk01(status, items):
    rec = dict(id="hk01_text", name="香港01（純文字：新聞 sitemap＋首頁）", method="news sitemap + 首頁內嵌資料",
               urls=[HK01_SITEMAP, HK01_HOME])
    c1, x1 = get(HK01_SITEMAP, os.path.join(RAW, "hk01_sitemap.xml"))
    c2, h2 = get(HK01_HOME, os.path.join(RAW, "hk01_home.html"))
    arr = parse_news_sitemap(x1) if c1 == "200" else []
    if not arr:
        rec.update(ok=False, http=f"{c1}; {c2}", items=0, kept=0, reason=challenge_reason(c1, x1))
        status.append(rec); return
    desc = hk01_home_desc(h2) if c2 == "200" else {}
    seen = set()
    for a in arr:
        link = unquote(a["link"])
        if link in seen:
            continue
        seen.add(link)
        parts = link.split("/")
        cat = parts[3] if len(parts) > 4 else ""
        aid = parts[4] if len(parts) > 4 else ""
        if cat in HK01_HK:
            region, keep, why = "hk", True, ""
        elif cat in HK01_INTL:
            region, keep, why = "intl", True, ""
        else:
            region, keep, why = "", False, f"非港聞／國際新聞版（{cat}）"
        if keep and re.search(r"分析|評論|觀點|專欄", a["title"]) and cat in ("國際分析",):
            keep = False
        items.append(dict(source_id="hk01", source="香港01", region=region, kept=keep, drop_reason=why,
                          title=a["title"], link=link, summary=desc.get(aid, ""), published=a["published"],
                          categories=[cat], via="text"))
    kept = sum(1 for i in items if i["source_id"] == "hk01" and i["kept"])
    newest = max((i["published"] for i in items if i["source_id"] == "hk01" and i["published"]), default=None)
    rec.update(ok=True, http=f"{c1}; {c2}", items=len(seen), kept=kept, newest=newest,
               reason=f"新聞 sitemap {len(seen)} 條（只保留港聞／國際新聞版）；首頁內嵌摘要 {len(desc)} 條")
    status.append(rec)

# ---------------- 明報、Reuters、AP：只測試，唔繞過驗證 ----------------
BLOCKED = [
    dict(id="mingpao_text", name="明報（純文字嘗試）", urls=[
        "https://news.mingpao.com/", "https://www.mingpao.com/", "https://ol.mingpao.com/ldy/main.php",
        "https://news.mingpao.com/htm/News/20261214/index.htm", "https://news.mingpao.com/robots.txt"]),
    dict(id="reuters_text", name="Reuters（純文字嘗試）", urls=[
        "https://www.reuters.com/", "https://www.reuters.com/world/",
        "https://www.reuters.com/arc/outboundfeeds/news-sitemap/?outputType=xml"],
         robots="https://www.reuters.com/robots.txt"),
    dict(id="ap_text", name="AP（純文字嘗試）", urls=[
        "https://apnews.com/", "https://apnews.com/world-news", "https://apnews.com/hub/world-news",
        "https://apnews.com/news-sitemap-content.xml"]),
]

def probe_blocked(status):
    for src in BLOCKED:
        tries = []
        ok_any = False
        for i, u in enumerate(src["urls"]):
            code, body = get(u, os.path.join(RAW, f"{src['id']}_{i}.html"))
            why = "HTTP 200" if code == "200" else challenge_reason(code, body)
            tries.append(f"{u} → {why}")
            time.sleep(0.5)
        reason = "；".join(tries)
        if src.get("robots"):
            code, rb = get(src["robots"], os.path.join(RAW, f"{src['id']}_robots.txt"))
            if code == "200" and re.search(r"automated means is prohibited", rb, re.I):
                reason += f"；另外 {src['robots']} 寫明未經 Reuters 事先書面同意，禁止以自動方式收集 reuters.com 內容，而且 User-agent: * 係 Disallow: /"
        status.append(dict(id=src["id"], name=src["name"], method="一般 HTTP 請求（網頁／sitemap）", urls=src["urls"],
                           ok=ok_any, http="", items=0, kept=0, reason=reason))

def main():
    os.makedirs(RAW, exist_ok=True)
    now = datetime.now(TZ)
    status, items = [], []
    fetch_oriental(status, items)
    fetch_hk01(status, items)
    probe_blocked(status)
    with open(os.path.join(BASE, "text_items.json"), "w", encoding="utf-8") as f:
        json.dump(dict(fetched_at=now.isoformat(timespec="seconds"), timezone="Asia/Taipei", items=items), f, ensure_ascii=False, indent=1)
    with open(os.path.join(BASE, "text_status.json"), "w", encoding="utf-8") as f:
        json.dump(dict(fetched_at=now.isoformat(timespec="seconds"), timezone="Asia/Taipei", sources=status), f, ensure_ascii=False, indent=1)
    for s in status:
        print(("OK  " if s["ok"] else "FAIL"), s["name"], s.get("http", ""), f"items={s['items']} kept={s['kept']}")
        print("     ", s["reason"])

if __name__ == "__main__":
    main()
