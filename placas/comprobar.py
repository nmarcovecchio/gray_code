# -*- coding: utf-8 -*-
"""Comprueba las placas ya generadas contra comun/medidas.json y comun/acuerdo-tecnico.md.

Lee los archivos terminados (no usa nada de lo que calculo generar.py) y termina con error si algo no cierra.
    & "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" placas\\comprobar.py
"""
import json
import math
import os
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, 'partes'))
from kicad import cli, hijo, hijos, leer

TOL = 0.05                       # tolerancia contra medidas.json, en milimetros
PUNTA = 0.4                      # punta con la que se tiene que poder aislar todo
FRESA = 2.0                      # fresa para recortar
VIRGEN = (100.0, 150.0)
PLACAS = ('principal', 'brazo', 'luces')
ATRAS = ('principal', 'luces')   # las que llevan el cobre atras; el brazo lo lleva adelante, hacia quien mira
PIX = 40                         # puntos por milimetro en la simulacion
fallas = 0


def ver(bien, texto):
    global fallas
    fallas += not bien
    print(('  bien  ' if bien else '  MAL   ') + texto)
    return bien


def cerca(a, b, tol=TOL):
    return math.dist(a, b) <= tol


# ------------------------------------------------------------------ lectura del .kicad_pcb
class Pad:
    pass


def leer_placa(nombre):
    t = leer(open(os.path.join(AQUI, nombre, nombre + '.kicad_pcb'), encoding='utf-8').read())
    num = lambda n: [float(v) for v in n[1:] if isinstance(v, str) and re.fullmatch(r'-?[\d.]+', v)]
    r = {'pads': [], 'valor': {}, 'huella': {}, 'cuerpo': {}}
    for f in hijos(t, 'footprint'):
        x, y, a = (num(hijo(f, 'at')) + [0.0])[:3]
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        poner = lambda px, py: (x + px * c + py * s, y - px * s + py * c)
        ref = next(p[2] for p in hijos(f, 'property') if p[1] == 'Reference')
        r['valor'][ref] = next(p[2] for p in hijos(f, 'property') if p[1] == 'Value')
        r['huella'][ref] = f[1]
        fab = [poner(*num(hijo(l, k))[:2]) for tipo in ('fp_rect', 'fp_line') for l in hijos(f, tipo)
               if hijo(l, 'layer')[1] == 'F.Fab' for k in ('start', 'end')]
        if fab:
            r['cuerpo'][ref] = (min(p[0] for p in fab), min(p[1] for p in fab), max(p[0] for p in fab), max(p[1] for p in fab))
        for p in hijos(f, 'pad'):
            q = Pad()
            q.ref, q.num, q.tipo, q.forma = ref, p[1], p[2], p[3]
            q.xy = poner(*num(hijo(p, 'at'))[:2])
            q.w, q.h = num(hijo(p, 'size'))
            m = num(hijo(p, 'drill', ['', '0']))
            q.mecha, q.ranura = (m[0], None) if len(m) == 1 else (0.0, tuple(m))         # agujero redondo, o ranura (largo en x, largo en y)
            if q.ranura:
                k = (max(q.ranura) - min(q.ranura)) / 2
                k = (k, 0) if q.ranura[0] > q.ranura[1] else (0, k)
                b_ = num(hijo(p, 'at'))
                b_ = math.radians(a if len(b_) < 3 else b_[2])
                e = (k[0] * math.cos(b_) + k[1] * math.sin(b_), -k[0] * math.sin(b_) + k[1] * math.cos(b_))
                q.puntas = [(q.xy[0] + s * e[0], q.xy[1] + s * e[1]) for s in (-1, 1)]
            q.red = hijo(p, 'net', ['', ''])[-1].lstrip('/')
            q.capas = hijo(p, 'layers')[1:]
            r['pads'].append(q)
    r['pistas'] = [(hijo(s, 'net')[-1].lstrip('/'), num(hijo(s, 'width'))[0], hijo(s, 'layer')[1]) for s in hijos(t, 'segment')]
    r['vias'] = len(hijos(t, 'via')) + len(hijos(t, 'arc')) + len(hijos(t, 'zone'))
    r['borde'] = [(tuple(num(hijo(l, 'start'))), tuple(num(hijo(l, 'end')))) for l in hijos(t, 'gr_line') if hijo(l, 'layer')[1] == 'Edge.Cuts']
    r['textos'] = [(g[1], hijo(g, 'layer')[1], 'mirror' in str(hijo(g, 'effects'))) for g in hijos(t, 'gr_text')]
    return r


def adentro(q, contorno):
    """si el punto cae adentro del contorno cerrado"""
    s = False
    for (x0, y0), (x1, y1) in zip(contorno, contorno[1:] + contorno[:1]):
        if (y0 > q[1]) != (y1 > q[1]) and q[0] < (x1 - x0) * (q[1] - y0) / (y1 - y0) + x0:
            s = not s
    return s


def esquinas(lados):
    """contorno cerrado a partir de los lados sueltos"""
    v, resto = [lados[0][0], lados[0][1]], list(lados[1:])
    while resto:
        for i, (a, b) in enumerate(resto):
            if cerca(a, v[-1], 1e-3) or cerca(b, v[-1], 1e-3):
                v.append(b if cerca(a, v[-1], 1e-3) else a)
                resto.pop(i)
                break
        else:
            raise SystemExit('El contorno no cierra')
    return v[:-1]


# ------------------------------------------------------------------ medidas y conexiones de la principal
def principal(M, P):
    print('\nPlaca principal contra medidas.json (tolerancia %.2f mm)' % TOL)
    cont = [tuple(p) for p in M['placa_principal']['contorno']]
    v = esquinas(P['borde'])
    dx = min(p[0] for p in v) - min(p[0] for p in cont)
    dy = min(p[1] for p in v) + max(p[1] for p in cont)
    frente = lambda q: (q[0] - dx, dy - q[1])                 # de KiCad a la vista de frente
    for q in P['pads']:
        q.f = frente(q.xy)
    pads = {(q.ref, q.num): q for q in P['pads']}
    en = lambda x, y, lista=P['pads']: [q for q in lista if cerca(q.f, (x, y))]
    vf = [frente(p) for p in v]
    ver(len(vf) == len(cont) and all(any(cerca(a, b) for b in vf) for a in cont), 'contorno: %d esquinas' % len(vf))
    h = [q for q in P['pads'] if q.tipo == 'np_thru_hole' and q.mecha]
    ver(len(h) == 4 and all(len(en(x, y, h)) == 1 for x, y in M['placa_principal']['agujeros_m3'])
        and all(abs(q.mecha - M['placa_principal']['agujero_diametro']) < 1e-6 for q in h), 'cuatro agujeros M3 de 3,2 mm')

    # sensores: posicion, y emisor / colector de cada uno
    a = math.radians(M['lectura']['angulo'])
    n = (-0.5, -math.cos(a))
    na = M['nano']
    izq = {nom: (na['fila_izquierda_x'], na['primer_pin_y'] + i * na['paso']) for i, nom in enumerate(
        'D12 D11 D10 D9 D8 D7 D6 D5 D4 D3 D2 GND RST RX TX'.split())}
    der = {nom: (na['fila_derecha_x'], na['primer_pin_y'] + i * na['paso']) for i, nom in enumerate(
        'D13 3V3 AREF A0 A1 A2 A3 A4 A5 A6 A7 5V RST2 GND2 VIN'.split())}
    nano = {**izq, **der}
    u1 = [q for q in P['pads'] if q.ref == 'U1']
    pata = {nom: en(x, y, u1) for nom, (x, y) in nano.items()}
    if not ver(len(u1) == 30 and all(len(q) == 1 for q in pata.values()), 'las 30 patas del Nano, con el USB hacia abajo'):
        return ver(False, 'sin las patas del Nano en su lugar no se puede controlar el resto')
    pata = {k: q[0] for k, q in pata.items()}
    orden = 'TX RX RST GND D2 D3 D4 D5 D6 D7 D8 D9 D10 D11 D12 D13 3V3 AREF A0 A1 A2 A3 A4 A5 A6 A7 5V RST2 GND2 VIN'.split()
    ver(all(pata[nom].num == str(i + 1) for i, nom in enumerate(orden)), 'numeracion del Nano (1 = TX ... 30 = VIN)')
    red = lambda nom: pata[nom].red
    ver(red('5V') == '+5V' and red('GND') == 'GND' and red('GND2') == 'GND', '5V y los dos GND del Nano')

    bien_pos = bien_pol = bien_red = True
    for bit in range(8):
        S = M['lectura']['sensores_xy'][str(bit)]
        c = en(S[0] + 1.27 * n[0], S[1] + 1.27 * n[1])
        e = en(S[0] - 1.27 * n[0], S[1] - 1.27 * n[1])
        if len(c) != 1 or len(e) != 1 or c[0].ref != e[0].ref:
            bien_pos = False
            continue
        c, e = c[0], e[0]
        bien_pol &= e.red == 'GND' and e.forma == 'rect' and c.red not in ('GND', '+5V') and c.forma != 'rect'
        r = [q for q in P['pads'] if q.red == c.red and q.ref == 'RN1']
        bien_red &= red('D%d' % (2 + bit)) == c.red and len(r) == 1 and sum(q.red == c.red for q in P['pads']) == 3
    ver(bien_pos, 'ocho sensores en su lugar')
    ver(bien_pol, 'fototransistores: emisor (pata larga, pad cuadrado) a GND, arriba a la derecha; colector a su pin')
    fila = sorted((q for q in P['pads'] if q.ref == 'RN1'), key=lambda q: -q.f[0])
    ver(bien_red and P['valor']['RN1'] == '8x10k' and len(fila) == 9 and fila[0].red == '+5V' and fila[0].num == '1' and fila[0].forma == 'rect'
        and len({q.red for q in fila}) == 9 and all(abs(p.f[0] - q.f[0] - 2.54) < TOL and abs(p.f[1] - q.f[1]) < TOL for p, q in zip(fila, fila[1:])),
        'bit 0 a 7 en D2 a D9, cada uno con su resistencia de 10k; el comun de la fila (pad cuadrado, a la derecha) a 5 V')

    # ficha de 5 V y puente de alambre
    al = M['alimentacion']
    mas, menos, suelta = (al['patas_xy'][k] for k in ('centro', 'manga', 'costado'))
    j5 = [q for q in P['pads'] if q.ref == 'J5']
    por = {k: [q for q in j5 if q.ranura and cerca(q.f, p)] for k, p in (('+', mas), ('-', menos), ('x', suelta))}
    ver(len(j5) == 3 and all(len(q) == 1 for q in por.values()) and por['+'][0].red == '+5V' and por['+'][0].forma == 'rect' and por['-'][0].red == 'GND'
        and por['-'][0].forma != 'rect' and por['x'][0].tipo == 'np_thru_hole' and not por['x'][0].red,
        'ficha de 5 V en su lugar: centro (pad cuadrado) a +5V, manga a GND y la pata del costado sin cobre')
    largo = lambda q, i: q.ranura[i] >= (3.4 if q.tipo == 'thru_hole' else 3.0) and 1.1 <= q.ranura[1 - i] <= 1.3
    ver(len(j5) == 3 and largo(por['+'][0], 0) and largo(por['-'][0], 0) and largo(por['x'][0], 1),
        'ranuras de la ficha: dos a lo ancho de 3,6 x 1,2 mm y una a lo largo de 3,2 x 1,2')
    x0, y0, x1, y1 = P['cuerpo']['J5']
    (fx0, fy1), (fx1, fy0) = frente((x0, y0)), frente((x1, y1))
    ver(abs(fx0 - (al['centro_x'] - al['ancho'] / 2)) < TOL and abs(fx1 - (al['centro_x'] + al['ancho'] / 2)) < TOL and abs(fy0 - al['frente_y']) < TOL
        and abs(fy1 - al['fondo_y']) < TOL and all(math.dist(q.f, (min(max(q.f[0], fx0), fx1), min(max(q.f[1], fy0), fy1))) > 0.8 for q in P['pads'] if q.ref != 'J5'),
        'cuerpo de la ficha: sobresale %.1f mm de la placa y no tapa el agujero de otra pieza' % (min(p[1] for p in cont) - fy0))
    p1 = [q for q in P['pads'] if q.ref == 'P1']
    ver(len(p1) == 2 and {q.red for q in p1} == {'+5V'} and 15 < math.dist(p1[0].f, p1[1].f) < 30,
        'un puente de alambre de %.0f mm, de 5 V a 5 V' % math.dist(p1[0].f, p1[1].f))

    # pulsadores: comparten pata con los datos de las luces, cada uno a traves de su resistencia
    for nom, pin, res in (('A', 'D11', 'R8'), ('B', 'D12', 'R9')):
        x, y = M['pulsadores'][nom]
        q = [p for p in P['pads'] if p.ref.startswith('SW') and math.dist(p.f, (x, y)) < 5]
        cen = (sum(p.f[0] for p in q) / 4, sum(p.f[1] for p in q) / 4)
        lados = [{p.red for p in q if p.f[0] < x}, {p.red for p in q if p.f[0] > x}]
        otra = [s for s in lados if s != {'GND'}]
        ver(len(q) == 4 and cerca(cen, (x, y)) and len(otra) == 1 and len(otra[0]) == 1 and not otra[0] & {'', 'GND', '+5V', red(pin)}
            and P['valor'][res] == '1k' and {pads[(res, k)].red for k in '12'} == otra[0] | {red(pin)},
            'pulsador %s centrado, entre %s y GND, con 1k en el medio' % (nom, pin))

    # pantalla
    j2 = sorted((q for q in P['pads'] if q.ref == 'J2'), key=lambda q: q.f[0])
    ver(len(j2) == 4 and all(cerca(q.f, M['pantalla']['conector_xy'][k]) for q, k in zip(j2, ('GND', 'VCC', 'SCL', 'SDA'))), 'conector de la pantalla')
    puentes = [sorted((q for q in P['pads'] if q.ref == r), key=lambda q: -q.f[1]) for r in ('JP1', 'JP2')]
    ver(j2[2].red == red('A5') and j2[3].red == red('A4') and all([q.red for q in p] == ['+5V', o.red, 'GND'] and cerca(p[1].f, o.f)
        for p, o in zip(puentes, j2)), 'SCL a A5, SDA a A4, y los puentes de GND y VCC con 5 V arriba y GND abajo')

    # ULN2003A: pata 1 arriba a la izquierda, y las conexiones del acuerdo
    zx, zy = M['zonas_placa']['uln2003']['centro']
    uln = {}
    for k in range(8):
        for num, x in ((k + 1, zx - 3.81), (16 - k, zx + 3.81)):
            uln[num] = en(x, zy + (3.5 - k) * 2.54)
    if not ver(all(len(q) == 1 and q[0].num == str(k) and q[0].ref == 'U2' for k, q in uln.items()), 'numeracion del ULN2003A, con la muesca hacia arriba'):
        return
    uln = {k: q[0].red for k, q in uln.items()}
    ver([uln[k] for k in range(1, 6)] == [red(p) for p in ('A3', 'A2', 'A1', 'A0', 'D13')] and len({uln[k] for k in range(1, 6)}) == 5
        and uln[8] == 'GND' and uln[9] == '+5V', 'entradas 1 a 5 del ULN2003A a A3, A2, A1, A0 y D13; pata 8 a GND y 9 a 5 V')
    j1 = [q.red for q in sorted((q for q in P['pads'] if q.ref == 'J1'), key=lambda q: q.f[0])]
    ver(j1 == [uln[16], uln[15], uln[14], uln[13], '+5V'] and len(set(j1)) == 5, 'motor: azul, rosa, amarillo y naranja a las patas 16 a 13; rojo a 5 V')
    ver([pads[('J3', k)].red for k in '12'] == ['+5V', uln[12]], 'cables del brazo: 5 V y pata 12')
    cab = M['cables']
    ver(all(cerca(pads[('J3', k)].f, cab['brazo'][nombre]) for k, nombre in (('1', 'mas'), ('2', 'menos'))), 'cables del brazo donde los marca medidas.json')
    ver(all(cerca(pads[('J4', k)].f, M['placa_luces']['patitas'][nombre]) and pads[('J4', k)].red == r for k, nombre, r in
            (('1', '5V', '+5V'), ('2', 'GND', 'GND'), ('3', 'DIN', red('D11')), ('4', 'CLK', red('D12')), ('5', 'LOAD', red('D10')))),
        'las cinco patitas de las luces en su lugar: 5 V, GND, datos a D11, reloj a D12 y carga a D10')
    ver(all({pads[(c, k)].red for k in '12'} == {'+5V', 'GND'} for c in ('C1', 'C2')) and pads[('C2', '1')].red == '+5V' and pads[('C2', '1')].forma == 'rect'
        and P['valor']['C2'] == '220u', 'capacitores entre 5 V y GND, con el + del electrolitico (pad cuadrado) a 5 V')
    for zona, ref in (('uln2003', 'U2'), ('conector_motor', 'J1'), ('resistencias', 'RN1'), ('electrolitico', 'C2'),
                      ('resistencia_pulsador_A', 'R8'), ('resistencia_pulsador_B', 'R9')):
        (cx, cy), (w, hh) = M['zonas_placa'][zona]['centro'], M['zonas_placa'][zona]['tamano']
        x0, y0, x1, y1 = P['cuerpo'][ref]
        (fx0, fy1), (fx1, fy0) = frente((x0, y0)), frente((x1, y1))
        ver(fx0 >= cx - w / 2 - TOL and fx1 <= cx + w / 2 + TOL and fy0 >= cy - hh / 2 - TOL and fy1 <= cy + hh / 2 + TOL, '%s dentro de su zona' % ref)
    return frente


# ------------------------------------------------------------------ brazo
def brazo(M, P):
    print('\nPlaca del brazo contra medidas.json')
    B = M['brazo']
    v = esquinas(P['borde'])
    xs, ys = [p[0] for p in v], [p[1] for p in v]
    d0, d1 = B['placa']['d']
    ver(len(v) == 4 and abs(max(xs) - min(xs) - (d1 - d0)) < TOL and abs(max(ys) - min(ys) - B['placa']['ancho']) < TOL, 'contorno de 48 x 13 mm')
    medio = (max(ys) + min(ys)) / 2
    dt = lambda q: (q[0] - min(xs) + d0, q[1] - medio)        # se ve desde el disco: t crece hacia abajo
    for q in P['pads']:
        q.f = dt(q.xy)
    # del pivote a la punta, y su perpendicular, mirando de frente con el brazo en posicion de lectura
    c, piv = M['disco']['centro'], B['pivote']
    u = [(c[i] - piv[i]) / math.dist(c, piv) for i in (0, 1)]
    w = (-u[1], u[0])
    pos = pol = True
    for bit in range(8):
        k, a = (next(q for q in P['pads'] if q.ref == 'LED%d' % bit and q.num == s) for s in '12')
        d, t = (k.f[0] + a.f[0]) / 2, (k.f[1] + a.f[1]) / 2
        xy = (piv[0] + d * u[0] + t * w[0], piv[1] + d * u[1] + t * w[1])
        pos &= cerca((d, t), (B['led_distancia_al_pivote_por_bit'][str(bit)], 0)) and cerca(xy, M['lectura']['sensores_xy'][str(bit)]) \
            and abs(math.dist(k.f, a.f) - 2.54) < TOL
        pol &= a.forma == 'rect' and k.forma != 'rect' and a.f[0] > k.f[0]
    ver(pos, 'ocho LED en su lugar, y cada uno cae justo sobre su sensor')
    red = {(q.ref, q.num): q.red for q in P['pads']}
    for x, y in ((7, 6), (5, 4), (3, 2), (1, 0)):
        r = [q.ref for q in P['pads'] if q.ref[0] == 'R' and q.red == red[('LED%d' % x, '2')]]
        pol &= len(r) == 1 and P['valor'][r[0]] == '100' and {red[(r[0], '1')], red[(r[0], '2')]} == {'+5V', red[('LED%d' % x, '2')]} \
            and red[('LED%d' % x, '1')] == red[('LED%d' % y, '2')] and red[('LED%d' % y, '1')] == red[('J11', '2')]
    ver(pol and red[('J11', '1')] == '+5V', 'LED: 5 V, 100 ohm, anodo (pata larga, pad cuadrado) y catodo, de a dos, hasta el cable -')
    return dt


# ------------------------------------------------------------------ luces
def luces(M, L, P):
    """patas del MAX7219 segun su hoja de datos: a que segmento o digito corresponde cada una"""
    print('\nPlaca de las luces contra medidas.json')
    m, lu = M['placa_luces'], M['luces']
    SEG = {'A': '14', 'F': '15', 'B': '16', 'G': '17', 'C': '20', 'E': '21', 'DP': '22', 'D': '23'}
    cont = [tuple(p) for p in m['contorno']]
    v = esquinas(L['borde'])
    dx, dy = min(p[0] for p in v) - min(p[0] for p in cont), min(p[1] for p in v) + max(p[1] for p in cont)
    frente = lambda q: (q[0] - dx, dy - q[1])
    for q in L['pads']:
        q.f = frente(q.xy)
    pads = {(q.ref, q.num): q for q in L['pads']}
    vf = [frente(p) for p in v]
    ver(len(vf) == len(cont) and all(any(cerca(a, b) for b in vf) for a in cont), 'contorno: %d esquinas' % len(vf))
    h = [q for q in L['pads'] if q.tipo == 'np_thru_hole']
    ver(len(h) == 2 and all(any(cerca(q.f, c) for q in h) for c in m['agujeros_m3']) and all(abs(q.mecha - m['agujero_diametro']) < 1e-6 for q in h), 'dos agujeros M3 de 3,2 mm')

    # el chip: pata 1 arriba a la derecha, y contando como en su hoja de datos
    (cx, cy), u = m['chip']['centro'], {}
    for k in range(12):
        for num, (x, y) in ((k + 1, (cx + (5.5 - k) * 2.54, cy + 3.81)), (24 - k, (cx + (5.5 - k) * 2.54, cy - 3.81))):
            q = pads.get(('U3', str(num)))
            u[str(num)] = q.red if q and cerca(q.f, (x, y)) else None
    if not ver(None not in u.values() and L['valor']['U3'] == 'MAX7219', 'numeracion del MAX7219, con la muesca hacia la derecha'):
        return
    pata = lambda r, k: pads[(r, k)].red
    ver(u['19'] == '+5V' and u['4'] == u['9'] == 'GND' and L['valor']['R21'] == '33k' and {pata('R21', '1'), pata('R21', '2')} == {'+5V', u['18']}
        and L['valor']['C21'] == '100n' and {pata('C21', '1'), pata('C21', '2')} == {'+5V', 'GND'}, 'MAX7219: 5 V, los dos GND, 33k en ISET y 100n al lado')

    # cada luz: un blanco y un rojo en su ventana, con el anodo arriba
    pos = pol = True
    tabla = {}
    for bit in range(8):
        x, d = lu['x_por_bit'][str(bit)], m['led']['blanco_dx'][str(bit)]
        for ref, xx, dig in (('LB%d' % bit, x + d, '11'), ('LR%d' % bit, x - d, '2')):
            k, a = pads[(ref, '1')], pads[(ref, '2')]
            pos &= cerca(a.f, (xx, m['led']['anodo_y'])) and cerca(k.f, (xx, m['led']['catodo_y'])) and L['valor'][ref] == ('blanco' if ref[1] == 'B' else 'rojo')
            pol &= a.forma == 'rect' and k.forma != 'rect' and k.red == u[dig]
        seg = [s for s, n in SEG.items() if u[n] == pata('LB%d' % bit, '2')]
        pol &= len(seg) == 1 and pata('LR%d' % bit, '2') == pata('LB%d' % bit, '2')
        tabla[bit] = seg[0] if seg else '?'
    ver(pos and all(abs(d) + m['led']['diametro'] / 2 <= lu['ventana_diametro'] / 2 for d in m['led']['blanco_dx'].values()),
        'un LED blanco y uno rojo por luz, adentro de su ventana')
    ver(pol and u['2'] != u['11'] and len(set(tabla.values())) == 8, 'LED: anodo (pata larga, pad cuadrado) arriba; rojos al digito 0 y blancos al 1')
    t = open(os.path.join(AQUI, '..', 'programa', 'cuadro_gray', 'luces.ino'), encoding='utf-8').read()
    t = re.search(r'SEGMENTO\[8\][^{]*\{([^}]*)\}', t)
    t = [s.strip() for s in t.group(1).split(',')] if t else []
    bits = {s: 'SEG_' + s for s in SEG}
    ver([bits.get(tabla[b]) for b in range(8)] == t, 'el programa prende la luz que corresponde: bit 0 a 7 en los segmentos %s' % ' '.join(tabla[b] for b in range(8)))

    # las cinco patitas: las mismas que en la principal, y en el mismo lugar
    igual = {'DIN': '1', 'LOAD': '12', 'CLK': '13'}
    ver(all(cerca(pads[('J21', k)].f, m['patitas'][n]) and pads[('J21', k)].red == (u[igual[n]] if n in igual else {'5V': '+5V', 'GND': 'GND'}[n])
            for k, n in zip('12345', ('5V', 'GND', 'DIN', 'CLK', 'LOAD'))), 'las cinco patitas llegan a donde tienen que llegar en el MAX7219')
    if P:
        pr = {q.num: q for q in P['pads'] if q.ref == 'J4'}
        ver(len(pr) == 5 and all(cerca(q.f, pads[('J21', n)].f, 0.01) and q.mecha == 1.0 and pads[('J21', n)].mecha == 0.8 for n, q in pr.items()),
            'y calzan con los agujeros de la placa principal')
        # la placa de luces queda a 3 mm de la principal: ahi abajo no puede haber ninguna pieza
        xs, ys = [p[0] for p in m['contorno']], [p[1] for p in m['contorno']]
        abajo = [q for q in P['pads'] if min(xs) < q.f[0] < max(xs) and min(ys) < q.f[1] < max(ys) and q.ref not in ('J4', 'H2') and adentro(q.f, m['contorno'])]
        lejos = min(math.dist(q.f, l.f) for q in abajo for l in L['pads'] if l.ref != 'J21') if abajo else 99
        ver({q.ref for q in abajo} <= {'R8'} and lejos > 4, 'entre las dos placas solo queda la punta de R8, a %.1f mm de la soldadura mas cercana' % lejos)
    pu = {r: math.dist(pads[(r, '1')].f, pads[(r, '2')].f) for r in ('P21', 'P22', 'P23', 'P24')}
    ver(all({pata(r, '1'), pata(r, '2')} == {u['2']} for r in pu), 'cuatro puentes de alambre, de rojo a rojo: %s mm' % ', '.join('%.1f' % l for l in pu.values()))
    for zona, ref in (('chip', 'U3'), ('resistencia', 'R21'), ('capacitor', 'C21')):
        (cx, cy), (w, hh) = m[zona]['centro'], m[zona]['tamano']
        x0, y0, x1, y1 = L['cuerpo'][ref]
        (fx0, fy1), (fx1, fy0) = frente((x0, y0)), frente((x1, y1))
        ver(fx0 >= cx - w / 2 - TOL and fx1 <= cx + w / 2 + TOL and fy0 >= cy - hh / 2 - TOL and fy1 <= cy + hh / 2 + TOL, '%s dentro de su zona' % ref)


# ------------------------------------------------------------------ reglas para la fresadora
def reglas(nombre, P):
    pot = [a for r, a, _ in P['pistas'] if r in ('+5V', 'GND', 'OUT1', 'OUT2', 'OUT3', 'OUT4')]
    otras = [a for r, a, _ in P['pistas'] if r not in ('+5V', 'GND', 'OUT1', 'OUT2', 'OUT3', 'OUT4')]
    tht = [q for q in P['pads'] if q.tipo == 'thru_hole']
    aro = min((min(q.w, q.h) - q.mecha) / 2 if q.mecha else min(q.w - q.ranura[0], q.h - q.ranura[1]) / 2 for q in tht)
    ver(min(pot) >= 1.2 and min(otras) >= 0.8, '%s: pistas de %.1f mm o mas en 5 V, GND y motor, y de %.1f en el resto' % (nombre, min(pot), min(otras)))
    ver(min(min(q.w, q.h) for q in tht) >= 1.9 and aro > 0.449, '%s: pads con agujero de %.1f mm o mas (aro de %.2f mm)' % (nombre, min(min(q.w, q.h) for q in tht), aro))
    m = sorted({q.mecha for q in P['pads'] if q.mecha})
    ver(set(m) <= {0.8, 1.0, 3.2}, '%s: mechas %s mm' % (nombre, ', '.join('%.1f' % x for x in m)))
    ver(all(c == 'B.Cu' for _, _, c in P['pistas']) and not P['vias'] and all('F.Cu' not in q.capas for q in P['pads'] if q.tipo == 'smd'),
        '%s: todo el cobre de una sola cara' % nombre)
    chatas = {q.ref for q in P['pads'] if q.tipo == 'smd'}
    ver(chatas == ({'JP1', 'JP2'} if nombre == 'principal' else set()), '%s: ninguna pieza de montaje superficial%s' % (nombre, ', solo los puentes de estano de la pantalla' if chatas else ''))
    t = [x for x in P['textos'] if x[1] == 'B.Cu']
    ver(len(t) > 0 and all(x[2] for x in t), '%s: textos de cobre derechos vistos desde el cobre (%s)' % (nombre, ' '.join(x[0] for x in t)))


# ------------------------------------------------------------------ archivos para fresar
def gerber(ruta):
    """lista de dibujos: ('trazo', diametro, a, b), ('sello', tipo, medidas, centro) y ('zona', puntos)"""
    t = open(ruta, encoding='ascii').read()
    if '%FSLAX46Y46*%' not in t or '%MOMM*%' not in t or '%LPC' in t or '%AM' in t:
        raise SystemExit('Gerber con un formato que no espero: ' + ruta)
    ap, r, zona, sel, x, y = {}, [], None, None, 0.0, 0.0
    for m in re.finditer(r'%ADD(\d+)([CRO]),([\d.X]+)\*%', t):
        ap[int(m.group(1))] = (m.group(2), [float(v) for v in m.group(3).split('X')])
    if len(ap) != t.count('%ADD'):
        raise SystemExit('Hay una apertura que no se leer en ' + ruta)
    for c in re.sub(r'%[^%]*%', '', t).replace('\n', '').split('*'):
        if not c or c.startswith('G04') or c in ('G01', 'G75', 'G90', 'M02'):
            continue
        if c == 'G36':
            zona = []
        elif c == 'G37':
            r += [('zona', z) for z in zona]
            zona = None
        elif re.fullmatch(r'D\d\d+', c):
            sel = int(c[1:])
        else:
            m = re.fullmatch(r'(?:G01)?(?:X(-?\d+))?(?:Y(-?\d+))?D0([123])', c)
            if not m:
                raise SystemExit('Orden de Gerber que no se leer: ' + c)
            p = (int(m.group(1)) / 1e6 if m.group(1) else x, int(m.group(2)) / 1e6 if m.group(2) else y)
            if zona is not None:
                if m.group(3) == '2':
                    zona.append([p])
                else:
                    zona[-1].append(p)
            elif m.group(3) == '1':
                if ap[sel][0] != 'C':
                    raise SystemExit('Trazo con apertura no redonda')
                r.append(('trazo', ap[sel][1][0], (x, y), p))
            elif m.group(3) == '3':
                r.append(('sello', ap[sel][0], ap[sel][1], p))
            x, y = p
    return r


class Lienzo:
    """el cobre como una imagen de PIX puntos por milimetro"""

    def __init__(self, dibujos, w, h, marco=2.0):
        self.m, self.h = marco, h
        im = Image.new('L', (int((w + 2 * marco) * PIX), int((h + 2 * marco) * PIX)), 0)
        d = ImageDraw.Draw(im)
        for g in dibujos:
            if g[0] == 'zona':
                d.polygon([self.p(q) for q in g[1]], fill=1)
            elif g[0] == 'trazo':
                self._gota(d, g[2], g[3], g[1])
            else:
                _, tipo, med, (x, y) = g
                a, b = med[0], med[-1] if tipo != 'C' else med[0]
                if tipo == 'R':
                    d.polygon([self.p((x + i * a / 2, y + j * b / 2)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], fill=1)
                else:
                    k = abs(a - b) / 2
                    q = (k, 0) if a > b else (0, k)
                    self._gota(d, (x - q[0], y - q[1]), (x + q[0], y + q[1]), min(a, b))
        self.a = np.array(im, dtype=bool)

    def p(self, q):
        return ((q[0] + self.m) * PIX - 0.5, (self.h + self.m - q[1]) * PIX - 0.5)

    def _gota(self, d, a, b, w):
        (x0, y0), (x1, y1), r = self.p(a), self.p(b), w / 2 * PIX
        for x, y in ((x0, y0), (x1, y1)):
            d.ellipse((x - r, y - r, x + r, y + r), fill=1)
        l = math.hypot(x1 - x0, y1 - y0)
        if l > 0:
            nx, ny = -(y1 - y0) / l * r, (x1 - x0) / l * r
            d.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], fill=1)

    def en(self, q, img):
        x, y = self.p(q)
        return img[int(round(y)), int(round(x))]


def engordar(a, r):
    """agranda la figura r puntos en todas las direcciones (disco)"""
    n = int(math.floor(r))
    s = np.zeros_like(a)
    H, W = a.shape
    acum = np.zeros((H, W + 2 * n + 2), dtype=np.int32)
    acum[:, n + 1:n + 1 + W] = np.cumsum(a, axis=1)
    acum[:, n + 1 + W:] = acum[:, n + W:n + W + 1]
    for j in range(-n, n + 1):
        k = int(math.floor(math.sqrt(r * r - j * j)))
        f = (acum[:, n + 1 + k:n + 1 + k + W] - acum[:, n - k:n - k + W]) > 0
        if j >= 0:
            s[j:, :] |= f[:H - j, :]
        else:
            s[:j, :] |= f[-j:, :]
    return s


def islas(a):
    """numera las islas de una imagen (vecinos de lado y de esquina)"""
    H, W = a.shape
    b = np.zeros((H, W + 2), dtype=np.int8)
    b[:, 1:-1] = a
    d = np.diff(b, axis=1)
    fi, ci = np.nonzero(d == 1)
    _, cf = np.nonzero(d == -1)                                # fin de cada tramo (sin incluir)
    padre = list(range(len(fi)))

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i
    ini = np.searchsorted(fi, np.arange(H + 1)).tolist()
    ci_, cf_ = ci.tolist(), cf.tolist()
    for f in range(1, H):
        i, j = ini[f - 1], ini[f]
        while i < ini[f] and j < ini[f + 1]:
            if ci_[i] <= cf_[j] and ci_[j] <= cf_[i]:
                x, y = raiz(i), raiz(j)
                if x != y:
                    padre[y] = x
            if cf_[i] < cf_[j]:
                i += 1
            else:
                j += 1
    et = np.array([raiz(i) + 1 for i in range(len(fi))], dtype=np.int32)
    r = np.zeros((H, W + 1), dtype=np.int32)
    np.add.at(r, (fi, ci), et)
    np.add.at(r, (fi, cf), -et)
    return np.cumsum(r, axis=1)[:, :W]


def taladros(carpeta):
    """{diametro: [centro]} de los agujeros redondos y {ancho: [(punta, punta)]} de las ranuras"""
    r, ran = {}, {}
    for f in sorted(os.listdir(carpeta)):
        if f.endswith('.drl'):
            t = open(os.path.join(carpeta, f), encoding='ascii').read()
            d = float(re.search(r'^T1C([\d.]+)$', t, re.M).group(1))
            if 'METRIC' not in t or f not in ('agujeros-%.1f.drl' % d, 'ranuras-%.1f.drl' % d):
                raise SystemExit('Archivo de agujeros raro: ' + f)
            if f[0] == 'a':
                r[d] = [(float(a), float(b)) for a, b in re.findall(r'^X([-\d.]+)Y([-\d.]+)$', t, re.M)]
            else:
                q = [tuple(map(float, x)) for x in re.findall(r'^X([-\d.]+)Y([-\d.]+)G85X([-\d.]+)Y([-\d.]+)$', t, re.M)]
                ran[d] = [(x[:2], x[2:]) for x in q]
    return r, ran


def movimiento(desde, hasta):
    """giro y traslado que lleva unos puntos a otros, y si ademas espeja. Devuelve (funcion, espeja, error)"""
    a, b = np.array(desde, float), np.array(hasta, float)
    A = np.c_[a, np.ones(len(a))]
    T, *_ = np.linalg.lstsq(A, b, rcond=None)
    err = float(np.abs(A @ T - b).max())
    L = T[:2].T
    return (lambda q: tuple(np.array([q[0], q[1], 1.0]) @ T)), np.linalg.det(L) < 0, max(err, float(np.abs(L @ L.T - np.eye(2)).max()))


def fresar(placas, nombre_carpeta):
    carpeta = os.path.join(AQUI, 'gerber', nombre_carpeta)
    print('\nLo que va en la virgen %s (gerber/%s)' % (nombre_carpeta.split('-')[1], nombre_carpeta))
    dr, ranuras = taladros(carpeta)
    todos = [(d, p) for d, l in dr.items() for p in l]
    cont = {n: esquinas([(g[2], g[3]) for g in gerber(os.path.join(carpeta, 'contorno-%s.gbr' % n))]) for n in placas}
    pts = [p for v in cont.values() for p in v]
    W, H = max(p[0] for p in pts), max(p[1] for p in pts)
    ver(abs(min(p[0] for p in pts)) < TOL and abs(min(p[1] for p in pts)) < TOL, 'el cero esta en la esquina de abajo a la izquierda')
    mx, my = (VIRGEN[0] - W) / 2, (VIRGEN[1] - H) / 2
    ver(mx - FRESA >= 2.5 and my - FRESA >= 2.5, 'ocupa %.1f x %.1f mm: en la virgen de 100 x 150 quedan %.1f y %.1f mm por lado (%.1f y %.1f con el corte)'
        % (W, H, mx, my, mx - FRESA, my - FRESA))
    if len(cont) == 2:
        a, b = cont.values()
        sep = min(dist_segmentos(a[i], a[i - 1], b[j], b[j - 1]) for i in range(len(a)) for j in range(len(b)))
        ver(sep >= 2 * FRESA - 1e-6, 'separacion entre las dos placas: %.1f mm, el ancho de dos cortes' % sep)

    cu = Lienzo(gerber(os.path.join(carpeta, 'cobre.gbr')), W, H)
    r = PUNTA / 2 * PIX
    resto = ~engordar(~engordar(cu.a, r), r - 1)               # lo que la punta no puede sacar
    isla = islas(resto)
    n_ag = n_ran = 0
    for nombre, P in placas.items():
        # donde quedo cada placa: por las esquinas del contorno
        v = [q for q in esquinas(P['borde'])]
        mejor = None
        for k in range(len(v)):
            for s in (1, -1):
                w = [cont[nombre][(k + s * i) % len(v)] for i in range(len(v))]
                f, esp, err = movimiento(v, w)
                # KiCad muestra el lado de las piezas con la y hacia abajo; visto desde el cobre y con la y hacia arriba,
                # eso es un giro sin espejar
                if err < 0.01 and not esp:
                    bien = all(any(cerca(f(q.xy), p, 0.02) and abs(d - q.mecha) < 1e-6 for d, p in todos) for q in P['pads'] if q.mecha)
                    if bien:
                        mejor = f
        if not ver(mejor is not None, '%s: vista desde el cobre, con cada agujero en su pad' % nombre):
            continue
        con = [q for q in P['pads'] if q.ranura]
        n_ran += len(con)
        ver(not con or all(any(abs(d - min(q.ranura)) < 1e-6 and (cerca(a, u, 0.02) and cerca(b, w, 0.02) or cerca(a, w, 0.02) and cerca(b, u, 0.02))
                    for d, l in ranuras.items() for a, b in l) for q in con for u, w in [[mejor(p) for p in q.puntas]]),
            '%s: %d ranuras, cada una en su lugar' % (nombre, len(con)))
        # contra la vista de frente: con el cobre atras tiene que estar espejada, y con el cobre adelante, no
        muestra = [q for q in P['pads'] if q.mecha]
        _, esp, err = movimiento([q.f for q in muestra], [mejor(q.xy) for q in muestra])
        ver(err < 0.02 and esp == (nombre in ATRAS), '%s: %s' % (nombre, 'espejada respecto del frente, porque su cobre queda atras' if nombre in ATRAS
                                                                else 'igual que de frente, porque su cobre queda hacia quien mira'))
        n_ag += len(muestra)
        por_red, duenio, mezcla, sin = {}, {}, set(), 0
        for q in P['pads']:
            if q.tipo == 'np_thru_hole':
                continue
            k = int(cu.en(mejor(q.xy), isla))
            sin += k == 0 or not cu.en(mejor(q.xy), cu.a)
            red = q.red
            por_red.setdefault(red, {}).setdefault(k, []).append(q)
            if duenio.setdefault(k, red) != red:
                mezcla.add((duenio[k], red))
        ver(sin == 0 and not mezcla, '%s: con una punta de %.1f mm quedan separadas las %d redes%s' % (nombre, PUNTA, len(por_red), ' ' + str(mezcla) if mezcla else ''))
        cortadas, alambres = [], set()
        for red, ks in por_red.items():
            grupo = {k: k for k in ks}                             # islas de cobre de la red; se juntan con lo que une dos patas por arriba
            donde = {}
            for k, l in ks.items():
                for q in l:
                    if re.fullmatch(r'P\d+', q.ref):               # un puente de alambre
                        donde.setdefault(q.ref, []).append(k)
                    elif q.ref.startswith('SW'):                   # las dos patas con el mismo numero son el mismo contacto
                        donde.setdefault((q.ref, q.num), []).append(k)
            for quien, l in donde.items():
                a, b = grupo[l[0]], grupo[l[-1]]
                if a != b:
                    grupo = {k: a if g == b else g for k, g in grupo.items()}
                    if isinstance(quien, str):
                        alambres.add(quien)
            if len(set(grupo.values())) > 1:
                cortadas.append(red)
        todos_ = {q.ref for q in P['pads'] if re.fullmatch(r'P\d+', q.ref)}
        ver(not cortadas and alambres == todos_, '%s: cada red es una sola pieza de cobre%s%s' % (
            nombre, ', contando %s' % ('el puente ' + alambres.copy().pop() if len(alambres) == 1 else 'los puentes ' + ' '.join(sorted(alambres))) if alambres else '',
            ' ' + str(cortadas or sorted(todos_ - alambres)) if cortadas or alambres != todos_ else ''))
    ver(n_ag == len(todos) and n_ran == sum(map(len, ranuras.values())), '%d agujeros: %s; y %d ranuras'
        % (len(todos), ', '.join('%d de %.1f' % (len(l), d) for d, l in dr.items()), n_ran))
    return cu


def dist_segmentos(a, b, c, d):
    def pt(p, q, r):
        l = (r[0] - q[0]) ** 2 + (r[1] - q[1]) ** 2
        t = max(0, min(1, ((p[0] - q[0]) * (r[0] - q[0]) + (p[1] - q[1]) * (r[1] - q[1])) / l)) if l else 0
        return math.dist(p, (q[0] + t * (r[0] - q[0]), q[1] + t * (r[1] - q[1])))
    return min(pt(a, c, d), pt(b, c, d), pt(c, a, b), pt(d, a, b))


# ------------------------------------------------------------------ controles de KiCad
def control_kicad():
    """es lo mas lento: el primer next() lo pone en marcha y el segundo espera y muestra los resultados"""
    tmp = tempfile.mkdtemp()
    prefs = [os.path.join(AQUI, n, n + '.kicad_prl') for n in PLACAS]
    prefs = [f for f in prefs if not os.path.exists(f)]                    # KiCad los crea al revisar: despues se borran

    def uno(x):
        n, tipo = x
        sal = os.path.join(tmp, '%s-%s.json' % (n, tipo))
        base = os.path.join(AQUI, n, n)
        if tipo == 'placa':
            cli('pcb', 'drc', '--format', 'json', '--schematic-parity', '--severity-all', '-o', sal, base + '.kicad_pcb')
        else:
            cli('sch', 'erc', '--format', 'json', '--severity-all', '-o', sal, base + '.kicad_sch')
        d = json.load(open(sal, encoding='utf-8'))
        os.remove(sal)
        return n, tipo, d
    with ThreadPoolExecutor(4) as ex:
        listos = ex.map(uno, [(n, t) for n in PLACAS for t in ('placa', 'esquema')])
        yield
        print('\nControl de KiCad')
        for n, tipo, d in listos:
            if tipo == 'placa':
                e, s, p = len(d['violations']), len(d['unconnected_items']), len(d['schematic_parity'])
                ver(e + s + p == 0, '%s: placa con %d errores, %d conexiones pendientes y %d diferencias con el esquema' % (n, e, s, p))
            else:
                e = sum(len(h['violations']) for h in d['sheets'])
                ver(e == 0, '%s: esquema con %d errores' % (n, e))
    os.rmdir(tmp)
    for f in prefs:
        if os.path.exists(f):
            os.remove(f)
    dru = [open(os.path.join(AQUI, n, n + '.kicad_dru'), encoding='utf-8').read() for n in PLACAS]
    ver(all(x in t for t in dru for x in ('track_width (min 0.8mm)', 'track_width (min 1.2mm)', 'clearance (min 0.5mm)', 'hole_size (min 0.8mm) (max 3.2mm)')),
        'las reglas del acuerdo estan cargadas en los tres proyectos')


def main():
    M = json.load(open(os.path.join(AQUI, '..', 'comun', 'medidas.json'), encoding='utf-8'))
    P, B, L = (leer_placa(n) for n in PLACAS)
    kicad = control_kicad()
    next(kicad)
    bien = principal(M, P)
    brazo(M, B)
    luces(M, L, P if bien else None)
    print('\nReglas para la fresadora')
    todas = dict(zip(PLACAS, (P, B, L)))
    for n in PLACAS:
        reglas(n, todas[n])
    vistas = set()
    for c in sorted(os.listdir(os.path.join(AQUI, 'gerber'))):
        en = [n for n in PLACAS if os.path.exists(os.path.join(AQUI, 'gerber', c, 'contorno-%s.gbr' % n))]
        if en:
            fresar({n: todas[n] for n in en}, c)
            vistas |= set(en)
    ver(vistas == set(PLACAS), 'las tres placas tienen su lugar en una virgen')
    print('\nArchivos para Candle')
    import revisar_nc
    r = revisar_nc.controlar(os.path.join(AQUI, 'fresar'))
    for bien, texto in r:
        if not bien:
            ver(bien, texto)
    ver(r and all(b for b, _ in r), 'los .nc coinciden con las placas: %d controles' % len(r))
    next(kicad, None)
    print('\n' + ('Todo bien.' if not fallas else 'HAY %d COSAS MAL.' % fallas))
    sys.exit(1 if fallas else 0)


if __name__ == '__main__':
    main()
