# -*- coding: utf-8 -*-
"""Kiem tra cap nhat: so tung tep cong cu tren may voi kho GitHub cong khai, tai ban moi ve va chep de.

Khong can so phien ban: so ma bam cua tep (git blob sha1) nen ban ZIP tai ngay nao cung biet tep nao cu.
Chi dung toi tep co trong kho. Anh, nhac, video, ket qua, du an: khong bao gio dung toi.
Tep cu duoc cat vao _work/ban_cu/<ngay gio> truoc khi chep de.
Chi ket noi mang khi nguoi dung bam nut.
"""
import os, io, re, sys, json, time, shutil, hashlib, zipfile, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KHO = "HanDanBa420/anh-mo-hinh"
API = "https://api.github.com/repos/%s/" % KHO
GHI = os.path.join("_work", "cap_nhat.json")
BO = re.compile(r"^(\.git|CLAUDE\.md$|ghi chu/)")          # khong can cho nguoi dung
CHI_THEM = re.compile(r"^_work/")                          # plan: thieu thi them, co roi thi de yen
BAT_MO = ("mo_phan_mem.bat", "_tools/moi_truong.bat")      # dang chay thi khong tu mo lai duoc
CAN_CAI = ("requirements.txt", "_tools/tai_mau.py")


def _tai(url, lau=30):
    r = urllib.request.Request(url, headers={"User-Agent": "xuong-edit-mo-hinh", "Accept": "application/vnd.github+json", "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(r, timeout=lau) as f:
            return f.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise ValueError("GitHub đang giới hạn số lần hỏi. Chờ khoảng một tiếng rồi bấm lại nhé.")
        raise ValueError("Kho phần mềm báo lỗi %d. Thử lại sau nhé." % e.code)
    except OSError:
        raise ValueError("Không vào được GitHub. Kiểm tra mạng rồi bấm lại nhé.")


def _bam(b):
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def _giong(fp, sha):
    try:
        with open(fp, "rb") as f:
            b = f.read()
    except OSError:
        return False
    return _bam(b) == sha or _bam(b.replace(b"\r\n", b"\n")) == sha      # may doi kieu xuong dong thi van la giong


def _cho(goc, p):
    """duong dan tren may cua 1 tep trong kho; chan duong dan chui ra ngoai"""
    fp = os.path.abspath(os.path.join(goc, *p.split("/")))
    if os.path.commonpath([fp, os.path.abspath(goc)]) != os.path.abspath(goc):
        raise ValueError("Tệp lạ trong bản tải về: " + p)
    return fp


def _doi(goc, sha):
    """{duong dan: ma bam} cac tep can chep de / them"""
    t = json.loads(_tai(API + "git/trees/%s?recursive=1" % sha))
    if t.get("truncated"):
        raise ValueError("Danh sách tệp tải về bị thiếu. Thử lại sau nhé.")
    ra = {}
    for x in t["tree"]:
        p = x["path"]
        if x["type"] != "blob" or BO.match(p):
            continue
        fp = _cho(goc, p)
        if CHI_THEM.match(p) and os.path.exists(fp):
            continue
        if not _giong(fp, x["sha"]):
            ra[p] = x["sha"]
    return ra


def may_goc(goc=ROOT):
    """may dang viet phan mem (co .git): khong duoc chep de"""
    return os.path.exists(os.path.join(goc, ".git"))


def _doc(goc):
    try:
        with open(os.path.join(goc, GHI), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _luu(goc, sha, ngay):
    fp = os.path.join(goc, GHI)
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    with open(fp, "w", encoding="utf-8") as f:
        json.dump({"sha": sha, "ngay": ngay, "luc": time.strftime("%Y-%m-%d %H:%M")}, f)


def kiem_tra(goc=ROOT):
    cm = json.loads(_tai(API + "commits?sha=main&per_page=15&_=%d" % time.time()))      # so la o cuoi: GitHub nho ket qua cu ca phut
    sha, cu = cm[0]["sha"], _doc(goc)
    if cm[0]["commit"]["committer"]["date"] < cu.get("ngay", ""):
        raise ValueError("GitHub chưa kịp hiện bản mới nhất. Chờ một phút rồi bấm lại nhé.")      # khong bao gio chep lui
    ds = _doi(goc, sha)
    moi = []
    for c in cm:
        if c["sha"] == cu.get("sha"):
            break
        moi.append({"ngay": c["commit"]["committer"]["date"], "noi": c["commit"]["message"].split("\n")[0]})
    if not ds and not may_goc(goc):
        _luu(goc, sha, cm[0]["commit"]["committer"]["date"])
    return {"sha": sha, "so": len(ds), "tep": sorted(ds)[:200], "moi": moi[:6], "ngay": cm[0]["commit"]["committer"]["date"],
            "may_goc": may_goc(goc), "lan_truoc": cu.get("luc")}


def cap_nhat(sha, goc=ROOT):
    if may_goc(goc):
        raise ValueError("Đây là máy đang viết phần mềm nên không chép đè bản trên mạng vào.")
    if not re.fullmatch(r"[0-9a-f]{40}", str(sha or "")):
        raise ValueError("Bấm Kiểm tra cập nhật trước đã.")
    ngay = json.loads(_tai(API + "git/commits/" + sha))["committer"]["date"]
    ds = _doi(goc, sha)
    if not ds:
        _luu(goc, sha, ngay)
        return {"so": 0, "cai_lai": False, "mo_lai": False}
    # tai va kiem tra du het roi moi dung toi tep tren may
    z = zipfile.ZipFile(io.BytesIO(_tai("https://codeload.github.com/%s/zip/%s" % (KHO, sha), 180)))
    co = {n.split("/", 1)[1]: n for n in z.namelist() if "/" in n and not n.endswith("/")}
    moi = {}
    for p, h in ds.items():
        b = z.read(co[p]) if p in co else b""
        if p not in co or h not in (_bam(b), _bam(b.replace(b"\r\n", b"\n"))):
            raise ValueError("Bản tải về bị hỏng ở %s. Chưa đổi gì trên máy, bấm lại nhé." % p)
        moi[p] = b
    kho_cu = os.path.join(goc, "_work", "ban_cu")
    cat = os.path.join(kho_cu, time.strftime("%Y%m%d_%H%M%S"))
    xong, dang = [], None
    try:
        for p in ds:                                       # cat het ban cu truoc
            fp = _cho(goc, p)
            if os.path.isfile(fp):
                o = _cho(cat, p)
                os.makedirs(os.path.dirname(o), exist_ok=True)
                shutil.copy2(fp, o)
        for p, b in moi.items():
            fp = _cho(goc, p)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            dang = fp + ".moi"
            with open(dang, "wb") as f:
                f.write(b)
            os.replace(dang, fp)
            xong.append(p)
    except OSError as e:                                   # dang do thi tra lai y nhu cu
        if dang and os.path.exists(dang):
            os.remove(dang)
        for p in xong:
            o = _cho(cat, p)
            if os.path.isfile(o):
                shutil.copy2(o, _cho(goc, p))
            else:
                os.remove(_cho(goc, p))
        raise ValueError("Không chép được tệp (%s). Đã trả lại bản cũ, đóng chương trình đang mở tệp đó rồi bấm lại nhé." % (e.strerror or e))
    _luu(goc, sha, ngay)
    for d in sorted(x for x in os.listdir(kho_cu) if re.fullmatch(r"\d{8}_\d{6}", x))[:-3] if os.path.isdir(kho_cu) else []:
        shutil.rmtree(os.path.join(kho_cu, d), ignore_errors=True)      # chi giu 3 ban cu gan nhat
    cai = any(p in ds for p in CAN_CAI)
    return {"so": len(ds), "cai_lai": cai, "mo_lai": not cai and bool(os.environ.get("XUONG_BAT")) and not any(p in ds for p in BAT_MO)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(kiem_tra(), ensure_ascii=False, indent=1))
