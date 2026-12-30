# Control PC

Manejá tu PC con Windows desde el iPhone, sin levantarte de la cama. Ves el monitor completo en el teléfono, lo tocás y la PC responde.

![El monitor de la PC visto desde el iPhone](docs/pantalla.jpg)

<p>
  <img src="docs/mouse.jpg" width="32%" alt="Panel táctil para mover el mouse">
  <img src="docs/tele.jpg" width="32%" alt="Controles de video, YouTube y películas">
  <img src="docs/pc.jpg" width="32%" alt="Brillo, ventanas y temporizador para dormir">
</p>

## Qué hace

- **Pantalla:** muestra el monitor en vivo y te deja elegir cuál ver si tenés más de uno. Tocás para hacer clic, deslizás para subir y bajar, y pellizcás para acercar.
- **Mouse:** convierte el iPhone en un panel táctil, con clic izquierdo, derecho o doble.
- **Tele:** busca en YouTube, abre Netflix, Prime Video, Disney+, HBO Max o Spotify, y toca el botón "Omitir" de los anuncios que se pueden saltar.
- **Teclado:** lo que escribís o dictás en el teléfono aparece en la PC.
- **PC:** brillo, ventanas, poner una pantalla en negro, suspender, apagar y un temporizador para dormir.

No hay que instalar nada en el iPhone ni crear una cuenta. Funciona dentro de tu red, sin pasar por internet.

## Instalar

Necesitás Windows 10 u 11, [Python 3.12](https://www.python.org/downloads/) o más nuevo, y el iPhone en la misma red que la PC.

1. En esta página tocá **Code → Download ZIP** y descomprimí la carpeta donde quieras dejarla.
2. Abrí **Instalar.cmd**. Crea el ícono **Control PC** en el escritorio.
3. Abrí **Control PC** y tocá **Dar permiso**. Windows pregunta una sola vez.
4. Escaneá el código con la cámara del iPhone.
5. En Safari tocá **Compartir → Agregar a inicio**. La próxima vez entrás desde ese ícono.

El teléfono controla la PC solo mientras la ventana de Control PC está abierta. No arranca con Windows.

## Seguridad

- El código incluye una clave que da control total de la PC. No lo compartas ni publiques capturas donde se vea.
- La clave se crea en tu PC, en `config.json`. Para cambiarla, cerrá la app, borrá ese archivo y escaneá el código nuevo.
- El permiso del firewall vale solo para esta app y solo para tu red local.
- La conexión no está cifrada: alguien conectado a la misma red podría ver lo que se transmite. Usala en el wifi de tu casa, no en redes públicas.

## Límites

- No puede encender la PC ni despertarla si está suspendida.
- No controla la pantalla de bloqueo, los avisos de administrador ni los programas abiertos como administrador.
- Netflix y otros servicios con protección pueden verse en negro en el teléfono. En el monitor se ven normal.
- Si el monitor no acepta cambios de brillo desde la PC, la app oscurece la imagen.

## Desinstalar

Borrá la carpeta y el ícono del escritorio. Para quitar el permiso del firewall, abrí una terminal como administrador y ejecutá:

```powershell
netsh advfirewall firewall delete rule name=ControlPCiPhone
```

## Cómo está hecho

Python sin librerías extra y una sola página web.

| Archivo | Qué hace |
| --- | --- |
| `app.pyw` | La ventana de la PC, con el código para conectar |
| `servidor.py` | La conexión con el teléfono |
| `windows.py` | Mouse, teclado, pantallas, brillo y energía |
| `anuncios.py` | Encuentra y toca el botón de saltar |
| `qr.py` | Genera el código QR |
| `index.html` | Lo que se ve en el iPhone |
| `prueba.py` | Pruebas automáticas. No apagan la PC, pero mueven el puntero unos segundos |
