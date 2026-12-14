#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scan_leak_candidates.py — 每日用關鍵字從 RSS 篩選與個人資料外洩相關嘅新聞，輸出候選清單 leak_candidates.json。

本腳本只負責「搵候選」，絕對唔會改寫 leaks_db.json 或 leaks_tracker.html。
只有人手核實後，確認係新事件或者舊事件有新進展，先另外追加（Append）落 leaks_db.json，
再用 python3 build_leaks_db.py --page-only 更新網頁。冇新消息就唔改專題庫。

用法：python3 scan_leak_candidates.py            # 先重新抓 RSS，再篩選
      python3 scan_leak_candidates.py --no-fetch  # 用現有 rss_items.json 篩選
      python3 scan_leak_candidates.py --hours 48  # 篩選最近幾多小時（預設 36）
"""
import json, os, re, sys, subprocess
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
TZ = timezone(timedelta(hours=8))
DB = os.path.join(BASE, "leaks_db.json")
OUT = os.path.join(BASE, "leak_candidates.json")

KEYWORDS = [
    "資料外洩", "資料外泄", "資料泄露", "資料泄漏", "數據外洩", "數據外泄", "數據泄露", "個人資料外", "私隱外洩",
    "資料被盜", "資料被竊", "資料被竊取", "資料遭", "資料洩露", "資料保安事故", "私隱事故", "資料事故",
    "未經授權存取", "未經授權查閱", "未經授權取得", "未經授權訪問", "未授權存取", "黑客入侵", "駭客入侵", "遭黑客", "遭駭客",
    "勒索軟件", "暗網", "私隱專員", "私隱公署", "個人資料私隱",
    "data breach", "data leak", "leaked data", "customer data", "personal data", "personal information",
    "dark web", "hacked", "cyberattack", "cyber-attack", "cyber attack", "ransomware", "privacy watchdog",
    "unauthorised access", "unauthorized access", "stolen customer",
]
# 要同時有「資料／私隱」意思先算，避免「黑客」泛指網絡攻擊
DATA_WORDS = re.compile(r"資料|數據|私隱|個人資料|客戶|data|privacy|customer|personal", re.I)
HK_WORDS = re.compile(r"香港|港|hong kong|hk", re.I)

GENERAL_RE = re.compile(r"趨勢|幕後推手|Most Hong Kong firms|how many victims|風險|憂慮|指引|立法|post-quantum|後量子", re.I)

PROGRESS_WORDS = re.compile(r"新進展|更新|擴大|增至|上調|暗網|出售|兜售|調查|報告|裁定|罰款|執行通知|賠償|通報|證實|承認|拘捕|起訴|跟進|其後|再有")

def load_db():
    return json.load(open(DB, encoding="utf-8"))

def org_terms(rec):
    """由機構名稱抽出可以用嚟配對嘅詞。"""
    names = set()
    full = rec["organization"]
    short = rec.get("organization_short") or full
    for n in (short,):
        n = n.strip()
        if len(n) >= 2:
            names.add(n)
    for m in re.findall(r"[A-Za-z][A-Za-z0-9/\.\- ]{2,}", full):
        m = m.strip()
        if len(m) >= 3 and m.lower() not in {"app", "the", "hong", "kong"}:
            names.add(m)
    # 常見別名
    alias = {
        "蘇黎世保險": ["蘇黎世", "Zurich"],
        "香港永明金融": ["永明", "Sun Life"],
        "崇光百貨": ["崇光", "SOGO", "Sogo"],
        "實惠集團有限公司": ["實惠", "Pricerite"],
        "豐澤": ["豐澤", "Fortress"],
        "衛訊": ["衛訊", "Wilson"],
        "冠興食品": ["冠興", "Koonhing"],
        "位元堂": ["位元堂", "Wai Yuen Tong"],
        "會計師公會": ["會計師公會", "Institute of Certified Public Accountants", "HKICPA"],
        "豐澤": ["豐澤", "Fortress"],
        "醫院管理局": ["醫院管理局", "醫管局", "Hospital Authority"],
        "八達通卡有限公司": ["八達通", "Octopus"],
        "國泰航空": ["國泰", "Cathay"],
        "城市售票網": ["城市售票網", "URBTIX"],
        "康樂及文化事務署 SmartPLAY 康體通": ["SmartPLAY", "康體通"],
        "香港都會大學": ["都會大學", "都大"],
        "香港科技大學": ["科大"],
    }
    for k, v in alias.items():
        if k in full or k == short:
            names.update(v)
    return names

def match_existing(text, db):
    hits = []
    low = text.lower()
    for rec in db["records"]:
        for t in org_terms(rec):
            if t.lower() in low:
                hits.append(rec)
                break
    return hits

def main():
    hours = 36
    if "--hours" in sys.argv:
        hours = float(sys.argv[sys.argv.index("--hours") + 1])
    if "--no-fetch" not in sys.argv:
        subprocess.run([sys.executable, os.path.join(BASE, "fetch_rss.py")], check=False, stdout=subprocess.DEVNULL)
    data = json.load(open(os.path.join(BASE, "rss_items.json"), encoding="utf-8"))
    # 連同純文字來源（東方日報／東網、香港01）一齊篩選；純文字來源要另外執行 fetch_text_sources.py 更新
    tp = os.path.join(BASE, "text_items.json")
    if os.path.exists(tp):
        data = dict(data)
        data["items"] = list(data["items"]) + json.load(open(tp, encoding="utf-8"))["items"]
    db = load_db()
    now = datetime.now(TZ)
    cutoff = now - timedelta(hours=hours)
    cands, seen = [], set()
    for it in data["items"]:
        if not it.get("published"):
            continue
        if it.get("drop_reason", "").startswith("博客"):
            continue
        pub = datetime.fromisoformat(it["published"])
        if pub < cutoff:
            continue
        if it["link"] in seen:
            continue
        text = it["title"] + " " + (it.get("summary") or "")
        low = text.lower()
        kws = [k for k in KEYWORDS if k.lower() in low]
        if not kws:
            continue
        if not DATA_WORDS.search(text):
            continue
        seen.add(it["link"])
        existing = match_existing(text, db)
        hk = bool(HK_WORDS.search(text)) or it.get("region") == "hk"
        general = bool(GENERAL_RE.search(it["title"]))
        if existing:
            known = []
            for r in existing:
                ds = [r["date"]] + [u.get("date", "") for u in r.get("updates", [])] + [l.get("date", "") for l in r.get("links", [])]
                known.append(max(d for d in ds if d))
            latest_known = max(known)
            if pub.strftime("%Y-%m-%d") <= latest_known:
                status = "已收錄事件，未見新進展"
                note = "提及已收錄機構：" + "、".join(sorted({r["organization_short"] for r in existing})) + f"；專題庫已記錄到 {latest_known} 的報道，呢篇唔遲過該日期。"
            else:
                status = "已收錄機構，可能有新進展"
                note = "提及已收錄機構：" + "、".join(sorted({r["organization_short"] for r in existing})) + f"；報道日期遲過專題庫已知最新日期 {latest_known}，請人手核實係咪新進展。"
        elif general:
            status = "一般評論／趨勢，非個別事件"
            note = "講資料外洩趨勢或工具風險，冇指明個別香港機構，一般唔需要加入專題庫。"
        elif not hk:
            status = "非香港事件"
            note = "未見同香港機構或香港人士有關，一般唔屬於本專題庫範圍。"
        else:
            status = "可能新事件"
            note = "未喺專題庫搵到對應機構，需核實是否香港個人資料外洩事件。"
        cands.append({
            "title": it["title"],
            "link": it["link"],
            "source": it["source"],
            "published": it["published"],
            "summary": (it.get("summary") or "")[:300],
            "keywords": kws,
            "hong_kong_related": hk,
            "status": status,
            "matched_records": [{"id": r["id"], "organization": r["organization"], "date": r["date"]} for r in existing],
            "note": note,
        })
    cands.sort(key=lambda c: c["published"], reverse=True)
    result = {
        "scanned_at": now.isoformat(timespec="seconds"),
        "timezone": "Asia/Taipei",
        "rss_fetched_at": data.get("fetched_at"),
        "window_hours": hours,
        "keywords": KEYWORDS,
        "candidate_count": len(cands),
        "candidates": cands,
        "rule": "本檔只係候選清單。未經核實嘅 RSS 標題唔會寫入 leaks_db.json。",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    if not cands:
        print("無新外洩候選，專題庫不改")
    else:
        print(f"找到 {len(cands)} 條外洩相關候選（最近 {hours:g} 小時），已寫入 leak_candidates.json。專題庫未有改動，需人手核實後先決定是否追加。")
        for c in cands:
            print(f"- [{c['status']}] {c['published'][:16].replace('T',' ')} {c['source']}｜{c['title']}")
            print(f"    {c['link']}")
            print(f"    {c['note']}")
        groups = {}
        for c in cands:
            groups[c["status"]] = groups.get(c["status"], 0) + 1
        print("分類：" + "；".join(f"{k} {v} 條" for k, v in groups.items()))

if __name__ == "__main__":
    main()
