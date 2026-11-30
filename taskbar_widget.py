"""Widget nho nam tren taskbar: hinh con chuot + so pin + dau %.

La cua so Win32 lop phu (layered, nen trong suot theo tung diem anh), click xuyen qua,
dat ngay ben trai khu vuc khay he thong. Chay trong thread rieng voi message loop rieng.
"""

import ctypes
import os
import threading
from ctypes import wintypes

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

WS_POPUP = 0x80000000
WS_EX_TOPMOST = 0x00000008
WM_LBUTTONUP = 0x0202
WM_LBUTTONDOWN = 0x0201
WM_MOUSEMOVE = 0x0200
WM_RBUTTONUP = 0x0205
MF_GRAYED, MF_CHECKED, MF_SEPARATOR = 0x1, 0x8, 0x800
TPM_RIGHTBUTTON, TPM_BOTTOMALIGN, TPM_RETURNCMD, TPM_TOPALIGN = 0x2, 0x20, 0x100, 0x0
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
HWND_TOPMOST = wintypes.HWND(-1)
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x1, 0x2, 0x10, 0x40
ULW_ALPHA = 0x2
WM_APP_UPDATE = 0x8000 + 1
WM_TIMER = 0x0113
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
TIMER_ID = 1
TIMER_MS = 400


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR),
    ]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_byte), ("BlendFlags", ctypes.c_byte),
                ("SourceConstantAlpha", ctypes.c_byte), ("AlphaFormat", ctypes.c_byte)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
user32.CreateWindowExW.restype = wintypes.HWND
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowExW.restype = wintypes.HWND
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
user32.MonitorFromWindow.restype = wintypes.HANDLE
user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, wintypes.LPVOID]
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.UpdateLayeredWindow.argtypes = [
    wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT), ctypes.POINTER(wintypes.SIZE),
    wintypes.HDC, ctypes.POINTER(wintypes.POINT), wintypes.COLORREF, ctypes.POINTER(BLENDFUNCTION),
    wintypes.DWORD]
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, wintypes.HWND, ctypes.c_void_p]
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.KillTimer.argtypes = [wintypes.HWND, ctypes.c_size_t]
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.SetCapture.argtypes = [wintypes.HWND]
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.restype = LRESULT
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT,
                                   ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
gdi32.CreateDIBSection.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]

BG_ALPHA = 2

_FONTS = ["segoeui.ttf", "arial.ttf"]  # chu thuong (khong dam) giong dong ho taskbar


def _font(px):
    for n in _FONTS:
        try:
            return ImageFont.truetype(n, px)
        except OSError:
            continue
    return ImageFont.load_default(size=px)


def _dpi_scale():
    try:
        return max(1.0, user32.GetDpiForSystem() / 96.0)
    except Exception:
        return 1.0


def _theme_text_color(value="SystemUsesLightTheme"):
    """Mau chu/vien theo giao dien: sang -> chu toi, toi -> chu trang.
    'SystemUsesLightTheme' = mau taskbar Windows; 'AppsUseLightTheme' = mau ung dung (Seelen UI theo cai nay)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            light = winreg.QueryValueEx(k, value)[0]
        return (45, 50, 50) if light else (240, 240, 240)
    except Exception:
        return (255, 255, 255)


def _fill_level(img, shape_box, radius, level, color, alpha):
    """To mau ben trong hinh bo goc theo muc pin (day len tu duoi)."""
    x0, y0, x1, y1 = shape_box
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(shape_box, radius=radius, fill=255)
    if level is None:
        return  # chua doc duoc: de ruot trong
    lvl = max(0.0, min(1.0, level / 100.0))
    top = y1 - (y1 - y0) * lvl
    cut = Image.new("L", img.size, 0)
    ImageDraw.Draw(cut).rectangle((0, int(top), img.size[0], img.size[1]), fill=255)
    from PIL import ImageChops
    mask = ImageChops.multiply(mask, cut)
    layer = Image.new("RGBA", img.size, tuple(color) + (alpha,))
    layer.putalpha(mask.point(lambda v: v * alpha // 255))
    img.alpha_composite(layer)


PAD_W = 1.20     # chieu rong tay cam / chieu cao o
LMOUSE_W = 0.70  # chieu rong chuot Logitech (hinh ve chung) / chieu cao


_PHOTOS = {}


def _photo(kind):
    """Anh that cua chuot, nhin tu tren, nen trong suot. Nap 1 lan.
    kind 'mouse' = Razer DeathAdder V3 Pro, 'g703' = Logitech G703 LIGHTSPEED."""
    if kind not in _PHOTOS:
        import base64
        import io
        if kind == "g703":
            from g703_asset import PNG_B64
        else:
            from da_v3_asset import PNG_B64
        _PHOTOS[kind] = Image.open(io.BytesIO(base64.b64decode("".join(PNG_B64)))).convert("RGBA")
    return _PHOTOS[kind]


def _paint(img, mask, color, alpha, at):
    layer = Image.new("RGBA", mask.size, tuple(color) + (0,))
    layer.putalpha(mask.point(lambda v: v * alpha // 255))
    img.alpha_composite(layer, at)


def _draw_glyph(img, d, kind, x0, y0, cell, ink, color, alpha, level):
    """Vien dam (ink) + khe ho mong + ruot to mau (color) day len theo muc pin. Tra ve chieu rong."""
    stroke = max(3, round(cell * 0.10))
    gap = max(2, round(cell * 0.055))
    ink_a = tuple(ink) + (alpha,)
    inset = stroke + gap
    if kind == "pad":
        w, h = int(cell * PAD_W), int(cell * 0.80)
        top = y0 + (cell - h) // 2
        r = int(h * 0.45)
        _fill_level(img, (x0 + inset, top + inset, x0 + w - inset, top + h - inset),
                    max(1, r - inset), level, color, alpha)
        d.rounded_rectangle((x0, top, x0 + w, top + h), radius=r, outline=ink_a, width=stroke)
        thin = max(2, round(stroke * 0.7))
        cx, cy, a = x0 + int(w * 0.29), top + h // 2, int(h * 0.17)
        d.line((cx - a, cy, cx + a, cy), fill=ink_a, width=thin)
        d.line((cx, cy - a, cx, cy + a), fill=ink_a, width=thin)
        rr = max(2, int(h * 0.07))
        for ox, oy in ((0.68, -0.12), (0.79, 0.10)):
            bx, by = x0 + int(w * ox), top + h // 2 + int(h * oy)
            d.ellipse((bx - rr, by - rr, bx + rr, by + rr), fill=ink_a)
        return w
    if kind == "lmouse":  # chuot Logitech: hinh chuot chung (vien + ruot theo % pin + con lan)
        w = int(cell * LMOUSE_W)
        r = int(w * 0.46)
        _fill_level(img, (x0 + inset, y0 + inset, x0 + w - inset, y0 + cell - inset),
                    max(1, r - inset), level, color, alpha)
        d.rounded_rectangle((x0, y0, x0 + w, y0 + cell), radius=r, outline=ink_a, width=stroke)
        cx = x0 + w // 2
        d.line((cx, y0 + stroke // 2, cx, y0 + int(cell * 0.32)), fill=ink_a,
               width=max(2, round(stroke * 0.65)))
        return w
    # con lai: anh that cua chuot ('mouse' = DA V3 Pro, 'g703' = G703), dau o tren
    src = _photo(kind)
    w = max(1, round(cell * src.width / src.height))
    photo = src.resize((w, cell), Image.LANCZOS)
    shape = photo.getchannel("A")
    if alpha < 255:
        photo.putalpha(shape.point(lambda v: v * alpha // 255))
    # vien sang/toi mong quanh than chuot de noi tren moi nen (chuot den tren thanh toi)
    r = max(2, round(cell * 0.045))
    pad_shape = Image.new("L", (w + 2 * r, cell + 2 * r), 0)
    pad_shape.paste(shape, (r, r))
    ring = ImageChops.subtract(pad_shape.filter(ImageFilter.MaxFilter(2 * r + 1)), pad_shape)
    _paint(img, ring.point(lambda v: v * 3 // 4), ink, alpha, (x0 - r, y0 - r))
    img.alpha_composite(photo, (x0, y0))
    if level is not None:  # phu mau tu duoi len cao bang % pin, giu bong do cua anh
        lvl = max(0.0, min(1.0, level / 100.0))
        top = int(cell - cell * lvl)
        if top < cell:
            lum = photo.convert("L")
            rgb = [lum.point(lambda v, c=c: max(0, min(255, int(c * (0.78 + 0.9 * v / 255))))) for c in color]
            tint = Image.merge("RGBA", (*rgb, shape.point(lambda v: v * 88 // 100 * alpha // 255)))
            cut = Image.new("L", (w, cell), 0)
            ImageDraw.Draw(cut).rectangle((0, top, w, cell), fill=255)
            tint.putalpha(ImageChops.multiply(tint.getchannel("A"), cut))
            img.alpha_composite(tint, (x0, y0))
    return w


def render(segments, scale=1.0, ink=None, cell_px=None, shadow=False):
    """Ve widget thanh anh RGBA nen trong suot. segments = [(kind, text, color, alpha[, level]), ...]
    kind: 'mouse' (anh DA V3 Pro) | 'g703' (anh G703) | 'lmouse' (chuot Logitech khac) | 'pad'. Moi segment = [hinh thiet bi co ruot theo muc pin][so%]. Ve 4x roi thu nho."""
    ss = 4
    ink = ink or _theme_text_color()
    cell = int(cell_px or round(24 * scale)) * ss   # chieu cao hinh thiet bi
    gap = int(cell * 0.22)
    seg_gap = int(cell * 0.6)
    f = _font(int(cell * 0.68))                 # chu so cao ~ nua hinh chuot, nhu anh mau
    probe = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    glyph_w = {"pad": int(cell * PAD_W), "lmouse": int(cell * LMOUSE_W)}
    items, total = [], 0
    for seg in segments:
        kind, text, color, alpha = seg[:4]
        level = seg[4] if len(seg) > 4 else None
        l, t, r, b = probe.textbbox((0, 0), text, font=f)
        gw = glyph_w.get(kind) or max(1, round(cell * _photo(kind).width / _photo(kind).height))
        items.append((kind, text, color, alpha, level, gw, l, t, r - l, b - t))
        total += gw + gap + (r - l)
    total += seg_gap * (len(items) - 1)
    pad = 2 * ss
    W = pad + total + pad
    H = cell + 2 * pad
    # nen gan nhu trong suot nhung alpha != 0, de chuot chuot-phai/trai bat duoc ca khung widget
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = pad
    for kind, text, color, alpha, level, gw, l, t, tw, th in items:
        _draw_glyph(img, d, kind, x, pad, cell, ink, color, alpha, level)
        d.text((x + gw + gap - l, (H - th) / 2 - t), text, font=f, fill=tuple(ink) + (alpha,))
        x += gw + gap + tw + seg_gap
    out = Image.new("RGBA", (W, H), (0, 0, 0, BG_ALPHA))
    if shadow:  # bong mo duoi chu/hinh, giong chu tren thanh menu Azr (doc duoc tren moi hinh nen)
        a = img.getchannel("A").filter(ImageFilter.GaussianBlur(ss * 1.2)).point(lambda v: v * 55 // 100)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh.putalpha(a)
        out.alpha_composite(sh, (0, ss))
    out.alpha_composite(img)
    return out.resize((W // ss, H // ss), Image.LANCZOS)


# Thanh tren cung cua cac app thay taskbar. Widget nam tren thanh, can phai, cach mep phai
# `offset` px (o 100% DPI); giu chuot trai keo ngang de chinh, vi tri luu rieng cho tung thanh.
#   ink: mau chu co dinh, hoac ten gia tri registry sang/toi de lay mau theo; shadow -> bong mo.
TOP_BARS = {
    "azr": {"cls": "AzrMenuBar", "title": None, "ink": (255, 255, 255), "shadow": True},
    "seelen": {"cls": "Tauri Window", "title": "Fancy Toolbar", "ink": "AppsUseLightTheme", "shadow": False},
}
BAR_DEFAULT_OFFSET = 280
_DATA_DIR = os.path.join(os.environ.get("APPDATA", "."), "RazerBatteryTray")


def _offset_file(bar):
    return os.path.join(_DATA_DIR, f"{bar}_offset.txt")


def _load_offset(bar):
    try:
        with open(_offset_file(bar), encoding="utf-8") as fh:
            return int(fh.read().strip())
    except Exception:
        return None


def _save_offset(bar, v):
    try:
        os.makedirs(_DATA_DIR, exist_ok=True)
        with open(_offset_file(bar), "w", encoding="utf-8") as fh:
            fh.write(str(int(v)))
    except Exception:
        pass


class TaskbarWidget:
    def __init__(self, menu_cb=None, command_cb=None, click_cb=None):
        """menu_cb() -> [(id, text, flags)] ; command_cb(id) ; click_cb() khi bam chuot trai."""
        self._menu_cb, self._command_cb, self._click_cb = menu_cb, command_cb, click_cb
        self._lock = threading.Lock()
        self._state = [("mouse", "--", (150, 150, 150), 255)]
        self._enabled = True
        self._hwnd = None
        self._img = None
        self._thread = None
        self._ready = threading.Event()
        self._seen = {}  # dem so message nhan duoc (debug)
        self._wndproc = WNDPROC(self._proc)
        self._scale = 1.0
        self._mode = None          # ten thanh trong TOP_BARS ('azr', 'seelen') | 'taskbar' | 'float'
        self._bar_off = {name: _load_offset(name) for name in TOP_BARS}
        self._drag = None          # [x_bat_dau, offset_bat_dau, dang_keo]

    # ---- public (goi tu thread khac)
    def start(self):
        self._thread = threading.Thread(target=self._run, name="taskbar-widget", daemon=True)
        self._thread.start()
        self._ready.wait(5)

    def update(self, segments):
        """segments = [(kind, text, color, alpha), ...] voi kind 'mouse' hoac 'pad'."""
        with self._lock:
            self._state = list(segments)
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_APP_UPDATE, 0, 0)

    def set_enabled(self, enabled):
        self._enabled = bool(enabled)
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_APP_UPDATE, 0, 0)

    @property
    def enabled(self):
        return self._enabled

    def close(self):
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_CLOSE, 0, 0)

    # ---- trong thread cua so
    def _proc(self, hwnd, msg, wp, lp):
        self._seen[msg] = self._seen.get(msg, 0) + 1
        if msg == WM_APP_UPDATE:
            self._redraw()
            return 0
        if msg == WM_TIMER:
            self._place()
            return 0
        if msg == WM_LBUTTONDOWN:
            if self._mode in TOP_BARS:
                pt = wintypes.POINT()
                user32.GetCursorPos(ctypes.byref(pt))
                self._drag = [pt.x, self._current_bar_offset(), False]
                user32.SetCapture(hwnd)
            return 0
        if msg == WM_MOUSEMOVE:
            if self._drag:
                pt = wintypes.POINT()
                user32.GetCursorPos(ctypes.byref(pt))
                dx = pt.x - self._drag[0]
                if abs(dx) > 3:
                    self._drag[2] = True
                if self._drag[2]:
                    self._bar_off[self._mode] = max(0, self._drag[1] - dx)
                    self._place()
            return 0
        if msg == WM_LBUTTONUP:
            dragged = False
            if self._drag:
                user32.ReleaseCapture()
                dragged = self._drag[2]
                self._drag = None
                if dragged and self._mode in TOP_BARS:
                    _save_offset(self._mode, self._current_bar_offset())
            if not dragged and self._click_cb:
                threading.Thread(target=self._click_cb, daemon=True).start()
            return 0
        if msg == WM_RBUTTONUP:
            self._show_menu(hwnd)
            return 0
        if msg == WM_CLOSE:
            user32.KillTimer(hwnd, TIMER_ID)
            user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def _show_menu(self, hwnd):
        if not self._menu_cb:
            return
        items = self._menu_cb()
        menu = user32.CreatePopupMenu()
        for item_id, text, flags in items:
            if flags & MF_SEPARATOR:
                user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            else:
                user32.AppendMenuW(menu, flags, item_id, text)
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(hwnd)  # bat buoc de menu tu dong dong khi bam ra ngoai
        align = TPM_TOPALIGN if self._mode in TOP_BARS else TPM_BOTTOMALIGN  # thanh o tren cung
        cmd = user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | align | TPM_RETURNCMD,
                                    pt.x, pt.y, 0, hwnd, None)
        user32.PostMessageW(hwnd, 0, 0, 0)  # WM_NULL
        user32.DestroyMenu(menu)
        if cmd and self._command_cb:
            threading.Thread(target=self._command_cb, args=(cmd,), daemon=True).start()

    def _run(self):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                user32.SetProcessDPIAware()
            except Exception:
                pass
        self._scale = _dpi_scale()
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = hinst
        wc.lpszClassName = "RazerBatteryTaskbarWidget"
        user32.RegisterClassW(ctypes.byref(wc))
        self._hwnd = user32.CreateWindowExW(
            WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
            wc.lpszClassName, "RazerBatteryWidget", WS_POPUP, 0, 0, 10, 10, None, None, hinst, None)
        self._ready.set()
        if not self._hwnd:
            return
        self._redraw()
        user32.SetTimer(self._hwnd, TIMER_ID, TIMER_MS, None)
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _redraw(self):
        with self._lock:
            segments = list(self._state)
        self._mode = self._detect_mode()
        bar = self._bar_rect(self._mode) if self._mode in TOP_BARS else None
        if bar:
            cfg = TOP_BARS[self._mode]
            bar_h = bar.bottom - bar.top
            ink = _theme_text_color(cfg["ink"]) if isinstance(cfg["ink"], str) else cfg["ink"]
            self._img = render(segments, ink=ink, cell_px=round(bar_h * 0.56), shadow=cfg["shadow"])
        else:
            self._img = render(segments, self._scale)
        self._push()
        self._place()

    def _push(self):
        img = self._img
        w, h = img.size
        r, g, b, a = img.convert("RGBa").split()  # premultiplied alpha
        raw = Image.merge("RGBA", (b, g, r, a)).tobytes()  # BGRA

        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth, bmi.biHeight = w, -h  # top-down
        bmi.biPlanes, bmi.biBitCount, bmi.biCompression = 1, 32, 0
        screen = user32.GetDC(None)
        mem = gdi32.CreateCompatibleDC(screen)
        bits = ctypes.c_void_p()
        hbmp = gdi32.CreateDIBSection(mem, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        ctypes.memmove(bits, raw, len(raw))
        old = gdi32.SelectObject(mem, hbmp)

        rect = self._target_rect(w, h)
        dst = wintypes.POINT(rect[0], rect[1])
        size = wintypes.SIZE(w, h)
        src = wintypes.POINT(0, 0)
        blend = BLENDFUNCTION(0, 0, 255, 1)  # AC_SRC_OVER, AC_SRC_ALPHA
        user32.UpdateLayeredWindow(self._hwnd, screen, ctypes.byref(dst), ctypes.byref(size),
                                   mem, ctypes.byref(src), 0, ctypes.byref(blend), ULW_ALPHA)
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(None, screen)

    @staticmethod
    def _visible_rect(hwnd):
        """Khung cua so neu dang hien va nam trong man hinh (taskbar bi Azr day ra ngoai -> None)."""
        if not hwnd or not user32.IsWindowVisible(hwnd):
            return None
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        if r.right <= r.left or r.bottom <= r.top:
            return None
        vy = user32.GetSystemMetrics(77)        # SM_YVIRTUALSCREEN
        vh = user32.GetSystemMetrics(79)        # SM_CYVIRTUALSCREEN
        if vh and (r.top >= vy + vh - 4 or r.bottom <= vy + 4):
            return None
        return r

    def _bar_rect(self, name):
        cfg = TOP_BARS[name]
        return self._visible_rect(user32.FindWindowW(cfg["cls"], cfg["title"]))

    def _detect_mode(self):
        for name in TOP_BARS:
            if self._bar_rect(name):
                return name
        if self._visible_rect(user32.FindWindowW("Shell_TrayWnd", None)):
            return "taskbar"
        return "float"

    def _current_bar_offset(self):
        off = self._bar_off.get(self._mode)
        if off is not None:
            return off
        return round(BAR_DEFAULT_OFFSET * self._scale)

    def _target_rect(self, w, h):
        if self._mode in TOP_BARS:
            bar = self._bar_rect(self._mode)
            if bar:
                x = bar.right - self._current_bar_offset() - w
                x = max(bar.left, min(x, bar.right - w))
                return x, bar.top + ((bar.bottom - bar.top) - h) // 2
        if self._mode == "float":  # khong co taskbar lan thanh tren: goc duoi ben phai man hinh
            sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
            m = int(16 * self._scale)
            return sw - w - m, sh - h - m
        tray = user32.FindWindowW("Shell_TrayWnd", None)
        tr = wintypes.RECT()
        if tray:
            user32.GetWindowRect(tray, ctypes.byref(tr))
        else:
            tr.left, tr.top = 0, user32.GetSystemMetrics(1) - int(48 * self._scale)
            tr.right, tr.bottom = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        right_edge = tr.right - int(160 * self._scale)  # du phong neu khong tim thay khay
        notify = user32.FindWindowExW(tray, None, "TrayNotifyWnd", None) if tray else None
        if notify:
            nr = wintypes.RECT()
            user32.GetWindowRect(notify, ctypes.byref(nr))
            if nr.right > nr.left:
                right_edge = nr.left
        x = right_edge - w - int(6 * self._scale)
        y = tr.top + ((tr.bottom - tr.top) - h) // 2
        return x, y

    def _fullscreen_app_active(self):
        fg = user32.GetForegroundWindow()
        if not fg:
            return False
        buf = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(fg, buf, 64)
        # cua so nen/shell (ke ca cua so Tauri cua Seelen UI) khong tinh la app toan man hinh
        if buf.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                         "AzrMenuBar", "Tauri Window"):
            return False
        r = wintypes.RECT()
        user32.GetWindowRect(fg, ctypes.byref(r))
        mon = user32.MonitorFromWindow(fg, 2)  # MONITOR_DEFAULTTONEAREST
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        user32.GetMonitorInfoW(mon, ctypes.byref(mi))
        m = mi.rcMonitor
        return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom

    def _place(self):
        """Dinh ky: dat lai vi tri, giu widget o tren taskbar, an khi co app toan man hinh."""
        if not self._hwnd or self._img is None:
            return
        if not self._enabled or self._fullscreen_app_active():
            user32.ShowWindow(self._hwnd, SW_HIDE)
            return
        if not self._drag and self._detect_mode() != self._mode:
            self._redraw()  # vua doi Azr/Seelen/taskbar: ve lai cho hop voi thanh moi
            return
        w, h = self._img.size
        x, y = self._target_rect(w, h)
        user32.SetWindowPos(self._hwnd, HWND_TOPMOST, x, y, 0, 0,
                            SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW)
