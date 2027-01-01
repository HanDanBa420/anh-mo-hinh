# Xưởng edit mô hình

Phần mềm dựng video dọc 9:16 theo nhạc và chỉnh ảnh mô hình (Gundam, figure). Chạy trên máy bằng CPU, mở trong trình duyệt. Ảnh của bạn không gửi đi đâu.

Làm được: dựng video tự cắt theo nhịp nhạc, chuyển cảnh, chữ lyric, chỉnh ảnh từng bước, màu LUT, tách nền, xóa vật, poster, bàn thiết kế, rửa ảnh RAW.

## Cần có

- Windows 10 hoặc 11, bản 64-bit
- Khoảng 5 GB trống, ở ổ nào cũng được (lúc cài sẽ cho chọn)
- **Python 3.9 đến 3.12**, bản 64-bit. Phần mềm được làm và thử trên 3.9, bản 3.13 trở lên chưa dùng được.

## Cài đặt (làm 1 lần)

1. **Cài Python.** Vào [trang tải Python 3.9.13](https://www.python.org/downloads/release/python-3913/), kéo xuống cuối, bấm **Windows installer (64-bit)**. Mở file vừa tải, nhớ tích ô **Add Python 3.9 to PATH** rồi bấm **Install Now**.
2. **Tải phần mềm.** Ở đầu trang này bấm nút xanh **Code**, chọn **Download ZIP**.
3. **Giải nén** ra một thư mục, ví dụ `D:\anh mo hinh`. Đừng chạy ngay trong file ZIP.
4. **Nhấp đúp `cai_dat.bat`**, chọn nơi lưu đồ tải về trong bảng hiện ra. Ổ C sắp đầy thì chọn ổ khác. Bấm OK luôn là lưu ngay trong thư mục phần mềm.
5. **Chờ tải** các gói và mẫu AI (vài trăm MB). Cuối cùng máy hỏi có tải thêm phần tự nghe lời bài hát không (2 GB): gõ `C` để tải, Enter để bỏ qua. Thấy chữ `XONG` là được.

Đang tải mà rớt mạng thì nhấp đúp lại, phần mẫu AI đã tải vẫn giữ. Muốn thêm phần nghe lời sau này cũng chạy lại file này.

Windows hiện bảng xanh "Windows protected your PC" thì bấm **More info**, rồi **Run anyway**.

## Dùng hằng ngày

1. Nhấp đúp **`mo_phan_mem.bat`**. Trình duyệt tự mở; không thấy thì vào http://127.0.0.1:8765
2. Để yên cửa sổ đen trong lúc dùng. Đóng cửa sổ đó là tắt phần mềm.

## Dựng video đầu tiên

1. Chép ảnh **dọc** vào thư mục `anh lam edit`, nên có 8 đến 15 tấm.
2. Chép vài file nhạc `.mp3` vào thư mục `nhac`.
3. Trong phần mềm vào mục **Video**, gõ tiêu đề và **chọn một bài nhạc**. Phải chọn nhạc: để trống thì phần mềm tìm video mẫu không có trong bản tải về và báo lỗi.
4. Bấm dựng. Video 20 giây mất vài phút.
5. Video nằm trong `ket qua\video`.

## Kho này không kèm

- Ảnh, nhạc, video mẫu: bạn dùng của mình.
- Vệt sáng phủ lên video: không có thì phần mềm tự bỏ qua. Muốn có thì chép clip vệt sáng nền đen vào `_tools\lop_phu`, đặt tên `vet_sang_nhieu_mau.mp4`, `vet_sang_am_1.mp4`, `vet_sang_am_6.mp4`.
- Lần đầu dựng video hoặc tách nền, máy tải thêm mẫu tách nền (khoảng 1 GB) nên lâu hơn hẳn. Các lần sau không phải tải lại.

## Hay gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `Chua thay Python 3.9 - 3.12` | Cài Python theo bước 1, nhớ tích **Add Python to PATH**, rồi chạy lại `cai_dat.bat` |
| Báo thiếu gói | Chạy lại `cai_dat.bat` |
| Mở trang không lên | Xem cửa sổ đen còn mở không, rồi vào http://127.0.0.1:8765 |
| Windows hỏi quyền mạng | Chỉ cần bấm cho phép nếu muốn nối điện thoại qua Wi-Fi nhà |
| Zoom không trúng mặt | Chấm vị trí mặt bằng tay ngay trên ảnh |

## Cập nhật bản mới

Trong phần mềm bấm nút **⚙** ở góc trên, tìm ô **Kiểm tra cập nhật** trong khung **Bảo trì**. Có bản mới thì bấm **Cập nhật ngay**, phần mềm tự tải, thay tệp cũ rồi mở lại. Ảnh, nhạc, video và dự án của bạn giữ nguyên. Tệp cũ được cất trong `_work\ban_cu`.

**Bản tải trước ngày 1/1/2027 chưa có nút này**, cần làm tay một lần: đóng phần mềm, tải ZIP mới, giải nén đè lên thư mục cũ rồi mở lại. Mở lên báo thiếu gói thì nhấp đúp `cai_dat.bat`.

## Gỡ cài đặt

Đóng phần mềm, nhấp đúp **`go_cai_dat.bat`**, gõ `XOA` rồi Enter. **Ảnh, nhạc, video và dự án của bạn được giữ nguyên.**

Mọi thứ bộ cài tải về nằm trong một thư mục tên `xuong_mo_hinh_tai_ve`, ở nơi bạn đã chọn: Python riêng, các gói, mẫu AI. File gỡ chỉ xóa đồ trong đó.

Muốn bỏ hẳn thì chép ảnh, nhạc và `ket qua` ra chỗ khác, rồi xóa cả thư mục phần mềm. Python cài ở bước 1 thì gỡ trong Cài đặt của Windows.

Đổi nơi lưu: chạy `go_cai_dat.bat`, rồi chạy lại `cai_dat.bat` và chọn chỗ mới.

## Phần mềm liên quan

- [Góc chụp mô hình](https://github.com/HanDanBa420/goc-chup-mo-hinh): dựng thử cách đặt đèn, có app Android
- [Pixel Maker GoPro](https://github.com/HanDanBa420/pixel-maker-gopro): vẽ pixel, làm ảnh động GIF

## Công cụ khác trong kho

- `gif convert\index.html`: đổi ảnh, video sang GIF.
- `preset`: màu LUT `.cube` và preset Lightroom `.xmp`.

Các mẫu AI tải về là của tác giả gốc và có giấy phép riêng: [LaMa](https://huggingface.co/Carve/LaMa-ONNX), [MobileSAM](https://huggingface.co/Acly/MobileSAM), [lbpcascade_animeface](https://github.com/nagadomi/lbpcascade_animeface), [rembg](https://github.com/danielgatis/rembg), [faster-whisper](https://huggingface.co/Systran/faster-whisper-medium).
