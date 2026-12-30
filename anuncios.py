"""Busca en el navegador el boton de saltar (anuncio, intro, resumen) y le hace clic.
Usa la accesibilidad de Windows: lee el nombre de los botones, igual que un lector de pantalla."""
import ctypes as C, re, threading, time
from ctypes import wintypes as W
import windows as win

ole, aut, user = C.WinDLL("ole32"), C.WinDLL("oleaut32"), win.user
NOMBRE = re.compile(r"^(omitir|saltar|skip)( (el |los |la |the )?(anuncios?|ads?|intro|introducci[oó]n|resumen|recap|cr[eé]ditos|credits))?\W*$", re.I)
class VARIANT(C.Structure): _fields_ = [("vt", C.c_ushort), ("r", C.c_ushort * 3), ("v", C.c_longlong), ("x", C.c_longlong)]
_IID, _CLS = "{30CBE57D-D9D0-452A-AB13-7AC5AC4825EE}", "{FF48DBA4-60EF-4201-AA87-54103EEF594E}"
aut.SysFreeString.argtypes = [C.c_void_p]
_CBW = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
user.EnumWindows.argtypes = [_CBW, W.LPARAM]; user.WindowFromPoint.argtypes = [W.POINT]; user.WindowFromPoint.restype = W.HWND
user.GetAncestor.argtypes = [W.HWND, W.UINT]; user.GetAncestor.restype = W.HWND; user.IsWindowVisible.argtypes = user.IsIconic.argtypes = [W.HWND]

def _met(obj, n, *tipos):
    """Llama al metodo numero n de un objeto COM."""
    tabla = C.cast(C.cast(obj, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))
    f = C.WINFUNCTYPE(C.c_long, C.c_void_p, *tipos)(tabla[n]); return lambda *a: f(obj, *a)
def _soltar(o):
    if o: _met(o, 2)()

def _ventanas():
    out = []
    def cb(h, _):
        b = C.create_unicode_buffer(64); user.GetClassNameW(W.HWND(h), b, 64)
        if b.value in ("Chrome_WidgetWin_1", "MozillaWindowClass") and user.IsWindowVisible(h) and not user.IsIconic(h): out.append(h)
        return True
    user.EnumWindows(_CBW(cb), 0); frente = user.GetForegroundWindow()
    return sorted(out, key=lambda h: h != frente)

def _boton(ui, cond, h):
    el, lista = C.c_void_p(), C.c_void_p()
    if _met(ui, 6, W.HWND, C.c_void_p)(h, C.byref(el)) or not el: return None
    try:
        if _met(el, 6, C.c_int, C.c_void_p, C.c_void_p)(4, cond, C.byref(lista)) or not lista: return None
        n = C.c_int(); _met(lista, 3, C.c_void_p)(C.byref(n))
        for i in range(n.value):
            b, s, r = C.c_void_p(), C.c_void_p(), W.RECT()
            if _met(lista, 4, C.c_int, C.c_void_p)(i, C.byref(b)) or not b: continue
            try:
                _met(b, 23, C.c_void_p)(C.byref(s)); nom = C.wstring_at(s.value) if s.value else ""; aut.SysFreeString(s)
                if NOMBRE.match(nom.strip()):
                    _met(b, 43, C.c_void_p)(C.byref(r))
                    if r.right - r.left > 8 and r.bottom - r.top > 8: return nom, (r.left + r.right) // 2, (r.top + r.bottom) // 2
            finally: _soltar(b)
    finally: _soltar(lista); _soltar(el)

def _arriba(x, y): return user.GetAncestor(user.WindowFromPoint(W.POINT(x, y)), 2)

_l = threading.Lock()
def saltar():
    """Devuelve el mensaje para mostrar en el telefono."""
    with _l:
        ole.CoInitializeEx(None, 0); ui, cond = C.c_void_p(), C.c_void_p()
        try:
            a, b = win.GUID(), win.GUID(); ole.CLSIDFromString(_CLS, C.byref(a)); ole.CLSIDFromString(_IID, C.byref(b))
            if ole.CoCreateInstance(C.byref(a), None, 1, C.byref(b), C.byref(ui)): return "No pude buscar el botón"
            _met(ui, 23, C.c_int, VARIANT, C.c_void_p)(30003, VARIANT(3, (C.c_ushort * 3)(), 50000, 0), C.byref(cond))      # solo botones
            tapado = False
            for vuelta in range(2):                       # la primera consulta puede despertar la accesibilidad del navegador
                for h in _ventanas():
                    e = _boton(ui, cond, h)
                    if not e: continue
                    nom, x, y = e
                    if not any(q["x"] <= x < q["x"] + q["w"] and q["y"] <= y < q["y"] + q["h"] for q in win.pantallas()): continue
                    if _arriba(x, y) != h: user.SetForegroundWindow(W.HWND(h)); time.sleep(.25)      # estaba detras de otra ventana
                    if _arriba(x, y) != h: tapado = True; continue
                    antes = win.cursor(); win.ir_a(x, y); time.sleep(.05); win.clic("l"); time.sleep(.08); win.ir_a(*antes)
                    time.sleep(.5); return "El botón no respondió. Probá otra vez" if _boton(ui, cond, h) == e else "Listo, saltado"
                if tapado: return "El botón de saltar está tapado por otra ventana"
                if not vuelta: time.sleep(.5)
            return "Ahora no hay nada para saltar"
        finally: _soltar(cond); _soltar(ui); ole.CoUninitialize()
