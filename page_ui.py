# -*- coding: utf-8 -*-
"""
page_ui.py — 兩個網頁共用嘅介面元件（2026-12-14 新增）：
1. 「返回頂部」箭嘴：捲到下面先出現，撳一下平滑返去頂部。
2. 淺色／深色主題切換：選擇記喺 localStorage（key：mydaynews-theme），index.html 同 leaks.html 共用。
build_daily_news.py 同 build_leaks_db.py 生成網頁後都會呼叫 apply_ui()，所以每日重新生成都唔會冇咗呢兩個功能。
"""

UI_CSS = r'''
/* ===== 共用介面：主題切換＋返回頂部（page_ui.py） ===== */
html{scroll-behavior:smooth}
header{position:relative}
.theme-toggle{position:absolute;top:14px;right:14px;z-index:6;cursor:pointer;border:1px solid rgba(255,255,255,.55);background:rgba(255,255,255,.16);color:#fff;border-radius:999px;padding:6px 14px;font-size:14px;font-family:inherit;line-height:1.3}
.theme-toggle:hover{background:rgba(255,255,255,.3)}
header h1{padding-right:110px}
#backTop{position:fixed;right:18px;bottom:22px;z-index:50;width:48px;height:48px;border-radius:50%;border:none;cursor:pointer;background:#1f3a5f;color:#fff;font-size:24px;line-height:48px;text-align:center;padding:0;box-shadow:0 3px 10px rgba(0,0,0,.3);opacity:0;visibility:hidden;transform:translateY(10px);transition:opacity .2s,transform .2s,visibility .2s}
#backTop.show{opacity:1;visibility:visible;transform:none}
#backTop:hover{filter:brightness(1.15)}
#backTop:focus-visible,.theme-toggle:focus-visible{outline:3px solid #ffb703;outline-offset:2px}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}#backTop{transition:none}}
.topbtns a{margin-bottom:6px}
@media (max-width:520px){#backTop{right:12px;bottom:14px;width:44px;height:44px;line-height:44px}.theme-toggle{top:10px;right:10px;padding:5px 10px;font-size:13px}}
/* ---- 深色主題 ---- */
html[data-theme="dark"]{color-scheme:dark}
html[data-theme="dark"] body{background:#12151a;color:#e4e7eb}
html[data-theme="dark"] header{background:#16283f}
html[data-theme="dark"] section,html[data-theme="dark"] .card,html[data-theme="dark"] .controls{background:#1c2129;box-shadow:0 1px 3px rgba(0,0,0,.5)}
html[data-theme="dark"] h2{border-left-color:#6ea8fe}
html[data-theme="dark"] .badge{background:#243247;color:#bcd4ff}
html[data-theme="dark"] .num{background:#2f5590}
html[data-theme="dark"] .item{border-top-color:#2c333d}
html[data-theme="dark"] h3 a{color:#8cb4ff}
html[data-theme="dark"] .bg{color:#c3c8cf}
html[data-theme="dark"] .links{color:#aab1ba}
html[data-theme="dark"] .links a{border-color:#3a4554;color:#bcd4ff;background:#232b36}
html[data-theme="dark"] .links a:hover{background:#2c3848}
html[data-theme="dark"] .cnt{color:#9aa3ad}
html[data-theme="dark"] .warn{color:#f0b35a}
html[data-theme="dark"] td,html[data-theme="dark"] th{border-bottom-color:#2c333d}
html[data-theme="dark"] .ok{color:#56d364}
html[data-theme="dark"] .fail{color:#ff7b72}
html[data-theme="dark"] footer{color:#aab1ba}
html[data-theme="dark"] a{color:#8cb4ff}
html[data-theme="dark"] nav a,html[data-theme="dark"] header a{color:#fff}
html[data-theme="dark"] .btn-leaks{background:#e0a400;color:#1a1a1a}
html[data-theme="dark"] .btn-leaks:hover{background:#f0b820}
html[data-theme="dark"] .btn-archive{background:#dbe4f0;color:#16283f}
html[data-theme="dark"] .btn-archive:hover{background:#eef3fa}
/* 外洩專題庫 */
html[data-theme="dark"] .controls input[type=search],html[data-theme="dark"] .controls select,html[data-theme="dark"] .controls button{background:#12161c;color:#e4e7eb;border-color:#3a4554}
html[data-theme="dark"] .controls button.active{background:#8d3d52;color:#fff;border-color:#8d3d52}
html[data-theme="dark"] #stat{color:#b8bec6}
html[data-theme="dark"] .meta,html[data-theme="dark"] .group .gcount,html[data-theme="dark"] details{color:#aab1ba}
html[data-theme="dark"] .tag{background:#2a313b;color:#d5dae0}
html[data-theme="dark"] .tag.type{background:#3a2730;color:#f0b8c6}
html[data-theme="dark"] .tag.sus{background:#3d3118;color:#f0c36d;border-color:#7a6230}
html[data-theme="dark"] .group>h2{border-left-color:#d98aa0}
html[data-theme="dark"] .empty{color:#aab1ba}
html[data-theme="dark"] mark{background:#8a6d00;color:#fff}
html[data-theme="dark"] #backTop{background:#3b6cb5}
'''

UI_HEAD_SCRIPT = r'''<script id="theme-boot">
/* 喺畫面繪製前先套用上次揀嘅主題，避免閃白 */
(function(){var t="light";try{var s=localStorage.getItem("mydaynews-theme");if(s==="dark"||s==="light"){t=s;}}catch(e){}document.documentElement.setAttribute("data-theme",t);})();
</script>
'''

UI_HEADER_BUTTON = '<button type="button" id="themeToggle" class="theme-toggle" aria-pressed="false" title="切換深色／淺色">🌙 深色</button>\n'

UI_BODY_END = r'''<button type="button" id="backTop" aria-label="返回頂部" title="返回頂部">↑</button>
<script id="ui-controls">
(function(){
  var KEY="mydaynews-theme";
  var root=document.documentElement;
  var btn=document.getElementById("themeToggle");
  function cur(){return root.getAttribute("data-theme")==="dark"?"dark":"light";}
  function label(){if(!btn)return;var d=cur()==="dark";btn.textContent=d?"☀️ 淺色":"🌙 深色";btn.setAttribute("aria-pressed",d?"true":"false");btn.title=d?"切換為淺色":"切換為深色";}
  function setTheme(t,save){root.setAttribute("data-theme",t);if(save){try{localStorage.setItem(KEY,t);}catch(e){}}label();}
  if(btn){btn.addEventListener("click",function(){setTheme(cur()==="dark"?"light":"dark",true);});}
  window.addEventListener("storage",function(e){if(e.key===KEY&&(e.newValue==="dark"||e.newValue==="light")){setTheme(e.newValue,false);}});
  label();
  var top=document.getElementById("backTop");
  function onScroll(){var y=window.pageYOffset||root.scrollTop||0;top.classList.toggle("show",y>300);}
  top.addEventListener("click",function(){
    var reduce=window.matchMedia&&window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    try{window.scrollTo({top:0,behavior:reduce?"auto":"smooth"});}catch(e){window.scrollTo(0,0);}
    var h=document.querySelector("header h1");if(h){h.setAttribute("tabindex","-1");try{h.focus({preventScroll:true});}catch(e){}}
  });
  window.addEventListener("scroll",onScroll,{passive:true});
  onScroll();
})();
</script>
'''

def apply_ui(page):
    """將共用介面加入 HTML；已加入過就原樣返回（可重複執行）。"""
    if 'id="ui-controls"' in page:
        return page
    if 'id="theme-boot"' not in page:
        page = page.replace("<head>\n", "<head>\n" + UI_HEAD_SCRIPT, 1)
    if "</style>" in page:
        page = page.replace("</style>", UI_CSS + "</style>", 1)
    if 'id="themeToggle"' not in page:
        page = page.replace("<header>\n", "<header>\n" + UI_HEADER_BUTTON, 1)
    page = page.replace("</body>", UI_BODY_END + "</body>", 1)
    return page
