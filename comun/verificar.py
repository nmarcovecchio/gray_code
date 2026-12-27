# -*- coding: utf-8 -*-
"""Controla que las medidas comunes cierren y dibuja el cuadro a escala.

Uso:  python comun/verificar.py            (controla e imprime el resultado)
      python comun/verificar.py --dibujar  (ademas escribe comun/vista.svg y comun/armado.svg)

Lee comun/medidas.json. Solo necesita numpy.
"""
import json
import math
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
M = json.load(open(os.path.join(AQUI, 'medidas.json'), encoding='utf-8'))
PASO = 0.25
fallas = []


# ------------------------------------------------------------------ geometria
class Forma:
    def __init__(self, z, polis=(), circulos=()):
        self.z0, self.z1 = min(z), max(z)
        self.polis = [np.array(p, float) for p in polis]
        self.circulos = [tuple(map(float, c)) for c in circulos]

    def borde(self):
        pts = []
        for p in self.polis:
            for a, b in zip(p, np.roll(p, -1, axis=0)):
                n = max(2, int(np.linalg.norm(b - a) / PASO))
                pts.append(a + (b - a) * np.linspace(0, 1, n, endpoint=False)[:, None])
        for cx, cy, r in self.circulos:
            t = np.linspace(0, 2 * math.pi, max(16, int(2 * math.pi * r / PASO)), endpoint=False)
            pts.append(np.c_[cx + r * np.cos(t), cy + r * np.sin(t)])
        return np.vstack(pts)

    def dist(self, q):
        """distancia con signo: negativa adentro"""
        d = np.full(len(q), np.inf)
        for cx, cy, r in self.circulos:
            d = np.minimum(d, np.hypot(q[:, 0] - cx, q[:, 1] - cy) - r)
        for p in self.polis:
            lejos, dentro = np.full(len(q), np.inf), np.zeros(len(q), bool)
            for a, b in zip(p, np.roll(p, -1, axis=0)):
                e, w = b - a, q - a
                t = np.clip((w @ e) / (e @ e), 0, 1)
                lejos = np.minimum(lejos, np.linalg.norm(w - t[:, None] * e, axis=1))
                if a[1] != b[1]:
                    cruza = (a[1] > q[:, 1]) != (b[1] > q[:, 1])
                    dentro ^= cruza & (q[:, 0] < (b[0] - a[0]) * (q[:, 1] - a[1]) / (b[1] - a[1]) + a[0])
            d = np.minimum(d, np.where(dentro, -lejos, lejos))
        return d


def planta(a, b):
    return float(min(b.dist(a.borde()).min(), a.dist(b.borde()).min()))


def altura(a, b):
    return max(a.z0 - b.z1, b.z0 - a.z1)


def rect(c, tam, ang=0.0):
    w, h = tam[0] / 2, tam[1] / 2
    a = math.radians(ang)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return np.array([[-w, -h], [w, -h], [w, h], [-w, h]]) @ R.T + np.array(c, float)


def capsula(p, q, ancho):
    p, q = np.array(p, float), np.array(q, float)
    d = (q - p) / np.linalg.norm(q - p)
    n = np.array([-d[1], d[0]]) * ancho / 2
    return dict(polis=[[p + n, q + n, q - n, p - n]], circulos=[(*p, ancho / 2), (*q, ancho / 2)])


def disco(c, r, n=180):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.c_[c[0] + r * np.cos(t), c[1] + r * np.sin(t)]


def gota(p, r0, q, r1):
    """El contorno de dos circulos unidos por sus tangentes."""
    p, q = np.array(p, float), np.array(q, float)
    d = np.linalg.norm(q - p)
    a, b = math.atan2(*(q - p)[::-1]), math.acos((r0 - r1) / d)
    punto = lambda c, r, t: c + r * np.array([math.cos(t), math.sin(t)])
    return dict(polis=[[punto(p, r0, a + b), punto(p, r0, a - b), punto(q, r1, a - b), punto(q, r1, a + b)]], circulos=[(*p, r0), (*q, r1)])


def control(texto, valor, minimo, unidad='mm'):
    bien = valor >= minimo - 1e-6
    if not bien:
        fallas.append(texto)
    print(f"  {'ok ' if bien else 'MAL'} {texto:58s} {valor:8.2f} {unidad}  (minimo {minimo:g})")


# ------------------------------------------------------------------ piezas
C = np.array(M['disco']['centro'])
phi = math.radians(M['lectura']['angulo'])
u = np.array([math.cos(phi), math.sin(phi)])
P = C + M['brazo']['distancia_pivote_centro'] * u
br, mo, na, pa, lu, pu, pl, al = (M[k] for k in ('brazo', 'motor', 'nano', 'pantalla', 'luces', 'placa_luces', 'placa_principal', 'alimentacion'))
led_xy = [(x + s * pu['led']['blanco_dx'][bit], lu['y']) for bit, x in lu['x_por_bit'].items() for s in (1, -1)]      # el blanco y el rojo de cada luz
th = math.radians(M['lectura']['angulo'] + 180 - br['giro_para_guardar'])
v_leer, v_guardar = -u, np.array([math.cos(th), math.sin(th)])
largo = br['largo_desde_pivote'] - br['ancho'] / 2


def base_del_brazo():
    k = [gota(P, br['base_diametro'] / 2, q, br['base_orejas']['diametro'] / 2) for q in br['base_tornillos']]
    return Forma(br['base_z'], polis=k[0]['polis'] + k[1]['polis'], circulos=k[0]['circulos'] + k[1]['circulos'])


def frente():
    f = {'disco': Forma(M['disco']['z'], circulos=[(*C, M['disco']['diametro'] / 2)])}
    for nombre, v in (('leyendo', v_leer), ('guardado', v_guardar)):
        f['brazo ' + nombre] = Forma(br['z'], **capsula(P, P + largo * v, br['ancho']))
        f['contrapeso ' + nombre] = Forma(br['z'], circulos=[(*(P - br['contrapeso']['distancia'] * v), br['contrapeso']['diametro'] / 2)])
    f['base del brazo'] = base_del_brazo()
    v = {'ventana de la pantalla': Forma([-3, 0], polis=[rect(pa['ventana_centro'], pa['ventana'])]),
         'luces': Forma([-3, 0], circulos=[(x, lu['y'], lu['ventana_diametro'] / 2) for x in lu['x_por_bit'].values()])}
    for k in 'AB':
        v['pulsador ' + k] = Forma([-3, 2], circulos=[(*M['pulsadores'][k], M['pulsadores']['tapa_diametro'] / 2)])
    return f, v


def poste(h, z_apoyo, diametro):
    """Un poste del marco, desde el frente hasta la placa que se atornilla en el. Los de la principal son mas gruesos donde va la tuerca."""
    if h not in pl['agujeros_m3']:
        return [Forma([z_apoyo, -3], polis=[disco(h, diametro / 2)])]
    g, a = pl['poste_grueso'], pl['poste_aplanado']
    fino, grueso = disco(h, diametro / 2), disco(h, g['diametro'] / 2)
    if h == a['poste']:                                          # aplanado arriba, y con lugar para el boton A
        medio = grueso.copy()
        fino[:, 1], medio[:, 1], grueso[:, 1] = (np.minimum(k[:, 1], y) for k, y in ((fino, a['y_max']), (medio, a['y_max']), (grueso, a['y_max_adelante'])))
        boton, r = np.array(M['pulsadores']['A']), g['luz_al_boton'] + M['pulsadores']['pestana_diametro'] / 2
        for k in (medio, grueso):
            k[:, 0] = np.minimum(k[:, 0], a['x_max_adelante'])
            d = k - boton
            cerca = np.linalg.norm(d, axis=1) < r
            k[cerca] = boton + d[cerca] / np.linalg.norm(d[cerca], axis=1)[:, None] * r
        return [Forma([z_apoyo, g['z'][0]], polis=[fino]), Forma([g['z'][0], a['cambia_en_z']], polis=[medio]), Forma([a['cambia_en_z'], g['z'][1]], polis=[grueso])]
    b = M['bloque_sensores']
    lejos = (grueso - C) @ u - (b['r'][0] - g['luz_al_bloque'])          # el de al lado del bloque de sensores va recortado
    if np.abs((np.array(h) - C) @ np.array([-u[1], u[0]])) < b['ancho'] / 2 + g['diametro'] / 2:
        grueso = grueso - np.maximum(lejos, 0)[:, None] * u
    return [Forma([z_apoyo, g['z'][0]], polis=[fino]), Forma(g['z'], polis=[grueso])]


def acostada(d, z):
    """Una resistencia acostada: el cuerpo, y las patas que salen de su eje y se doblan hacia los agujeros."""
    patas = [8.2 if t > c else 0.8 for t, c in zip(d['tamano'], d['cuerpo'])]
    return Forma([z, z + d['alto_max']], polis=[rect(d['centro'], d['cuerpo'])]), Forma([z, z + d['alto_max'] / 2 + 0.4], polis=[rect(d['centro'], patas)])


def fondo():
    zc, zl = pl['z_componentes'], pu['z_componentes']
    cx, cy = mo['cuerpo_centro']
    ny = na['borde_usb_y']
    z_uln, z_mot = M['zonas_placa']['uln2003'], M['zonas_placa']['conector_motor']
    r0, r1 = M['bloque_sensores']['r']
    apoyo = br['base_orejas']['apoyo_atras']
    zona = lambda n: Forma([zc, zc + M['zonas_placa'][n]['alto_max']], polis=[rect(M['zonas_placa'][n]['centro'], M['zonas_placa'][n]['tamano'])])
    zona_luces = lambda n: Forma([zl, zl + pu[n]['alto_max']], polis=[rect(pu[n]['centro'], pu[n]['tamano'])])
    b = {
        'motor': Forma([mo['cara_z'], mo['cara_z'] - mo['cuerpo_largo']],
                       circulos=[(cx, cy, mo['cuerpo_diametro'] / 2)] + [(*o, mo['oreja_radio']) for o in mo['orejas']],
                       polis=[rect((cx - 8.5, cy), (17, mo['salida_cable']['ancho']))]),
        'Nano': Forma([zc, -7.4], polis=[rect((na['centro_x'], ny + na['largo'] / 2), (na['ancho'], na['largo']))]),
        'modulo de la pantalla': Forma([pa['z'][0] - pa['alto_piezas_atras'], pa['z'][1]], polis=[rect(pa['centro'], pa['modulo'])]),
        'conector de la pantalla': Forma([zc, pa['z'][0]], polis=[rect((pa['centro'][0], pa['conector_xy']['GND'][1]), (10.6, 2.6))]),
        'ULN2003': Forma([zc, zc + z_uln['alto_max']], polis=[rect(z_uln['centro'], z_uln['tamano'])]),
        'conector del motor': Forma([zc, zc + 11.4], polis=[rect(z_mot['centro'], z_mot['tamano'])]),
        'bloque de sensores': Forma(M['bloque_sensores']['z'], polis=[rect(C + (r0 + r1) / 2 * u, (r1 - r0, M['bloque_sensores']['ancho']), M['lectura']['angulo'])]),
        'poste del pivote': Forma(br['poste_atras_z'], circulos=[(*P, br['poste_atras_diametro'] / 2)]),
        'abrazadera del motor': Forma(mo['abrazadera']['z'], circulos=[(cx, cy, mo['abrazadera']['radio'])] + [(*o, mo['abrazadera']['orejas_diametro'] / 2) for o in mo['orejas']]),
        'apoyos de la base': Forma(apoyo['z'], polis=[np.c_[k[:, 0], np.maximum(k[:, 1], apoyo['y_min'])] for k in (disco(q, apoyo['diametro'] / 2) for q in br['base_tornillos'])]),
        'placa de luces': Forma([zl, pu['z_cobre']], polis=[pu['contorno']]),
        'LED de las luces': Forma([zl, zl + pu['led']['alto']], circulos=[(*q, pu['led']['diametro'] / 2) for q in led_xy]),
        'chip de las luces': zona_luces('chip'),
        'capacitor de las luces': zona_luces('capacitor'),
        'pulsador A': Forma([zc, zc + 5], polis=[rect(M['pulsadores']['A'], (6.2, 6.2))]),
        'pulsador B': Forma([zc, zc + 5], polis=[rect(M['pulsadores']['B'], (6.2, 6.2))]),
        'ficha de 5 V': Forma(al['z'], polis=[rect((al['centro_x'], (al['frente_y'] + al['fondo_y']) / 2), (al['ancho'], al['fondo_y'] - al['frente_y']))]),
        'resistencias': zona('resistencias'),
        'electrolitico': zona('electrolitico'),
    }
    for n, d, z in (('de las luces', pu['resistencia'], zl), ('del pulsador A', M['zonas_placa']['resistencia_pulsador_A'], zc), ('del pulsador B', M['zonas_placa']['resistencia_pulsador_B'], zc)):
        b['resistencia ' + n], b['patas de la resistencia ' + n] = acostada(d, z)
    return b, Forma([zc, pl['z_cobre']], polis=[pl['contorno']])


def controlar_geometria():
    f, v = frente()
    b, placa = fondo()
    print('Datos repetidos en el archivo:')
    for bit, r in M['lectura']['radios_por_bit'].items():
        d = np.abs(C + r * u - np.array(M['lectura']['sensores_xy'][bit])).max()
        if d > 0.01 or br['distancia_pivote_centro'] - r != br['led_distancia_al_pivote_por_bit'][bit]:
            fallas.append('posicion del bit ' + bit)
    if np.abs(P - np.array(br['pivote'])).max() > 0.01:
        fallas.append('posicion del pivote')
    print('  ok  sensores, LED y pivote coinciden con el angulo de lectura' if not fallas else f'  MAL {fallas}')

    print('Frente:')
    control('margen del disco al borde del panel', M['panel']['lado'] / 2 - abs(C).max() - M['disco']['diametro'] / 2, 8)
    for n in ('brazo guardado', 'contrapeso guardado', 'base del brazo'):
        control(f'{n} - disco', planta(f[n], f['disco']), 2.5)
    for n in ('brazo leyendo', 'brazo guardado', 'contrapeso leyendo', 'contrapeso guardado'):
        control(f'{n} dentro del panel', M['panel']['lado'] / 2 - np.abs(f[n].borde()).max(), 2)
    for n, w in v.items():
        control(f'{n} - disco', planta(w, f['disco']), 3)
        control(f'{n} - brazo y contrapeso', min(planta(w, f[k]) for k in f if k != 'disco'), 3)
    control('disco sobre el panel', f['disco'].z0, 2.5)
    control('brazo sobre el disco', f['brazo leyendo'].z0 - f['disco'].z1, 1.5)

    print('Adentro de la caja:')
    peor, cual = 99.0, ''
    nombres = list(b)
    for i, x in enumerate(nombres):
        for y in nombres[i + 1:]:
            if {x, y} == {'modulo de la pantalla', 'conector de la pantalla'} or x in y or y in x or 'placa de luces' in (x, y) and any(n.endswith('de las luces') for n in (x, y)):
                continue                                 # una va enchufada o soldada en la otra
            if {x, y} in ({'placa de luces', 'resistencia del pulsador A'}, {'motor', 'abrazadera del motor'}, {'electrolitico', 'apoyos de la base'}):
                continue                                 # tienen su propio control, o van juntas
            s = max(planta(b[x], b[y]), altura(b[x], b[y]))
            if s < peor:
                peor, cual = s, f'{x} - {y}'
    control(f'peor separacion entre piezas ({cual})', peor, 0.9)
    control('piezas - paredes', min(M['panel']['cavidad_medio_lado'] - np.abs(s.borde()).max() for n, s in b.items() if n != 'ficha de 5 V'), 0.4)
    controlar_ficha(b['ficha de 5 V'])
    control('electrolitico, con sus patas - apoyos de la base', planta(b['electrolitico'], b['apoyos de la base']), 0.4)
    control('placa - motor y su abrazadera', min(planta(placa, b[n]) for n in ('motor', 'abrazadera del motor')), 1.5)
    control('placa - poste del pivote', planta(placa, b['poste del pivote']), 2)
    control('placa - paredes', M['panel']['cavidad_medio_lado'] - np.abs(placa.borde()).max(), 0.4)
    for n in ('conector de la pantalla', 'ULN2003', 'conector del motor', 'bloque de sensores', 'pulsador A', 'pulsador B', 'resistencias', 'electrolitico',
              'resistencia del pulsador A', 'resistencia del pulsador B'):
        control(f'{n} dentro de la placa', float((-placa.dist(b[n].borde())).min()), 0.8)
    for h in pl['agujeros_m3']:
        p = poste(h, pl['z_componentes'], pl['poste_diametro'])
        control(f'poste {h} - lo mas cercano', min(max(planta(k, s), altura(k, s)) for k in p for s in b.values()), 0.4)
        control(f'agujero {h} - borde de placa', float(-placa.dist(np.array([h], float))[0]), 4)
    controlar_luces(b, placa)
    controlar_pantalla(b)
    controlar_tornilleria(f)
    fin_motor = mo['cara_z'] - mo['cuerpo_largo']
    control('tapa trasera - motor', fin_motor - M['panel']['tapa_z'][1], 1)
    control('tapa trasera - soldaduras', pl['z_cobre'] - pl['altura_soldaduras'] - M['panel']['tapa_z'][1], 1)
    patas = M['lectura']['pata_corta_largo'] - (-5.4 - 1.0 - pl['z_cobre'])
    control('pata corta del sensor que asoma para soldar', patas, 1)


def controlar_tornilleria(f):
    """Las 15 tuercas atrapadas: que cada una este en su lugar, con plastico de sobra, rosca completa y la punta del tornillo adentro."""
    print('Tornillos y tuercas:')
    t, pn = M['tornilleria'], M['panel']
    lista, al_, tu = t['lista'], t['alojamiento'], t['tuercas']
    grupo = lambda k: [q for q in lista if q['id'].split('_')[0] == k]
    donde = {'motor': mo['orejas'], 'base': br['base_tornillos'], 'pivote': [br['pivote']], 'luces': pu['agujeros_m3'], 'placa': pl['agujeros_m3'], 'tapa': pn['tornillos_tapa']}
    igual = all(sorted(tuple(q['centro'][:2]) for q in grupo(k)) == sorted(map(tuple, v)) for k, v in donde.items()) and sum(map(len, donde.values())) == len(lista)
    control('las tuercas estan donde va cada tornillo (1 = si)', float(igual), 1, '   ')
    cuenta = [sum(q['tornillo']['largo'] == n for q in lista) for n in (10, 35)] + [sum(q['tipo'] == n for q in lista) for n in ('comun', 'autofrenante')]
    control('la cuenta de tornillos y tuercas (1 = si)', float(cuenta == [t['tornillos']['M3x10'], t['tornillos']['M3x35'], tu['comunes'], tu['autofrenantes']]), 1, '   ')
    ab, ap = mo['abrazadera'], br['base_orejas']['apoyo_atras']
    # cara contra la que aprieta cada tuerca, y hasta donde puede llegar la punta sin asomar
    cara = {'motor': ab['z'][1], 'base': 0, 'pivote': 0, 'luces': pu['z_componentes'], 'placa': pl['z_componentes'], 'tapa': pn['tapa_z'][1]}
    tope = {'motor': ab['z'][0], 'base': ap['z'][0], 'pivote': br['poste_atras_z'][0], 'luces': -2.0, 'placa': -6.0, 'tapa': -14.5}
    piso, sobra, punta = {}, {}, {}
    for q in lista:
        k, s = q['id'].split('_')[0], 1 if q['cabeza'] == '+z' else -1
        h, hn = (al_['alto_autofrenante'], tu['alto_autofrenante']) if q['tipo'] == 'autofrenante' else (al_['alto_comun'], tu['alto_comun'])
        z = q['centro'][2] + s * h / 2                            # la tuerca, apretada, apoya aca
        fin = q['tornillo']['apoyo'][2] - s * q['tornillo']['largo']
        piso[k], sobra[k], punta[k] = s * (cara[k] - z), s * (z - s * hn - fin), s * (fin - tope[k])
    nombre = {'motor': 'motor', 'base': 'base del brazo', 'pivote': 'eje del brazo', 'luces': 'placa de luces', 'placa': 'placa principal', 'tapa': 'tapa'}
    for k in donde:
        control(f'{nombre[k]}: plastico entre la tuerca y lo que aprieta', piso[k], 2)
        control(f'{nombre[k]}: rosca que pasa la tuerca', sobra[k], 0.5)
        control(f'{nombre[k]}: a la punta del tornillo le falta', punta[k], 0.3)
    pared = min(pl['poste_grueso']['diametro'], pu['poste_diametro'], ap['diametro'], ab['orejas_diametro'], br['poste_atras_diametro']) / 2 - al_['entre_caras'] / 2
    control('pared a cada lado de la tuerca', pared, 2)
    def enfrente(q):                                             # el agujerito para empujarla arranca en la punta del fondo y sale para el lado contrario
        c, b, e = np.array(q['centro'], float), np.array(q['boca'], float), q['expulsor']
        d0, d1 = np.array(e['adentro']) - c, np.array(e['afuera']) - c
        return abs(-d0 @ b - al_['entre_caras'] / math.sqrt(3)) < 0.02 and -d1 @ b > -d0 @ b + 0.5 and max(np.linalg.norm(np.cross(d0, b)), np.linalg.norm(np.cross(d1, b))) < 0.02
    control('cada tuerca tiene su agujerito justo enfrente (1 = si)', float(all(map(enfrente, lista))), 1, '   ')
    control('las tuercas no pueden girar', tu['entre_caras'] / math.cos(math.pi / 6) - al_['entre_caras'], 0.5)
    ore, cab = br['base_orejas'], t['tornillos']['cabeza']
    control('cabezas de la base hundidas en sus orejas', ore['alto'] - ore['asiento_cabeza_z'] - cab['alto'], 0.1)
    control('brazo sobre las orejas de la base', br['z'][0] - ore['alto'], 0.5)
    control('llave de 6 mm entre el brazo leyendo y los tornillos de la base', min(planta(f['brazo leyendo'], Forma([7, 18], circulos=[(*q, 3)])) for q in br['base_tornillos']), 0.4)


def controlar_ficha(f):
    """La ficha de 5 V sale por una muesca de la pared de abajo, al lado de la del USB."""
    mu, us, p = al['muesca'], na['muesca_usb'], al['patas_xy']
    control('ficha de 5 V en su muesca, por lado', (mu['ancho'] - al['ancho']) / 2, 0.4)
    control('ficha de 5 V - techo de su muesca', mu['z'] - f.z1, 0.4)
    control('ficha de 5 V hundida en la pared', M['panel']['lado'] / 2 + al['frente_y'], 0.2)
    control('pared entre las muescas de la ficha y del USB', na['centro_x'] - us['ancho'] / 2 - al['centro_x'] - mu['ancho'] / 2, 4)
    adentro = all(al['frente_y'] < p[k][1] < al['fondo_y'] and abs(p[k][0] - al['centro_x']) < al['ancho'] / 2 + 0.5 for k in p)
    control('patas de la ficha debajo de su cuerpo (1 = si)', float(adentro), 1, '   ')
    # enchufadas a la vez: plug de hasta 11 mm de ancho y ficha del USB de hasta 12
    control('plug de 5 V - ficha del USB, enchufados los dos', na['centro_x'] - al['centro_x'] - (11 + 12) / 2, 2)


def controlar_luces(b, placa):
    """La placa de las luces: va adelante de la principal, y cinco patitas soldadas unen las dos."""
    p = b['placa de luces']
    patitas = np.array(list(pu['patitas'].values()))
    for n, menos in (('LED', 0), ('chip', 0.8), ('resistencia', 0.8), ('capacitor', 0.8)):
        control(f'{n} de las luces dentro de su placa', float((-p.dist(b[n + ' de las luces'].borde())).min()), menos)
    control('soldaduras de las luces - placa principal', p.z0 - pu['altura_soldaduras'] - pl['z_componentes'], 0.8)
    control('resistencia del pulsador A, bien apoyada - placa de luces', altura(p, b['resistencia del pulsador A']), 0.4)
    control('las cinco patitas, adentro de la placa de luces', float((-p.dist(patitas)).min()), 2)
    control('las cinco patitas, adentro de la principal', float((-placa.dist(patitas)).min()), 2)
    # entre las dos placas, las patitas pasan al lado de lo que hay en la principal
    control('patitas - piezas de la principal', min(float(s.dist(patitas).min()) for n, s in b.items() if not n.endswith('luces') and s.z0 <= pl['z_componentes'] < s.z1), 1.5)
    tubos = Forma([pu['z_componentes'], -3], circulos=[(x, lu['y'], lu['tubo']['exterior'] / 2) for x in lu['x_por_bit'].values()])
    control('los dos LED de cada luz entran en su tubo, por lado', lu['tubo']['interior'] / 2 - pu['led']['blanco_dx']['0'] - pu['led']['diametro'] / 2, 0.3)
    control('tubos del difusor - piezas de las luces', min(planta(tubos, b[n + ' de las luces']) for n in ('chip', 'resistencia', 'patas de la resistencia', 'capacitor')), 0.4)
    for h in pu['agujeros_m3']:
        q = poste(h, pu['z_componentes'], pu['poste_diametro'])
        control(f'poste {h} - lo mas cercano', min(max(planta(k, s), altura(k, s)) for k in q for n, s in b.items() if n != 'placa de luces'), 0.5)
        control(f'poste {h} - tubos del difusor', min(planta(k, tubos) for k in q), 0.5)
        control(f'agujero {h} - borde de placa', float(-p.dist(np.array([h], float))[0]), 4)
        control(f'tornillo {h}: queda a la vista, sin la principal encima', float(placa.dist(np.array([h], float))[0]) - 3, 3)


def al_borde(p, medio_lado, radio):
    """Distancia de un punto de adentro al borde de un cuadrado de esquinas redondeadas."""
    qx, qy = (abs(c) - (medio_lado - radio) for c in p)
    return radio - math.hypot(qx, qy) if qx > 0 and qy > 0 else medio_lado - max(abs(p[0]), abs(p[1]))


def controlar_pantalla(b):
    """El modulo real contra su hueco, la pared del marco y lo que tiene detras."""
    pn, hu = M['panel'], pa['hueco_en_panel']
    (cx, cy), (w, h) = pa['centro'], pa['modulo']
    juego = min((hu['tamano'][i] - pa['modulo'][i]) / 2 - abs(hu['centro'][i] - pa['centro'][i]) for i in (0, 1))
    control('modulo de la pantalla en su hueco, por lado', juego, 0.4)
    arriba, (gw, gh) = pa['conector_xy']['GND'][1] + pa['patas_al_borde'], pa['modulo_maximo']      # cuelga de sus patas
    lados = ((hu['tamano'][0] - gw) / 2, hu['centro'][1] + hu['tamano'][1] / 2 - arriba, arriba - gh - (hu['centro'][1] - hu['tamano'][1] / 2))
    control('el modulo mas grande que se acepta, por lado', min(lados), 0.2)
    # al meterla desde atras pasa por la esquina redonda de la caja: entra por el hueco, que sigue hasta atras
    adentro, r = pn['cavidad_medio_lado'], pn['radio_esquina'] - pn['pared']
    esquinas = rect((hu['centro'][0], arriba - gh / 2), (gw, gh))
    paso = min(max(al_borde(q, adentro, r), min(lados) if hu.get('sigue_hasta_atras') else -9) for q in esquinas)
    control('el modulo mas grande, al entrar desde atras', paso, 0.2)
    control('vidrio de la pantalla - panel', hu['z'] - pa['z'][1], 0.3)
    control('pared del marco al lado del hueco', min(al_borde(q, pn['lado'] / 2, pn['radio_esquina']) for q in rect(hu['centro'], hu['tamano'])), 2.4)
    centro = (cx, cy + h / 2 - 7.35 - pa['area_visible'][1] / 2)
    margen = min((pa['ventana'][i] - pa['area_visible'][i]) / 2 - abs(pa['ventana_centro'][i] - centro[i]) for i in (0, 1))
    control('la ventana muestra toda la imagen', margen, 0.5)
    control('patas de la pantalla en su lugar (1 = si)', float(abs(cy + h / 2 - pa['patas_al_borde'] - pa['conector_xy']['GND'][1]) < 0.01
            and abs((pa['conector_xy']['GND'][0] + pa['conector_xy']['SDA'][0]) / 2 - cx) < 0.01), 1, '   ')
    control('piezas de atras de la pantalla - ULN2003', altura(b['modulo de la pantalla'], b['ULN2003']), 1)
    control('esquinas de la placa - marco por dentro', min(al_borde(q, adentro, r) for q in pl['contorno']), 0.4)


def controlar_discos():
    print('Discos:')
    n = np.arange(256)
    gray = n ^ (n >> 1)
    dif = lambda c: np.array([bin(int(a) ^ int(b)).count('1') for a, b in zip(c, np.roll(c, -1))])
    control('Gray: bits que cambian por paso (siempre 1)', float(dif(gray).max() == 1 and dif(gray).min() == 1), 1, '   ')
    print(f"  dato binario natural: hasta {dif(n).max()} bits a la vez, {dif(n).mean():.2f} de promedio")
    arco = 2 * math.pi * 70 / 256
    control('ranura mas fina (bit 0 natural, r=70)', arco, 1.2)
    control('arco de una posicion en la pista interior (r=35)', 2 * math.pi * 35 / 256, 0.8)
    print(f"  dato flancos por vuelta en la pista exterior: natural {np.count_nonzero(np.diff(np.r_[n, n[0]] & 1))}, Gray {np.count_nonzero(np.diff(np.r_[gray, gray[0]] & 1))}")


def controlar_capas():
    print('Disco de dos capas, plato y disco de repuesto:')
    di, pt, et, rp = M['disco'], M['plato'], M['etiqueta'], M['repuesto']
    (f0, f1), (a0, a1) = di['capas']['frente']['z'], di['capas']['atras']['z']
    control('las dos capas completan el disco y el cubo (1 = si)', float(f1 == di['z'][1] and f0 == a1 and a0 == di['cubo_z'][0]), 1, '   ')
    control('negro detras del color', a1 - di['z'][0], 1.2)
    control('color al frente', f1 - f0, 0.8)
    control('el cambio cae justo entre capas de 0.2 (1 = si)', float(abs((f1 - f0) / 0.2 - round((f1 - f0) / 0.2)) < 1e-6), 1, '   ')
    f, v = frente()
    plato = Forma(pt['z'], circulos=[(*pt['centro'], pt['radio'])])
    control('disco sobre el plato', di['z'][0] - pt['z'][1], 2)
    control('agujero del plato - cubo del disco', (pt['agujero_central'] - di['cubo_diametro']) / 2, 2)
    control('el agujero del plato queda tapado por el disco', 35 - di['ranura_radial'] / 2 - pt['agujero_central'] / 2, 5)
    control('plato - base del brazo', planta(plato, f['base del brazo']), 1)
    control('plato - luces, pantalla y pulsadores', min(planta(plato, w) for w in v.values()), 2)
    control('etiqueta: base y letras completan su alto (1 = si)', float(abs(et['z'][1] - et['z'][0] - et['base'] - et['letras']) < 1e-6 and et['z'][0] == di['z'][1]), 1, '   ')
    control('etiqueta - ranura de adentro', 35 - di['ranura_radial'] / 2 - et['radio'], 1.5)
    control('brazo sobre la etiqueta', br['z'][0] - et['z'][1], 0.8)
    control('etiqueta - eje del motor', (et['agujero_eje'] - mo['eje_diametro']) / 2, 0.4)
    control('juego para guardar el disco de repuesto', rp['luz'] - (et['z'][1] - di['cubo_z'][0]), 0.4)
    control('bolsillo dentro del panel', M['panel']['lado'] / 2 - max(map(abs, rp['centro'])) - di['diametro'] / 2 - 3, 10)
    control('el bolsillo suma justo su espesor (1 = si)', float(abs(rp['z'][1] - rp['z'][0] - rp['luz'] - rp['pared']) < 1e-6 and rp['z'][1] == M['panel']['tapa_z'][0]), 1, '   ')


def controlar_electrica():
    print('Motor (4076 medios pasos por vuelta, limite 600 por segundo sin rampa):')
    for rpm in (1, 3, 6, 8):
        mps = rpm * 4076 / 60
        print(f"  {rpm} rpm: {mps:5.0f} medios pasos/s, {60000 / rpm / 256:6.1f} ms por posicion, {'ok' if mps < 600 else 'MAL'}")
        if mps >= 600:
            fallas.append(f'{rpm} rpm')
    print('Consumo (mA, con 4.65 V despues del diodo del Nano):')
    v5, vuln, vf = 4.65, 0.85, 1.2
    i_led = (v5 - vuln - 2 * vf) / 100 * 1000
    luces = lambda nivel: 8 * 17 * (2 * nivel + 1) / 32 / 2 + 8        # MAX7219 con 33k: 17 mA por LED, un turno si y uno no, y 8 mA del chip
    bobina = 172      # una bobina prendida, medido con 5 V en la plaquita: hackaday.io/project/206490 y github.com/mgesteiro/steppers
    cons = {'motor en clase (una bobina por vez)': bobina, 'LED infrarrojos (4 pares con 100 ohm)': 4 * i_led,
            'Nano': 25, 'pantalla con un tercio encendido': 20, 'las ocho luces, con el brillo de siempre': luces(7)}
    for k, x in cons.items():
        print(f"  {k:42s} {x:6.0f}")
    control('en clase, margen hasta 500 mA', 500 - sum(cons.values()), 100, 'mA')
    parte = min(1, 4e-3 * 3 * 4076 / 60)       # en casa, a 3 rpm: 4 ms de corriente en cada medio paso, con 1.5 bobinas de promedio
    control('en casa a 3 rpm, margen hasta 500 mA', 500 - sum(cons.values()) + bobina - 1.5 * bobina * parte, 100, 'mA')
    # todo al maximo a la vez: la pantalla llena y las ocho luces a pleno
    peor = 175 + 70 + 30 + 50 + luces(15)
    control('en clase con todo al maximo, margen hasta 500 mA', 500 - peor, 50, 'mA')
    control('MAX7219 con un USB flojo (4.75 V menos el diodo)', 4.75 - 0.35, 4, 'V ')
    # con la fuente no esta el diodo del Nano. La peor da 5.25 V, y afuera del modo clase hay dos bobinas a la vez
    vf5 = 5.25
    fuente = 2 * bobina * (vf5 - vuln) / (5 - vuln) + 4 * (vf5 - vuln - 2 * vf) / 100 * 1000 + 30 + 50 + luces(15)
    print(f"  {'con la fuente a 5.25 V, todo al maximo':42s} {fuente:6.0f}")
    control('con la fuente de 1 A, margen', 1000 - fuente, 250, 'mA')
    print('Luz (LED de 3 mm de 4 mW/sr a 20 mA, el piso habitual; sensor del grupo menos sensible, 1 mA con 1 mW/cm2):')
    ie = 4 * i_led / 20
    d = (br['led_punta_z'] + 2.8 + 1.2) / 10
    e = ie / d ** 2
    media = 0.4 / 1.5
    parte = 2 / math.pi * (math.asin(media) + media * math.sqrt(1 - media ** 2))
    ic = e * parte * 1.0
    nec = (5 - 1.5) / 10
    print(f"  corriente por par {i_led:.1f} mA; irradiancia {e:.2f} mW/cm2; pasa por la ranura {parte * 100:.0f} %; el sensor da {ic:.2f} mA")
    control('veces la corriente necesaria para leer 0', ic / nec, 1.5, 'x ')
    print('Puerto serie a 115200:')
    ev = 8 * 256 / 60 * 2 * 2
    control('capacidad sobre lo que se usa a 8 rpm', 11520 / (ev * 26 + 5 * 60), 2, 'x ')


# ------------------------------------------------------------------ dibujo
def arco(c, r0, r1, a0, a1):
    p = lambda r, a: (c[0] + r * math.cos(a), c[1] + r * math.sin(a))
    g = int(a1 - a0 > math.pi)
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = p(r1, a0), p(r1, a1), p(r0, a1), p(r0, a0)
    return f'M{x0:.2f} {y0:.2f}A{r1} {r1} 0 {g} 1 {x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}A{r0} {r0} 0 {g} 0 {x3:.2f} {y3:.2f}Z'


def ranuras(gray, giro):
    s, da = '', 2 * math.pi / 256
    for bit, r in M['lectura']['radios_por_bit'].items():
        bits = [((n ^ (n >> 1)) if gray else n) >> int(bit) & 1 for n in range(256)]
        n = 0
        while n < 256:
            if bits[n]:
                m = n
                while m < 256 and bits[m]:
                    m += 1
                h = M['disco']['ranura_radial'] / 2
                s += arco(C, r - h, r + h, n * da - giro, m * da - giro)
                n = m
            else:
                n += 1
    return s


def poli(p, **k):
    return '<polygon points="' + ' '.join(f'{x:.2f},{y:.2f}' for x, y in p) + '" ' + ' '.join(f'{a.replace("_", "-")}="{b}"' for a, b in k.items()) + '/>'


def circ(x, y, r, **k):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" ' + ' '.join(f'{a.replace("_", "-")}="{b}"' for a, b in k.items()) + '/>'


def texto(x, y, t, tam=4.2, color='#3a342c', ancla='middle', peso='400'):
    return f'<text x="{x:.2f}" y="{-y:.2f}" transform="scale(1,-1)" font-size="{tam}" fill="{color}" text-anchor="{ancla}" font-weight="{peso}">{t}</text>'


def capsula_svg(p, q, ancho, **k):
    return f'<line x1="{p[0]:.2f}" y1="{p[1]:.2f}" x2="{q[0]:.2f}" y2="{q[1]:.2f}" stroke-width="{ancho}" stroke-linecap="round" ' + ' '.join(f'{a.replace("_", "-")}="{b}"' for a, b in k.items()) + '/>'


BEIGE, NARANJA, NEGRO, GRIS, GRIS_OSCURO, TINTA = '#efe6d6', '#f08a3c', '#1f1f22', '#9aa0a6', '#6f7378', '#33302b'


def dibujar():
    f, v = frente()
    pt, et, rp = M['plato'], M['etiqueta'], M['repuesto']
    n = 70                                   # posicion que se dibuja debajo del brazo
    codigo = n ^ (n >> 1)
    giro = (n + 0.5) * 2 * math.pi / 256 - phi
    b, placa = fondo()
    s = []
    panel = '<rect x="-100" y="-100" width="200" height="200" rx="10" fill="#efe6d6" stroke="#b9ab93" stroke-width=".6"/>'
    # ---- frente
    s.append('<g transform="translate(110,122) scale(1,-1)">' + panel)
    s.append(circ(*pt['centro'], pt['radio'], fill=NEGRO) + circ(*C, 75, fill=NARANJA) + f'<path id="ranuras" d="{ranuras(True, giro)}" fill="{NEGRO}"/>')
    s.append(circ(*C, et['radio'], fill=NEGRO) + texto(C[0], C[1] + 9, et['textos']['gray'][0], 8, '#fff', peso='700') + texto(C[0], C[1] - 14, et['textos']['gray'][1], 5.5, '#fff') + circ(*C, 2.5, fill='#d9d9d9'))
    s.append(capsula_svg(P, P + largo * v_guardar, 16, stroke='#8b8f94', opacity='.28'))
    base = f['base del brazo']
    s.append(''.join(poli(q, fill=GRIS_OSCURO) for q in base.polis) + ''.join(circ(*q, fill=GRIS_OSCURO) for q in base.circulos) + ''.join(circ(*q, 2.75, fill='#d5d8db') + circ(*q, 1.3, fill='#555') for q in br['base_tornillos']))
    s.append(capsula_svg(P, P + largo * v_leer, 16, stroke=GRIS) + circ(*(P - 16 * v_leer), 7.5, fill=GRIS_OSCURO) + circ(*P, 5, fill='#d5d8db'))
    for bit, d in br['led_distancia_al_pivote_por_bit'].items():
        s.append(circ(*(P + d * v_leer), 1.3, fill='#5c6166'))
    for bit, x in lu['x_por_bit'].items():
        on = codigo >> int(bit) & 1
        s.append(circ(x, lu['y'], 4.5, fill='#ffe3a6' if on else '#d8ccb6', stroke='#b9ab93', stroke_width='.4') + texto(x, lu['y'] + 6.6, str(1 << int(bit)), 4.2))
    s.append(poli(rect(pa['ventana_centro'], (35, 20.5)), fill='#2b2b2e') + poli(rect(pa['ventana_centro'], pa['ventana']), fill='#07121c'))
    wx, wy = pa['ventana_centro']
    s.append(texto(wx, wy + 2.2, f'GRAY  {n}', 5, '#7fd4ff', peso='700') + texto(wx, wy - 4.6, f'{codigo:08b}', 4.4, '#7fd4ff'))
    for k in 'AB':
        s.append(circ(*M['pulsadores'][k], 4, fill=NEGRO))
    s.append(texto(-91, -93, 'Un bit a la vez', 9, TINTA, 'start'))
    s.append('</g>' + '<text x="110" y="14" font-size="6" text-anchor="middle" font-weight="700" fill="#3a342c">Frente</text>')
    # ---- adentro
    s.append('<g transform="translate(330,122) scale(1,-1)">' + panel + '<rect x="-97" y="-97" width="194" height="194" rx="7" fill="#f8f3e9" stroke="#b9ab93" stroke-width=".4"/>')
    s.append(circ(*C, 75, fill='none', stroke='#b9ab93', stroke_width='.5', stroke_dasharray='3 2'))
    s.append(poli(pl['contorno'], fill='#cfe3cf', stroke='#4f7f56', stroke_width='.6'))
    colores = {'motor': '#b8bcc2', 'Nano': '#4b86b4', 'modulo de la pantalla': 'none', 'conector de la pantalla': '#333', 'ULN2003': '#444', 'conector del motor': '#f4f1ea',
               'bloque de sensores': '#26262a', 'poste del pivote': '#efe6d6', 'apoyos de la base': '#efe6d6', 'pulsador A': '#888', 'pulsador B': '#888',
               'ficha de 5 V': '#26262a', 'resistencias': '#d9b98a', 'electrolitico': '#3f5573',
               'placa de luces': '#cfe3cf', 'LED de las luces': '#fff3dc', 'chip de las luces': '#444', 'resistencia de las luces': '#d9b98a', 'capacitor de las luces': '#e0a050',
               'resistencia del pulsador A': '#d9b98a', 'resistencia del pulsador B': '#d9b98a'}
    s.append(''.join(circ(*q, fill='#26262a') for q in b['abrazadera del motor'].circulos))
    for n, g in b.items():
        if n not in colores:
            continue
        k = dict(fill=colores[n], stroke='#555' if n != 'modulo de la pantalla' else '#1d5f8a', stroke_width='.5')
        s.append(''.join(circ(*c, **k) for c in g.circulos) + ''.join(poli(p, **k) for p in g.polis))
    for h in pl['agujeros_m3'] + pu['agujeros_m3']:
        s.append(circ(*h, 5.5, fill='#efe6d6', stroke='#777', stroke_width='.4') + circ(*h, 1.6, fill='#555'))
    for bit, (x, y) in M['lectura']['sensores_xy'].items():
        s.append(circ(x, y, 1.6, fill='#e2574c'))
    s.append(circ(*C, 2.5, fill='#444'))
    for x, y, t in ((-20, -17, 'motor'), (57, -72, 'Nano'), (al['centro_x'], -94, '5 V'), (17, -44, 'placa'), (8, -64, 'luces'), (pa['centro'][0] + 3, -72, 'pantalla'), (82, -35, 'pivote'), (17.5, -26, 'sensores')):
        s.append(texto(x, y, t, 5, '#fff' if t in ('Nano', '5 V') else '#3a342c'))
    s.append('</g>' + '<text x="330" y="14" font-size="6" text-anchor="middle" font-weight="700" fill="#3a342c">Adentro, visto de frente</text>')
    # ---- corte
    e = 3.0
    ox, oy = 48, 320
    X = lambda z: ox + (z + 27) * e * 1.0
    s.append(f'<text x="110" y="246" font-size="6" font-weight="700" text-anchor="middle" fill="#3a342c">Corte por la línea de lectura (espesores ampliados 3 veces)</text>')
    r2y = lambda r: oy + (52.5 - r) * 1.0

    def caja(z, r, color, borde='#555', extra=''):
        return f'<rect x="{X(min(z)):.1f}" y="{r2y(max(r)):.1f}" width="{(max(z) - min(z)) * e:.1f}" height="{max(r) - min(r):.1f}" fill="{color}" stroke="{borde}" stroke-width=".4" {extra}/>'
    s.append(caja([-26, -24], [18, 96], '#3a3a40') + caja([-3, 0], [18, 96], '#efe6d6') + caja([-17, -15.4], [20, 79], '#cfe3cf', '#4f7f56'))
    (c0, c1), (n0, n1) = M['disco']['capas']['frente']['z'], (M['disco']['z'][0], M['disco']['capas']['atras']['z'][1])
    zf, za = rp['z']
    hasta = lambda radio: 18 + next(k / 10 for k in range(2000) if np.linalg.norm(C + (18 + k / 10) * u - np.array(rp['centro'])) >= radio)
    s.append(caja([zf, zf + rp['pared']], [18, hasta(80)], '#3a3a40') + caja([zf, za], [hasta(77.5), hasta(80)], '#3a3a40'))
    s.append(caja([zf + 2.9, zf + 4.3], [18, hasta(75)], NEGRO) + caja([zf + 4.3, zf + 5.3], [18, hasta(75)], '#c9c4bb'))
    s.append(caja(pt['z'], [18, 31], NEGRO) + caja(pt['z'], [74, pt['radio']], NEGRO))
    s.append(caja([-15.4, 0], [31, 74], '#26262a') + caja([n0, n1], [18, 75], NEGRO) + caja([c0, c1], [18, 75], NARANJA))
    s.append(caja([et['z'][0], et['z'][0] + et['base']], [18, et['radio']], NEGRO) + caja([7.2, 18.2], [25, 98], '#b9bec4') + caja([12.9, 14.5], [29, 77], '#cfe3cf', '#4f7f56'))
    for r in M['lectura']['radios_por_bit'].values():
        s.append(caja([3, 5.4], [r - 1.7, r + 1.7], '#ffe9c9', 'none') + caja([-1, 0], [r - 1.5, r + 1.5], '#ffe9c9', 'none') + caja([-5.4, -1.2], [r - 1.5, r + 1.5], '#3e63a8', 'none')
                 + caja([7.7, 12.9], [r - 1.5, r + 1.5], '#d9b8e8', 'none') + f'<line x1="{X(7.7):.1f}" x2="{X(-1.2):.1f}" y1="{r2y(r):.1f}" y2="{r2y(r):.1f}" stroke="#e2574c" stroke-width=".7" stroke-dasharray="1.6 1"/>')
    for z, r, t in ((-29.5, 104, 'disco guardado'), (-22.5, 98, 'tapa'), (-16.2, 83, 'placa'), (-8, 78, 'sensores'), (-1.5, 98, 'panel'), (4.6, 79, 'disco'), (12.7, 101, 'brazo con LED'),
                    (0.4, 10, 'plato'), (6.6, 10, 'centro')):
        s.append(f'<text x="{X(z):.1f}" y="{r2y(r):.1f}" font-size="4.6" text-anchor="middle" fill="#3a342c">{t}</text>')
    # ---- medidas
    y = 262
    for t in ('Panel: 20 x 20 cm. Espesor total, con el brazo: ' + f"{br['z'][1] - rp['z'][0]:.0f} mm.", 'De esos, 8 mm son el bolsillo de atrás para el otro disco.',
              'Disco: 15 cm, 8 pistas, 256 posiciones por vuelta.', 'Color adelante (1 mm) y negro atrás (1,4 mm), que tapa la luz.',
              'Disco a 2,2 mm del plato negro; brazo a 1,8 mm del disco.', 'El brazo gira 80 grados y libera el disco sin sacar tornillos.', 'Tres placas: la principal, la de las luces y la del brazo.'):
        s.append(f'<text x="226" y="{y}" font-size="5.2" fill="#3a342c">{t}</text>')
        y += 9
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 372" width="100%" font-family="Segoe UI, Arial, sans-serif"><rect width="440" height="372" fill="#ffffff"/>' + ''.join(s) + '</svg>'
    open(os.path.join(AQUI, 'vista.svg'), 'w', encoding='utf-8').write(svg)
    print('Dibujo guardado en comun/vista.svg')


def dibujar_armado():
    """El cuadro visto de atras, sin la tapa: donde va cada tornillo, con el numero de su paso."""
    s = []
    v = lambda q: (165 - q[0], 112 - q[1])                       # espejado: es de atras
    ROJO, AZUL, COBRE = '#c2410c', '#3f7fbf', '#a5763a'
    linea = lambda d, color, ancho=.6, **k: f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{ancho}" ' + ' '.join(f'{a.replace("_", "-")}="{b}"' for a, b in k.items()) + '/>'
    letras = lambda x, y, t, tam=5.2, ancla='middle', color=TINTA, peso='400': f'<text x="{x:.1f}" y="{y:.1f}" font-size="{tam}" fill="{color}" text-anchor="{ancla}" font-weight="{peso}">{t}</text>'

    def tornillo(q):
        a, b = v(q)
        return circ(a, b, 2.75, fill='#d5d8db', stroke='#555', stroke_width='.5') + linea(f'M{a - 1.3:.2f} {b:.2f}h2.6M{a:.2f} {b - 1.3:.2f}v2.6', '#555', .5)

    boca = {tuple(t['centro'][:2]): t['boca'] for t in M['tornilleria']['lista']}

    def tuerca(q, color='#d5d8db'):
        a, b = v(q)
        r, g = 5.5 / math.sqrt(3), 30 if boca[tuple(q)][1] else 0      # con una punta en el fondo de su lugar
        return poli([(a + r * math.cos(math.radians(60 * k + g)), b + r * math.sin(math.radians(60 * k + g))) for k in range(6)], fill=color, stroke='#555', stroke_width='.5') + circ(a, b, 1.5, fill='#777')

    def rotulo(n, renglones, x, y, desde=None, hasta=()):
        """Numero del paso, texto a su derecha y una linea hasta cada tornillo."""
        s.append(''.join(linea(f'M{desde[0]} {desde[1]}L{v(q)[0]:.2f} {v(q)[1]:.2f}', ROJO) + circ(*v(q), 1, fill=ROJO) for q in hasta))
        s.append(circ(x, y, 4.6, fill=ROJO) + letras(x, y + 2.1, n, 6, color='#fff', peso='700') + ''.join(letras(x + 7.5, y + 1.9 + 6 * k, r, ancla='start') for k, r in enumerate(renglones)))

    def punto(x, y, signo, color):
        """Donde se suelda un cable. El + es el cuadrado, como en la placa."""
        k = dict(fill='#fff', stroke=color, stroke_width='.7')
        return poli([(x - 1.2, y - 1.2), (x + 1.2, y - 1.2), (x + 1.2, y + 1.2), (x - 1.2, y + 1.2)], **k) if signo == '+' else circ(x, y, 1.2, **k)

    # el marco y lo que va contra el frente
    s.append(f'<rect x="65" y="12" width="200" height="200" rx="10" fill="{BEIGE}" stroke="#b9ab93" stroke-width=".6"/><rect x="68" y="15" width="194" height="194" rx="7" fill="#f8f3e9" stroke="#b9ab93" stroke-width=".4"/>')
    # la placa de las luces, del lado del cobre
    luces = [v(q) for q in pu['contorno']]
    s.append(poli(luces, fill='#e3c08d', stroke=COBRE, stroke_width='.6') + ''.join(circ(*v((x, y)), .8, fill='#d5d8db', stroke='#777', stroke_width='.3') for x, _ in led_xy for y in (pu['led']['anodo_y'], pu['led']['catodo_y'])))
    # el motor
    cx, cy = mo['cuerpo_centro']
    metal = dict(fill='#c9cdd2', stroke='#777', stroke_width='.5')
    ab = mo['abrazadera']                                        # primero la abrazadera, abierta hacia la salida del cable
    s.append(circ(*v((cx, cy)), ab['radio'], fill=NEGRO) + ''.join(circ(*v(q), ab['orejas_diametro'] / 2, fill=NEGRO) for q in mo['orejas']) + poli([v(q) for q in rect((cx - 5.6 - 8, cy), (16, 60))], fill='#f8f3e9'))
    s.append(poli([v(q) for q in rect((cx, cy), (7, 35))], **metal) + ''.join(circ(*v(q), 3.5, **metal) for q in mo['orejas']))
    s.append(poli([v(q) for q in rect((cx - 13.5, cy), (7, 14.6))], fill=AZUL, stroke='#2c5c8c', stroke_width='.5') + circ(*v((cx, cy)), 14, fill='#b8bcc2', stroke='#777', stroke_width='.5') + letras(*v((cx, cy - 2)), 'motor'))
    ficha = M['zonas_placa']['conector_motor']['centro']
    a, b, f = v((cx - 17, cy)), v((5, -40)), v(ficha)
    s.append(linea(f'M{a[0]:.1f} {a[1]:.1f}c14 2 14 52 -14 55S{b[0] + 14:.1f} {b[1]:.1f} {b[0]:.1f} {b[1]:.1f}', AZUL, 2))
    # los apoyos de la base del brazo: la placa tapa un pedazo del de abajo
    s += [circ(*v(q), br['base_orejas']['apoyo_atras']['diametro'] / 2, fill=BEIGE, stroke='#b9ab93', stroke_width='.6') + tuerca(q) for q in br['base_tornillos']]
    # la placa, del lado del cobre; con trazos, lo que queda del otro lado
    s.append(poli([v(q) for q in pl['contorno']], fill='#e3c08d', stroke=COBRE, stroke_width='.6'))
    s.append(linea(f'M{b[0]:.1f} {b[1]:.1f}L{f[0]:.1f} {f[1]:.1f}', AZUL, 1, stroke_dasharray='2.5 2') + poli([v(q) for q in rect(ficha, (14.9, 5.8))], fill='none', stroke=COBRE, stroke_width='.6', stroke_dasharray='2 1.5'))
    borde = pl['contorno'][0][0]                                 # lo que tapa la principal, con trazos
    tapada = [[borde, pu['contorno'][0][1]]] + [q for q in pu['contorno'] if q[0] > borde] + [[borde, -53.2]]
    s.append(linea('M' + 'L'.join('%.1f %.1f' % v(q) for q in tapada), COBRE, .6, stroke_dasharray='2 1.5'))
    s.append(letras(*v((31, -29)), 'placa principal,') + letras(*v((31, -35.4)), 'lado del cobre') + letras(*v((ficha[0], ficha[1] - 8)), 'ficha del motor', 4.2) + letras(*v((-25, -62)), 'placa de luces'))
    s.append(''.join(circ(*v(q), 1.3, fill='#fff', stroke=ROJO, stroke_width='.7') for q in pu['patitas'].values()))
    # el eje del brazo y el paso de sus dos cables
    P = br['pivote']
    s.append(circ(*v(P), br['poste_atras_diametro'] / 2, fill=BEIGE, stroke='#b9ab93', stroke_width='.6'))
    s.append('<polyline points="' + ' '.join('%.2f,%.2f' % v((P[0] + 8 * math.cos(math.radians(g)), P[1] + 8 * math.sin(math.radians(g)))) for g in range(55, 166, 10)) + f'" fill="none" stroke="{TINTA}" stroke-width="3" stroke-linecap="round"/>')
    brazo = M['cables']['brazo']
    for signo, q, color in (('+', brazo['mas'], '#d33'), ('−', brazo['menos'], '#222')):
        (x0, y0), (x1, y1) = v((69.6, -26)), v(q)
        s.append(linea(f'M{x0:.1f} {y0:.1f}C{x0 - 8:.1f} {y0 + 4:.1f} {x1:.1f} {y1 - 18:.1f} {x1:.1f} {y1:.1f}', color, 1) + punto(x1, y1, signo, color) + letras(x1 + 3.6, y1 + 1.6, signo, 5, color=color, peso='700'))
    s.append(poli([v(q) for q in rect((M['nano']['centro_x'], -98.5), (13.5, 3.4))], fill='#8b8f94', stroke='#555', stroke_width='.4') + letras(v((M['nano']['centro_x'], 0))[0], 221, 'USB'))
    x5 = al['centro_x']                                          # la ficha de 5 V: asoma por su muesca, y el resto queda del otro lado de la placa
    s.append(poli([v(q) for q in rect((x5, (al['frente_y'] - 96.5) / 2), (al['ancho'], -96.5 - al['frente_y']))], fill='#26262a', stroke='#111', stroke_width='.4') + letras(v((x5, 0))[0], 221, '5 V')
             + poli([v(q) for q in rect((x5, (al['fondo_y'] - 96.5) / 2), (al['ancho'], al['fondo_y'] + 96.5))], fill='none', stroke=COBRE, stroke_width='.6', stroke_dasharray='2 1.5'))
    # tornillos y tuercas
    s += [tuerca(q) for q in mo['orejas']]
    s += [tornillo(q) for q in pl['agujeros_m3'] + pu['agujeros_m3']] + [tuerca(P, '#8fb7e0')]
    s += [circ(*v(q), 6.5, fill=BEIGE, stroke='#b9ab93', stroke_width='.5') + tuerca(q) for q in M['panel']['tornillos_tapa']]
    # a que paso de la guia corresponde cada cosa
    rotulo('1', ['Primero, las 15 tuercas:', 'cada una en su ranura'], 274, 34)
    rotulo('2', ['Plato y motor: dos M3×10', 'desde el frente. Acá atrás,', 'la abrazadera'], 274, 80, (269, 80), mo['orejas'])
    rotulo('3', ['Base del brazo:', 'dos M3×10', 'desde el frente'], 78, 84, (99, 101), br['base_tornillos'])
    rotulo('4', ['Placa de luces:', 'dos M3×10'], 274, 160, (269, 160), pu['agujeros_m3'])
    rotulo('5', ['Placa principal: cuatro M3×10'], 158, 232, (158, 227), [pl['agujeros_m3'][1]])
    x5v, y5v = v(pu['patitas']['5V'])
    rotulo('5', ['Después, soldar las', 'cinco patitas'], 78, 232)
    s.append(linea(f'M136 232H{x5v:.1f}V{y5v + 2:.1f}', ROJO))
    rotulo('3', ['Eje del brazo:', 'M3×35 desde', 'el frente'], 6, 142, (50, 148), [P])
    rotulo('5', ['Dos cables', 'del brazo: el +', 'es el cuadrado'], 6, 176, (42, 176), [(brazo['mas'][0], (brazo['mas'][1] + brazo['menos'][1]) / 2)])
    rotulo('8', ['Tapa: cuatro', 'M3×10'], 6, 21, (46, 21), [M['panel']['tornillos_tapa'][1]])
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 350 242" width="100%" font-family="Segoe UI, Arial, sans-serif"><rect width="350" height="242" fill="#ffffff"/>' + ''.join(s) + '</svg>'
    open(os.path.join(AQUI, 'armado.svg'), 'w', encoding='utf-8').write(svg)
    print('Dibujo guardado en comun/armado.svg')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    controlar_geometria()
    controlar_discos()
    controlar_capas()
    controlar_electrica()
    if '--dibujar' in sys.argv:
        dibujar()
        dibujar_armado()
    print('\nRESULTADO:', 'todo cierra' if not fallas else 'REVISAR: ' + '; '.join(fallas))
    sys.exit(bool(fallas))
