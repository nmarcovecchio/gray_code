# -*- coding: utf-8 -*-
"""Simbolos y escritura del esquema (.kicad_sch).

Los simbolos comunes (resistencia, LED, transistor...) se copian de las bibliotecas de KiCad; el Nano,
el ULN2003A y los conectores se dibujan aca con las patas en el mismo lugar que en la placa.
"""
import os
import re
import uuid

from huellas import LIB, NANO_PINES, n


def _uuid(*partes):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'cuadro-gray/esquema/' + '/'.join(map(str, partes))))


# ------------------------------------------------------------------ simbolos
DE_KICAD = {'R': 'Device:R', 'C': 'Device:C', 'C_Polarized': 'Device:C_Polarized', 'LED': 'Device:LED',
            'Q_Photo_NPN': 'Device:Q_Photo_NPN', 'SW_Push': 'Switch:SW_Push', '+5V': 'power:+5V', 'GND': 'power:GND',
            'PWR_FLAG': 'power:PWR_FLAG', 'MountingHole': 'Mechanical:MountingHole',
            'Barrel_Jack': 'Connector:Barrel_Jack', 'MAX7219': 'Driver_LED:MAX7219'}
SENSORES = 20.32          # distancia entre un sensor y el siguiente en el esquema


def _bloque(t, i):
    """texto del parentesis que empieza en t[i]"""
    d, j = 0, i
    while True:
        c = t[j]
        if c == '"':
            j += 1
            while t[j] != '"':
                j += 2 if t[j] == '\\' else 1
        elif c == '(':
            d += 1
        elif c == ')':
            d -= 1
            if d == 0:
                return t[i:j + 1]
        j += 1


def _pin(tipo, x, y, ang, nombre, num, largo=5.08):
    return ('(pin %s line (at %s %s %s) (length %s) (name "%s" (effects (font (size 1.27 1.27)))) '
            '(number "%s" (effects (font (size 1.27 1.27)))))' % (tipo, n(x), n(y), ang, n(largo), nombre, num))


def _simbolo(nombre, ref, descr, cuerpo, pines, extra='', medio_alto=None, nombres=True):
    prop = lambda k, v, y, oc: ('(property "%s" "%s" (at 0 %s 0)%s (effects (font (size 1.27 1.27))))'
                                % (k, v, n(y), ' (hide yes)' if oc else ''))
    x0, y0, x1, y1 = cuerpo
    return ('(symbol "%s" (pin_names (offset 1.016)%s) (exclude_from_sim no) (in_bom yes) (on_board yes) %s %s %s %s %s '
            '(symbol "%s_0_1" (rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type default)) '
            '(fill (type background))) %s) (symbol "%s_1_1" %s) (embedded_fonts no))'
            % (nombre, '' if nombres else ' (hide yes)', prop('Reference', ref, y1 + 2.54, False), prop('Value', nombre, y0 - 2.54, False),
               prop('Footprint', '', 0, True), prop('Datasheet', '', 0, True), prop('Description', descr, 0, True),
               nombre, n(x0), n(y0), n(x1), n(y1), extra, nombre, ' '.join(pines)))


def simbolos(kicad_symbols):
    """{nombre: texto} con todos los simbolos de la biblioteca del proyecto"""
    s, cache = {}, {}
    for nombre, origen in DE_KICAD.items():
        lib, sim = origen.split(':')
        if lib not in cache:
            cache[lib] = open(os.path.join(kicad_symbols, lib + '.kicad_sym'), encoding='utf-8').read()
        t = cache[lib]
        s[nombre] = _bloque(t, t.index('(symbol "%s"' % sim))

    txt = lambda t, x, y, tam=1.27, a=0: ('(text "%s" (at %s %s %d) (effects (font (size %s %s))))'
                                          % (t, n(x), n(y), a * 10, n(tam), n(tam)))
    # Nano: igual que en la placa, mirando de frente y con el USB abajo
    tipos = {'5V': 'power_out', '3V3': 'power_out', 'GND': 'passive', 'A7': 'passive', 'VIN': 'power_in', 'RST': 'input', 'AREF': 'input'}
    pines = []
    for i in range(15):
        y = (7 - i) * 2.54
        for num, x, ang in ((i + 1, -20.32, 0), (30 - i, 20.32, 180)):
            nom = NANO_PINES[num - 1]
            pines.append(_pin(tipos.get(nom, 'bidirectional'), x, y, ang, nom, num))
    usb = '(rectangle (start -3.81 -24.13) (end 3.81 -16.51) (stroke (width 0.254) (type default)) (fill (type none)))' + txt('USB', 0, -20.32)
    s['Nano'] = _simbolo('Nano', 'U', 'Arduino Nano, mirado de frente con el USB abajo', (-15.24, -22.86, 15.24, 21.59), pines, usb)

    pines = [_pin('input', -12.7, (3.5 - i) * 2.54, 0, 'I%d' % (i + 1), i + 1) for i in range(7)]
    pines.append(_pin('power_in', -12.7, -3.5 * 2.54, 0, 'GND', 8))
    pines += [_pin('open_collector', 12.7, (3.5 - i) * 2.54, 180, 'O%d' % (i + 1), 16 - i) for i in range(7)]
    pines.append(_pin('passive', 12.7, -3.5 * 2.54, 180, 'COM', 9))
    s['ULN2003A'] = _simbolo('ULN2003A', 'U', 'Siete llaves a GND con diodos de proteccion', (-7.62, -11.43, 7.62, 11.43), pines)

    def conector(nombre, ref, descr, nombres):
        k = len(nombres)
        alto = k * 1.27 + 1.27
        s[nombre] = _simbolo(nombre, ref, descr, (-7.62, -alto, 7.62, alto),
                             [_pin('passive', -12.7, ((k - 1) / 2 - i) * 2.54, 0, t, i + 1) for i, t in enumerate(nombres)])
    conector('Motor', 'J', 'Conector JST-XH del 28BYJ-48', ['azul', 'rosa', 'amarillo', 'naranja', 'rojo'])
    conector('Pantalla', 'J', 'OLED de 1,3 pulgadas SH1106', ['GND', 'VCC', 'SCL', 'SDA'])
    conector('Cables_2', 'J', 'Dos cables soldados', ['+', '-'])
    conector('Patitas_5', 'J', 'Cinco patitas soldadas entre la placa principal y la de luces', ['5V', 'GND', 'DIN', 'CLK', 'LOAD'])
    # Las ocho resistencias en fila, separadas para que cada una quede arriba de su sensor: bit 7 a la izquierda y el comun a la derecha
    x = lambda b: (3.5 - b) * SENSORES
    raya = lambda *pts: '(polyline (pts %s) (stroke (width 0.254) (type default)) (fill (type none)))' % ' '.join('(xy %s %s)' % (n(a), n(b)) for a, b in pts)
    dibujo = raya((x(7), 3.81), (x(0) + 7.62, 3.81), (x(0) + 7.62, 5.08))
    for b in range(8):
        dibujo += raya((x(b), 3.81), (x(b), 2.54)) + raya((x(b), -2.54), (x(b), -3.81)) + (
            '(rectangle (start %s 2.54) (end %s -2.54) (stroke (width 0.254) (type default)) (fill (type none)))' % (n(x(b) - 1.016), n(x(b) + 1.016)))
    s['Fila_resistencias'] = _simbolo('Fila_resistencias', 'RN', 'Red de 8 resistencias con un comun, u ocho resistencias paradas',
                                      (x(7) - 5.08, -3.81, x(0) + 10.16, 5.08),
                                      [_pin('passive', x(0) + 7.62, 7.62, 270, 'comun', 1, 2.54)]
                                      + [_pin('passive', x(b), -6.35, 90, 'R%d' % b, b + 2, 2.54) for b in range(8)], dibujo, nombres=False)
    s['Puente_alambre'] = _simbolo('Puente_alambre', 'P', 'Alambre pelado del lado de las piezas', (-1.905, -0.635, 1.905, 0.635),
                                   [_pin('passive', -5.08, 0, 0, '1', 1, 3.175), _pin('passive', 5.08, 0, 180, '2', 2, 3.175)], nombres=False)
    s['Puente'] = _simbolo('Puente', 'JP', 'Puente de soldadura: unir el pin de la pantalla con uno solo de los dos lados',
                           (-1.905, -5.08, 1.905, 5.08),
                           [_pin('passive', 0, 7.62, 270, '5V', 1, 2.54), _pin('passive', 5.08, 0, 180, 'pin', 2, 3.175),
                            _pin('passive', 0, -7.62, 90, 'GND', 3, 2.54)],
                           '(polyline (pts (xy -1.905 1.27) (xy 1.905 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))'
                           '(polyline (pts (xy -1.905 -1.27) (xy 1.905 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))',
                           nombres=False)
    return s


def escribir_biblioteca(sims, ruta):
    with open(ruta, 'w', encoding='utf-8', newline='\n') as f:
        f.write('(kicad_symbol_lib (version 20251024) (generator "kicad_symbol_editor") (generator_version "10.0")\n'
                + '\n'.join(sims[k] for k in sorted(sims)) + '\n)\n')


def patas(texto):
    """{numero: (x, y)} de las puntas de las patas de un simbolo"""
    r = {}
    for m in re.finditer(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) \d+\)', texto):
        num = re.search(r'\(number "([^"]*)"', _bloque(texto, m.start())).group(1)
        r[num] = (float(m.group(1)), float(m.group(2)))
    return r


# ------------------------------------------------------------------ hoja
class Hoja:
    """Una hoja de esquema. Coordenadas en milimetros, y hacia abajo, en la grilla de 1,27."""

    def __init__(self, proyecto, titulo, papel, sims, circuito, notas=()):
        self.p, self.titulo, self.papel, self.sims, self.circuito = proyecto, titulo, papel, sims, circuito
        self.notas = notas
        self.raiz = _uuid(proyecto, 'raiz')
        self.items, self.usados, self.k = [], set(), 0
        self.puestas = {}

    def _id(self, *a):
        self.k += 1
        return _uuid(self.p, self.k, *a)

    def _campo(self, k, v, x, y, oculto=False, just='', tam=1.27, ang=0):
        return ('(property "%s" "%s" (at %s %s %d)%s (effects (font (size %s %s))%s))'
                % (k, v, n(x), n(y), ang, ' (hide yes)' if oculto else '', n(tam), n(tam), ' (justify %s)' % just if just else ''))

    @staticmethod
    def _giro(px, py, ang):
        for _ in range(int(ang // 90) % 4):
            px, py = -py, px
        return px, py

    @staticmethod
    def _derecho(ang, just):
        """KiCad gira los textos con el simbolo: esto los deja siempre derechos"""
        if ang in (90, 180):
            just = {'left': 'right', 'right': 'left'}.get(just, just)
        return (90 if ang in (90, 270) else 0), just

    def _instancia(self, sim, x, y, ang, campos, ref, bom=True, placa=True):
        self.usados.add(sim)
        nums = patas(self.sims[sim])
        self.items.append('(symbol (lib_id "%s:%s") (at %s %s %d) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board %s) (dnp no) '
                          '(uuid "%s") %s %s (instances (project "%s" (path "/%s" (reference "%s") (unit 1)))))'
                          % (LIB, sim, n(x), n(y), ang, 'yes' if bom else 'no', 'yes' if placa else 'no', self.uid(ref), ' '.join(campos),
                             ' '.join('(pin "%s" (uuid "%s"))' % (q, _uuid(self.p, ref, q)) for q in nums), self.p, self.raiz, ref))
        r = {}
        for q, (px, py) in nums.items():
            gx, gy = self._giro(px, py, ang)
            r[q] = (round(x + gx, 4), round(y - gy, 4))
        return r

    def uid(self, ref):
        return _uuid(self.p, 'pieza', ref)

    def pieza(self, ref, sim, x, y, ang=0, ref_xy=None, val_xy=None, just='left', valor=None):
        """Pone una pieza del circuito y devuelve {pata: (x, y)}"""
        huella, val, _ = self.circuito[ref]
        rx, ry = ref_xy or (2.54, -1.27)
        vx, vy = val_xy or (2.54, 1.27)
        bom = not (huella.startswith(('Agujero', 'Puente')))
        tang, tjust = self._derecho(ang, just)
        campos = [self._campo('Reference', ref, x + rx, y + ry, just=tjust, ang=tang),
                  self._campo('Value', val, x + vx, y + vy, just=tjust, ang=tang),
                  self._campo('Footprint', LIB + ':' + huella, x, y, True), self._campo('Datasheet', '', x, y, True),
                  self._campo('Description', '', x, y, True)]
        self.puestas[ref] = self._instancia(sim, x, y, ang, campos, ref, bom)
        return self.puestas[ref]

    def alim(self, red, x, y, hacia='abajo'):
        """+5V, GND o PWR_FLAG con la punta en (x, y)"""
        sim = red
        base = {'arriba': 180, 'abajo': 0, 'derecha': 90, 'izquierda': 270} if red == 'GND' else \
               {'arriba': 0, 'abajo': 180, 'derecha': 270, 'izquierda': 90}
        ang = base[hacia]
        dx, dy, just = {'arriba': (0, -4.6, ''), 'abajo': (0, 4.6, ''), 'derecha': (3.6, 0, 'left'), 'izquierda': (-3.6, 0, 'right')}[hacia]
        self.k += 1
        ref = '#%s%02d' % ('FLG' if red == 'PWR_FLAG' else 'PWR', self.k)
        tang, just = self._derecho(ang, just)
        campos = [self._campo('Reference', ref, x, y, True), self._campo('Value', red, x + dx, y + dy, red == 'PWR_FLAG', just, 1.27, tang),
                  self._campo('Footprint', '', x, y, True), self._campo('Datasheet', '', x, y, True), self._campo('Description', '', x, y, True)]
        self._instancia(sim, x, y, ang, campos, ref)

    def cable(self, *pts):
        for a, b in zip(pts, pts[1:]):
            self.items.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))'
                              % (n(a[0]), n(a[1]), n(b[0]), n(b[1]), self._id('cable')))

    def nodo(self, x, y):
        self.items.append('(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid "%s"))' % (n(x), n(y), self._id('nodo')))

    def libre(self, x, y):
        self.items.append('(no_connect (at %s %s) (uuid "%s"))' % (n(x), n(y), self._id('nc')))

    def etiqueta(self, red, x, y, hacia='derecha'):
        ang, just = {'derecha': (0, 'left'), 'izquierda': (180, 'right'), 'arriba': (90, 'left'), 'abajo': (270, 'right')}[hacia]
        self.items.append('(global_label "%s" (shape bidirectional) (at %s %s %d) (fields_autoplaced yes) (effects (font (size 1.27 1.27)) '
                          '(justify %s)) (uuid "%s") (property "Intersheetrefs" "${INTERSHEET_REFS}" (at %s %s 0) (hide yes) '
                          '(effects (font (size 1.27 1.27)))))' % (red, n(x), n(y), ang, just, self._id('etq', red), n(x), n(y)))

    def nombre(self, red, x, y):
        """nombre escrito sobre un cable"""
        self.items.append('(label "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "%s"))'
                          % (red, n(x), n(y), self._id('nombre', red)))

    def texto(self, t, x, y, tam=1.6, negrita=False, just='left', color=None):
        self.items.append('(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size %s %s)%s%s) (justify %s)) (uuid "%s"))'
                          % (t.replace('\n', '\\n'), n(x), n(y), n(tam), n(tam), ' (thickness %s) (bold yes)' % n(tam * 0.18) if negrita else '',
                             ' (color %d %d %d 1)' % color if color else '', just, self._id('texto')))

    def cuadro(self, x0, y0, x1, y1, titulo, nota=''):
        self.items.append('(rectangle (start %s %s) (end %s %s) (stroke (width 0.2) (type default) (color 150 150 150 1)) (fill (type none)) '
                          '(uuid "%s"))' % (n(x0), n(y0), n(x1), n(y1), self._id('cuadro')))
        self.texto(titulo, x0 + 3, y0 + 4.2, 2.4, True, color=(40, 40, 40))
        if nota:
            self.texto(nota, x0 + 3, y0 + 8.6, 1.5, color=(90, 90, 90))

    def pata(self, ref, num, hacia, largo=0.0):
        """Une una pata con su red: etiqueta, +5V, GND o marca de libre, segun el circuito"""
        x, y = self.puestas[ref][str(num)]
        red = self.circuito[ref][2][num]
        if red is None:
            return self.libre(x, y)
        if largo:
            dx, dy = {'derecha': (1, 0), 'izquierda': (-1, 0), 'arriba': (0, -1), 'abajo': (0, 1)}[hacia]
            self.cable((x, y), (x + dx * largo, y + dy * largo))
            x, y = x + dx * largo, y + dy * largo
        if red in ('+5V', 'GND'):
            self.alim(red, x, y, hacia)
        else:
            self.etiqueta(red, x, y, hacia)

    def escribir(self, ruta, fecha, rev):
        libs = '\n'.join(re.sub(r'^\(symbol "', '(symbol "%s:' % LIB, self.sims[k], count=1) for k in sorted(self.usados))
        coment = ' '.join('(comment %d "%s")' % (i + 1, t) for i, t in enumerate(self.notas))
        s = ('(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") (uuid "%s") (paper "%s")\n'
             '(title_block (title "%s") (date "%s") (rev "%s") %s)\n(lib_symbols\n%s\n)\n%s\n'
             '(sheet_instances (path "/" (page "1")))\n(embedded_fonts no)\n)\n'
             % (self.raiz, self.papel, self.titulo, fecha, rev, coment, libs, '\n'.join(self.items)))
        with open(ruta, 'w', encoding='utf-8', newline='\n') as f:
            f.write(s)


# ------------------------------------------------------------------ las tres hojas
def hoja_principal(sims, circuito):
    h = Hoja('principal', 'Cuadro Código Gray: placa principal', 'A4', sims, circuito,
             ('Una sola cara de cobre. Rehacer con placas/generar.py', 'Etiquetas con el mismo nombre = mismo cable'))

    h.cuadro(12.7, 12.7, 195.58, 71.12, '1. Sensores', '')
    # la fila de resistencias arriba, y cada fototransistor colgado de la suya. El bit 7 a la izquierda, como en la placa
    h.pieza('RN1', 'Fila_resistencias', 99.06, 29.21, 0, (-82.55, -6.35), (-73.66, -6.35))
    h.pata('RN1', 1, 'arriba')
    for b in range(8):
        x, y = h.puestas['RN1'][str(b + 2)]
        h.pieza('Q%d' % b, 'Q_Photo_NPN', x - 2.54, 48.26, 0, (5.08, -1.27), (5.08, 1.27))
        h.cable((x, y), (x, 39.37), (x, 43.18))
        h.cable((x, 39.37), (x + 2.54, 39.37))
        h.nodo(x, 39.37)
        h.etiqueta('BIT%d' % b, x + 2.54, 39.37)
        h.alim('GND', x, 53.34, 'abajo')
    h.texto('Con luz (ranura) el fototransistor conduce y el pin queda en 0; sin luz, su resistencia lo lleva a 5 V.', 15.7, 63.5)
    h.texto('Pata larga = emisor = GND. Pata corta = colector = pin del Nano. El bit 7 es el más cercano al centro del disco.', 15.7, 67.5)

    h.cuadro(198.12, 12.7, 284.48, 71.12, '2. Alimentación')
    h.pieza('J5', 'Barrel_Jack', 209.55, 30.48, 0, (-5.08, -7.62), (0.0, -7.62))
    h.pata('J5', 2, 'derecha')
    h.pieza('P1', 'Puente_alambre', 234.95, 27.94, 0, (-1.905, -2.54), (-1.905, 2.54))
    a, b = h.puestas['J5']['1'], h.puestas['P1']['1']
    h.cable(a, (223.52, a[1]), b)
    h.nodo(223.52, a[1])
    h.alim('+5V', 223.52, a[1], 'arriba')
    h.pata('P1', 2, 'derecha')
    h.pieza('C2', 'C_Polarized', 259.08, 33.02, 0, (3.81, -1.27), (3.81, 1.27))
    h.pata('C2', 1, 'arriba')
    h.pata('C2', 2, 'abajo')
    h.alim('PWR_FLAG', 276.86, 30.48, 'arriba')
    h.cable((276.86, 30.48), (276.86, 35.56))
    h.alim('GND', 276.86, 35.56, 'abajo')
    h.texto('(control de KiCad)', 265.43, 22.86, 1.2, color=(120, 120, 120))
    h.texto('Fuente de 5 V, 1 A o más, con plug de 5,5 x 2,1 mm y\npositivo al centro. NUNCA de 9 o 12 V: quema todo.\nTambién puede entrar por el USB del Nano, que saca los\n5 V por su pin 5V. Con el diodo que trae el Nano se\npueden enchufar los dos sin que la fuente empuje a la compu.', 201.0, 56.5, 1.5)

    h.cuadro(12.7, 73.66, 96.52, 158.75, '3. Arduino Nano', 'Mirado de frente, con el USB abajo')
    h.pieza('U1', 'Nano', 54.61, 113.03, 0, (-15.24, -24.13), (15.24, -24.13))
    for i in range(15):
        h.pata('U1', i + 1, 'izquierda')
        h.pata('U1', 30 - i, 'derecha')
    h.texto('Los dos GND del Nano están unidos por dentro.\nA7 va a GND solo para dejar pasar la pista:\nel programa no la usa.', 15.7, 148.5, 1.5)

    h.cuadro(99.06, 73.66, 204.47, 158.75, '4. Motor y LED del brazo', 'Cada salida del ULN2003A es una llave a GND')
    h.pieza('U2', 'ULN2003A', 133.35, 105.41, 0, (-7.62, -13.97), (-7.62, 13.97))
    for q in range(1, 9):
        h.pata('U2', q, 'izquierda')
    h.pata('U2', 10, 'derecha')
    h.pata('U2', 11, 'derecha')
    h.pata('U2', 9, 'derecha')
    h.pieza('J1', 'Motor', 185.42, 101.6, 0, (-7.62, -10.16), (0, -10.16))
    for i in range(4):
        a, b = h.puestas['U2'][str(16 - i)], h.puestas['J1'][str(i + 1)]
        h.cable(a, b)
        h.nombre('OUT%d' % (i + 1), a[0] + 5.08, a[1])
    h.pata('J1', 5, 'izquierda')
    h.pieza('J3', 'Cables_2', 185.42, 125.73, 0, (-7.62, -6.35), (0, -6.35))
    h.pata('J3', 1, 'izquierda')
    a, b = h.puestas['U2']['12'], h.puestas['J3']['2']
    h.cable(a, (158.75, a[1]), (158.75, b[1]), b)
    h.nombre('OUT5', a[0] + 5.08, a[1])
    h.texto('Motor 28BYJ-48 de 5 V. El cable rojo va a 5 V.\nLas entradas 6 y 7 y sus salidas quedan sin usar.', 130.81, 148.5, 1.5)

    h.cuadro(207.01, 73.66, 284.48, 158.75, '5. Pantalla OLED')
    h.pieza('J2', 'Pantalla', 262.89, 92.71, 0, (-7.62, -8.89), (0, -8.89))
    for q in range(1, 5):
        h.pata('J2', q, 'izquierda')
    h.pieza('C1', 'C', 219.71, 95.25, 0, (3.81, -1.27), (3.81, 1.27))
    h.pata('C1', 1, 'arriba')
    h.pata('C1', 2, 'abajo')
    for k, x in ((1, 219.71), (2, 256.54)):
        h.pieza('JP%d' % k, 'Puente', x, 121.92, 0, (3.81, -5.08), (3.81, 5.08))
        h.pata('JP%d' % k, 1, 'arriba')
        h.pata('JP%d' % k, 2, 'derecha')
        h.pata('JP%d' % k, 3, 'abajo')
    h.texto('Módulo GND-VCC-SCL-SDA: JP1 a GND y JP2 a 5 V.\nMódulo VCC-GND-SCL-SDA: JP1 a 5 V y JP2 a GND.\nNunca los dos lados de un mismo puente: es un\ncortocircuito.', 210.01, 146.5, 1.5)

    h.cuadro(12.7, 161.29, 96.52, 198.12, '6. Pulsadores', 'Comparten pata con las luces: por eso llevan 1k')
    for k, y in ((1, 179.07), (2, 191.77)):
        h.pieza('SW%d' % k, 'SW_Push', 35.56, y, 0, (-5.08, -4.445), (2.54, -4.445))
        h.pata('SW%d' % k, 1, 'izquierda')
        h.pieza('R%d' % (k + 7), 'R', 63.5, y, 270, (-3.81, -2.54), (1.27, -2.54))
        h.cable(h.puestas['SW%d' % k]['2'], h.puestas['R%d' % (k + 7)]['2'])
        h.nombre(circuito['SW%d' % k][2][2], 44.45, y)
        h.pata('R%d' % (k + 7), 1, 'derecha')

    h.cuadro(99.06, 161.29, 152.4, 198.12, '7. Placa de las luces', 'Cinco patitas soldadas')
    h.pieza('J4', 'Patitas_5', 137.16, 184.15, 0, (-7.62, -10.16), (0, -10.16))
    for q in range(1, 6):
        h.pata('J4', q, 'izquierda')

    h.cuadro(154.94, 161.29, 175.26, 198.12, 'M3')
    for k in range(4):
        h.pieza('H%d' % (k + 1), 'MountingHole', 160.02, 172.72 + 6.35 * k, 0, (2.54, 0), (7.62, 0))
    return h


def hoja_luces(sims, circuito):
    h = Hoja('luces', 'Cuadro Código Gray: placa de las luces', 'A4', sims, circuito,
             ('Una sola cara de cobre. Rehacer con placas/generar.py', 'Va adelante de la placa principal, con los LED hacia el frente'))
    h.cuadro(12.7, 12.7, 284.48, 81.28, '1. Las ocho luces', 'Cada una tiene un LED blanco cálido y uno rojo. El peso 128 a la izquierda, como en el cuadro')
    xs, YB, YR = [30.48 + 30.48 * i for i in range(8)], 62.23, 68.58
    for i, x in enumerate(xs):
        b = 7 - i
        h.etiqueta('LUZ%d' % b, x, 31.75, 'arriba')
        h.cable((x, 31.75), (x, 38.1))
        h.nodo(x, 38.1)
        for ref, dx, bus in (('LB%d' % b, -6.35, YB), ('LR%d' % b, 6.35, YR)):
            h.pieza(ref, 'LED', x + dx, 46.99, 90, (3.175, -1.27), (3.175, 1.27))
            h.cable((x, 38.1), (x + dx, 38.1), h.puestas[ref]['2'])
            h.cable(h.puestas[ref]['1'], (x + dx, bus))
    for y, dx, red in ((YB, -6.35, 'BLANCOS'), (YR, 6.35, 'ROJOS')):
        q = [x + dx for x in xs] + [262.89]
        for a, b in zip(q, q[1:]):
            h.cable((a, y), (b, y))
        for x in q[1:-1]:
            h.nodo(x, y)
        h.etiqueta(red, q[-1], y)
    h.texto('El chip prende los blancos y los rojos por turnos, unas 3000 veces por segundo: a la vista quedan prendidos a la vez. Pata larga = ánodo = pad cuadrado, hacia arriba.', 15.7, 76.2)

    h.cuadro(12.7, 83.82, 172.72, 198.12, '2. MAX7219', 'Manda la misma corriente a cada LED, sea del color que sea: por eso no llevan resistencias')
    h.pieza('U3', 'MAX7219', 110.49, 134.62, 0, (-7.62, -24.13), (2.54, -24.13))
    lados = {19: 'arriba', 4: 'abajo', 1: 'izquierda', 12: 'izquierda', 13: 'izquierda'}
    for q in range(1, 25):
        if q not in (9, 18):                                    # la 9 cae en el mismo punto que la 4, y la 18 va a su resistencia
            h.pata('U3', q, lados.get(q, 'derecha'))
    h.pieza('R21', 'R', 77.47, 114.3, 90, (-3.81, -2.54), (1.27, -2.54))
    h.pata('R21', 1, 'izquierda')
    h.cable(h.puestas['R21']['2'], h.puestas['U3']['18'])
    h.nombre('ISET', 87.63, 114.3)
    h.pieza('C21', 'C', 40.64, 134.62, 0, (3.81, -1.27), (3.81, 1.27))
    h.pata('C21', 1, 'arriba')
    h.pata('C21', 2, 'abajo')
    for k, (red, x) in enumerate((('+5V', 30.48), ('GND', 50.8))):
        h.alim('PWR_FLAG', x, 166.37, 'arriba')
        h.cable((x, 166.37), (x, 171.45))
        h.alim(red, x, 171.45, 'abajo')
    h.texto('(marcas para el control de KiCad)', 25.4, 160.02, 1.2, color=(120, 120, 120))
    h.texto('R21 fija la corriente: con 33k, unos 16 mA por LED. Va bien cualquiera entre 27k y 47k.\nCon menos de 27k se pasa del máximo del chip, 20 mA cuando maneja dos grupos.', 15.7, 192.5, 1.5)

    h.cuadro(175.26, 83.82, 284.48, 121.92, '3. A la placa principal', 'Cinco patitas soldadas. DIN y CLK también llevan los pulsadores')
    h.pieza('J21', 'Patitas_5', 238.76, 110.49, 0, (-7.62, -10.16), (0, -10.16))
    for q in range(1, 6):
        h.pata('J21', q, 'izquierda')

    h.cuadro(175.26, 124.46, 254.0, 163.83, '4. Puentes de alambre', 'Unen los rojos por arriba de las otras pistas')
    for k in range(4):
        r = 'P%d' % (21 + k)
        h.pieza(r, 'Puente_alambre', 214.63, 139.7 + 6.35 * k, 0, (-1.905, -1.778), (19.05, 0))
        h.pata(r, 1, 'izquierda', 2.54)
        h.pata(r, 2, 'derecha', 2.54)

    h.cuadro(256.54, 124.46, 284.48, 163.83, 'M3')
    for k in range(2):
        h.pieza('H%d' % (21 + k), 'MountingHole', 261.62, 139.7 + 10.16 * k, 0, (2.54, 0), (8.89, 0))
    return h


def hoja_brazo(sims, circuito, ramas):
    h = Hoja('brazo', 'Cuadro Código Gray: placa del brazo', 'A4', sims, circuito,
             ('Una sola cara de cobre. Rehacer con placas/generar.py', 'Va dentro del brazo, con los LED hacia el disco'))
    h.cuadro(12.7, 12.7, 284.48, 127.0, 'LED infrarrojos del brazo', 'Cuatro ramas iguales. Las prende la salida 5 del ULN2003A (pin D13 del Nano), que cierra a GND')
    y_out, xs = 96.52, [45.72 * (i + 1) for i in range(4)]
    for i, (a, b) in enumerate(ramas):
        x, r = xs[i], 'R%d' % (11 + i)
        h.pieza(r, 'R', x, 44.45)
        h.pata(r, 1, 'arriba')
        h.pieza('LED%d' % a, 'LED', x, 60.96, 90, (5.08, -1.27), (5.08, 1.27))
        h.pieza('LED%d' % b, 'LED', x, 78.74, 90, (5.08, -1.27), (5.08, 1.27))
        h.cable((x, 48.26), (x, 57.15))
        h.nombre('R%d%d' % (a, b), x, 53.34)
        h.cable((x, 64.77), (x, 74.93))
        h.nombre('M%d%d' % (a, b), x, 69.85)
        h.cable((x, 82.55), (x, y_out))
        h.texto('bit %d' % a, x - 17.78, 60.96, 1.8, True)
        h.texto('bit %d' % b, x - 17.78, 78.74, 1.8, True)
    h.pieza('J11', 'Cables_2', 248.92, y_out - 1.27, 0, (-7.62, -6.35), (0, -6.35))
    h.pata('J11', 1, 'izquierda')
    h.alim('PWR_FLAG', 248.92, 40.64, 'arriba')
    h.cable((248.92, 40.64), (248.92, 43.18))
    h.alim('+5V', 248.92, 43.18, 'abajo')
    h.texto('(marca para el control de KiCad)', 236.22, 34.29, 1.2, color=(120, 120, 120))
    xb = xs + [h.puestas['J11']['2'][0]]
    for a, b in zip(xb, xb[1:]):
        h.cable((a, y_out), (b, y_out))
    for x in xs[1:]:
        h.nodo(x, y_out)
    h.nombre('OUT5', 205.74, y_out)
    h.texto('Ánodo (pata larga, pad cuadrado) hacia los 5 V. Corriente de cada rama: (5 V - 2 x 1,25 V - 0,85 V) / 100 ohm = 16 mA; las cuatro, 66 mA.', 15.7, 114.3)
    h.texto('Los dos cables van a los puntos BRAZO + y - de la placa principal.', 15.7, 118.5)
    return h
