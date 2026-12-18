#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_rss.py — 用 Python 下載香港及國際主要媒體 RSS，抽取標題、連結、摘要、時間，
輸出 /workspace/news-nav/rss_items.json，並記錄每個來源成功／失敗（rss_status.json）。
唔開瀏覽器，唔逐篇打開新聞正文。
用法：python3 fetch_rss.py
"""
import json, os, re, subprocess, sys, time, html
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "rss_raw")
TZ = timezone(timedelta(hours=8))  # Asia/Taipei
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

# region: 來源預設板塊（hk / intl / mixed）；mixed 會再按連結路徑或標題判斷
FEEDS = [
    # ---- 香港 ----
    dict(id="rthk_local", name="香港電台（港聞）", region="hk", url="https://rthk.hk/rthk/news/rss/c_expressnews_clocal.xml"),
    dict(id="rthk_intl", name="香港電台（國際）", region="intl", url="https://rthk.hk/rthk/news/rss/c_expressnews_cinternational.xml"),
    dict(id="govnews", name="政府新聞網", region="hk", url="https://www.news.gov.hk/tc/common/html/topstories.rss.xml"),
    dict(id="gia", name="政府新聞公報", region="hk", url="https://www.info.gov.hk/gia/rss/general_zh.xml"),
    dict(id="scmp_hk", name="南華早報 SCMP（Hong Kong）", region="hk", url="https://www.scmp.com/rss/2/feed"),
    dict(id="scmp_news", name="南華早報 SCMP（News）", region="mixed", url="https://www.scmp.com/rss/91/feed"),
    dict(id="stheadline", name="星島頭條", region="mixed", url="https://www.stheadline.com/rss"),
    dict(id="bastille", name="巴士的報", region="mixed", url="https://www.bastillepost.com/hongkong/feed"),
    dict(id="oriental", name="東方日報", region="hk", url="https://orientaldaily.on.cc/rss/news.xml"),
    dict(id="mingpao", name="明報", region="hk", url="https://news.mingpao.com/rss/pns/s00002.xml"),
    dict(id="hk01", name="香港01", region="hk", url="https://www.hk01.com/rss"),
    # ---- 國際 ----
    dict(id="bbc_world", name="BBC News（World）", region="intl", url="https://feeds.bbci.co.uk/news/world/rss.xml"),
    dict(id="bbc_zh", name="BBC 中文（繁體）", region="intl", url="https://feeds.bbci.co.uk/zhongwen/trad/rss.xml"),
    dict(id="guardian_world", name="The Guardian（World）", region="intl", url="https://www.theguardian.com/world/rss"),
    dict(id="aljazeera", name="Al Jazeera", region="intl", url="https://www.aljazeera.com/xml/rss/all.xml"),
    dict(id="nyt_world", name="The New York Times（World）", region="intl", url="https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
    dict(id="cna_world", name="CNA（World）", region="intl", url="https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6311"),
    dict(id="france24", name="France 24", region="intl", url="https://www.france24.com/en/rss"),
    dict(id="un_news", name="UN News", region="intl", url="https://news.un.org/feed/subscribe/en/news/all/rss.xml"),
    dict(id="reuters", name="Reuters", region="intl", url="https://www.reutersagency.com/feed/"),
    dict(id="ap", name="AP", region="intl", url="https://apnews.com/index.rss"),
]

NS = {
    "dc": "http://purl.org/dc/elements/1.1/",
    "content": "http://purl.org/rss/1.0/modules/content/",
    "atom": "http://www.w3.org/2005/Atom",
}

def download(url, dest, tries=3):
    last = ""
    for t in range(tries):
        p = subprocess.run(["curl", "-sL", "-m", "25", "--compressed", "-A", UA,
                            "-H", "Accept: application/rss+xml, application/xml, text/xml, */*",
                            "-o", dest, "-w", "%{http_code} %{content_type}", url],
                           capture_output=True, text=True)
        parts = (p.stdout or "").split(" ", 1)
        code = parts[0] if parts else "000"
        ctype = parts[1] if len(parts) > 1 else ""
        if code == "200" and os.path.exists(dest) and os.path.getsize(dest) > 0:
            return code, ctype, ""
        last = f"HTTP {code}" if code != "000" else f"連線失敗／逾時（curl exit {p.returncode}）"
        # curl 被拒或連線失敗時，改用 Python urllib 再試（例如 The Guardian 對 curl 回 403）
        try:
            import urllib.request
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                body = resp.read()
                if resp.status == 200 and body:
                    with open(dest, "wb") as f:
                        f.write(body)
                    return "200", resp.headers.get("content-type", "") + "（urllib）", ""
        except Exception as e:
            last += f"；urllib 亦失敗（{getattr(e, 'code', type(e).__name__)}）"
        time.sleep(1.5)
    return code, ctype, last

def clean_text(s):
    if not s:
        return ""
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = s.replace("\u00a0", " ").replace("\u200b", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s

def clean_url(u):
    u = (u or "").strip()
    if not u:
        return ""
    try:
        sp = urlsplit(u)
        q = [(k, v) for k, v in parse_qsl(sp.query, keep_blank_values=True)
             if not (k.startswith("at_") or k.startswith("traffic_source") or k.startswith("utm_"))]
        return urlunsplit((sp.scheme, sp.netloc, sp.path, urlencode(q), ""))
    except Exception:
        return u

def parse_date(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=TZ)
    return d.astimezone(TZ)

ST_HK = {"society", "breaking-news", "politics", "local-topics", "health-edu", "food-safety", "hongkong"}
ST_INTL = {"realtime-world"}
ST_CHINA = {"realtime-china"}
BASTILLE_DROP_CATS = {"博客文章", "娛圈事"}

def classify(feed, link, title, cats):
    """回傳 (region, keep, drop_reason)"""
    fid = feed["id"]
    path = urlsplit(link).path
    if fid == "stheadline":
        sec = path.strip("/").split("/")[0] if path.strip("/") else ""
        if sec in ST_HK:
            return "hk", True, ""
        if sec in ST_INTL:
            return "intl", True, ""
        if sec in ST_CHINA:
            return "intl", True, ""
        return "", False, f"非新聞版（{sec}）"
    if fid == "bastille":
        if any(c in BASTILLE_DROP_CATS for c in cats) or any(c.startswith("Media OutReach") for c in cats):
            return "", False, "博客／娛樂／新聞稿"
        if "國際事" in cats or "兩岸事" in cats or "大視野" in cats:
            return "intl", True, ""
        return "hk", True, ""
    if fid in ("scmp_hk", "scmp_news"):
        if "/presented/" in path or "/opinion/" in path or "/comment/" in path:
            return "", False, "贊助內容／評論"
        if "/news/hong-kong/" in path:
            return "hk", True, ""
        if re.search(r"/news/(world|china|asia)/", path) or "/week-asia/" in path:
            return "intl", True, ""
        if fid == "scmp_hk":
            return "hk", True, ""
        return "", False, "非港聞／國際新聞版（如商業、體育）"
    if fid == "gia":
        # 政府新聞公報雜項多，只保留有新聞價值、同外洩監察有關嘅都照收；頁面揀選時再過濾
        return "hk", True, ""
    if fid == "govnews":
        return "hk", True, ""
    return feed["region"], True, ""

def parse_feed(data, feed):
    root = ET.fromstring(data)
    out = []
    items = list(root.iter("item"))
    if not items:  # Atom
        for e in root.iter("{http://www.w3.org/2005/Atom}entry"):
            link = ""
            for l in e.findall("atom:link", NS):
                if l.get("rel", "alternate") == "alternate":
                    link = l.get("href", "")
            out.append(dict(title=clean_text(e.findtext("atom:title", default="", namespaces=NS)),
                            link=clean_url(link),
                            summary=clean_text(e.findtext("atom:summary", default="", namespaces=NS) or e.findtext("atom:content", default="", namespaces=NS)),
                            pub=(e.findtext("atom:published", default="", namespaces=NS) or e.findtext("atom:updated", default="", namespaces=NS)),
                            cats=[clean_text(c.get("term", "")) for c in e.findall("atom:category", NS)]))
    for it in items:
        link = it.findtext("link") or ""
        if not link.strip():
            g = it.find("guid")
            if g is not None and (g.text or "").startswith("http"):
                link = g.text
        desc = it.findtext("description") or ""
        content = it.findtext("content:encoded", default="", namespaces=NS) or ""
        summ = clean_text(desc) or clean_text(content)
        pub = it.findtext("pubDate") or it.findtext("dc:date", default="", namespaces=NS) or ""
        cats = [clean_text(c.text or "") for c in it.findall("category")]
        out.append(dict(title=clean_text(it.findtext("title") or ""), link=clean_url(link), summary=summ, pub=pub.strip(), cats=cats))
    return out

def main():
    os.makedirs(RAW, exist_ok=True)
    now = datetime.now(TZ)
    status, all_items = [], []
    for feed in FEEDS:
        dest = os.path.join(RAW, feed["id"] + ".xml")
        code, ctype, err = download(feed["url"], dest)
        rec = dict(id=feed["id"], name=feed["name"], url=feed["url"], http=code, content_type=ctype)
        if err:
            rec.update(ok=False, reason=err, items=0, kept=0)
            status.append(rec)
            continue
        try:
            with open(dest, "rb") as f:
                data = f.read()
            parsed = parse_feed(data, feed)
        except Exception as e:
            rec.update(ok=False, reason=f"回應唔係有效 RSS／XML（{type(e).__name__}）", items=0, kept=0)
            status.append(rec)
            continue
        if not parsed:
            rec.update(ok=False, reason="回應冇 RSS 條目（可能係網頁而非 RSS）", items=0, kept=0)
            status.append(rec)
            continue
        dates = [parse_date(p["pub"]) for p in parsed]
        dates = [d for d in dates if d]
        newest = max(dates) if dates else None
        if newest and (now - newest).days > 14:
            rec.update(ok=False, reason=f"RSS 已停止更新（最新條目 {newest:%Y-%m-%d}）", items=len(parsed), kept=0,
                       newest=newest.isoformat())
            status.append(rec)
            continue
        kept = 0
        for p in parsed:
            if not p["title"] or not p["link"]:
                continue
            region, keep, why = classify(feed, p["link"], p["title"], p["cats"])
            d = parse_date(p["pub"])
            all_items.append(dict(source_id=feed["id"], source=feed["name"], region=region, kept=keep, drop_reason=why,
                                  title=p["title"], link=p["link"], summary=p["summary"],
                                  published=d.isoformat() if d else None, categories=p["cats"]))
            kept += int(keep)
        rec.update(ok=True, reason="", items=len(parsed), kept=kept, newest=newest.isoformat() if newest else None)
        status.append(rec)

    with open(os.path.join(BASE, "rss_items.json"), "w", encoding="utf-8") as f:
        json.dump(dict(fetched_at=now.isoformat(timespec="seconds"), timezone="Asia/Taipei", items=all_items), f, ensure_ascii=False, indent=1)
    with open(os.path.join(BASE, "rss_status.json"), "w", encoding="utf-8") as f:
        json.dump(dict(fetched_at=now.isoformat(timespec="seconds"), timezone="Asia/Taipei", sources=status), f, ensure_ascii=False, indent=1)
    for s in status:
        print(("OK  " if s["ok"] else "FAIL"), s["name"], s["http"], f"items={s['items']} kept={s['kept']}", s["reason"])
    print("total items:", len(all_items))

if __name__ == "__main__":
    main()
