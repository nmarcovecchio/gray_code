# -*- coding: utf-8 -*-
"""De las placas de KiCad a los archivos .nc listos para Candle, sin pasar por FlatCAM.

    cam.todo(carpeta)     escribe 0_prueba/, una carpeta por virgen (virgen-1-principal-y-brazo/, virgen-2-luces/) y una por
                          cada placa suelta (solo-principal/, solo-brazo/), por si hay que rehacer una sola
    cam.trabajos()        la lista de esas carpetas, con lo que va en cada una

Fresas, profundidades, avances y formato ya anduvieron en otras placas, con la misma maquina y las mismas fresas.
Las placas salen vistas desde el cobre, como quedan sobre la mesa: no hay que espejar nada. El cero esta en la esquina de
abajo a la izquierda de lo que se fresa junto. Despues se controla todo con revisar_nc.py, que no usa nada de lo que se calcula aca.

Surcos: pasadas a distancia fija del cobre. Donde dos cobres estan tan cerca que la pasada siguiente ya no
entra, en el medio quedaria un hilo de cobre: ahi se agregan repasos, y solo ahi.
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

import fresado
import proyecto

# ---- la punta en V y los surcos
PUNTA, MEDIO = 0.1, math.radians(15)            # 0,1 mm de punta y 30 grados: el surco mide 0,1 + 2 x profundidad x tan 15
PRUEBA = (0.06, 0.09, 0.12, 0.15)               # prueba de profundidad, de izquierda a derecha
HONDO = (0.09, 0.12, 0.15, 0.18)                # surcos y limpieza: la que dio la prueba mas 0,03
LADO, SOLAPE = 0.43, 0.15                       # cobre que se saca a cada lado, y cuanto se pisan dos pasadas como minimo
COBRE, FLOJO = 0.035, 0.02                      # espesor del cobre; los repasos alcanzan aunque se corte 0,02 menos hondo
HILO, MIGA = 0.3, 0.3                           # cobre suelto mas angosto (mm) o mas chico (mm2) que esto: se saca, porque se despega
# ---- las otras fresas
LIMPIA, LIMPIA_PASO = 1.0, 0.6                  # limpieza con la azul 1,0, pisando 40 %
CABEZA = proyecto.TORNILLO                      # aro sin cobre alrededor de los agujeros M3: ahi apoya la cabeza del tornillo
FONDO = 1.8                                     # agujeros, ranuras, tornillos y contorno: 0,2 mas que la placa
MECHAS = {0.8: 30, 1.0: 60, 1.2: 60, 1.6: 60}   # fresas que hacen de mecha y su bajada, mm/min
GRANDE = 2.0                                    # fresa de los agujeros M3 y del contorno
RANURA_Z = 0.2                                  # lo que baja por vuelta en las ranuras
ESPIRAL_Z, ESPIRAL_F = 0.36, 100                # agujeros M3: lo que baja por vuelta y avance
CONTORNO_Z, CONTORNO_F, CONTORNO_BAJA = 0.4, 100, 40
PESTANA, PESTANA_Z = 3.0, 1.0                   # pestanas: ancho, y profundidad a la que pasa la fresa por arriba
# ---- movimientos
AVANCE, BAJADA, BAJADA_PRUEBA = 150, 50, 40     # mm/min, punta en V y limpieza
GIRO, ARRANQUE = 10000, 4                       # vueltas del husillo y segundos hasta que llega
TRAMO = 2.0                                     # corte mas largo sin partir: asi el mapa de alturas de Candle lo sigue
SEGURO, ACERCA, ARRIBA = 2.0, 1.0, 10.0         # viaje entre cortes; hasta aca baja rapido; altura al terminar
RAPIDO_XY, RAPIDO_Z = 1000, 600                 # mm/min, lo que da la maquina
PARTE_MAX = 60                                  # minutos: la aislacion va en partes de esto o menos
# ---- la virgen
VIRGEN, MARGEN = (100.0, 150.0), (5.0, 7.0)     # tamano, y donde va el cero contado desde su esquina de abajo a la izquierda
ORILLA = 3.0                                    # virgen que tiene que quedar como minimo por fuera del corte
NOMBRES = {'principal': 'placa principal', 'brazo': 'placa del brazo', 'luces': 'placa de luces'}

NUMERO = {1.0: 3, 0.8: 4}                       # numero de archivo de cada mecha: la 1,0 va primero porque ya esta puesta
RED, FILO = pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, pcbnew.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS
FINO = 2000                                     # nanometros: error de los arcos hechos con rectas

surco = lambda z: PUNTA + 2 * z * math.tan(MEDIO)
nm = lambda v: int(round(v * 1e6))


def coma(v, n=2):
    return ('%.*f' % (n, v)).replace('.', ',')


def zeta(z):
    return 'Z' + coma(z)


def pasadas(z):
    """distancia al cobre de cada pasada de la punta en V"""
    w = surco(z)
    n = math.ceil((LADO - w) / (w * (1 - SOLAPE))) + 1
    return [w / 2 + k * (LADO - w) / (n - 1) for k in range(n)]


def radio_abajo(z):
    """medio surco en el fondo del cobre, cortando FLOJO menos hondo: con esto se decide que no quede ningun hilo"""
    return PUNTA / 2 + (z - FLOJO - COBRE) * math.tan(MEDIO)


# ------------------------------------------------------------------ figuras: SHAPE_POLY_SET de KiCad, en nanometros
def figura(poligonos=()):
    s = pcbnew.SHAPE_POLY_SET()
    for p in poligonos:
        s.AddOutline(_cadena(p))
    return s


def _cadena(pts):
    c = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts:
        c.Append(pcbnew.VECTOR2I(nm(x), nm(y)))
    c.SetClosed(True)
    return c


def _puntos(c):
    return np.array([(p.x, p.y) for p in (c.CPoint(k) for k in range(c.PointCount()))], float).reshape(-1, 2) / 1e6


def crecer(s, d, esquinas=RED):
    q = pcbnew.SHAPE_POLY_SET(s)
    if d > 0:
        q.Inflate(nm(d), esquinas, FINO)
    elif d < 0:
        q.Deflate(nm(-d), esquinas, FINO)
    return q


def menos(a, b):
    q = pcbnew.SHAPE_POLY_SET(a)
    q.BooleanSubtract(b)
    return q


def mas(*s):
    q = pcbnew.SHAPE_POLY_SET(s[0])
    for b in s[1:]:
        q.Append(b)
    q.Simplify()
    return q


def cruce(a, b):
    q = pcbnew.SHAPE_POLY_SET(a)
    q.BooleanIntersection(b)
    return q


def abrir(s, r=0.005):
    """saca lo que es mas angosto que 2 r. Un hilo de 0,01 mm cortando FLOJO menos hondo ya no existe a la profundidad nominal"""
    return crecer(crecer(s, -r), r)


def area(s):
    return s.Area() / 1e12


def partes(s):
    """cada pedazo suelto, con sus huecos"""
    for i in range(s.OutlineCount()):
        q = pcbnew.SHAPE_POLY_SET()
        q.AddOutline(s.Outline(i))
        for j in range(s.HoleCount(i)):
            q.AddHole(s.Hole(i, j), 0)
        yield q


def bordes(s):
    """todos los bordes, los de afuera y los de los huecos: [puntos], cerrados sin repetir el primero"""
    r = []
    for i in range(s.OutlineCount()):
        for c in [s.Outline(i)] + [s.Hole(i, j) for j in range(s.HoleCount(i))]:
            p = _puntos(c)
            if len(p) > 2:
                r.append(p)
    return r


def barrido(pts, r):
    """lo que saca una fresa de radio r que recorre los puntos"""
    s = pcbnew.SHAPE_POLY_SET()
    v = [pcbnew.VECTOR2I(nm(x), nm(y)) for x, y in pts]
    for a, b in zip(v, v[1:]):
        pcbnew.SHAPE_SEGMENT(a, b, nm(2 * r)).TransformToPolygon(s, FINO, pcbnew.ERROR_INSIDE)
    s.Simplify()
    return s


def largo(p):
    return float(np.hypot(*np.diff(p, axis=0).T).sum())


# ------------------------------------------------------------------ las placas
@contextlib.contextmanager
def copia(archivo):
    """una copia suelta de la placa. KiCad traba el proyecto que abre: si varios procesos abren el mismo, alguno se cuelga"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        yield shutil.copy(archivo, d)


class Juego:
    """lo que se fresa junto, visto desde el cobre: milimetros, cero abajo a la izquierda, y hacia arriba"""

    def __init__(self, lista):
        """lista = [(nombre, archivo .kicad_pcb, esquina, giro)]"""
        self.placas, self.agujeros = [], []
        self.redes, letras = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
        for nombre, archivo, esquina, giro in lista:
            with copia(archivo) as suelta:
                b = fresado.armar([(suelta, esquina, giro)])
            cobre, texto, borde = (pcbnew.SHAPE_POLY_SET() for _ in range(3))
            for p in b.GetPads():
                if p.IsOnLayer(pcbnew.F_Cu) and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                    p.TransformShapeToPolygon(cobre, pcbnew.F_Cu, 0, FINO, pcbnew.ERROR_OUTSIDE)
                self._agujero(p, nombre)
            for t in b.GetTracks():
                t.TransformShapeToPolygon(cobre, pcbnew.F_Cu, 0, FINO, pcbnew.ERROR_OUTSIDE)
            for z in b.Zones():
                z.TransformSolidAreasShapesToPolygon(pcbnew.F_Cu, cobre)
            for d in b.GetDrawings():
                if d.GetLayer() == pcbnew.F_Cu:
                    if hasattr(d, 'TransformTextToPolySet'):
                        d.TransformTextToPolySet(texto, 0, FINO, pcbnew.ERROR_OUTSIDE)
                    else:
                        d.TransformShapeToPolygon(texto, pcbnew.F_Cu, 0, FINO, pcbnew.ERROR_OUTSIDE)
            if not b.GetBoardPolygonOutlines(borde, False) or borde.OutlineCount() != 1:
                raise SystemExit('%s: el contorno no cierra, o hay mas de uno' % nombre)
            self.redes.Append(self._maquina(cobre))
            letras.Append(self._maquina(texto))
            c = _limpio(bordes(self._maquina(borde))[0])
            self.placas.append({'nombre': nombre, 'contorno': c, 'version': b.GetTitleBlock().GetRevision()})
        self.redes.Simplify()
        self.cobre = mas(self.redes, letras)
        self.placa = figura(p['contorno'] for p in self.placas)
        q = np.vstack([p['contorno'] for p in self.placas])
        self.caja = tuple(map(float, q.min(0))) + tuple(map(float, q.max(0)))
        self.titulo = 'Cuadro Gray, ' + ' y '.join('%s v%s' % (nombre_placa(p['nombre']), p['version']) for p in self.placas)

    @staticmethod
    def _maquina(s):
        """de las coordenadas de KiCad a las de la fresadora"""
        t, c = pcbnew.SHAPE_POLY_SET(), fresado.CERO

        def pasar(cad):
            q = pcbnew.SHAPE_LINE_CHAIN()
            for k in range(cad.PointCount()):
                p = cad.CPoint(k)
                q.Append(pcbnew.VECTOR2I(p.x - c.x, c.y - p.y))
            q.SetClosed(True)
            return q
        for i in range(s.OutlineCount()):
            j = t.AddOutline(pasar(s.Outline(i)))
            for h in range(s.HoleCount(i)):
                t.AddHole(pasar(s.Hole(i, h)), j)
        t.Simplify()
        return t

    def _agujero(self, p, placa):
        if not p.GetDrillSizeX():
            return
        h = p.GetEffectiveHoleShape()                               # un segmento con ancho: en un agujero redondo, de largo cero
        a, b, c = h.GetSeg().A, h.GetSeg().B, fresado.CERO
        a, b = ((round((q.x - c.x) / 1e6, 4), round((c.y - q.y) / 1e6, 4)) for q in (a, b))
        self.agujeros.append({'placa': placa, 'a': a, 'b': b, 'ancho': round(h.GetWidth() / 1e6, 3), 'cobre': p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH})

    def redondos(self, d):
        return [h['a'] for h in self.agujeros if h['a'] == h['b'] and h['ancho'] == d]

    def ranuras(self):
        return [h for h in self.agujeros if h['a'] != h['b']]

    def grandes(self):
        """los que se hacen en espiral: los de tornillo"""
        return [h for h in self.agujeros if h['a'] == h['b'] and h['ancho'] > GRANDE + 0.3]


def nombre_placa(n):
    return NOMBRES.get(n, 'placa ' + n)


def _limpio(p):
    """saca los puntos repetidos y los que estan en el medio de una recta"""
    r = []
    for k in range(len(p)):
        a, b, c = p[k - 1], p[k], p[(k + 1) % len(p)]
        if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) > 1e-6:
            r.append(b)
    return np.array(r)


def separacion(s):
    """la distancia mas chica entre dos cobres"""
    n, a, b = s.OutlineCount(), 0.0, 1.0
    while b - a > 0.0005:
        m = (a + b) / 2
        if crecer(s, m).OutlineCount() < n:
            b = m
        else:
            a = m
    return round(2 * a, 2)


# ------------------------------------------------------------------ surcos
def _denso(p, paso, cerrado=True):
    """agrega puntos para que no haya dos seguidos a mas de `paso`"""
    q = np.vstack([p, p[:1]]) if cerrado else p
    r = []
    for a, b in zip(q, q[1:]):
        n = max(1, math.ceil(math.dist(a, b) / paso))
        r.append(a + (b - a) * (np.arange(n) / n)[:, None])
    if not cerrado:
        r.append(q[-1:])
    return np.vstack(r)


def _adentro(p, s):
    """cuales de los puntos p caen dentro de la figura s (chica)"""
    d = np.zeros(len(p), bool)
    for c in bordes(s):
        a, b = c, np.roll(c, -1, 0)
        cruza = (a[:, 1] > p[:, 1:2]) != (b[:, 1] > p[:, 1:2])
        with np.errstate(divide='ignore', invalid='ignore'):
            x = a[:, 0] + (p[:, 1:2] - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0])
        d ^= ((cruza & (p[:, :1] < x)).sum(1) % 2).astype(bool)
    return d


def _caja(s):
    b = s.BBox()
    return b.GetX() / 1e6, b.GetY() / 1e6, b.GetRight() / 1e6, b.GetBottom() / 1e6


def _trozos(vueltas, falta, r):
    """los pedazos de cada vuelta desde donde la fresa toca lo que falta sacar"""
    zonas = [_caja(z) + (z,) for z in (crecer(q, r + 0.004) for q in falta)]
    r = []
    for v in vueltas:
        p = _denso(v, 0.02)
        si = np.zeros(len(p), bool)
        for x0, y0, x1, y1, z in zonas:
            k = np.flatnonzero((p[:, 0] >= x0) & (p[:, 0] <= x1) & (p[:, 1] >= y0) & (p[:, 1] <= y1))
            if len(k):
                si[k] |= _adentro(p[k], z)
        if si.all():
            r.append(np.vstack([p, p[:1]]))
            continue
        k = np.flatnonzero(si)
        if not len(k):
            continue
        n, corte = len(p), np.flatnonzero(np.diff(k) > 6)                    # huecos de menos de 0,1 mm no cortan el pedazo
        grupos = [list(g) for g in np.split(k, corte + 1)]
        if len(grupos) > 1 and grupos[0][0] + n - grupos[-1][-1] <= 6:       # el primero y el ultimo son el mismo
            grupos[0] = [i - n for i in grupos.pop()] + grupos[0]
        for g in grupos:
            r.append(p[np.arange(g[0] - 1, g[-1] + 2) % n])
    return r


def _sueltos(s):
    """las tiras finas y las migas de cobre que no estan agarradas a nada"""
    r = pcbnew.SHAPE_POLY_SET()
    for q in partes(s):
        if area(q) < MIGA:
            r.Append(q)
            continue
        for t in partes(menos(q, crecer(crecer(q, -HILO / 2), HILO / 2 + 0.003))):
            b = t.BBox()
            if max(b.GetWidth(), b.GetHeight()) > nm(0.25):                  # si no, es solo la punta de una esquina
                r.Append(t)
    return r


def aislar(j, z):
    """(vueltas cerradas, repasos, todo lo que desaparece con las pistas adentro): por donde va el centro de la punta en V. Al terminar
    no queda nada de cobre a menos de LADO de las pistas, ni tiras finas ni migas"""
    d, r = pasadas(z), radio_abajo(z)
    vueltas, hecho = [], pcbnew.SHAPE_POLY_SET()
    for k in d:
        g = crecer(j.cobre, k)
        vueltas += [(p, k) for p in bordes(g)]
        hecho.Append(menos(crecer(g, r), crecer(g, -r)))
    hecho.Simplify()
    bueno = crecer(crecer(j.cobre, surco(z) / 2), -r)                        # las pistas, con los rincones que la punta no alcanza
    va, repasos = crecer(j.cobre, d[-1] + r), []                             # va: todo lo que tiene que desaparecer
    for _ in range(8):
        va = mas(va, _sueltos(menos(menos(j.placa, va), hecho)))             # sacar una tira puede dejar suelta otra miga
        falta = [q for q in partes(abrir(menos(menos(va, bueno), hecho))) if area(q) > 2e-4]      # menos que eso es una mota de 0,01 mm
        if not falta:
            return vueltas, repasos, mas(va, hecho)
        for p, b in _repasar(j, falta, d, r):
            repasos.append(p)
            hecho.Append(b)
        hecho.Simplify()
    raise SystemExit('Queda cobre sin sacar cerca de X%.1f Y%.1f' % _caja(max(falta, key=area))[:2])


def _repasar(j, falta, d, r):
    """[(recorrido, lo que saca)] para cubrir lo que falta, siguiendo el borde del cobre a distancias intermedias"""
    paso, hechos = d[1] - d[0], []
    niveles = [(a + b) / 2 for a, b in zip(d, d[1:])]                        # en el medio de dos pasadas: los hilos
    for k in range(8):                                                       # mas lejos: las tiras y las migas
        niveles += [d[-1] + (k + 1) * paso, d[-1] + (k + 0.5) * paso]
    for e in niveles:
        if not falta:
            break
        cajas = np.array([_caja(q) for q in falta])
        for t in sorted(_trozos(bordes(crecer(j.cobre, e)), falta, r), key=len, reverse=True):
            t = _simple(t)
            (x0, y0), (x1, y1) = t.min(0) - r, t.max(0) + r
            cerca = np.flatnonzero((cajas[:, 0] <= x1) & (cajas[:, 2] >= x0) & (cajas[:, 1] <= y1) & (cajas[:, 3] >= y0))
            b = barrido(t, r)
            if sum(area(cruce(b, falta[k])) for k in cerca) > 5e-5:
                hechos.append((t, b))
                for k in cerca:
                    falta[k] = menos(falta[k], b)
        falta = [p for q in falta for p in partes(abrir(q))]
    return hechos


def _simple(p, error=0.002):
    """la misma linea con menos puntos"""
    p = np.asarray(p, float)
    if len(p) < 3:
        return p
    queda, pila = {0, len(p) - 1}, [(0, len(p) - 1)]
    while pila:
        a, b = pila.pop()
        if b - a < 2:
            continue
        u, q = p[b] - p[a], p[a + 1:b] - p[a]
        l2 = float(u @ u)
        t = np.clip(q @ u / l2, 0, 1) if l2 else np.zeros(len(q))
        d = np.hypot(*(q - t[:, None] * u).T)
        k = int(d.argmax())
        if d[k] > error:
            k += a + 1
            queda.add(k)
            pila += [(a, k), (k, b)]
    return p[sorted(queda)]


class Vecino:
    """distancia de un punto al borde del cobre"""

    def __init__(self, s):
        q = bordes(s)
        self.a = np.vstack(q)
        self.u = np.vstack([np.roll(p, -1, 0) - p for p in q])
        self.l2 = np.maximum((self.u ** 2).sum(1), 1e-18)
        self.medio, self.radio = self.a + self.u / 2, np.sqrt(self.l2) / 2

    def distancias(self, p):
        c = p.mean(0)
        k = np.hypot(*(self.medio - c).T) - self.radio < 1.6 + np.hypot(*(p - c).T).max()
        a, u, l2 = self.a[k], self.u[k], self.l2[k]
        if not len(a):
            return np.full(len(p), 9.0)
        q = p[:, None] - a
        t = np.clip((q * u).sum(-1) / l2, 0, 1)
        return np.sqrt(((q - t[..., None] * u) ** 2).sum(-1)).min(1)


class Orden:
    """en que orden se corta, para levantar la fresa lo menos posible.

    De una vuelta se pasa a la de al lado cortando derecho, si ese corto camino va por donde el cobre igual se saca."""
    ENLACE, VOLVER = 1.0, 5.0            # mm: corte mas largo para pasar de una a otra; lo que se desanda como mucho

    def __init__(self, j, z, vueltas, repasos, va):
        self.cobre, self.minimo = Vecino(j.cobre), surco(z) / 2
        self.borde, self.radio = Vecino(va), radio_abajo(z)
        lazos = [_denso(p, 0.5) for p, _ in vueltas]
        cortos = [t for t in repasos if largo(t) <= 1.0]
        largos = [t for t in repasos if largo(t) > 1.0]
        self.piezas = [(p, True) for p in self._con_desvios(lazos, cortos, largos)] + [(t, False) for t in largos]
        v = [p if cerrado else p[[0, -1]] for p, cerrado in self.piezas]
        self.v = np.vstack(v)
        self.de = np.repeat(np.arange(len(v)), [len(p) for p in v])
        self.i = np.concatenate([np.arange(len(p)) for p in v])
        self.libre = np.ones(len(self.v), bool)

    def pasa(self, a, b):
        """de a hasta b se puede ir cortando: ni toca el cobre que queda ni raya el que no se saca"""
        p = a + (b - a) * np.linspace(0, 1, max(3, math.ceil(math.dist(a, b) / 0.04) + 1))[:, None]
        return self.cobre.distancias(p).min() >= self.minimo - 0.004 and self.borde.distancias(p).min() >= self.radio - 0.012

    def _con_desvios(self, lazos, cortos, largos):
        """los repasos de menos de 1 mm se hacen de paso: la fresa sale de la vuelta, los corta y vuelve"""
        v = np.vstack(lazos)
        de = np.repeat(np.arange(len(lazos)), [len(p) for p in lazos])
        i = np.concatenate([np.arange(len(p)) for p in lazos])
        desvios = {}
        for t in cortos:
            hecho = False
            for t in (t, t[::-1]):
                d = np.hypot(*(v - t[0]).T)
                for k in np.argsort(d)[:12]:
                    if d[k] < 0.6 and self.pasa(v[k], t[0]):
                        vuelta = [t[:-1][::-1]] if not self.pasa(t[-1], v[k]) else []
                        desvios.setdefault(de[k], {}).setdefault(i[k], []).extend([t] + vuelta + [v[k:k + 1]])
                        hecho = True
                        break
                if hecho:
                    break
            if not hecho:
                largos.append(t)
        r = []
        for n, p in enumerate(lazos):
            if n in desvios:
                q, desde = [], 0
                for k in sorted(desvios[n]):
                    q += [p[desde:k + 1]] + desvios[n][k]
                    desde = k + 1
                p = np.vstack(q + [p[desde:]])
            r.append(p)
        return r

    def recorrido(self):
        """[(puntos, viene cortando desde el anterior)]"""
        r, fin, quedan = [], np.zeros(2), len(self.piezas)
        while quedan:
            paso = self._enlace(r[-1][0]) if r else None
            if paso is None:
                k = np.flatnonzero(self.libre)
                k = k[np.hypot(*(self.v[k] - fin).T).argmin()]
                antes = np.zeros((0, 2))
            else:
                antes, k = paso
            n, i = self.de[k], self.i[k]
            p, cerrado = self.piezas[n]
            if cerrado:
                p = np.vstack([p[i:], p[:i + 1]])
            elif i:
                p = p[::-1]
            if len(antes):
                r[-1] = (np.vstack([r[-1][0], antes]), r[-1][1])
            r.append((p, paso is not None))
            self.libre[self.de == n] = False
            fin = p[-1]
            quedan -= 1
        return r

    def _enlace(self, ultimo):
        """(lo que se desanda, vertice al que se pasa) o None si conviene levantar"""
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(ultimo, axis=0).T))])
        atras = np.flatnonzero(s[-1] - s <= self.VOLVER)[::-1]               # volviendo por donde vino
        ramas = [(ultimo[atras], (s[-1] - s)[atras])]
        if math.dist(ultimo[0], ultimo[-1]) < 1e-9:                          # y si es una vuelta, siguiendo de largo
            ade = np.flatnonzero(s <= self.VOLVER)
            ramas.append((ultimo[ade], s[ade]))
        k = np.flatnonzero(self.libre)
        c = ultimo[-1]
        k = k[(np.abs(self.v[k] - c) <= self.VOLVER + self.ENLACE).all(1)]
        if not len(k):
            return None
        mejores = []
        for rama, (p, cuesta) in enumerate(ramas):
            d = np.sqrt(((p[:, None] - self.v[k]) ** 2).sum(-1))
            costo = np.where(d <= self.ENLACE, d + cuesta[:, None], np.inf)
            f = costo.argmin(0)                                              # el mejor punto de salida para cada llegada
            for n in np.argsort(costo[f, np.arange(len(k))])[:25]:
                if np.isfinite(costo[f[n], n]):
                    mejores.append((costo[f[n], n], rama, f[n], k[n]))
        for _, rama, f, k in sorted(mejores)[:40]:
            p = ramas[rama][0]
            if self.pasa(p[f], self.v[k]):
                return p[1:f + 1], k
        return None


# ------------------------------------------------------------------ G-code
class Nc:
    """un archivo para Candle: solo ordenes de GRBL, sin acentos y con renglones de menos de 120 letras"""

    def __init__(self, titulo, notas, alto=SEGURO):
        self.notas, self.alto = [titulo] + list(notas), alto
        self.l = ['G21 G90 G17 G94', 'G0 Z%.3f' % alto, 'M3 S%d' % GIRO, 'G4 P%d' % ARRANQUE]
        self.f, self.xy = None, (0.0, 0.0)

    def _avance(self, f):
        t, self.f = '' if f == self.f else ' F%d' % f, f
        return t

    def ir(self, x, y):
        self.l.append('G0 X%.3f Y%.3f' % (x, y))
        self.xy = (x, y)

    def bajar(self, z, f, cerca=True):
        if cerca:
            self.l.append('G0 Z%.3f' % ACERCA)
        self.l.append('G1 Z%.3f%s' % (z, self._avance(f)))

    def subir(self):
        self.l.append('G0 Z%.3f' % self.alto)

    def cortar(self, x, y, f, z=None):
        """derecho hasta (x, y), partido en tramos cortos; con z, bajando de a poco"""
        x0, y0 = self.xy
        n = max(1, math.ceil(math.hypot(x - x0, y - y0) / TRAMO - 1e-9)) if z is None else 1
        for k in range(1, n + 1):
            a = '' if z is None else ' Z%.3f' % z
            self.l.append('G1 X%.3f Y%.3f%s%s' % (x0 + (x - x0) * k / n, y0 + (y - y0) * k / n, a, self._avance(f)))
        self.xy = (x, y)

    def texto(self):
        cuerpo = self.l + ['M5', 'G0 Z%.3f' % ARRIBA, 'G0 X0 Y0', 'M2']
        notas = [self.notas[0], 'Tiempo estimado: %s al 100 por ciento de avance' % reloj(minutos('\n'.join(cuerpo)))] + self.notas[1:]
        t = '\n'.join(['(%s)' % n for n in notas] + cuerpo) + '\n'
        for renglon in t.splitlines():
            if len(renglon) > 118 or not renglon.isascii():
                raise SystemExit('Renglon que Candle no puede mandar: ' + renglon)
        return t


def minutos(texto):
    """lo que tarda un archivo al 100 % de avance"""
    x = y = 0.0
    z, f, modo, t = ARRIBA, 100.0, '0', 0.0
    for r in re.sub(r'\(.*?\)', '', texto).splitlines():
        w = dict(re.findall(r'([XYZIJFPG])(-?[\d.]+)', re.sub(r'\bG(?:21|90|17|94)\b', '', r)))
        if w.get('G') == '4':
            t += float(w['P']) / 60
            continue
        modo, f = w.get('G', modo), float(w.get('F', f))
        if not set(w) & set('XYZ'):
            continue
        nx, ny, nz = float(w.get('X', x)), float(w.get('Y', y)), float(w.get('Z', z))
        d = math.hypot(nx - x, ny - y)
        if modo in '23':
            d = 2 * math.pi * math.hypot(float(w.get('I', 0)), float(w.get('J', 0)))
        t += max(d / RAPIDO_XY, abs(nz - z) / RAPIDO_Z) if modo == '0' else math.hypot(d, nz - z) / f
        x, y, z = nx, ny, nz
    return t


def reloj(m):
    m = max(1, int(round(m)))
    return '%d h %02d min' % (m // 60, m % 60) if m >= 60 else '%d min' % m


VISTA = 'Vista desde el cobre: no hay que espejar nada.'


def nota_cero(cero, mapa):
    """donde va el cero en la virgen. revisar_nc.py lo lee de aca para ver que nada se salga"""
    return ['Cero X Y en la virgen: a %s mm del borde izquierdo y a %s mm del borde de abajo.' % tuple('%g' % v for v in cero),
            'Cero Z con la sonda sobre el cobre. %s mapa de alturas.' % ('CON' if mapa else 'SIN')]


def _recto(p):
    """saca los puntos que sobran en el medio de una recta"""
    return _simple(p, 0.0006)


def escribir_aislacion(j, z, cero):
    """{nombre: texto}: en partes de PARTE_MAX minutos o menos, cortadas donde la fresa puede levantarse"""
    lista = [(_recto(p), junto) for p, junto in Orden(j, z, *aislar(j, z)).recorrido()]
    cuanto = [largo(p) / AVANCE + (0.0 if junto else 0.04) for p, junto in lista]
    n = max(1, math.ceil(sum(cuanto) / (PARTE_MAX - 1)))
    d = pasadas(z)
    while True:
        grupos, suma, meta = [[]], 0.0, sum(cuanto) / n
        for q, c in zip(lista, cuanto):
            if grupos[-1] and len(grupos) < n and suma + c / 2 > meta * len(grupos):
                grupos.append([])
            grupos[-1].append(q)
            suma += c
        r = {}
        for k, g in enumerate(grupos, 1):
            parte = [] if n == 1 else ['Parte %d de %d. Mandar las partes en orden, con el mapa de alturas activado en cada una.' % (k, n)]
            nc = Nc('%s - aislacion, punta en V de 30 grados y 0,1 mm a -%s mm' % (j.titulo, coma(z)), parte + [
                'Surco de %s mm, %d pasadas que sacan %s mm a cada lado del cobre, y repasos en los pasos finos.' % (coma(surco(z), 3), len(d), coma(LADO)),
                VISTA] + nota_cero(cero, True))
            for m, (p, junto) in enumerate(g):
                if m == 0 or not junto:
                    if m:
                        nc.subir()
                    nc.ir(*p[0])
                    nc.bajar(-z, BAJADA)
                else:
                    nc.cortar(*p[0], AVANCE)
                for q in p[1:]:
                    nc.cortar(*q, AVANCE)
            nc.subir()
            r['1_aislacion_%s%s.nc' % (zeta(z), '' if n == 1 else '_%dde%d' % (k, n))] = nc.texto()
        if max(minutos(t) for t in r.values()) <= PARTE_MAX:
            return r
        n += 1


def aros(j):
    """[(centro, radio del agujero, figura a limpiar)] de cada agujero de tornillo"""
    r = []
    for h in j.grandes():
        a = [(h['a'][0] + (h['ancho'] / 2 + CABEZA) * math.cos(k * math.pi / 90), h['a'][1] + (h['ancho'] / 2 + CABEZA) * math.sin(k * math.pi / 90))
             for k in range(180)]
        r.append((h['a'], h['ancho'] / 2, menos(cruce(figura([a]), crecer(j.placa, -0.3)), crecer(j.cobre, 0.01))))
    return r


def escribir_limpieza(j, z, cero):
    nc = Nc('%s - limpieza, fresa azul 1,0 mm a -%s mm' % (j.titulo, coma(z)), [
        'Saca el cobre donde apoya la cabeza de cada tornillo. No toca las pistas.', VISTA] + nota_cero(cero, True))
    for centro, radio, zona in _cercanos(aros(j), lambda a: a[0]):
        k = 0
        while True:
            lazos = [p for p in bordes(crecer(zona, -(LIMPIA / 2 + k * LIMPIA_PASO))) if largo(np.vstack([p, p[:1]])) > 0.3]
            lazos = [p for p in lazos if np.hypot(*(p - centro).T).max() + LIMPIA / 2 - LIMPIA_PASO > radio]      # mas adentro ya es el agujero
            if not lazos:
                break
            for p in lazos:
                p = _simple(np.vstack([p, p[:1]]))
                i = int(np.hypot(*(p[:-1] - nc.xy).T).argmin())
                p = np.vstack([p[i:-1], p[:i + 1]])
                nc.ir(*p[0])
                nc.bajar(-z, BAJADA)
                for q in p[1:]:
                    nc.cortar(*q, AVANCE)
                nc.subir()
            k += 1
    return {'2_limpieza_%s.nc' % zeta(z): nc.texto()}


def _cercanos(lista, donde):
    """de cada uno al mas cercano, y despues se deshacen los cruces"""
    lista, r, fin = list(lista), [], (0, 0)
    while lista:
        k = min(range(len(lista)), key=lambda i: math.dist(donde(lista[i]), fin))
        r.append(lista.pop(k))
        fin = donde(r[-1])
    p = [(0, 0)] + [donde(q) for q in r]
    mejora = True
    while mejora:
        mejora = False
        for a in range(1, len(p) - 1):
            for b in range(a + 1, len(p)):
                sigue = p[b + 1] if b + 1 < len(p) else (0, 0)
                if math.dist(p[a - 1], p[b]) + math.dist(p[a], sigue) < math.dist(p[a - 1], p[a]) + math.dist(p[b], sigue) - 1e-6:
                    p[a:b + 1] = p[a:b + 1][::-1]
                    r[a - 1:b] = r[a - 1:b][::-1]
                    mejora = True
    return r


def pista_ranura(h, fresa):
    """vuelta del centro de la fresa por dentro de una ranura: puntos, cerrada"""
    (x0, y0), (x1, y1) = h['a'], h['b']
    r, g = (h['ancho'] - fresa) / 2, math.atan2(y1 - y0, x1 - x0)
    n = 8 if r > 0 else 1
    p = [(x + r * math.cos(g + s * math.pi / 2 + k * math.pi / n), y + r * math.sin(g + s * math.pi / 2 + k * math.pi / n))
         for x, y, s in ((x1, y1, -1), (x0, y0, 1)) for k in range(n + 1)]
    return p + p[:1]


def escribir_mechas(j, cero):
    """un archivo por fresa. Las ranuras van al final del de su fresa, que es la mas gruesa que entra"""
    ranuras = {}
    for h in j.ranuras():
        f = [d for d in NUMERO if d <= h['ancho'] + 1e-6]
        if not f:
            raise SystemExit('Ranura de %s mm de ancho: no entra ninguna fresa' % coma(h['ancho']))
        ranuras.setdefault(max(f), []).append(h)
    medidas = {h['ancho'] for h in j.agujeros if h['a'] == h['b']} - {h['ancho'] for h in j.grandes()}
    if medidas - set(NUMERO):
        raise SystemExit('Agujeros de %s mm: no hay archivo para esa fresa' % ', '.join(map(coma, sorted(medidas - set(NUMERO)))))
    r = {}
    for d in sorted(medidas | set(ranuras)):
        pts, rs = _cercanos(j.redondos(d), lambda p: p), ranuras.get(d, [])
        que = ['%d agujeros' % len(pts)] * bool(pts) + ['%d ranuras' % len(rs) if len(rs) > 1 else '1 ranura'] * bool(rs)
        nc = Nc('%s - %s, fresa azul %s mm' % (j.titulo, ' y '.join(que), coma(d, 1)),
                ['Tambien sirve la dorada de la misma medida. Baja hasta -%s mm.' % coma(FONDO, 1), VISTA] + nota_cero(cero, False))
        for x, y in pts:
            nc.ir(x, y)
            nc.bajar(-FONDO, MECHAS[d])
            nc.subir()
        for h in _cercanos(rs, lambda h: h['a']):
            p = pista_ranura(h, d)
            nc.l.append('(ranura de %s x %s mm, bajando %s mm por vuelta)' % (coma(math.dist(h['a'], h['b']) + h['ancho'], 1), coma(h['ancho'], 1), coma(RANURA_Z, 1)))
            total, z = sum(math.dist(a, b) for a, b in zip(p, p[1:])), 0.0
            nc.ir(*p[0])
            nc.bajar(0.0, MECHAS[d])
            while z > -FONDO + 1e-9:                                         # baja de a poco mientras da la vuelta
                hasta, s = max(-FONDO, z - RANURA_Z), 0.0
                for a, b in zip(p, p[1:]):
                    s += math.dist(a, b)
                    nc.cortar(*b, MECHAS[d], z + (hasta - z) * s / total)
                z = hasta
            for q in p[1:]:                                                  # y una ultima vuelta pareja en el fondo
                nc.cortar(*q, MECHAS[d])
            nc.subir()
        r['%d_mecha_%s.nc' % (NUMERO[d], coma(d, 1))] = nc.texto()
    return r


def escribir_tornillos(j, cero):
    hs = _cercanos(j.grandes(), lambda h: h['a'])
    if not hs:
        return {}
    nc = Nc('%s - agujeros de tornillo en espiral, fresa azul 2,0 mm' % j.titulo, [
        'La misma fresa sigue con el contorno.', VISTA] + nota_cero(cero, False))
    for h in hs:
        (x, y), r = h['a'], (h['ancho'] - GRANDE) / 2
        nc.ir(x + r, y)
        nc.bajar(ESPIRAL_Z, BAJADA)
        n = math.ceil(FONDO / ESPIRAL_Z - 1e-9)
        for k in range(n + 1):
            nc.l.append('G2 X%.3f Y%.3f Z%.3f I%.3f J0%s' % (x + r, y, 0 - FONDO * k / n, -r, nc._avance(ESPIRAL_F)))
        nc.l.append('G2 X%.3f Y%.3f I%.3f J0' % (x + r, y, -r))              # la ultima vuelta empareja el fondo
        nc.subir()
    return {'5_agujeros_M3.nc': nc.texto()}


# ------------------------------------------------------------------ contorno
def marco(j, virgen):
    """la virgen que queda alrededor cuando ya se corto todo, y que esta bien agarrada. virgen = (x0, y0, x1, y1)"""
    x0, y0, x1, y1 = virgen
    s = menos(figura([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]), crecer(j.placa, GRANDE, FILO))
    q = crecer(crecer(s, -0.9), 0.9)                                         # sin los cuellos de menos de 1,8 mm
    return max(partes(q), key=area)


def poner_pestanas(j, virgen):
    """[(placa, vuelta del centro de la fresa, [(lado, distancia desde el comienzo del lado)])]. Cada pestana agarra a la
    virgen: nunca a la otra placa ni a un lugar que se va a cortar"""
    agarre, tramo, r = marco(j, virgen), PESTANA + GRANDE, GRANDE / 2
    lista = []
    for placa in sorted(j.placas, key=lambda p: area(figura([p['contorno']]))):          # primero la mas chica
        c = placa['contorno']
        v = _limpio(bordes(crecer(figura([c]), r, FILO))[0])
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(v, np.roll(v, -1, 0))) > 0:
            v = v[::-1]                                                                  # en el sentido del reloj
        i = int((v[:, 0] + v[:, 1]).argmin())
        v = np.roll(v, -i, 0)
        lados = []
        for n, (a, b) in enumerate(zip(v, np.roll(v, -1, 0))):
            l, u = math.dist(a, b), (b - a) / max(math.dist(a, b), 1e-9)
            fuera = np.array([-u[1], u[0]])                                              # en el sentido del reloj, afuera queda a la izquierda
            sirve = []
            for s in np.arange(tramo / 2 + r + 0.5, l - tramo / 2 - r - 0.5 + 1e-6, 0.25):
                m = a + u * s
                q = [m + u * h + fuera * k for h, k in ((-tramo / 2, r), (tramo / 2, r), (tramo / 2, r + 2.0), (-tramo / 2, r + 2.0))]
                if area(menos(figura([q]), agarre)) < 0.02:
                    sirve.append(s)
            if sirve:
                lados.append((n, l, sirve))
        puestas = []
        if not lados:
            raise SystemExit('%s: ningun lado tiene de donde agarrarse' % placa['nombre'])
        mira = {n: int(round(math.atan2(*(v[(n + 1) % len(v)] - v[n])[::-1]) / (math.pi / 2))) % 4 for n, _, _ in lados}
        for d in range(4):                                                               # una arriba, una abajo y una a cada costado,
            de = [q for q in lados if mira[q[0]] == d]                                   # en el medio del tramo mas largo
            if de:
                n, l, sirve = max(de, key=lambda q: q[1])
                puestas.append((n, min(sirve, key=lambda s: abs(s - l / 2))))
        while len(puestas) < 4:                                                          # si falta alguno, dos en el mas largo
            n, l, sirve = max(lados, key=lambda q: (q[1] / (1 + sum(k == q[0] for k, _ in puestas)), q[1]))
            cuantas = 1 + sum(k == n for k, _ in puestas)
            puestas = [q for q in puestas if q[0] != n] + [(n, min(sirve, key=lambda s: abs(s - l * (k + 0.5) / cuantas))) for k in range(cuantas)]
        lista.append((placa['nombre'], v, sorted(puestas)))
    return lista


def escribir_contorno(j, virgen, cero):
    puestas = poner_pestanas(j, virgen)
    zs = [round(-min(FONDO, CONTORNO_Z * (k + 1)), 3) for k in range(math.ceil(FONDO / CONTORNO_Z - 1e-9))]
    nc = Nc('%s - contorno con pestanas, fresa azul 2,0 mm. Va al final' % j.titulo, [
        'Corta por fuera, en %d pasadas hasta Z -%s. Sigue la misma fresa y el mismo cero Z.' % (len(zs), coma(FONDO, 1)),
        'Pestanas de %s mm de ancho y unos 0,6 mm de espesor: se cortan con trincheta y se lija.' % coma(PESTANA, 0),
        VISTA] + nota_cero(cero, False), alto=3.0)
    tramo = PESTANA + GRANDE
    for nombre, v, pest in puestas:
        nc.ir(*v[0])
        for z in zs:
            nc.l.append('(%s, pasada Z %s)' % (nombre, coma(z, 1)))
            nc.bajar(z, CONTORNO_BAJA, cerca=z == zs[0])
            for n, (a, b) in enumerate(zip(v, np.roll(v, -1, 0))):
                u = (b - a) / math.dist(a, b)
                for _, s in [q for q in pest if q[0] == n and z < -PESTANA_Z - 1e-9]:
                    nc.cortar(*(a + u * (s - tramo / 2)), CONTORNO_F)
                    nc.bajar(-PESTANA_Z, CONTORNO_BAJA, cerca=False)
                    nc.cortar(*(a + u * (s + tramo / 2)), CONTORNO_F)
                    nc.bajar(z, CONTORNO_BAJA, cerca=False)
                nc.cortar(*b, CONTORNO_F)
        nc.subir()
    return {'6_contorno.nc': nc.texto()}


# ------------------------------------------------------------------ prueba de profundidad
def grupo_prueba(k, hueco):
    """los tres rectangulos del grupo k: A arriba, y abajo B y C separados por el hueco mas fino de las placas"""
    x, a = 6.0 + 12.0 * k, 3.0 - hueco / 2
    return [(x, 12.0, x + 6.0, 18.0), (x, 4.0, x + a, 6.0), (x + 6.0 - a, 4.0, x + 6.0, 6.0)]


def escribir_prueba(hueco):
    r = {}
    for k, z in enumerate(PRUEBA):
        nc = Nc('Cuadro Gray - prueba de profundidad %d de %d: cuadrado %d a -%s mm, una pasada' % (k + 1, len(PRUEBA), k + 1, coma(z)), [
            'Recorte de 60 x 25 mm o mas. Cero X Y en su esquina de abajo a la izquierda, cero Z con la sonda.',
            'Abajo, los cuadraditos B y C estan a %s mm: el paso mas fino de las placas.' % coma(hueco),
            'Mandar los %d archivos uno tras otro sin tocar el cero. SIN mapa de alturas.' % len(PRUEBA)])
        for x0, y0, x1, y1 in grupo_prueba(k, hueco):
            p = _simple(bordes(crecer(figura([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]), surco(z) / 2))[0])
            nc.ir(*p[0])
            nc.bajar(-z, BAJADA_PRUEBA)
            for q in list(p[1:]) + [p[0]]:
                nc.cortar(*q, AVANCE)
            nc.subir()
        r['0_prueba_%s.nc' % zeta(z)] = nc.texto()
    return r


# ------------------------------------------------------------------ todo junto
@contextlib.contextmanager
def _callado():
    """KiCad llena la pantalla de avisos que no importan"""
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


def trabajos(placas=None, juntas=None):
    """Lo que hay que fresar, por orden de virgen; y al final las placas que comparten virgen, sueltas, por si hay que rehacer una:
    [{'carpeta', 'virgen': su numero (None en las sueltas), 'lista': [(nombre, archivo, esquina, giro)], 'cero': donde va el cero
    contado desde la esquina de abajo a la izquierda de la virgen, 'libre': (x0, y0, x1, y1) de la virgen contados desde el cero}]

    placas = {nombre: archivo .kicad_pcb}. juntas = {nombre: (esquina, giro)}, o una lista con uno de esos por virgen. La placa que
    no esta en ninguno va sola en la virgen siguiente, girada si derecha no entra. Si no se dicen, salen de generar.py"""
    if placas is None or juntas is None:
        import generar
        placas = placas or {n: generar.ruta(n, '.kicad_pcb') for n in generar.PLACAS}
        juntas = juntas or getattr(generar, 'VIRGENES', None) or generar.JUNTAS
    vs = [dict(v) for v in ([juntas] if isinstance(juntas, dict) else juntas)]
    medida = lambda n, giro=0: Juego([(n, placas[n], (0, 0), giro)]).caja[2:]
    entra = lambda m, alto=VIRGEN[1]: m[0] <= VIRGEN[0] - 2 * (GRANDE + ORILLA) and m[1] <= alto - 2 * (GRANDE + ORILLA)
    for n in placas:
        if not any(n in v for v in vs):
            giro = next((g for g in (0, 90) if entra(medida(n, g))), None)
            if giro is None:
                raise SystemExit('%s: no entra en una virgen de %g x %g mm' % ((n,) + VIRGEN))
            vs.append({n: ((0, 0), giro)})
    libre = lambda cero, abajo=0.0: (-cero[0], abajo - cero[1], VIRGEN[0] - cero[0], VIRGEN[1] - cero[1])
    r, sueltas = [], []
    for k, v in enumerate(vs, 1):
        nombres = [n for n in placas if n in v]
        lista = [(n, placas[n]) + tuple(v[n]) for n in nombres]
        r.append({'carpeta': 'virgen-%d-%s' % (k, '-y-'.join(nombres)), 'virgen': k, 'lista': lista, 'cero': MARGEN, 'libre': libre(MARGEN)})
        for n in nombres if len(nombres) > 1 else ():                        # si entra, en la franja que queda libre arriba de las otras
            usado, m, cero = MARGEN[1] + Juego(lista).caja[3] + GRANDE, medida(n), MARGEN
            if entra(m, VIRGEN[1] - usado):
                cero = (MARGEN[0], 5.0 * round((usado + (VIRGEN[1] - usado - m[1]) / 2) / 5))
            sueltas.append({'carpeta': 'solo-' + n, 'virgen': None, 'lista': [(n, placas[n], (0, 0), 0)], 'cero': cero,
                            'libre': libre(cero, usado if cero != MARGEN else 0.0)})
    return r + sueltas


def _tarea(que, carpeta, t, z=None):
    with _callado():
        if que == 'prueba':
            archivos = escribir_prueba(min(separacion(Juego([p]).redes) for p in t))
        else:
            j = Juego(t['lista'])
            if que == 'surcos':
                archivos = escribir_aislacion(j, z, t['cero'])
                if j.grandes():
                    archivos.update(escribir_limpieza(j, z, t['cero']))
            else:
                archivos = {**escribir_mechas(j, t['cero']), **escribir_tornillos(j, t['cero']), **escribir_contorno(j, t['libre'], t['cero'])}
    for nombre, texto in archivos.items():
        with open(os.path.join(carpeta, nombre), 'w', encoding='ascii', newline='\n') as f:
            f.write(texto)
    return [(os.path.join(os.path.basename(carpeta), n), minutos(t)) for n, t in archivos.items()]


def todo(carpeta, placas=None, juntas=None, procesos=4):
    """Escribe todos los .nc en `carpeta` y devuelve [(archivo, minutos)]. Las placas y su lugar, como en trabajos().
    Antes borra los .nc de una vez anterior, y nada mas"""
    with _callado():
        ts = trabajos(placas, juntas)
    tareas = [(q, os.path.join(carpeta, t['carpeta']), t, z) for t in ts for q, z in [('surcos', z) for z in HONDO] + [('resto', None)]]
    tareas.append(('prueba', os.path.join(carpeta, '0_prueba'), [p for t in ts if t['virgen'] for p in t['lista']]))
    os.makedirs(carpeta, exist_ok=True)
    for d in [q.path for q in os.scandir(carpeta) if q.is_dir()]:
        for f in os.listdir(d):
            if re.fullmatch(r'\d_\w+(,\w+)?\.nc', f):
                os.remove(os.path.join(d, f))
        if not os.listdir(d):
            os.rmdir(d)
    for t in tareas:
        os.makedirs(t[1], exist_ok=True)
    with ProcessPoolExecutor(procesos) as ex:
        return sorted(q for t in [ex.submit(_tarea, *t) for t in tareas] for q in t.result())
