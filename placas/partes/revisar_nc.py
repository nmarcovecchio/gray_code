# -*- coding: utf-8 -*-
"""Vuelve a leer los .nc ya escritos y los controla contra las placas de KiCad.

    revisar_nc.controlar(carpeta)  ->  [(bien, texto)]

No usa nada de lo que calculo cam.py. Lee cada .nc renglon por renglon, como lo haria GRBL; lee los .kicad_pcb por su
cuenta; y encuentra solo que placas hay en cada carpeta y donde quedaron, por el contorno y los agujeros que dicen los
archivos. El lugar del cero en la virgen lo saca del encabezado, que es lo que lee la persona. De KiCad usa el dibujo de
las letras y la suma y resta de figuras.

Controla: que GRBL entienda todo; que ningun movimiento rapido vaya a menos de 1 mm de altura; que nada baje mas de lo
debido ni salga de la virgen; que los surcos no coman cobre, no unan ni partan ninguna red y no dejen hilos sueltos; que
la limpieza no toque las pistas; que cada agujero, ranura y tornillo caiga en su lugar y con su medida; que el contorno
corte por fuera y cada pestana agarre a la virgen; y que cada archivo tarde lo que dice.
"""
import contextlib
import math
import os
import re
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pcbnew

import kicad

HONDO, PRUEBA = (0.09, 0.12, 0.15, 0.18), (0.06, 0.09, 0.12, 0.15)
FONDO, ESPESOR = 1.8, 1.6                       # hasta donde bajan agujeros y contorno, y la placa
LADO = 0.43                                     # cobre que tiene que salir a cada lado de las pistas
PARTE_MAX = 60                                  # minutos
VIRGEN = (100.0, 150.0)
CABEZA = 3.2                                    # radio limpio alrededor de los M3: una cabeza de 6 mm y algo de juego
BAJADA = {'0': 40, '1': 50, '2': 50, '0,8': 30, '1,0': 60, '5': 50, '6': 40}          # mm/min como mucho al entrar al material
AVANCE = {'0': 150, '1': 150, '2': 150, '0,8': 30, '1,0': 60, '5': 100, '6': 100}     # y al cortar de costado
SURCO = lambda z: 0.1 + 2 * z * math.tan(math.radians(15))
nm = lambda v: int(round(v * 1e6))
coma = lambda v, n=2: ('%.*f' % (n, v)).replace('.', ',')


# ------------------------------------------------------------------ los .nc, como los lee GRBL
class Archivo:
    PERMITIDAS = {'G0', 'G1', 'G2', 'G3', 'G4', 'G17', 'G21', 'G90', 'G94', 'M2', 'M3', 'M5'}

    def __init__(self, ruta):
        self.nombre, self.mal = os.path.basename(ruta), []
        with open(ruta, 'rb') as f:
            crudo = f.read()
        self.notas, filas = [], []
        listo, modo, avance = set(), None, None
        gira, espera, corto, final = False, 0.0, False, None
        x = y = z = None
        for n, l in enumerate(crudo.split(b'\n')[:-1] if crudo.endswith(b'\n') else crudo.split(b'\n'), 1):
            if len(l) > 120 or any(c < 32 or c > 126 for c in l) or set(l) & set(b'!~?%;$'):
                self.falla(n, 'renglon que GRBL o Candle no aceptan')
                continue
            t = l.decode('ascii')
            codigo = re.sub(r'\([^()]*\)', '', t)
            if '(' in codigo or ')' in codigo:
                self.falla(n, 'comentario mal cerrado')
                continue
            for c in re.findall(r'\(([^()]*)\)', t):
                self.notas.append(c)
                if re.search(r'M0*2\b|M30', c.upper()):
                    self.falla(n, 'Candle cortaria el archivo en este comentario')
            codigo = codigo.replace(' ', '').upper()
            if not codigo:
                continue
            if final:
                self.falla(n, 'hay ordenes despues del final')
            palabras = re.findall(r'([A-Z])(-?\d+(?:\.\d+)?)', codigo)
            if ''.join(a + b for a, b in palabras) != codigo:
                self.falla(n, 'no se entiende: ' + t)
                continue
            w, mov = {}, None
            for a, b in palabras:
                if a in 'GM':
                    g = a + str(int(float(b))) if float(b) == int(float(b)) else a + b
                    if g not in self.PERMITIDAS:
                        self.falla(n, 'orden que no va: ' + g)
                    if g in ('G0', 'G1', 'G2', 'G3'):
                        if mov:
                            self.falla(n, 'dos movimientos en el mismo renglon')
                        mov = modo = int(g[1])
                    elif g == 'M3':
                        gira, espera = True, 0.0
                    elif g == 'M5':
                        gira = False
                    elif g == 'M2':
                        final = n
                    else:
                        listo.add(g)
                        if g == 'G4':
                            mov = 4
                elif a in w or a not in 'XYZIJFSP':
                    self.falla(n, 'palabra repetida o desconocida: ' + a)
                else:
                    w[a] = float(b)
            if 'S' in w and w['S'] != 10000:
                self.falla(n, 'el husillo no va a 10000')
            if mov == 4:
                espera += w.get('P', 0.0)
                filas.append((4, 0, 0, 0, 0, 0, 0, w.get('P', 0.0), 0, 0, n))
                continue
            if 'F' in w:
                avance = w['F']
            if not set(w) & set('XYZ'):
                continue
            if not {'G21', 'G90', 'G17', 'G94'} <= listo:
                self.falla(n, 'se mueve antes de fijar milimetros y coordenadas')
            nx, ny, nz = w.get('X', x), w.get('Y', y), w.get('Z', z)
            if z is None and ('X' in w or 'Y' in w or modo != 0 or nz < 2):
                self.falla(n, 'lo primero tiene que ser subir la fresa')
            costado = ('X' in w or 'Y' in w) and (x is None or (nx, ny) != (x, y))
            if modo == 0:
                if costado and (min(z if z is not None else 9, nz) < 1.0 - 1e-9):
                    self.falla(n, 'rapido de costado a %s mm de altura' % coma(min(z, nz)))
                if nz < 1.0 - 1e-9:
                    self.falla(n, 'rapido hasta Z %s' % coma(nz))
            else:
                if avance is None or avance <= 0:
                    self.falla(n, 'corta sin avance')
                if nz < 1.0 and not gira:
                    self.falla(n, 'corta con el husillo parado')
                if nz < 1.0 and not corto:
                    corto = True
                    if espera < 3:
                        self.falla(n, 'el husillo no llega a girar a fondo antes de cortar')
            if modo in (2, 3) and ('I' not in w or 'J' not in w or (nx, ny) != (x, y)):
                self.falla(n, 'arco que no es una vuelta entera')
            filas.append((modo, x or 0.0, y or 0.0, 10.0 if z is None else z, nx or 0.0, ny or 0.0, nz, avance or 0.0, w.get('I', 0.0), w.get('J', 0.0), n))
            x, y, z = nx, ny, nz
        if not final or gira or z is None or z < 5:
            self.falla(0, 'no termina con M5, la fresa arriba y M2')
        self.m = np.array(filas, float).reshape(-1, 11)
        g1 = self.m[self.m[:, 0] == 1]
        self.corte = g1[np.minimum(g1[:, 3], g1[:, 6]) < -1e-9]
        self.vueltas = self.m[(self.m[:, 0] == 2) | (self.m[:, 0] == 3)]
        self.fondo = float(-self.m[self.m[:, 0] < 4][:, 6].min()) if len(self.m) else 0.0

    def falla(self, n, que):
        if len(self.mal) < 5:
            self.mal.append('%s%s: %s' % (self.nombre, ', renglon %d' % n if n else '', que))

    def tramos(self, hasta=None):
        """los cortes derechos (x0, y0, x1, y1); con `hasta`, solo los que van a esa profundidad"""
        c = self.corte
        if hasta is not None:
            c = c[np.maximum(c[:, 3], c[:, 6]) <= -hasta + 1e-6]
        return c[:, [1, 2, 4, 5]]

    def minutos(self):
        m = self.m
        d = np.hypot(m[:, 4] - m[:, 1], m[:, 5] - m[:, 2])
        arco = (m[:, 0] == 2) | (m[:, 0] == 3)
        d[arco] = 2 * math.pi * np.hypot(m[arco, 8], m[arco, 9])
        h = np.abs(m[:, 6] - m[:, 3])
        with np.errstate(divide='ignore', invalid='ignore'):
            t = np.where(m[:, 0] == 0, np.maximum(d / 1000, h / 600), np.hypot(d, h) / m[:, 7])
        t[m[:, 0] == 4] = m[m[:, 0] == 4, 7] / 60
        return float(np.nansum(t))

    def cero(self):
        """a cuanto de la esquina de abajo a la izquierda de la virgen dice que va el cero"""
        q = [re.match(r'Cero X Y en la virgen: a ([\d.]+) mm del borde izquierdo y a ([\d.]+) mm del borde de abajo\.', n) for n in self.notas]
        q = [m for m in q if m]
        return (float(q[0].group(1)), float(q[0].group(2))) if len(q) == 1 else None

    def anunciado(self):
        """los minutos que dice el segundo renglon"""
        q = re.match(r'Tiempo estimado: (?:(\d+) h )?(\d+) min', self.notas[1] if len(self.notas) > 1 else '')
        return int(q.group(1) or 0) * 60 + int(q.group(2)) if q else None


# ------------------------------------------------------------------ las placas, vistas desde el cobre: (-x, -y) de KiCad
class Placa:
    def __init__(self, nombre, archivo):
        self.nombre = nombre
        t = kicad.leer(open(archivo, encoding='utf-8').read())
        num = lambda n: [float(v) for v in n[1:] if isinstance(v, str) and re.fullmatch(r'-?[\d.]+', v)]
        ver = lambda x, y: (-x, -y)
        self.barras, self.planchas, self.pistas, self.agujeros = [], [], [], []
        # barras: (red, punta, punta, radio). planchas: (red, puntos). agujeros: (punta, punta, ancho, tiene cobre)
        for s in kicad.hijos(t, 'segment'):
            if kicad.hijo(s, 'layer')[1] == 'B.Cu':
                b = (self._red(s), ver(*num(kicad.hijo(s, 'start'))), ver(*num(kicad.hijo(s, 'end'))), num(kicad.hijo(s, 'width'))[0] / 2)
                self.barras.append(b)
                self.pistas.append(b)
        if any(kicad.hijos(t, k) for k in ('arc', 'zone', 'via')):
            raise SystemExit('%s: tiene arcos, zonas o vias, que este control no sabe leer' % nombre)
        for f in kicad.hijos(t, 'footprint'):
            fx, fy, fa = (num(kicad.hijo(f, 'at')) + [0.0])[:3]
            for p in kicad.hijos(f, 'pad'):
                px, py, pa = (num(kicad.hijo(p, 'at')) + [0.0])[:3]
                girar = lambda x, y, a: (x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a))
                qx, qy = girar(px, py, math.radians(fa))
                x, y, a = fx + qx, fy + qy, math.radians(pa)
                punto = lambda u, v: ver(x + girar(u, v, a)[0], y + girar(u, v, a)[1])
                w, h = num(kicad.hijo(p, 'size'))
                m = kicad.hijo(p, 'drill')
                ox = oy = 0.0
                if m:
                    d = num(m)
                    dx, dy = d if len(d) == 2 else (d[0], d[0])
                    k = abs(dx - dy) / 2
                    u = (k, 0) if dx > dy else (0, k)
                    self.agujeros.append((punto(-u[0], -u[1]), punto(*u), min(dx, dy), p[2] != 'np_thru_hole'))
                    if kicad.hijo(m, 'offset'):
                        ox, oy = num(kicad.hijo(m, 'offset'))
                if p[2] == 'np_thru_hole' or not {'*.Cu', 'B.Cu'} & set(kicad.hijo(p, 'layers')[1:]):
                    continue
                if p[3] in ('oval', 'circle'):
                    k = abs(w - h) / 2
                    u = (k, 0) if w > h else (0, k)
                    self.barras.append((self._red(p), punto(ox - u[0], oy - u[1]), punto(ox + u[0], oy + u[1]), min(w, h) / 2))
                elif p[3] == 'rect':
                    self.planchas.append((self._red(p), [punto(ox + i * w / 2, oy + j * h / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]))
                elif p[3] == 'roundrect' and not kicad.hijo(p, 'chamfer'):
                    e = num(kicad.hijo(p, 'roundrect_rratio'))[0] * min(w, h)                    # radio de las esquinas
                    self.planchas.append((self._red(p), [punto(ox + i * (w / 2 - e) + e * math.cos(q), oy + j * (h / 2 - e) + e * math.sin(q))
                                                         for n, (i, j) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)))
                                                         for q in (math.pi / 2 * (n + k / 8) for k in range(9))]))
                else:
                    raise SystemExit('%s: pad con forma "%s", que este control no sabe leer' % (nombre, p[3]))
        v = []                                                               # lados del contorno; los arcos, en pedacitos
        for tipo in ('gr_line', 'gr_arc', 'gr_rect', 'gr_circle', 'gr_poly', 'gr_curve'):
            for l in kicad.hijos(t, tipo):
                if kicad.hijo(l, 'layer')[1] != 'Edge.Cuts':
                    continue
                if tipo not in ('gr_line', 'gr_arc', 'gr_rect'):
                    raise SystemExit('%s: el contorno tiene un "%s", que este control no sabe leer' % (nombre, tipo))
                a, b = num(kicad.hijo(l, 'start')), num(kicad.hijo(l, 'end'))
                if tipo == 'gr_rect':
                    q = [a, [b[0], a[1]], b, [a[0], b[1]]]
                    v += [[q[k - 1], q[k]] for k in range(4)]
                else:
                    v.append([a, b] if tipo == 'gr_line' else arco(a, num(kicad.hijo(l, 'mid')), b))
        borde = v.pop(0)
        while v:
            i = next(i for i, q in enumerate(v) if min(math.dist(q[0], borde[-1]), math.dist(q[-1], borde[-1])) < 1e-3)
            q = v.pop(i)
            borde = borde + (q if math.dist(q[0], borde[-1]) < 1e-3 else q[::-1])[1:]
        self.borde = np.array([ver(*q) for q in borde[:-1]])
        self.letras = []                                                     # el dibujo de los textos lo sabe solo KiCad
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:    # una copia: KiCad traba el proyecto que abre
            b = pcbnew.LoadBoard(shutil.copy(archivo, d))
        for d in b.GetDrawings():
            if d.GetLayer() == pcbnew.B_Cu:
                s = pcbnew.SHAPE_POLY_SET()
                d.TransformTextToPolySet(s, 0, 2000, pcbnew.ERROR_INSIDE)
                s.Simplify()
                for i in range(s.OutlineCount()):
                    self.letras.append([[ver(c.CPoint(k).x / 1e6, c.CPoint(k).y / 1e6) for k in range(c.PointCount())]
                                        for c in [s.Outline(i)] + [s.Hole(i, h) for h in range(s.HoleCount(i))]])

    @staticmethod
    def _red(n):
        r = kicad.hijo(n, 'net')
        return r[-1].lstrip('/') if r else ''

    def mover(self, f):
        """la misma placa con todos los puntos pasados por f"""
        q = object.__new__(Placa)
        q.nombre = self.nombre
        q.barras = [(r, f(a), f(b), g) for r, a, b, g in self.barras]
        q.pistas = [(r, f(a), f(b), g) for r, a, b, g in self.pistas]
        q.planchas = [(r, [f(p) for p in v]) for r, v in self.planchas]
        q.agujeros = [(f(a), f(b), d, c) for a, b, d, c in self.agujeros]
        q.letras = [[[f(p) for p in c] for c in l] for l in self.letras]
        q.borde = np.array([f(p) for p in self.borde])
        return q


# ------------------------------------------------------------------ cuentas
def arco(a, m, b):
    """puntos del arco que va de a hasta b pasando por m"""
    (ax, ay), (mx, my), (bx, by) = a, m, b
    d = 2 * (ax * (my - by) + mx * (by - ay) + bx * (ay - my))
    cx = ((ax * ax + ay * ay) * (my - by) + (mx * mx + my * my) * (by - ay) + (bx * bx + by * by) * (ay - my)) / d
    cy = ((ax * ax + ay * ay) * (bx - mx) + (mx * mx + my * my) * (ax - bx) + (bx * bx + by * by) * (mx - ax)) / d
    g = [math.atan2(y - cy, x - cx) for x, y in (a, m, b)]
    vuelta = (g[2] - g[0]) % (2 * math.pi)
    if (g[1] - g[0]) % (2 * math.pi) > vuelta:
        vuelta -= 2 * math.pi
    n, r = max(2, math.ceil(abs(vuelta) / 0.08)), math.dist(a, (cx, cy))
    return [list(a)] + [[cx + r * math.cos(g[0] + vuelta * k / n), cy + r * math.sin(g[0] + vuelta * k / n)] for k in range(1, n)] + [list(b)]


def seg_seg(a, b):
    """distancia entre cada segmento de a y cada uno de b (x0, y0, x1, y1)"""
    a, b = np.atleast_2d(a), np.atleast_2d(b)

    def punto(p, s):
        u = s[None, :, 2:] - s[None, :, :2]
        q = p[:, None] - s[None, :, :2]
        t = np.clip((q * u).sum(-1) / np.maximum((u * u).sum(-1), 1e-18), 0, 1)
        return np.hypot(*np.moveaxis(q - t[..., None] * u, -1, 0))
    d = np.minimum(np.minimum(punto(a[:, :2], b), punto(a[:, 2:], b)), np.minimum(punto(b[:, :2], a), punto(b[:, 2:], a)).T)
    lado = lambda p, q, r: (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
    p, q, r, s = a[:, None, :2], a[:, None, 2:], b[None, :, :2], b[None, :, 2:]
    cruza = (lado(p, q, r) * lado(p, q, s) < 0) & (lado(r, s, p) * lado(r, s, q) < 0)
    return np.where(cruza, 0.0, d)


def cerca(tramos, puntos, margen):
    """los tramos que pasan a menos de `margen` del rectangulo que encierra los puntos"""
    p = np.asarray(puntos)
    (x0, y0), (x1, y1) = p.min(0) - margen, p.max(0) + margen
    return tramos[(np.minimum(tramos[:, 0], tramos[:, 2]) <= x1) & (np.maximum(tramos[:, 0], tramos[:, 2]) >= x0)
                  & (np.minimum(tramos[:, 1], tramos[:, 3]) <= y1) & (np.maximum(tramos[:, 1], tramos[:, 3]) >= y0)]


def lados(v):
    v = np.asarray(v)
    return np.hstack([v, np.roll(v, -1, 0)])


def dentro(p, v):
    """que puntos p caen adentro del poligono v"""
    v, p = np.asarray(v), np.atleast_2d(p)
    a, b = v, np.roll(v, -1, 0)
    cruza = (a[:, 1] > p[:, 1:2]) != (b[:, 1] > p[:, 1:2])
    with np.errstate(divide='ignore', invalid='ignore'):
        x = a[:, 0] + (p[:, 1:2] - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0])
    return (cruza & (p[:, :1] < x)).sum(1) % 2 == 1


# ---- figuras de KiCad
def poligono(*lazos):
    s = pcbnew.SHAPE_POLY_SET()
    for i, v in enumerate(lazos):
        c = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in v:
            c.Append(pcbnew.VECTOR2I(nm(x), nm(y)))
        c.SetClosed(True)
        s.AddOutline(c) if i == 0 else s.AddHole(c, 0)
    return s


def barrido(tramos, r, error=2000):
    s = pcbnew.SHAPE_POLY_SET()
    for x0, y0, x1, y1 in tramos:
        pcbnew.SHAPE_SEGMENT(pcbnew.VECTOR2I(nm(x0), nm(y0)), pcbnew.VECTOR2I(nm(x1), nm(y1)), nm(2 * r)).TransformToPolygon(s, error, pcbnew.ERROR_INSIDE)
    s.Simplify()
    return s


def crecer(s, d):
    q = pcbnew.SHAPE_POLY_SET(s)
    (q.Inflate if d > 0 else q.Deflate)(nm(abs(d)), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, 2000)
    return q


def menos(a, b):
    q = pcbnew.SHAPE_POLY_SET(a)
    q.BooleanSubtract(b)
    return q


def pedazos(s):
    r = []
    for i in range(s.OutlineCount()):
        q = pcbnew.SHAPE_POLY_SET()
        q.AddOutline(s.Outline(i))
        for h in range(s.HoleCount(i)):
            q.AddHole(s.Hole(i, h), 0)
        r.append(q)
    return r


def tamano(s):
    b = s.BBox()
    return max(b.GetWidth(), b.GetHeight()) / 1e6


def lugar(s):
    b = s.BBox()
    return 'X%.1f Y%.1f' % (b.Centre().x / 1e6, b.Centre().y / 1e6)


# ------------------------------------------------------------------ donde quedo cada placa
def lazos_contorno(a):
    """los recorridos de 6_contorno.nc, uno por cada bajada desde arriba: [tramos con su profundidad]"""
    r, viejo = [], None
    for f in a.corte:
        if viejo is None or f[10] - viejo > 1.5 and not _seguido(a, viejo, f[10]):
            r.append([])
        r[-1].append(f)
        viejo = f[10]
    return [np.array(q) for q in r]


def _seguido(a, n0, n1):
    m = a.m[(a.m[:, 10] > n0) & (a.m[:, 10] < n1)]
    return not (m[:, 0] == 0).any()


def ubicar(placa, lazos, huecos):
    """busca el giro que hace coincidir el contorno y todos los agujeros. Devuelve (placa en la fresadora, lazo, espejada)"""
    for espejo in (False, True):
        for giro in range(4):
            c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[giro]
            f0 = lambda p, e=espejo, c=c, s=s: ((-p[0] if e else p[0]) * c - p[1] * s, (-p[0] if e else p[0]) * s + p[1] * c)
            b = np.array([f0(p) for p in placa.borde])
            for lazo in lazos:
                v = lazo[:, [4, 5]]
                if np.abs((v.max(0) - v.min(0)) - (b.max(0) - b.min(0)) - 2.0).max() > 0.02:
                    continue
                d = v.min(0) + 1.0 - b.min(0)
                f = lambda p, f0=f0, d=d: (f0(p)[0] + d[0], f0(p)[1] + d[1])
                q = placa.mover(f)
                hallados = sum(any(abs(e - g) < 1e-6 and (math.dist(a, u) + math.dist(b_, w) < 0.04 or math.dist(a, w) + math.dist(b_, u) < 0.04)
                                   for u, w, e in huecos) for a, b_, g, _ in q.agujeros)
                if hallados >= 0.8 * len(q.agujeros) and np.abs(seg_seg(lazo[:, [1, 2, 4, 5]], lados(q.borde)).min(1) - 1.0).max() < 0.5:
                    return q, lazo, espejo
    return None, None, False


# ------------------------------------------------------------------ agujeros
def leer_huecos(archivos):
    """[(punta, punta, ancho)] de todo lo que atraviesa la placa, tal como sale de los archivos; y las fallas"""
    r, mal = [], []
    for a in archivos.values():
        if '_mecha_' in a.nombre:
            d = float(a.nombre.split('_')[-1][:-3].replace(',', '.'))
            grupo = []
            for f in list(a.m) + [None]:
                if f is not None and f[0] == 1:
                    grupo.append(f)
                elif grupo and (f is None or f[0] == 0):
                    g, grupo = np.array(grupo), []
                    lat = g[np.hypot(g[:, 4] - g[:, 1], g[:, 5] - g[:, 2]) > 1e-9]
                    if not len(lat):
                        if abs(g[-1, 6] + FONDO) > 1e-6:
                            mal.append('%s: agujero hasta Z %s' % (a.nombre, coma(g[-1, 6])))
                        r.append(((g[-1, 4], g[-1, 5]), (g[-1, 4], g[-1, 5]), d))
                        continue
                    hondo = lat[(lat[:, 3] < -FONDO + 1e-6) & (lat[:, 6] < -FONDO + 1e-6)]           # la vuelta pareja del fondo
                    if not len(hondo) or math.dist(hondo[0, 1:3], hondo[-1, 4:6]) > 1e-3:
                        mal.append('%s: ranura sin una vuelta entera en el fondo' % a.nombre)
                        continue
                    baja = (lat[:, 3] - lat[:, 6]) / np.maximum(np.hypot(lat[:, 4] - lat[:, 1], lat[:, 5] - lat[:, 2]), 1e-9)
                    if baja.max() > 0.2:
                        mal.append('%s: la ranura baja de golpe' % a.nombre)
                    p = hondo[:, 4:6]
                    c = (p.min(0) + p.max(0)) / 2
                    ejes = np.linalg.svd(p - c)[2]
                    q = (p - c) @ ejes.T
                    l, w = q[:, 0].max() - q[:, 0].min(), q[:, 1].max() - q[:, 1].min()
                    u = ejes[0] * (l - w) / 2
                    r.append((tuple(c - u), tuple(c + u), round(w + d, 3)))
        elif a.nombre.startswith('5_'):
            for x, y in sorted({(round(f[1] + f[8], 3), round(f[2] + f[9], 3)) for f in a.vueltas}):
                v = np.array([f for f in a.vueltas if abs(f[1] + f[8] - x) < 2e-3 and abs(f[2] + f[9] - y) < 2e-3])
                radio = np.hypot(v[:, 8], v[:, 9])
                if np.ptp(radio) > 1e-6 or abs(v[-1, 3] + FONDO) > 1e-6 or abs(v[-1, 6] + FONDO) > 1e-6 or (v[:, 3] - v[:, 6]).max() > 0.37:
                    mal.append('%s: el agujero de X%.1f Y%.1f no baja parejo hasta el fondo' % (a.nombre, x, y))
                r.append(((x, y), (x, y), round(2 * radio[0] + 2.0, 3)))
    return r, mal


# ------------------------------------------------------------------ surcos
class Cobre:
    """todo el cobre de un juego ya puesto en su lugar"""

    def __init__(self, placas):
        self.barras = [b for p in placas for b in p.barras]
        self.planchas = [q for p in placas for q in p.planchas]
        self.pistas = [b for p in placas for b in p.pistas]
        self.letras = [l for p in placas for l in p.letras]
        self.redes = self._figura(False)
        self.todo = self._figura(True)
        # islas: grupos de pads y pistas que se tocan
        piezas = [(r, np.array([[*a, *b]]), g, np.array([a, b])) for r, a, b, g in self.barras] + [(r, lados(v), 0.0, np.array(v)) for r, v in self.planchas]
        padre = list(range(len(piezas)))

        def raiz(i):
            while padre[i] != i:
                padre[i] = padre[padre[i]]
                i = padre[i]
            return i
        self.menor = 9.0                                                     # separacion mas chica entre dos redes
        for i, (r, s, g, p) in enumerate(piezas):
            for j in range(i):
                r2, s2, g2, p2 = piezas[j]
                if (p.min(0) - g - 1 > p2.max(0) + g2).any() or (p2.min(0) - g2 - 1 > p.max(0) + g).any():
                    continue
                d = float(seg_seg(s, s2).min()) - g - g2
                if len(p) > 2 and dentro(p2.mean(0), p).any() or len(p2) > 2 and dentro(p.mean(0), p2).any():
                    d = 0.0
                if d <= 1e-4:
                    if r != r2:
                        raise SystemExit('Las redes %s y %s se tocan ya en KiCad' % (r, r2))
                    padre[raiz(i)] = raiz(j)
                elif raiz(i) != raiz(j) and r != r2:
                    self.menor = min(self.menor, d)
        self.islas = {}
        for i, (r, _, g, p) in enumerate(piezas):
            self.islas.setdefault(raiz(i), (r, []))[1].append(tuple(p.mean(0)))

    def _figura(self, con_letras):
        s = pcbnew.SHAPE_POLY_SET()
        for _, a, b, g in self.barras:
            s.Append(barrido([(*a, *b)], g))
        for _, v in self.planchas:
            s.Append(poligono(v))
        for l in self.letras if con_letras else ():
            s.Append(poligono(*l))
        s.Simplify()
        return s

    def comido(self, tramos, r):
        """(cuanto entra el surco de radio r en el cobre, cuanto queda de la pista que peor queda, su ancho)"""
        peor, queda = 0.0, (9.0, 0.0)
        for _, a, b, g in self.barras:
            t = cerca(tramos, [a, b], g + r + 0.05)
            if len(t):
                peor = max(peor, r - (float(seg_seg(t, [(*a, *b)]).min()) - g))
        for v in [v for _, v in self.planchas] + [c for l in self.letras for c in l]:
            t = cerca(tramos, v, r + 0.05)
            if len(t):
                peor = max(peor, r - float(seg_seg(t, lados(v)).min()))
        for v in [v for _, v in self.planchas]:
            t = cerca(tramos, v, 0.0)
            if len(t) and dentro(t[:, :2], v).any():
                peor = max(peor, 1.0)
        for _, a, b, g in self.pistas:
            t = cerca(tramos, [a, b], g + r + 0.05)
            if len(t):
                queda = min(queda, (min(2 * g, 2 * (float(seg_seg(t, [(*a, *b)]).min()) - r)), 2 * g))
        return max(peor, 0.0), queda[0], queda[1]


def revisar_surcos(sub, z, partes, limpieza, placas, cobre):
    """los controles de una profundidad"""
    r, abajo = [], 0.05 + (z - 0.035) * math.tan(math.radians(15))           # medio surco en la cara del cobre y en su fondo
    que = '%s, surcos a Z %s: ' % (sub, coma(-z))
    tramos = np.vstack([a.tramos() for a in partes])
    todos = np.vstack([a.corte for a in partes])
    r.append((bool((np.abs(todos[:, 6] + z) < 1e-6).all() and max(a.fondo for a in partes) <= z + 1e-6), que + 'bajan justo a esa profundidad'))
    juntos = np.concatenate([lados(p.borde) for p in placas])
    r.append((bool(all(_adentro_de(tramos, placas))) and float(_min_dist(tramos, juntos)) >= 0.25, que + 'todo el recorrido cae adentro de las placas'))
    peor, queda, ancho = cobre.comido(tramos, SURCO(z) / 2)
    r.append((peor <= 0.01, que + 'no comen cobre (%s mm); la pista que peor queda, de %s, queda de %s mm' % (coma(peor, 3), coma(ancho), coma(queda))))
    corte = barrido(tramos, abajo)
    q = np.vstack([p.borde for p in placas])
    (x0, y0), (x1, y1) = q.min(0) - 3, q.max(0) + 3
    resto = pedazos(menos(poligono([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), corte))
    cajas = [(s.BBox().GetX() / 1e6, s.BBox().GetY() / 1e6, s.BBox().GetRight() / 1e6, s.BBox().GetBottom() / 1e6) for s in resto]

    def en(p):
        for k, s in enumerate(resto):
            if cajas[k][0] <= p[0] <= cajas[k][2] and cajas[k][1] <= p[1] <= cajas[k][3] and s.Contains(pcbnew.VECTOR2I(nm(p[0]), nm(p[1]))):
                return k
        return None
    duenio, unidas, partidas = {}, set(), set()
    for i, (red, ps) in cobre.islas.items():
        ks = {en(p) for p in ps}
        if len(ks) > 1 or None in ks:
            partidas.add(red)
        for k in ks:
            if duenio.setdefault(k, (i, red))[0] != i:
                unidas.add(' y '.join(sorted((duenio[k][1], red))))
    for l in cobre.letras:
        k = en(l[0][0]) if en(l[0][0]) is not None else en(tuple(np.mean(l[0], 0)))
        if k in duenio:
            unidas.add('un texto y ' + duenio[k][1])
    n = len({red for red, _ in cobre.islas.values()})
    r.append((not unidas and not partidas, que + ('quedan separadas las %d redes, y ninguna partida' % n if not unidas and not partidas else
                                                  '; '.join(['UNIDAS: ' + ', '.join(sorted(unidas))] * bool(unidas) + ['PARTIDAS: ' + ', '.join(sorted(partidas))] * bool(partidas)))))
    # cobre que sobra: ni pegado a las pistas ni en hilos
    banda = menos(crecer(cobre.redes, LADO - 0.03), crecer(cobre.todo, SURCO(z) / 2 + 0.006))
    sucio = menos(banda, corte)
    sucio = [s for s in pedazos(crecer(crecer(sucio, -0.004), 0.004)) if tamano(s) > 0.05] if sucio.OutlineCount() else []
    r.append((not sucio, que + ('%s mm limpios alrededor de cada pista' % coma(LADO - 0.03) if not sucio else 'quedo cobre pegado en %d lugares, por ejemplo %s' % (len(sucio), lugar(sucio[0])))))
    placa = pcbnew.SHAPE_POLY_SET()
    for p in placas:
        placa.Append(poligono(p.borde))
    suelto = menos(menos(placa, corte), crecer(cobre.todo, SURCO(z) / 2 + 0.006))
    fino = menos(suelto, crecer(crecer(suelto, -0.1), 0.103))
    hilos = [s for s in pedazos(fino) if tamano(s) > 0.4]
    r.append((not hilos, que + ('ningun hilo de cobre suelto' if not hilos else '%d hilos sueltos, el mas largo de %s mm en %s'
                                % (len(hilos), coma(max(map(tamano, hilos)), 1), lugar(max(hilos, key=tamano))))))
    if limpieza is not None:
        t = limpieza.tramos()
        peor = cobre.comido(t, 0.5)[0]
        falta = 0.0
        tornillos = [(a, d) for p in placas for a, b, d, _ in p.agujeros if a == b and d > 2.3]
        for c, d in tornillos:
            s = menos(menos(barrido([(*c, c[0] + 1e-4, c[1])], CABEZA), barrido([(*c, c[0] + 1e-4, c[1])], d / 2)), barrido(cerca(t, [c], 5), 0.5))
            falta = max(falta, s.Area() / 1e12)
        r.append((peor <= 0.01 and falta < 0.02 and abs(limpieza.fondo - z) < 1e-6, '%s, limpieza a Z %s: %s' % (
            sub, coma(-z), 'no toca las pistas y despeja la cabeza de los %d tornillos' % len(tornillos) if peor <= 0.01 and falta < 0.02 else
            'come %s mm de cobre o deja %s mm2 sin limpiar' % (coma(peor), coma(falta)))))
    return r


def _adentro_de(tramos, placas):
    p = np.vstack([tramos[:, :2], tramos[:, 2:]])
    si = np.zeros(len(p), bool)
    for q in placas:
        for i in range(0, len(p), 20000):
            si[i:i + 20000] |= dentro(p[i:i + 20000], q.borde)
    return [bool(si.all())]


def _min_dist(tramos, bordes):
    return min(float(seg_seg(tramos[i:i + 5000], bordes).min()) for i in range(0, len(tramos), 5000))


# ------------------------------------------------------------------ contorno
def _escalon(l):
    """(lo mas que corta de una vez un recorrido, en que lugar): cuanto baja la fresa por debajo de lo que ya habia cortado ahi"""
    p = []
    for f in l:
        largo = math.hypot(f[4] - f[1], f[5] - f[2])
        n = math.ceil(largo / 0.5)
        p += [(f[1] + (f[4] - f[1]) * (k + 0.5) / n, f[2] + (f[5] - f[2]) * (k + 0.5) / n, max(f[3], f[6])) for k in range(n)]
    p = np.array(p)
    peor = 0.0, p[0]
    for i in range(0, len(p), 400):
        q = p[i:i + 400]
        antes = np.arange(len(p)) < np.arange(i, i + len(q))[:, None]
        antes &= (p[:, 2] > q[:, 2:] + 1e-6) & (np.hypot(p[:, 0] - q[:, :1], p[:, 1] - q[:, 1:2]) < 0.35)
        baja = np.where(antes, p[:, 2], 0.0).min(1) - q[:, 2]
        k = int(baja.argmax())
        if baja[k] > peor[0]:
            peor = float(baja[k]), q[k]
    return peor


def revisar_contorno(sub, a, placas, lazos, virgen):
    r = []
    pasadas = max(len({round(float(v), 3) for v in l[:, 6]} - {-1.0}) for l in lazos)
    paso, donde = max((_escalon(l) for l in lazos), key=lambda q: q[0])
    r.append((abs(a.fondo - FONDO) < 1e-6 and paso <= 0.41, '%s, contorno: %d pasadas de hasta %s mm%s, hasta Z %s' % (
        sub, pasadas, coma(paso, 1), '' if paso <= 0.41 else ' (en X%.1f Y%.1f)' % (donde[0], donde[1]), coma(-a.fondo, 1))))
    x0, y0, x1, y1 = virgen
    entero, abierto = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()       # todo el recorrido, y lo que de verdad atraviesa la placa
    pestanas = []
    for p, l in zip(placas, lazos):
        d = seg_seg(l[:, [1, 2, 4, 5]], lados(p.borde))
        lat = np.hypot(l[:, 4] - l[:, 1], l[:, 5] - l[:, 2]) > 1e-9
        afuera = not dentro(l[:, 4:6], p.borde).any()
        ajuste = float(d[lat].min())
        r.append((afuera and abs(ajuste - 1.0) < 0.01, '%s, contorno: corta por fuera de la placa %s, justo a su medida' % (sub, p.nombre)
                  if afuera and abs(ajuste - 1.0) < 0.01 else '%s, contorno: se mete %s mm en la placa %s' % (sub, coma(1.0 - ajuste if afuera else 9), p.nombre)))
        for q in placas:
            if q is not p:
                r.append((not dentro(l[:, 4:6], q.borde).any() and float(seg_seg(l[lat][:, [1, 2, 4, 5]], lados(q.borde)).min()) >= 1.0 - 0.01,
                          '%s, contorno: al cortar la placa %s no toca la placa %s' % (sub, p.nombre, q.nombre)))
        hondo = l[lat & (np.minimum(l[:, 3], l[:, 6]) < -FONDO + 1e-6)]
        entero.Append(barrido(l[lat][:, [1, 2, 4, 5]], 1.0))
        abierto.Append(barrido(hondo[:, [1, 2, 4, 5]], 1.0))
        alto = l[lat & (np.abs(l[:, 3] + 1.0) < 1e-6) & (np.abs(l[:, 6] + 1.0) < 1e-6)]                       # el paso por arriba de cada pestana
        for g in {tuple(np.round((*np.minimum(f[1:3], f[4:6]), *np.maximum(f[1:3], f[4:6])), 2)) for f in _unidos(alto)}:
            pestanas.append((p, g))
    entero.Simplify()
    abierto.Simplify()
    for p in placas:                                                         # en un rincon queda el redondeo de la fresa: 0,2 mm2
        falta = menos(menos(crecer(poligono(p.borde), 0.9), poligono(p.borde)), entero)
        falta = [s for s in pedazos(falta) if s.Area() / 1e12 > 0.35]
        r.append((not falta, '%s, contorno: %s' % (sub, 'la fresa llega a todo el borde de la placa ' + p.nombre if not falta else
                                                   'en la placa %s queda sin cortar un pedazo de %s mm en %s' % (p.nombre, coma(max(map(tamano, falta)), 1), lugar(max(falta, key=tamano))))))
    hoja = poligono([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    sueltos = pedazos(menos(hoja, entero))
    marco = max((s for s in sueltos if not any(s.Contains(pcbnew.VECTOR2I(nm(c[0]), nm(c[1]))) for p in placas for c in [_centro(p)])), key=lambda s: s.Area())
    firme = crecer(crecer(marco, -0.9), 0.9)
    mal, cuenta = [], {p.nombre: 0 for p in placas}
    for p, (ax, ay, bx, by) in pestanas:
        largo = math.hypot(bx - ax, by - ay)
        cuenta[p.nombre] += 1
        m, u = np.array([(ax + bx) / 2, (ay + by) / 2]), np.array([bx - ax, by - ay]) / largo
        n = np.array([-u[1], u[0]])
        if dentro(m + n * 1.5, p.borde).any():
            n = -n
        if abs(largo - 2.0 - 3.0) > 0.02:
            mal.append('una pestana de %s mm en %s' % (coma(largo - 2.0, 1), p.nombre))
        apoyo = [m + u * s + n * k for s in (-1.4, 0, 1.4) for k in (1.05, 2.0, 2.9)]
        if not all(firme.Contains(pcbnew.VECTOR2I(nm(q[0]), nm(q[1]))) for q in apoyo):
            mal.append('una pestana de %s que no agarra a la virgen, en X%.1f Y%.1f' % (p.nombre, *m))
        if not dentro(m - n * 1.05, p.borde).any():
            mal.append('una pestana de %s que no toca la placa' % p.nombre)
    r.append((not mal and all(c >= 4 for c in cuenta.values()), '%s, contorno: %s' % (sub, '; '.join(mal) if mal else ' y '.join(
        '%d pestanas en la placa %s' % (c, n) for n, c in cuenta.items()) + ', de 3 mm y todas agarradas a la virgen')))
    final = pedazos(menos(hoja, abierto))
    r.append((len(final) == 1, '%s, contorno: al terminar todo sigue en una sola pieza' % sub if len(final) == 1 else
              '%s, contorno: se sueltan %d pedazos' % (sub, len(final) - 1)))
    b = entero.BBox()
    margen = min(b.GetX() / 1e6 - x0, b.GetY() / 1e6 - y0, x1 - b.GetRight() / 1e6, y1 - b.GetBottom() / 1e6)
    r.append((margen >= 2.0, '%s, contorno: el corte queda a %s mm o mas del borde de la virgen' % (sub, coma(margen, 1))))
    return r


def _unidos(f):
    """junta los tramos seguidos que van derecho (los cortes largos vienen partidos)"""
    r = []
    for q in f:
        if len(r) and math.dist(r[-1][4:6], q[1:3]) < 1e-6 and q[10] - r[-1][10] < 1.5:
            r[-1][4:6], r[-1][10] = q[4:6], q[10]
        else:
            r.append(q.copy())
    return r


def _centro(p):
    """un punto bien adentro de la placa"""
    (x0, y0), (x1, y1) = p.borde.min(0), p.borde.max(0)
    q = np.array([(x, y) for x in np.linspace(x0, x1, 23)[1:-1] for y in np.linspace(y0, y1, 23)[1:-1]])
    q = q[dentro(q, p.borde)]
    d = seg_seg(np.hstack([q, q]), lados(p.borde)).min(1)
    return tuple(q[int(d.argmax())])


# ------------------------------------------------------------------ prueba de profundidad
def revisar_prueba(carpeta, menor):
    r, sub = [], '0_prueba'
    try:
        fs = {z: Archivo(os.path.join(carpeta, sub, '0_prueba_Z%s.nc' % coma(z))) for z in PRUEBA}
    except OSError as e:
        return [(False, '%s: falta %s' % (sub, os.path.basename(e.filename)))]
    mal = [m for a in fs.values() for m in a.mal + generales(a)]
    for k, (z, a) in enumerate(fs.items()):
        if abs(a.fondo - z) > 1e-6:
            mal.append('%s baja a %s' % (a.nombre, coma(a.fondo)))
        lazos = []
        for f in a.corte:
            if not lazos or math.dist(lazos[-1][-1][4:6], f[1:3]) > 1e-6:
                lazos.append([])
            lazos[-1].append(f)
        lazos = [np.array(l) for l in lazos]
        lazos = [l[np.hypot(l[:, 4] - l[:, 1], l[:, 5] - l[:, 2]) > 1e-9] for l in lazos]
        cajas = sorted(((*l[:, 4:6].min(0), *l[:, 4:6].max(0)) for l in lazos), key=lambda c: (-c[1], c[0]))
        w = SURCO(z)
        if len(cajas) != 3:
            mal.append('%s: no hay tres cuadraditos' % a.nombre)
            continue
        A, B, C = cajas
        if abs(A[2] - A[0] - w - 6) > 0.01 or abs(A[0] + w / 2 - 6 - 12 * k) > 0.01 or min(c[0] for c in cajas) < 5 or max(c[2] for c in cajas) > 55 or max(c[3] for c in cajas) > 20:
            mal.append('%s: el cuadrado no mide 6 mm o esta corrido' % a.nombre)
        if abs((C[0] + w / 2) - (B[2] - w / 2) - menor) > 0.011:
            mal.append('%s: entre B y C no hay %s mm' % (a.nombre, coma(menor)))
    r.append((not mal, '%s: %s' % (sub, '; '.join(mal[:4]) if mal else '4 profundidades, y entre B y C los %s mm del paso mas fino entre dos redes' % coma(menor))))
    return r


def generales(a):
    """lo que vale para cualquier archivo"""
    k = a.nombre.split('_')[-1][:-3] if '_mecha_' in a.nombre else a.nombre[0]
    mal, m = [], a.m
    lat = np.hypot(m[:, 4] - m[:, 1], m[:, 5] - m[:, 2]) > 1e-9
    baja = (m[:, 0] == 1) & ~lat & (m[:, 6] < m[:, 3]) & (m[:, 6] < 0.5)
    if k in BAJADA:
        if baja.any() and m[baja, 7].max() > BAJADA[k] + 1e-6:
            mal.append('%s: entra al material a %d mm/min' % (a.nombre, m[baja, 7].max()))
        corta = ((m[:, 0] == 1) & lat) | (m[:, 0] == 2) | (m[:, 0] == 3)
        if corta.any() and m[corta, 7].max() > AVANCE[k] + 1e-6:
            mal.append('%s: corta a %d mm/min' % (a.nombre, m[corta, 7].max()))
    else:
        mal.append('%s: no se que fresa lleva' % a.nombre)
    t = a.anunciado()
    if t is None or abs(t - max(1.0, a.minutos())) > 1.01:
        mal.append('%s: dice %s min y tarda %.0f' % (a.nombre, t, a.minutos()))
    if a.minutos() > PARTE_MAX + 0.5:
        mal.append('%s: tarda mas de una hora' % a.nombre)
    if a.fondo > FONDO + 1e-6:
        mal.append('%s: baja hasta Z %s' % (a.nombre, coma(-a.fondo)))
    dice = [n for n in a.notas if 'mapa de alturas.' in n and ('CON mapa' in n or 'SIN mapa' in n)]
    if len(dice) != 1 or ('CON mapa' in dice[0]) != (a.nombre[0] in '12'):
        mal.append('%s: no dice bien si lleva mapa de alturas' % a.nombre)
    return mal


# ------------------------------------------------------------------ una carpeta entera
def _abrir(carpeta, sub, nombres):
    d = os.path.join(carpeta, sub)
    return {f: Archivo(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith('.nc') and nombres(f)}


def _lugares(carpeta, sub, lista):
    """que placas hay en la carpeta, cada una en su lugar. (archivos fijos, placas, lazos, fallas, datos)"""
    fijos = _abrir(carpeta, sub, lambda f: f[0] in '3456')
    if '6_contorno.nc' not in fijos:
        return fijos, None, None, [(False, sub + ': falta 6_contorno.nc')], None
    huecos, mal = leer_huecos(fijos)
    todos = lazos_contorno(fijos['6_contorno.nc'])
    libres, placas, lazos, r = list(todos), [], [], []
    for nombre, archivo in lista:
        q, l, espejo = ubicar(Placa(nombre, archivo), libres, huecos)
        if q is not None:
            libres = [m for m in libres if m is not l]
            if espejo:
                r.append((False, '%s: la placa %s esta ESPEJADA' % (sub, nombre)))
            else:
                placas.append(q)
                lazos.append(l)
    if libres and not r or not placas and not r:
        r.append((False, '%s: hay un contorno que no coincide con ninguna placa' % sub))
    return fijos, placas, lazos, r, (huecos, mal, todos)


def _resto(carpeta, sub, lista):
    """todo menos los surcos"""
    fijos, placas, lazos, r, datos = _lugares(carpeta, sub, lista)
    if r:
        return r
    huecos, mal, todos = datos
    hay = [p.nombre for p in placas]
    bien = hay == [sub[5:]] if sub.startswith('solo-') else sub.split('-', 2)[2].split('-y-') == hay
    r.append((bien, '%s: %s, %s' % (sub, 'esta la placa' if len(hay) == 1 else 'estan las placas', ' y '.join(hay) + ', vista desde el cobre' if len(hay) == 1 else
                                    ' y '.join(hay) + ', vistas desde el cobre')))
    nombres = os.listdir(os.path.join(carpeta, sub))
    esperados = [a for p in placas for a in p.agujeros]
    faltan, usados = [], set()
    for a, b, d, _ in esperados:
        k = next((i for i, (u, w, e) in enumerate(huecos) if i not in usados and abs(e - d) < 0.005
                  and min(math.dist(a, u) + math.dist(b, w), math.dist(a, w) + math.dist(b, u)) < 0.02), None)
        if k is None:
            faltan.append('X%.2f Y%.2f de %s' % ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, coma(d, 1)))
        else:
            usados.add(k)
    sobran = ['X%.2f Y%.2f' % u for i, (u, w, e) in enumerate(huecos) if i not in usados]
    n = lambda f: sum(1 for a, b, d, _ in esperados if f(a, b, d))
    r.append((not faltan and not sobran, '%s: %s' % (sub, '; '.join(['faltan o estan corridos: ' + ', '.join(faltan[:4])] * bool(faltan) + ['sobran: ' + ', '.join(sobran[:4])] * bool(sobran))
              if faltan or sobran else '%d agujeros, %d ranuras y %d de tornillo, cada uno en su lugar y con su medida' % (
                  n(lambda a, b, d: a == b and d < 2.3), n(lambda a, b, d: a != b), n(lambda a, b, d: a == b and d > 2.3)))))
    if mal:
        r.append((False, '%s: %s' % (sub, '; '.join(mal[:4]))))
    ceros = {a.cero() for a in _abrir(carpeta, sub, lambda f: True).values()}
    if len(ceros) != 1 or None in ceros:
        return r + [(False, '%s: los archivos no dicen todos el mismo lugar para el cero' % sub)]
    vx, vy = ceros.pop()
    virgen = (-vx, -vy, VIRGEN[0] - vx, VIRGEN[1] - vy)
    r += revisar_contorno(sub, fijos['6_contorno.nc'], placas, lazos, virgen) if len(todos) == len(placas) else [(False, sub + ': en el contorno sobra un recorrido')]
    # lo que vale para todos los archivos de la carpeta
    mal, bajo, viajes = [], 9.0, []
    for f in sorted(nombres):
        if not f.endswith('.nc'):
            continue
        a = Archivo(os.path.join(carpeta, sub, f))
        mal += a.mal + generales(a)
        m = a.m[a.m[:, 0] < 4]
        v = m[(m[:, 0] == 0) & (np.hypot(m[:, 4] - m[:, 1], m[:, 5] - m[:, 2]) > 1e-9)]
        bajo = min(bajo, float(v[:, [3, 6]].min()))
        viajes.append(np.vstack([m[:, 1:3], m[:, 4:6]]))
    viajes = np.vstack(viajes)
    r.append((not mal, '%s: %s' % (sub, '; '.join(mal[:4]) if mal else 'GRBL entiende los %d archivos; bajadas, avances y tiempos bien, y ninguno pasa de una hora' % sum(f.endswith('.nc') for f in nombres))))
    r.append((bajo >= 1.0, '%s: los movimientos rapidos de costado van a %s mm de altura o mas' % (sub, coma(bajo, 1))))
    adentro = (viajes[:, 0] >= virgen[0] + 1).all() and (viajes[:, 0] <= virgen[2] - 1).all() and (viajes[:, 1] >= virgen[1] + 1).all() and (viajes[:, 1] <= virgen[3] - 1).all()
    r.append((bool(adentro), '%s: con el cero a %g y %g mm de los bordes, ningun movimiento se sale de la virgen' % (sub, vx, vy)))
    tornillos = n(lambda a, b, d: a == b and d > 2.3)
    quiero = {'6_contorno.nc'} | ({'5_agujeros_M3.nc'} if tornillos else set()) | {'2_limpieza_Z%s.nc' % coma(z) for z in HONDO if tornillos}
    otros = {f for f in nombres if f.endswith('.nc') and not f.startswith('1_') and '_mecha_' not in f}
    r.append((otros == quiero, '%s: estan todos los archivos%s' % (sub, '' if otros == quiero else ' MENOS ' + ', '.join(sorted(quiero ^ otros)))))
    return r


def _surcos(carpeta, sub, lista, z):
    _, placas, _, r, _ = _lugares(carpeta, sub, lista)
    if r:
        return []                                                            # ya lo dice _resto
    nombre = '1_aislacion_Z%s' % coma(z)
    fs = _abrir(carpeta, sub, lambda f: f.startswith(nombre))
    pares = [re.fullmatch(re.escape(nombre) + r'(?:_(\d+)de(\d+))?\.nc', f) for f in fs]
    if not fs or None in pares or sorted(int(q.group(1) or 1) for q in pares) != list(range(1, int(pares[0].group(2) or 1) + 1)):
        return [(False, '%s, surcos a Z %s: faltan partes' % (sub, coma(-z)))]
    limpieza = _abrir(carpeta, sub, lambda f: f == '2_limpieza_Z%s.nc' % coma(z))
    return revisar_surcos(sub, z, list(fs.values()), next(iter(limpieza.values()), None), placas, Cobre(placas))


@contextlib.contextmanager
def _callado():
    with tempfile.TemporaryFile() as f:
        sys.stdout.flush()
        sys.stderr.flush()
        viejos = [os.dup(1), os.dup(2)]
        os.dup2(f.fileno(), 1)
        os.dup2(f.fileno(), 2)
        try:
            yield
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            for i, v in enumerate(viejos):
                os.dup2(v, i + 1)
                os.close(v)


def revisar_franja(carpeta, solo, virgen):
    """la placa suelta se puede hacer en lo que sobro de su virgen, sin tocar lo ya cortado; si no, va con el cero de siempre"""
    cajas = []
    for sub in (solo, virgen):
        a = Archivo(os.path.join(carpeta, sub, '6_contorno.nc'))
        p, c = a.tramos().reshape(-1, 2), a.cero()
        cajas.append((p[:, 0].min() + c[0] - 1, p[:, 1].min() + c[1] - 1, p[:, 0].max() + c[0] + 1, p[:, 1].max() + c[1] + 1, c))
    s, v = cajas
    if s[4] == v[4]:
        return [(True, '%s: necesita una virgen nueva, con el cero en el mismo lugar' % solo)]
    aire = max(s[0] - v[2], v[0] - s[2], s[1] - v[3], v[1] - s[3])
    return [(aire >= 3, '%s: entra en lo que sobra de %s, a %s mm de lo ya cortado' % (solo, virgen, coma(aire, 1)))]


def _tarea(que, *datos):
    with _callado():
        try:
            if que == 'prueba':
                carpeta, lista = datos
                return revisar_prueba(carpeta, round(min(Cobre([Placa(n, a)]).menor for n, a in lista), 2))
            return {'resto': _resto, 'surcos': _surcos, 'franja': revisar_franja}[que](*datos)
        except (SystemExit, OSError, IndexError, ValueError, StopIteration) as e:
            return [(False, '%s: no se pudo revisar (%s: %s)' % (datos[1] if que != 'prueba' else '0_prueba', type(e).__name__, e))]


def controlar(carpeta, placas=None, procesos=4):
    """[(bien, texto)]. placas = {nombre: archivo .kicad_pcb}; si no se dicen, son las de generar.py"""
    if placas is None:
        import generar
        placas = {n: generar.ruta(n, '.kicad_pcb') for n in generar.PLACAS}
    lista = list(placas.items())
    subs = sorted(d for d in os.listdir(carpeta) if os.path.isdir(os.path.join(carpeta, d)))
    virgenes, solos = [d for d in subs if re.fullmatch(r'virgen-\d+-.+', d)], [d for d in subs if d.startswith('solo-')]
    duenio = {n: [d for d in virgenes if n in d.split('-', 2)[2].split('-y-')] for n in placas}
    juntas = {n: d[0] for n, d in duenio.items() if d and '-y-' in d[0]}
    mal = ['la placa %s esta en %d virgenes' % (n, len(d)) for n, d in duenio.items() if len(d) != 1]
    mal += ['falta 0_prueba'] * ('0_prueba' not in subs) + ['falta solo-' + n for n in juntas if 'solo-' + n not in solos]
    mal += ['sobra ' + d for d in subs if d != '0_prueba' and d not in virgenes and d[5:] not in juntas]
    r = [(not mal, 'carpetas: ' + ('; '.join(mal) if mal else 'cada placa en su virgen, y sueltas las que comparten una'))]
    if '0_prueba' not in subs:
        return r
    with ProcessPoolExecutor(procesos) as ex:
        ts = [ex.submit(_tarea, 'prueba', carpeta, lista)]
        for sub in virgenes + solos:
            ts.append(ex.submit(_tarea, 'resto', carpeta, sub, lista))
            ts += [ex.submit(_tarea, 'surcos', carpeta, sub, lista, z) for z in HONDO]
        ts += [ex.submit(_tarea, 'franja', carpeta, 'solo-' + n, d) for n, d in juntas.items() if 'solo-' + n in solos]
        return r + [q for t in ts for q in t.result()]
