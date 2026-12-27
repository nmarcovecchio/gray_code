# -*- coding: utf-8 -*-
"""PDF en escala 1:1 del lado del cobre y del lado de las piezas, para presentar las piezas sobre papel."""
import math
import zlib

import pcbnew

ANCHOS = dict(zip(map(chr, range(32, 127)), [
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278,
    584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944,
    667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500,
    278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]))
IGUAL = dict(zip('áéíóúñÁÉÍÓÚÑüµ×–−', 'aeiounAEIOUNuu+n+'))
NEGRO, GRIS, CLARO, BLANCO = (0, 0, 0), (0.45, 0.45, 0.45), (0.82, 0.82, 0.82), (1, 1, 1)
COBRE, PLACA, AZUL, ROJO = (0.86, 0.62, 0.42), (0.975, 0.965, 0.93), (0.1, 0.25, 0.6), (0.75, 0.1, 0.1)


def largo(t, tam):
    return sum(ANCHOS.get(IGUAL.get(c, c), 556) for c in t) * tam / 1000.0


class Pdf:
    """Lo minimo para dibujar en milimetros con el origen abajo a la izquierda."""

    def __init__(self, titulo):
        self.titulo, self.hojas = titulo, []

    def hoja(self, w=210, h=297):
        self.s = ['%.6f 0 0 %.6f 0 0 cm 1 J 1 j' % (72 / 25.4, 72 / 25.4)]
        self.hojas.append((w, h, self.s))

    @staticmethod
    def _rgb(c, op):
        return '%.3f %.3f %.3f %s' % (c + (op,))

    def _pinta(self, relleno, trazo, w):
        r = []
        if relleno:
            r.append(self._rgb(relleno, 'rg'))
        if trazo:
            r += [self._rgb(trazo, 'RG'), '%.3f w' % w]
        return ' '.join(r), {(1, 1): 'B*', (1, 0): 'f*', (0, 1): 'S'}[(int(bool(relleno)), int(bool(trazo)))]

    def poli(self, anillos, relleno=None, trazo=None, w=0.2, cerrado=True):
        a, b = self._pinta(relleno, trazo, w)
        self.s.append(a)
        for r in anillos:
            self.s.append(' '.join('%.4f %.4f %s' % (x, y, 'l' if i else 'm') for i, (x, y) in enumerate(r)) + (' h' if cerrado else ''))
        self.s.append(b)

    def linea(self, x0, y0, x1, y1, color=NEGRO, w=0.2, guion=None):
        if guion:
            self.s.append('[%s] 0 d' % guion)
        self.poli([[(x0, y0), (x1, y1)]], None, color, w, False)
        if guion:
            self.s.append('[] 0 d')

    def circulo(self, x, y, r, relleno=None, trazo=None, w=0.2):
        a, b = self._pinta(relleno, trazo, w)
        k = 0.5522847 * r
        self.s.append(a + ' %.4f %.4f m' % (x + r, y) + ''.join(' %.4f %.4f %.4f %.4f %.4f %.4f c' % t for t in (
            (x + r, y + k, x + k, y + r, x, y + r), (x - k, y + r, x - r, y + k, x - r, y),
            (x - r, y - k, x - k, y - r, x, y - r), (x + k, y - r, x + r, y - k, x + r, y))) + ' h ' + b)

    def texto(self, t, x, y, tam, negrita=False, lado='c', giro=0, color=NEGRO, alto='c'):
        """tam = cuerpo en milimetros. lado: i, c, d. alto: c = centrado, b = apoyado"""
        dx = {'i': 0, 'c': -0.5, 'd': -1}[lado] * largo(t, tam) * (1.05 if negrita else 1)
        dy = -0.36 * tam if alto == 'c' else 0
        c, s = math.cos(math.radians(giro)), math.sin(math.radians(giro))
        b = t.replace('−', '-').encode('cp1252').replace(b'\\', b'\\\\').replace(b'(', b'\\(').replace(b')', b'\\)').decode('latin-1')
        self.s.append('BT %s /F%d %.3f Tf %.5f %.5f %.5f %.5f %.4f %.4f Tm (%s) Tj ET'
                      % (self._rgb(color, 'rg'), 2 if negrita else 1, tam, c, s, -s, c, x + dx * c - dy * s, y + dx * s + dy * c, b))

    def guardar(self, ruta):
        obj = [None, '<< /Type /Catalog /Pages 2 0 R /ViewerPreferences << /PrintScaling /None >> >>', None]
        for f in ('Helvetica', 'Helvetica-Bold'):
            obj.append('<< /Type /Font /Subtype /Type1 /BaseFont /%s /Encoding /WinAnsiEncoding >>' % f)
        pags = []
        for w, h, s in self.hojas:
            d = zlib.compress('\n'.join(s).encode('latin-1'), 9)
            obj.append(b'<< /Length %d /Filter /FlateDecode >>\nstream\n' % len(d) + d + b'\nendstream')
            obj.append('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.3f %.3f] /Contents %d 0 R /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>'
                       % (w * 72 / 25.4, h * 72 / 25.4, len(obj) - 1))
            pags.append(len(obj) - 1)
        obj[2] = '<< /Type /Pages /Count %d /Kids [%s] >>' % (len(pags), ' '.join('%d 0 R' % p for p in pags))
        tit = self.titulo.encode('cp1252').replace(b'(', b'\\(').replace(b')', b'\\)').decode('latin-1')
        obj.append('<< /Title (%s) >>' % tit)
        sal, pos = b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n', []
        for i, o in enumerate(obj[1:], 1):
            pos.append(len(sal))
            sal += b'%d 0 obj\n' % i + (o if isinstance(o, bytes) else o.encode('latin-1')) + b'\nendobj\n'
        x = len(sal)
        sal += b'xref\n0 %d\n0000000000 65535 f \n' % len(obj) + b''.join(b'%010d 00000 n \n' % p for p in pos)
        sal += b'trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(obj), len(obj) - 1, x)
        with open(ruta, 'wb') as f:
            f.write(sal)


# ------------------------------------------------------------------ una placa sobre la hoja
class Vista:
    """Dibuja un .kicad_pcb en la hoja, visto desde el cobre o desde las piezas."""

    def __init__(self, pdf, archivo, x0, y0, escala=1.0, cobre=False):
        self.pdf, self.b, self.x0, self.y0, self.e, self.cobre = pdf, pcbnew.LoadBoard(archivo), x0, y0, escala, cobre
        self.borde = [d for d in self.b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
        p = [q for d in self.borde for q in (d.GetStart(), d.GetEnd())]
        self.x1, self.x2, self.y2 = min(q.x for q in p), max(q.x for q in p), max(q.y for q in p)

    def t(self, p):
        x = (self.x2 - p.x) if self.cobre else (p.x - self.x1)
        return self.x0 + x / 1e6 * self.e, self.y0 + (self.y2 - p.y) / 1e6 * self.e

    def _anillos(self, item):
        s = pcbnew.SHAPE_POLY_SET()
        if item.GetClass() == 'PCB_TEXT':
            item.TransformTextToPolySet(s, 0, 5000, pcbnew.ERROR_INSIDE)
        else:
            item.TransformShapeToPolygon(s, pcbnew.B_Cu, 0, 5000, pcbnew.ERROR_INSIDE)
        s.Simplify()
        r = []
        for i in range(s.OutlineCount()):
            for l in [s.Outline(i)] + [s.Hole(i, j) for j in range(s.HoleCount(i))]:
                r.append([self.t(l.CPoint(k)) for k in range(l.PointCount())])
        return r

    def placa(self, color):
        lados = [(self.t(d.GetStart()), self.t(d.GetEnd())) for d in self.borde]
        v = [lados[0][0], lados[0][1]]
        resto = lados[1:]
        while resto:
            i, q = next((i, b if math.dist(a, v[-1]) < 0.01 else a) for i, (a, b) in enumerate(resto)
                        if math.dist(a, v[-1]) < 0.01 or math.dist(b, v[-1]) < 0.01)
            v.append(q)
            resto.pop(i)
        self.pdf.poli([v[:-1]], PLACA, NEGRO, 0.25)
        for p in self.b.GetPads():
            if p.IsOnLayer(pcbnew.B_Cu) and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                self.pdf.poli(self._anillos(p), color)
        for k in list(self.b.GetTracks()) + [d for d in self.b.GetDrawings() if d.GetLayer() == pcbnew.B_Cu]:
            self.pdf.poli(self._anillos(k), color)

    def agujeros(self, cruz):
        for p in self.b.GetPads():
            d = p.GetDrillSizeX() / 1e6 * self.e
            if d and p.GetDrillSizeX() != p.GetDrillSizeY():                    # ranura
                s = pcbnew.SHAPE_POLY_SET()
                p.TransformHoleToPolygon(s, 0, 5000, pcbnew.ERROR_INSIDE)
                l = s.Outline(0)
                self.pdf.poli([[self.t(l.CPoint(k)) for k in range(l.PointCount())]], BLANCO, NEGRO, 0.12)
            elif d:
                x, y = self.t(p.GetPosition())
                self.pdf.circulo(x, y, d / 2, BLANCO, NEGRO, 0.12)
                if cruz:
                    self.pdf.linea(x - 0.4 * d, y, x + 0.4 * d, y, NEGRO, 0.06)
                    self.pdf.linea(x, y - 0.4 * d, x, y + 0.4 * d, NEGRO, 0.06)

    def dibujos(self, capa, color=NEGRO, w=0.2, textos=True):
        """contornos de las piezas, tal cual estan en KiCad"""
        for f in self.b.GetFootprints():
            for g in f.GraphicalItems():
                if g.GetLayer() != capa:
                    continue
                if g.GetClass() == 'PCB_TEXT':
                    if textos:
                        j = {pcbnew.GR_TEXT_H_ALIGN_LEFT: 'i', pcbnew.GR_TEXT_H_ALIGN_RIGHT: 'd'}.get(g.GetHorizJustify(), 'c')
                        self.pdf.texto(g.GetText(), *self.t(g.GetPosition()), g.GetTextHeight() / 1e6 * 1.35 * self.e, False, j, 0, color)
                    continue
                k = g.GetShape()
                a, c = g.GetStart(), g.GetEnd()
                if k == pcbnew.SHAPE_T_SEGMENT:
                    grueso = g.GetWidth() / 1e6 * self.e                         # el puente de alambre va con su grosor
                    self.pdf.linea(*self.t(a), *self.t(c), GRIS if grueso > 0.5 else color, grueso if grueso > 0.5 else w)
                elif k == pcbnew.SHAPE_T_RECTANGLE:
                    self.pdf.poli([[self.t(pcbnew.VECTOR2I(x, y)) for x, y in ((a.x, a.y), (c.x, a.y), (c.x, c.y), (a.x, c.y))]], None, color, w)
                elif k == pcbnew.SHAPE_T_CIRCLE:
                    self.pdf.circulo(*self.t(g.GetCenter()), g.GetRadius() / 1e6 * self.e, None, color, w)

    def en(self, ref, pata=None):
        f = self.b.FindFootprintByReference(ref)
        return self.t(f.FindPadByNumber(str(pata)).GetPosition() if pata else f.GetPosition())

    def nota(self, t, ref, dx=0, dy=0, tam=1.7, pata=None, **k):
        x, y = self.en(ref, pata)
        self.pdf.texto(t, x + dx * self.e, y + dy * self.e, tam * self.e, **k)

    def medio(self, t, ref, tam=1.9, dx=0, dy=0, **k):
        """texto en el medio de una pieza de dos patas"""
        a, b = self.en(ref, 1), self.en(ref, 2)
        self.pdf.texto(t, (a[0] + b[0]) / 2 + dx * self.e, (a[1] + b[1]) / 2 + dy * self.e, tam * self.e, **k)


def _titulo(pdf, x, y, titulo, sub):
    pdf.texto(titulo, x, y, 6.2, True)
    pdf.texto(sub, x, y - 6.5, 3.4, color=GRIS)


def _pie(pdf, titulo, sub, notas, regla=True):
    _titulo(pdf, 105, 284, titulo, sub)
    y = 122
    if regla:
        x = 80
        pdf.linea(x, y, x + 50, y, NEGRO, 0.25)
        for i in range(51):
            pdf.linea(x + i, y, x + i, y + (3.5 if i % 10 == 0 else 2.5 if i % 5 == 0 else 1.6), NEGRO, 0.12)
        for i in range(0, 51, 10):
            pdf.texto(str(i), x + i, y + 5.2, 2.6)
        pdf.texto('Regla de control: tiene que medir 50 mm justos.', 105, y - 3.2, 2.8, color=GRIS)
    y -= 11
    for n in notas:
        pdf.texto(n, 22, y, 3.1, lado='i')
        y -= 5


PATITAS = ('5V', 'GND', 'DIN', 'CLK', 'LOAD')


def _frente_principal(v):
    v.placa((0.93, 0.85, 0.77))
    v.dibujos(pcbnew.F_Fab)
    v.agujeros(True)
    for b in range(8):
        v.nota('Q%d' % b, 'Q%d' % b, 1.9, 3.0, 1.9, negrita=True)
    v.nota('U1  Arduino Nano', 'U1', 0, 2, 2.4, negrita=True, giro=90)
    v.nota('U2  ULN2003A', 'U2', 0, -0.5, 2.4, negrita=True, giro=90)
    for i, t in enumerate(('azul', 'rosa', 'amar.', 'nar.', 'rojo')):
        v.nota(t, 'J1', 2.5 * (i - 2), 2.75, 1.4, lado='i', giro=90)
    v.nota('J1  MOTOR', 'J1', 0, -1.9, 1.9, negrita=True)
    for i, t in enumerate(('GND', 'VCC', 'SCL', 'SDA')):
        v.nota(t, 'J2', 2.54 * (i - 1.5), -1.7, 1.4, lado='d', giro=90)
    v.nota('J2  PANTALLA', 'J2', 1.4, 2.3, 1.9, negrita=True)
    v.nota('+', 'J3', -2.1, 0, 2.6, pata=1, negrita=True, color=ROJO)
    v.nota('−', 'J3', 0, -2.0, 2.6, pata=2, negrita=True, color=ROJO)
    v.nota('BRAZO', 'J3', 1.9, 0.6, 1.3, pata=2, negrita=True, giro=90)
    for i, t in enumerate(PATITAS):
        v.nota(t, 'J4', 0, 1.9, 1.3, pata=i + 1)
    v.nota('J4  LUCES', 'J4', 0, 13.4, 1.9, pata=1, negrita=True)
    v.nota('J5  5 V', 'J5', 0, 10.7, 2.4, negrita=True)
    v.nota('+ al centro', 'J5', 0, 5.2, 1.4, color=ROJO)
    v.medio('P1  alambre', 'P1', 1.7, dx=0.1, dy=6.0, negrita=True, giro=74.9)
    for b in range(8):
        v.nota('R%d' % b, 'RN1', 0, 2.3, 1.3, pata=b + 2)
    v.nota('RN1: ocho de 10k', 'RN1', 0, -2.6, 1.9, pata=6, negrita=True)
    v.nota('común', 'RN1', 1.7, 0, 1.3, pata=1, lado='i')
    v.medio('R8  1k', 'R8', 1.6, negrita=True, giro=90)
    v.medio('R9  1k', 'R9', 1.6, negrita=True)
    v.medio('C1', 'C1', 1.8, negrita=True, giro=90)
    v.nota('C2', 'C2', -8.6, 1.3, 2.4, negrita=True)
    v.nota('220 µF', 'C2', -8.6, -1.5, 2.0)
    v.nota('SW1', 'SW1', 0, -4.6, 1.5)
    v.nota('A', 'SW1', 0, 0, 2.6, negrita=True)
    v.nota('SW2', 'SW2', 0, -4.6, 1.5)
    v.nota('B', 'SW2', 0, 0, 2.6, negrita=True)


def _frente_brazo(v):
    v.placa((0.93, 0.85, 0.77))
    v.dibujos(pcbnew.F_Fab)
    v.agujeros(True)
    for b in range(8):
        v.nota('LED%d' % b, 'LED%d' % b, 0, 2.8, 1.35, negrita=True)
    v.nota('+', 'J11', 2.3, 0, 2.6, pata=1, negrita=True, color=ROJO)
    v.nota('−', 'J11', 2.4, 0, 2.6, pata=2, negrita=True, color=ROJO)
    for i in range(11, 15):
        v.medio('R%d 100' % i, 'R%d' % i, 1.35, negrita=True, giro=7.8)


def _frente_luces(v):
    v.placa((0.93, 0.85, 0.77))
    v.dibujos(pcbnew.F_Fab, textos=False)
    v.agujeros(True)
    for b in range(8):
        v.nota('B', 'LB%d' % b, 0, 0, 1.7, negrita=True)
        v.nota('R', 'LR%d' % b, 0, 0, 1.7, negrita=True, color=ROJO)
        (x0, y0), (x1, y1) = v.en('LB%d' % b), v.en('LR%d' % b)
        v.pdf.texto(str(1 << b), (x0 + x1) / 2, (y0 + y1) / 2 - 3.35 * v.e, 1.5 * v.e, color=GRIS)
    v.nota('U3  MAX7219', 'U3', 0, 0, 2.4, negrita=True)
    v.nota('muesca', 'U3', 13.6, 0, 1.3, giro=90)
    v.medio('R21 33k', 'R21', 1.35, negrita=True)
    v.medio('C21', 'C21', 1.7, negrita=True, giro=90)
    for i, t in enumerate(PATITAS[:4]):
        v.nota(t, 'J21', 0, 1.9, 1.3, pata=i + 1)
    v.nota(PATITAS[4], 'J21', -1.6, 0, 1.3, pata=5, lado='d')
    v.nota('J21', 'J21', -2.4, 0, 1.7, pata=1, negrita=True, lado='d')
    v.medio('P21', 'P21', 1.4, dx=1.3, negrita=True, giro=90)
    for r in ('P22', 'P23', 'P24'):
        v.medio(r, r, 1.4, dy=1.3, negrita=True)


def _cobre_principal(v):
    v.placa(COBRE)
    v.agujeros(False)
    for j in ('JP1', 'JP2'):
        x, y = v.en(j)
        v.pdf.circulo(x, y - (1.2 if j == 'JP1' else -1.2) * v.e, 0.75 * v.e, None, AZUL, 0.3 * v.e)


def _cobre_brazo(v):
    v.placa(COBRE)
    v.agujeros(False)


def _cobre_luces(v):
    v.placa(COBRE)
    v.agujeros(False)


def cobre(pcb, ruta):
    """pcb = {nombre: archivo .kicad_pcb}"""
    pdf = Pdf('Cuadro Código Gray: lado del cobre, escala 1:1')
    notas = ('Lado del cobre: así se ven las placas al mirar las soldaduras. Los textos de cobre se tienen que leer derechos.',
             'Todas las piezas van del otro lado: de este hay solo soldaduras y las dos gotas de los círculos azules.',
             'Círculos azules: gota de estaño para la pantalla GND-VCC-SCL-SDA (JP1 a GND, JP2 a 5 V).',
             'Si el módulo es VCC-GND-SCL-SDA, van las dos gotas del otro lado. Nunca arriba y abajo en el mismo puente.')
    pdf.hoja()
    _pie(pdf, 'Lado del cobre, escala 1:1', 'Imprimir al 100 %, sin "ajustar a la página"', notas)
    _cobre_principal(Vista(pdf, pcb['principal'], 60, 165, 1, True))
    _cobre_brazo(Vista(pdf, pcb['brazo'], 81, 140, 1, True))
    _cobre_luces(Vista(pdf, pcb['luces'], 42, 28, 1, True))
    pdf.texto('Placa principal', 105, 269, 3.4, True)
    pdf.texto('Placa del brazo', 105, 157, 3.4, True)
    pdf.texto('Placa de las luces', 105, 66, 3.4, True)
    pdf.hoja()
    _pie(pdf, 'Lado del cobre, al doble', 'Para leer los valores. No sirve para presentar piezas', (), False)
    _cobre_principal(Vista(pdf, pcb['principal'], 15, 70, 2, True))
    _cobre_brazo(Vista(pdf, pcb['brazo'], 57, 30, 2, True))
    pdf.hoja(297, 210)
    _titulo(pdf, 148.5, 197, 'Placa de las luces: lado del cobre, al doble', 'Para leer los valores. No sirve para presentar piezas')
    _cobre_luces(Vista(pdf, pcb['luces'], 22.6, 75, 2, True))
    pdf.guardar(ruta)


def componentes(pcb, ruta):
    """pcb = {nombre: archivo .kicad_pcb}"""
    pdf = Pdf('Cuadro Código Gray: lado de las piezas, escala 1:1')
    notas = ('Lado de las piezas: así se ve la principal mirando el cuadro de frente. El cobre, de atrás, se ve transparentado.',
             'Pad cuadrado: pata larga (LED, fototransistores y C2), positivo (ficha y cables), común (RN1) o pata 1 (el resto).',
             'Fototransistores Q0 a Q7: pata larga = emisor = pad cuadrado, el que está más arriba y a la derecha.',
             'Rayas gruesas: puentes. P1 va forrado y P21 a P24, pelados. RN1 es una red de 9 patas u ocho resistencias paradas.',
             'El Nano va con el USB hacia abajo, el ULN2003A con la muesca hacia arriba y el MAX7219 con la muesca hacia la derecha.',
             'Luces: B = blanco cálido y R = rojo, con la pata larga hacia arriba. De una luz a la otra se cruzan: mirar cada letra.')
    pdf.hoja()
    _pie(pdf, 'Lado de las piezas, escala 1:1', 'Imprimir al 100 %, sin "ajustar a la página"', notas)
    _frente_principal(Vista(pdf, pcb['principal'], 60, 165))
    _frente_brazo(Vista(pdf, pcb['brazo'], 81, 140))
    _frente_luces(Vista(pdf, pcb['luces'], 42, 28))
    pdf.texto('Placa principal', 105, 269, 3.4, True)
    pdf.texto('Placa del brazo (este lado mira al disco)', 105, 157, 3.4, True)
    pdf.texto('Placa de las luces (este lado mira al frente)', 105, 66, 3.4, True)
    pdf.hoja()
    _pie(pdf, 'Lado de las piezas, al doble', 'Para leer los nombres. No sirve para presentar piezas', (), False)
    _frente_principal(Vista(pdf, pcb['principal'], 15, 70, 2))
    _frente_brazo(Vista(pdf, pcb['brazo'], 57, 30, 2))
    pdf.hoja(297, 210)
    _titulo(pdf, 148.5, 197, 'Placa de las luces: lado de las piezas, al doble', 'Para leer los nombres. No sirve para presentar piezas')
    _frente_luces(Vista(pdf, pcb['luces'], 22.6, 75, 2))
    for i, n in enumerate(('Primero lo más bajo: los cuatro alambres y la resistencia. Después el MAX7219, sin zócalo, con la muesca hacia la derecha, y el capacitor.',
                           'Después los LED, bien apoyados, y al final las cinco patitas J21, que salen de 8 a 10 mm para el lado del cobre.',
                           'En cada luz, B es el blanco cálido y R el rojo. La pata larga va en el pad cuadrado, hacia arriba. Abajo, el valor de cada luz.')):
        pdf.texto(n, 148.5, 58 - 7 * i, 4.0)
    pdf.guardar(ruta)
