# -*- coding: utf-8 -*-
"""Lo que hace falta de KiCad: donde esta y como llamarlo."""
import os
import re
import subprocess
import sys

RAIZ_KICAD = os.path.dirname(os.path.dirname(os.path.abspath(sys.executable)))
CLI = os.path.join(RAIZ_KICAD, 'bin', 'kicad-cli.exe' if os.name == 'nt' else 'kicad-cli')
SIMBOLOS = os.path.join(RAIZ_KICAD, 'share', 'kicad', 'symbols')


def cli(*args, carpeta=None):
    """Corre kicad-cli y devuelve lo que dijo; corta todo si falla."""
    r = subprocess.run([CLI] + [str(a) for a in args], cwd=carpeta, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode:
        raise SystemExit('kicad-cli %s\n%s%s' % (' '.join(map(str, args)), r.stdout, r.stderr))
    return r.stdout


# ---- lector minimo de los archivos entre parentesis de KiCad
_TOK = re.compile(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()"]+')


def leer(texto):
    pila = [[]]
    for t in _TOK.findall(texto):
        if t == '(':
            pila.append([])
        elif t == ')':
            x = pila.pop()
            pila[-1].append(x)
        elif t[0] == '"':
            pila[-1].append(t[1:-1].replace('\\"', '"').replace('\\\\', '\\'))
        else:
            pila[-1].append(t)
    return pila[0][0]


def hijos(nodo, nombre):
    return [x for x in nodo if isinstance(x, list) and x and x[0] == nombre]


def hijo(nodo, nombre, otro=None):
    r = hijos(nodo, nombre)
    return r[0] if r else otro


def redes_del_esquema(esquema, carpeta_temporal):
    """{(pieza, pata): red} y {pieza: (huella, valor)} segun el propio KiCad"""
    sal = os.path.join(carpeta_temporal, os.path.splitext(os.path.basename(esquema))[0] + '.net')
    cli('sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', sal, esquema)
    t = leer(open(sal, encoding='utf-8').read())
    os.remove(sal)
    redes, piezas = {}, {}
    for c in hijos(hijo(t, 'components'), 'comp'):
        piezas[hijo(c, 'ref')[1]] = (hijo(c, 'footprint', ['', ''])[1], hijo(c, 'value')[1])
    for r in hijos(hijo(t, 'nets'), 'net'):
        for nodo in hijos(r, 'node'):
            redes[(hijo(nodo, 'ref')[1], hijo(nodo, 'pin')[1])] = hijo(r, 'name')[1]
    return redes, piezas
