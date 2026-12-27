# -*- coding: utf-8 -*-
"""Que pieza va en cada lugar, en que orden se suelda y que se mide antes. Sale todo de la placa de KiCad: ningun nombre esta escrito a mano."""
import math
import re

import numpy as np
import pcbnew

import cam
from guia_figuras import AZUL, COBRE, NEGRO, PT, ROJO, Dibujo, ancho_texto, corto

GRIS, CLARO, CUERPO, NARANJA = '#555', '#efe3d0', '#fffdf8', '#e07b00'


# ------------------------------------------------------------------ leer
class Pata:
    def __init__(self, p, pasar):
        self.numero, self.red = p.GetNumber(), p.GetNetname()
        self.cobre = p.IsOnLayer(pcbnew.B_Cu) and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH
        self.cuadrada = p.GetShape() == pcbnew.PAD_SHAPE_RECTANGLE
        self.x, self.y = pasar(p.GetPosition())
        self.forma = pcbnew.SHAPE_POLY_SET()
        if self.cobre:
            p.TransformShapeToPolygon(self.forma, pcbnew.B_Cu, 0, cam.FINO, pcbnew.ERROR_OUTSIDE)
        self.lazos = [np.array([pasar(l) for l in _vertices(q)]) for q in _lineas(self.forma)]
        self.agujero = None
        if p.GetDrillSizeX():
            h = p.GetEffectiveHoleShape()
            self.agujero = pasar(h.GetSeg().A), pasar(h.GetSeg().B), h.GetWidth() / 1e6

    def caja(self):
        if self.lazos:
            q = np.vstack(self.lazos)
            return tuple(q.min(0)) + tuple(q.max(0))
        (x0, y0), (x1, y1), w = self.agujero or ((self.x, self.y),) * 2 + (1.0,)
        return min(x0, x1) - w / 2, min(y0, y1) - w / 2, max(x0, x1) + w / 2, max(y0, y1) + w / 2


def _lineas(s):
    for i in range(s.OutlineCount()):
        yield s.Outline(i)
        for j in range(s.HoleCount(i)):
            yield s.Hole(i, j)


def _vertices(c):
    return [c.CPoint(k) for k in range(c.PointCount())]


class Pieza:
    """dibujos = [('poli', puntos) | ('linea', puntos, ancho) | ('circulo', x, y, radio)], textos = [(texto, x, y, alto, lado)]"""

    def __init__(self, f, pasar):
        self.ref, self.valor, self.modelo, self.que = f.GetReference(), f.GetValue(), str(f.GetFPID().GetLibItemName()), f.GetLibDescription()
        self.atras, self.dibujos, self.textos = f.IsFlipped(), [], []
        self.patas = [Pata(p, pasar) for p in f.Pads()]
        for g in f.GraphicalItems():
            if g.GetLayer() != (pcbnew.B_Fab if self.atras else pcbnew.F_Fab):
                continue
            if g.GetClass() == 'PCB_TEXT':
                if '$' not in g.GetText() and g.GetText() not in (self.ref, self.valor):
                    lado = {pcbnew.GR_TEXT_H_ALIGN_LEFT: 'i', pcbnew.GR_TEXT_H_ALIGN_RIGHT: 'd'}.get(g.GetHorizJustify(), 'c')
                    self.textos.append((g.GetText(),) + pasar(g.GetPosition()) + (g.GetTextHeight() / 1e6, lado))
                continue
            k, a, c = g.GetShape(), g.GetStart(), g.GetEnd()
            if k == pcbnew.SHAPE_T_RECTANGLE:
                self.dibujos.append(('poli', [pasar(pcbnew.VECTOR2I(x, y)) for x, y in ((a.x, a.y), (c.x, a.y), (c.x, c.y), (a.x, c.y))]))
            elif k == pcbnew.SHAPE_T_CIRCLE:
                self.dibujos.append(('circulo',) + pasar(g.GetCenter()) + (g.GetRadius() / 1e6,))
            elif k == pcbnew.SHAPE_T_POLY:
                self.dibujos += [('poli', [pasar(q) for q in _vertices(l)]) for l in _lineas(g.GetPolyShape())]
            elif k == pcbnew.SHAPE_T_ARC:
                m, r, n = g.GetCenter(), g.GetRadius(), 24
                g0, abre = math.atan2(a.y - m.y, a.x - m.x), math.radians(g.GetArcAngle().AsDegrees())
                self.dibujos.append(('linea', [pasar(pcbnew.VECTOR2I(int(m.x + r * math.cos(g0 + abre * i / n)), int(m.y + r * math.sin(g0 + abre * i / n)))) for i in range(n + 1)], 0.1))
            else:
                self.dibujos.append(('linea', [pasar(a), pasar(c)], g.GetWidth() / 1e6))
        q = []
        for t in self.dibujos:
            q += [(t[1] - t[3], t[2] - t[3]), (t[1] + t[3], t[2] + t[3])] if t[0] == 'circulo' else list(t[1])
        self.cuerpo = (min(x for x, _ in q), min(y for _, y in q), max(x for x, _ in q), max(y for _, y in q)) if q else None

    def caja(self):
        c = [p.caja() for p in self.patas] + [self.cuerpo] * bool(self.cuerpo)
        return min(q[0] for q in c), min(q[1] for q in c), max(q[2] for q in c), max(q[3] for q in c)

    def es(self, regla):
        return bool(re.search(regla, '%s %s %s' % (self.ref, self.modelo, self.que), re.I))


class Placa:
    """una placa vista del lado de las piezas: milimetros, cero abajo a la izquierda"""

    def __init__(self, nombre, archivo):
        with cam.copia(archivo) as suelta:
            b = pcbnew.LoadBoard(suelta)
        s = pcbnew.SHAPE_POLY_SET()
        b.GetBoardPolygonOutlines(s, False)
        caja = s.BBox()
        x0, y1 = caja.GetLeft(), caja.GetBottom()

        def pasar(p):
            return (p.x - x0) / 1e6, (y1 - p.y) / 1e6
        self.nombre, self.w, self.h = nombre, caja.GetWidth() / 1e6, caja.GetHeight() / 1e6
        self.contorno = np.array([pasar(q) for q in _vertices(s.Outline(0))])
        self.piezas = sorted((Pieza(f, pasar) for f in b.GetFootprints()), key=lambda p: _natural(p.ref))
        s = pcbnew.SHAPE_POLY_SET()
        for p in b.GetPads():
            if p.IsOnLayer(pcbnew.B_Cu) and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                p.TransformShapeToPolygon(s, pcbnew.B_Cu, 0, cam.FINO, pcbnew.ERROR_OUTSIDE)
        for t in b.GetTracks():
            t.TransformShapeToPolygon(s, pcbnew.B_Cu, 0, cam.FINO, pcbnew.ERROR_OUTSIDE)
        s.Simplify()
        self.lazos = [np.array([pasar(q) for q in _vertices(l)]) for l in _lineas(s)]
        self.tramos = []                                              # las patas que quedan unidas por el cobre: [[(pieza, pata)]]
        for q in cam.partes(s):
            juntas = [(z, p) for z in self.piezas for p in z.patas if p.cobre and q.Collide(pcbnew.VECTOR2I(int(p.x * 1e6 + x0), int(y1 - p.y * 1e6)), 300000)]
            if juntas:
                self.tramos.append(juntas)

    def todo(self):
        """la caja de la placa con lo que asoma de las piezas"""
        c = [(0, 0, self.w, self.h)] + [z.cuerpo for z in self.piezas if z.cuerpo]
        return min(q[0] for q in c), min(q[1] for q in c), max(q[2] for q in c), max(q[3] for q in c)

    def buscar(self, regla):
        return [p for p in self.piezas if p.es(regla)]


def _natural(ref):
    m = re.match(r'(\D*)(\d*)', ref)
    return m.group(1), int(m.group(2) or -1)


ACENTOS = {'ceramico': 'cerámico', 'comun': 'común', 'zocalo': 'zócalo', 'electrolitico': 'electrolítico', 'catodo': 'cátodo', 'anodo': 'ánodo', 'pestana': 'pestaña'}


def acentos(t):
    """las descripciones de KiCad estan sin acentos; y el por, como corresponde"""
    for a, b in ACENTOS.items():
        t = re.sub(r'\b' + a, b, re.sub(r'\b' + a.capitalize(), b.capitalize(), t))
    t = re.sub(r',? *(https?:|generated by).*', '', t).replace('*', ' × ')
    t = re.sub(r'\d+\.\d+(?= mm)', lambda m: corto(round(float(m.group()), 1)), t)
    return re.sub(r'(\d) x (?=\d)', r'\1 × ', t).replace('(-)', '(−)')


# ------------------------------------------------------------------ textos y tablas
def valor(p):
    """el valor como se lee en la pieza: 220u -> 220 µF, 330 -> 330 Ω, 8x10k -> 8 × 10 kΩ"""
    v = p.valor
    if re.match(r'^R', p.ref):
        m = re.fullmatch(r'(?:(\d+)x)?([\d.,]+)([kM]?)', v)
        if m:
            return ('%s × ' % m.group(1) if m.group(1) else '') + m.group(2).replace('.', ',') + ' ' + m.group(3) + 'Ω'
    m = re.fullmatch(r'([\d.,]+)([pnu])', v)
    return '%s %sF' % (m.group(1).replace('.', ','), m.group(2).replace('u', 'µ')) if m and p.ref.startswith('C') else v


def lista(refs):
    """R1, R2, R3, R7 -> R1 a R3 y R7"""
    refs, r = sorted(set(refs), key=_natural), []
    for q in refs:
        a, n = _natural(q)
        if r and r[-1][0] == a and r[-1][2] == n - 1:
            r[-1][2] = n
        else:
            r.append([a, n, n])
    t = []
    for a, m, n in r:
        t += ['`%s%s`' % (a, m if m >= 0 else '')] if m == n else ['`%s%d`' % (a, m), '`%s%d`' % (a, n)] if n == m + 1 else ['`%s%d` a `%s%d`' % (a, m, a, n)]
    return enumerar(t)


def enumerar(t):
    return ', '.join(t[:-1]) + ' y ' + t[-1] if len(t) > 1 else ''.join(t)


# el orden de soldado: lo mas bajo primero. (que pieza es, como se la reconoce)
ORDEN = [r'^P\d', r'^R\d', r'soldado sin zocalo', r'^C\d+ (?!.*electrol)', r'zocalo', r'^U\d+ (?!.*nano)', r'^SW', r'ficha', r'^RN', r'^C\d',
         r'^J\d+ (?!.*(cable|patitas))', r'nano', r'^(Q|LED|D)\d|\bLED de', r'patitas', r'cable']
AL_ARMAR = [(r'cables_brazo', 'los dos cables del brazo tienen que pasar antes por la ranura del marco'),      # lo que se suelda recien con todo en el marco
            (r'patitas_luces', 'las patitas de la placa de luces se sueldan con las dos placas ya atornilladas')]


def turno(p):
    return next((k for k, r in enumerate(ORDEN) if p.es(r)), ORDEN.index('nano') + 0.5)


def al_armar(placa):
    """[(ref, valor, por que)] de lo que no se suelda en la mesa"""
    return [(p.ref, valor(p), q) for r, q in AL_ARMAR for p in placa.buscar(r)]


def apoyadas(placa):
    """las resistencias que quedan debajo de la placa de luces: van bien apoyadas"""
    return [p.ref for p in placa.buscar(r'^R\d')] if placa.buscar(r'patitas_luces') else []


def para_soldar(placa):
    """[(refs, valor, que es)] en el orden en que conviene soldarlas. Las iguales van en un renglon"""
    r, despues = {}, [q[0] for q in al_armar(placa)]
    for p in placa.piezas:
        if not p.atras and p.ref not in despues and any(q.cobre for q in p.patas):
            r.setdefault((turno(p), valor(p) if re.match(r'[RCQLDU]', p.ref) else '', p.que), []).append(p)
    r = sorted(r.items(), key=lambda q: (q[0][0], _natural(q[1][0].ref)))
    return [(lista(q.ref for q in v), enumerar(list(dict.fromkeys(valor(q) for q in v))), acentos(v[0].que).rstrip('.')) for _, v in r]


def nombre_red(n):
    return '' if n.startswith('unconnected') or not n else re.sub(r'^OLED_', 'pin ', {'+5V': '5V'}.get(n, n.lstrip('/')))


def vecinas(placa, hasta=1.0):
    """las piezas que tienen patas de distinta red a menos de `hasta` mm: {pieza: distancia mas chica}"""
    r = {}
    for z in placa.piezas:
        c = [p for p in z.patas if p.cobre and p.agujero]
        for i, a in enumerate(c):
            for b in c[:i]:
                if a.red != b.red or not a.red:
                    d = math.dist((a.x, a.y), (b.x, b.y))
                    if d < 5.2 and (z not in r or d < r[z][1]):
                        t = min(math.sqrt(q.SquaredDistance(v, False)) / 1e6 for p, q in ((a.forma, b.forma), (b.forma, a.forma)) for v in _vertices(p.Outline(0)))
                        if t < hasta and (z not in r or t < r[z][0]):
                            r[z] = t, d
    return {z: v[0] for z, v in r.items()}


NANO = {'4': 'GND (el de al lado de D2)', '26': 'A7', '27': '5V', '29': 'GND (el de al lado de VIN)'}


def patas(juntas, sin=()):
    """[(pieza, pata)] -> `C1` pata 2, `Q0` a `Q7` pata 2, `U1` patas 4, 26 y 29"""
    r = {}
    for z, p in juntas:
        if z.ref not in sin:
            r.setdefault(z.ref, set()).add(p.numero)
    q = {}
    for ref, ns in r.items():
        q.setdefault((re.match(r'\D*', ref).group(), tuple(sorted(ns, key=_natural))), []).append(ref)
    def cuales(ns, refs):
        # el Nano no tiene los numeros escritos: ahi van los nombres, como se leen en la placa
        if refs == ['U1'] and set(ns) <= set(NANO):
            return 'pines ' + enumerar([NANO[n] for n in ns]) if len(ns) > 1 else 'pin ' + NANO[ns[0]]
        return '%s %s' % ('patas' if len(ns) > 1 else 'pata', enumerar(list(ns)))
    return ', '.join('%s %s' % (lista(refs), cuales(ns, refs)) for (_, ns), refs in sorted(q.items(), key=lambda t: _natural(t[1][0])))


# ------------------------------------------------------------------ etiquetas que se acomodan solas
def _pisa(a, b):
    """cuanto se tapan las cajas de `a` con las de `b`: una tabla"""
    a = a[:, None]
    return np.clip(np.minimum(a[..., 2], b[:, 2]) - np.maximum(a[..., 0], b[:, 0]), 0, None) * np.clip(np.minimum(a[..., 3], b[:, 3]) - np.maximum(a[..., 1], b[:, 1]), 0, None)


class Etiquetas:
    """pone cada texto cerca de lo suyo sin tapar patas ni otros textos. Todo en milimetros de papel, con la y hacia abajo"""

    def __init__(self, limites):
        self.limites, self.lista, self.estorbos = limites, [], []

    def estorbo(self, caja, peso, de=None):
        self.estorbos.append((caja, peso, de))

    def pedir(self, renglones, caja, de=None, adentro=False, cerca=0.7, giros=(0,), pata=False):
        """renglones = [[(texto, puntos, color, negrita)]]: varias maneras de escribir lo mismo, la primera es la preferida"""
        self.lista.append({'maneras': renglones, 'caja': caja, 'de': de, 'adentro': adentro, 'cerca': cerca, 'giros': giros, 'pata': pata, 'puesta': None})

    @staticmethod
    def medida(filas):
        w = max(sum(ancho_texto(t, pt, n) for t, pt, _, n in f) + 0.9 * (len(f) - 1) for f in filas)
        return w, sum(max(pt for _, pt, _, _ in f) * PT * 1.12 for f in filas)

    def _opciones(self, e):
        x0, y0, x1, y1 = e['caja']
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for k, filas in enumerate(e['maneras']):
            w0, h0 = self.medida(filas)
            for giro in e['giros']:
                w, h = (h0, w0) if giro else (w0, h0)
                if e['adentro'] and w < x1 - x0 - 0.4 and h < y1 - y0 - 0.4:
                    for dy in np.linspace(0, 1, 7):
                        for s in (1, -1):
                            for dx in (0, 0.25, -0.25):
                                yy, xx = cy + s * dy * (y1 - y0 - h) / 2, cx + dx * (x1 - x0 - w)
                                yield (xx - w / 2, yy - h / 2, xx + w / 2, yy + h / 2), giro, filas, 0.4 * k + 0.5 * dy + abs(dx) - 3 + (0.3 if giro and x1 - x0 > y1 - y0 else 0)
                for paso in range(9):
                    g = e['cerca'] + paso * 0.8
                    for n, (px, py) in enumerate(((cx, y0 - g - h / 2), (cx, y1 + g + h / 2), (x1 + g + w / 2, cy), (x0 - g - w / 2, cy),
                                                  (x1 + g * 0.6 + w / 2, y0 - g * 0.6 - h / 2), (x0 - g * 0.6 - w / 2, y0 - g * 0.6 - h / 2),
                                                  (x1 + g * 0.6 + w / 2, y1 + g * 0.6 + h / 2), (x0 - g * 0.6 - w / 2, y1 + g * 0.6 + h / 2))):
                        yield (px - w / 2, py - h / 2, px + w / 2, py + h / 2), giro, filas, 0.4 * k + 0.9 * paso + (0.5 if n > 3 else 0.05 * n) + (0.8 if giro else 0)

    def acomodar(self, vueltas=3):
        a, b, c, d = self.limites
        area = lambda e: (e['caja'][2] - e['caja'][0]) * (e['caja'][3] - e['caja'][1])
        orden = sorted(self.lista, key=lambda e: 1 if e['pata'] else 0 if e['adentro'] and area(e) > 250 else 2)      # lo grande, las patas y el resto
        for e in orden:                                               # lo que tapa cada lugar posible, sin contar los otros textos
            e['lugares'] = [o for o in self._opciones(e) if o[0][0] >= a and o[0][1] >= b and o[0][2] <= c and o[0][3] <= d]
            if e['lugares']:
                q = np.array([o[0] for o in e['lugares']])
                e['area'] = (q[:, 2] - q[:, 0]) * (q[:, 3] - q[:, 1])
                molesta = [(caja, peso) for caja, peso, de in self.estorbos if de is None or de != e['de'] or peso > 5]
                e['precios'] = np.array([o[3] for o in e['lugares']])
                if molesta:
                    e['precios'] = e['precios'] + 10 * (_pisa(q, np.array([m[0] for m in molesta])) * [m[1] for m in molesta]).sum(1) / e['area']
                e['aire'] = q + (-0.35, -0.2, 0.35, 0.2)
        for _ in range(vueltas):
            for e in orden:
                if e['lugares']:
                    otros = [o['puesta'][0] for o in self.lista if o is not e and o['puesta']]
                    precios = e['precios'] + (60 * _pisa(e['aire'], np.array(otros)).sum(1) / e['area'] if otros else 0)
                    e['puesta'] = e['lugares'][int(precios.argmin())][:3]

    def dibujar(self, d, fondo=None):
        for e in self.lista:
            if not e['puesta']:
                continue
            (x0, y0, x1, y1), giro, filas = e['puesta']
            w, h = self.medida(filas)
            s = '<g transform="translate(%.2f %.2f)%s">' % ((x0 + x1) / 2, (y0 + y1) / 2, ' rotate(-90)' if giro else '')
            if fondo:
                s += '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="0.5" fill="%s" fill-opacity="0.75"/>' % (-w / 2 - 0.25, -h / 2 - 0.05, w + 0.5, h + 0.1, fondo)
            y = -h / 2
            for f in filas:
                alto, ancho = max(pt for _, pt, _, _ in f) * PT, sum(ancho_texto(t, pt, n) for t, pt, _, n in f) + 0.9 * (len(f) - 1)
                x = -ancho / 2
                for t, pt, color, negrita in f:
                    s += '<text x="%.2f" y="%.2f" font-size="%.3f" fill="%s"%s>%s</text>' % (x, y + alto * 0.93, pt * PT, color, ' font-weight="bold"' if negrita else '', t.replace('&', '&amp;').replace('<', '&lt;'))
                    x += ancho_texto(t, pt, negrita) + 0.9
                y += alto * 1.12
            d.s.append(s + '</g>')


# ------------------------------------------------------------------ el dibujo de cada lado
def cara(placa, escala, cobre=False, margen=(3, 3, 3, 3), letra=7.0):
    """un lado de la placa. Del lado del cobre se ve espejada, como cuando se la da vuelta para soldar"""
    dar = (lambda x, y: (placa.w - x, y)) if cobre else (lambda x, y: (x, y))
    x0, y0, x1, y1 = placa.todo()
    d = Dibujo(min(dar(x0, 0)[0], dar(x1, 0)[0]), y0, max(dar(x0, 0)[0], dar(x1, 0)[0]), y1, escala, margen)
    mover = lambda c: np.array([dar(*q) for q in c])

    def papel(c):
        (ax, ay), (bx, by) = d.p(*dar(c[0], c[1])), d.p(*dar(c[2], c[3]))
        return min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)
    d.poli([mover(placa.contorno)], '#f3ead9' if cobre else '#f8f2e6', NEGRO, 0.3, fino=0)
    d.poli([mover(l) for l in placa.lazos], '#dba277' if cobre else CLARO)
    e = Etiquetas((0.5, 0.5, d.w - 0.5, d.h - 0.5))
    for a, b in zip(mover(placa.contorno), np.roll(mover(placa.contorno), -1, 0)):
        n = 1 if min(abs(b - a)) < 0.01 else max(1, int(math.dist(a, b)))
        for i in range(n):
            (ax, ay), (bx, by) = d.p(*(a + (b - a) * i / n)), d.p(*(a + (b - a) * (i + 1) / n))
            e.estorbo((min(ax, bx) - 0.4, min(ay, by) - 0.4, max(ax, bx) + 0.4, max(ay, by) + 0.4), 7, None)
    series = {}
    for z in placa.piezas:
        series.setdefault((re.match(r'\D*', z.ref).group(), z.valor), []).append(z)
    repetidas = {z.ref for v in series.values() if len(v) > 3 for z in v}
    for z in placa.piezas:
        if z.atras:
            continue
        for t in z.dibujos:                                           # del lado del cobre, las piezas se ven de atras: solo su contorno
            if t[0] == 'poli':
                d.poli([mover(t[1])], None if cobre else CUERPO, '#a08b6c' if cobre else '#333', 0.18, '1 0.7' if cobre else None, 0)
            elif t[0] == 'circulo':
                x, y = dar(t[1], t[2])
                d.circulo(x, y, t[3], None if cobre else CUERPO, '#a08b6c' if cobre else '#333', 0.18)
            else:
                grueso = t[2] > 0.5
                if grueso:                                            # un alambre: que ningun texto lo tape
                    (ax, ay), (bx, by) = (d.p(*dar(*q)) for q in t[1])
                    for i in range(21):
                        x, y = ax + (bx - ax) * i / 20, ay + (by - ay) * i / 20
                        e.estorbo((x - 0.7, y - 0.7, x + 0.7, y + 0.7), 7, None)
                d.linea(mover(t[1]), NARANJA if grueso else '#a08b6c' if cobre else '#333', t[2] * escala * (0.8 if grueso else 1) if grueso else 0.18, '1 0.7' if cobre and not grueso else None)
        if not cobre:
            for t, x, y, alto, lado in z.textos:
                d.texto(x, y, t, alto * 1.3 * escala / PT, '#777', False, lado, fondo=CUERPO)
                a = ancho_texto(t, alto * 1.3 * escala / PT, False)
                px, py = d.p(x, y)
                px -= {'i': 0, 'c': a / 2, 'd': a}[lado]
                e.estorbo((px, py - alto * escala * 0.6, px + a, py + alto * escala * 0.6), 6, z.ref)
    for z in placa.piezas:
        for p in z.patas:
            if not p.agujero:
                if cobre:
                    d.poli([mover(l) for l in p.lazos], '#b5651d')
                    e.estorbo(papel(p.caja()), 5, None)
                continue
            if p.lazos:
                d.poli([mover(l) for l in p.lazos], '#b5651d' if cobre else '#b9b4a8', '#6b3a10' if cobre else '#555', 0.12)
            (x0, y0), (x1, y1), w = p.agujero
            if (x0, y0) == (x1, y1):
                d.circulo(*dar(x0, y0), w / 2, 'white', '#444', 0.12)
            else:
                d.figura(cam.barrido([dar(x0, y0), dar(x1, y1)], w / 2), 'white', '#444', 0.12)
            e.estorbo(papel(p.caja()), 9, None)
    for z in placa.piezas:
        if z.atras:
            if cobre:
                _gotas(d, e, z, dar, papel, escala, letra)
            continue
        if z.cuerpo and not cobre:
            e.estorbo(papel(z.cuerpo), 2.5, z.ref)
        if not any(p.cobre for p in z.patas):                         # los agujeros de tornillo
            e.pedir([[[(z.valor, letra - 1, GRIS, False)]]], papel(z.caja()), z.ref)
            continue
        color, suelto = (GRIS, cobre) if cobre else (NEGRO, z.ref in repetidas)
        ref, val = (z.ref, letra, color, True), (valor(z), letra - 0.6, GRIS, False)
        grande = z.cuerpo and (z.cuerpo[2] - z.cuerpo[0]) * (z.cuerpo[3] - z.cuerpo[1]) * escala ** 2 > 500
        if grande:
            ref, val = (z.ref, letra + 3, color, True), (valor(z), letra + 1.5, GRIS, False)
        maneras = [[[ref]]] if suelto and not grande else [[[ref, val]], [[ref], [val]]]
        c = papel(z.cuerpo or z.caja())
        e.pedir(maneras, c, z.ref, adentro=bool(z.cuerpo), giros=(0, 90) if c[3] - c[1] > 1.3 * (c[2] - c[0]) else (0,))
        giros = _giros(z, escala, letra - 1.6)
        for p in z.patas:                                             # los cables y las fichas, con el nombre de cada pata
            if p.cobre and re.match(r'^J\d', z.ref) and len(z.patas) <= 8 and nombre_red(p.red):
                n = nombre_red(p.red)
                e.pedir([[[(n, letra - 1.6, ROJO if n in ('5V', 'GND') else GRIS, n in ('5V', 'GND'))]]], papel(p.caja()), None, cerca=0.4, giros=giros, pata=True)
            elif p.cuadrada and z.es(r'electrol') and not cobre:
                e.pedir([[[('+', letra + 2, ROJO, True)]]], papel(p.caja()), None, cerca=0.2)
    e.acomodar()
    e.dibujar(d, '#f3ead9' if cobre else '#fffdf8')
    return d


def _giros(z, escala, letra):
    """para que los nombres de las patas de una fila queden todos iguales: parados si la fila esta acostada y son largos"""
    p = [q for q in z.patas if q.agujero]
    if len(p) < 3:
        return (0, 90)
    paso = min(math.dist((a.x, a.y), (b.x, b.y)) for i, a in enumerate(p) for b in p[:i]) * escala
    if max(q.y for q in p) - min(q.y for q in p) > 0.3 * (max(q.x for q in p) - min(q.x for q in p)):
        return (0,)
    return (90,) if max(ancho_texto(nombre_red(q.red), letra, True) for q in p) > paso - 0.6 else (0,)


GOTAS = {'1': '3', '2': '1'}                                          # pantalla GND VCC: el pin 1 va a GND (pad 3) y el 2 a 5 V (pad 1)


def _gotas(d, e, z, dar, papel, escala, letra):
    """los puentes de soldadura del lado del cobre: un circulo azul donde va la gota"""
    m = re.search(r'PIN (\d)', z.valor)
    p = {q.numero: q for q in z.patas}
    if m and '2' in p and GOTAS.get(m.group(1)) in p:
        a, b = p['2'], p[GOTAS[m.group(1)]]
        ca, cb = a.caja(), b.caja()
        alto = abs(a.y - b.y) > abs(a.x - b.x)                        # la gota va en el hueco que hay entre los dos pads
        k = 1 if alto else 0
        hueco = (min(ca[k + 2], cb[k + 2]) + max(ca[k], cb[k])) / 2
        x, y = dar(*((a.x, hueco) if alto else (hueco, a.y)))
        d.circulo(x, y, 0.8, 'none', AZUL, 0.5)
        px, py = d.p(x, y)
        r = 0.8 * escala
        e.pedir([[[(z.ref, letra, AZUL, True)]]], (px - r, py - r, px + r, py + r), z.ref, cerca=0.6)
        e.estorbo((px - r, py - r, px + r, py + r), 6, None)


def notas(placa, cobre):
    """las notas rojas, el orden para soldar y lo que queda para el armado, para el costado de la hoja"""
    if cobre:
        r = ['Lado del cobre: la izquierda de un lado es la derecha del otro. Acá se suelda todo.']
        if any(z.atras for z in placa.piezas):
            r.append('Círculos azules: una gota de estaño en cada uno, para una pantalla con los pines GND VCC SCL SDA. Si dice VCC GND, las dos gotas van del otro lado.')
        return r, [], []
    r = ['Lado de las piezas. El cobre está atrás: acá se ve clarito.', 'Pad cuadrado = pata larga, positivo o pata 1.']
    for z in placa.piezas:
        usb = re.search(r'USB [^.,;]+', z.que)
        if usb or re.match(r'DIP', z.modelo):
            r.append('%s: %s%s.' % (z.ref, usb.group().strip() if usb else 'muesca hacia ' + _muesca(z), ', sin zócalo' if z.es('sin zocalo') else ''))
    if apoyadas(placa):
        r.append('%s: bien apoyadas contra la placa.' % lista(apoyadas(placa)).replace('`', ''))
    colores = {}
    for z in placa.piezas:
        if z.es('LED de color'):
            colores.setdefault(re.match(r'\D*', z.ref).group(), []).append(z)
    if len(colores) > 1:
        a, b = list(colores.values())[:2]
        cruza = len({p.patas[0].x < q.patas[0].x for p, q in zip(a, b)}) > 1
        r.append('%s.%s' % (enumerar(['%s = %s' % (k, valor(v[0])) for k, v in colores.items()]), ' El orden cambia de una luz a la otra: mirá cada letra.' if cruza else ''))
    return r, [(q.replace('`', ''), v) for q, v, _ in para_soldar(placa)], [q[:2] for q in al_armar(placa)]


def _muesca(z):
    """hacia donde mira la muesca de un chip: el lado de la pata 1 y la ultima"""
    p = sorted((q for q in z.patas if q.cobre), key=lambda q: int(q.numero))
    x, y = (p[0].x + p[-1].x - p[len(p) // 2].x - p[len(p) // 2 - 1].x), (p[0].y + p[-1].y - p[len(p) // 2].y - p[len(p) // 2 - 1].y)
    return ('la derecha' if x > 0 else 'la izquierda') if abs(x) > abs(y) else ('arriba' if y > 0 else 'abajo')


def hojas(placa, titulo):
    """[(titulo, renglon de abajo, [(subtitulo, svg)], notas, lista)] para A4 acostada: una hoja por lado, o los dos lados en la misma si es angosta"""
    if placa.w / placa.h > 2.5:
        x0, y0, x1, y1 = placa.todo()
        k = min(262 / (x1 - x0), 60 / (y1 - y0), 4.5)
        k = math.floor(k * 10) / 10
        ds = [('Lado de las piezas', cara(placa, k, False, (3, 1, 3, 1))), ('Lado del cobre', cara(placa, k, True, (3, 1, 3, 1)))]
        n0, l0, a0 = notas(placa, False)
        return [{'titulo': titulo, 'escala': k, 'caras': [(t, d.svg()) for t, d in ds], 'notas': n0 + notas(placa, True)[0], 'lista': l0, 'armar': a0, 'ancha': True}]
    r, (x0, y0, x1, y1) = [], placa.todo()
    for cobre in (False, True):
        k = math.floor(min(200 / (x1 - x0), 169 / (y1 - y0), 4.5) * 20) / 20
        n, l, a = notas(placa, cobre)
        r.append({'titulo': '%s: lado %s' % (titulo, 'del cobre' if cobre else 'de las piezas'), 'escala': k, 'caras': [('', cara(placa, k, cobre).svg())], 'notas': n, 'lista': l, 'armar': a, 'ancha': False})
    return r
