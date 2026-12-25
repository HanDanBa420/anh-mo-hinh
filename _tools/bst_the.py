# -*- coding: utf-8 -*-
"""Lam the bai cho cac trang trong 'bo suu tap' -> <trang>/_the.png (ke trung bay dung). python bst_the.py [ten thu muc ...] [--lam_lai]; mac dinh chi lam trang chua co the hoac da doi bia / thong tin."""
import os, sys, zlib
import bst, sang_tao as ST
KN = ["Tỏa sáng: Đứng yên trên kệ cũng khiến người đi ngang phải ngoái nhìn.", "Hút bụi: Mỗi tuần không lau, thủ tăng 10. Lau xong thì trở về như cũ.", "Khớp vững: Giữ nguyên một dáng suốt ba tháng mà không ngã lần nào.", "Giờ vàng: Khi đèn bàn bật lên, độ ngầu tăng gấp đôi cho tới lúc tắt.", "Bản giới hạn: Không ai nỡ đánh, vì sợ trầy.", "Đồng đội trên kệ: Có mặt từ ba mô hình trở lên thì cả hàng cùng tăng công.", "Mới bóc hộp: Lượt đầu tiên luôn đánh trước.", "Chủ nhân cưng: Được đứng hàng đầu, không ai được che."]
def main():
    lai = "--lam_lai" in sys.argv; ids = [x for x in sys.argv[1:] if not x.startswith("--")] or [x["id"] for x in bst.ds()]; L = []
    for i in ids:
        try: p = bst.tm(i); t = bst.trang(p, False)
        except ValueError: continue
        f = os.path.join(p, "_the.png"); cu = os.path.getmtime(f) if os.path.isfile(f) else 0
        if not t["bia"]: print("Bo qua %s: chua co anh" % i); continue
        if lai or cu < max(os.path.getmtime(os.path.join(p, "_thong_tin.json")), 1): L.append((p, t, f))
    print("Can lam %d the" % len(L), flush=True); hong = 0
    for k, (p, t, f) in enumerate(L):
        print("TIEN_DO %d/%d" % (k, len(L)), flush=True)
        try:
            s = str(t["sao"] or ""); T = ST.the_tran(os.path.join(bst.ROOT, t["bia"]), t["ten"].upper(), t["loai"], "", t["ky_nang"] or KN[zlib.crc32(t["ten"].encode()) % len(KN)], int(s) if s in list("12345") else 3); T.resize((900, 1260), 1).save(f + ".tam", "PNG"); os.replace(f + ".tam", f); print("Xong:", f, flush=True)
        except (SystemExit, Exception) as e: hong += 1; print("Khong lam duoc %s: %s" % (t["ten"], e), flush=True)
    print("TIEN_DO 1/1"); 
    if L and hong == len(L): sys.exit("LOI: khong lam duoc the nao")
if __name__ == "__main__": main()
