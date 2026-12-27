# -*- coding: utf-8 -*-
"""Los dibujos de la guia de fresado, en SVG.

Salen de los .nc ya escritos y de las placas de KiCad: si cambia la placa, cambian solos.
"""
import functools
import math
import os
import re

import numpy as np
import pcbnew
from PIL import ImageFont

import cam

COBRE, VIDRIO, MADERA, AZUL, ROJO, GRIS, NEGRO = '#c87533', '#e3dab0', '#d3bd93', '#0b3d91', '#c81e1e', '#666', '#111'
DE_FRESA = {'1,0': '#2ca02c', '0,8': '#1f77b4', '2,0': '#7b3fa0'}
PT = 25.4 / 72                                                        # un punto de letra, en milimetros
coma = cam.coma


def corto(v):
    """un numero con coma y sin ceros de mas"""
    return ('%.2f' % v).rstrip('0').rstrip('.').replace('.', ',').replace('-', '−')


# ------------------------------------------------------------------ dibujar en milimetros de papel
_letras = {}


def ancho_texto(t, pt, negrita=True):
    if negrita not in _letras:
        _letras[negrita] = ImageFont.truetype('DejaVuSans%s.ttf' % ('-Bold' if negrita else ''), 100)
    return _letras[negrita].getlength(t) / 100 * pt * PT


class Dibujo:
    """un pedazo de la mesa de la fresadora, de (x0, y0) a (x1, y1), con la y hacia arriba. margen = (izq, arriba, der, abajo) en mm de papel"""

    def __init__(self, x0, y0, x1, y1, escala, margen=(0, 0, 0, 0)):
        self.x0, self.y1, self.e, self.m = x0, y1, escala, margen
        self.w, self.h = (x1 - x0) * escala + margen[0] + margen[2], (y1 - y0) * escala + margen[1] + margen[3]
        self.s = []

    def p(self, x, y):
        return self.m[0] + (x - self.x0) * self.e, self.m[1] + (self.y1 - y) * self.e

    @staticmethod
    def _estilo(relleno, trazo, w, guion=None):
        return ' fill="%s"' % (relleno or 'none') + (' stroke="%s" stroke-width="%.3f"' % (trazo, w) if trazo else '') + (' stroke-dasharray="%s"' % guion if guion else '')

    def poli(self, lazos, relleno=None, trazo=None, w=0.2, guion=None, fino=0.01):
        d = []
        for l in lazos:
            l = np.asarray(l, float)
            if fino:
                l = cam._simple(np.vstack([l, l[:1]]), fino)[:-1]
            if len(l) > 2:
                d.append('M' + 'L'.join('%.2f %.2f' % self.p(*q) for q in l) + 'Z')
        self.s.append('<path d="%s" fill-rule="evenodd"%s/>' % (''.join(d), self._estilo(relleno, trazo, w, guion)))

    def figura(self, s, relleno=None, trazo=None, w=0.2):
        self.poli(cam.bordes(s), relleno, trazo, w)

    def rect(self, x0, y0, x1, y1, relleno=None, trazo=None, w=0.2, guion=None):
        self.poli([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]], relleno, trazo, w, guion, 0)

    def linea(self, pts, color=NEGRO, w=0.3, guion=None):
        self.s.append('<polyline points="%s"%s stroke-linejoin="round" stroke-linecap="round"/>' % (
            ' '.join('%.2f,%.2f' % self.p(*q) for q in pts), self._estilo(None, color, w, guion)))

    def circulo(self, x, y, r, relleno=None, trazo=None, w=0.2):
        """r en milimetros de la mesa"""
        self.s.append('<circle cx="%.2f" cy="%.2f" r="%.2f"%s/>' % (self.p(x, y) + (r * self.e, self._estilo(relleno, trazo, w))))

    def texto(self, x, y, t, pt=6.5, color=NEGRO, negrita=True, lado='c', giro=0, dx=0.0, dy=0.0, fondo=None):
        """varios renglones con \\n. (x, y) en la mesa; dx, dy en milimetros de papel, dy hacia abajo. lado: i, c, d. El renglon queda centrado en y"""
        px, py = self.p(x, y)
        self.letra(px + dx, py + dy, t, pt, color, negrita, lado, giro, fondo)

    def letra(self, px, py, t, pt=6.5, color=NEGRO, negrita=True, lado='c', giro=0, fondo=None):
        ls, alto = t.split('\n'), pt * PT * 1.22
        ancho = max(ancho_texto(l, pt, negrita) for l in ls)
        g = '<g transform="translate(%.2f %.2f)%s">' % (px, py, ' rotate(%g)' % -giro if giro else '')
        if fondo:
            x = {'i': 0, 'c': -ancho / 2, 'd': -ancho}[lado]
            g += '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="0.6" fill="%s" fill-opacity="0.88"/>' % (x - 0.7, -alto * len(ls) / 2 - 0.35, ancho + 1.4, alto * len(ls) + 0.7, fondo)
        for k, l in enumerate(ls):
            g += '<text x="0" y="%.2f" font-size="%.3f" fill="%s" text-anchor="%s"%s>%s</text>' % (
                (k - (len(ls) - 1) / 2) * alto + 0.36 * pt * PT, pt * PT, color, {'i': 'start', 'c': 'middle', 'd': 'end'}[lado],
                ' font-weight="bold"' if negrita else '', l.replace('&', '&amp;').replace('<', '&lt;'))
        self.s.append(g + '</g>')

    def flecha(self, a, b, color=AZUL, w=0.35, punta=1.5):
        """en milimetros de papel"""
        (ax, ay), (bx, by) = a, b
        l = math.dist(a, b)
        ux, uy = (bx - ax) / l, (by - ay) / l
        cx, cy = bx - ux * punta, by - uy * punta
        self.s.append('<path d="M%.2f %.2fL%.2f %.2f"%s/><path d="M%.2f %.2fL%.2f %.2fL%.2f %.2fZ" fill="%s"/>' % (
            ax, ay, cx, cy, self._estilo(None, color, w), bx, by, cx - uy * punta * 0.38, cy + ux * punta * 0.38, cx + uy * punta * 0.38, cy - ux * punta * 0.38, color))

    def cota(self, a, b, t, color=NEGRO, pt=6, dx=0.0, dy=0.0):
        """una medida entre dos puntos de la mesa, con flechas de los dos lados"""
        pa, pb = self.p(*a), self.p(*b)
        m = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
        self.flecha(m, pa, color, 0.25, 1.1)
        self.flecha(m, pb, color, 0.25, 1.1)
        self.letra(m[0] + dx, m[1] + dy, t, pt, color)

    def svg(self):
        return '<svg xmlns="http://www.w3.org/2000/svg" width="%.2fmm" height="%.2fmm" viewBox="0 0 %.2f %.2f" font-family="DejaVu Sans">%s</svg>' % (
            self.w, self.h, self.w, self.h, ''.join(self.s))


def al_lado(*ds, aire=8.0):
    """varios dibujos en un renglon, apoyados abajo"""
    w, h, r, x = sum(d.w for d in ds) + aire * (len(ds) - 1), max(d.h for d in ds), [], 0.0
    for d in ds:
        r.append('<g transform="translate(%.2f %.2f)">%s</g>' % (x, h - d.h, ''.join(d.s)))
        x += d.w + aire
    return '<svg xmlns="http://www.w3.org/2000/svg" width="%.2fmm" height="%.2fmm" viewBox="0 0 %.2f %.2f" font-family="DejaVu Sans">%s</svg>' % (w, h, w, h, ''.join(r))


# ------------------------------------------------------------------ los .nc
class Nc:
    """un archivo ya escrito. cortes = [(x0, y0, x1, y1, z)], vueltas = [(x, y, radio)], pinchazos = [(x, y)]"""

    def __init__(self, ruta):
        self.nombre = os.path.basename(ruta)
        with open(ruta, encoding='ascii') as f:
            self.texto = f.read()

    @functools.cached_property
    def minutos(self):
        return cam.minutos(self.texto)

    def __getattr__(self, n):                                         # se lee recien cuando hace falta: son muchos y no se dibujan todos
        if n not in ('cortes', 'vueltas', 'pinchazos'):
            raise AttributeError(n)
        self._leer()
        return self.__dict__[n]

    def _leer(self):
        self.cortes, self.vueltas, self.pinchazos = [], [], []
        x = y = 0.0
        z, modo, solo = 10.0, '0', True
        for l in re.sub(r'\(.*?\)', '', self.texto).splitlines():
            w = dict(re.findall(r'([GXYZIJ])(-?[\d.]+)', re.sub(r'\bG(?:21|90|17|94|4)\b', '', l)))
            if not w:
                continue
            modo = w.get('G', modo)
            nx, ny, nz = float(w.get('X', x)), float(w.get('Y', y)), float(w.get('Z', z))
            if modo in '23' and 'I' in w:
                self.vueltas.append((round(x + float(w['I']), 3), round(y + float(w['J']), 3), round(math.hypot(float(w['I']), float(w['J'])), 3)))
            elif modo == '1' and (nx, ny) != (x, y):
                self.cortes.append((x, y, nx, ny, max(z, nz)))
                solo = False
            elif modo == '0':
                if solo and z < 0:
                    self.pinchazos.append((x, y))
                solo = True
            x, y, z = nx, ny, nz

    def barrido(self, r, hasta=0.0, error=8000):
        """todo lo que saca una fresa de radio r en los cortes que bajan a `hasta` o mas"""
        s = pcbnew.SHAPE_POLY_SET()
        for x0, y0, x1, y1, z in self.cortes:
            if z <= hasta:
                pcbnew.SHAPE_SEGMENT(pcbnew.VECTOR2I(cam.nm(x0), cam.nm(y0)), pcbnew.VECTOR2I(cam.nm(x1), cam.nm(y1)), cam.nm(2 * r)).TransformToPolygon(s, error, pcbnew.ERROR_INSIDE)
        s.Simplify()
        return s


class Trabajo:
    """una carpeta de .nc con sus placas: todo lo que muestran los dibujos y las tablas"""

    def __init__(self, carpeta, t, z=0.12):
        self.t, self.carpeta, self.z = t, os.path.join(carpeta, t['carpeta']), z
        self.nombres = sorted(f for f in os.listdir(self.carpeta) if f.endswith('.nc'))
        self.nc = {f: Nc(os.path.join(self.carpeta, f)) for f in self.nombres}
        self.j = cam.Juego(t['lista'])
        self.w, self.h = self.j.caja[2:]
        self.agujeros = {}                                            # {fresa: [(x, y)]}, y las ranuras aparte
        self.ranuras = []                                             # [(fresa, figura, (x, y))]
        for f in self.nombres:
            if '_mecha_' in f:
                d, a = f.split('_')[-1][:-3], self.nc[f]
                self.agujeros[d] = a.pinchazos
                s = a.barrido(float(d.replace(',', '.')) / 2, -cam.FONDO)
                for q in cam.partes(s):
                    c = q.BBox().Centre()
                    self.ranuras.append((d, q, (c.x / 1e6, c.y / 1e6)))
        self.tornillos = sorted({(x, y, r + cam.GRANDE / 2) for f in self.nombres if f.startswith('5_') for x, y, r in self.nc[f].vueltas})
        self.contorno = self.nc['6_contorno.nc']
        self.pestanas = []                                            # el medio de cada una y hacia donde va el corte
        for x0, y0, x1, y1, z_ in self.contorno.cortes:
            if abs(z_ + cam.PESTANA_Z) < 1e-6:
                p = self.pestanas[-1] if self.pestanas else None
                if p and math.dist(p[2:], (x0, y0)) < 1e-6:
                    p[2:] = [x1, y1]
                else:
                    self.pestanas.append([x0, y0, x1, y1])
        self.pestanas = sorted({tuple(round(v, 2) for v in p) for p in self.pestanas})

    def archivos(self, comienzo):
        return [f for f in self.nombres if f.startswith(comienzo)]

    def cuenta(self, fresa):
        """cuantos agujeros y ranuras hace una fresa, en palabras"""
        n, r = len(self.agujeros[fresa]), sum(q[0] == fresa for q in self.ranuras)
        return ' y '.join([cuantas(n, 'agujero')] * bool(n) + [cuantas(r, 'alargado')] * bool(r))

    def tarda(self, comienzo=''):
        """minutos de los archivos de esta profundidad que empiezan asi, y de los que sirven para todas"""
        return sum(self.nc[f].minutos for f in self.archivos(comienzo) if '_Z' not in f or '_%s' % cam.zeta(self.z) in f)

    def surcos(self):
        """(lo que saca la punta en V, lo que saca la limpieza)"""
        if not hasattr(self, '_surcos'):
            a, b = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
            for f in self.archivos('1_aislacion_' + cam.zeta(self.z)):
                a.Append(self.nc[f].barrido(cam.surco(self.z) / 2))
            for f in self.archivos('2_limpieza_' + cam.zeta(self.z)):
                b.Append(self.nc[f].barrido(cam.LIMPIA / 2))
            a.Simplify()
            self._surcos = a, b
        return self._surcos

    def pintar(self, d, contorno=True):
        """la placa como queda en la maquina, sobre un dibujo que ya tiene el cobre de fondo"""
        for s in self.surcos():
            d.figura(s, VIDRIO)
        for f, pts in self.agujeros.items():
            for x, y in pts:
                d.circulo(x, y, float(f.replace(',', '.')) / 2, 'white')
        for _, s, _ in self.ranuras:
            d.figura(s, 'white')
        for x, y, r in self.tornillos:
            d.circulo(x, y, r, 'white')
        if contorno:
            d.figura(self.contorno.barrido(cam.GRANDE / 2, -cam.FONDO), 'white', '#7a5a3a', 0.1)


def textos_cobre(t):
    """los textos hechos en el cobre: [(texto, x, y, ancho, alto, giro para leerlo)] en la mesa"""
    r = []
    for nombre, archivo, esquina, giro in t['lista']:
        with cam.copia(archivo) as suelta:
            b = cam.fresado.armar([(suelta, esquina, giro)])
        for g in b.GetDrawings():
            if g.GetLayer() == pcbnew.F_Cu and hasattr(g, 'GetShownText'):
                q = g.GetBoundingBox()
                c = q.Centre()
                r.append((g.GetText(), (c.x - cam.fresado.CERO.x) / 1e6, (cam.fresado.CERO.y - c.y) / 1e6, q.GetWidth() / 1e6, q.GetHeight() / 1e6, round(g.GetTextAngleDegrees()) % 360))
    return r


# ------------------------------------------------------------------ fresas
def _fresa(x, alto, tipo, ancho=2.0):
    """una fresa de punta hacia abajo, centrada en x: el vastago mide 3,175 y se dibuja mas ancha para que se vea. tipo: 'v' o el diametro"""
    k = alto / 38.0
    v = 3.175 / 2 * k * ancho
    borde = ' stroke="#555" stroke-width="0.2"'
    if tipo == 'v':
        a, c = alto - 5.9 * k, alto - 19 * k
        return ('<rect x="%.2f" y="0" width="%.2f" height="%.2f" fill="#c4c8cc"%s/><path d="M%.2f %.2fH%.2f" stroke="#555" stroke-width="0.2"/>'
                '<path d="M%.2f %.2fH%.2fL%.2f %.2fZ" fill="#1f5fbf"%s/><path d="M%.2f %.2fH%.2fL%.2f %.2fZ" fill="#5a55b5"/>') % (
                    x - v, 2 * v, a, borde, x - v, c, x + v, x - v, a, x + v, x, alto, borde, x, a, x + v, x, alto)
    r = max(tipo / 2 * k * ancho, 0.35)
    a, b = alto - 21 * k, alto - 17 * k
    s = ('<rect x="%.2f" y="0" width="%.2f" height="%.2f" fill="#c4c8cc"%s/><path d="M%.2f %.2fH%.2fL%.2f %.2fH%.2fZ" fill="#7a4fb0"%s/>'
         '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="#1f5fbf"/>') % (x - v, 2 * v, a, borde, x - v, a, x + v, x + r, b, x - r, borde, x - r, b, 2 * r, alto - b)
    n = max(4, int((alto - b) / (1.6 * r)))
    for i in range(n):
        y0, y1 = b + (alto - b) * i / n, b + (alto - b) * (i + 1) / n
        s += '<path d="M%.2f %.2fL%.2f %.2fM%.2f %.2fL%.2f %.2f" stroke="#cfe0ff" stroke-width="0.12"/>' % (x - r, y0, x + r, y1, x + r, y0, x - r, y1)
    return s


def icono(tipo, alto=19.0):
    return '<svg xmlns="http://www.w3.org/2000/svg" width="6mm" height="%.1fmm" viewBox="0 0 6 %.1f">%s</svg>' % (alto + 0.4, alto + 0.4, _fresa(3, alto, tipo))


def fresas(lista):
    """las fresas en el orden en que se usan. lista = [('v' o diametro, nombre, para que)]"""
    paso, alto = 40.0, 40.0
    d = Dibujo(0, 0, paso * len(lista), 60, 1)
    for i, (tipo, nombre, uso) in enumerate(lista):
        x = paso * (i + 0.5)
        d.s.append(_fresa(x, alto, tipo))
        if tipo == 'v':
            d.letra(x + 5.2, alto - 2, '30°', 6, NEGRO, False)
        d.letra(x, alto + 5.5, nombre, 7.5)
        d.letra(x, alto + 14.5, uso, 6.5, '#1f5fbf', False)
    return d.svg()


# ------------------------------------------------------------------ cada dibujo
def _virgen(t, escala, margen=(0, 0, 0, 0)):
    """la virgen entera, con el cero de este trabajo"""
    vx, vy = t['cero']
    d = Dibujo(-vx, -vy, cam.VIRGEN[0] - vx, cam.VIRGEN[1] - vy, escala, margen)
    d.rect(-vx, -vy, cam.VIRGEN[0] - vx, cam.VIRGEN[1] - vy, COBRE, '#7a5a3a', 0.3)
    return d


def tapa(ts, titulos, ancho=150.0):
    """las virgenes una al lado de la otra, como quedan"""
    e = min((ancho - 10 * (len(ts) - 1)) / len(ts) / cam.VIRGEN[0], 0.95)
    ds = []
    for t, titulo in zip(ts, titulos):
        d = _virgen(t.t, e, (0, 0, 0, 11))
        t.pintar(d)
        d.letra(d.w / 2, d.h - 5, titulo, 8)
        ds.append(d)
    return al_lado(*ds, aire=10)


def prueba(carpeta, ancho=110.0):
    """los cuatro grupos de la prueba de profundidad, de los archivos"""
    e, h = ancho / 60.0, 25.0
    d = Dibujo(0, 0, 60, h, e, (23, 2, 23, 14))
    d.rect(0, 0, 60, h, COBRE, NEGRO, 0.25)
    for k, z in enumerate(cam.PRUEBA):
        a = Nc(os.path.join(carpeta, '0_prueba', '0_prueba_%s.nc' % cam.zeta(z)))
        d.figura(a.barrido(cam.surco(z) / 2, error=2000), VIDRIO)
        x = np.array([c[:4] for c in a.cortes]).reshape(-1, 2)
        alto, bajo = x[x[:, 1] > 10], x[x[:, 1] < 10]
        (cx, cy), y = (alto.min(0) + alto.max(0)) / 2, (bajo[:, 1].min() + bajo[:, 1].max()) / 2
        d.texto(cx, cy, 'A', 8)
        for s, letra in ((-1, 'B'), (1, 'C')):
            d.texto(cx + s * 1.6, y, letra, 6)
        d.texto(cx, 21, '%d: −%s' % (k + 1, coma(z)), 6.5)
        d.texto(cx, 0, 'abrió este →\narchivos %s' % cam.zeta(cam.HONDO[k]), 5.6, AZUL, False, dy=6)
    d.circulo(0, 0, 0.7, ROJO)
    d.texto(0, 0, 'cero X Y\nde la prueba', 5.8, ROJO, lado='d', dx=-2, dy=2.5)
    return d.svg()


def punto_z(t):
    """donde se hace siempre el cero Z: cerca de (8; 8), sobre cobre que no toca ninguna fresa, asi vale igual al principio y al final"""
    if not hasattr(t, 'cero_z'):
        q = [(x0, y0, x1, y1, cam.surco(t.z) / 2 + 1.2) for f in t.archivos('1_aislacion_' + cam.zeta(t.z)) for x0, y0, x1, y1, _ in t.nc[f].cortes]
        q += [(x0, y0, x1, y1, cam.GRANDE / 2 + 1.5) for x0, y0, x1, y1, _ in t.contorno.cortes]
        q += [(x, y, x, y, float(f.replace(',', '.')) / 2 + 1.5) for f, pts in t.agujeros.items() for x, y in pts]
        q += [(x, y, x, y, h + cam.CABEZA + 6) for x, y, h in t.tornillos]
        q = np.array(q)
        q = q[(np.minimum(q[:, 0], q[:, 2]) < 30) & (np.minimum(q[:, 1], q[:, 3]) < 30)]
        a, u, lejos = q[:, :2], q[:, 2:4] - q[:, :2], q[:, 4]
        largo = np.maximum((u ** 2).sum(1), 1e-12)
        mejor = None
        for p in ((x / 2, y / 2) for x in range(8, 33) for y in range(8, 33)):
            s = np.clip(((p - a) * u).sum(1) / largo, 0, 1)
            falta = max(0.0, (lejos - np.hypot(*(a + s[:, None] * u - p).T)).max())
            precio = round(8 * falta + math.dist(p, (8, 8)), 3)
            if mejor is None or precio < mejor[0]:
                mejor = precio, p
        t.cero_z = mejor[1]
    return t.cero_z


def ceros(ts, ancho=150.0):
    """donde va el cero en cada virgen, el punto del cero Z y las esquinas que hay que mirar en el aire"""
    ds = []
    e = min((ancho - 26 * len(ts)) / len(ts) / cam.VIRGEN[0], 0.62)
    for t in ts:
        d = _virgen(t.t, e, (17, 6, 9, 13))
        (vx, vy), (vw, vh) = t.t['cero'], cam.VIRGEN
        usado, costado = t.t['libre'][1], t.t['libre'][0]
        if usado > -vy + 0.1 or costado > -vx + 0.1:                  # lo que sobro arriba de otras placas, o al lado
            x1, y1 = (costado, vh - vy) if costado > -vx + 0.1 else (vw - vx, usado)
            d.rect(-vx, -vy, x1, y1, '#e9e2d6', '#7a5a3a', 0.2)
            d.texto((x1 - vx) / 2, (y1 - vy) / 2, 'esta parte\nya se cortó', 7, GRIS, False, giro=90 if (x1 + vx) * e < ancho_texto('ya se cortó', 7, False) + 2 else 0)
        for p in t.j.placas:
            d.poli([p['contorno']], '#dd9f6b', 'white', 0.35, fino=0)
            medida = np.ptp(p['contorno'], axis=0)
            z = punto_z(t)
            largo = ancho_texto(p['nombre'], 7) / 2 + 1
            c = _adentro(p['contorno'], (z[0] + 8 / e, z[1]), (largo + 8) / e)      # el nombre, si entra sin tapar el cartel del cero Z
            parado = int(medida[1] > 1.6 * medida[0])
            if c and abs(c[parado] - p['contorno'][:, parado]).min() * e > largo * 0.9:
                d.texto(*c, p['nombre'], 7, 'white', giro=90 if parado else 0)
        d.rect(0, 0, t.w, t.h, None, AZUL, 0.25, '1.2 0.9')
        for x, y in ((t.w, 0), (t.w, t.h), (0, t.h)):
            d.circulo(x, y, 0.85 / e, AZUL)
        z = punto_z(t)
        d.circulo(*z, 1.2 / e, 'none', ROJO, 0.5)
        px, py = d.p(*z)
        d.letra(px + 3, py - 0.2, 'cero Z', 6.5, ROJO, lado='i', fondo='white')
        d.circulo(0, 0, 1.1 / e, ROJO)
        (px, py), (bx, by) = d.p(0, 0), d.p(-vx, -vy)                 # las dos medidas, desde los bordes de la virgen
        d.linea([(0, 0), (0, -vy - 6 / e)], ROJO, 0.2)
        d.linea([(0, 0), (-vx - 6 / e, 0)], ROJO, 0.2)
        d.flecha((bx - 3, by + 4.5), (px, by + 4.5), ROJO, 0.25, 1.0)
        d.letra(bx - 4, by + 4.5, corto(vx) + ' mm', 6, ROJO, lado='d')
        d.flecha((bx - 4.5, by + (2 if by - py < 6 else 0)), (bx - 4.5, py), ROJO, 0.25, 1.0)
        d.letra(bx - 6, (by + py) / 2 - (0 if by - py > 6 else 1), corto(vy) + ' mm', 6, ROJO, lado='d')
        d.letra(d.m[0] + vw * e / 2 + 6, by + 4.5, 'adelante', 6, NEGRO, False)
        d.letra(d.m[0] + vw * e / 2, d.h - 3, ('virgen %d' % t.t['virgen']) if t.t['virgen'] else t.t['carpeta'] + '/', 7.5)
        ds.append(d)
    return al_lado(*ds, aire=6)


def _adentro(c, evitar=(-99, -99), radio=0.0):
    """el lugar mas ancho de un poligono, lejos de otro texto, y si hay varios iguales, el mas centrado"""
    (x0, y0), (x1, y1) = c.min(0), c.max(0)
    q = np.array([(x, y) for x in np.linspace(x0, x1, 41)[1:-1] for y in np.linspace(y0, y1, 41)[1:-1]])
    a, b = c, np.roll(c, -1, 0)
    cruza = (a[:, 1] > q[:, 1:2]) != (b[:, 1] > q[:, 1:2])
    with np.errstate(divide='ignore', invalid='ignore'):
        x = a[:, 0] + (q[:, 1:2] - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0])
    q = q[(cruza & (q[:, :1] < x)).sum(1) % 2 == 1]
    u = b - a
    s = np.clip(((q[:, None] - a) * u).sum(-1) / (u ** 2).sum(1), 0, 1)
    d = np.hypot(*np.moveaxis(q[:, None] - a - s[..., None] * u, -1, 0)).min(1)
    d *= np.hypot(*(q - evitar).T) > radio
    if not d.any():
        return None
    q = q[d > 0.9 * d.max()]
    return tuple(q[int(np.hypot(*(q - ((x0 + x1) / 2, (y0 + y1) / 2)).T).argmin())])


def finos(t, cuantos=3):
    """[(x, y)] de los pasos mas finos entre dos redes, bien repartidos"""
    paso = cam.separacion(t.j.redes)
    todo, r = pcbnew.SHAPE_POLY_SET(), []
    for q in cam.partes(t.j.redes):
        q = cam.crecer(q, paso / 2 + 0.006)
        if todo.OutlineCount():
            r += [(c.x / 1e6, c.y / 1e6) for c in (z.BBox().Centre() for z in cam.partes(cam.cruce(q, todo)))]
        todo.Append(q)
    elegidos = r[:1]
    while r and len(elegidos) < cuantos:
        p = max(r, key=lambda p: min(math.dist(p, q) for q in elegidos))
        if min(math.dist(p, q) for q in elegidos) < 12:
            break
        elegidos.append(p)
    return paso, elegidos


def que_mirar(t):
    """lo que conviene mirar en la placa terminada: [(texto, [(x, y, medio ancho, medio alto)])]"""
    r = []
    for texto, x, y, w, h, giro in textos_cobre(t.t):
        r.append(('«%s» se lee %s' % (texto, 'derecho' if giro % 180 == 0 else 'de costado, no al revés'), [(x, y, w / 2 + 0.4, h / 2 + 0.4)]))
    paso, donde = finos(t)
    r.append(('los pasos más finos, de %s mm: con lupa, sin ningún hilo de cobre' % corto(paso), [p + (0.4, 0.4) for p in donde]))
    if t.tornillos:
        r.append(('aro sin cobre: ahí apoya la cabeza del tornillo', [(x, y, h + cam.CABEZA) + (h + cam.CABEZA,) for x, y, h in t.tornillos[:2]]))
    if t.ranuras:
        q = [s.BBox() for _, s, _ in t.ranuras]
        x0, x1 = min(b.GetLeft() for b in q) / 1e6, max(b.GetRight() for b in q) / 1e6
        y0, y1 = min(b.GetY() for b in q) / 1e6, max(b.GetBottom() for b in q) / 1e6
        r.append(('agujeros alargados: %d' % len(t.ranuras), [((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2)]))
    una = []                                                          # una pestana por placa, la de mas arriba
    for p in t.j.placas:
        c = cam.crecer(cam.figura([p['contorno']]), cam.GRANDE)
        una.append(max(((a + c_) / 2, (b + d) / 2, 1.2, 1.2) for a, b, c_, d in t.pestanas if c.Collide(pcbnew.VECTOR2I(cam.nm((a + c_) / 2), cam.nm((b + d) / 2)), 0)))
    r.append(('pestañas: 3 mm sin cortar, %d por placa' % (len(t.pestanas) // len(t.j.placas)), una))
    return r


def _numeros(d, t, notas, abajo):
    """un numero azul cerca de cada cosa, donde no tape ningun surco, y abajo lo que quiere decir"""
    s, puestos = t.surcos()[0], []
    r = 2.0 / d.e                                                     # radio del numero, en milimetros de la mesa
    tapa = [(x, y, h) for f, q in t.agujeros.items() for x, y in q for h in [0.6]] + [(x, y, h + cam.CABEZA) for x, y, h in t.tornillos]
    for k, (texto, donde) in enumerate(notas, 1):
        for x, y, mw, mh in donde:
            mejor = None
            for a in range(24):
                ca, sa = math.cos(a * math.pi / 12), math.sin(a * math.pi / 12)
                radio = mw if mw == mh else min(mw / max(abs(ca), 1e-6), mh / max(abs(sa), 1e-6))     # hasta el borde de lo senalado
                for lejos in (0.8, 1.6, 2.6, 3.8, 5.2, 7.0):
                    px, py = x + ca * (radio + r + lejos), y + sa * (radio + r + lejos)
                    if not (-2.0 + r < px < t.w + 2.0 - r and -2.0 + r < py < t.h + 2.0 - r):
                        continue
                    aire = min([math.sqrt(s.SquaredDistance(pcbnew.VECTOR2I(cam.nm(px), cam.nm(py)), False)) / 1e6] + [math.dist((px, py), h[:2]) - h[2] for h in tapa])
                    falta = max(0, r + 0.15 - aire) * 4 + sum(8 for q in puestos if math.dist(q, (px, py)) < 2.4 * r) + lejos * 0.5
                    if mejor is None or falta < mejor[0]:
                        mejor = falta, px, py, radio
            if mejor is None:
                continue
            _, px, py, radio = mejor
            puestos.append((px, py))
            l = math.dist((px, py), (x, y))
            d.linea([(px, py), (x + (px - x) * radio / l, y + (py - y) * radio / l)], AZUL, 0.35)
            d.circulo(px, py, r, 'white', AZUL, 0.35)
            d.texto(px, py, str(k), 6.5, AZUL)
    y = d.h - abajo + 9
    for k, (texto, _) in enumerate(notas, 1):
        d.s.append('<circle cx="5" cy="%.2f" r="1.8" fill="white" stroke="%s" stroke-width="0.35"/>' % (y, AZUL))
        d.letra(5, y, str(k), 6, AZUL)
        d.letra(8.5, y, texto, 7.5, NEGRO, False, 'i')
        y += 4.7


def queda(t, ancho=160.0, alto=232.0):
    """como tiene que verse la virgen al terminar"""
    notas = que_mirar(t)
    o, abajo = 3.6, 10 + 4.7 * len(notas)
    e = min(ancho / (t.w + 2 * o), (alto - abajo) / (t.h + 2 * o))
    sobra = max(ancho_texto(q, 7.5, False) + 10 for q, _ in notas) - (t.w + 2 * o) * e
    d = Dibujo(-o, -o, t.w + o, t.h + o, e, (max(0, sobra) / 2, 1, max(0, sobra) / 2, abajo))
    d.rect(-o, -o, t.w + o, t.h + o, COBRE)
    t.pintar(d)
    d.letra(d.w / 2, d.h - abajo + 3, 'adelante', 6.5, NEGRO, False)
    _numeros(d, t, notas, abajo)
    return d


def agujeros(t, ancho=160.0, alto=232.0):
    """donde baja cada fresa, el contorno y las pestanas"""
    items = []                                                        # la leyenda, en los renglones que haga falta
    for a in [a for a in t.nombres if '_mecha_' in a]:
        f = a.split('_')[-1][:-3]
        items.append((DE_FRESA[f], '%s  azul %s: %s' % (a[0], f, t.cuenta(f))))
    if t.tornillos:
        items.append((DE_FRESA['2,0'], '5  azul 2,0: %s' % cuantas(len(t.tornillos), 'de tornillo', '')))
    items.append((None, '6  azul 2,0: contorno'))
    o, sep = 3.0, 7.0
    cabe = max(60.0, min(ancho, (alto - 24) / (t.h + 2 * o) * (t.w + 2 * o)))
    renglones, x = [[]], 0.0
    for c, q in items:
        l = ancho_texto(q, 6.5, False) + sep
        if renglones[-1] and x + l > cabe:
            renglones.append([])
            x = 0.0
        renglones[-1].append((c, q, l))
        x += l
    arriba = 4.0 * len(renglones) + 3
    e = min(ancho / (t.w + 2 * o), (alto - arriba - 6) / (t.h + 2 * o))
    sobra = max(1.0, (60 - (t.w + 2 * o) * e) / 2)
    d = Dibujo(-o, -o, t.w + o, t.h + o, e, (sobra, arriba, sobra, 6))
    y = 2.0
    for r in renglones:
        x = d.w / 2 - (sum(l for _, _, l in r) - sep + 3.2) / 2
        for c, q, l in r:
            if c:
                d.s.append('<circle cx="%.2f" cy="%.2f" r="1.2" fill="%s" stroke="#111" stroke-width="0.08"/>' % (x + 1.2, y, c))
            else:
                d.s.append('<path d="M%.2f %.2fh3" stroke="%s" stroke-width="0.4" stroke-dasharray="1.2 0.6"/>' % (x - 0.6, y, DE_FRESA['2,0']))
            d.letra(x + 3.2, y, q, 6.5, NEGRO, False, 'i')
            x += l
        y += 4.0
    for p in t.j.placas:
        d.poli([p['contorno']], '#ecd3bd', NEGRO, 0.25, fino=0)
    d.figura(cam.cruce(t.surcos()[0], t.j.placa), '#e2d6ac')
    for f, pts in t.agujeros.items():
        for x, y in pts:
            d.circulo(x, y, max(float(f.replace(',', '.')) / 2, 0.42), DE_FRESA[f], NEGRO, 0.08)
    for f, s, _ in t.ranuras:
        d.figura(s, DE_FRESA[f], NEGRO, 0.08)
    for x, y, r in t.tornillos:
        d.circulo(x, y, r, DE_FRESA['2,0'], NEGRO, 0.1)
    for p in t.j.placas:
        v = cam.bordes(cam.crecer(cam.figura([p['contorno']]), cam.GRANDE / 2, cam.FILO))[0]
        d.poli([v], None, DE_FRESA['2,0'], 0.35, '1.4 0.9', 0)
    for x0, y0, x1, y1 in t.pestanas:
        l = math.dist((x0, y0), (x1, y1))
        ux, uy, a = (x1 - x0) / l, (y1 - y0) / l, cam.PESTANA / 2
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        d.poli([[(mx + ux * a * i - uy * k, my + uy * a * i + ux * k) for i, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]], '#222', fino=0)
    d.letra(d.w / 2, d.h - 2, 'adelante', 6.5, NEGRO, False)
    return d


def cuantas(n, que, s='s'):
    return '%d %s%s' % (n, que, '' if n == 1 else s)


def grilla(t):
    """(ancho, alto, puntos en X, puntos en Y) del mapa de alturas: un punto cada 10 mm, mas o menos"""
    w, h = math.ceil(t.w - 1e-6), math.ceil(t.h - 1e-6)
    return w, h, max(3, int(round(w / 10)) + 1), max(3, int(round(h / 10)) + 1)


def mapa(ts, ancho=150.0):
    """la grilla de puntos del mapa de alturas en cada virgen"""
    ds = []
    e = min((ancho - 34 * len(ts)) / len(ts) / cam.VIRGEN[0], 0.6)
    for t in ts:
        d = _virgen(t.t, e, (4, 2, 28, 19))
        w, h, nx, ny = grilla(t)
        for p in t.j.placas:
            d.poli([p['contorno']], '#dd9f6b', 'white', 0.25, fino=0)
        d.rect(0, 0, w, h, None, AZUL, 0.3)                           # el contorno de las placas es solo una guia: todavia no se corto nada
        for x in np.linspace(0, w, nx):
            for y in np.linspace(0, h, ny):
                d.circulo(x, y, 0.75 / e * 0.8, AZUL)
        d.circulo(0, 0, 1.5 / e * 0.75, ROJO)
        x1, y1 = cam.VIRGEN[0] - t.t['cero'][0], cam.VIRGEN[1] - t.t['cero'][1]
        y = (h + y1) / 2 if y1 - h > 15 else h * 0.62                 # la cinta va arriba, si hay lugar, lejos de los puntos
        px, py = d.p(x1, y)
        d.s.append('<rect x="%.2f" y="%.2f" width="9" height="2.4" fill="#b9c0c8" stroke="#555" stroke-width="0.2"/>' % (px - 2.6, py - 1.2))
        d.letra(px + 7.6, py, 'cinta de\naluminio y\ncocodrilo,\nafuera', 5.6, NEGRO, False, 'i')
        px, by = d.p(0, -t.t['cero'][1])
        d.flecha((px, by + 3.6), (px, d.p(0, 0)[1] + 1.3), ROJO, 0.3, 1.2)
        d.letra(px - 2, by + 5.6, 'primero toca acá, en el cero', 6, ROJO, lado='i')
        d.letra(d.m[0] + cam.VIRGEN[0] * e / 2, d.h - 7, ('Virgen %d: ' % t.t['virgen'] if t.t['virgen'] else '') + 'Border 0 / 0 / %d / %d' % (w, h), 6.5, AZUL)
        d.letra(d.m[0] + cam.VIRGEN[0] * e / 2, d.h - 3, 'Probe grid %d / %d' % (nx, ny), 6.5, AZUL)
        ds.append(d)
    return al_lado(*ds, aire=2)
