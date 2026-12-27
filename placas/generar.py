# -*- coding: utf-8 -*-
"""Rehace las tres placas del cuadro a partir de comun/medidas.json, los archivos para la fresadora y su guia. Tarda unos tres minutos.

Se corre con el Python que trae KiCad 10, y despues se controla con comprobar.py:
    & "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" placas\\generar.py
    & "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" placas\\comprobar.py
"""
import contextlib
import json
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, 'partes'))

import circuito
import esquema
import huellas
import kicad
import proyecto

PLACAS = ('principal', 'brazo', 'luces')
VERSION = {'principal': ('4', '2026-12-25'), 'brazo': ('2', '2026-12-25'), 'luces': ('1', '2026-12-25')}      # version y fecha. El cobre dice "GRAY v4"
# las planchas virgenes de 100 x 150. Vistas desde el cobre: esquina de abajo a la izquierda y giro de cada placa
VIRGENES = ({'principal': ((0, 0), 0), 'brazo': ((13, 53.5), 90)}, {'luces': ((0, 0), 90)})


def medidas():
    return json.load(open(os.path.join(AQUI, '..', 'comun', 'medidas.json'), encoding='utf-8'))


def ruta(nombre, ext):
    return os.path.join(AQUI, nombre, nombre + ext)


def biblioteca(M, sims):
    """piezas propias: huellas y simbolos"""
    import placa
    h = huellas.crear(M)
    for ref, nombre, descr, a_kicad in (('J3', 'Cables_brazo', 'Dos cables al brazo. Pad cuadrado = positivo', placa.KICAD_PRINCIPAL),
                                        ('P1', 'Puente_alambre', 'Puente de alambre del lado de las piezas', placa.KICAD_PRINCIPAL),
                                        ('J11', 'Cables_placa', 'Dos cables a la placa principal. Pad cuadrado = positivo', placa.KICAD_BRAZO)):
        h[nombre] = huellas.cables(nombre, descr, circuito.CABLES[ref], a_kicad, ref == 'P1')
    for nombre, descr, a_kicad, mecha in (('Patitas_luces', 'Cinco patitas a la placa de luces', placa.KICAD_PRINCIPAL, 1.0),
                                          ('Patitas_placa', 'Cinco patitas a la placa principal', placa.KICAD_LUCES, 0.8)):
        h[nombre] = huellas.cables(nombre, descr + '. Pad cuadrado = 5 V', circuito.PATITAS, a_kicad, mecha=mecha)
    lib = os.path.join(AQUI, 'lib')
    huellas.guardar(h, os.path.join(lib, 'cuadro.pretty'))
    esquema.escribir_biblioteca(sims, os.path.join(lib, 'cuadro.kicad_sym'))


def controlar(lista, redes, piezas):
    """el esquema dibujado tiene que decir lo mismo que partes/circuito.py"""
    mal = ['falta ' + r for r in lista if r not in piezas] + ['sobra ' + r for r in piezas if r not in lista]
    for ref, (huella, valor, patas) in lista.items():
        if piezas.get(ref) != ('%s:%s' % (huellas.LIB, huella), valor):
            mal.append('%s es %s' % (ref, piezas.get(ref)))
        for pata, red in patas.items():
            r = redes.get((ref, str(pata)), '')
            if (red is None and not r.startswith('unconnected-')) or (red is not None and r.lstrip('/') != red):
                mal.append('%s pata %s: %s en vez de %s' % (ref, pata, r, red))
    if mal:
        raise SystemExit('El esquema no coincide con circuito.py:\n  ' + '\n  '.join(mal))


def una_placa(nombre):
    """esquema -> lista de conexiones de KiCad -> placa: asi el esquema y la placa no pueden decir cosas distintas"""
    import placa
    M, sims = medidas(), esquema.simbolos(kicad.SIMBOLOS)
    lista, titulo, hoja, armar = {
        'principal': lambda: (circuito.PRINCIPAL, 'placa principal', esquema.hoja_principal(sims, circuito.PRINCIPAL), lambda **d: placa.principal(M, **d)),
        'brazo': lambda: (circuito.BRAZO, 'placa del brazo', esquema.hoja_brazo(sims, circuito.BRAZO, circuito.RAMAS), lambda **d: placa.brazo(M, circuito.RAMAS, **d)),
        'luces': lambda: (circuito.LUCES, 'placa de las luces', esquema.hoja_luces(sims, circuito.LUCES), lambda **d: placa.luces(M, **d))}[nombre]()
    version, fecha = VERSION[nombre]
    carpeta = os.path.join(AQUI, nombre)
    os.makedirs(carpeta, exist_ok=True)
    proyecto.escribir(carpeta, nombre, circuito.POTENCIA)
    hoja.escribir(ruta(nombre, '.kicad_sch'), fecha, version)
    redes, piezas = kicad.redes_del_esquema(ruta(nombre, '.kicad_sch'), tempfile.gettempdir())
    controlar(lista, redes, piezas)
    p = armar(archivo=ruta(nombre, '.kicad_pcb'), titulo='Cuadro Código Gray: ' + titulo, fecha=fecha, rev=version,
              biblioteca=os.path.join(AQUI, 'lib', 'cuadro.pretty'), circuito=lista, redes=redes, hoja=hoja)
    faltan = set(lista) - set(p.fp)
    if faltan:
        raise SystemExit('%s: faltan ubicar %s' % (nombre, sorted(faltan)))
    p.guardar()
    proyecto.escribir(carpeta, nombre, circuito.POTENCIA)                 # pcbnew pisa el proyecto con sus valores


@contextlib.contextmanager
def callado():
    """KiCad llena la pantalla de avisos que no importan: se muestran solo si algo falla"""
    sys.stdout.flush()
    sys.stderr.flush()
    with tempfile.TemporaryFile() as f:
        viejos = [os.dup(1), os.dup(2)]
        os.dup2(f.fileno(), 1)
        os.dup2(f.fileno(), 2)
        try:
            yield
        except BaseException:
            sys.stdout.flush()
            f.seek(0)
            os.write(viejos[1], f.read())
            raise
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            for i, v in enumerate(viejos):
                os.dup2(v, i + 1)
                os.close(v)


def archivos_finales():
    """lo que se imprime y lo que se fresa"""
    pdf = os.path.join(AQUI, 'pdf')
    os.makedirs(pdf, exist_ok=True)
    esq = [subprocess.Popen([kicad.CLI, 'sch', 'export', 'pdf', '-o', os.path.join(pdf, 'esquema-%s.pdf' % n), ruta(n, '.kicad_sch')],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for n in PLACAS]
    with callado():
        import fresado
        import papel
        pcb = {n: ruta(n, '.kicad_pcb') for n in PLACAS}
        for k, v in enumerate(VIRGENES, 1):
            fresado.juego(os.path.join(AQUI, 'gerber', 'virgen-%d-%s' % (k, '-y-'.join(v))), [(n, pcb[n]) + v[n] for n in v])
        papel.cobre(pcb, os.path.join(pdf, 'cobre-1a1.pdf'))
        papel.componentes(pcb, os.path.join(pdf, 'piezas-1a1.pdf'))
    import cam
    import guia
    fresar = os.path.join(AQUI, 'fresar')
    cam.todo(fresar, pcb, VIRGENES)
    guia.hacer(fresar, os.path.join(pdf, 'guia-fresado.pdf'), os.path.join(AQUI, 'FRESADO.md'), pcb, VIRGENES)
    if any(p.wait() for p in esq):
        raise SystemExit('No se pudo hacer el PDF de un esquema')


def main():
    if sys.argv[1:]:
        return una_placa(sys.argv[1])
    biblioteca(medidas(), esquema.simbolos(kicad.SIMBOLOS))
    hijos = [subprocess.Popen([sys.executable, os.path.abspath(__file__), n]) for n in PLACAS]
    if any([h.wait() for h in hijos]):
        raise SystemExit('Algo fallo: mirar los mensajes de arriba')
    archivos_finales()
    for n in PLACAS:                                                      # preferencias de ventana de KiCad: no hacen falta
        if os.path.exists(ruta(n, '.kicad_prl')):
            os.remove(ruta(n, '.kicad_prl'))
    print('Listo. Ahora: comprobar.py')


if __name__ == '__main__':
    main()
