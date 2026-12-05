# -*- coding: utf-8 -*-
"""Progreso en el boton de la barra de tareas de Windows (como qBittorrent o JDownloader).
Usa ITaskbarList3 por ctypes: sin dependencias. En cualquier otro sistema, o si algo falla,
no hace nada y el programa sigue igual."""
import sys, uuid, ctypes

_OK = sys.platform == 'win32'
NOPROGRESS, INDETERMINATE, NORMAL, ERROR, PAUSED = 0, 1, 2, 4, 8


class _GUID(ctypes.Structure):
    _fields_ = [('Data1', ctypes.c_uint32), ('Data2', ctypes.c_uint16), ('Data3', ctypes.c_uint16), ('Data4', ctypes.c_ubyte * 8)]


def _guid(s):
    return _GUID.from_buffer_copy(uuid.UUID(s).bytes_le)


class TaskbarProgress:
    def __init__(self, root):
        self.root = root; self.ptr = None; self.hwnd = None; self.failed = not _OK
        self._set_value = self._set_state = None; self._st = None; self._pct = None

    def _init(self):
        if self.ptr or self.failed:
            return not self.failed
        try:
            from ctypes import wintypes
            u32 = ctypes.windll.user32; u32.GetParent.restype = ctypes.c_void_p; u32.GetParent.argtypes = [ctypes.c_void_p]
            wid = self.root.winfo_id()
            self.hwnd = u32.GetParent(wid) or wid          # tkinter: la ventana real es la "madre" del widget raiz
            ole = ctypes.windll.ole32; ole.CoInitialize(None)
            ptr = ctypes.c_void_p()
            clsid = _guid('56FDF344-FD6D-11d0-958A-006097C9A090'); iid = _guid('EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF')
            hr = ole.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(ptr))
            if hr != 0 or not ptr.value:
                raise OSError(hr)
            vtbl = ctypes.cast(ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p)).contents, ctypes.POINTER(ctypes.c_void_p))
            ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[3])(ptr)      # HrInit
            self._set_value = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulonglong, ctypes.c_ulonglong)(vtbl[9])
            self._set_state = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)(vtbl[10])
            self.ptr = ptr
            return True
        except Exception:
            self.failed = True
            return False

    def state(self, flag):
        if self._st == flag or not self._init():
            return
        try:
            self._set_state(self.ptr, self.hwnd, flag); self._st = flag
        except Exception:
            self.failed = True

    def percent(self, pct):
        """barra normal (verde) con el porcentaje 0-100"""
        if not self._init():
            return
        try:
            pct = int(max(0, min(100, pct)))
            self.state(NORMAL)
            if self._pct != pct:
                self._set_value(self.ptr, self.hwnd, pct, 100); self._pct = pct
        except Exception:
            self.failed = True

    def resume(self): self.state(NORMAL)

    def working(self): self.state(INDETERMINATE)   # animacion sin porcentaje (arrancando)
    def paused(self): self.state(PAUSED)           # amarillo: esperando a que respondas
    def error(self): self.state(ERROR)             # rojo
    def clear(self): self.state(NOPROGRESS); self._pct = None
