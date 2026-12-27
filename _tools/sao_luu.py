# -*- coding: utf-8 -*-
"""Sao luu du an ra o dia khac (chi CHEP, khong bao gio xoa gi o ca hai ben).

  python sao_luu.py <thu muc dich> [--nhom goc,nhac,mau,ket_qua,cong_cu] [--thu]

- Chi chep file moi / da doi (theo dung luong + gio sua) nen lan sau rat nhanh.
- File o ban sao luu bi thay bang ban moi thi ban cu duoc doi cho sang "_ban cu/<ngay gio>/", khong mat.
"""
import os, sys, shutil, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NHOM = {   # ma: (ten, thu muc / file, mo ta, mac dinh)
    "goc": ("Ảnh, clip của bạn + dự án", ["anh lam edit", "clip lam edit", "bo suu tap", "so tay", "_work", "preset", "ghi chu", "anh goc RAW", "clip game", "CLAUDE.md"],
            "Ảnh gốc, album bộ sưu tập, dự án đã lưu, chấm mặt, nhật ký đăng, LUT. Bỏ qua file tạm.", True),
    "nhac": ("Nhạc", ["nhac"], "Toàn bộ bài trong thư mục nhạc.", True),
    "ket_qua": ("Kết quả", ["ket qua"], "Video, ảnh đã xuất.", True),
    "mau": ("Ảnh, video mẫu + hướng dẫn", ["mau", "mau video", "huong dan"], "Đồ tải về để học.", True),
    "cong_cu": ("Công cụ + mẫu AI", ["_tools", "mo_phan_mem.bat", "dung_video.bat", "rua_raw.bat"],
                "Nặng (~5 GB). Có thì khôi phục là chạy được ngay, khỏi tải lại mẫu AI.", False),
}
WORK_GIU = ("du_an", "du_an_video", "thiet_ke")            # trong _work: 3 thu muc nay + file .json/.csv/.txt o ngoai cung, con lai la file tam


def ds_file(ma):
    for muc in NHOM[ma][1]:
        p = os.path.join(ROOT, muc)
        if os.path.isfile(p):
            yield p
        for d, sub, fs in os.walk(p):
            sub[:] = [x for x in sub if x != "__pycache__"]
            if muc == "_work" and os.path.normcase(d) == os.path.normcase(p):
                sub[:] = [x for x in sub if x in WORK_GIU]
                fs = [f for f in fs if f.lower().endswith((".json", ".csv", ".txt"))]
            for f in fs:
                yield os.path.join(d, f)


def khac(a, b):
    try:
        y = os.stat(b)
    except OSError:
        return True
    x = os.stat(a)
    return x.st_size != y.st_size or abs(x.st_mtime - y.st_mtime) > 2.5      # FAT/exFAT lam tron 2 giay


def sao_luu(dich, nhom, thu=False, log=print):
    dich = os.path.abspath(dich)
    r, k = os.path.normcase(ROOT), os.path.normcase(dich)
    if k == r or k.startswith(r + os.sep):
        raise SystemExit("Nơi sao lưu phải nằm ngoài thư mục dự án.")
    can, tong = [], 0
    for ma in nhom:
        for f in ds_file(ma):
            tong += 1
            q = os.path.join(dich, os.path.relpath(f, ROOT))
            if khac(f, q):
                can.append((f, q))
    byte = sum(os.path.getsize(f) for f, _ in can)
    log(f"{tong} tệp, cần chép {len(can)} tệp mới / đã đổi ({byte / 1e9:.2f} GB)", flush=True)
    o = dich
    while not os.path.isdir(o):
        cha = os.path.dirname(o)
        if cha == o:
            raise SystemExit("Không thấy ổ đĩa " + dich)
        o = cha
    if shutil.disk_usage(o).free < byte + 500e6:
        raise SystemExit("Ổ đích không đủ chỗ trống.")
    if thu:
        return len(can)
    cu = os.path.join(dich, "_ban cu", time.strftime("%Y-%m-%d_%H%M%S"))
    loi, xong, moc = [], 0, 0
    for i, (f, q) in enumerate(can, 1):
        try:
            os.makedirs(os.path.dirname(q), exist_ok=True)
            shutil.copy2(f, q + ".tam")                                   # chep xong moi thay, rut o giua chung khong hong ban cu
            if os.path.exists(q):
                c = os.path.join(cu, os.path.relpath(f, ROOT))
                os.makedirs(os.path.dirname(c), exist_ok=True)
                os.replace(q, c)
            os.replace(q + ".tam", q)
            if os.path.getsize(q) != os.path.getsize(f):
                raise OSError("dung lượng không khớp")
        except OSError as e:
            loi.append(f"{os.path.relpath(f, ROOT)}: {e}")
        xong += 1
        if time.time() - moc > 0.5 or i == len(can):
            moc = time.time(); log(f"TIEN_DO {i}/{len(can)}", flush=True)
    for x in loi[:20]:
        log("  LỖI " + x)
    log(f"Xong: chép {xong - len(loi)} tệp vào {dich}" + (f", {len(loi)} tệp lỗi" if loi else ""), flush=True)
    if loi:
        raise SystemExit(1)
    open(os.path.join(dich, "_sao luu lan cuoi.txt"), "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M") + "\n")
    return len(can)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    n = a[a.index("--nhom") + 1].split(",") if "--nhom" in a else [k for k, v in NHOM.items() if v[3]]
    sao_luu(a[0], [x for x in n if x in NHOM], "--thu" in a)
