# -*- coding: utf-8 -*-
"""Chep Goc chup sang kho GitHub rieng (cong khai): python _tools/day_kho_goc_chup.py ["loi nhan"] [--day]
Ban goc van o _tools (phan mem dang dung), kho rieng la ban chep o _work/kho_goc_chup. Khong co --day thi chi chep, chua dua len.
APK dang o muc Releases, dong bang: tao_apk.py --cong_khai (khong kem anh dang mau, vi la anh cua nguoi khac)."""
import os, shutil, subprocess, sys
T = os.path.dirname(os.path.abspath(__file__)); GOC = os.path.dirname(T); K = os.path.join(GOC, "_work", "kho_goc_chup")
CHEP = {"goc_chup_3d.html": "goc_chup_may_tinh.html", "goc_chup_dt.html": "goc_chup_dien_thoai.html"}
NGUON = ["goc_chup_3d.html", "goc_chup_dt.html", "goc_chup_dt_ve.js", "goc_chup_dt_them.js", "goc_chup_dt_them.css", "goc_chup_dt_bt.js", "goc_chup_dt_nen.json", "tao_ban_dt.py", "tao_apk.py", "wifi_dt.js", "so_tay.js"]
README = """# Góc chụp mô hình

Dựng thử cách đặt đèn, phông nền và máy ảnh để chụp mô hình (Gundam, figure) trước khi chụp thật. Đổi vị trí đèn là thấy ngay ảnh chụp ra trông thế nào.

![Giao diện](giao_dien.jpg)

## Dùng trên máy tính

1. Bấm nút xanh **Code**, chọn **Download ZIP**, rồi giải nén.
2. Nhấp đúp **`goc_chup_may_tinh.html`**. Mở bằng Chrome, Edge, Firefox hay Brave đều được, không cần cài gì, không cần mạng.

## Dùng trên điện thoại Android

1. Mở trang này trên điện thoại, vào mục [Releases](../../releases/latest), tải file `goc_chup_cong_khai.apk`.
2. Mở file vừa tải. Máy hỏi thì cho phép cài ứng dụng từ nguồn này.

Cần Android 10 trở lên. Không muốn cài thì chép `goc_chup_dien_thoai.html` vào điện thoại rồi mở bằng Chrome.

## Có gì trong đó

- Nhiều thế đèn cho 1 đèn, 2 đèn và nhiều đèn, có khoảng cách và góc đặt cụ thể
- Nhiều phông nền, kèm cách thay khi không có softbox hay phông giấy
- Giải thích từng đèn làm gì, đặt sao cho đúng
- Gợi ý chụp đẹp hơn, có nút sửa giúp
- Bài tập chụp 7 ngày, khung ngắm chụp ngay trong app

Ảnh bạn chụp chỉ nằm trong máy bạn. Mục nối điện thoại với máy tính chỉ dùng được khi có [Xưởng edit mô hình](https://github.com/HanDanBa420/anh-mo-hinh).

## Cho người muốn sửa

Mã nguồn ở thư mục `_tools`. Sửa `goc_chup_3d.html` hoặc các file `goc_chup_dt_*`, rồi chạy `python _tools/tao_ban_dt.py` để tạo lại bản điện thoại. Đóng app bằng `python _tools/tao_apk.py --cong_khai`, cần tự có JDK và Android build-tools đặt ở `_tools/_android`.
"""


def git(*a):
    r = subprocess.run(["git", "-C", K, *a], capture_output=True, text=True, encoding="utf-8")
    if r.returncode: sys.exit("LOI git %s: %s" % (a[0], r.stderr.strip()[-300:]))
    return r.stdout.strip()


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--day"]
    if not os.path.isdir(os.path.join(K, ".git")): sys.exit("Chua co kho o " + K)
    os.makedirs(os.path.join(K, "_tools"), exist_ok=True)
    subprocess.check_call([sys.executable, os.path.join(T, "tao_ban_dt.py")], env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    for f in NGUON: shutil.copy(os.path.join(T, f), os.path.join(K, "_tools", f))
    for f, g in CHEP.items(): shutil.copy(os.path.join(T, f), os.path.join(K, g))
    open(os.path.join(K, "README.md"), "w", encoding="utf-8", newline="\n").write(README)
    open(os.path.join(K, ".gitignore"), "w", newline="\n").write("/_tools/_android/\n/ket qua/\n__pycache__/\n")
    git("add", "-A")
    if not git("status", "--porcelain"): sys.exit("Khong co gi moi.")
    git("commit", "-qm", a[0] if a else "Cập nhật Góc chụp")
    if "--day" in sys.argv: git("push", "-q", "-u", "origin", "main")
    print("XONG", git("log", "-1", "--format=%h %s"))
