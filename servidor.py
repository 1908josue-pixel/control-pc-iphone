"""Control de la PC desde el iPhone. Solo usa lo que trae Python.

  pythonw servidor.py            queda andando en la red de la casa
  http://127.0.0.1:8765/emparejar   codigo QR (solo se puede abrir desde esta PC)
"""
import base64, hashlib, hmac, ipaddress, json, os, secrets, socket, struct, sys, threading, time, traceback, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote_plus
import anuncios, qr, windows as win

AQUI = os.path.dirname(os.path.abspath(__file__))
CONF = os.environ.get("CONTROL_CONFIG") or os.path.join(AQUI, "config.json")
PUERTO = int(os.environ.get("CONTROL_PUERTO", 8765))
ESCUCHA = os.environ.get("CONTROL_ESCUCHA", "0.0.0.0")
SITIOS = {"youtube": "https://www.youtube.com/", "netflix": "https://www.netflix.com/", "prime": "https://www.primevideo.com/",
          "disney": "https://www.disneyplus.com/", "max": "https://www.hbomax.com/", "spotify": "https://open.spotify.com/"}

def clave():
    try: return json.load(open(CONF, encoding="utf-8"))["clave"]
    except (OSError, ValueError, KeyError):
        k = secrets.token_urlsafe(16); json.dump({"clave": k}, open(CONF, "w", encoding="utf-8")); return k
CLAVE = clave()

def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("192.0.2.1", 9)); return s.getsockname()[0]      # no envia nada: solo pregunta que red se usaria
    except OSError: return "127.0.0.1"
    finally: s.close()

def anotar(txt):
    try:
        ruta = os.path.join(AQUI, "registro.txt"); modo = "w" if os.path.exists(ruta) and os.path.getsize(ruta) > 200_000 else "a"
        with open(ruta, modo, encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + txt + "\n")
    except OSError: pass

# ------------------------------------------------ apagado con cuenta regresiva o temporizador
class Reloj:
    def __init__(self): self.l = threading.Lock(); self.que = None; self.fin = 0; threading.Thread(target=self._girar, daemon=True).start()
    def poner(self, que, seg):
        with self.l: self.que, self.fin = que, time.time() + seg
    def cancelar(self):
        with self.l: self.que = None
    def estado(self):
        with self.l: return {"que": self.que, "falta": max(0, round(self.fin - time.time()))} if self.que else None
    def _girar(self):
        while True:
            time.sleep(.25)
            with self.l:
                if not self.que: continue
                falta = self.fin - time.time()
                if falta > 0: continue
                que, self.que = self.que, None
            # Si la PC estuvo dormida y la hora ya paso hace rato, no apagarla recien despierta
            if falta > -30: anotar("energia: " + que); win.energia(que)
            else: anotar("temporizador vencido mientras dormia: " + que)
RELOJ = Reloj()

def icono(n=180):
    filas = bytearray()
    for y in range(0, n):
        filas.append(0); y = y * 180 / n
        for x in (i * 180 / n for i in range(n)):
            marco = 30 <= x < 150 and 46 <= y < 118; dentro = 38 <= x < 142 and 54 <= y < 110; pie = 72 <= x < 108 and 118 <= y < 134
            play = dentro and 76 <= x < 112 and abs(y - 82) <= (112 - x) * .58
            filas += bytes((232, 161, 92) if play or pie or (marco and not dentro) else (20, 17, 15))
    t = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + t(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + t(b"IDAT", zlib.compress(bytes(filas), 9)) + t(b"IEND", b"")
ICONO = icono()

# ------------------------------------------------ WebSocket
class Cerrado(Exception): pass
class Canal:
    def __init__(self, s): self.s = s; self.l = threading.Lock()
    def _leer(self, n):
        b = b""
        while len(b) < n:
            x = self.s.recv(n - len(b))
            if not x: raise Cerrado
            b += x
        return b
    def recibir(self):
        while True:
            a, b = self._leer(2); op, n = a & 15, b & 127
            if n == 126: n, = struct.unpack(">H", self._leer(2))
            elif n == 127: n, = struct.unpack(">Q", self._leer(8))
            if not b & 128 or not a & 128 or n > 16384: raise Cerrado
            k = self._leer(4); d = bytes(c ^ k[i & 3] for i, c in enumerate(self._leer(n)))
            if op == 8: raise Cerrado
            if op == 9: self._enviar(10, d)
            elif op == 1: return json.loads(d)
    def _enviar(self, op, d):
        n = len(d); c = bytes([128 | op]) + (bytes([n]) if n < 126 else b"\x7e" + struct.pack(">H", n) if n < 65536 else b"\x7f" + struct.pack(">Q", n))
        with self.l: self.s.sendall(c + d)
    def texto(self, o): self._enviar(1, json.dumps(o, ensure_ascii=False).encode())
    def datos(self, b): self._enviar(2, b)

CONECTADOS = set()
class Sesion:
    def __init__(self, canal): self.c = canal; self.viva = True; self.ver = None; self.ancho = 1290; self.listo = threading.Event(); self.listo.set(); self.apretado = None; self.bri = {}; self.bev = threading.Event()

    def estado(self):
        ps = win.pantallas()
        return {"t": "estado", "titulo": win.ventana_activa(), "en": win.pantalla_del_cursor(), "bloqueada": win.bloqueada(), "reloj": RELOJ.estado(),
                "pantallas": [{"nombre": p["nombre"], "modelo": p["modelo"], "w": p["w"], "h": p["h"], "negra": win.tapada(p)} for p in ps]}

    def _avisar(self):
        ant = None; t = 0
        while self.viva:
            try:
                e = self.estado()
                if e != ant or time.monotonic() - t > 5: self.c.texto(e); ant = e; t = time.monotonic()
            except (OSError, Cerrado): break
            except Exception: anotar(traceback.format_exc())
            time.sleep(.5)

    def _mirar(self):
        ant = None
        while self.viva:
            if self.ver is None: ant = None; time.sleep(.1); continue
            if not self.listo.wait(2): continue            # espera a que el telefono muestre la anterior
            try:
                n = self.ver
                if n is None: continue
                j = win.capturar(n, self.ancho); p = win.pantallas()[n]; x, y = win.cursor()
                cab = struct.pack(">Bff", n, (x - p["x"]) / p["w"], (y - p["y"]) / p["h"])
                if j and (n, cab, hash(j)) != ant: self.listo.clear(); self.c.datos(cab + j); ant = (n, cab, hash(j))
            except (OSError, Cerrado): break
            except Exception: anotar(traceback.format_exc()); time.sleep(1)
            time.sleep(.06)

    def _brillos(self):
        for n in range(len(win.pantallas())):               # valores actuales al conectarse
            try:
                v = win.leer_brillo(n)
                if v is not None: self.c.texto({"t": "brillo", "i": n, "v": v})
            except Exception: anotar("brillo: " + traceback.format_exc(limit=1))
        while self.viva:
            if not self.bev.wait(1): continue
            self.bev.clear(); pend, self.bri = self.bri, {}  # solo importa el ultimo valor de cada pantalla
            for n, v in pend.items():
                try: win.poner_brillo(n, v)
                except Exception: anotar("brillo: " + traceback.format_exc(limit=1))

    def correr(self):
        for f in (self._avisar, self._mirar, self._brillos): threading.Thread(target=f, daemon=True).start()
        CONECTADOS.add(self)
        try:
            while True:
                m = self.c.recibir()
                try: self.orden(m)
                except (KeyError, IndexError, ValueError, TypeError) as e: self.c.texto({"t": "error", "m": f"Orden no reconocida ({type(e).__name__})"})
        finally:
            self.viva = False; CONECTADOS.discard(self)
            if self.apretado: win.boton(self.apretado, False)

    def _saltar(self):
        try: m = anuncios.saltar()
        except Exception: anotar("saltar: " + traceback.format_exc()); m = "No pude buscar el botón"
        try: self.c.texto({"t": "aviso", "m": m})
        except OSError: pass

    def orden(self, m):
        t = m["t"]; num = lambda k, tope=4000: max(-tope, min(tope, float(m.get(k, 0))))
        def pant():
            n = int(m["i"])
            if not 0 <= n < len(win.pantallas()): raise IndexError
            return n
        if t == "m": win.mover(num("x"), num("y"))
        elif t == "s": win.rueda(num("x"), num("y"))
        elif t == "c": win.clic(m.get("b", "l"), 2 if m.get("n") == 2 else 1)
        elif t == "d":
            b = m.get("b", "l"); win.boton(b, bool(m["v"])); self.apretado = b if m["v"] else None
        elif t == "k": win.teclas(m["k"])
        elif t == "txt":
            win.escribir(str(m["s"]))
            if m.get("enter"): time.sleep(.05); win.teclas("enter")
        elif t == "ir": win.ir_a_pantalla(pant())
        elif t in ("toque", "a"):                        # tocar la imagen: ir a ese punto y, si es un toque, hacer clic
            p = win.pantallas()[pant()]; x, y = (min(max(float(m[k]), 0), .9999) for k in "xy")
            win.ir_a(p["x"] + int(x * p["w"]), p["y"] + int(y * p["h"])); 
            if t == "toque": time.sleep(.03); win.clic(m.get("b", "l"), 2 if m.get("n") == 2 else 1)
        elif t == "ver": self.ancho = 2560 if m.get("w") == 2560 else 1920; self.ver = None if m.get("i") is None else pant(); self.listo.set()
        elif t == "visto": self.listo.set()
        elif t == "negro": win.tapar(pant(), bool(m["v"]))
        elif t == "brillo": self.bri = {**self.bri, pant(): int(m["v"])}; self.bev.set()
        elif t == "saltar": threading.Thread(target=self._saltar, daemon=True).start()
        elif t == "pasar": win.pasar_ventana()
        elif t == "abrir": win.abrir(SITIOS[m["s"]])
        elif t == "buscar":
            q = str(m["s"]).strip()[:200]
            if q: win.abrir("https://www.youtube.com/results?search_query=" + quote_plus(q))
        elif t == "energia":
            que = m["q"]
            if que == "cancelar": RELOJ.cancelar()
            elif que == "bloquear": win.energia(que)
            elif que in ("suspender", "apagar", "reiniciar"): RELOJ.poner(que, max(10, min(6 * 3600, int(m.get("seg", 10)))))
            else: raise ValueError
            self.c.texto(self.estado())
        elif t == "ping": self.c.texto({"t": "pong"})
        else: raise ValueError

# ------------------------------------------------ paginas
EMPAREJAR = """<!doctype html><html lang="es"><meta charset="utf-8"><title>Conectar el iPhone</title><style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#14110f;color:#efe6dc;font:18px/1.5 "Segoe UI",sans-serif}
main{display:grid;grid-template-columns:340px minmax(0,440px);gap:56px;align-items:center;padding:32px}svg{width:340px;border-radius:12px}
h1{font-size:32px;line-height:1.2;margin:0 0 20px}ol{padding-left:24px;margin:0 0 20px}li{margin:8px 0}p{color:#b3a598;font-size:15px;margin:8px 0;overflow-wrap:anywhere}
@media(max-width:860px){main{grid-template-columns:1fr}}</style>
<main>__QR__<div><h1>Conectar el iPhone</h1><ol><li>El iPhone tiene que estar en el wifi de la casa.</li><li>Abrí la cámara y apuntá a este código.</li>
<li>En Safari tocá Compartir y elegí <b>Agregar a inicio</b>.</li></ol><p>Dirección: __DIR__</p>
<p>El código incluye la clave para controlar esta PC. No lo compartas.</p></div></main></html>"""
CSP = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self' ws:; frame-ancestors 'none'"

class Manejador(BaseHTTPRequestHandler):
    server_version = "ControlPC"; sys_version = ""
    def log_message(self, *a): pass
    def _dar(self, cuerpo, tipo, cod=200):
        self.send_response(cod)
        for k, v in (("Content-Type", tipo), ("Content-Length", str(len(cuerpo))), ("Cache-Control", "no-store"), ("Content-Security-Policy", CSP), ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff")): self.send_header(k, v)
        self.end_headers(); self.wfile.write(cuerpo)

    def do_GET(self):
        quien = ipaddress.ip_address(self.client_address[0]); ruta = self.path.split("?")[0]
        if not (quien.is_private or quien.is_loopback): return self._dar(b"", "text/plain", 403)
        if ruta == "/ws": return self._ws()
        if ruta == "/": return self._dar(open(os.path.join(AQUI, "index.html"), "rb").read(), "text/html; charset=utf-8")
        if ruta in ("/apple-touch-icon.png", "/icono.png", "/favicon.ico"): return self._dar(ICONO, "image/png")
        if ruta == "/emparejar" and quien.is_loopback and self.headers.get("Host", "") in (f"127.0.0.1:{PUERTO}", f"localhost:{PUERTO}"):
            url = f"http://{ip_local()}:{PUERTO}/#{CLAVE}"
            return self._dar(EMPAREJAR.replace("__QR__", qr.svg(url)).replace("__DIR__", url).encode(), "text/html; charset=utf-8")
        self._dar(b"No existe", "text/plain", 404)

    def _ws(self):
        k = self.headers.get("Sec-WebSocket-Key"); self.close_connection = True
        if not k or self.headers.get("Origin") != "http://" + self.headers.get("Host", ""): return self._dar(b"", "text/plain", 403)
        s = self.connection; s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        ok = base64.b64encode(hashlib.sha1((k + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        s.sendall(f"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {ok}\r\n\r\n".encode())
        c = Canal(s); s.settimeout(10); reto = secrets.token_hex(16)
        try:
            c.texto({"t": "hola", "reto": reto}); m = c.recibir()      # la clave nunca viaja: solo la prueba de que el telefono la tiene
            bien = hmac.new(CLAVE.encode(), reto.encode(), hashlib.sha256).hexdigest()
            if m.get("t") != "entrar" or not hmac.compare_digest(str(m.get("prueba", "")).encode(), bien.encode()):
                time.sleep(1); c.texto({"t": "rechazado"}); anotar(f"clave rechazada desde {self.client_address[0]}"); return
            s.settimeout(25); c.texto({"t": "listo"}); anotar(f"conectado {self.client_address[0]}"); Sesion(c).correr()   # el telefono manda ping cada 8 s
        except (OSError, Cerrado, ValueError, AttributeError): pass

class Servidor(ThreadingHTTPServer):
    daemon_threads = True; allow_reuse_address = False
    def handle_error(self, r, a):
        if not isinstance(sys.exc_info()[1], OSError): anotar(traceback.format_exc())

if __name__ == "__main__":
    try: srv = Servidor((ESCUCHA, PUERTO), Manejador)
    except OSError as e: anotar(f"no pude usar el puerto {PUERTO}: {e}"); sys.exit(1)
    anotar(f"iniciado en {ESCUCHA}:{PUERTO}"); srv.serve_forever()
