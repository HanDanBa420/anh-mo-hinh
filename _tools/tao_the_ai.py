# -*- coding: utf-8 -*-
"""Sinh the_ai.html (ban claude.ai cua game dau the) tu dau_the.html (luat, ban dau) + the_ai.js (Claude nhin anh, luu the). DUNG sua tay the_ai.html."""
import os, re
D = os.path.dirname(os.path.abspath(__file__)); doc = lambda f: open(os.path.join(D, f), encoding="utf-8").read(); s, j = doc("dau_the.html"), doc("the_ai.js")
css = s[s.index("<style>") + 7:s.index("</style>")]; luat = re.search(r'<script id="luat">([\s\S]*?)</script>', s).group(1); ma = s[s.rindex("<script>") + 8:s.rindex("</script>")]
def lay(a, b): i = ma.index(a); return ma[i:ma.index(b, i)]
dau = lay("const $=x=>", "/* do anh:"); dau = re.sub(r",nho=\(p,w=640\)=>.*?;\n", ";\n", dau)
the, tran, het = lay("const veThe=", "/* chi so chot"), lay("const luuVan=", "async function vaoTang"), lay("let LOI=''", "\n/* mo thang tep")
g = j.replace("/*NOI*/", dau + the + tran + het); g = g.replace("$('luat_').onclick=()=>alert(", "$('luat_').onclick=()=>bao("); a, b = g.split("/* doi thu khong co anh", 1); g = a + "/* doi thu khong co anh" + b.replace("localStorage", "LS")
assert "alert(" not in g and "prompt(" not in g and "/api/" not in g and "function vaoTang" in g
css += """h2{font-size:20px;margin:26px 0 2px}label{display:block}input[type=text]{font:16px "Segoe UI",sans-serif;width:100%;margin-top:6px;padding:11px;border-radius:10px;border:1px solid var(--ln);background:#101114;color:var(--tx)}button{min-height:44px}button:focus-visible{outline:3px solid #fff;outline-offset:2px}
.moi{background:linear-gradient(120deg,#7d1f1a,#c23a2f 60%,#e0663c);border-radius:18px;padding:30px 26px;overflow:hidden}.moi h1{font-size:clamp(26px,5vw,40px);line-height:1.08;max-width:15em;margin-bottom:10px}.moi p{max-width:34em;margin-bottom:18px;color:#ffe9e4}.moi .p{background:#fff;color:#7d1f1a;border-color:#fff;font-size:17px;padding:13px 22px}
.lat{width:300px;max-width:100%}.lung span{background:rgba(0,0,0,.72);color:#fff;padding:8px 14px;border-radius:20px;position:relative}.lung img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;filter:brightness(.55);border-radius:12px}.cho .lung{animation:tho 1.8s ease-in-out infinite alternate}@keyframes tho{to{opacity:.72}}
.hn{display:flex;gap:9px;flex-wrap:wrap;margin-top:14px}.mo .hn button{flex:0 1 auto}.hop>div{display:block!important;background:var(--pn);border:1px solid var(--ln);border-radius:16px;padding:20px;width:min(420px,100%)}.hop{z-index:20}
@media(max-width:700px){.mo{place-items:start center}.moi{padding:24px 18px}.duoi{padding-bottom:18px}.mo .lat{width:min(230px,60vw)}}@media(prefers-reduced-motion:reduce){*{animation-duration:.01s!important;transition-duration:.01s!important}}"""
h = """<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Triệu hồi thẻ mô hình</title>
<meta name="claude:search" content="Game thẻ bài mô hình: chụp ảnh Gundam, robot hay figure, Claude nhìn ảnh rồi đặt biệt danh, hệ, chiêu, lai lịch và chỉ số thành thẻ sưu tầm. Chọn 3 thẻ leo tháp 8 tầng, đấu theo lượt với máy. Giao diện tối, thẻ dọc tràn ảnh. Card battler, trading card maker, gunpla card game.">
<style>%s</style></head><body><header><b>Triệu hồi thẻ</b><span id="hd"></span><i></i><button id="am"></button><button id="luat_">Luật chơi</button></header><main id="m"></main>
<script>
%s
%s
khoiDong();
</script></body></html>
""" % (css, luat, g)
open(os.path.join(D, "the_ai.html"), "w", encoding="utf-8", newline="\n").write(h); print("the_ai.html %d KB" % (len(h.encode()) // 1024))
