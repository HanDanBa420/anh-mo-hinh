# Dự án edit video mô hình (G:\anh mo hinh)

Người dùng nói tiếng Việt, làm video TikTok/Douyin dọc 9:16, dài 15–30 giây, từ ảnh/clip mô hình (Gundam, figure). Trả lời bằng tiếng Việt, từ đơn giản.

**CÁCH DÙNG GHI CHÚ:** file này chỉ giữ quy tắc đang có hiệu lực. Chi tiết từng công cụ (tên hàm, plan, số đo, lịch sử chọn / bỏ) nằm trong `ghi chu/CLAUDE day du.md`: TRƯỚC KHI SỬA hay dùng sâu một công cụ thì Grep tên công cụ / file / từ khóa trong đó (mỗi gạch đầu dòng là 1 dòng dài, ghi chú sau thay ghi chú trước). Hai bên khác nhau thì theo file này. Làm xong việc mới: chi tiết ghi thêm vào CUỐI `ghi chu/CLAUDE day du.md`; file này chỉ thêm hoặc sửa khi có QUY TẮC mới, tối đa 1–2 dòng.

## Nhiều phiên làm chung thư mục này
- Mỗi phiên một mảng: Dựng video · Chỉnh ảnh, Bàn thiết kế · Góc chụp · Game đấu thẻ · Pixel Maker. Việc thuộc mảng khác thì nhắc người dùng sang đúng phiên, đừng làm luôn.
- `phan_mem.html`, `phan_mem.py`, `CLAUDE.md` là file chung: đọc lại ngay trước khi sửa, sửa đúng chỗ. Chỉ `git add` từng file mình sửa, không `git add -A`, không `commit -a`, không hoàn tác thay đổi lạ.
- Cổng chạy thử riêng: video 8766 (Wi-Fi 8768), ảnh 8776 (8778), game 8786 (8788).
- Tiết kiệm token: Grep rồi chỉ đọc đoạn cần, không mở cả file lớn; ghép ảnh kiểm tra thành 1 tờ nhỏ (dưới 1600 px), xem ít lần; cắt ngắn kết quả lệnh; trả lời gọn. Chat dài hoặc sang việc khác hẳn thì nhắc người dùng mở chat mới.

## Thư mục
- `anh lam edit` ảnh để edit (không sửa ảnh gốc trong này) · `clip lam edit` clip tự quay · `anh goc RAW` ảnh .dng/.jpg tự chụp · `clip game` clip CS2 gốc
- `mau` ảnh mẫu, mỗi bài đăng 1 thư mục `tác giả - tiêu đề ngắn [id]`: `1 mecha - gundam` (cả Kamen Rider), `2 figure - nhan vat`, `3 cos - nguoi that`, `4 khac`. Bài tổng kết cuối năm toàn ảnh mô hình thì xếp theo loại nhiều nhất.
- `mau video`: `1 edit mo hinh` (mẫu canh nhịp 7655, 7513, 7705, 7424…), `2 cos - nguoi that`, `3 khac`, `4 quay khoe mo hinh` (quay tay, đừng học nhịp hay LUT từ đây)
- `huong dan` 9 ngăn bài hướng dẫn. Khi tư vấn chụp ảnh, tạo dáng, chỉnh màu thì đọc `ghi chu/bai hoc huong dan 2026-12-31.md` trước. Người dùng bảo khỏi đọc sa bàn, review, làm mô hình.
- `nhac` để PHẲNG, không thư mục con; tên `tác giả - tiêu đề [id] (BPM, độ dài)`; danh sách `nhac/_danh_sach_nhac.csv`. Video mẫu mới thì tách nhạc bằng `_tools/nhac_tu_video.py`.
- `ket qua/video` video thật · `demo` = DEMO_, MAU_, bản thử (demo mới lưu vào đây) · `nhap` · `highlight game` (CS2, quy tắc riêng). Kết quả khác ở `ket qua/<loại>`.
- `file trung` bản thừa · `preset` LUT + preset Lightroom · `bo suu tap`, `so tay` dữ liệu thật của người dùng · `ghi chu` · `_tools` công cụ (`_cu` = công cụ cũ) · `_work` kế hoạch và file trung gian; nhật ký dời file `_work/sap_xep*.csv`
- Đừng đổi tên `gif convert` (phiên khác đang làm trong đó).

## Máy và cách chạy
- Python `C:\teo\AppData\Local\Programs\Python\Python39\python.exe` (`C:\teo` là junction trỏ tới `C:\Users\teo``, dùng để tránh dấu `). FFmpeg 9.1 ở `C:\Users\teo`\tools\ffmpeg\bin`. Skill `ffmpeg-skill` chạy bằng `py -3.14`.
- AI chạy bằng CPU ("chạy cpu thôi"): đừng đề nghị bản dùng card. Đã thử AI làm video trên máy và bỏ: đừng đề nghị hay tải lại.
- Tải / cài gì mới phải hỏi trước. Người dùng tự đăng nhập, tự chạy sao lưu ra ổ khác.
- `C:\Users\teo`\.u2net` là junction tới `_tools/models/u2net`, đừng xóa. KHÔNG XÓA `_tools/_android/khoa` (khóa ký APK), không in mật khẩu của nó.
- Phần mềm: `mo_phan_mem.bat` → `_tools/phan_mem.py` + `phan_mem.html`, http://127.0.0.1:8765. Người dùng mở bằng Brave. Sửa .py thì phải mở lại phần mềm, sửa giao diện thì chỉ F5; họ bảo không thấy mục mới thì nghĩ tới chuyện này trước.
- Thử ở cổng 8766 kèm `PORT_PHAN_MEM=8766 WIFI_THU=127.0.0.1 PORT_WIFI=8768`; chặn `luuDuAn` trước khi bấm Dựng và `luuLY` trước khi đụng lyric; sổ, album thì đặt `SO_TAY`, `BST_GOC` sang thư mục nháp. Thử bằng Edge xong xóa hồ sơ trình duyệt tạm. Ảnh thử chép ra tên khác (poster ghi đè file cùng tên). Chấm mặt thử thì xóa khỏi `_work/mat_tay.json`.
- Mặt nạ mô hình dùng chung: gọi `mat_na_chu.chung(đường_dẫn)`, đừng tự gọi rembg. Xuất video phải thêm `*clip_fx.XUAT709`, đọc bằng `clip_fx.ma_tran` / `cv2_709` (màu HD bt709).

## Quy tắc dựng video (mặc định, không cần hỏi lại)
**Công thức v7 (thích nhất):** plan mẫu `_work/plan_neko_v7.json`, chạy `python _tools/beat_edit2.py <plan.json>`. Nhịp dồn dập theo mẫu 7655, mọi điểm cắt đều có chuyển cảnh, cảnh cận zoom 1.7 vào mặt.

**Chuyển cảnh** (`_tools/transitions.py`)
- Mỗi clip 1 phong cách, 4–7 kiểu: `phonk`, `hanh_dong`, `cong_nghe`, `dien_anh`, `chill`; mặc định `tu_dong` theo BPM và tránh 2 clip gần nhất.
- Chill: không cắt theo beat, cắt thưa theo câu nhạc (~1,3 giây/cảnh). Điện ảnh: cắt theo beat nhưng thưa, chuyển cảnh chậm. Cả hai: mở đầu như thường, cảnh cuối giữ 2,4 giây rồi tối dần, KHÔNG chuyển cảnh zoom.
- Kiểu trong `TAT` hoặc nhóm `an` chỉ bật lại khi người dùng bảo. Kiểu đã xóa (lật 3D, khối lập phương, vệt lóe, viền đen khép, vạch tốc độ, chém chéo, tia sáng, kéo giãn, gợn sóng, mở cửa, quét sáng/HUD/nhiễu TV, nhấp nháy, giật khung, âm bản, mọi kiểu từ D:\WORKSHOP) không bao giờ thêm lại. Ghét chuyển cảnh màu mè.
- Kiểu mới phải làm demo ĐÁNH SỐ cho người dùng chọn trước khi gắn vào.
- Hai thanh trên dưới (01, 02, 03, 06): MẶC ĐỊNH TẮT, chỉ dùng khi kêu rõ trong lần đó; zoom của nó không đụng "Hiệu ứng trong cảnh"; đừng ghi đè `DEMO_hai_thanh_zoom_chu.mp4`.
- Kiểu phim (trailer, phim lặng, giới thiệu): chỉ khi người dùng chọn, không cho chế độ tự động hay ngẫu nhiên lấy; mặc định ảnh TĨNH, 3D phải hỏi. Ảnh 3D cũng chỉ dùng khi kêu.
- Đã thử và BỎ, đừng làm lại: mô hình nhòe lướt ngang, bóng viền sáng tách theo beat.

**Trong cảnh:** không lắc, đung đưa, nghiêng, trôi, rung. Chỉ zoom chậm xen kẽ vào / ra. Lia ngang tắt ở mọi phong cách, chỉ bật khi người dùng muốn. Zoom vào đúng giữa mặt; máy dò sai thì chấm tay (`"khoa": true`).

**Tiêu đề**
- Title card hiện đủ ngay khung đầu (làm ảnh bìa). Chưa có tên thì hỏi hoặc đề xuất. Chữ Nhật to ở giữa + chữ Anh nhỏ bên dưới, tối giản, chỉ bóng mờ nhẹ; viền mảnh và dòng @ tắt cùng tiêu đề. Không dòng gốc / nguồn.
- Ảnh đầu sáng dần 0,8 giây, giữ ít nhất 1,6 giây; cảnh 2 ít nhất 1 giây; cảnh cuối ~1,8 giây rồi tối dần 1 giây.

**Lớp phủ:** 3 vệt sáng gốc (nhiều màu, ấm 1, ấm 6) 4 lần sau tiêu đề, không làm mượt. Mọi lớp phủ khác đã bị loại.

**Âm thanh, nhạc**
- Không hiệu ứng âm thanh. Nhạc vào dần 0,6, ra dần 1,2 giây; nhạc không được đi trước hình. Luôn xuất kèm bản `_khong_nhac`. Không tải nhạc TikTok từ trang ngoài.
- Người dùng nêu tên bài thì dùng bài đó; không thì theo nhịp mẫu 7655. Tự chọn thì lấy bài chưa dùng, nhịp chắc, không lời nói, đủ dài. Cắt theo lưới nhịp đều (`beat.grid`).

**Ảnh**
- Giữ ảnh gốc: không chỉnh màu, làm tối, làm nét AI, đổi nền, trừ khi được yêu cầu.
- Tự chọn và xếp: bỏ ảnh ngang, mờ, lệch tông; mở đầu ảnh toàn thân sạch thấy mặt; 2 ảnh cạnh nhau phải khác nhau; mỗi ảnh tối đa 2 lần, cách nhau ít nhất 6 giây. Tên file đánh số `01_`, `02_` thì giữ đúng thứ tự.
- Theo mẫu chỉ lấy nhịp, nhạc, chuyển cảnh, không bắt chước tới mức xấu ảnh.

**Lyric:** kiểu 01 bung, 02 xếp dọc, 03 dọc xoay; 04 dải màu và viền che trên dưới TẮT. Có lyric thì tiêu đề tắt đúng lúc câu hát đầu. KHÔNG tự gõ hay in lời bài hát có bản quyền; thử thì dùng chữ tự đặt.

**Sau khi dựng:** xem vị trí mặt, trích khung kiểm tra, gửi bản nhẹ, báo ngắn gọn. Tự viết caption vào plan (3 câu TikTok tiếng Việt, 3 câu Douyin tiếng Trung).

## Quy tắc chỉnh ảnh, thiết kế
- Clip tự quay: chống rung, cắt dọc, không làm nét, không khử nhiễu.
- Cắt khung: cứ cắt thoải mái, KHÔNG dùng AI vẽ thêm nền hay lấp góc. Ảnh góc phòng, kệ, bàn thì giữ khung gốc, chỉ chỉnh sáng, nét, màu.
- Tách nền: đủ chân nhân vật, bỏ đế. Rửa RAW: đừng tách nền, đừng xóa vật thể. Phát sáng, vệt chuyển động, xóa vật chỉ làm khi kêu.
- LUT: 34 cái (bộ cũ 1–11 = A–K, MỚI 1–12 = L–X, MẪU 1–11 = T01–T11), chỉ dùng khi kêu. Màu mới thì thêm tên vào `TEN_LUT` ở `phan_mem.html` và `quy_trinh.html`.
- Bàn thiết kế: 106 mẫu (`_tools/thiet_ke*.js`). Mẫu mới: thử cả maid lẫn Gundam trước khi giao, ghi vào nhóm `NHOMM`; đừng để chữ bị che khó đọc, nhuộm bết một màu, màu chói đánh nhau, mũi tên hay ô cắt trỏ vào chỗ trống. Màu dùng `@0..@3`. Đã xóa, đừng làm lại: vòng lửa, kéo dải màu. Không tự thêm mẫu khi chưa được kêu.
- Học từ ảnh, bài của người khác: chỉ học bố cục, không chép logo, ảnh, chữ dài. Ảnh trong `mau` và ảnh dáng Douyin không đưa lên claude.ai, không lưu git.

## Quy tắc làm công cụ, giao diện
- Tự dùng thử như người mới trước khi giao. Phải có ngay từ đầu: thấy kết quả ngay trên ảnh, chọn chỗ bằng cách bấm trên ảnh (máy tự hiểu, ít bắt chọn cọ), phóng to, nút chính thấy ngay không cần cuộn, hoàn tác được, F5 không mất việc đang làm, không giấu tính năng sau phím tắt. Có cách tiện hơn thì sửa luôn công cụ cũ cùng loại.
- Việc chỉnh ảnh cơ bản mới thì thêm vào bước có sẵn của Chỉnh theo quy trình, đừng thêm bước hay ô công cụ.
- Hàm xem trước và hàm lưu phải là một. Nút sửa giúp phải làm lỗi đó biến mất.
- Không dùng emoji đời mới (hiện ô vuông), không dùng `accent-color`, không dùng `alert`. Giao diện tối giản, chữ tiếng Việt có dấu.
- Mở mục mới trong phần mềm: `MENU`, `CUM`, `TOOLS`; thư mục kết quả mới thêm vào `SAN_PHAM`.

## Đừng làm, đừng nhắc
- Người dùng ngại đăng clip: đừng nhắc đăng bài, nhập lượt xem.
- Để sau, đừng gợi ý: Thiết kế động. Đã gỡ, đừng làm lại: Kho sơn dụng cụ, Nhắc hàng về, Sao lưu sổ trên điện thoại.
- Không đăng nhập hay tự lấy đơn từ Shopee / Facebook. Không tự xóa file của người dùng. Không chạy .exe / .bat trong D:\WORKSHOP.

## Góc chụp (web + app Android)
- Kho công khai riêng `HanDanBa420/goc-chup-mo-hinh` là BẢN CHÉP: sửa ở `_tools` rồi chạy `_tools/day_kho_goc_chup.py "lời nhắn" --day`. APK công khai đóng bằng `tao_apk.py --cong_khai` (đăng ở Releases); link web handanba420.github.io/goc-chup-mo-hinh tự đổi theo kho; KHÔNG đăng `goc_chup.apk` vì kèm ảnh dáng của người khác.
- Nguồn: `_tools/goc_chup_3d.html`, `goc_chup_dt_ve.js`, `goc_chup_dt_them.js/.css`, `goc_chup_dt_bt.js`. ĐỪNG sửa tay `goc_chup_dt.html`. Sửa xong: chạy `tao_ban_dt.py`, cập nhật trang claude.ai (slug `93cf26f8-971d-4cad-b60e-714587967b7c`, đăng `goc_chup_dt.html` tên `index.html`), chạy `tao_apk.py` rồi gửi `ket qua/app/goc_chup.apk`.
- Điện thoại vivo iQOO Neo 10; có 1–2 đèn, không softbox, không phông giấy. Thế đèn mới: đúng số đèn của mục (đang 8 / 23 / 22 / 6), thêm vào `HOP`; loại đèn mới thêm `DOC`, vai trò mới thêm `CD`.
- Bản điện thoại không dùng WebGL, không tự vẽ tranh nền, không cấp phát lại canvas khi kéo (từng làm Chrome văng).

## Game đấu thẻ
- `_tools/dau_the.html` (luật + phần chung giữa `/*#CHUNG*/`), `dau_the.py`; bản claude.ai `the_ai.html` do `tao_the_ai.py` sinh ra từ `dau_the.html` + `the_ai.js`, đừng sửa tay; slug `68f2fc92-e7a2-425f-93cb-4a8649c27ce7`. Đổi số, bảo vật, luật trùm thì mô phỏng lại cả 1 đấu 1 lẫn cả ván; thẻ cũ trong db phải đọc được.

## Pixel Maker GoPro (phần mềm riêng, do phiên khác làm)
- Kho git RIÊNG ngay trong `pixel gif` (GitHub công khai `HanDanBa420/pixel-maker-gopro`, đẩy lên là link web handanba420.github.io/pixel-maker-gopro đổi theo): commit, push bằng `git -C "pixel gif"`, kho chính không lưu nữa.
- `pixel gif/pixel_maker_gopro.html`, một file, không cần mạng, không gắn vào phần edit. Giữ nguyên đuôi `.pixelgif` và khóa lưu `pixelgif`. Phải thử cả Firefox. Việc lưu không được phụ thuộc phần hiển thị; không đè bản đang vẽ. Chữ mới thêm vào bảng dịch `EN`, phím mới vào `PT`, kiểm tra id không trùng. Đọc các dòng "Pixel GIF" trong bản đầy đủ trước khi sửa.

## Lưu lịch sử (git)
- KHÔNG commit, push sau mỗi lần sửa: gom khoảng 10–20 lượt chat mới commit (lời nhắn tiếng Việt, ngắn) và `git push` một lần (kho CÔNG KHAI từ 2026-12-31 `HanDanBa420/anh-mo-hinh`, nhánh `main`: ai cũng xem được, đừng ghi chuyện riêng, mật khẩu hay lời bài hát vào file được lưu). Không kèm dòng Co-Authored-By Claude.
- `.gitignore` chỉ giữ công cụ, `CLAUDE.md`, LUT / preset, plan, `ghi chu`; KHÔNG lưu ảnh, video, nhạc, mẫu AI. `_work/plan_tu_chay.json` là của người dùng, để yên. `gh` ở `C:\Users\teo`\tools\gh\bin\gh.exe`.
