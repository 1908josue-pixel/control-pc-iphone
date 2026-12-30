"""Prueba el servidor de punta a punta en un puerto aparte, solo desde esta PC y sin apagar nada.
No hace clics ni escribe en tus ventanas: mueve el puntero y lo devuelve, y escribe en una ventana propia."""
import os, sys, tempfile
os.environ.update(CONTROL_PRUEBA="1", CONTROL_PUERTO="8799", CONTROL_ESCUCHA="127.0.0.1", CONTROL_CONFIG=os.path.join(tempfile.mkdtemp(), "c.json"))
import base64, hashlib, hmac, json, socket, struct, threading, time, urllib.error, urllib.request
import qr, servidor as S, windows as win
fallos = 0
def ver(n, ok, x=""):
    global fallos; fallos += not ok; print(("ok   " if ok else "MAL  ") + n + (f"  [{x}]" if x != "" else ""), flush=True)

# ---- QR: se lee la matriz con un lector escrito aparte del generador
def leer_qr(m):
    fm = "".join(str(m[r][c]) for r, c in [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8), (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)])
    v = int(fm, 2) ^ 0b101010000010010; assert v >> 13 == 1; k = v >> 10 & 7                 # nivel L = 01
    resto = v
    for i in range(14, 9, -1):
        if resto >> i & 1: resto ^= 0b10100110111 << i - 10
    assert resto == 0, "BCH"
    fijo = lambda r, c: (r < 9 and c < 9) or (r < 9 and c > 24) or (r > 24 and c < 9) or r == 6 or c == 6 or (24 <= r <= 28 and 24 <= c <= 28)
    masc = [(r + c) % 2 == 0 if k == 0 else r % 2 == 0 if k == 1 else c % 3 == 0 if k == 2 else (r + c) % 3 == 0 if k == 3 else (r // 2 + c // 3) % 2 == 0 if k == 4
            else (r * c) % 2 + (r * c) % 3 == 0 if k == 5 else ((r * c) % 2 + (r * c) % 3) % 2 == 0 if k == 6 else ((r + c) % 2 + (r * c) % 3) % 2 == 0 for r in range(33) for c in range(33)]
    b = ""; arr = True
    for der in [*range(32, 6, -2), 5, 3, 1]:
        for f in (range(32, -1, -1) if arr else range(33)):
            for c in (der, der - 1):
                if not fijo(f, c): b += str(m[f][c] ^ masc[f * 33 + c])
        arr = not arr
    cw = [int(b[i:i + 8], 2) for i in range(0, 800, 8)]
    for i in range(20):                                                                     # sindromes Reed-Solomon en cero
        s = 0
        for x in cw: s = qr._mul(s, qr._E[i]) ^ x
        assert s == 0, "RS"
    assert b[:4] == "0100"; n = int(b[4:12], 2); return bytes(int(b[12 + 8 * i:20 + 8 * i], 2) for i in range(n)).decode()
u = "http://192.168.100.200:8765/#" + S.CLAVE
ver("el QR se lee igual", leer_qr(qr.matriz(u)) == u and leer_qr(qr.matriz("x" * 78)) == "x" * 78)

srv = S.Servidor(("127.0.0.1", 8799), S.Manejador); threading.Thread(target=srv.serve_forever, daemon=True).start()
def pedir(r, host=None):
    q = urllib.request.Request("http://127.0.0.1:8799" + r, headers={"Host": host} if host else {})
    try: x = urllib.request.urlopen(q, timeout=5); return x.status, x.read()
    except urllib.error.HTTPError as e: return e.code, b""
ver("pagina principal", pedir("/")[0] == 200); ver("icono", pedir("/apple-touch-icon.png")[1][:4] == b"\x89PNG")
ver("el QR no sale con otro Host", pedir("/emparejar", "malo.com")[0] == 404 and pedir("/emparejar")[0] == 200)
ver("no sirve otros archivos", all(pedir(r)[0] == 404 for r in ("/config.json", "/servidor.py", "/../config.json")))

class Tel:
    def __init__(s, clave, origen="http://127.0.0.1:8799"):
        s.s = socket.create_connection(("127.0.0.1", 8799), 5); s.f = s.s.makefile("rb")
        s.s.sendall(f"GET /ws HTTP/1.1\r\nHost: 127.0.0.1:8799\r\nOrigin: {origen}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\n\r\n".encode())
        s.cod = int(s.f.readline().split()[1])
        while s.f.readline().strip(): pass
        if s.cod == 101: r = s.leer()["reto"]; s.m(t="entrar", prueba=hmac.new(clave.encode(), r.encode(), hashlib.sha256).hexdigest()); s.res = s.leer()["t"]
    def leer(s):
        a, b = s.f.read(2); n = b & 127
        if n == 126: n, = struct.unpack(">H", s.f.read(2))
        elif n == 127: n, = struct.unpack(">Q", s.f.read(8))
        d = s.f.read(n); return json.loads(d) if a & 15 == 1 else d
    def m(self, **o):
        d = json.dumps(o).encode(); k = os.urandom(4); self.s.sendall(bytes([129]) + (bytes([128 | len(d)]) if len(d) < 126 else bytes([254]) + struct.pack(">H", len(d))) + k + bytes(c ^ k[i & 3] for i, c in enumerate(d)))
    def hasta(s, f, seg=6):
        t = time.time()
        while time.time() - t < seg:
            x = s.leer()
            if f(x): return x
ver("rechaza otra pagina web", Tel(S.CLAVE, "http://malo.com").cod == 403); ver("rechaza clave mala", Tel("mala").res == "rechazado")
t = Tel(S.CLAVE); ver("entra con la clave", t.res == "listo")
es = lambda n: lambda x: isinstance(x, dict) and x.get("t") == n
e = t.hasta(es("estado")); ps = win.pantallas(); print("     ", e["pantallas"]); ver("ve todas las pantallas", len(e["pantallas"]) == len(ps) > 0); U = len(ps) - 1

pos = win.cursor()
for n, p in enumerate(ps):
    t.m(t="ir", i=n); time.sleep(.25); ver(f"puntero a {p['nombre']}", win.pantalla_del_cursor() == n, win.cursor())
t.m(t="ir", i=0); time.sleep(.2); a = win.cursor(); t.m(t="m", x=100, y=-50); time.sleep(.2); b = win.cursor(); ver("movimiento exacto", abs(b[0] - a[0] - 100) <= 1 and abs(b[1] - a[1] + 50) <= 1, (a, b))
t.m(t="m", x=-4000, y=-4000); time.sleep(.2); ver("no se sale de la pantalla", win.pantalla_del_cursor() == 0, win.cursor())
a, c = ps[0], ps[U]
if U and c["x"] == a["x"] + a["w"]: win.ir_a(c["x"] - 5, c["y"] + 200); t.m(t="m", x=60, y=0); time.sleep(.2); ver("cruza de una pantalla a la otra", win.pantalla_del_cursor() == U, win.cursor())

for n in range(len(ps)):
    t0 = time.time(); t.m(t="ver", i=n); j = t.hasta(lambda x: isinstance(x, bytes) and x[0] == n); t.m(t="visto")
    ver(f"imagen de {ps[n]['nombre']}", bool(j) and j[9:11] == b"\xff\xd8" and j[-2:] == b"\xff\xd9", f"{len(j) // 1024} KB, {time.time() - t0:.2f} s")
t.m(t="ver", i=None); h0 = win.kernel.GetCurrentProcess(); g0 = win.user.GetGuiResources(W := win.W.HANDLE(-1), 0)
for _ in range(20): win.capturar(0)
ver("la captura no pierde recursos", win.user.GetGuiResources(W, 0) - g0 <= 2)

# ventana propia para teclado, clic y rueda
import tkinter as tk
r = tk.Tk(); r.geometry("420x160+200+200"); r.attributes("-topmost", True); r.title("Prueba Control PC"); w = tk.Text(r, height=4); w.pack(fill="both", expand=True); ev = []
for q in ("<Button-1>", "<Button-3>", "<Double-Button-1>", "<MouseWheel>", "<Control-w>", "<Left>"): w.bind(q, lambda x, q=q: ev.append((q, x.delta)))
w.bind("<Control-W>", lambda x: ev.append(("<Control-w>", 0)))      # con Bloq Mayus activado
def esperar(s):
    f = time.time() + s
    while time.time() < f: r.update(); time.sleep(.01)
esperar(.5); win.ir_a(w.winfo_rootx() + 60, w.winfo_rooty() + 40); esperar(.1); t.m(t="c", b="l"); esperar(.6)
if win.ventana_activa() == "Prueba Control PC":
    t.m(t="txt", s="Película ñandú ¿qué? 🎬", enter=True); esperar(.6); ver("escribe con acentos", w.get("1.0", "end").rstrip("\n") == "Película ñandú ¿qué? 🎬", ascii(w.get("1.0", "end")))
    t.m(t="k", k="ctrl|w"); t.m(t="k", k="izq"); t.m(t="s", x=0, y=120); t.m(t="c", b="r"); t.m(t="c", b="l", n=2); esperar(.7); v = [q for q, _ in ev]
    ver("clic, derecho, doble, rueda, atajos y flechas", all(q in v for q in ("<Button-1>", "<Button-3>", "<Double-Button-1>", "<MouseWheel>", "<Control-w>", "<Left>")), v)
else: ver("la ventana de prueba quedo adelante", False, win.ventana_activa())
r.destroy(); time.sleep(.5); win.ir_a(*pos)

t.m(t="k", k="ctrl|inventada"); ver("orden desconocida no corta la conexion", bool(t.hasta(es("error"))))
t.m(t="abrir", s="file:///c:/"); ver("no abre direcciones fuera de la lista", bool(t.hasta(es("error"))))
ad = win.user.GetForegroundWindow(); t.m(t="negro", i=U, v=True); ok = t.hasta(lambda x: es("estado")(x) and x["pantallas"][U]["negra"]); time.sleep(.3)
ver("tapa una pantalla sin robar el foco", bool(ok) and win.user.GetForegroundWindow() == ad); dc = win.user.GetDC(None); win.gdi.GetPixel.argtypes = [win.W.HDC, win.C.c_int, win.C.c_int]
px = [win.gdi.GetPixel(dc, ps[U]["x"] + int(ps[U]["w"] * a / 9), ps[U]["y"] + int(ps[U]["h"] * b / 9)) for a in range(1, 9) for b in range(1, 9)]; ver("se ve negra", not any(px))
t.m(t="negro", i=U, v=False); ver("la vuelve a mostrar", bool(t.hasta(lambda x: es("estado")(x) and not x["pantallas"][U]["negra"])))
for n, p in enumerate(ps):
    v = win.leer_brillo(n)
    if v is None: ver(f"brillo de {p['nombre']}", False, "no responde"); continue
    x = v - 5 if v > 10 else v + 5; t.m(t="brillo", i=n, v=x); time.sleep(2.2); y = win.leer_brillo(n); win.poner_brillo(n, v); time.sleep(.6); ver(f"brillo de {p['nombre']}", abs(y - x) <= 1 and win.leer_brillo(n) == v, f"{v} -> {y} -> {win.leer_brillo(n)}")
t.m(t="energia", q="apagar", seg=10); ver("cuenta regresiva", bool(t.hasta(lambda x: es("estado")(x) and x["reloj"] and x["reloj"]["que"] == "apagar")))
t.m(t="energia", q="cancelar"); time.sleep(.5); ver("se cancela", S.RELOJ.estado() is None and win.hecho == [])
S.RELOJ.poner("suspender", .5); time.sleep(1.2); ver("al terminar el tiempo suspende (simulado)", win.hecho == ["suspender"])
S.RELOJ.poner("apagar", -60); time.sleep(.6); ver("no apaga si la hora paso mientras dormia", win.hecho == ["suspender"])
print("\nFALLOS:", fallos); sys.exit(bool(fallos))
