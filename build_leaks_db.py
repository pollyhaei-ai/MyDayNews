#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_leaks_db.py — 由已核實清單 /workspace/hk-data-breaches/incidents.json 建立
/workspace/news-nav/leaks_db.json，並生成 leaks.html（舊檔名 leaks_tracker.html 同步保留；資料嵌入頁面，直接用 file:// 打開都睇到）。
只讀 incidents.json，唔會改動 hk-data-breaches 任何檔案。
用法：python3 build_leaks_db.py              # 由 incidents.json 重建（首次建立用；會覆蓋 leaks_db.json）
      python3 build_leaks_db.py --page-only  # 只用現有 leaks_db.json 重新生成網頁（追加新事件之後用）
"""
import json, os, re, sys
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = "/workspace/hk-data-breaches/incidents.json"
DB = os.path.join(BASE, "leaks_db.json")
PAGE = os.path.join(BASE, "leaks.html")
PAGE_LEGACY = os.path.join(BASE, "leaks_tracker.html")  # 舊檔名同步副本
TZ = timezone(timedelta(hours=8))

TYPE_PATTERNS = [
    ("姓名", r"姓名|名字|全名|用戶名稱|姓氏"),
    ("身份證號碼", r"身份證|身分證|身份證明文件|身分證明文件"),
    ("身份證副本影像", r"身份證副本|副本影像"),
    ("護照／旅行證件號碼", r"護照|旅行證件|旅遊證件"),
    ("出生日期／年份", r"出生日期|出生年份|出生年月"),
    ("性別", r"性別"),
    ("年齡", r"年齡"),
    ("地址", r"地址|住址|居住地區"),
    ("電話", r"電話|手機號碼"),
    ("傳真", r"傳真"),
    ("電郵", r"電郵|電子郵件"),
    ("相片", r"相片"),
    ("簽署", r"簽署"),
    ("銀行戶口／帳戶資料", r"銀行戶口|銀行帳戶|銀行賬戶|自動增值銀行編號|銀行／支付工具"),
    ("信用卡資料", r"信用卡"),
    ("財務／付款資料", r"財務資料|付款資料|付款方式|付款金額|資助及付款"),
    ("健康／醫療資料", r"健康資料|健康資訊|健康申報|醫療紀錄|醫療資料|診斷|臨床"),
    ("保單／保險資料", r"保單|索償|理賠|保險經紀"),
    ("訂單／購物資料", r"訂單|購買產品|購買貨品|訂購貨品|購票紀錄|購物日期|購物金額"),
    ("會員資料", r"會員編號|會員積分|積分"),
    ("航班／行程資料", r"航班|航線|出行資料|行程資料|訂位參考"),
    ("飛行常客編號", r"飛行常客"),
    ("學歷／學籍資料", r"學歷|學生編號|學系|任職經歷"),
    ("登入密碼", r"密碼"),
    ("投訴內容", r"投訴內容"),
    ("車輛資料", r"車輛"),
    ("病人編號", r"病人編號"),
    ("職位／工作資料", r"職級|職位|駐守崗位|工作聯絡"),
    ("信貸／借貸資料", r"信貸報告|借貸資料|信貸資料"),
]
NEG_BEFORE = re.compile(r"(不涉|不含|不涉及|不包括|未取得|沒有|並無|無)\s*[^，。；、]{0,6}$")

def mentioned(text, pat):
    for m in re.finditer(pat, text):
        before = text[max(0, m.start() - 10):m.start()]
        after = text[m.end():m.end() + 8]
        if NEG_BEFORE.search(before):
            continue
        if re.match(r"[^，。；]{0,4}(未受影響|未登記)", after):
            continue
        if m.group(0) == "地址" and text[max(0, m.start() - 2):m.start()] == "電郵":
            continue
        return True
    return False

def extract_types(inc):
    text = " ".join([inc.get("affected", "") or "", inc.get("summary", "") or "", inc.get("affected_note", "") or ""])
    return [name for name, pat in TYPE_PATTERNS if mentioned(text, pat)]

SUSPECT_IDS = {
    "2026-11-luk-fook-suspected": "涉疑個案：暗網聲稱兜售客戶記錄，外洩未經確認",
    "2026-12-fortress": "懷疑個案：截至 12 月 11 日私隱專員公署未接獲豐澤的資料外洩通報",
    "2026-12-wilson": "涉及懷疑騙徒來電；衛訊已向私隱專員公署通報資料外洩事故",
    "2026-12-koonhing-food": "網絡保安公司指稱，未見公司或私隱專員公署證實",
}

# 自動抽取後逐宗對照原文修正（只刪走原文講明「不涉／未受影響」或唔屬於外洩資料嘅項目，或補返原文有列明嘅項目）
TYPE_OVERRIDES = {
    "2026-12-fortress": ["姓名", "訂單／購物資料"],                       # 「發電郵」唔係外洩資料
    "2026-12-prince-philip-dental-hospital": ["姓名", "身份證號碼", "出生日期／年份", "電話", "電郵"],  # 院方稱不涉及付款資料
    "2026-12-pricerite": ["姓名", "地址", "電話", "電郵", "會員資料"],    # 實惠表示不涉及信用卡；購物資料屬另一宗通報
    "2026-12-axa-hk-macau": ["姓名", "地址", "電話", "電郵", "健康／醫療資料"],
    "2026-12-wai-yuen-tong": ["姓名", "出生日期／年份", "年齡", "地址", "電話", "電郵"],  # 公司稱不涉信用卡或付款資料
    "2026-12-seahorse": [],                                             # 「訂單」只係數量說法，冇講資料類型
    "2026-12-usmart": ["姓名", "電話", "電郵"],                          # 「公司電郵」；不涉交易密碼
    "2026-12-shue-yan": ["姓名", "身份證號碼", "地址", "電話", "學歷／學籍資料"],  # 密碼被更改，非外洩密碼
    "2026-12-hkah-stubbs": ["姓名", "身份證號碼", "護照／旅行證件號碼", "出生日期／年份", "性別", "財務／付款資料", "病人編號"],
    "2026-11-convoy": [],                                               # 報道未列明人數及資料類別
    "2026-11-octopus-cyber": ["姓名", "身份證號碼", "身份證副本影像", "電話", "相片", "銀行戶口／帳戶資料"],
    "2026-11-quality-healthcare": ["姓名", "身份證號碼", "出生日期／年份", "性別", "電話", "健康／醫療資料"],
    "2026-11-247-fitness": ["身份證號碼", "相片", "健康／醫療資料"],       # 公司指登入密碼未受影響
    "2026-11-gleneagles": ["姓名", "身份證號碼"],                          # 院方指醫療紀錄、信用卡未受影響
    "2023-10-hongkong-post": ["電郵"],                                   # 處方指未取得密碼
    "2026-11-zurich-hk": ["姓名", "身份證號碼", "護照／旅行證件號碼", "出生日期／年份", "地址", "電話", "電郵", "財務／付款資料", "保單／保險資料", "車輛資料"],
    "2026-11-aeon-credit": [],                                          # 報道未列明資料類別
    "2026-12-wilson": [],                                               # 報道未列明受影響資料類別
    "2026-10-cathay-amadeus": ["姓名", "護照／旅行證件號碼", "電話", "電郵", "航班／行程資料", "飛行常客編號"],
}
TYPE_RENAME = {"2026-11-quality-healthcare": {"健康／醫療資料": "醫療紀錄號碼"}}

def org_short(name):
    s = re.split(r"（|／|\(|—| - ", name)[0].strip()
    return s or name

def build_db():
    src = json.load(open(SRC, encoding="utf-8"))
    records = []
    for inc in src["incidents"]:
        types = TYPE_OVERRIDES[inc["id"]] if inc["id"] in TYPE_OVERRIDES else extract_types(inc)
        types = [TYPE_RENAME.get(inc["id"], {}).get(t, t) for t in types]
        records.append({
            "id": inc["id"],
            "date": inc["news_date"],
            "organization": inc["organization"],
            "organization_short": org_short(inc["organization"]),
            "category": inc.get("sector", ""),
            "data_types": types,
            "data_types_text": "、".join(types) if types else "報道未列明",
            "summary": inc.get("summary", ""),
            "links": [{"title": s.get("title", ""), "url": s.get("url", ""), "date": s.get("date", "")} for s in inc.get("sources", [])],
            "news_date": inc.get("news_date", ""),
            "news_date_note": inc.get("news_date_note", ""),
            "incident_date": inc.get("incident_date", ""),
            "affected": inc.get("affected", ""),
            "affected_note": inc.get("affected_note", ""),
            "suspected": inc["id"] in SUSPECT_IDS,
            "suspected_note": SUSPECT_IDS.get(inc["id"], ""),
            "related_ids": inc.get("related_ids", []),
            "updates": [],
        })
    records.sort(key=lambda r: (r["date"], r["id"]), reverse=True)
    now = datetime.now(TZ)
    db = {
        "title": "香港個人資料外洩專題庫",
        "source_list": "由已核實清單 incidents.json（整理日期 %s）建立" % src.get("compiled_date", ""),
        "compiled_date": src.get("compiled_date", ""),
        "generated_at": now.isoformat(timespec="seconds"),
        "timezone": "Asia/Taipei",
        "count": len(records),
        "sort": "按公開報道日期（date）倒序，最新排最上",
        "field_notes": {
            "date": "最早公開報道日期（YYYY-MM-DD）",
            "organization": "機構名稱",
            "data_types": "外洩資料類型，由原清單 affected／summary／affected_note 抽出；抽不到就係空陣列，data_types_text 寫「報道未列明」",
            "summary": "事件摘要",
            "links": "相關新聞／公署連結",
            "suspected": "涉疑／未經確認標記",
            "updates": "其後追加的新進展（每日流程核實後先加入）",
        },
        "caveats": src.get("caveats", []),
        "records": records,
    }
    with open(DB, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=1)
    return db

TEMPLATE = r'''<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>香港個人資料外洩專題庫</title>
<style>
body{font-family:-apple-system,"PingFang TC","Noto Sans TC","Microsoft JhengHei",sans-serif;margin:0;background:#f5f6f8;color:#1f2328;line-height:1.55}
header{background:#5b2333;color:#fff;padding:18px 16px}
header h1{margin:0 0 6px;font-size:23px}
header p{margin:2px 0;font-size:14px;opacity:.92}
header a{color:#fff}
.wrap{max-width:1100px;margin:0 auto;padding:14px 16px 40px}
.controls{display:flex;flex-wrap:wrap;gap:10px;align-items:center;background:#fff;border-radius:10px;padding:12px 14px;box-shadow:0 1px 3px rgba(0,0,0,.08);position:sticky;top:0;z-index:5}
.controls input[type=search]{flex:1 1 280px;padding:8px 10px;font-size:15px;border:1px solid #ccc;border-radius:6px}
.controls select,.controls button{padding:7px 10px;font-size:14px;border:1px solid #ccc;border-radius:6px;background:#fff}
.controls button.active{background:#5b2333;color:#fff;border-color:#5b2333}
#stat{font-size:14px;color:#555;margin:10px 2px}
.card{background:#fff;border-radius:10px;padding:12px 16px;margin:10px 0;box-shadow:0 1px 3px rgba(0,0,0,.07)}
.card h3{margin:0 0 4px;font-size:17px}
.meta{font-size:13px;color:#666;margin-bottom:6px}
.tag{display:inline-block;font-size:12px;border-radius:10px;padding:1px 8px;margin:2px 4px 2px 0;background:#eef1f5;color:#333}
.tag.type{background:#f3e9ec;color:#5b2333}
.tag.sus{background:#fff1d6;color:#8a4b00;border:1px solid #f0c36d}
.card p{margin:4px 0}
.links a{display:inline-block;margin:2px 8px 2px 0;font-size:13px}
details{margin-top:4px;font-size:13px;color:#444}
.group{margin-top:18px}
.group>h2{font-size:18px;border-left:5px solid #5b2333;padding-left:10px;margin:14px 0 6px}
.group .gcount{font-size:13px;color:#666;margin-left:8px}
.empty{padding:20px;text-align:center;color:#777}
mark{background:#ffe58f;padding:0 1px}
footer{font-size:12px;color:#777;margin-top:20px}
noscript .card{display:block}
</style>
</head>
<body>
<header>
  <h1>香港個人資料外洩專題庫</h1>
  <p id="headinfo">__HEADINFO__</p>
  <p><a href="index.html">← 每日新聞導航</a></p>
</header>
<div class="wrap">
  <div class="controls">
    <input type="search" id="q" placeholder="搜尋機構、摘要、資料類型、人數…" autocomplete="off">
    <select id="cat"><option value="">全部機構類別</option></select>
    <select id="org"><option value="">全部機構</option></select>
    <select id="year"><option value="">全部年份</option></select>
    <label style="font-size:14px"><input type="checkbox" id="susonly"> 只睇涉疑／未確認</label>
    <button id="vTime" class="active" type="button">按時間（最新在上）</button>
    <button id="vOrg" type="button">按機構分類</button>
    <button id="vCat" type="button">按機構類別</button>
  </div>
  <div id="stat"></div>
  <div id="src" style="font-size:12px;color:#888;margin:0 2px 8px"></div>
  <div id="list">__STATIC__</div>
  <footer id="foot"></footer>
</div>

<!-- 後備資料：生成時由 leaks_db.json 嵌入，直接用 file:// 打開都睇到 -->
<script id="embedded-leaks" type="application/json">__EMBEDDED__</script>
<script>
(function(){
  var state = {db:null, view:"time", q:"", cat:"", org:"", year:"", sus:false};
  function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c];});}
  function hl(s){
    s = esc(s);
    var q = state.q.trim();
    if(!q) return s;
    q.split(/\s+/).forEach(function(t){
      if(!t) return;
      var re = new RegExp(t.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"), "gi");
      s = s.replace(re, function(m){return "<mark>"+m+"</mark>";});
    });
    return s;
  }
  function records(){ return (state.db && state.db.records) || []; }
  function haystack(r){
    return [r.organization, r.organization_short, r.category, r.summary, r.data_types_text, (r.data_types||[]).join(" "),
            r.affected, r.affected_note, r.incident_date, r.date, r.suspected_note,
            (r.updates||[]).map(function(u){return (u.date||"")+" "+(u.note||"");}).join(" "),
            (r.links||[]).map(function(l){return l.title;}).join(" ")].join(" ").toLowerCase();
  }
  function byDateDesc(a,b){ return a.date < b.date ? 1 : a.date > b.date ? -1 : 0; }
  function filtered(){
    var terms = state.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    return records().filter(function(r){
      if(state.cat && r.category !== state.cat) return false;
      if(state.org && r.organization_short !== state.org) return false;
      if(state.year && String(r.date).slice(0,4) !== state.year) return false;
      if(state.sus && !r.suspected) return false;
      if(terms.length){
        var h = haystack(r);
        for(var i=0;i<terms.length;i++){ if(h.indexOf(terms[i])<0) return false; }
      }
      return true;
    }).sort(byDateDesc);
  }
  function card(r){
    var types = (r.data_types && r.data_types.length) ? r.data_types.map(function(t){return '<span class="tag type">'+hl(t)+'</span>';}).join("") : '<span class="tag type">報道未列明</span>';
    var links = (r.links||[]).map(function(l){return '<a href="'+esc(l.url)+'" target="_blank" rel="noopener">'+esc(l.title||l.url)+(l.date?'（'+esc(l.date)+'）':'')+'</a>';}).join("");
    var ups = (r.updates||[]).map(function(u){return '<li>'+esc(u.date||"")+'：'+hl(u.note||"")+(u.url?' <a href="'+esc(u.url)+'" target="_blank" rel="noopener">連結</a>':'')+'</li>';}).join("");
    return '<article class="card" id="'+esc(r.id)+'">'
      + '<h3>'+hl(r.organization)+(r.suspected?' <span class="tag sus">涉疑／未確認</span>':'')+'</h3>'
      + '<div class="meta">公開報道日期：'+esc(r.date)+'　｜　類別：'+esc(r.category||"—")+(r.incident_date?'　｜　事發／發現：'+esc(r.incident_date):'')+'</div>'
      + '<p><b>外洩資料類型：</b>'+types+'</p>'
      + '<p><b>摘要：</b>'+hl(r.summary)+'</p>'
      + (r.affected?'<p><b>受影響人數／資料：</b>'+hl(r.affected)+'</p>':'')
      + (r.suspected && r.suspected_note?'<p><b>備註：</b>'+esc(r.suspected_note)+'</p>':'')
      + (ups?'<div><b>新進展：</b><ul>'+ups+'</ul></div>':'')
      + '<p class="links"><b>相關連結：</b>'+(links||"—")+'</p>'
      + ((r.affected_note||r.news_date_note)?'<details><summary>補充說明</summary>'+(r.news_date_note?'<p>報道日期說明：'+esc(r.news_date_note)+'</p>':'')+(r.affected_note?'<p>'+esc(r.affected_note)+'</p>':'')+'</details>':'')
      + '</article>';
  }
  function render(){
    var rows = filtered();
    document.getElementById("stat").textContent = "顯示 " + rows.length + " 宗（資料庫共 " + records().length + " 宗）";
    var out = "";
    if(!rows.length){ out = '<div class="empty">冇符合嘅紀錄</div>'; }
    else if(state.view === "time"){ out = rows.map(card).join(""); }
    else {
      var key = state.view === "org" ? "organization_short" : "category";
      var groups = {};
      rows.forEach(function(r){ var k = r[key] || "未分類"; (groups[k] = groups[k] || []).push(r); });
      var keys = Object.keys(groups).sort(function(a,b){
        var d = byDateDesc(groups[a][0], groups[b][0]);
        return d !== 0 ? d : a.localeCompare(b,"zh-Hant");
      });
      out = keys.map(function(k){
        return '<div class="group"><h2>'+hl(k)+'<span class="gcount">'+groups[k].length+' 宗</span></h2>'+groups[k].map(card).join("")+'</div>';
      }).join("");
    }
    document.getElementById("list").innerHTML = out;
  }
  function fillFilters(){
    var cats = {}, orgs = {}, years = {};
    records().forEach(function(r){ if(r.category) cats[r.category]=1; if(r.organization_short) orgs[r.organization_short]=1; years[String(r.date).slice(0,4)]=1; });
    function fill(id, obj, desc){
      var sel = document.getElementById(id);
      Object.keys(obj).sort(desc ? function(a,b){return b.localeCompare(a);} : function(a,b){return a.localeCompare(b,"zh-Hant");}).forEach(function(k){
        var o = document.createElement("option"); o.value = k; o.textContent = k; sel.appendChild(o);
      });
    }
    fill("cat", cats); fill("org", orgs); fill("year", years, true);
    var db = state.db || {};
    document.getElementById("headinfo").textContent = "共 " + records().length + " 宗　｜　整理日期：" + (db.compiled_date||"") + "　｜　生成時間：" + String(db.generated_at||"").replace("T"," ").slice(0,16) + "（Asia/Taipei）";
    document.getElementById("foot").innerHTML = (db.caveats||[]).map(esc).join("<br>");
  }
  function bind(){
    document.getElementById("q").addEventListener("input", function(e){ state.q = e.target.value; render(); });
    ["cat","org","year"].forEach(function(id){ document.getElementById(id).addEventListener("change", function(e){ state[id] = e.target.value; render(); }); });
    document.getElementById("susonly").addEventListener("change", function(e){ state.sus = e.target.checked; render(); });
    [["vTime","time"],["vOrg","org"],["vCat","cat"]].forEach(function(p){
      document.getElementById(p[0]).addEventListener("click", function(){
        state.view = p[1];
        ["vTime","vOrg","vCat"].forEach(function(id){ document.getElementById(id).classList.toggle("active", id===p[0]); });
        render();
      });
    });
  }
  function start(db, note){
    state.db = db;
    document.getElementById("src").textContent = note;
    fillFilters(); bind(); render();
  }
  var embedded = null;
  try { embedded = JSON.parse(document.getElementById("embedded-leaks").textContent); } catch(e) { embedded = {records:[]}; }
  // 經 http(s) 開啟時，優先讀取同目錄 leaks_db.json；直接用 file:// 打開就用嵌入資料
  if(location.protocol !== "file:" && window.fetch){
    fetch("leaks_db.json", {cache:"no-store"}).then(function(r){ if(!r.ok) throw new Error(r.status); return r.json(); })
      .then(function(db){ start(db, "資料來源：leaks_db.json"); })
      .catch(function(){ start(embedded, "資料來源：頁面內嵌資料（未能讀取 leaks_db.json）"); });
  } else {
    start(embedded, "資料來源：頁面內嵌資料（直接開啟檔案）");
  }
})();
</script>
</body>
</html>
'''

def static_cards(db):
    """冇 JavaScript 時都見到嘅靜態列表（按時間倒序）。"""
    import html as H
    out = []
    for r in sorted(db["records"], key=lambda r: r["date"], reverse=True):
        links = "".join(f'<a href="{H.escape(l["url"])}" target="_blank" rel="noopener">{H.escape(l["title"] or l["url"])}</a>' for l in r["links"])
        out.append(f'<article class="card"><h3>{H.escape(r["organization"])}</h3><div class="meta">公開報道日期：{H.escape(r["date"])}</div>'
                   f'<p><b>外洩資料類型：</b>{H.escape(r["data_types_text"])}</p><p><b>摘要：</b>{H.escape(r["summary"])}</p>'
                   f'<p class="links"><b>相關連結：</b>{links}</p></article>')
    return "\n".join(out)

def build_page():
    import html as H
    db = json.load(open(DB, encoding="utf-8"))
    embedded = json.dumps(db, ensure_ascii=False).replace("</", "<\\/")
    head = f'共 {len(db["records"])} 宗　｜　整理日期：{db.get("compiled_date","")}　｜　生成時間：{db.get("generated_at","").replace("T"," ")[:16]}（Asia/Taipei）'
    page = TEMPLATE.replace("__EMBEDDED__", embedded).replace("__STATIC__", static_cards(db)).replace("__HEADINFO__", H.escape(head))
    from page_ui import apply_ui  # 返回頂部箭嘴＋淺色／深色切換
    page = apply_ui(page)
    with open(PAGE, "w", encoding="utf-8") as f:
        f.write(page)
    with open(PAGE_LEGACY, "w", encoding="utf-8") as f:
        f.write(page)
    print("leaks.html 已生成，紀錄數：", len(db["records"]))

if __name__ == "__main__":
    if "--page-only" not in sys.argv:
        db = build_db()
        print("leaks_db.json 已建立，宗數：", db["count"])
    build_page()
