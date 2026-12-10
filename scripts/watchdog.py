"""Chống treo / thiếu RAM cho các script crawl dài (crawl_fb, enrich_fb, shot_posts, fbg_search).

Bài học 10/12/2026: commit memory của cả máy gần chạm trần (45,4/49,8 GB, do Chrome nhiều dự án +
Playwright MCP + dev server). Playwright gặp MemoryError trong event listener thì vòng lặp chính treo
vĩnh viễn (process vẫn sống, không in gì), hàng đợi kẹt 2,5 giờ.

Cách dùng trong script:
    import watchdog; watchdog.start()     # đầu chương trình
    watchdog.beat()                       # sau mỗi bài/mục xử lý xong
- Không có beat() trong STALL_MIN phút → in lý do và os._exit(124) (dữ liệu đã flush theo từng dòng).
- beat() thấy commit còn trống < MIN_COMMIT_GB → thoát mã 75 để hàng đợi chờ RAM rồi chạy lại (script resume được).
"""
import ctypes, os, sys, threading, time

STALL_MIN = float(os.environ.get("WD_STALL_MIN", "12"))
MIN_COMMIT_GB = float(os.environ.get("WD_MIN_COMMIT_GB", "1.5"))
_last = [time.time()]


class _MS(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def mem_gb():
    """(RAM trống, commit còn trống) tính bằng GB; (99, 99) nếu không đọc được."""
    try:
        m = _MS(); m.dwLength = ctypes.sizeof(_MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullAvailPhys / 2**30, m.ullAvailPageFile / 2**30
    except Exception:
        return 99.0, 99.0


def beat():
    _last[0] = time.time()
    phys, commit = mem_gb()
    if commit < MIN_COMMIT_GB:
        print(f"WATCHDOG: commit con {commit:.1f} GB (RAM trong {phys:.1f} GB) < {MIN_COMMIT_GB} GB, thoat 75 de hang doi cho RAM", flush=True)
        sys.stdout.flush()
        os._exit(75)


def _loop():
    while True:
        time.sleep(30)
        idle = (time.time() - _last[0]) / 60
        if idle > STALL_MIN:
            phys, commit = mem_gb()
            print(f"WATCHDOG: {idle:.0f} phut khong tien trien (RAM trong {phys:.1f} GB, commit {commit:.1f} GB), thoat 124", flush=True)
            os._exit(124)


def start():
    threading.Thread(target=_loop, daemon=True).start()
    beat()
