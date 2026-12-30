"""Todo lo que toca Windows: mouse, teclado, pantallas, brillo, captura y energia."""
import ctypes as C, os, queue, subprocess, threading, time
from ctypes import wintypes as W

user = C.WinDLL("user32", use_last_error=True)
gdi = C.WinDLL("gdi32")
kernel = C.WinDLL("kernel32", use_last_error=True)
dxva2 = C.WinDLL("dxva2")
ole = C.WinDLL("ole32")
gdip = C.WinDLL("gdiplus")
user.SetProcessDpiAwarenessContext.argtypes = [C.c_void_p]
user.SetProcessDpiAwarenessContext(C.c_void_p(-4))      # coordenadas reales en cada pantalla

PRUEBA = os.environ.get("CONTROL_PRUEBA") == "1"         # en pruebas no se apaga ni suspende nada
SIN_VENTANA = 0x08000000

# ---------------------------------------------------------------- entrada
class MOUSEINPUT(C.Structure):
    _fields_ = [("dx", W.LONG), ("dy", W.LONG), ("data", W.DWORD), ("flags", W.DWORD), ("time", W.DWORD), ("extra", C.c_size_t)]
class KEYBDINPUT(C.Structure):
    _fields_ = [("vk", W.WORD), ("scan", W.WORD), ("flags", W.DWORD), ("time", W.DWORD), ("extra", C.c_size_t)]
class _U(C.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]
class INPUT(C.Structure):
    _fields_ = [("type", W.DWORD), ("u", _U)]
user.SendInput.argtypes = [W.UINT, C.POINTER(INPUT), C.c_int]

def _enviar(lista):
    if not lista: return True
    a = (INPUT * len(lista))(*lista)
    return user.SendInput(len(lista), a, C.sizeof(INPUT)) == len(lista)

def _raton(flags, dx=0, dy=0, data=0):
    i = INPUT(type=0); i.u.mi = MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0); return i

def _tecla(vk=0, scan=0, flags=0):
    i = INPUT(type=1); i.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0); return i

def cursor():
    p = W.POINT(); user.GetCursorPos(C.byref(p)); return p.x, p.y

def ir_a(x, y):
    """Mueve el puntero a un punto del escritorio, contando las dos pantallas."""
    x0, y0, w, h = (user.GetSystemMetrics(n) for n in (76, 77, 78, 79))
    ax = int(((x - x0) * 65536 + 32768) / w); ay = int(((y - y0) * 65536 + 32768) / h)
    return _enviar([_raton(0x0001 | 0x8000 | 0x4000, ax, ay)])

_resto = [0.0, 0.0]
def mover(dx, dy):
    _resto[0] += dx; _resto[1] += dy
    ix, iy = int(_resto[0]), int(_resto[1]); _resto[0] -= ix; _resto[1] -= iy
    if not ix and not iy: return
    x, y = cursor(); nx, ny = x + ix, y + iy
    ps = pantallas()
    if not any(p["x"] <= nx < p["x"] + p["w"] and p["y"] <= ny < p["y"] + p["h"] for p in ps):
        p = ps[pantalla_del_cursor()]               # no dejar que caiga fuera de las pantallas
        nx = min(max(nx, p["x"]), p["x"] + p["w"] - 1); ny = min(max(ny, p["y"]), p["y"] + p["h"] - 1)
    ir_a(nx, ny)

BOTON = {"l": (2, 4), "r": (8, 16), "m": (32, 64)}
def clic(b="l", veces=1):
    d, u = BOTON[b]; _enviar([_raton(f) for _ in range(veces) for f in (d, u)])
def boton(b, abajo): _enviar([_raton(BOTON[b][0 if abajo else 1])])

_rueda = [0.0, 0.0]
def rueda(dx, dy):
    ev = []
    for n, (d, f) in enumerate(((dx, 0x1000), (dy, 0x0800))):
        _rueda[n] += d; k = int(_rueda[n]); _rueda[n] -= k
        if k: ev.append(_raton(f, data=k))
    _enviar(ev)

VK = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "enter": 0x0D, "esc": 0x1B, "tab": 9, "borrar": 8, "supr": 0x2E, "espacio": 0x20,
      "izq": 0x25, "arriba": 0x26, "der": 0x27, "abajo": 0x28, "inicio": 0x24, "fin": 0x23, "repag": 0x21, "avpag": 0x22,
      "play": 0xB3, "sig": 0xB0, "ant": 0xB1, "vol+": 0xAF, "vol-": 0xAE, "mute": 0xAD, "atras": 0xA6, "adelante": 0xA7,
      "mas": 0xBB, "menos": 0xBD, **{f"f{n}": 0x6F + n for n in range(1, 13)}, **{c: ord(c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"}}
_EXT = {0x25, 0x26, 0x27, 0x28, 0x21, 0x22, 0x23, 0x24, 0x2E, 0x5B, 0xB3, 0xB0, 0xB1, 0xAF, 0xAE, 0xAD, 0xA6, 0xA7}
def teclas(combo):
    vks = [VK[p] for p in combo.split("|")]         # KeyError si no esta en la lista: no se envia nada
    f = lambda v: 1 if v in _EXT else 0
    return _enviar([_tecla(v, user.MapVirtualKeyW(v, 0), f(v)) for v in vks] + [_tecla(v, user.MapVirtualKeyW(v, 0), f(v) | 2) for v in reversed(vks)])

def escribir(texto):
    ev = []
    for c in texto[:2000]:
        if c == "\n": ev += [_tecla(0x0D), _tecla(0x0D, flags=2)]; continue
        b = c.encode("utf-16-le")
        for n in range(0, len(b), 2):
            s = int.from_bytes(b[n:n + 2], "little"); ev += [_tecla(0, s, 4), _tecla(0, s, 6)]
    for n in range(0, len(ev), 40): _enviar(ev[n:n + 40]); time.sleep(.005)

# ---------------------------------------------------------------- pantallas
class LUID(C.Structure): _fields_ = [("lo", W.DWORD), ("hi", W.LONG)]
class RUTA(C.Structure):
    _fields_ = [("sAd", LUID), ("sId", C.c_uint32), ("sMode", C.c_uint32), ("sSt", C.c_uint32), ("tAd", LUID), ("tId", C.c_uint32),
                ("tMode", C.c_uint32), ("tech", C.c_uint32), ("resto", C.c_uint32 * 8)]
class CAB(C.Structure): _fields_ = [("tipo", C.c_uint32), ("tam", C.c_uint32), ("ad", LUID), ("id", C.c_uint32)]
class ORIGEN(C.Structure): _fields_ = [("h", CAB), ("dev", C.c_wchar * 32)]
class DESTINO(C.Structure):
    _fields_ = [("h", CAB), ("flags", C.c_uint32), ("tech", C.c_uint32), ("mfg", C.c_uint16), ("prod", C.c_uint16), ("conn", C.c_uint32),
                ("nombre", C.c_wchar * 64), ("ruta", C.c_wchar * 128)]
class MI(C.Structure): _fields_ = [("cb", W.DWORD), ("r", W.RECT), ("w", W.RECT), ("f", W.DWORD), ("dev", W.WCHAR * 32)]
_CBM = C.WINFUNCTYPE(W.BOOL, W.HMONITOR, W.HDC, C.POINTER(W.RECT), W.LPARAM)
user.EnumDisplayMonitors.argtypes = [W.HDC, C.c_void_p, _CBM, W.LPARAM]
user.GetMonitorInfoW.argtypes = [W.HMONITOR, C.POINTER(MI)]

def _nombres():
    n, k = C.c_uint32(), C.c_uint32(); user.GetDisplayConfigBufferSizes(2, C.byref(n), C.byref(k))
    rutas, modos = (RUTA * n.value)(), (C.c_byte * (64 * k.value))(); out = {}
    if user.QueryDisplayConfig(2, C.byref(n), rutas, C.byref(k), modos, None): return out
    for r in rutas[:n.value]:
        s = ORIGEN(); s.h = CAB(1, C.sizeof(s), r.sAd, r.sId); t = DESTINO(); t.h = CAB(2, C.sizeof(t), r.tAd, r.tId)
        user.DisplayConfigGetDeviceInfo(C.byref(s)); user.DisplayConfigGetDeviceInfo(C.byref(t))
        out[s.dev] = (t.nombre, r.tech in (0x80000000, 11, 13, 6))
    return out

_pc = {"t": 0.0, "v": []}; _pl = threading.Lock()
def pantallas():
    """La externa va primero: es la que se usa como tele."""
    with _pl:
        if time.monotonic() - _pc["t"] < 3 and _pc["v"]: return _pc["v"]
        nombres, out = _nombres(), []
        def cb(h, a, b, c):
            i = MI(); i.cb = C.sizeof(MI); user.GetMonitorInfoW(h, C.byref(i)); nom, interna = nombres.get(i.dev, ("", False))
            out.append({"dev": i.dev, "interna": interna, "nombre": "Laptop" if interna else "Monitor", "modelo": nom,
                        "x": i.r.left, "y": i.r.top, "w": i.r.right - i.r.left, "h": i.r.bottom - i.r.top, "hm": h})
            return True
        user.EnumDisplayMonitors(None, None, _CBM(cb), 0)
        out.sort(key=lambda p: (p["interna"], p["dev"]))
        ext = [p for p in out if not p["interna"]]
        if len(ext) > 1:
            for n, p in enumerate(ext, 1): p["nombre"] = f"Monitor {n}"
        _pc["t"], _pc["v"] = time.monotonic(), out
        return out

def pantalla_del_cursor():
    x, y = cursor()
    for n, p in enumerate(pantallas()):
        if p["x"] <= x < p["x"] + p["w"] and p["y"] <= y < p["y"] + p["h"]: return n
    return 0

def ir_a_pantalla(n):
    p = pantallas()[n]; ir_a(p["x"] + p["w"] // 2, p["y"] + p["h"] // 2)

user.GetForegroundWindow.restype = W.HWND
def ventana_activa():
    h = user.GetForegroundWindow()
    if not h: return ""
    b = C.create_unicode_buffer(200); user.GetWindowTextW(W.HWND(h), b, 200); return b.value

user.OpenInputDesktop.restype = W.HANDLE
def bloqueada():
    """Con la pantalla de bloqueo o un aviso de administrador, Windows no acepta control externo."""
    d = user.OpenInputDesktop(0, False, 0x0100)
    if not d: return True
    user.CloseDesktop(W.HANDLE(d)); return False

def pasar_ventana(): teclas("win|shift|der")

# ---------------------------------------------------------------- brillo
class FISICO(C.Structure): _fields_ = [("h", W.HANDLE), ("desc", W.WCHAR * 128)]
_bl = threading.Lock()
def _con_monitor(hm, f):
    n = W.DWORD(); dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(W.HMONITOR(hm), C.byref(n))
    if not n.value: return None
    a = (FISICO * n.value)()
    if not dxva2.GetPhysicalMonitorsFromHMONITOR(W.HMONITOR(hm), n, a): return None
    try: return f(W.HANDLE(a[0].h))
    finally: dxva2.DestroyPhysicalMonitors(n, a)

def _ps(cmd):
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd], capture_output=True, text=True, creationflags=SIN_VENTANA, timeout=15)
    return r.stdout.strip()

def leer_brillo(n):
    p = pantallas()[n]
    if p["interna"]:
        s = _ps("(Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness | Select-Object -First 1).CurrentBrightness"); return int(s) if s.isdigit() else None
    def f(h):
        t, v, m = W.DWORD(), W.DWORD(), W.DWORD()
        for _ in range(3):
            if dxva2.GetVCPFeatureAndVCPFeatureReply(h, W.BYTE(0x10), C.byref(t), C.byref(v), C.byref(m)) and m.value: return round(v.value * 100 / m.value)
            time.sleep(.08)
    with _bl: v = _con_monitor(p["hm"], f)
    if v is not None: _por_cable.add(p["dev"]); return v
    v = _velos.get((p["dev"], "tenue")); return 100 if v is None else round(100 - v[1] / 2.16)

_por_cable = set()
def poner_brillo(n, v):
    v = max(0, min(100, int(v))); p = pantallas()[n]
    if p["interna"]:
        _ps(f"Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods | Select-Object -First 1 | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=[uint32]0;Brightness=[byte]{v}}} | Out-Null"); return
    if p["dev"] in _por_cable:
        with _bl: _con_monitor(p["hm"], lambda h: dxva2.SetVCPFeature(h, W.BYTE(0x10), W.DWORD(v)))
    else: _velo(n, "tenue", round((100 - v) * 2.16))       # hasta 85 % mas oscuro, nunca negro del todo

# ---------------------------------------------------------------- velos: tapar en negro u oscurecer
# Ventanas nativas que nunca se activan, asi el video sigue recibiendo el teclado.
_PROC = C.WINFUNCTYPE(C.c_ssize_t, W.HWND, W.UINT, C.c_size_t, C.c_ssize_t)
class _CLASE(C.Structure):
    _fields_ = [("st", W.UINT), ("proc", _PROC), ("ce", C.c_int), ("we", C.c_int), ("inst", W.HINSTANCE), ("ico", W.HICON), ("cur", W.HANDLE), ("fondo", W.HBRUSH), ("menu", W.LPCWSTR), ("nombre", W.LPCWSTR)]
user.DefWindowProcW.argtypes = [W.HWND, W.UINT, C.c_size_t, C.c_ssize_t]; user.DefWindowProcW.restype = C.c_ssize_t
user.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD] + [C.c_int] * 4 + [W.HWND, W.HMENU, W.HINSTANCE, C.c_void_p]; user.CreateWindowExW.restype = W.HWND
user.SetLayeredWindowAttributes.argtypes = [W.HWND, W.DWORD, C.c_ubyte, W.DWORD]; user.DestroyWindow.argtypes = [W.HWND]
user.SetWindowPos.argtypes = [W.HWND, W.HWND] + [C.c_int] * 4 + [W.UINT]
gdi.GetStockObject.restype = W.HANDLE; kernel.GetModuleHandleW.restype = W.HMODULE; kernel.GetModuleHandleW.argtypes = [W.LPCWSTR]
_velos, _cola, _hilo_velos = {}, queue.Queue(), None      # _velos[(pantalla, clase)] = (ventana, nivel)

def _girar_velos():
    def proc(h, msg, wp, lp):
        if msg == 0x0021: return 4                         # WM_MOUSEACTIVATE: no activar ni pasar el clic
        if msg == 0x0201: _cola.put(("quitar", h, 0)); return 0
        return user.DefWindowProcW(h, msg, wp, lp)
    f = _PROC(proc); inst = kernel.GetModuleHandleW(None)
    user.RegisterClassW(C.byref(_CLASE(0, f, 0, 0, inst, None, None, gdi.GetStockObject(4), None, "VeloControlPC"))); m = W.MSG()
    while True:
        while user.PeekMessageW(C.byref(m), None, 0, 0, 1): user.TranslateMessage(C.byref(m)); user.DispatchMessageW(C.byref(m))
        try: p, tipo, nivel = _cola.get(timeout=.05)
        except queue.Empty:
            for h, _ in list(_velos.values()): user.SetWindowPos(h, W.HWND(-1), 0, 0, 0, 0, 0x0013)      # seguir encima del video
            continue
        if p == "quitar":
            for k, (h, _) in list(_velos.items()):
                if h == tipo: user.DestroyWindow(h); _velos.pop(k)
            continue
        k = (p["dev"], tipo); viejo = _velos.get(k)
        if not nivel:
            if viejo: user.DestroyWindow(viejo[0]); _velos.pop(k)
            continue
        if viejo: h = viejo[0]
        else:
            ex = 0x08000000 | 0x80 | 0x8 | 0x80000 | (0x20 if tipo == "tenue" else 0)     # el tenue deja pasar los clics
            h = user.CreateWindowExW(ex, "VeloControlPC", "", 0x80000000, p["x"], p["y"], p["w"], p["h"], None, None, inst, None)
        user.SetLayeredWindowAttributes(h, 0, nivel, 2)
        user.SetWindowPos(h, W.HWND(-1), p["x"], p["y"], p["w"], p["h"], 0x0050); _velos[k] = (h, nivel)

def _velo(n, tipo, nivel):
    global _hilo_velos
    if _hilo_velos is None: _hilo_velos = threading.Thread(target=_girar_velos, daemon=True); _hilo_velos.start()
    _cola.put((dict(pantallas()[n]), tipo, nivel))
def tapar(n, on): _velo(n, "negro", 255 if on else 0)
def tapada(p): return (p["dev"], "negro") in _velos

# ---------------------------------------------------------------- captura de pantalla a JPEG (GDI+)
class GUID(C.Structure): _fields_ = [("a", C.c_uint32), ("b", C.c_uint16), ("c", C.c_uint16), ("d", C.c_ubyte * 8)]
class _GI(C.Structure): _fields_ = [("v", C.c_uint32), ("cb", C.c_void_p), ("x", W.BOOL), ("y", W.BOOL)]
class _EP(C.Structure): _fields_ = [("guid", GUID), ("n", C.c_uint32), ("tipo", C.c_uint32), ("val", C.c_void_p)]
class _EPS(C.Structure): _fields_ = [("n", C.c_uint32), ("p", _EP * 1)]
_JPEG = GUID(0x557CF401, 0x1A04, 0x11D3, (C.c_ubyte * 8)(0x9A, 0x73, 0, 0, 0xF8, 0x1E, 0xF3, 0x2E))
_CALIDAD = GUID(0x1D5BE4B5, 0xFA4A, 0x452D, (C.c_ubyte * 8)(0x9C, 0xDD, 0x5D, 0xB3, 0x51, 0x05, 0xE7, 0xEB))
for f, r in ((user.GetDC, W.HDC), (gdi.CreateCompatibleDC, W.HDC), (gdi.CreateCompatibleBitmap, W.HBITMAP), (gdi.SelectObject, W.HGDIOBJ), (kernel.GlobalLock, C.c_void_p), (kernel.GlobalSize, C.c_size_t)): f.restype = r
gdi.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]; gdi.DeleteObject.argtypes = [W.HGDIOBJ]; gdi.DeleteDC.argtypes = [W.HDC]
gdi.CreateCompatibleDC.argtypes = [W.HDC]; gdi.CreateCompatibleBitmap.argtypes = [W.HDC, C.c_int, C.c_int]; user.ReleaseDC.argtypes = [W.HWND, W.HDC]
gdi.StretchBlt.argtypes = [W.HDC] + [C.c_int] * 4 + [W.HDC] + [C.c_int] * 4 + [W.DWORD]; gdi.SetStretchBltMode.argtypes = [W.HDC, C.c_int]
kernel.GlobalLock.argtypes = kernel.GlobalUnlock.argtypes = kernel.GlobalSize.argtypes = [C.c_void_p]
_tok = C.c_size_t(); gdip.GdiplusStartup(C.byref(_tok), C.byref(_GI(1, None, False, False)), None)
_cl = threading.Lock()

def capturar(n, ancho=1290, calidad=62):
    p = pantallas()[n]; w = min(ancho, p["w"]); h = round(p["h"] * w / p["w"])
    with _cl:
        dc = user.GetDC(None); mem = gdi.CreateCompatibleDC(dc); bmp = gdi.CreateCompatibleBitmap(dc, w, h); viejo = gdi.SelectObject(mem, bmp)
        img, st = C.c_void_p(), C.c_void_p()
        try:
            gdi.SetStretchBltMode(mem, 4)
            if not gdi.StretchBlt(mem, 0, 0, w, h, dc, p["x"], p["y"], p["w"], p["h"], 0x00CC0020): return None
            gdi.SelectObject(mem, viejo)
            if gdip.GdipCreateBitmapFromHBITMAP(W.HBITMAP(bmp), None, C.byref(img)): return None
            ole.CreateStreamOnHGlobal(None, True, C.byref(st))
            q = C.c_uint32(calidad); eps = _EPS(1, (_EP * 1)(_EP(_CALIDAD, 1, 4, C.cast(C.pointer(q), C.c_void_p))))
            if gdip.GdipSaveImageToStream(img, st, C.byref(_JPEG), C.byref(eps)): return None
            g = C.c_void_p(); ole.GetHGlobalFromStream(st, C.byref(g)); tam = kernel.GlobalSize(g)
            ptr = kernel.GlobalLock(g); datos = C.string_at(ptr, tam); kernel.GlobalUnlock(g)
            return datos[:datos.rfind(b"\xff\xd9") + 2]
        finally:
            if img: gdip.GdipDisposeImage(img)
            if st: C.WINFUNCTYPE(C.c_ulong)(2, "Release")(st)
            gdi.DeleteObject(bmp); gdi.DeleteDC(mem); user.ReleaseDC(None, dc)

# ---------------------------------------------------------------- energia
hecho = []        # en pruebas queda anotado aca
def energia(que):
    if PRUEBA: hecho.append(que); return
    if que == "suspender":
        cmd = "Add-Type -AssemblyName System.Windows.Forms; [void][System.Windows.Forms.Application]::SetSuspendState('Suspend',$false,$false)"
        subprocess.Popen(["powershell", "-NoProfile", "-Command", cmd], creationflags=SIN_VENTANA)
    elif que == "apagar": subprocess.Popen(["shutdown", "/s", "/t", "0"], creationflags=SIN_VENTANA)      # sin /f: respeta lo que este sin guardar
    elif que == "reiniciar": subprocess.Popen(["shutdown", "/r", "/t", "0"], creationflags=SIN_VENTANA)
    elif que == "bloquear": user.LockWorkStation()

def abrir(url): os.startfile(url)
