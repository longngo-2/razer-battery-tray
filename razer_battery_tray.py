"""Razer DeathAdder V3 Pro (+ chuot Logitech, tay cam Pro Controller) - hien % pin tren taskbar Windows.

Doc pin bang lenh HID cua Razer (giao thuc do openrazer giai ma):
  goi feature report 90 byte, class 0x07, id 0x80 = muc pin (0-255), id 0x84 = dang sac.
"""

import ctypes
import os
import shutil
import sys
import threading
import time
import winreg

import hid
import pystray
from PIL import Image, ImageDraw, ImageFont

import logi_diag
from logitech_hidpp import read_logitech_mice
from taskbar_widget import TaskbarWidget

APP_NAME = "RazerBatteryTray"
APP_VERSION = "1.1.0"
APP_TITLE = "Pin chuột"
INSTALL_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Programs", APP_NAME)
DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
RAZER_VID = 0x1532
# DeathAdder V3 Pro: 0x00B6 cam day, 0x00B7 dongle HyperSpeed.
# 0x00C2 / 0x00C3 la ban sau (theo openrazer) - thu them, khong khop thi bo qua.
KNOWN_PIDS = [0x00B7, 0x00B6, 0x00C3, 0x00C2]
TRANSACTION_ID = 0x1F

POLL_SECONDS = 60
LOW_THRESHOLDS = (20, 10)  # canh bao khi pin xuong duoi cac muc nay
MOUSE_KEEP_SECONDS = 600   # chuot dang ngu / mat ket noi: giu so cu (mo) toi da 10 phut roi an

# Chuot Logitech co anh that: chuoi nhan dien trong ten chuot bao ve (viet hoa) -> kind cua widget.
# Dong khong co trong bang dung hinh ve chung 'lmouse'.
LOGI_PHOTOS = [("G703", "g703")]


def logi_glyph(name):
    up = (name or "").upper()
    for key, kind in LOGI_PHOTOS:
        if key in up:
            return kind
    return "lmouse"

STATUS_SUCCESS = 0x02
STATUS_BUSY = 0x01


# ---------------------------------------------------------------- HID protocol
def _build_report(cmd_class: int, cmd_id: int, data_size: int) -> bytes:
    r = bytearray(90)
    r[1] = TRANSACTION_ID
    r[5] = data_size
    r[6] = cmd_class
    r[7] = cmd_id
    crc = 0
    for b in r[2:88]:
        crc ^= b
    r[88] = crc
    return bytes([0x00]) + bytes(r)  # report id 0


def _query(dev, cmd_class: int, cmd_id: int) -> bytes | None:
    """Gui lenh va tra ve 90 byte response, hoac None neu chuot khong tra loi."""
    dev.send_feature_report(_build_report(cmd_class, cmd_id, 0x02))
    for _ in range(10):
        time.sleep(0.05)
        resp = bytes(dev.get_feature_report(0x00, 91))
        if len(resp) == 91:  # bo byte report id
            resp = resp[1:]
        if len(resp) < 10:
            return None
        status = resp[0]
        if status == STATUS_BUSY:
            continue
        if status != STATUS_SUCCESS or resp[6] != cmd_class or resp[7] != cmd_id:
            return None
        return resp
    return None


def _candidate_paths():
    devices = hid.enumerate(RAZER_VID)
    order = {pid: i for i, pid in enumerate(KNOWN_PIDS)}
    picked = [
        d for d in devices
        if d["product_id"] in order and d["interface_number"] == 0
        and d["usage_page"] == 0x01 and d["usage"] == 0x02
    ]
    picked.sort(key=lambda d: order[d["product_id"]])
    return [(d["product_id"], d["path"]) for d in picked]


def read_battery():
    """Tra ve (phan_tram, dang_sac, pid) hoac None neu khong doc duoc
    (chua cam dongle, chuot dang ngu, ...)."""
    for pid, path in _candidate_paths():
        dev = hid.device()
        try:
            dev.open_path(path)
            bat = _query(dev, 0x07, 0x80)
            if bat is None:
                continue
            level = round(bat[9] * 100 / 255)
            chg = _query(dev, 0x07, 0x84)
            charging = bool(chg and chg[9])
            if level == 0 and not charging:
                continue  # chuot vua ngu thuong tra 0 - coi nhu khong doc duoc
            return level, charging, pid
        except OSError:
            continue
        finally:
            try:
                dev.close()
            except Exception:
                pass
    return None


# ---------------------------------------------------------------- Nintendo Switch Pro Controller
NINTENDO_VID, PRO_PID = 0x057E, 0x2009


def _pad_battery_byte(dev):
    """Byte pin cua Pro Controller. Doc thu dong truoc (bao cao 0x30/0x21 deu co byte nay);
    neu tay cam dang o che do don gian (0x3F) thi gui lenh chi-doc 'hoi thong tin' (0x02)."""
    def listen(seconds, accept):
        end = time.time() + seconds
        while time.time() < end:
            d = dev.read(64)
            if d and d[0] in accept and len(d) > 2:
                return d[2]
            time.sleep(0.005)
        return None

    b = listen(0.8, (0x30, 0x21, 0x31, 0x32, 0x33))
    if b is not None:
        return b
    neutral_rumble = bytes([0x00, 0x01, 0x40, 0x40, 0x00, 0x01, 0x40, 0x40])
    pkt = (bytes([0x01, 0x00]) + neutral_rumble + bytes([0x02])).ljust(49, b"\x00")
    dev.write(pkt)
    return listen(1.5, (0x21,))


def read_gamepad():
    """None = khong co tay cam. Nguoc lai {'pct': 0/25/50/75/100 hoac None, 'charging': bool}.
    Pro Controller chi bao 4 muc pin nen % la uoc luong (4=day, 3, 2, 1, 0=het)."""
    devs = hid.enumerate(NINTENDO_VID, PRO_PID)
    if not devs:
        return None
    for d in devs:
        dev = hid.device()
        try:
            dev.open_path(d["path"])
            dev.set_nonblocking(True)
            b = _pad_battery_byte(dev)
        except OSError:
            continue
        finally:
            try:
                dev.close()
            except Exception:
                pass
        if b is not None:
            return {"pct": min((b >> 5) & 0x7, 4) * 25, "charging": bool(b & 0x10)}
    return {"pct": None, "charging": False}


def detect_keyboard():
    """Nhan dien ban phim ZUOYA GMK87-L: 'day' (cam cap), 'dongle' (nhan 2.4G) hoac None.
    Luu y: dongle luon hien dien du ban phim co dang bat hay khong."""
    found = {}
    for d in hid.enumerate():
        key = (d["vendor_id"], d["product_id"])
        if key == (0x28E9, 0x3050):
            found["day"] = d.get("product_string") or "GMK87-L"
        elif key == (0x056D, 0xC077):
            found.setdefault("dongle", d.get("product_string") or "Wireless Receiver")
    return found


# ---------------------------------------------------------------- icon drawing
_FONT_CANDIDATES = ["seguisb.ttf", "arialbd.ttf", "segoeui.ttf", "arial.ttf"]


def _font(size):
    for name in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _taskbar_is_dark():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "SystemUsesLightTheme")[0] == 0
    except OSError:
        return True


def display_color(level, charging):
    col, _ = _color(level, charging)
    if level is None:
        col = (200, 200, 200) if _taskbar_is_dark() else (90, 90, 90)
    return col


def _color(level, charging):
    """Mau sang, doc duoc tren ca taskbar toi lan sang (nen trong suot)."""
    if level is None:
        return (150, 150, 150), (255, 255, 255)
    if charging:
        return (66, 165, 245), (255, 255, 255)
    if level <= 20:
        return (239, 83, 80), (255, 255, 255)
    if level <= 50:
        return (255, 193, 7), (20, 20, 20)
    return (40, 180, 80), (255, 255, 255)


def _draw_mouse_glyph(d, cx, top, h, color):
    """Ve hinh con chuot (than bo tron + duong chia 2 phim + banh xe cuon)."""
    w = int(h * 0.52)
    x0, x1 = cx - w // 2, cx + w // 2
    stroke = max(3, h // 10)
    d.rounded_rectangle((x0, top, x1, top + h), radius=w // 2, outline=color, width=stroke)
    split = top + int(h * 0.42)
    d.line((x0 + 1, split, x1 - 1, split), fill=color, width=max(2, stroke - 1))
    d.line((cx, top + 1, cx, split), fill=color, width=max(2, stroke - 1))


def make_icon(level, charging, stale=False):
    """Nen trong suot: hinh con chuot ben trai, so % ben canh (ben phai)."""
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    col, _ = _color(level, charging)
    if level is None:
        col = (200, 200, 200) if _taskbar_is_dark() else (90, 90, 90)
    alpha = 150 if stale else 255
    fill = col + (alpha,)

    glyph_h = 40
    glyph_w = int(glyph_h * 0.52)
    gx = 1 + glyph_w // 2
    _draw_mouse_glyph(d, gx, (size - glyph_h) // 2, glyph_h, fill)

    text = "--" if level is None else str(level)
    x0 = 1 + glyph_w + 2
    box_w, box_h = size - x0, 50
    fs = 60
    while fs > 10:
        f = _font(fs)
        l, t, r, b = d.textbbox((0, 0), text, font=f)
        if r - l <= box_w and b - t <= box_h:
            break
        fs -= 2
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    x = x0 + (box_w - (r - l)) / 2 - l
    y = (size - (b - t)) / 2 - t
    d.text((x, y), text, font=f, fill=fill)
    return img


# ---------------------------------------------------------------- autostart
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _installed_exe():
    """Ban .exe dung de tu khoi dong. Neu dang chay tu cho khac (vd Downloads), chep vao
    %LOCALAPPDATA%\\Programs\\RazerBatteryTray de xoa/di chuyen file tai ve khong lam hong tu khoi dong."""
    src = os.path.abspath(sys.executable)
    dst = os.path.join(INSTALL_DIR, APP_NAME + ".exe")
    if os.path.normcase(src) == os.path.normcase(dst):
        return dst
    try:
        os.makedirs(INSTALL_DIR, exist_ok=True)
        shutil.copy2(src, dst)
        return dst
    except OSError:
        return src  # khong chep duoc (vd ban cu dang chay tu do): dung luon file hien tai


def _launch_command():
    if getattr(sys, "frozen", False):
        return f'"{_installed_exe()}"'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return f'"{pyw}" "{os.path.abspath(__file__)}"'


def autostart_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(enable):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enable:
            winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, _launch_command())
        else:
            try:
                winreg.DeleteValue(k, APP_NAME)
            except OSError:
                pass


# ---------------------------------------------------------------- app
class App:
    def __init__(self):
        self.level = None
        self.charging = False
        self.pid = None
        self.keyboard = {}
        self.pad = None  # None = khong co tay cam
        self.pad_warned = False
        self.last_ok = None  # thoi diem doc thanh cong gan nhat
        self.logi = {}          # key -> {'name','pct','charging','approx','seen'}
        self.logi_warned = {}   # key -> set nguong da canh bao
        self.pending_diag = False
        self.stale = False
        self.warned = set()
        self.wake = threading.Event()
        self.stop = threading.Event()
        self.widget = TaskbarWidget(menu_cb=self.menu_items, command_cb=self.on_command,
                                    click_cb=self.wake.set)
        # Icon khay chi de phat thong bao (balloon) khi pin yeu; luon an, chi hien thoang qua luc bao.
        self.icon = pystray.Icon(APP_NAME, make_icon(None, False), APP_TITLE)

    # ---- menu chuot phai tren widget
    CMD_REFRESH, CMD_AUTOSTART, CMD_QUIT, CMD_DIAG = 1, 2, 3, 4

    def menu_items(self):
        from taskbar_widget import MF_GRAYED, MF_CHECKED, MF_SEPARATOR
        mice = ([self.status_text()] if self.razer_visible() else []) + self.logi_texts()
        if not mice:
            mice = ["Không tìm thấy chuột (Razer DA V3 Pro / Logitech) - chuột đang tắt hoặc ngủ?"]
        return [
            *[(20 + i, t, MF_GRAYED) for i, t in enumerate(mice)],
            *([(12, self.pad_text(), MF_GRAYED)] if self.pad else []),
            *([(11, self.keyboard_text(), MF_GRAYED)] if self.keyboard else []),
            (0, None, MF_SEPARATOR),
            (self.CMD_REFRESH, "Cập nhật ngay", 0),
            (self.CMD_DIAG, "Xuất chẩn đoán chuột Logitech...", 0),
            (self.CMD_AUTOSTART, "Khởi động cùng Windows", MF_CHECKED if autostart_enabled() else 0),
            (0, None, MF_SEPARATOR),
            (13, f"{APP_TITLE} {APP_VERSION}", MF_GRAYED),
            (self.CMD_QUIT, "Thoát", 0),
        ]

    def on_command(self, cmd):
        if cmd == self.CMD_REFRESH:
            self.wake.set()
        elif cmd == self.CMD_AUTOSTART:
            set_autostart(not autostart_enabled())
        elif cmd == self.CMD_DIAG:
            self.pending_diag = True  # chay trong vong lap chinh, khong de 2 luong cung mo HID
            self.wake.set()
        elif cmd == self.CMD_QUIT:
            self.quit()

    def razer_visible(self):
        """Chi hien Razer khi doc duoc pin trong MOUSE_KEEP_SECONDS gan day (dongle cam ma chuot
        tat / dang dung chuot khac thi an)."""
        return self.level is not None and self.last_ok is not None and \
            time.time() - self.last_ok <= MOUSE_KEEP_SECONDS

    def status_text(self):
        if self.level is None:
            return "Razer DA V3 Pro: không tìm thấy (dongle/chuột đang ngủ?)"
        s = f"Razer DA V3 Pro: {self.level}%"
        if self.charging:
            s += " - đang sạc"
        if self.stale:
            s += f" (lần cuối {time.strftime('%H:%M', time.localtime(self.last_ok))})"
        return s

    def logi_texts(self):
        out = []
        for m in self.logi.values():
            s = f"Logitech {m['name']}" if not m["name"].lower().startswith("logi") else m["name"]
            if m["pct"] is None:
                s += ": chưa đọc được pin"
            else:
                s += f": {m['pct']}%"
                if m["approx"]:
                    s += " (ước lượng)"
                if m["charging"]:
                    s += " - đang sạc"
            if time.time() - m["seen"] > POLL_SECONDS * 1.5:
                s += f" (lần cuối {time.strftime('%H:%M', time.localtime(m['seen']))})"
            out.append(s)
        return out

    def pad_text(self):
        if not self.pad:
            return "Tay cầm: không thấy"
        if self.pad["pct"] is None:
            return "Tay cầm Pro Controller: chưa đọc được pin"
        s = f"Tay cầm Pro Controller: ~{self.pad['pct']}% (ước lượng theo 4 mức)"
        if self.pad["charging"]:
            s += " - đang sạc"
        return s

    def keyboard_text(self):
        kb = self.keyboard or {}
        if "day" in kb:
            where = "cắm dây"
        elif "dongle" in kb:
            where = "qua dongle 2.4G"
        else:
            return "Bàn phím: không thấy"
        return f"Bàn phím GMK87-L ({where}): chưa đọc được pin"

    def quit(self):
        self.stop.set()
        self.wake.set()
        self.widget.close()
        try:
            self.icon.stop()
        except Exception:
            pass

    def notify(self, message):
        """Hien icon khay thoang qua de phat thong bao, roi an lai."""
        try:
            self.icon.visible = True
            self.icon.notify(message, APP_TITLE)
            threading.Timer(12, lambda: setattr(self.icon, "visible", False)).start()
        except Exception:
            pass

    def refresh(self):
        result = None
        try:
            result = read_battery()
        except Exception:
            result = None

        if result:
            self.level, self.charging, self.pid = result
            self.last_ok = time.time()
            self.stale = False
        else:
            self.stale = self.level is not None

        self.refresh_logitech()

        try:
            self.keyboard = detect_keyboard()
        except Exception:
            self.keyboard = {}

        try:
            self.pad = read_gamepad()
        except Exception:
            self.pad = None

        segments = []
        if self.razer_visible():  # chi hien chuot dang nhan duoc
            segments.append((
                "mouse",
                "--" if self.level is None else f"{self.level}%",
                display_color(self.level, self.charging),
                150 if self.stale else 255,
                self.level,
            ))
        now = time.time()
        for m in self.logi.values():
            p = m["pct"]
            segments.append((
                logi_glyph(m["name"]),
                "--" if p is None else f"{p}%",
                display_color(p, m["charging"]),
                150 if now - m["seen"] > POLL_SECONDS * 1.5 else 255,
                p,
            ))
        if self.pad:  # chi hien khi tay cam dang ket noi
            p = self.pad["pct"]
            segments.append((
                "pad",
                "--" if p is None else f"{p}%",
                display_color(p, self.pad["charging"]),
                255,
                p,
            ))
        if not segments:  # khong co thiet bi nao: van giu 1 o '--' de con cho bam chuot phai
            segments.append(("lmouse", "--", display_color(None, False), 255, None))
        self.widget.update(segments)
        self.check_pad_low()
        if result:
            self.check_low()
        self.check_logi_low()

    def refresh_logitech(self):
        try:
            mice = read_logitech_mice()
        except Exception:
            mice = []
        now = time.time()
        for m in mice:
            old = self.logi.get(m["key"])
            if m["pct"] is None and old and old["pct"] is not None:
                m = dict(m, pct=old["pct"], charging=old["charging"], approx=old["approx"])
            self.logi[m["key"]] = dict(m, seen=now)
        for k in [k for k, m in self.logi.items() if now - m["seen"] > MOUSE_KEEP_SECONDS]:
            del self.logi[k]

    def check_logi_low(self):
        now = time.time()
        for k, m in self.logi.items():
            p = m["pct"]
            if p is None or now - m["seen"] > POLL_SECONDS * 1.5:
                continue
            warned = self.logi_warned.setdefault(k, set())
            if m["charging"]:
                warned.clear()
                continue
            for th in LOW_THRESHOLDS:
                if p <= th and th not in warned:
                    warned.update(t for t in LOW_THRESHOLDS if t >= th)
                    self.notify(f"Pin chuột {m['name']} còn {'~' if m['approx'] else ''}{p}%. Cắm sạc nhé!")
                    break
            self.logi_warned[k] = {t for t in warned if p <= t + 5}

    def check_pad_low(self):
        p = self.pad
        if not p or p["pct"] is None or p["charging"] or p["pct"] > 25:
            if not p or (p["pct"] or 0) > 25 or p["charging"]:
                self.pad_warned = False
            return
        if not self.pad_warned:
            self.pad_warned = True
            self.notify("Pin tay cầm sắp hết (mức thấp). Cắm sạc nhé!")

    def check_low(self):
        if self.charging:
            self.warned.clear()
            return
        for th in LOW_THRESHOLDS:
            if self.level <= th and th not in self.warned:
                self.warned.update(t for t in LOW_THRESHOLDS if t >= th)
                self.notify(f"Pin chuột còn {self.level}%. Cắm sạc nhé!")
                break
        # pin tang lai (vua sac xong) thi cho phep canh bao lai
        self.warned = {t for t in self.warned if self.level <= t + 5}

    def run_diag(self):
        """Ghi chan doan chuot Logitech ra Desktop\\logi-diag.txt roi mo bang Notepad."""
        try:
            path = logi_diag.run(logi_diag.default_output_path(), APP_VERSION)
            self.notify(f"Đã lưu chẩn đoán: {path}")
            os.startfile(path)
        except Exception as e:
            self.notify(f"Không ghi được chẩn đoán: {e}")

    def first_run_hint(self):
        """Lan chay dau: bao widget o dau va cach bat tu khoi dong (chi 1 lan)."""
        flag = os.path.join(DATA_DIR, "first_run_done")
        if os.path.exists(flag) or autostart_enabled():
            return
        self.notify("Widget pin đã chạy trên thanh taskbar. Chuột phải vào widget để bật "
                    "\"Khởi động cùng Windows\" hoặc thoát.")
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            open(flag, "w").close()
        except OSError:
            pass

    def run(self):
        self.widget.start()
        self.icon.run_detached(setup=lambda icon: None)  # icon khay giu o trang thai an
        first = True
        while not self.stop.is_set():
            if self.pending_diag:
                self.pending_diag = False
                self.run_diag()
            self.refresh()
            if first:
                first = False
                self.first_run_hint()
            self.wake.wait(POLL_SECONDS)
            self.wake.clear()


def _single_instance():
    ctypes.windll.kernel32.CreateMutexW(None, False, "Global\\" + APP_NAME + "_mutex")
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


if __name__ == "__main__":
    if "--version" in sys.argv:
        print(APP_NAME, APP_VERSION)
        sys.exit(0)
    if "--diag" in sys.argv:  # chan doan Logitech, khong can mo widget
        out = logi_diag.run(logi_diag.default_output_path(), APP_VERSION)
        try:
            os.startfile(out)
        except OSError:
            pass
        sys.exit(0)
    if "--once" in sys.argv:
        print("razer:", read_battery())
        print("logitech:", read_logitech_mice())
        sys.exit(0)
    if not _single_instance():
        sys.exit(0)
    App().run()
