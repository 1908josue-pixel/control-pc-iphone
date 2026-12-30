"""Ventana de Control PC. Mientras esta abierta, el iPhone puede controlar la PC. Al cerrarla, se corta."""
import base64, ctypes as C, os, subprocess, sys, threading, tkinter as tk
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import windows as win, qr, servidor as S

FONDO, PANEL, TINTA, SUAVE, AMBAR, SOBRE = "#14110f", "#2e2723", "#efe6dc", "#b3a598", "#e8a15c", "#1d1209"
REGLA = "ControlPCiPhone"
SOLO_LOCAL = S.ESCUCHA == "127.0.0.1"                 # en pruebas no hace falta el permiso de red
C.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID("ControlPC.iPhone")

previa = win.user.FindWindowW("TkTopLevel", "Control PC")
if previa:                                             # ya esta abierta: traerla al frente
    win.user.ShowWindow(previa, 9); win.user.SetForegroundWindow(previa); sys.exit()

def hay_permiso():
    return SOLO_LOCAL or subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule", f"name={REGLA}"], capture_output=True, creationflags=win.SIN_VENTANA).returncode == 0

class App:
    def __init__(s):
        s.r = tk.Tk(); s.r.title("Control PC"); s.r.configure(bg=FONDO); s.r.resizable(False, False); s.k = win.user.GetDpiForSystem() / 96
        s.r.iconphoto(True, tk.PhotoImage(data=base64.b64encode(S.icono(64)))); s.srv = None; s.codigo = s.ya = s.salir = False; s.vista = None; s.copias = []
        s.caja = tk.Frame(s.r, bg=FONDO, padx=s.px(36), pady=s.px(28)); s.caja.pack()
        s.r.protocol("WM_DELETE_WINDOW", s.pedir_cierre); s.refrescar()
        s.r.update_idletasks(); a, h = s.r.winfo_reqwidth(), s.r.winfo_reqheight()
        p = win.pantallas()[0]; s.r.geometry(f"+{p['x'] + (p['w'] - a) // 2}+{p['y'] + (p['h'] - s.px(640)) // 2}"); s.r.lift(); s.r.focus_force(); s.r.mainloop()
    def px(s, n): return round(n * s.k)
    def pedir_cierre(s):
        """Con el iPhone en uso, un toque sin querer no puede dejar al usuario sin control: primero se pregunta."""
        if s.ya and not s.salir: s.salir = True; s.r.deiconify()
        elif not s.ya: s.cerrar()
    def ver_salir(s):
        s.texto("¿Cerrar Control PC?", 18, negrita=True); s.texto("El iPhone deja de controlar la PC hasta que vuelvas a abrirla desde acá.", color=SUAVE, arriba=8)
        s.boton("Seguir controlando", lambda: (setattr(s, "salir", False), s.r.iconify()), True); s.boton("Cerrar", s.cerrar, arriba=28)
    def cerrar(s):
        if s.srv: threading.Thread(target=s.srv.shutdown, daemon=True).start()
        S.anotar("cerrado"); s.r.destroy()
    def texto(s, t, tam=11, color=TINTA, negrita=False, arriba=0, padre=None):
        e = tk.Label(padre or s.caja, text=t, bg=FONDO, fg=color, font=("Segoe UI", tam, "bold" if negrita else "normal"), justify="left", anchor="w", wraplength=s.px(320)); e.pack(fill="x", pady=(s.px(arriba), 0)); return e
    def boton(s, t, f, fuerte=False, arriba=16):
        b = tk.Button(s.caja, text=t, command=f, bg=AMBAR if fuerte else PANEL, fg=SOBRE if fuerte else TINTA, activebackground=AMBAR, activeforeground=SOBRE, relief="flat", bd=0, font=("Segoe UI", 11, "bold"), pady=s.px(9), cursor="hand2")
        b.pack(fill="x", pady=(s.px(arriba), 0)); return b

    def iniciar(s):
        try: s.srv = S.Servidor((S.ESCUCHA, S.PUERTO), S.Manejador)
        except OSError as e: S.anotar(f"no pude usar el puerto {S.PUERTO}: {e}"); return False
        S.anotar("abierto"); threading.Thread(target=s.srv.serve_forever, daemon=True).start(); return True

    def refrescar(s):
        """Elige que mostrar segun el momento; solo redibuja si cambio."""
        if s.vista in (None, "permiso"): s.permiso = hay_permiso()
        if S.CONECTADOS and not s.ya: s.ya = True; s.r.iconify()      # al conectarse deja libre la pantalla
        if not s.permiso: v = "permiso"
        elif not s.srv and not s.iniciar(): v = "ocupado"
        elif s.salir: v = "salir"
        elif s.ya and not s.codigo: v = "conectado"
        else: v = "codigo:" + S.ip_local()
        if v != s.vista:
            s.vista = v
            for w in s.caja.winfo_children() + s.copias: w.destroy()
            s.copias = []
            getattr(s, "ver_" + v.split(":")[0])()
        s.r.after(400, s.refrescar)

    def ver_permiso(s):
        s.texto("Falta un permiso", 18, negrita=True)
        s.texto("Windows tiene que dejar que el iPhone se conecte. Se habilita solo para esta app y solo dentro de tu red. Se pide una única vez.", color=SUAVE, arriba=8)
        b = s.boton("Dar permiso", s.pedir, True); b.focus_set(); b.bind("<Return>", lambda e: s.pedir())
    def pedir(s):
        arg = f'advfirewall firewall add rule name={REGLA} dir=in action=allow protocol=TCP localport={S.PUERTO} remoteip=localsubnet profile=any program="{sys.executable}"'
        C.windll.shell32.ShellExecuteW(None, "runas", "netsh", arg, None, 0)      # Windows muestra su aviso y decide el usuario
    def ver_ocupado(s):
        s.texto("No se pudo abrir", 18, negrita=True); s.texto(f"Otro programa está usando el puerto {S.PUERTO}. Reiniciá la PC y volvé a abrir Control PC.", color=SUAVE, arriba=8)
    def ver_codigo(s):
        s.texto("Conectar el iPhone", 18, negrita=True)
        s.texto("Con el iPhone en el wifi de tu casa, abrí la cámara y apuntá al código. Si ya agregaste la app a inicio, abrila directamente.", color=SUAVE, arriba=8)
        s.dibujar(s.caja, s.px(8))
        for p in win.pantallas()[1:]:                  # el mismo codigo en la otra pantalla, para escanear la que quede mas cerca
            v = tk.Toplevel(s.r, bg="white"); v.title("Control PC: codigo"); v.resizable(False, False); t = s.px(10) * 41
            v.geometry(f"+{p['x'] + (p['w'] - t) // 2}+{p['y'] + (p['h'] - t) // 2}"); s.dibujar(v, s.px(10)); s.copias.append(v)
        s.texto("No compartas el código: da control de esta PC.", 10, SUAVE, arriba=12)
        if s.ya: s.boton("Ocultar código", lambda: setattr(s, "codigo", False))
        s.pie()
    def dibujar(s, padre, p):
        m = qr.matriz(f"http://{S.ip_local()}:{S.PUERTO}/#{S.CLAVE}"); n = len(m) + 8
        c = tk.Canvas(padre, width=n * p, height=n * p, bg="white", highlightthickness=0); c.pack(pady=(s.px(16), 0) if padre is s.caja else 0)
        for y, f in enumerate(m):
            for x, v in enumerate(f):
                if v: c.create_rectangle((x + 4) * p, (y + 4) * p, (x + 5) * p, (y + 5) * p, fill="black", width=0)
    def ver_conectado(s):
        s.texto("Listo para usar", 18, AMBAR, True); s.texto("Abrí Control PC en el iPhone y controlá la PC. Esta ventana puede quedar minimizada.", color=SUAVE, arriba=8)
        s.boton("Mostrar código", lambda: setattr(s, "codigo", True)); s.pie()
    def pie(s): s.boton("Cerrar y dejar de controlar", s.pedir_cierre, arriba=8)

App()
