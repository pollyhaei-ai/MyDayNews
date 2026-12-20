#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_daily_news.py — 讀取 rss_items.json，合併同一單新聞（跨媒體、跨中英文），
分成「香港焦點」與「國際大事」，每板塊揀 8–10 條，生成 daily_candidates.json、index.html（主頁）同 daily_news.html（同步副本）。
一句背景只取自 RSS 摘要（或標題），唔會自行補充內容。
用法：python3 build_daily_news.py [--date YYYY-MM-DD]
"""
import json, os, re, html, argparse, sys
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit

BASE = os.path.dirname(os.path.abspath(__file__))
TZ = timezone(timedelta(hours=8))
WINDOW_HOURS = 40          # 只考慮最近 40 小時內發布嘅報道
TARGET_MIN, TARGET_MAX = 8, 10

# ---------- 文字處理 ----------
def media_key(source_id):
    return {"scmp_hk": "scmp", "scmp_news": "scmp"}.get(source_id, source_id)

MEDIA_SHORT = {
    "rthk_local": "香港電台", "rthk_intl": "香港電台", "govnews": "政府新聞網", "gia": "政府新聞公報",
    "scmp": "SCMP 南華早報", "stheadline": "星島頭條", "bastille": "巴士的報", "bbc_world": "BBC",
    "bbc_zh": "BBC 中文", "guardian_world": "The Guardian", "aljazeera": "Al Jazeera", "nyt_world": "New York Times",
    "cna_world": "CNA", "france24": "France 24", "un_news": "UN News",
    "oriental": "東方日報／東網", "hk01": "香港01", "mingpao": "明報", "reuters": "Reuters", "ap": "AP",
}
# 政府新聞網／公報屬官方資訊
OFFICIAL = {"govnews", "gia"}
# 人名／機構名概念：單獨相同唔代表同一單新聞
PERSON_CONCEPTS = {"johnlee", "chen", "xi", "trump", "putin", "martin", "president", "mayor"}
PLACE_CONCEPTS = {"shamshuipo", "cheungsha"}

# 中英對照概念（只用嚟判斷係咪同一單新聞，唔會顯示）
CONCEPTS = {
    "epstein": ["epstein", "愛潑斯坦", "愛潑斯坦案"],
    "meta": ["meta", "whatsapp", "instagram", "facebook", "threads"],
    "outage": ["outage", "down", "故障", "死機", "失靈", "異常", "受阻"],
    "gansu": ["gansu", "甘肅", "會寧", "huining", "northwest china", "north-western china", "northwestern china", "中國西北"],
    "earthquake": ["earthquake", "quake", "地震"],
    "g20": ["g20", "二十國", "group of 20"],
    "xi": ["xi jinping", " xi ", "習近平", "習主席"],
    "eu": [" eu ", "european union", "歐盟", "von der leyen", "馮德萊恩", "costa", "科斯塔"],
    "hkust": ["nancy ip", "葉玉如", "hkust reappoints", "科大校長"],
    "president": ["president", "校長"],
    "visitors": ["visitor arrivals", "arrivals in", "訪港旅客", "訪港客", "旅發局"],
    "budget": ["財政預算案", "預算案", "budget"],
    "johnlee": ["john lee", "李家超"],
    "plenum": ["plenum", "五中全會", "strict discipline", "從嚴"],
    "toilet": ["toilet", "cubicle", "廁格", "運動場"],
    "shamshuipo": ["sham shui po", "深水埗"],
    "zurich": ["zurich", "蘇黎世"],
    "darkweb": ["dark web", "darkweb", "暗網"],
    "breach": ["data breach", "data leak", "資料外洩", "數據外洩", "資料泄露", "個人資料", "customer data", "客戶資料", "數據"],
    "romance": ["romance scam", "情緣", "網上情緣", "裸聊"],
    "ethereum": ["ethereum", "以太"],
    "bondi": ["bondi", "邦迪"],
    "serbia": ["serbia blast", "serbian blast", "serbia explosion", "serbian explosives", "blast at explosives", "塞爾維亞炸藥廠", "塞爾維亞不排除", "巴里奇", "serbia", "serbian", "塞爾維亞"],
    "explosion": ["explosion", "blast", "爆炸"],
    "chen": ["chan kwok-ki", "陳國基", "政務司司長前赴北京"],
    "beijing": ["beijing", "北京"],
    "site": ["construction site", "地盤", "工傷", "工業意外", "工作意外"],
    "cheungsha": ["cheung sha wan", "長沙灣"],
    "cold": ["temperature", "cold", "氣溫", "寒冷", "降溫"],
    "cathay": ["cathay", "國泰"],
    "woolworths": ["woolworths"],
    "cyber": ["cyber", "hack", "網絡攻擊", "黑客", "駭客"],
    "iran": ["iran", "伊朗"],
    "kuwait": ["kuwait", "科威特"],
    "india": ["india", "印度"],
    "canada": ["canada", "加拿大"],
    "martin": ["paul martin"],
    "nkorea": ["north korea", "北韓", "朝鮮"],
    "japan": ["japan", "日本"],
    "ukraine": ["ukraine", "烏克蘭"],
    "russia": ["russia", "俄羅斯", "putin", "普京", "普丁"],
    "israel": ["israel", "以色列"],
    "gaza": ["gaza", "加沙"],
    "trump": ["trump", "特朗普", "川普"],
    "putin": ["putin", "普京", "普丁"],
    "mine": ["mine", "礦"],
    "ai": [" ai ", "artificial intelligence", "人工智能", "人工智慧"],
    "la": ["los angeles", "洛杉磯"],
    "mayor": ["mayor", "市長"],
    "sportsground": ["運動場", "sports ground", "venue checks", "廁格", "toilet cubicle"],
    "siteaccident": ["工作意外", "工業意外", "工傷"],
    "sportsground": ["運動場", "sports ground", "venue checks", "廁格", "toilet cubicle"],
    "siteaccident": ["工作意外", "工業意外", "工傷"],
    "houthi": ["houthi", "胡塞"],
    "saudi": ["saudi", "沙特", "沙烏地"],
    "hormuz": ["hormuz", "霍爾木茲", "霍峽"],
    "usboatstrike": ["boat strike", "販毒船", "drug boat", "drug-trafficking boat", "drug trafficking boat"],
    "oct7inquiry": ["oct. 7", "oct 7", "october 7", "7 october", "10.7襲擊", "十月七日", "10月7日"],
}

STOP_EN = set("""a an the and or of to in on for at by with from as is are was were be been it its this that these those
after before over into about up out new says say said will would could may might has have had not no more most than
amid his her their our your who what how why when which he she they we you i us""".split())
STOP_ZH = set("的了在是和與及或就也都被把對為於等將已再又中上下個名有指稱表示今日昨日本港香港報道消息新聞有片獨家持續更新附圖只有中文".replace("", " ").split()) 
ZH_STOP_CHARS = set("的了在是和與及或就也都被把對為於等將已再又中")

def norm(s):
    s = s.lower()
    s = s.replace("’", "'").replace("‘", "'")
    return " " + re.sub(r"\s+", " ", s) + " "

# 呢啲概念可以喺 RSS 摘要搵（其他概念只睇標題，避免摘要提及順帶話題而誤併）
SUMMARY_CONCEPTS = {"meta", "outage", "gansu", "serbia", "zurich", "darkweb", "sportsground", "toilet", "budget"}

def summary_ok(c, blob):
    need = {"gansu": ("earthquake", "quake", "地震"), "serbia": ("blast", "explosion", "爆炸"),
            "zurich": ("data", "資料", "數據", "dark web", "暗網"), "darkweb": ("data", "資料", "數據"),
            "budget": ("hong kong", "香港", "paul chan", "陳茂波")}
    if c in need:
        return any(k in blob for k in need[c])
    return True

def concepts_of(item):
    t = norm(item["title"] + " " + item["summary"][:800])
    t2 = norm(item["title"])
    blob = t
    found = set()
    for c, kws in CONCEPTS.items():
        for kw in kws:
            if kw in t2 or (kw in t and c in SUMMARY_CONCEPTS and summary_ok(c, t)):
                found.add(c)
                break
    # 條件概念：要配合事件類型先算同一單新聞
    if "serbia" in found and not any(k in blob for k in ("blast", "explosion", "爆炸")):
        found.discard("serbia")
    if "budget" in found and not any(k in blob for k in ("hong kong", "香港", "paul chan", "陳茂波", "財政司")):
        found.discard("budget")
    if "shamshuipo" in found and "siteaccident" in found:
        found.discard("shamshuipo")
    if "houthi" in found and "prison" in blob:
        found.discard("houthi")
    if any(k in t2 for k in ("muse", "signal")) and any(k in t2 for k in ("私隱", "privacy", "讀取")):
        found -= {"meta", "outage"}
        found.add("muse_privacy")
    return found

def is_zh(s):
    return len(re.findall(r"[\u4e00-\u9fff]", s)) > len(re.findall(r"[A-Za-z]", s)) / 3

def tokens(title):
    t = norm(title)
    toks = set()
    for w in re.findall(r"[a-z][a-z'\-]+", t):
        w = w.strip("'-")
        if len(w) >= 3 and w not in STOP_EN:
            toks.add(w)
    for seg in re.findall(r"[\u4e00-\u9fff]+", t):
        seg2 = "".join(ch for ch in seg if ch not in ZH_STOP_CHARS)
        for i in range(len(seg2) - 1):
            toks.add(seg2[i:i + 2])
    for n in re.findall(r"\d+(?:[.,]\d+)?", t):
        if len(n) >= 2:
            toks.add("#" + n.replace(",", ""))
    return toks

def jacc(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)

# ---------- 過濾雜項 ----------
NOISE_TITLE = [
    r"【重溫】", r"Juicy叮", r"每日雜誌", r"大棋盤", r"社評", r"報章摘要", r"天氣", r"天文台｜",
    r"恒指", r"港股", r"weekend reads", r"^Watch:", r"live updates|latest updates", r"食療", r"防臭",
    r"銀線灣", r"泳灘", r"游泳池", r"酒牌局", r"港匯指數", r"紅潮", r"全日升幅", r"股價",
]
NOISE_RE = re.compile("|".join(NOISE_TITLE), re.I)

def is_noise(it):
    if NOISE_RE.search(it["title"]):
        return True
    if it["source_id"] == "gia":
        # 公報只保留較具新聞性嘅：之後由評分決定；例行通告靠關鍵字扣分
        if re.search(r"懸掛紅旗|暫時關閉|會議$|舉行會議|任命|致辭|發言|談話內容|探訪|刊憲|草圖|地圖", it["title"]):
            return True
    return False

def hours_between(a, b):
    if not a or not b: return 999
    return abs((datetime.fromisoformat(a) - datetime.fromisoformat(b)).total_seconds()) / 3600

# ---------- 聚類 ----------
# 太籠統、單獨出現唔代表同一單新聞嘅概念
GENERIC = {"g20", "trump", "xi", "ai", "cyber", "explosion", "breach", "outage", "president", "mine",
           "beijing", "japan", "israel", "russia", "ukraine", "india", "canada", "iran", "eu", "saudi",
           "meta", "gaza", "site", "cold", "mayor", "darkweb", "putin", "earthquake"}

def pair_score(A, B, ia, ib):
    """回傳相似度；None 表示唔可以合併。"""
    ta, ca, za = A
    tb, cb, zb = B
    if ia["link"] == ib["link"]:
        return 9.0
    if hours_between(ia["published"], ib["published"]) > 36:
        return None
    shared = ca & cb
    spec = shared - GENERIC
    lex = jacc(ta, tb)
    if za == zb and lex >= 0.30:
        return 1 + lex
    if za == zb and lex >= 0.15 and spec:
        return 0.8 + lex
    # 有一個具體概念（人物、地方、機構、事件名）相同，就當同一單新聞
    if len(spec) >= 1:
        return 0.7 + 0.1 * len(spec) + lex
    # Meta 故障：Meta／WhatsApp 加上「故障」先算同一單
    if {"meta", "outage"} <= shared:
        return 0.7
    return None

def cluster(items):
    n = len(items)
    feats = [(tokens(it["title"]), concepts_of(it), is_zh(it["title"])) for it in items]
    pairs = []
    for i in range(n):
        for j in range(i + 1, n):
            s = pair_score(feats[i], feats[j], items[i], items[j])
            if s is not None:
                pairs.append((s, i, j))
    pairs.sort(reverse=True)
    members = {i: [i] for i in range(n)}
    owner = list(range(n))
    for s, i, j in pairs:
        a, b = owner[i], owner[j]
        if a == b:
            continue
        A, B = members[a], members[b]
        # 平均連結：兩個群組之間大部分配對都要相似，避免串連唔相關新聞
        tot, okc, ssum = 0, 0, 0.0
        for x in A:
            for y in B:
                tot += 1
                ps = pair_score(feats[x], feats[y], items[x], items[y])
                if ps is not None:
                    okc += 1; ssum += ps
        if okc / tot < 0.5:
            continue
        members[a] = A + B
        del members[b]
        for y in B:
            owner[y] = a
    return list(members.values())

# ---------- 背景句 ----------
def first_sentences(text, limit=110):
    text = re.sub(r"\s*編輯：\S+\s*$", "", text or "").strip()
    text = re.sub(r"\s*(相關新聞|相關閲讀|相關閱讀)[:：].*$", "", text)
    if not text:
        return ""
    parts = re.split(r"(?<=[。！？])|(?<=[.!?])\s+(?=[A-Z\"“])", text)
    parts = [p.strip() for p in parts if p and p.strip()]
    out = ""
    for p in parts:
        if out and len(out) + len(p) > limit:
            break
        out = (out + ("" if is_zh(p) or not out else " ") + p).strip()
        if len(out) >= 30:
            break
    if len(out) > limit + 40:
        cut = out[:limit]
        k = max(cut.rfind("，"), cut.rfind(", "), cut.rfind(" "))
        out = (cut[:k] if k > 40 else cut).rstrip("，, ") + "…"
    return out

def pick_background(members, headline=None):
    ht = tokens(headline or "")
    def cand(m):
        return first_sentences(m["summary"])
    pool = [m for m in members if m["summary"] and len(cand(m)) >= 12 and cand(m).strip() != m["title"].strip()]
    if not pool:
        return (headline or members[0]["title"]), members[0]["source"], "title"
    def key(m):
        zh = 1 if is_zh(m["summary"]) else 0
        official = 0 if m["source_id"] in OFFICIAL else 1
        close = jacc(tokens(m["title"]), ht) if ht else 0
        side = 0 if SIDE_ANGLE.search(m["title"]) else 1
        return (zh, side, official, close, len(cand(m)))
    best = max(pool, key=key)
    return cand(best), best["source"], "summary"

def clean_title(t):
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"^(有片|獨家|持續更新)[｜|]\s*", "", t)
    t = re.sub(r"[｜|]\s*(有片|持續更新|獨家)\s*$", "", t)
    return t.strip()

SIDE_ANGLE = re.compile(r"醫生揭|先兆|老婦|網民[:：]|專家籲|健康|養生|食療")

def pick_title(members, region):
    zh = [m for m in members if is_zh(m["title"]) and m["source_id"] not in OFFICIAL]
    pool = zh or [m for m in members if m["source_id"] not in OFFICIAL] or members
    pref = {"rthk_local": 3, "rthk_intl": 3, "stheadline": 2, "bbc_zh": 2, "bastille": 1}
    def key(m):
        t = clean_title(m["title"])
        side = -4 if SIDE_ANGLE.search(t) else 0
        if re.search(r"死|罹難|death|kill", t, re.I):
            side += 2
        return (side + pref.get(m["source_id"], 0), -abs(len(t) - 26))
    best = max(pool, key=key)
    return clean_title(best["title"]), best

# ---------- 評分 ----------
def score(cluster_members, now):
    medias = {media_key(m["source_id"]) for m in cluster_members}
    news_medias = {m for m in medias if m not in OFFICIAL}
    latest = max((datetime.fromisoformat(m["published"]) for m in cluster_members if m["published"]), default=None)
    age_h = (now - latest).total_seconds() / 3600 if latest else 99
    s = 3.0 * len(news_medias) + (0.5 if medias & OFFICIAL else 0)
    s += max(0.0, 3.0 - age_h / 12.0)
    if any(m["summary"] for m in cluster_members):
        s += 0.5
    return s, len(news_medias), latest

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="頁面日期 YYYY-MM-DD（預設今日）")
    ap.add_argument("--auto", action="store_true", help="唔理 daily_selection.json，一律用自動精選（每日入口 daily_update.sh 會用）")
    args = ap.parse_args()
    data = json.load(open(os.path.join(BASE, "rss_items.json"), encoding="utf-8"))
    status = json.load(open(os.path.join(BASE, "rss_status.json"), encoding="utf-8"))
    # 純文字來源（冇可用 RSS 嘅媒體：新聞 sitemap／列表頁），由 fetch_text_sources.py 生成
    tp = os.path.join(BASE, "text_items.json")
    if os.path.exists(tp):
        data = dict(data)
        data["items"] = list(data["items"]) + json.load(open(tp, encoding="utf-8"))["items"]
    tsp = os.path.join(BASE, "text_status.json")
    if os.path.exists(tsp):
        status = dict(status)
        status["sources"] = list(status["sources"]) + json.load(open(tsp, encoding="utf-8"))["sources"]
    now = datetime.now(TZ)
    page_date = args.date or now.strftime("%Y-%m-%d")
    cutoff = now - timedelta(hours=WINDOW_HOURS)

    items = []
    seen = set()
    for it in data["items"]:
        if not it["kept"] or not it["published"]:
            continue
        if datetime.fromisoformat(it["published"]) < cutoff:
            continue
        if it["link"] in seen:
            continue
        seen.add(it["link"])
        if is_noise(it):
            continue
        items.append(it)

    groups = cluster(items)
    clusters = []
    for g in groups:
        mem = [items[i] for i in g]
        regions = [m["region"] for m in mem]
        hk = regions.count("hk"); intl = regions.count("intl")
        region = "hk" if hk >= intl and hk > 0 else "intl"
        # 若香港媒體報道國際事件（例如 Meta 全球故障），以多數來源所在板塊為準；平手歸香港
        s, nm, latest = score(mem, now)
        title, tsrc = pick_title(mem, region)
        bg, bgsrc, bgkind = pick_background(mem, title)
        links, seen_m = [], set()
        for m in sorted(mem, key=lambda m: (m["source_id"] in OFFICIAL, m["published"] or ""), reverse=False):
            mk = media_key(m["source_id"])
            if (mk, m["link"]) in seen_m:
                continue
            seen_m.add((mk, m["link"]))
            links.append(dict(media=MEDIA_SHORT.get(mk, m["source"]), url=m["link"], title=clean_title(m["title"]),
                              published=m["published"], official=m["source_id"] in OFFICIAL))
        # 同一媒體多篇：保留最新一篇
        # 群組主要概念
        core = set()
        for m in mem:
            core |= concepts_of(m)
        core_spec = core - GENERIC
        title_tok = tokens(title)
        def rel(l):
            lt = tokens(l["title"])
            return jacc(lt, title_tok)
        by_media = {}
        head_c = concepts_of(dict(title=title, summary=""))
        for m in mem:
            mk = media_key(m["source_id"])
            mc = concepts_of(m)
            # 純文字來源（冇摘要）只可以靠標題判斷：如果群組標題有事件概念，
            # 而呢篇標題冇標題層面相似、亦冇共同事件概念，就唔列出（避免只因同一人名／地區而誤掛）
            if m.get("via") == "text":
                head_ev = head_c - PERSON_CONCEPTS
                m_ev = mc - PERSON_CONCEPTS
                if "siteaccident" in head_ev:
                    # 地盤工傷：只係同一個地區（深水埗／長沙灣）唔算同一單新聞
                    head_ev = head_ev - PLACE_CONCEPTS
                    m_ev = m_ev - PLACE_CONCEPTS
                if head_ev and not (m_ev & head_ev) and rel(dict(title=m["title"])) < 0.12:
                    continue
                if "nkorea" in head_c and not re.search(r"北韓|朝鮮民主主義|north korea", m["title"], re.I)                         and rel(dict(title=m["title"])) < 0.12:
                    continue
            # 摘要帶入嘅概念可能誤併：標題同群組概念完全無關、而且同標題字詞唔相似就唔列出
            if core_spec and not (mc & core_spec) and rel(dict(title=m["title"])) < 0.1 and not (mc & core):
                continue
            l = dict(media=MEDIA_SHORT.get(mk, m["source"]), url=m["link"], title=clean_title(m["title"]),
                     published=m["published"], official=m["source_id"] in OFFICIAL)
            cur = by_media.get(l["media"])
            lkey = (round(rel(l), 2), len(concepts_of(m) & head_c), l["published"] or "")
            if cur is None or lkey > cur[0]:
                by_media[l["media"]] = (lkey, l)
        links = sorted((v[1] for v in by_media.values()), key=lambda l: (l["official"], l["media"]))
        if not links:
            continue
        clusters.append(dict(region=region, score=round(s, 2), media_count=nm, latest=latest.isoformat() if latest else None,
                             title=title, background=bg, background_source=bgsrc, background_from=bgkind,
                             links=links, member_titles=[clean_title(m["title"]) for m in mem]))

    out = dict(generated_at=now.isoformat(timespec="seconds"), timezone="Asia/Taipei", page_date=page_date,
               window_hours=WINDOW_HOURS, rss_sources=status["sources"], clusters=sorted(clusters, key=lambda c: -c["score"]))
    with open(os.path.join(BASE, "daily_candidates.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for reg in ("hk", "intl"):
        print("=====", reg)
        for c in [c for c in out["clusters"] if c["region"] == reg][:25]:
            print(f'{c["score"]:5} m={c["media_count"]} {c["title"][:60]}  || ' + " / ".join(l["media"] for l in c["links"]))
    print()
    build_page(page_date)

# ---------- 精選同生成網頁 ----------
LOW_VALUE = re.compile(r"鼠蹤|Juicy|馬場|國際賽|單管雙程|注資|股價|Gain|網民", re.I)
TOPIC_CAP = [  # 同一主題最多佔幾條，避免例如 G20 佔晒成個板塊
    (re.compile(r"G20|二十國"), 2),
    (re.compile(r"五中全會|宣講會"), 1),
]

def auto_select(cands, region, n=TARGET_MAX):
    picked, topic_count = [], {}
    for c in cands:
        if c["region"] != region:
            continue
        if LOW_VALUE.search(c["title"]):
            continue
        if region == "hk" and c["media_count"] == 0:
            continue
        blocked = False
        for rx, cap in TOPIC_CAP:
            if rx.search(" ".join(c["member_titles"])):
                if topic_count.get(rx.pattern, 0) >= cap:
                    blocked = True
                else:
                    topic_count[rx.pattern] = topic_count.get(rx.pattern, 0) + 1
        if blocked:
            continue
        picked.append(dict(c))
        if len(picked) >= n:
            break
    return picked

def find_cluster(cands, needle):
    for c in cands:
        if needle in c["title"] or any(needle in t for t in c["member_titles"]):
            return c
    return None

cands_items = []

def apply_selection(cands, sel, region):
    out = []
    for spec in sel.get(region, []):
        if isinstance(spec, str):
            spec = {"match": spec}
        c = find_cluster(cands, spec["match"])
        if not c:
            print(f"[警告] 揀選檔搵唔到：{spec['match']}")
            continue
        c = json.loads(json.dumps(c))
        for extra in spec.get("merge", []):
            e = find_cluster(cands, extra)
            if not e:
                print(f"[警告] 合併搵唔到：{extra}")
                continue
            have = {(l["media"], l["url"]) for l in c["links"]}
            medias = {l["media"] for l in c["links"]}
            for l in e["links"]:
                if l["media"] not in medias:
                    c["links"].append(l); medias.add(l["media"])
            c["member_titles"] += e["member_titles"]
        if spec.get("title"):
            # 只可以用返 RSS 入面出現過嘅原標題
            if spec["title"] in c["member_titles"] or any(spec["title"] == l["title"] for l in c["links"]):
                c["title"] = spec["title"]
            else:
                print(f"[警告] 指定標題唔係 RSS 原標題，忽略：{spec['title']}")
        if spec.get("drop_links"):
            c["links"] = [l for l in c["links"] if not any(d in l["title"] for d in spec["drop_links"])]
        if spec.get("prefer_links"):
            # 同一媒體有多篇時，指定用邊一篇（用來源原標題片段指定；只可以用來源入面真係有嘅文章）
            for pref in spec["prefer_links"]:
                src = next((x for x in cands_items if pref in x["title"] and x.get("kept")), None)
                if not src:
                    print(f"[警告] prefer_links 搵唔到：{pref}")
                    continue
                mk = media_key(src["source_id"])
                media = MEDIA_SHORT.get(mk, src["source"])
                newl = dict(media=media, url=src["link"], title=clean_title(src["title"]),
                            published=src["published"], official=src["source_id"] in OFFICIAL)
                c["links"] = [l for l in c["links"] if l["media"] != media] + [newl]
                if newl["title"] not in c["member_titles"]:
                    c["member_titles"].append(newl["title"])
        c["links"].sort(key=lambda l: (l["official"], l["media"]))
        if spec.get("merge"):
            # 合併之後，背景改用同顯示標題對應嗰篇（或中文）摘要
            pool = []
            for l in c["links"]:
                src = next((x for x in cands_items if x["link"] == l["url"]), None)
                if src:
                    pool.append(src)
            if pool:
                bg, bgsrc, bgkind = pick_background(pool, c["title"])
                c["background"], c["background_source"], c["background_from"] = bg, bgsrc, bgkind
        out.append(c)
    return out

def fmt_time(iso):
    if not iso:
        return ""
    d = datetime.fromisoformat(iso)
    return d.strftime("%m-%d %H:%M")

text_fetched = ""

def render_html(page_date, generated, hk, intl, sources, fetched_at):
    e = html.escape
    def item(c, idx):
        links = []
        for l in c["links"]:
            label = l["media"] + ("（官方）" if l["official"] else "")
            links.append(f'<a href="{e(l["url"])}" target="_blank" rel="noopener" title="{e(l["title"])}">{e(label)}</a>')
        multi = f'<span class="cnt">{len(c["links"])} 個來源</span>' if len(c["links"]) > 1 else ""
        bg = c["background"]
        bgline = f'<p class="bg">{e(bg)}</p>' if bg and bg.strip() != c["title"].strip() else ""
        first = c["links"][0]["url"] if c["links"] else "#"
        # 標題連去主標題來源
        for l in c["links"]:
            if l["title"] == c["title"]:
                first = l["url"]; break
        return f'''<li class="item">
  <div class="num">{idx}</div>
  <div class="body">
    <h3><a href="{e(first)}" target="_blank" rel="noopener">{e(c["title"])}</a></h3>
    {bgline}
    <div class="links"><span class="lbl">原文：</span>{"".join(links)}{multi}</div>
  </div>
</li>'''
    def section(title, arr, sid):
        lis = "\n".join(item(c, i + 1) for i, c in enumerate(arr))
        note = "" if len(arr) >= TARGET_MIN else f'<p class="warn">本板塊只有 {len(arr)} 條，來源不足，未有湊數。</p>'
        return f'''<section id="{sid}">
  <h2>{title}<span class="badge">{len(arr)} 條</span></h2>
  {note}
  <ol class="list">
{lis}
  </ol>
</section>'''
    rows = []
    for s in sources:
        ok = s.get("ok")
        rows.append(f'<tr><td>{e(s["name"])}</td><td class="{"ok" if ok else "fail"}">{"成功" if ok else "失敗"}</td><td>{e(str(s.get("http","")))}</td><td>{s.get("items",0)}</td><td>{e(s.get("reason",""))}</td></tr>')
    gen = datetime.fromisoformat(generated).strftime("%Y-%m-%d %H:%M")
    fet = datetime.fromisoformat(fetched_at).strftime("%Y-%m-%d %H:%M") if fetched_at else gen
    return f'''<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>每日新聞導航 {e(page_date)}</title>
<style>
body{{font-family:-apple-system,"PingFang TC","Noto Sans TC","Microsoft JhengHei",sans-serif;margin:0;background:#f5f6f8;color:#1f2328;line-height:1.55}}
header{{background:#1f3a5f;color:#fff;padding:20px 16px}}
header h1{{margin:0 0 6px;font-size:24px}}
header p{{margin:2px 0;font-size:14px;opacity:.9}}
nav{{margin-top:10px}}
.topbtns{{margin:12px 0 4px!important}}
.btn-leaks{{display:inline-block;background:#ffb703;color:#1f2328;font-weight:700;font-size:15px;padding:8px 18px;border-radius:8px;text-decoration:none;box-shadow:0 2px 4px rgba(0,0,0,.25)}}
.btn-leaks:hover{{background:#ffc933}}
.btn-archive{{display:inline-block;background:#fff;color:#1f3a5f;font-weight:700;font-size:15px;padding:8px 18px;border-radius:8px;text-decoration:none;box-shadow:0 2px 4px rgba(0,0,0,.25);margin-left:8px}}
.btn-archive:hover{{background:#e8eef6}}
nav a{{color:#fff;margin-right:14px;text-decoration:underline}}
main{{max-width:980px;margin:0 auto;padding:16px}}
section{{background:#fff;border-radius:10px;padding:14px 18px;margin:16px 0;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
h2{{font-size:20px;margin:4px 0 12px;border-left:5px solid #1f3a5f;padding-left:10px}}
.badge{{font-size:13px;background:#e8eef6;color:#1f3a5f;border-radius:10px;padding:2px 8px;margin-left:8px;vertical-align:middle}}
ol.list{{list-style:none;padding:0;margin:0}}
.item{{display:flex;gap:12px;padding:12px 0;border-top:1px solid #eee}}
.num{{flex:0 0 28px;height:28px;border-radius:50%;background:#1f3a5f;color:#fff;text-align:center;line-height:28px;font-size:14px}}
h3{{margin:0 0 4px;font-size:17px}}
h3 a{{color:#0b3d91;text-decoration:none}}
h3 a:hover{{text-decoration:underline}}
.bg{{margin:2px 0 6px;color:#444;font-size:15px}}
.links{{font-size:13px;color:#666}}
.links a{{display:inline-block;margin:2px 6px 2px 0;padding:1px 8px;border:1px solid #c9d4e5;border-radius:12px;color:#1f3a5f;text-decoration:none;background:#f7f9fc}}
.links a:hover{{background:#e8eef6}}
.cnt{{margin-left:4px;color:#888}}
.warn{{color:#a15c00}}
table{{border-collapse:collapse;width:100%;font-size:13px}}
td,th{{border-bottom:1px solid #eee;padding:5px 6px;text-align:left}}
.ok{{color:#1a7f37}} .fail{{color:#b42318}}
footer{{max-width:980px;margin:0 auto;padding:8px 16px 30px;color:#666;font-size:13px}}
</style>
</head>
<body>
<header>
  <h1>每日新聞導航</h1>
  <p>日期：{e(page_date)}　｜　整理時間：{e(gen)}（Asia/Taipei）　｜　RSS 抓取時間：{e(fet)}（Asia/Taipei）{("　｜　純文字來源抓取時間：" + e(text_fetched) + "（Asia/Taipei）") if text_fetched else ""}</p>
  <p>標題、一句背景同連結取自各媒體 RSS，以及東方日報／東網、香港01 嘅公開新聞 sitemap 同列表頁（純文字抓取）；同一單新聞已合併，並列唔同媒體原文連結。</p>
  <p class="topbtns"><a class="btn-leaks" href="leaks.html">🔒 香港個人資料外洩專題庫 →</a> <a class="btn-archive" href="archive.html">🗂️ 往日新聞存檔 →</a></p>
  <nav><a href="#hk">香港焦點</a><a href="#intl">國際大事</a><a href="leaks.html">個人資料外洩專題庫</a><a href="#src">來源狀態</a></nav>
</header>
<main>
{section("香港焦點", hk, "hk")}
{section("國際大事", intl, "intl")}
<section id="src">
  <h2>來源狀態（RSS ＋ 純文字）</h2>
  <table><tr><th>來源</th><th>狀態</th><th>HTTP</th><th>條目</th><th>說明</th></tr>
  {"".join(rows)}
  </table>
</section>
</main>
<footer>由 Python 腳本抓取 RSS 及公開網頁／新聞 sitemap 純文字並生成。背景句子摘自來源摘要，未經改寫內容；英文來源保留原文。</footer>
</body>
</html>
'''

def build_page(page_date=None):
    cand = json.load(open(os.path.join(BASE, "daily_candidates.json"), encoding="utf-8"))
    page_date = page_date or cand["page_date"]
    cands = cand["clusters"]
    global cands_items
    cands_items = list(json.load(open(os.path.join(BASE, "rss_items.json"), encoding="utf-8"))["items"])
    _tp = os.path.join(BASE, "text_items.json")
    if os.path.exists(_tp):
        cands_items += json.load(open(_tp, encoding="utf-8"))["items"]
    sel_path = os.path.join(BASE, "daily_selection.json")
    hk = intl = None
    mode = "自動"
    if os.path.exists(sel_path) and "--auto" not in sys.argv:
        sel = json.load(open(sel_path, encoding="utf-8"))
        if sel.get("date") == page_date:
            hk = apply_selection(cands, sel, "hk")
            intl = apply_selection(cands, sel, "intl")
            mode = "人手精選（daily_selection.json）"
    if hk is None:
        hk = auto_select(cands, "hk")
        intl = auto_select(cands, "intl")
    fetched = json.load(open(os.path.join(BASE, "rss_items.json"), encoding="utf-8")).get("fetched_at")
    global text_fetched
    tsp = os.path.join(BASE, "text_items.json")
    text_fetched = json.load(open(tsp, encoding="utf-8")).get("fetched_at", "") if os.path.exists(tsp) else ""
    if text_fetched:
        text_fetched = datetime.fromisoformat(text_fetched).strftime("%Y-%m-%d %H:%M")
    out = render_html(page_date, cand["generated_at"], hk, intl, cand["rss_sources"], fetched)
    from page_ui import apply_ui  # 返回頂部箭嘴＋淺色／深色切換
    out = apply_ui(out)
    # 主頁：index.html（GitHub Pages 一開網址就睇到）
    path = os.path.join(BASE, "index.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(out)
    # 舊檔名保留同步，方便本地舊連結
    with open(os.path.join(BASE, "daily_news.html"), "w", encoding="utf-8") as f:
        f.write(out)
    with open(os.path.join(BASE, f"daily_news_{page_date}.html"), "w", encoding="utf-8") as f:
        f.write(out)
    print(f"選稿方式：{mode}")
    for name, arr in (("香港焦點", hk), ("國際大事", intl)):
        print(f"{name}：{len(arr)} 條")
        for i, c in enumerate(arr, 1):
            print(f"  {i}. {c['title']}  [{', '.join(l['media'] for l in c['links'])}]")
    return hk, intl


if __name__ == "__main__":
    main()
