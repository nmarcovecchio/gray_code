# -*- coding: utf-8 -*-
"""Huellas de las piezas (biblioteca lib/cuadro.pretty).

Todas se dibujan mirando el lado de los componentes, en milimetros y con la y hacia abajo,
como pide KiCad. Reglas para la fresadora: pads de 1,9 mm o mas, mechas de 0,8, 1,0 y 3,2 mm, y ranuras de
1,2 mm de ancho para la ficha de 5 V, que se hacen con la fresa de 1,0.

Pad cuadrado = pata larga (LED, fototransistores, electrolitico), positivo (ficha y cables), comun (fila de
resistencias) o pata 1 (Nano, ULN2003A y conectores).
"""
import math
import os
import uuid

LIB = 'cuadro'
M3D = '${KICAD10_3DMODEL_DIR}/'

PAD = 1.9                 # ancho minimo de un pad
LARGO = 2.6               # largo de los pads ovalados: mas cobre para que no se levanten
RANURA = 1.2              # ancho de las ranuras de la ficha de 5 V
HUECO_PUENTE, BARRA_PUENTE = 0.5, 0.7  # puentes de soldadura de la pantalla


def _id(*partes):
    """Identificador fijo: rehacer la placa no cambia los archivos porque si."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'cuadro-gray/' + '/'.join(map(str, partes))))


def n(v):
    s = '%.4f' % v
    s = s.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


class Huella:
    def __init__(self, nombre, descr, attr='through_hole', dup=False, grupos=()):
        self.nombre, self.descr, self.attr = nombre, descr, attr
        self.dup, self.grupos = dup, grupos
        self.pads, self.dib, self.modelos = [], [], []
        self.ref_xy, self.val_xy = (0, 0), (0, 1.5)

    # ---- pads
    def tht(self, num, x, y, w=PAD, h=PAD, mecha=0.8, forma='oval', corr=(0, 0)):
        """mecha: diametro del agujero, o (largo en x, largo en y) si es una ranura"""
        if forma == 'oval' and abs(w - h) < 1e-6:
            forma = 'circle'
        hueco = 'oval %s %s' % (n(mecha[0]), n(mecha[1])) if isinstance(mecha, tuple) else n(mecha)
        d = '(drill %s%s)' % (hueco, ' (offset %s %s)' % (n(corr[0]), n(corr[1])) if any(corr) else '')
        self.pads.append('(pad "%s" thru_hole %s (at %s %s) (size %s %s) %s (layers "*.Cu" "*.Mask") '
                         '(remove_unused_layers no) (uuid "%s"))'
                         % (num, forma, n(x), n(y), n(w), n(h), d, _id(self.nombre, 'pad', len(self.pads))))

    def smd(self, num, x, y, w, h):
        self.pads.append('(pad "%s" smd rect (at %s %s) (size %s %s) (layers "F.Cu" "F.Mask") (uuid "%s"))'
                         % (num, n(x), n(y), n(w), n(h), _id(self.nombre, 'pad', len(self.pads))))

    def agujero(self, x, y, d):
        self.pads.append('(pad "" np_thru_hole circle (at %s %s) (size %s %s) (drill %s) '
                         '(layers "*.Cu" "*.Mask") (uuid "%s"))'
                         % (n(x), n(y), n(d), n(d), n(d), _id(self.nombre, 'pad', len(self.pads))))

    def ranura(self, x, y, w, h):
        """ranura sin cobre"""
        self.pads.append('(pad "" np_thru_hole oval (at %s %s) (size %s %s) (drill oval %s %s) '
                         '(layers "*.Cu" "*.Mask") (uuid "%s"))'
                         % (n(x), n(y), n(w), n(h), n(w), n(h), _id(self.nombre, 'pad', len(self.pads))))

    # ---- dibujos
    def _dib(self, texto):
        self.dib.append(texto % _id(self.nombre, 'dib', len(self.dib)))

    def linea(self, x0, y0, x1, y1, capa='F.Fab', w=0.15):
        self._dib('(fp_line (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (layer "%s") (uuid "%%s"))'
                  % (n(x0), n(y0), n(x1), n(y1), n(w), capa))

    def rect(self, x0, y0, x1, y1, capa='F.Fab', w=0.15):
        self._dib('(fp_rect (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (fill no) (layer "%s") '
                  '(uuid "%%s"))' % (n(x0), n(y0), n(x1), n(y1), n(w), capa))

    def circulo(self, x, y, r, capa='F.Fab', w=0.15):
        self._dib('(fp_circle (center %s %s) (end %s %s) (stroke (width %s) (type solid)) (fill no) (layer "%s") '
                  '(uuid "%%s"))' % (n(x), n(y), n(x + r), n(y), n(w), capa))

    def poli(self, pts, capa='F.CrtYd', w=0.05):
        self._dib('(fp_poly (pts %s) (stroke (width %s) (type solid)) (fill no) (layer "%s") (uuid "%%s"))'
                  % (' '.join('(xy %s %s)' % (n(x), n(y)) for x, y in pts), n(w), capa))

    def texto(self, t, x, y, tam=1.0, ang=0, capa='F.Fab', just=''):
        self._dib('(fp_text user "%s" (at %s %s %s) (unlocked yes) (layer "%s") (uuid "%%s") (effects (font '
                  '(size %s %s) (thickness %s))%s))'
                  % (t, n(x), n(y), n(ang), capa, n(tam), n(tam), n(tam * 0.15), ' (justify %s)' % just if just else ''))

    def patio(self, x0, y0, x1, y1):
        """espacio reservado de la pieza (courtyard)"""
        self.rect(x0, y0, x1, y1, 'F.CrtYd', 0.05)

    def modelo(self, archivo, desp=(0, 0, 0), giro=(0, 0, 0), escala=(1, 1, 1)):
        self.modelos.append('(model "%s" (offset (xyz %s %s %s)) (scale (xyz %s %s %s)) (rotate (xyz %s %s %s)))'
                            % ((M3D + archivo,) + tuple(n(v) for v in tuple(desp) + tuple(escala) + tuple(giro))))

    def escribir(self, carpeta):
        prop = lambda k, v, xy, capa, oculto: (
            '(property "%s" "%s" (at %s %s 0) (unlocked yes) (layer "%s")%s (uuid "%s") (effects (font (size 1 1) '
            '(thickness 0.15))))' % (k, v, n(xy[0]), n(xy[1]), capa, ' (hide yes)' if oculto else '', _id(self.nombre, k)))
        s = ['(footprint "%s"' % self.nombre, '(version 20260206)', '(generator "pcbnew")', '(generator_version "10.0")',
             '(layer "F.Cu")', '(descr "%s")' % self.descr,
             prop('Reference', 'REF**', self.ref_xy, 'F.Fab', False), prop('Value', self.nombre, self.val_xy, 'F.Fab', True),
             prop('Datasheet', '', (0, 0), 'F.Fab', True), prop('Description', '', (0, 0), 'F.Fab', True),
             '(attr %s)' % self.attr, '(duplicate_pad_numbers_are_jumpers %s)' % ('yes' if self.dup else 'no')]
        if self.grupos:
            s.append('(jumper_pad_groups %s)' % ' '.join('(%s)' % ' '.join('"%s"' % p for p in g) for g in self.grupos))
        s += self.dib + self.pads + ['(embedded_fonts no)'] + self.modelos + [')']
        with open(os.path.join(carpeta, self.nombre + '.kicad_mod'), 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(s) + '\n')


NANO_PINES = ['TX', 'RX', 'RST', 'GND', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7', 'D8', 'D9', 'D10', 'D11', 'D12',
              'D13', '3V3', 'AREF', 'A0', 'A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'A7', '5V', 'RST', 'GND', 'VIN']


def crear(M):
    """Todas las huellas, con las medidas de comun/medidas.json (M)."""
    h = {}

    def nueva(nombre, descr, **k):
        h[nombre] = Huella(nombre, descr, **k)
        return h[nombre]

    # Arduino Nano soldado con sus tiras de pines, USB hacia abajo. Sus dos GND (4 y 29) estan unidos por dentro.
    na = M['nano']
    f = nueva('Nano', 'Arduino Nano con sus dos tiras de 15 pines, soldado directo y con el USB hacia abajo', grupos=[('4', '29')])
    x1, x2 = na['fila_izquierda_x'] - na['centro_x'], na['fila_derecha_x'] - na['centro_x']
    medio = na['primer_pin_y'] + 7 * na['paso']
    for i in range(15):
        y = (i - 7) * na['paso']
        f.tht(i + 1, x1, y, LARGO, PAD, 1.0, 'rect' if i == 0 else 'oval')
        f.tht(30 - i, x2, y, LARGO, PAD, 1.0)
        f.texto(NANO_PINES[i], x1 + 1.7, y, 0.9, just='left')
        f.texto(NANO_PINES[29 - i], x2 - 1.7, y, 0.9, just='right')
    abajo = medio - na['borde_usb_y']
    f.rect(-na['ancho'] / 2, abajo - na['largo'], na['ancho'] / 2, abajo)
    f.rect(-3.9, abajo - 7.5, 3.9, abajo + 1.5)
    f.texto('USB', 0, abajo - 3, 1.6)
    f.patio(-na['ancho'] / 2 - 0.1, abajo - na['largo'] - 0.1, na['ancho'] / 2 + 0.1, abajo + 0.3)
    f.ref_xy, f.val_xy = (0, 2), (0, 4)

    # Fototransistor: colector (1, pata corta) y emisor (2, pata larga)
    f = nueva('LPT2021', 'Fototransistor de 3 mm LPT2021. 1 = colector, pata corta. 2 = emisor, pata larga')
    f.tht(1, 0, 1.27, LARGO, PAD, 0.8)
    f.tht(2, 0, -1.27, LARGO, PAD, 0.8, 'rect')
    f.circulo(0, 0, 1.5)
    f.circulo(0, 0, 2.0)
    f.patio(-2.3, -2.4, 2.3, 2.4)
    f.val_xy = (0, 0)

    # Ficha de 5 V. El origen es el medio de su frente, por donde entra el plug; las patas salen de medidas.json
    al = M['alimentacion']
    f = nueva('Ficha_5V', 'Hembra DC-005 para plug de 5,5 x 2,1 mm. 1 = centro (+), pad cuadrado. 2 = manga (-)')
    (px, py), (gx, gy), (lx, ly) = ((q[0] - al['centro_x'], al['frente_y'] - q[1]) for q in (al['patas_xy'][k] for k in ('centro', 'manga', 'costado')))
    f.tht(1, px, py, 4.5, 2.4, (3.6, RANURA), 'rect')
    f.tht(2, gx, gy, 4.5, 2.4, (3.6, RANURA))
    f.ranura(lx, ly, RANURA, 3.2)
    m, fondo = al['ancho'] / 2, al['frente_y'] - al['fondo_y']
    f.rect(-m, fondo, m, 0)
    f.linea(-m, -3.5, m, -3.5)
    f.circulo(0, -3.5 / 2, 1.05)
    f.patio(-m - 0.1, fondo - 0.1, lx + 0.8, 0.1)
    f.ref_xy, f.val_xy = (0, -10.7), (0, -9)
    f.modelo('Connector_BarrelJack.3dshapes/BarrelJack_Horizontal.step', (px, -py, 0), (0, 0, -90))

    # Las ocho resistencias de los sensores en una sola fila: red de 9 patas (SIP-9), u ocho comunes paradas
    f = nueva('Fila_8_resistencias', 'Red de 8 resistencias con comun (SIP-9), u ocho de 1/4 W paradas. 1 = comun, pad cuadrado')
    for i in range(9):
        f.tht(i + 1, i * 2.54, 0, PAD, LARGO, 0.8, 'oval' if i else 'rect')
    f.rect(-1.27, -1.25, 8 * 2.54 + 1.27, 1.25)
    f.linea(1.27, -1.25, 1.27, 1.25)
    f.patio(-1.4, -1.4, 8 * 2.54 + 1.4, 1.4)
    f.ref_xy, f.val_xy = (4 * 2.54, -2.4), (4 * 2.54, 2.4)
    f.modelo('Resistor_THT.3dshapes/R_Array_SIP9.step')

    # Resistencias comunes de 1/4 W, acostadas. La del brazo va apenas torcida: esquiva la pestana del LED
    for nombre, descr, dx, dy, mod in (('Resistencia_7mm', 'Resistencia de 1/4 W acostada', 7.62, 0, 'P7.62mm'),
                                       ('Resistencia_brazo', 'Resistencia de 1/4 W acostada, del lado de los LED', 7.62, -1.05, 'P7.62mm')):
        f = nueva(nombre, descr)
        f.tht(1, 0, 0, PAD, PAD, 0.8)
        f.tht(2, dx, dy, PAD, PAD, 0.8)
        l = (dx ** 2 + dy ** 2) ** 0.5
        ux, uy, a0, a1 = dx / l, dy / l, (l - 6.3) / 2, (l + 6.3) / 2
        esq = [(ux * a - uy * s, uy * a + ux * s) for a, s in ((a0, -1.25), (a1, -1.25), (a1, 1.25), (a0, 1.25))]
        for q, r in zip(esq, esq[1:] + esq[:1]):
            f.linea(*q, *r)
        f.linea(0, 0, ux * a0, uy * a0)
        f.linea(ux * a1, uy * a1, dx, dy)
        esq = [(ux * a - uy * s, uy * a + ux * s) for a, s in ((-1.0, -1.0), (a0 - 0.1, -1.0), (a0 - 0.1, -1.3), (a1 + 0.1, -1.3),
                                                               (a1 + 0.1, -1.0), (l + 1.0, -1.0), (l + 1.0, 1.0), (a1 + 0.1, 1.0),
                                                               (a1 + 0.1, 1.3), (a0 - 0.1, 1.3), (a0 - 0.1, 1.0), (-1.0, 1.0))]
        f.poli(esq)
        f.ref_xy, f.val_xy = (dx / 2, dy / 2), (dx / 2, dy / 2 + 2)
        f.modelo('Resistor_THT.3dshapes/R_Axial_DIN0207_L6.3mm_D2.5mm_%s_Horizontal.step' % mod, (0, 0, 0), (0, 0, math.degrees(math.atan2(dy, dx))))

    # Capacitor ceramico multicapa, con las patas a 5 mm. El de disco es muy alto para la placa de las luces
    f = nueva('Ceramico_5mm', 'Capacitor ceramico multicapa, patas a 5 mm')
    f.tht(1, 0, 0, PAD, PAD, 0.8)
    f.tht(2, 5.08, 0, PAD, PAD, 0.8)
    f.rect(0.04, -1.25, 5.04, 1.25)
    f.patio(-1.05, -1.35, 6.13, 1.35)
    f.ref_xy, f.val_xy = (2.54, 0), (2.54, 2)
    f.modelo('Capacitor_THT.3dshapes/C_Disc_D5.0mm_W2.5mm_P5.00mm.step')

    # ULN2003A en zocalo
    f = nueva('DIP16_zocalo', 'ULN2003A en zocalo DIP-16')
    for i in range(8):
        f.tht(i + 1, -3.81, (i - 3.5) * 2.54, LARGO, PAD, 0.8, 'rect' if i == 0 else 'oval')
        f.tht(16 - i, 3.81, (i - 3.5) * 2.54, LARGO, PAD, 0.8)
    f.rect(-5.08, -10.16, 5.08, 10.16)
    f.linea(-1, -10.16, -1, -9.2)
    f.linea(-1, -9.2, 1, -9.2)
    f.linea(1, -9.2, 1, -10.16)
    f.patio(-5.15, -10.2, 5.15, 10.2)
    f.modelo('Package_DIP.3dshapes/DIP-16_W7.62mm_Socket.step', (-3.81, 8.89, 0))
    f.modelo('Package_DIP.3dshapes/DIP-16_W7.62mm.step', (-3.81, 8.89, 4.2))

    # MAX7219 de las luces, soldado directo: con zocalo no entra entre la placa y el frente
    f = nueva('DIP24', 'MAX7219 en DIP-24 angosto, soldado sin zocalo')
    for i in range(12):
        f.tht(i + 1, -3.81, (i - 5.5) * 2.54, PAD, PAD, 0.8, 'rect' if i == 0 else 'oval')
        f.tht(24 - i, 3.81, (i - 5.5) * 2.54, PAD, PAD, 0.8)
    f.rect(-3.3, -15.2, 3.3, 15.2)
    f.linea(-1, -15.2, -1, -14.2)
    f.linea(-1, -14.2, 1, -14.2)
    f.linea(1, -14.2, 1, -15.2)
    f.patio(-4.8, -15.9, 4.8, 15.9)
    f.modelo('Package_DIP.3dshapes/DIP-24_W7.62mm.step', (-3.81, 13.97, 0))

    # Conector del motor. Los pads se alargan hacia afuera: aguantan el tiron al desenchufar
    f = nueva('JST_XH_5', 'Conector JST-XH de 5 pines, para el motor')
    for i in range(5):
        f.tht(i + 1, (i - 2) * 2.5, 0, 1.95, 2.55, 1.0, 'rect' if i == 0 else 'oval', corr=(0, -0.3))
    f.rect(-7.45, -2.35, 7.45, 3.4)
    f.rect(-6.6, -1.6, 6.6, 2.9)
    f.patio(-7.5, -2.4, 7.5, 3.4)
    f.modelo('Connector_JST.3dshapes/JST_XH_B5B-XH-A_1x05_P2.50mm_Vertical.step', (-5, 0, 0))

    # Zocalo hembra de la pantalla. Pads 1 y 2 cortos: arriba y abajo van los puentes de soldadura
    f = nueva('Zocalo_OLED', 'Zocalo hembra de 4 pines para la pantalla OLED')
    for i in range(4):
        f.tht(i + 1, (i - 1.5) * 2.54, 0, PAD, PAD, 1.0, 'rect' if i == 0 else 'oval')
    f.rect(-5.3, -1.27, 5.3, 1.27)
    f.patio(-5.35, -1.3, 5.35, 1.3)
    f.modelo('Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x04_P2.54mm_Vertical.step', (-3.81, 0, 0), (0, 0, -90))

    # Pulsador de 6 x 6. Las patas enfrentadas (6,5 mm) son el mismo contacto
    f = nueva('Pulsador_6x6', 'Pulsador de 6 x 6 x 5 mm', dup=True)
    for y in (-3.25, 3.25):
        f.tht(1, -2.25, y, 2.2, 2.2, 1.0)
        f.tht(2, 2.25, y, 2.2, 2.2, 1.0)
    f.rect(-3.1, -3.1, 3.1, 3.1)
    f.circulo(0, 0, 1.75)
    f.patio(-3.35, -3.9, 3.35, 3.9)
    f.modelo('Button_Switch_THT.3dshapes/SW_PUSH_6mm.step', (-2.25, -3.25, 0), (0, 0, -90))

    # Electrolitico acostado, hacia la izquierda
    f = nueva('Electrolitico_acostado', 'Electrolitico de hasta 8 x 12 mm, acostado. Pad cuadrado = positivo')
    f.tht(1, 0, -1.75, 2.4, 2.4, 0.8, 'rect')
    f.tht(2, 0, 1.75, 2.4, 2.4, 0.8)
    f.rect(-13.6, -4, -1.6, 4)
    f.linea(-2.6, -4, -2.6, 4)
    f.linea(-1.6, 1.75, 0, 1.75)
    f.linea(-1.6, -1.75, 0, -1.75)
    f.texto('+', -4, -1.75, 1.6)
    f.patio(-13.8, -4.2, 1.4, 4.2)

    # Agujero de tornillo
    pl = M['placa_principal']
    f = nueva('Agujero_M3', 'Agujero para tornillo M3', attr='exclude_from_pos_files exclude_from_bom allow_missing_courtyard')
    f.agujero(0, 0, pl['agujero_diametro'])
    f.circulo(0, 0, pl['poste_diametro'] / 2)
    f.circulo(0, 0, pl['poste_diametro'] / 2, 'F.CrtYd', 0.05)

    # LED de 3 mm: 1 = catodo, 2 = anodo (pata larga, pad cuadrado). En las luces van de a dos, pestana contra pestana
    for nombre, descr, r in (('LED_3mm', 'LED infrarrojo de 3 mm', 2.02), ('LED_3mm_luz', 'LED de color de 3 mm', 1.94)):
        f = nueva(nombre, descr + '. 1 = catodo. 2 = anodo, pata larga, pad cuadrado')
        f.tht(1, -1.27, 0, PAD, 2.3, 0.8)
        f.tht(2, 1.27, 0, PAD, 2.3, 0.8, 'rect')
        f.circulo(0, 0, 1.5)
        f.circulo(0, 0, min(r, 1.95))
        arco = [(r * math.cos(math.radians(g)), r * math.sin(math.radians(g))) for g in range(40, 141, 10)]
        lado = [(2.3, 1.2)] + arco + [(-2.3, 1.2)]              # la pestana redonda y los pads: justo al lado pasa la resistencia
        f.poli(lado + [(-x, -y) for x, y in lado])
        f.modelo('LED_THT.3dshapes/LED_D3.0mm.step', (-1.27, 0, 0))

    # Alambres pelados de la placa de luces, del lado de las piezas: puntas de patas cortadas
    for nombre, largo in (('Puente_5mm', 5.08), ('Puente_14mm', 14.27)):
        f = nueva(nombre, 'Puente de alambre de %s mm, del lado de las piezas' % n(largo), attr='through_hole exclude_from_pos_files exclude_from_bom',
                  grupos=[('1', '2')])
        f.tht(1, 0, 0, PAD, PAD, 0.8)
        f.tht(2, largo, 0, PAD, PAD, 0.8)
        f.linea(0, 0, largo, 0, w=0.8)
        f.patio(-1, -1, largo + 1, 1)
        f.ref_xy = f.val_xy = (largo / 2, 1.6)

    # Puente de soldadura de tres pads: 1 arriba (5 V), 2 el pin de la pantalla, 3 abajo (GND)
    f = nueva('Puente_5V_GND', 'Puente de soldadura: el pin de la pantalla a 5 V (1) o a GND (3)', attr='smd exclude_from_pos_files exclude_from_bom allow_missing_courtyard')
    dy = PAD / 2 + HUECO_PUENTE + BARRA_PUENTE / 2
    f.smd(1, 0, -dy, 2.8, BARRA_PUENTE)
    f.smd(2, 0, 0, PAD, PAD)
    f.smd(3, 0, dy, 2.8, BARRA_PUENTE)
    return h


def cables(nombre, descr, puntos, a_kicad, puente=False, mecha=1.0):
    """Puntos para soldar cables, {numero: (x, y)} en las coordenadas de la placa. El 1 es el positivo y el origen.

    puente = un alambre pelado que une los dos puntos por el lado de las piezas."""
    f = Huella(nombre, descr, attr='through_hole exclude_from_pos_files' + (' exclude_from_bom' if puente else ''), grupos=[('1', '2')] if puente else ())
    x0, y0 = a_kicad(*puntos[1])
    ps = {k: (round(a_kicad(*q)[0] - x0, 4), round(a_kicad(*q)[1] - y0, 4)) for k, q in puntos.items()}
    for num, (x, y) in ps.items():
        f.tht(num, x, y, 2.4, 2.4, mecha, 'rect' if num == 1 and not puente else 'oval')
        f.patio(x - 1.25, y - 1.25, x + 1.25, y + 1.25)
    if puente:
        f.linea(*ps[1], *ps[2], w=0.8)
        f.ref_xy = f.val_xy = ((ps[1][0] + ps[2][0]) / 2 + 2, (ps[1][1] + ps[2][1]) / 2)
    return f


def guardar(huellas, carpeta):
    os.makedirs(carpeta, exist_ok=True)
    for viejo in os.listdir(carpeta):
        if viejo.endswith('.kicad_mod') and viejo[:-10] not in huellas:
            os.remove(os.path.join(carpeta, viejo))
    for f in huellas.values():
        f.escribir(carpeta)
