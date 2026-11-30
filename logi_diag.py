"""Chan doan doc pin chuot Logitech (HID++). Chi gui lenh doc, khong doi cau hinh chuot.

Chay tren may co chuot Logitech: in ra cac thiet bi Logitech, tung lenh HID++ gui di / nhan ve,
va ket qua pin app tinh duoc. Luu toan bo vao logi-diag.txt canh file .exe (hoac canh script).
"""

import datetime
import os
import platform
import sys
import time

import hid

import logitech_hidpp as L

LINES = []


def log(*parts):
    line = " ".join(str(p) for p in parts)
    print(line)
    LINES.append(line)


def hexs(b):
    return " ".join(f"{x:02x}" for x in b) if b is not None else "None (khong tra loi / loi)"


_orig_request = L._Channel.request


def _logged_request(self, idx, feat_index, func, params=b""):
    r = _orig_request(self, idx, feat_index, func, params)
    log(f"    -> dev 0x{idx:02x} feat#{feat_index} fn{func} params[{hexs(bytes(params)[:4])}]  <= {hexs(r[:8] if r else r)}")
    return r


def main():
    log("=== Logitech battery diag", datetime.datetime.now().isoformat(timespec="seconds"))
    log("Windows:", platform.platform(), "| python", platform.python_version())
    log("")
    log("[1] Cac collection HID cua Logitech (VID 046d):")
    devs = hid.enumerate(L.LOGI_VID)
    if not devs:
        log("  (khong thay thiet bi Logitech nao - receiver/chuot chua cam hoac chua bat?)")
    for d in devs:
        log(f"  pid={d['product_id']:04x} if={d['interface_number']} usage={d['usage_page']:04x}:{d['usage']:04x}"
            f" product={d['product_string']!r} serial={d['serial_number']!r}")
    log("")
    log("[2] Nhom HID++ (kenh ngan + dai) se thu:")
    groups = L._groups()
    for key, g in groups.items():
        log(f"  {key} product={g['product']!r} paths={len(g['paths'])}")
    log("")
    log("[3] Hoi tung thiet bi (ping, ten, loai, feature pin, gia tri pin):")
    L._Channel.request = _logged_request
    L.REPLY_TIMEOUT = 0.6
    for key, g in groups.items():
        receiver = "receiver" in g["product"].lower()
        indices = range(1, 7) if receiver else (0xFF,)
        log(f"  -- {g['product']!r} ({'receiver, thu vi tri 1..6' if receiver else 'truc tiep, vi tri 0xff'})")
        ch = L._Channel(g["paths"])
        log(f"     mo duoc {len(ch.devs)}/{len(g['paths'])} kenh")
        try:
            for idx in indices:
                log(f"   * vi tri 0x{idx:02x}: ping")
                if ch.request(idx, 0x00, 1, b"\x00\x00\xaa") is None:
                    continue
                name, dtype = L._read_name_type(ch, idx)
                log(f"     ten={name!r} loai={dtype} (3=chuot, 4=trackpad, 5=trackball, 0=ban phim)")
                # chi cac ham doc: 0x1004 fn0 getCapabilities / fn1 getStatus, 0x1000 fn0 level / fn1
                # capability, 0x1001 fn0 getBatteryInfo, 0x1F20 fn0 getAdcMeasurement
                for fid, fname, funcs in ((L.F_UNIFIED_BATTERY, "UNIFIED_BATTERY 0x1004", (0, 1)),
                                          (L.F_BATTERY_STATUS, "BATTERY_STATUS 0x1000", (0, 1)),
                                          (L.F_BATTERY_VOLTAGE, "BATTERY_VOLTAGE 0x1001", (0,)),
                                          (0x1F20, "ADC_MEASUREMENT 0x1F20", (0,))):
                    fi = ch.feature_index(idx, fid)
                    log(f"     feature {fname}: index={fi}")
                    if fi:
                        for func in funcs:
                            ch.request(idx, fi, func)
                bat = L._read_battery(ch, idx)
                log(f"     => app tinh ra: {bat}  (pct, dang_sac, uoc_luong)")
        finally:
            ch.close()
    log("")
    L._Channel.request = _orig_request
    L.REPLY_TIMEOUT = 0.35
    log("[4] Ket qua giong widget dang dung:")
    for m in L.read_logitech_mice():
        log("  ", m)
    log("=== het")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # van luu file de gui lai
        import traceback
        log("LOI:", repr(e))
        log(traceback.format_exc())
    base = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
    out = os.path.join(base, "logi-diag.txt")
    try:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write("\n".join(LINES) + "\n")
        print(f"\nDa luu: {out}")
    except OSError:
        out = os.path.join(os.path.expanduser("~"), "Desktop", "logi-diag.txt")
        with open(out, "w", encoding="utf-8") as fh:
            fh.write("\n".join(LINES) + "\n")
        print(f"\nDa luu: {out}")
    if getattr(sys, "frozen", False):
        input("Gui file nay cho nguoi ho tro. Nhan Enter de dong...")
