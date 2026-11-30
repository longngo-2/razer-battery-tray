# Razer Battery Tray

Widget nhỏ hiển thị pin chuột **Razer DeathAdder V3 Pro** (và tay cầm **Nintendo Switch Pro Controller** nếu đang kết nối) ngay trên taskbar Windows 11, hoặc trên thanh trên cùng của [Seelen UI](https://github.com/eythaann/Seelen-UI) / [Azr](https://github.com/Ericismee/Azr) khi chúng thay taskbar.

## Tải về và dùng ngay

1. Vào mục [**Releases**](../../releases/latest), tải `RazerBatteryTray.exe`.
2. Mở file. Windows có thể hiện "Windows protected your PC" vì file chưa ký số: bấm **More info → Run anyway**.
3. Widget hiện ngay trên taskbar (hoặc thanh trên cùng của Seelen UI / Azr). Lần đầu có thông báo hướng dẫn.
4. Chuột phải vào widget → **Khởi động cùng Windows** để tự chạy mỗi lần bật máy. App tự chép mình vào `%LOCALAPPDATA%\Programs\RazerBatteryTray\`, nên sau đó xoá file vừa tải cũng không sao.

Không cần cài Python hay thư viện gì. Gỡ: chuột phải widget → bỏ tick **Khởi động cùng Windows** → **Thoát**, rồi xoá thư mục `%LOCALAPPDATA%\Programs\RazerBatteryTray` và `%APPDATA%\RazerBatteryTray`.

Thiết bị hỗ trợ: Razer DeathAdder V3 Pro (dongle hoặc dây), chuột Logitech có pin (HID++ 2.0), tay cầm Nintendo Switch Pro Controller. Widget chỉ hiện chuột đang đọc được pin (chuột tắt/ngủ quá 10 phút thì ẩn); không thấy chuột nào thì hiện một ô `--`. Chỉ chạy trên Windows 10/11 64-bit.

## Tính năng

- Đọc pin chuột trực tiếp qua giao thức HID của Razer (dongle HyperSpeed `1532:00B7` hoặc cắm dây `1532:00B6`), mỗi 60 giây.
- Icon là ảnh thật của chuột (DA V3 Pro, Logitech G703 LIGHTSPEED), phần dưới tô màu theo % pin: xanh lá > 50%, vàng 21–50%, đỏ ≤ 20%, xanh dương khi đang sạc.
- Chuột Logitech (qua receiver Unifying / Bolt / Lightspeed, cắm dây hoặc Bluetooth) đọc qua HID++ 2.0, mỗi chuột một ô (G703 dùng ảnh thật, dòng khác dùng hình chuột chung; thêm dòng mới ở `LOGI_PHOTOS` trong `razer_battery_tray.py`):
  - feature `0x1004 UNIFIED_BATTERY` hoặc `0x1000 BATTERY_STATUS`: % do chuột báo;
  - feature `0x1001 BATTERY_VOLTAGE` (nhiều chuột gaming Lightspeed): quy điện áp ra % theo đường xả Li-ion, menu ghi "(ước lượng)".
  - Chuột đang ngủ giữ số cũ (mờ) tối đa 10 phút. Bàn phím/tai nghe Logitech được bỏ qua.
  - Chỉ gửi lệnh đọc; dùng song song được với G HUB / Logi Options+.
- Tay cầm Pro Controller: pin chỉ có 4 mức nên % là ước lượng (0/25/50/75/100).
- Phát hiện bàn phím ZUOYA GMK87-L (chưa đọc được pin — giao thức riêng).
- Báo khi pin chuột xuống 20% và 10%, tay cầm xuống mức thấp.
- Tự ẩn khi có app/game toàn màn hình.
- Tự nhận ra thanh trên cùng của Seelen UI (cửa sổ `Tauri Window` tên `Fancy Toolbar`) hoặc Azr (`AzrMenuBar`) và nằm trên đó; không có thanh nào thì quay về taskbar Windows. Thêm thanh khác: sửa `TOP_BARS` trong `taskbar_widget.py`.
- Trên thanh trên cùng: giữ chuột trái kéo ngang để đổi chỗ; mỗi thanh nhớ vị trí riêng ở `%APPDATA%\RazerBatteryTray\{seelen,azr}_offset.txt`.
- Màu chữ: Seelen theo màu ứng dụng của Windows (`AppsUseLightTheme`), taskbar theo màu hệ thống (`SystemUsesLightTheme`), Azr luôn chữ trắng có bóng.
- Chuột trái: đọc pin ngay. Chuột phải: menu (trạng thái các thiết bị đang có, Cập nhật ngay, Xuất chẩn đoán chuột Logitech, Khởi động cùng Windows, Thoát).
- **Xuất chẩn đoán chuột Logitech**: ghi `logi-diag.txt` ra Desktop (mọi lệnh HID++ gửi/nhận, chỉ lệnh đọc) rồi mở bằng Notepad, để gửi khi % pin Logitech hiện sai. Cũng chạy được bằng `RazerBatteryTray.exe --diag`.

## Chạy từ mã nguồn

```bash
pip install -r requirements.txt
python razer_battery_tray.py          # chạy widget
python razer_battery_tray.py --once   # in pin Razer (phần trăm, đang sạc, pid) và chuột Logitech rồi thoát
python logi_diag.py                   # chẩn đoán Logitech, in ra màn hình + lưu logi-diag.txt
```

## Đóng gói thành .exe

```bash
pyinstaller --onefile --noconsole --name RazerBatteryTray --icon app.ico --version-file version_info.txt --hidden-import pystray._win32 --hidden-import da_v3_asset --hidden-import g703_asset --hidden-import logitech_hidpp --hidden-import logi_diag razer_battery_tray.py
```

File ra ở `dist/RazerBatteryTray.exe`. Bản đang dùng được cài ở `%LOCALAPPDATA%\Programs\RazerBatteryTray\` và bật cùng Windows qua `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.

## Cấu trúc

| File | Nội dung |
| --- | --- |
| `razer_battery_tray.py` | Đọc pin (Razer HID, Pro Controller), phát hiện bàn phím, vòng lặp chính, menu, tự khởi động |
| `taskbar_widget.py` | Cửa sổ layered Win32 vẽ widget, định vị theo taskbar / thanh Seelen UI / thanh Azr, kéo thả, menu chuột phải |
| `logitech_hidpp.py` | Đọc pin chuột Logitech qua HID++ 2.0 (`python logitech_hidpp.py` in danh sách chuột tìm thấy) |
| `logi_diag.py` | Chẩn đoán Logitech (ghi từng lệnh HID++ và kết quả), dùng cho menu "Xuất chẩn đoán" và `--diag` |
| `da_v3_asset.py` | Ảnh DA V3 Pro đã tách nền (PNG base64) |
| `g703_asset.py` | Ảnh Logitech G703 LIGHTSPEED nền trong suốt (PNG base64) |
| `app.ico` | Icon của file .exe |

## Lưu ý bản quyền

`da_v3_asset.py` chứa ảnh sản phẩm lấy từ razer.com (bản quyền Razer Inc.), `g703_asset.py` chứa ảnh lấy từ logitechg.com (bản quyền Logitech). Repo này để **private** và chỉ dùng cá nhân; không công khai hay phân phối rộng các ảnh này.
