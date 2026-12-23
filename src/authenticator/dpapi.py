"""Encrypt data so that only the current Windows user can decrypt it (DPAPI)."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

_UI_FORBIDDEN = 0x1


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


_crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_kernel32.LocalFree.restype = ctypes.c_void_p

# CryptProtectData and CryptUnprotectData take the same shape of arguments.
for _function in (_crypt32.CryptProtectData, _crypt32.CryptUnprotectData):
    _function.argtypes = [
        ctypes.POINTER(_Blob),  # input
        ctypes.c_void_p,  # description
        ctypes.c_void_p,  # extra entropy
        ctypes.c_void_p,  # reserved
        ctypes.c_void_p,  # prompt
        wintypes.DWORD,  # flags
        ctypes.POINTER(_Blob),  # output
    ]
    _function.restype = wintypes.BOOL


def protect(data: bytes) -> bytes:
    return _call(_crypt32.CryptProtectData, data)


def unprotect(data: bytes) -> bytes:
    """Reverse protect(). Raises OSError for damaged data or another user's data."""
    return _call(_crypt32.CryptUnprotectData, data)


def _call(function, data: bytes) -> bytes:
    buffer = ctypes.create_string_buffer(data, len(data))
    source = _Blob(len(data), ctypes.addressof(buffer))
    result = _Blob()
    if not function(
        ctypes.byref(source), None, None, None, None, _UI_FORBIDDEN, ctypes.byref(result)
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        _kernel32.LocalFree(result.data)
