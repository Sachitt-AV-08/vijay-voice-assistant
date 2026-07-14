"""Windows system tray icon + global hotkey via pure ctypes.
Falls back gracefully on non-Windows platforms.
"""

import sys
import atexit

if sys.platform != "win32":
    class WindowsTray:
        def __init__(self, hwnd, tooltip="VIJAY", on_show=None, on_hide=None):
            self._created = False
        def create(self):
            print("[tray] system tray not available on this platform")
            self._created = False
        def destroy(self):
            pass
        def set_tooltip(self, text):
            pass
    globals()["WindowsTray"] = WindowsTray
else:
    import ctypes
    from ctypes import wintypes

    WM_DESTROY   = 0x0002
    WM_HOTKEY    = 0x0312
    WM_APP       = 0x8000
    WMT_VIJAY    = WM_APP + 100

    NIM_ADD    = 0
    NIM_DELETE = 2
    NIM_MODIFY = 1
    NIF_MESSAGE = 0x01
    NIF_ICON    = 0x02
    NIF_TIP     = 0x04

    MOD_ALT      = 0x0001
    MOD_CONTROL  = 0x0002
    MOD_NOREPEAT = 0x4000
    VK_V = 0x56

    if ctypes.sizeof(ctypes.c_void_p) == 8:
        _WPARAM = ctypes.c_ulonglong
        _LPARAM = ctypes.c_longlong
        _LRESULT = ctypes.c_longlong
    else:
        _WPARAM = ctypes.c_uint
        _LPARAM = ctypes.c_long
        _LRESULT = ctypes.c_long

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("hWnd", wintypes.HWND),
            ("uID", wintypes.UINT),
            ("uFlags", wintypes.UINT),
            ("uCallbackMessage", wintypes.UINT),
            ("hIcon", wintypes.HANDLE),
            ("szTip", wintypes.WCHAR * 128),
            ("dwState", wintypes.DWORD),
            ("dwStateMask", wintypes.DWORD),
            ("szInfo", wintypes.WCHAR * 256),
            ("uVersion", wintypes.UINT),
            ("szInfoTitle", wintypes.WCHAR * 64),
            ("dwInfoFlags", wintypes.DWORD),
            ("guidItem", ctypes.c_ubyte * 16),
            ("hBalloonIcon", wintypes.HANDLE),
        ]

    class MSG(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND),
            ("message", wintypes.UINT),
            ("wParam", _WPARAM),
            ("lParam", _LPARAM),
            ("time", wintypes.DWORD),
            ("pt", wintypes.POINT),
        ]

    WNDPROC = ctypes.WINFUNCTYPE(_LRESULT,
                                 wintypes.HWND, wintypes.UINT,
                                 _WPARAM, _LPARAM)

    shell32 = ctypes.windll.shell32
    user32  = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    GWL_WNDPROC = -4
    WM_WINDOWPOSCHANGED = 0x0047
    SWP_SHOWWINDOW = 0x0040
    SWP_HIDEWINDOW = 0x0080

    class WindowsTray:
        def __init__(self, hwnd, tooltip="VIJAY", on_show=None, on_hide=None):
            self.hwnd = hwnd
            self.tooltip = tooltip[:127]
            self.on_show = on_show
            self.on_hide = on_hide
            self._old_proc = None
            self._nid = None
            self._proc = None
            self._created = False
            atexit.register(self.destroy)

        def _wndproc(self, hwnd, msg, wparam, lparam):
            if msg == WMT_VIJAY:
                code = lparam & 0xFFFF
                if code in (0x0202, 0x0203):
                    if self.on_show: self.on_show()
                return 0
            if msg == WM_HOTKEY:
                if self.on_show: self.on_show()
                return 0
            if msg == WM_WINDOWPOSCHANGED:
                wp = ctypes.cast(lparam, ctypes.POINTER(ctypes.c_uint * 10)).contents
                flags = wp[4]
                if flags & SWP_HIDEWINDOW:
                    if self.on_hide: self.on_hide()
                elif flags & SWP_SHOWWINDOW:
                    if self.on_show: self.on_show()
            if self._old_proc:
                return user32.CallWindowProcW(self._old_proc, hwnd, msg, wparam, lparam)
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        def create(self):
            if self._created:
                return
            hinst = kernel32.GetModuleHandleW(None)
            self._proc = WNDPROC(self._wndproc)
            self._old_proc = user32.SetWindowLongPtrW(self.hwnd, GWL_WNDPROC,
                                                      ctypes.cast(self._proc, ctypes.c_void_p).value)
            if not self._old_proc:
                raise ctypes.WinError()

            user32.RegisterHotKey(self.hwnd, 1,
                                  MOD_ALT | MOD_CONTROL | MOD_NOREPEAT, VK_V)

            nid = NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.hWnd = self.hwnd
            nid.uID = 1
            nid.uFlags = NIF_MESSAGE | NIF_TIP | NIF_ICON
            nid.uCallbackMessage = WMT_VIJAY
            nid.szTip = self.tooltip
            nid.hIcon = user32.LoadIconW(None, 32512)
            self._nid = nid
            shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
            self._created = True

        def destroy(self):
            if self._nid:
                shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid))
                self._nid = None
            if self._old_proc and self.hwnd:
                user32.SetWindowLongPtrW(self.hwnd, GWL_WNDPROC, self._old_proc)
                self._old_proc = None
            user32.UnregisterHotKey(self.hwnd, 1)
            self._created = False

        def set_tooltip(self, text):
            self.tooltip = text[:127]
            if self._nid:
                self._nid.szTip = self.tooltip
                shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(self._nid))
