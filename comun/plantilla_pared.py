# -*- coding: utf-8 -*-
"""Hace 3d/cuadro/plantilla-pared.pdf: la hoja que se pega en la pared para marcar los dos tornillos.

Uso:  "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" comun/plantilla_pared.py

Las medidas salen de comun/medidas.json, bloque colgado.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, '..', 'placas', 'partes'))
from papel import AZUL, CLARO, GRIS, NEGRO, ROJO, Pdf          # noqa: E402

M = json.load(open(os.path.join(AQUI, 'medidas.json'), encoding='utf-8'))
CREMA, METAL, PARED = (0.985, 0.972, 0.94), (0.80, 0.82, 0.84), (0.90, 0.89, 0.86)


def hacer(ruta):
    c, lado, r = M['colgado'], M['panel']['lado'], M['panel']['radio_esquina']
    (x1, y1), (x2, y2) = c['tornillos']
    assert y1 == y2 and x1 == -x2
    coma = lambda v: ('%g' % round(v, 1)).replace('.', ',')
    p = Pdf('Plantilla para colgar el cuadro')
    p.hoja(297, 210)
    cx, arriba = 148.5, 184.0
    fila = arriba - lado / 2 + y1                                # altura de los dos tornillos en la hoja

    p.texto('Plantilla para colgar el cuadro', cx, 200, 7, True)
    p.texto('Imprimila en A4, acostada y al 100 %, sin «ajustar a la página». La regla de abajo tiene que medir 100 mm justos.', cx, 192, 3.4, color=GRIS)

    # el cuadro en tamaño real: sigue para abajo, fuera de la hoja
    k = 0.5522847 * r
    iz, de = cx - lado / 2, cx + lado / 2
    p.s.append('%.3f %.3f %.3f rg %.3f %.3f %.3f RG 0.5 w' % (CREMA + GRIS))
    p.s.append('%.3f 0 m %.3f %.3f l %.3f %.3f %.3f %.3f %.3f %.3f c %.3f %.3f l %.3f %.3f %.3f %.3f %.3f %.3f c %.3f 0 l B' % (
        iz, iz, arriba - r, iz, arriba - r + k, iz + r - k, arriba, iz + r, arriba, de - r, arriba, de - r + k, arriba, de, arriba - r + k, de, arriba - r, de))
    p.texto('borde de arriba del cuadro', cx, arriba - 3.2, 3.4, color=GRIS)

    # los tornillos
    p.linea(iz + 3, fila, de - 3, fila, ROJO, 0.25, '3 2')
    for x in (cx + x1, cx + x2):
        p.linea(x, fila - 9, x, fila + 9, ROJO, 0.35)
        p.linea(x - 9, fila, x + 9, fila, ROJO, 0.35)
        p.circulo(x, fila, c['rosca_max'] / 2, None, ROJO, 0.35)
    p.texto('tornillo', cx + x1 + 4, fila + 5, 3.4, lado='i', color=ROJO)
    p.texto('tornillo', cx + x2 - 4, fila + 5, 3.4, lado='d', color=ROJO)
    p.texto('Esta línea va nivelada. De cruz a cruz: %s mm' % coma(x2 - x1), cx, fila + 3.6, 3.6, color=ROJO)

    # los pasos
    y = fila - 18
    for n, renglones in enumerate((
            ('Pegá la hoja en la pared con cinta, nivelada, con este borde de arriba donde querés el del cuadro.',),
            ('Marcá los dos centros atravesando el papel y sacá la hoja. Fijate que ahí no pase un cable', 'o un caño, y agujereá para tacos de 6 mm.'),
            ('Poné dos tornillos con cabeza de 7 a %s mm y rosca de hasta %s mm. Dejalos salidos' % (coma(c['cabeza_max']), coma(c['rosca_max'])), 'entre %s y %s mm, contando la cabeza, como en el dibujo de la derecha.' % tuple(map(coma, c['sale']))),
            ('Apoyá el cuadro %s mm más arriba, que entren las dos cabezas, y bajalo hasta que trabe.' % coma(c['baja']),),
            ('Para sacarlo, empujá la parte de arriba contra la pared y levantalo.',)), 1):
        p.circulo(iz + 14, y, 3.3, ROJO)
        p.texto(str(n), iz + 14, y, 4, True, color=(1, 1, 1))
        for t in renglones:
            p.texto(t, iz + 20, y, 3.7, lado='i')
            y -= 5.6
        y -= 5

    # el tornillo de costado, en tamaño real
    x, yy, s, d = 262, 92, sum(c['sale']) / 2, c['cabeza_max']
    p.poli([[(x - 9, yy - 20), (x, yy - 20), (x, yy + 20), (x - 9, yy + 20)]], PARED, GRIS, 0.2)
    cono = (d - c['rosca_max']) / 2
    p.poli([[(x - 9, yy - c['rosca_max'] / 2), (x + s - cono - 0.4, yy - c['rosca_max'] / 2), (x + s - 0.4, yy - d / 2), (x + s, yy - d / 2), (x + s, yy + d / 2), (x + s - 0.4, yy + d / 2),
             (x + s - cono - 0.4, yy + c['rosca_max'] / 2), (x - 9, yy + c['rosca_max'] / 2)]], METAL, NEGRO, 0.25)
    for a in (x, x + s):
        p.linea(a, yy + 6, a, yy + 14, AZUL, 0.2)
    p.linea(x, yy + 12, x + s, yy + 12, AZUL, 0.3)
    p.texto('%s a %s mm' % tuple(map(coma, c['sale'])), x, yy + 23.5, 3.8, True, color=AZUL)
    p.texto('pared', x - 4.5, yy - 11.5, 3.4, giro=90, color=GRIS)
    p.texto('de costado,', x + 1, yy - 24, 3.2, color=GRIS)
    p.texto('en tamaño real', x + 1, yy - 28, 3.2, color=GRIS)

    # la regla
    x0, yr = cx - 50, 12
    p.linea(x0, yr, x0 + 100, yr, NEGRO, 0.3)
    for i in range(11):
        p.linea(x0 + 10 * i, yr, x0 + 10 * i, yr + (4 if i % 5 == 0 else 2.4), NEGRO, 0.3)
    for i in (0, 50, 100):
        p.texto(str(i), x0 + i, yr + 6.4, 3.2)
    p.guardar(ruta)


if __name__ == '__main__':
    ruta = os.path.normpath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, '..', '3d', 'cuadro', 'plantilla-pared.pdf'))
    hacer(ruta)
    print('Listo:', ruta)
