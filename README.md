# Razer Battery Tray

Widget nhỏ hiển thị pin chuột **Razer DeathAdder V3 Pro** (và tay cầm **Nintendo Switch Pro Controller** nếu đang kết nối) ngay trên taskbar Windows 11, hoặc trên thanh menu của [Azr](https://github.com/Ericismee/Azr) khi Azr thay taskbar.

## Tính năng

- Đọc pin chuột trực tiếp qua giao thức HID của Razer (dongle HyperSpeed `1532:00B7` hoặc cắm dây `1532:00B6`), mỗi 60 giây.
- Icon là ảnh thật DA V3 Pro, phần dưới tô màu theo % pin: xanh lá > 50%, vàng 21–50%, đỏ ≤ 20%, xanh dương khi đang sạc.
- Tay cầm Pro Controller: pin chỉ có 4 mức nên % là ước lượng (0/25/50/75/100).
- Phát hiện bàn phím ZUOYA GMK87-L (chưa đọc được pin — giao thức riêng).
- Báo khi pin chuột xuống 20% và 10%, tay cầm xuống mức thấp.
- Tự ẩn khi có app/game toàn màn hình.
- Tự nhận ra thanh menu Azr (`AzrMenuBar`) và nằm trên đó; giữ chuột trái kéo ngang để đổi chỗ (vị trí lưu ở `%APPDATA%\RazerBatteryTray\azr_offset.txt`).
- Chuột trái: đọc pin ngay. Chuột phải: menu (trạng thái, Bật cùng Windows, Thoát).

## Chạy từ mã nguồn

```bash
pip install -r requirements.txt
python razer_battery_tray.py          # chạy widget
python razer_battery_tray.py --once   # in (phần trăm, đang sạc, pid) rồi thoát
```

## Đóng gói thành .exe

```bash
pyinstaller --onefile --noconsole --name RazerBatteryTray --icon app.ico --hidden-import pystray._win32 --hidden-import da_v3_asset razer_battery_tray.py
```

File ra ở `dist/RazerBatteryTray.exe`. Bản đang dùng được cài ở `%LOCALAPPDATA%\Programs\RazerBatteryTray\` và bật cùng Windows qua `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.

## Cấu trúc

| File | Nội dung |
| --- | --- |
| `razer_battery_tray.py` | Đọc pin (Razer HID, Pro Controller), phát hiện bàn phím, vòng lặp chính, menu, tự khởi động |
| `taskbar_widget.py` | Cửa sổ layered Win32 vẽ widget, định vị theo taskbar / thanh Azr, kéo thả, menu chuột phải |
| `da_v3_asset.py` | Ảnh DA V3 Pro đã tách nền (PNG base64) |
| `app.ico` | Icon của file .exe |

## Lưu ý bản quyền

`da_v3_asset.py` chứa ảnh sản phẩm lấy từ razer.com, thuộc bản quyền của Razer Inc. Repo này để **private** và chỉ dùng cá nhân; không công khai hay phân phối lại ảnh này.
