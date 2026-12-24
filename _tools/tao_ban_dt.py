# -*- coding: utf-8 -*-
"""Tao ban dien thoai rieng: goc_chup_3d.html (noi dung, the den, loi khuyen) + goc_chup_dt_ve.js (bo ve nhe, khong WebGL)
-> _tools/goc_chup_dt.html. Sua goc_chup_3d.html hoac goc_chup_dt_ve.js xong thi chay lai file nay."""
import os, re
D = os.path.dirname(os.path.abspath(__file__))
doc = lambda f: open(os.path.join(D, f), encoding="utf-8").read()
s = doc("goc_chup_3d.html")

def r(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:90])
    s = s.replace(a, b)

CSS = """
/* ===== ban dien thoai ===== */
main{max-width:640px;padding:8px 12px calc(84px + env(safe-area-inset-bottom))}
.trai,.phai{display:contents}.khung{display:flex;flex-direction:column}.khung .pt,.khung #cd{order:2}.khung .o{order:3}
.dau{margin-bottom:6px}.hai{display:block!important;position:sticky;top:0;z-index:5;background:var(--bg);padding:4px 0 8px;margin:0}
.hai .kh{margin:0 auto}.hai[data-x=ch] .kh:first-child,.hai[data-x=xa] #kch:not(.toan){display:none}#kch{width:max-content;max-width:100%}.vo{margin:0 auto}.kh.toan{width:auto;max-width:none}.kh canvas{display:block;width:100%}
#xem{display:flex;gap:3px;background:var(--pn);border-radius:11px;padding:3px;margin-top:8px}#xem button{flex:1;border:0;background:none;color:var(--mu);border-radius:8px;padding:9px;font:inherit}#xem button.on{background:#3a3a42;color:#fff}
.khung .tab{position:fixed;left:0;right:0;bottom:0;top:auto;z-index:20;margin:0;border-radius:0;padding:5px 4px calc(5px + env(safe-area-inset-bottom));gap:0;overflow:visible;box-shadow:0 -1px 0 #ffffff14;background:#17171a}
.khung .tab button{flex:1 1 0;min-width:0;padding:12px 1px;font-size:12.5px;text-align:center}
.pt{display:flex;overflow-x:auto;scrollbar-width:none;margin:10px 0 14px;scroll-snap-type:x proximity}.pt>div{flex:0 0 78%;scroll-snap-align:start}
.phai .ps,.ps{grid-template-columns:1fr 1fr}.anh{grid-template-columns:repeat(3,1fr)}.hoi{grid-template-columns:1fr}.hoi .den{flex-wrap:wrap!important;overflow:visible!important}
input,select{font-size:16px}#dong{margin-top:2px}
"""
r("</style></head>", CSS + "</style></head>")
r("gl=gc.getContext('webgl2',{antialias:false,preserveDrawingBuffer:true});", "gl=null;")
r("if(gl&&okF)doi();", "doi();")
r("['may','Mô hình & máy']", "['may','Máy']")
m = re.search(r'<div class="hai">.*?</div></div></div></div>', s, re.S); assert m
s = s.replace(m.group(0), m.group(0)[:-6] + '<div id="xem"><button data-k="ch" class="on">Ảnh chụp ra</button><button data-k="xa">Cách đặt đèn</button></div></div>').replace('<div class="hai">', '<div class="hai" data-x="ch">')
i = s.index("nutSo(); vePs();\ntry{"); j = s.index("</script>", i)
s = s[:i] + doc("goc_chup_dt_ve.js") + """
[...$('xem').children].forEach(b=>b.onclick=()=>doiXem(b.dataset.k));
nutSo(); vePs(); coLai(); veGoi(1); coLai(); { let w=innerWidth; addEventListener('resize',()=>{ if(innerWidth!=w||$('kch').classList.contains('toan')){ w=innerWidth; coLai(); lam(); } }); } nutBuoc(); khung();
""" + s[j:]
open(os.path.join(D, "goc_chup_dt.html"), "w", encoding="utf-8").write(s)
print("goc_chup_dt.html", len(s) // 1024, "KB")
