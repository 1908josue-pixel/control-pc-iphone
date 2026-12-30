"""Codigo QR version 4, correccion L (hasta 78 caracteres). Devuelve una matriz de 0 y 1."""
_E, _L = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _E[_i] = _x; _L[_x] = _i; _x <<= 1
    if _x & 256: _x ^= 0x11D
for _i in range(255, 512): _E[_i] = _E[_i - 255]
_mul = lambda a, b: _E[_L[a] + _L[b]] if a and b else 0
FORMATO_L = ["111011111000100", "111001011110011", "111110110101010", "111100010011101", "110011000101111", "110001100011000", "110110001000001", "110100101110110"]
MASCARA = [lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3, lambda r, c: (r // 2 + c // 3) % 2,
           lambda r, c: r * c % 2 + r * c % 3, lambda r, c: (r * c % 2 + r * c % 3) % 2, lambda r, c: ((r + c) % 2 + r * c % 3) % 2]
N = 33

def correccion(datos, n=20):
    g = [1]
    for i in range(n): g = [a ^ _mul(b, _E[i]) for a, b in zip(g + [0], [0] + g)]
    r = list(datos) + [0] * n
    for i in range(len(datos)):
        k = r[i]
        for j, v in enumerate(g): r[i + j] ^= _mul(v, k)
    return r[-n:]

def _base():
    m = [[None] * N for _ in range(N)]
    for fr, fc in ((0, 0), (0, N - 7), (N - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= fr + r < N and 0 <= fc + c < N:
                    m[fr + r][fc + c] = int(0 <= r <= 6 and 0 <= c <= 6 and (r in (0, 6) or c in (0, 6) or (2 <= r <= 4 and 2 <= c <= 4)))
    for i in range(8, N - 8): m[6][i] = m[i][6] = 1 - i % 2
    for r in range(-2, 3):
        for c in range(-2, 3): m[26 + r][26 + c] = int(max(abs(r), abs(c)) != 1)
    return m

def _formato(m, k):
    b = [int(x) for x in FORMATO_L[k]]
    for i, (r, c) in enumerate([(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8), (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]): m[r][c] = b[i]
    for i in range(7): m[N - 1 - i][8] = b[i]
    for i in range(8): m[8][N - 8 + i] = b[7 + i]
    m[N - 8][8] = 1

def _castigo(m):
    t = 0
    for g in (m, list(zip(*m))):
        for f in g:
            s = "".join(map(str, f)); n = 1
            for a, b in zip(s, s[1:] + "x"):
                if a == b: n += 1
                else: t += n - 2 if n >= 5 else 0; n = 1
            t += 40 * (s.count("10111010000") + s.count("00001011101"))
    t += 3 * sum(m[r][c] == m[r + 1][c] == m[r][c + 1] == m[r + 1][c + 1] for r in range(N - 1) for c in range(N - 1))
    return t + 10 * int(abs(sum(map(sum, m)) * 100 / N / N - 50) // 5)

def matriz(texto):
    d = texto.encode()
    if len(d) > 78: raise ValueError("texto demasiado largo para este QR")
    bits = "0100" + f"{len(d):08b}" + "".join(f"{x:08b}" for x in d); bits += "0" * min(4, 640 - len(bits)); bits += "0" * (-len(bits) % 8)
    cod = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    cod += [(0xEC, 0x11)[i % 2] for i in range(80 - len(cod))]; cod += correccion(cod)
    bits = "".join(f"{x:08b}" for x in cod) + "0" * 7
    mejor = None
    for k in range(8):
        m = _base(); _formato(m, k); i, c, sube = 0, N - 1, True
        while c > 0:
            if c == 6: c -= 1
            for r in (range(N - 1, -1, -1) if sube else range(N)):
                for cc in (c, c - 1):
                    if m[r][cc] is None: m[r][cc] = int(bits[i]) ^ int(MASCARA[k](r, cc) == 0); i += 1
            c -= 2; sube = not sube
        assert i == 807
        p = _castigo(m)
        if mejor is None or p < mejor[0]: mejor = (p, m)
    return mejor[1]

def svg(texto):
    m = matriz(texto); t = N + 8
    d = "".join(f"M{c + 4} {r + 4}h1v1h-1z" for r in range(N) for c in range(N) if m[r][c])
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {t} {t}" shape-rendering="crispEdges" role="img" aria-label="Codigo QR"><rect width="{t}" height="{t}" fill="#fff"/><path d="{d}"/></svg>'
