"""Doc pin chuot Logitech qua giao thuc HID++ 2.0.

Ho tro chuot noi qua receiver (Unifying, Bolt, Lightspeed: chi so thiet bi 1..6),
cam day hoac Bluetooth (chi so 0xFF). Pin lay theo feature dau tien chuot co:
  0x1004 UNIFIED_BATTERY  -> % truc tiep (chuot doi moi)
  0x1000 BATTERY_STATUS   -> % theo muc
  0x1001 BATTERY_VOLTAGE  -> dien ap (mV), quy ra % theo duong xa pin Li-ion (uoc luong)
Chi gui lenh doc (getFeature / getName / getType / get battery), khong doi cau hinh chuot.
"""

import time

import hid

LOGI_VID = 0x046D
SWID = 0x0A  # "software id" cua app, de phan biet tra loi cua minh voi cua G HUB / Options+

F_NAME_TYPE = 0x0005
F_BATTERY_STATUS, F_BATTERY_VOLTAGE, F_UNIFIED_BATTERY = 0x1000, 0x1001, 0x1004

# Loai thiet bi (feature 0x0005, ham getDeviceType): 3 chuot, 4 trackpad, 5 trackball
POINTER_TYPES = {3, 4, 5}

# Dien ap -> % (pin Li-ion 1 cell), giong bang Solaar dung cho chuot Lightspeed
_VOLTAGE_CURVE = [
    (4186, 100), (4067, 90), (3989, 80), (3922, 70), (3859, 60), (3811, 50),
    (3778, 40), (3751, 30), (3717, 20), (3671, 10), (3646, 5), (3579, 2), (3500, 0),
]

REPLY_TIMEOUT = 0.35  # giay cho moi lenh; chuot dang ngu se het thoi gian -> bo qua


def voltage_to_pct(mv):
    if mv >= _VOLTAGE_CURVE[0][0]:
        return 100
    for (v_hi, p_hi), (v_lo, p_lo) in zip(_VOLTAGE_CURVE, _VOLTAGE_CURVE[1:]):
        if v_lo <= mv <= v_hi:
            return round(p_lo + (p_hi - p_lo) * (mv - v_lo) / (v_hi - v_lo))
    return 0


def _level_flags_to_pct(flags):
    """UNIFIED_BATTERY khi chuot chi bao muc: 8 day, 4 tot, 2 thap, 1 nguy hiem."""
    if flags & 8:
        return 100
    if flags & 4:
        return 60
    if flags & 2:
        return 20
    if flags & 1:
        return 5
    return None


class _Channel:
    """Mot receiver/thiet bi: mo ca kenh HID++ dai (0x11) va ngan (0x10).
    Loi 'thiet bi khong ket noi' cua receiver tra ve qua kenh ngan, nen can nghe ca hai."""

    def __init__(self, paths):
        self.devs = []
        for p in paths:
            d = hid.device()
            try:
                d.open_path(p)
                d.set_nonblocking(True)
                self.devs.append(d)
            except OSError:
                pass

    def close(self):
        for d in self.devs:
            try:
                d.close()
            except Exception:
                pass

    def _drain(self):
        for d in self.devs:
            try:
                while d.read(64):
                    pass
            except OSError:
                pass

    def request(self, idx, feat_index, func, params=b""):
        """Gui 1 lenh HID++ 2.0 (bao cao dai). Tra ve phan tham so cua cau tra loi, hoac None."""
        fn = ((func & 0x0F) << 4) | SWID
        pkt = (bytes([0x11, idx, feat_index, fn]) + bytes(params)).ljust(20, b"\x00")
        self._drain()
        sent = False
        for d in self.devs:
            try:
                if d.write(pkt) > 0:
                    sent = True
                    break
            except OSError:
                continue
        if not sent:
            return None
        end = time.time() + REPLY_TIMEOUT
        while time.time() < end:
            for d in self.devs:
                try:
                    r = d.read(64)
                except OSError:
                    r = None
                if not r or len(r) < 4 or r[1] != idx:
                    continue
                if r[2] == 0x8F and r[3] == feat_index:          # loi HID++ 1.0 (vd chuot khong ket noi)
                    return None
                if r[2] == 0xFF and r[3] == feat_index and r[4] == fn:  # loi HID++ 2.0
                    return None
                if r[2] == feat_index and r[3] == fn:
                    return bytes(r[4:])
            time.sleep(0.004)
        return None

    def feature_index(self, idx, feature_id):
        r = self.request(idx, 0x00, 0, bytes([feature_id >> 8, feature_id & 0xFF]))
        if r is None:
            return None
        return r[0] or None  # 0 = khong ho tro


def _read_name_type(ch, idx):
    fi = ch.feature_index(idx, F_NAME_TYPE)
    if not fi:
        return None, None
    dtype = None
    r = ch.request(idx, fi, 2)
    if r is not None:
        dtype = r[0]
    name = None
    r = ch.request(idx, fi, 0)
    if r is not None and 0 < r[0] <= 64:
        n, buf = r[0], b""
        while len(buf) < n:
            part = ch.request(idx, fi, 1, bytes([len(buf)]))
            if not part:
                break
            buf += part[: n - len(buf)]
        name = buf.rstrip(b"\x00").decode("utf-8", "replace").strip() or None
    return name, dtype


def _read_battery(ch, idx):
    """-> (pct, charging, approx) hoac None."""
    fi = ch.feature_index(idx, F_UNIFIED_BATTERY)
    if fi:
        r = ch.request(idx, fi, 1)  # get_status
        if r is not None:
            pct = r[0] or _level_flags_to_pct(r[1])
            return pct, r[2] in (1, 2, 3), r[0] == 0
    fi = ch.feature_index(idx, F_BATTERY_STATUS)
    if fi:
        r = ch.request(idx, fi, 0)  # GetBatteryLevelStatus
        if r is not None and r[0]:
            return r[0], r[2] in (1, 2, 3, 4), False
    fi = ch.feature_index(idx, F_BATTERY_VOLTAGE)
    if fi:
        r = ch.request(idx, fi, 0)  # GetBatteryInfo
        if r is not None:
            mv = (r[0] << 8) | r[1]
            if mv:
                return voltage_to_pct(mv), bool(r[2] & 0x80), True
    return None


def _groups():
    """Gom cac collection HID++ (ngan + dai) theo tung thiet bi vat ly."""
    groups = {}
    for d in hid.enumerate(LOGI_VID):
        if (d["usage_page"], d["usage"]) not in ((0xFF00, 0x0001), (0xFF00, 0x0002),
                                                 (0xFF43, 0x0201), (0xFF43, 0x0202)):
            continue
        key = (d["product_id"], d["interface_number"], d["serial_number"] or "")
        g = groups.setdefault(key, {"paths": [], "product": d["product_string"] or "",
                                    "pid": d["product_id"]})
        if d["path"] not in g["paths"]:
            g["paths"].append(d["path"])
    return groups


def read_logitech_mice():
    """Danh sach chuot Logitech dang ket noi:
    [{'key', 'name', 'pct' (0-100 hoac None), 'charging', 'approx'}]."""
    found = []
    for key, g in _groups().items():
        receiver = "receiver" in g["product"].lower()
        indices = range(1, 7) if receiver else (0xFF,)
        ch = _Channel(g["paths"])
        try:
            for idx in indices:
                # ping (Root.getProtocolVersion): khong tra loi = khong co thiet bi o vi tri nay / dang ngu
                if ch.request(idx, 0x00, 1, b"\x00\x00\xaa") is None:
                    continue
                name, dtype = _read_name_type(ch, idx)
                if dtype is not None and dtype not in POINTER_TYPES:
                    continue  # ban phim, tai nghe...
                bat = _read_battery(ch, idx)
                if bat is None and dtype is None:
                    continue
                pct, charging, approx = bat if bat else (None, False, False)
                found.append({
                    "key": f"{g['pid']:04x}:{key[1]}:{key[2]}:{idx}",
                    "name": name or (g["product"] if not receiver else "Logitech"),
                    "pct": pct,
                    "charging": charging,
                    "approx": approx,
                })
        finally:
            ch.close()
    return found


if __name__ == "__main__":
    for m in read_logitech_mice():
        print(m)
