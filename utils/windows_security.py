"""Windows process integrity level detection for admin/elevation checks."""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

try:
    import win32api
    import win32con
    import win32process
except ImportError:
    win32api = None
    win32con = None
    win32process = None

SECURITY_MANDATORY_HIGH_RID = 0x00003000
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TOKEN_INTEGRITY_LEVEL = 25


class _SID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Sid", wintypes.LPVOID),
        ("Attributes", wintypes.DWORD),
    ]


class _TOKEN_MANDATORY_LABEL(ctypes.Structure):
    _fields_ = [("Label", _SID_AND_ATTRIBUTES)]


_advapi32 = ctypes.windll.advapi32
_kernel32 = ctypes.windll.kernel32

_advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
_advapi32.OpenProcessToken.restype = wintypes.BOOL
_advapi32.GetTokenInformation.argtypes = [
    wintypes.HANDLE, ctypes.c_uint, wintypes.LPVOID,
    wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
]
_advapi32.GetTokenInformation.restype = wintypes.BOOL
_advapi32.GetSidSubAuthorityCount.argtypes = [wintypes.LPVOID]
_advapi32.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
_advapi32.GetSidSubAuthority.argtypes = [wintypes.LPVOID, wintypes.DWORD]
_advapi32.GetSidSubAuthority.restype = ctypes.POINTER(wintypes.DWORD)
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL


def get_process_integrity_level(pid: int) -> int | None:
    if win32api is None:
        return None

    process_handle = None
    token_handle = wintypes.HANDLE()
    try:
        process_handle = win32api.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not _advapi32.OpenProcessToken(int(process_handle), TOKEN_QUERY, ctypes.byref(token_handle)):
            return None

        needed = wintypes.DWORD(0)
        _advapi32.GetTokenInformation(token_handle, TOKEN_INTEGRITY_LEVEL, None, 0, ctypes.byref(needed))
        if not needed.value:
            return None

        buf = ctypes.create_string_buffer(needed.value)
        if not _advapi32.GetTokenInformation(token_handle, TOKEN_INTEGRITY_LEVEL, buf, needed.value, ctypes.byref(needed)):
            return None

        label = ctypes.cast(buf, ctypes.POINTER(_TOKEN_MANDATORY_LABEL)).contents
        count_ptr = _advapi32.GetSidSubAuthorityCount(label.Label.Sid)
        if not count_ptr or count_ptr[0] < 1:
            return None

        rid_ptr = _advapi32.GetSidSubAuthority(label.Label.Sid, count_ptr[0] - 1)
        return int(rid_ptr[0]) if rid_ptr else None
    except Exception:
        return None
    finally:
        if token_handle.value:
            _kernel32.CloseHandle(token_handle)
        if process_handle is not None:
            win32api.CloseHandle(process_handle)


def get_current_process_integrity_level() -> int | None:
    return get_process_integrity_level(os.getpid())


def get_window_process_integrity_level(hwnd: int | None) -> int | None:
    if win32process is None or not hwnd:
        return None
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
    except Exception:
        return None
    return get_process_integrity_level(pid)


def is_integrity_level_elevated(level: int | None) -> bool | None:
    if level is None:
        return None
    return level >= SECURITY_MANDATORY_HIGH_RID
