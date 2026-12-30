"""Crea el icono "Control PC" en el escritorio."""
import os, struct, subprocess, sys
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import servidor

tam = [256, 64, 48, 32, 16]; png = [servidor.icono(n) for n in tam]; pos = 6 + 16 * len(tam); cab = struct.pack("<HHH", 0, 1, len(tam))
for n, p in zip(tam, png): cab += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(p), pos); pos += len(p)
with open(os.path.join(AQUI, "control.ico"), "wb") as f: f.write(cab + b"".join(png))

# los datos van por variables de entorno: asi no importan los espacios ni los acentos de las carpetas
env = dict(os.environ, CP_EXE=os.path.join(sys.base_prefix, "pythonw.exe"), CP_DIR=AQUI, CP_DESTINO=os.environ.get("CP_DESTINO", ""))
r = subprocess.run(["powershell", "-NoProfile", "-Command", """
$ErrorActionPreference = 'Stop'
$d = if ($env:CP_DESTINO) { $env:CP_DESTINO } else { [Environment]::GetFolderPath('Desktop') }
$a = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Control PC.lnk'))
$a.TargetPath = $env:CP_EXE; $a.Arguments = '"' + (Join-Path $env:CP_DIR 'app.pyw') + '"'; $a.WorkingDirectory = $env:CP_DIR
$a.IconLocation = Join-Path $env:CP_DIR 'control.ico'; $a.Description = 'Controlar la PC desde el iPhone'; $a.Save()"""], env=env)
print("Listo: abri Control PC desde el escritorio." if r.returncode == 0 else "No se pudo crear el icono.")
sys.exit(r.returncode)
