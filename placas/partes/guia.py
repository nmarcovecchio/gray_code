# -*- coding: utf-8 -*-
"""La guia de fresado, en texto (FRESADO.md) y en PDF con dibujos. Es un solo texto: el PDF sale del .md.

    guia.hacer(carpeta, pdf, md)      carpeta = donde estan los .nc que escribio cam.todo()

Tiempos, medidas, cantidades, nombres de piezas y dibujos salen de los .nc y de las placas de KiCad: si cambia una placa, se
corre de nuevo y listo.
"""
import copy
import math
import os
import re
import shutil
import subprocess
import tempfile
import time

import cam
import guia_figuras as fig
import guia_montaje as mon
from guia_figuras import corto, cuantas
from guia_montaje import enumerar, lista

TITULO = 'Fresado de las placas del cuadro en la Genmitsu 3018-PROVer V2'
PIE = 'Cuadro código Gray: guía de fresado'
Z = 0.12                                                              # la profundidad mas comun: de esos archivos salen los tiempos y los dibujos
PUNTO = 6.0                                                           # segundos que lleva cada punto del mapa de alturas
NAVEGADORES = [r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
               r'C:\Program Files\Google\Chrome\Application\chrome.exe']
LETRAS = {1: 'una', 2: 'dos', 3: 'tres', 4: 'cuatro', 5: 'cinco', 6: 'seis'}


class Datos:
    """todo lo que se cuenta en la guia"""

    def __init__(self, carpeta, placas=None, juntas=None):
        ts = [fig.Trabajo(carpeta, t, Z) for t in cam.trabajos(placas, juntas)]
        self.carpeta = carpeta
        self.ts, self.sueltos = [t for t in ts if t.t['virgen']], [t for t in ts if not t.t['virgen']]
        self.placas = [mon.Placa(n, archivo) for t in self.ts for n, archivo, _, _ in t.t['lista']]
        self.dos = len(self.ts) > 1
        self.paso = min(cam.separacion(cam.Juego([p]).redes) for t in self.ts for p in t.t['lista'])
        self.figuras = {}

    def cada(self, dato, igual=True):
        """un dato de cada virgen: solo, si hay una o son todos iguales; si no, "90 en la virgen 1 y 30 en la virgen 2" """
        v = [dato(t) for t in self.ts]
        if len(v) == 1 or igual and len(set(v)) == 1:
            return v[0]
        return enumerar(['%s en la virgen %d' % (q, t.t['virgen']) for q, t in zip(v, self.ts)])

    def ref(self, regla):
        """los nombres de las piezas que cumplen una regla: `J5`"""
        return lista([z.ref for p in self.placas for z in p.buscar(regla)])


def corta(n):
    """la principal, la del brazo, la de luces"""
    return 'la ' + re.sub('^placa ', '', cam.nombre_placa(n))


def nombres(t, f=corta):
    return enumerar([f(n) for n, *_ in t.t['lista']])


def mayus(t):
    return t[:1].upper() + t[1:]


def tiempo(m):
    return junto(cam.reloj(math.ceil(m)))


def junto(t):
    """para que no se corte en dos renglones"""
    return t.replace(' ', '\u00a0')


def tabla(titulos, filas):
    return '\n'.join('| ' + ' | '.join(f) + ' |' for f in [titulos, ['---'] * len(titulos)] + [list(map(str, f)) for f in filas]) + '\n'


# ------------------------------------------------------------------ el texto
def tapa(s):
    n = len(s.placas)
    s.figuras['tapa'] = fig.tapa(s.ts, ['%s%s' % ('Virgen %d: ' % t.t['virgen'] if s.dos else '', nombres(t)) for t in s.ts], 150 if s.dos else 90)
    ranuras = sum(len(t.ranuras) for t in s.ts)
    par = [t for t in s.ts if len(t.t['lista']) > 1]
    nuevo = ['%s van juntas %s' % (nombres(par[0]), 'en la virgen %d' % par[0].t['virgen'] if s.dos else 'en la misma virgen')] if par else []
    if ranuras:
        nuevo.append('la ficha de 5 V lleva %s agujeros alargados, que salen solos con la fresa de 1,0' % LETRAS[ranuras])
    return '''# %s

Para las **%s placas del cuadro código Gray**: %s. Van en %s de 100 × 150 mm, con **cobre de un solo lado**. Los archivos ya vienen hechos, en la carpeta `placas/fresar/`: no hace falta ningún programa más que Candle.

<!-- fig tapa | %s, con el cobre para arriba. -->

Es una sola cara: no hay nada que dar vuelta ni espejar. %s

> **Cómo leer esta guía.** Los archivos ya están hechos y controlados: se mandan en el orden de las tablas. Los dibujos salen de esos mismos archivos y muestran la placa como se ve en la máquina; no son capturas de Candle. El recuadro celeste dice qué fresa va y qué archivo se manda. El amarillo, lo que no hay que pasar por alto.

<!-- pagina -->
''' % (TITULO, LETRAS.get(n, n), enumerar(['%s (v%s)' % (corta(p['nombre']), p['version']) for t in s.ts for p in t.j.placas]), 'dos vírgenes' if len(s.ts) == 2 else 'una virgen' if len(s.ts) == 1 else '%d vírgenes' % len(s.ts),
       'Las vírgenes como quedan en la máquina' if s.dos else 'La virgen como queda en la máquina',
       'Para tener en cuenta: %s.' % enumerar(nuevo) if nuevo else '')


def _partes(fs):
    """`1_aislacion_Z0,12_1de2.nc` y `2de2`"""
    fs = ['`%s`' % f for f in fs]
    return fs[0] if len(fs) == 1 else fs[0] + (' y ' if len(fs) == 2 else ' … ') + '`%s`' % re.search(r'(\d+de\d+)', fs[-1]).group(1)


def tabla_archivos(t):
    f = []
    a = t.archivos('1_aislacion_' + cam.zeta(Z))
    f.append((_partes(a), 'punta en V', 'surcos alrededor de cada pista' + (', en %d partes' % len(a) if len(a) > 1 else ''), '**sí**', tiempo(t.tarda('1_'))))
    for a in t.archivos('2_limpieza_' + cam.zeta(Z)):
        f.append(('`%s`' % a, 'azul 1,0', 'saca el cobre alrededor de los tornillos', '**sí**', tiempo(t.tarda('2_'))))
    for a in [a for a in t.nombres if '_mecha_' in a]:
        d = a.split('_')[-1][:-3]
        f.append(('`%s`' % a, 'azul ' + d, t.cuenta(d), 'no', tiempo(t.nc[a].minutos)))
    for a in t.archivos('5_'):
        f.append(('`%s`' % a, 'azul 2,0', cuantas(len(t.tornillos), 'agujero') + ' de tornillo', 'no', tiempo(t.nc[a].minutos)))
    n = len(t.j.placas)
    f.append(('`6_contorno.nc`', 'azul 2,0', 'corta %s y deja 4 pestañas%s' % ('las %s placas' % LETRAS[n] if n > 1 else 'la placa', ' en cada una' if n > 1 else ''), 'no', tiempo(t.contorno.minutos)))
    return tabla(['Archivo', 'Fresa', 'Qué hace', 'Mapa de alturas', 'Tiempo'], f)


def resumen(s):
    r = ['''## Resumen

1. **Imprimir las placas en papel a tamaño real** y apoyarles las piezas de verdad.
2. **Prueba de profundidad** en un recorte: dice qué archivos usar. Se hace una sola vez.
3. **Pegar la virgen**, poner los ceros y hacer el mapa de alturas.
4. **Surcos** con la punta en V y **limpieza** con la azul 1,0.
5. **Agujeros** con la 1,0 y la 0,8. **Tornillos y contorno** con la 2,0.
''' + ('6. **Lo mismo con la virgen 2**, con sus propios ceros y su mapa de alturas.\n' if s.dos else '')]
    prueba = [os.path.join(s.carpeta, '0_prueba', f) for f in sorted(os.listdir(os.path.join(s.carpeta, '0_prueba')))]
    r.append('### Primero, la prueba de profundidad: carpeta `0_prueba/`\n')
    r.append(tabla(['Archivo', 'Fresa', 'Qué hace', 'Mapa de alturas', 'Tiempo'], [(
        '`%s` … `%s`' % (os.path.basename(prueba[0]), os.path.basename(prueba[-1])), 'punta en V', '%s cuadritos en un recorte' % LETRAS[len(prueba)], 'no', tiempo(sum(fig.Nc(p).minutos for p in prueba)))]))
    for t in s.ts:
        r.append('### %s: carpeta `%s/`\n' % (('Virgen %d, %s' % (t.t['virgen'], nombres(t))) if s.dos else 'La virgen, %s' % nombres(t), t.t['carpeta']))
        r.append(tabla_archivos(t))
    surcos = lambda z: sum(q.minutos for t in s.ts for f, q in t.nc.items() if f.startswith('1_aislacion_' + cam.zeta(z)))
    otras = {z: surcos(z) - surcos(Z) for z in cam.HONDO if z != Z}
    mas = ['con `%s` los surcos tardan %s %s' % (cam.zeta(z), tiempo(abs(m)), 'más' if m > 0 else 'menos') for z, m in otras.items() if abs(m) > 5]
    mas += ['con %s, casi lo mismo' % ('las otras Z' if mas else 'cualquier otra Z')] * (len(mas) < len(otras))
    maquina, puntos = s.cada(lambda t: tiempo(t.tarda())), [fig.grilla(t) for t in s.ts]
    r.append('Los tiempos son con `%s`, lo más común, al 100 %% de avance: **%s**, más los cambios de fresa y el mapa de alturas (unos %s). %s. Cada archivo dice su tiempo en la segunda línea.\n' % (
        cam.zeta(Z), maquina, enumerar([str(int(math.ceil(q[2] * q[3] * PUNTO / 60))) for q in puntos]) + ' minutos', mayus('; '.join(mas))))
    r.append('''> **Tres cosas que no se tocan.** El **cero X Y** se pone una sola vez por virgen y no se cambia hasta el final. **La virgen no se despega** hasta haber cortado el contorno. Y se usa **una sola Z**, la que dio la prueba, en los surcos y en la limpieza.

<!-- pagina -->
''')
    return '\n'.join(r)


def antes(s):
    ficha, nano, resto = s.ref(r'ficha'), s.ref(r'nano'), [('la pantalla', s.ref(r'zocalo_oled|pantalla.*oled')), ('los botones', s.ref(r'^SW')), ('el conector del motor', s.ref(r'xh'))]
    resto[1:1] = [('el %s' % mon.valor(z), '`%s`' % z.ref) for p in s.placas for z in p.buscar(r'soldado sin zocalo')]
    varian = enumerar(['%s (%s)' % (n, r) for n, r in (('la ficha de 5 V', ficha), ('el Nano', nano)) if r])
    resto = enumerar(['%s (%s)' % (n, r) for n, r in resto if r])
    return '''## 1. Antes de fresar

- **Imprimí `placas/pdf/piezas-1a1.pdf` y `placas/pdf/cobre-1a1.pdf` al 100 %%** (sin «ajustar a la página») y medí la regla dibujada: tiene que dar 50 mm justos.
- **Apoyá las piezas de verdad sobre el papel de las piezas**: cada pata tiene que caer en su círculo. %s
- Es lo último que se corrige gratis. Si algo no coincide, no freses: primero hay que corregir la placa.
''' % (('Lo que más cambia de una marca a otra: **%s**. ' % varian if varian else '') + ('Después, %s.' % resto if resto else ''))


def materiales(s):
    n = len(s.ts)
    t = s.ts[0]
    libre = cam.VIRGEN[1] - t.t['cero'][1] - t.h - cam.GRANDE
    s.figuras['fresas'] = fig.fresas([('v', 'punta en V\n0,1 mm y 30°', 'prueba, mapa\ny surcos')] + [(d, 'azul\n%s mm' % cam.coma(d, 1), u) for d, u in (
        (1.0, 'limpieza y\nagujeros 1,0'), (0.8, 'agujeros\n0,8'), (2.0, 'tornillos y\ncontorno'))])
    recorte = 'La prueba de profundidad.' + (' Si no tenés, sirve la franja libre de arriba de la virgen%s, del centro a la derecha: cero en X %d, Y %d desde la esquina de abajo a la izquierda. La otra mitad queda por si hay que repetir la del brazo' % (
        ' 1' if s.dos else '', cam.VIRGEN[0] - 50, math.ceil(cam.VIRGEN[1] - libre)) if libre > 30 else '')
    return '''## 2. Qué hace falta

%s
<!-- fig fresas | Las fresas en el orden en que se usan. Son dibujos: el color y la forma son los de cada una. -->

- **La punta en V termina en punta; la azul 0,8 termina plana.** Los surcos van siempre con la punta en V.
- La 0,8 y la 1,0 se ven casi iguales: ante la duda, medí la parte que corta con el calibre.
- Todas entran en la misma pinza ER11 (vástago de 1/8"). Que asomen unos 20 mm.

<!-- pagina -->
''' % tabla(['Qué', 'Para qué'], [
        ('%s de **una cara**, FR-4 o FR-1, cobre de 35 µm, de 100 × 150 mm y 1,5 o 1,6 mm de espesor' % ('%s vírgenes' % LETRAS[n].capitalize() if n > 1 else 'Virgen'), enumerar(['una para %s' % nombres(t) for t in s.ts]).capitalize() if n > 1 else 'Entran %s' % nombres(t)),
        ('Recorte de 60 × 25 mm o más', recorte),
        ('Kit Genmitsu MC40A', 'Azules de 1,0 / 0,8 / 2,0 mm. Las doradas son el repuesto. Mechas comunes no: la de 1,0 también corta de costado'),
        ('%d o %d puntas en V de 30° y 0,1 mm' % (n + 1, n + 2), 'Una por virgen y alguna de más: es lo que más se gasta'),
        ('Base de MDF plana', 'Bien agarrada a la mesa. El contorno la marca apenas, 0,2 mm'),
        ('Cinta bifaz fina, alcohol isopropílico, esponja abrasiva fina, trincheta, espátula de plástico, tester, calibre, lupa, cinta de aluminio o de cobre', 'Pegar, limpiar, medir, revisar y sondear'),
        ('**Anteojos de protección**, barbijo y aspiradora', 'Una fresa que se rompe salta en pedazos, y el polvo de FR-4 es fibra de vidrio')])


def maquina(s):
    return '''## 3. La máquina, antes de empezar

**Si la usaste con el láser, pasala a fresadora.** Desenchufá el láser, enchufá el motor en la salida del husillo y mandá en la consola de Candle, una línea por vez y **sin fresa puesta**:

%s
- **Sacá la pinza de la sonda de la fresa antes de mandar cualquier archivo**: todos prenden el husillo al arrancar.
- **Cada archivo nuevo, una vez en modo *Check*** (botón *Check*, o `$C` en la consola; otra vez `$C` para salir): GRBL lo lee entero sin moverse y avisa si algo no le gusta.
- **La parada de emergencia, a mano.** No dejes la máquina sola. Las fresas se tocan solo con el husillo parado.
- **Un archivo no se retoma desde la mitad**: si algo se corta, se repite entero. Por eso los surcos vienen en partes de una hora o menos.

### La punta en V, lo que más se gasta

- Que asome poco, y con la pinza bien limpia. Antes de cortar, prendé el husillo y mirá la punta: si dibuja un circulito en vez de un punto, sacala y volvé a ponerla.
- Mandá los archivos al 100 %%. Más lento no la cuida: en FR-4 el filo se gasta por roce. Si querés acortar, hasta 130 %% como mucho.
- Cada media hora mirá con la lupa lo último que cortó. Si el surco es más ancho que al principio, tiene rebaba o cambió el sonido, poné otra.

<!-- pagina -->
''' % tabla(['Mandar', 'Qué hace y qué tenés que ver'], [
        ('`$$`', 'Muestra la configuración. **Sacale una foto antes de cambiar nada**'),
        ('`$32=0`', '**Apaga el modo láser.** Con `$32=1` el husillo se apaga en cada movimiento rápido y la fresa se rompe'),
        ('`$30=10000`', 'Máximo del husillo. Los archivos piden `S10000`, que así es «a fondo»'),
        ('`$31=0` y `$13=0`', 'Mínimo del husillo, y posiciones en milímetros'),
        ('`$$`', 'Confirmá que quedaron los cuatro valores'),
        ('`M3 S10000`', 'El husillo gira a fondo'),
        ('`M3 S5000`', 'Tiene que bajar de vueltas: se escucha'),
        ('`M5`', 'Se detiene. Para volver al láser: `$32=1` y el `$30` de la foto')])


def prueba(s):
    s.figuras['prueba'] = fig.prueba(s.carpeta)
    return '''## 4. Prueba de profundidad

<!-- fresa v | **Fresa: punta en V.** En un recorte, con su propio cero. Carpeta `0_prueba/`, sin mapa de alturas. -->

1. Pegá el recorte con bifaz. Homing. Llevá la punta a la esquina de abajo a la izquierda del recorte y poné ahí el **cero X Y** (solo para esta prueba).
2. **Cero Z** con la sonda: la pinza en la punta, la plaquita sobre el cobre y el botón *Z-probe*. Sacá la pinza y la plaquita.
3. Mandá los cuatro archivos, uno tras otro y sin tocar el cero.
4. Con el tester, en cada grupo: **A contra el cobre de afuera, y B contra C.** Con la lupa, B y C enteros. El primero, de izquierda a derecha, que no suena en ninguna de las dos dice qué archivos usar:

%s
Si no abrió ninguno, revisá el cero Z y la punta, y repetí. No sigas con la placa.

<!-- fig prueba | Los cuatro grupos de la prueba. Entre B y C hay %s mm, el paso más fino de las placas. -->

<!-- pagina -->
''' % (tabla(['El primero que abrió', 'Archivos para la placa'], [('%d, a −%s' % (k + 1, cam.coma(p)), 'los que dicen `%s`%s' % (cam.zeta(h), ' (lo más común)' if h == Z else '')) for k, (p, h) in enumerate(zip(cam.PRUEBA, cam.HONDO))]), corto(s.paso))


def ceros(s):
    s.figuras['ceros'] = fig.ceros(s.ts, 150 if s.dos else 100)
    cerca = lambda v: junto(corto(round(v, 1)))
    esquinas = '; '.join('%s(%s;~0), (%s;~%s) y (0;~%s)' % ('en la virgen %d, ' % t.t['virgen'] if s.dos else '', cerca(t.w), cerca(t.w), cerca(t.h), cerca(t.h)) for t in s.ts).replace('~', '\u00a0')
    punto = [fig.punto_z(t) for t in s.ts]
    donde = 'a %s mm del cero en X y a %s en Y' % tuple(map(corto, punto[0])) if len(set(punto)) == 1 else \
        'contando desde el cero X Y, ' + '; '.join('%s mm en X y %s en Y en la virgen %d' % (corto(p[0]), corto(p[1]), t.t['virgen']) for p, t in zip(punto, s.ts))
    return '''## 5. Pegar la virgen y poner los ceros

<!-- fresa v | **Fresa: punta en V.** La misma para los ceros, el mapa de alturas y los surcos. -->

1. Agarrá el MDF a la mesa y no lo muevas más. Limpiá el cobre con alcohol.
2. Pegá la virgen con bifaz en toda la superficie, **con el cobre para arriba y el lado de 150 mm de adelante hacia atrás**. Apretá bien: no puede moverse ni vibrar. Que quede derecha: en todo el largo se puede torcer 1 mm como mucho.
3. Homing. Llevá la punta a la esquina de abajo a la izquierda de la virgen, **%s mm hacia adentro en X y %s mm en Y**, y poné ahí el **cero X Y**. **Anotá las coordenadas de máquina** que muestra Candle en ese punto: si se corta la luz, con esas dos se vuelve al mismo cero.
4. Con la punta en el aire, andá a las otras tres esquinas: %s. Tienen que caer sobre el cobre, con margen.
5. **Cero Z** con la sonda, sobre el cobre, en el punto del dibujo: %s. Sacá la pinza y la plaquita. **Todos los ceros Z de esa virgen se hacen en ese mismo punto.**
6. **La primera vez, probalo en el aire:** subí 5 mm, poné ahí el cero Z, mandá la primera parte de los surcos y mirá los primeros minutos. Tiene que arrancar adentro de la virgen y no tocar nada. Frená y rehacé el cero Z con la sonda.
7. Hacé el **mapa de alturas** (sección 7) y sacá la pinza y el cable.

<!-- fig ceros | En rojo, los dos ceros. En azul, las esquinas que se miran con la punta en el aire. -->

<!-- pagina -->
''' % (corto(s.ts[0].t['cero'][0]), corto(s.ts[0].t['cero'][1]), esquinas, donde)


def fresar(s):
    ranuras = sum(len(t.ranuras) for t in s.ts)
    a = '''## 6. Fresar

%s
### 6.1 Los surcos

<!-- fresa v | **Fresa: punta en V.** Archivos `1_aislacion_Z…`, los de la Z que dio la prueba, en orden y **con mapa de alturas**. -->

1. *Open* con la primera parte, tildá **Use heightmap** y mandala. En cada archivo que sigue, destildalo y volvé a tildarlo: así toma el archivo nuevo.
2. A los pocos minutos, y entre parte y parte, mirá el surco con la lupa. Si se ensancha o sale con rebaba, cambiá la punta y rehacé el cero Z en el punto de siempre. X, Y y el mapa siguen valiendo.

### 6.2 La limpieza

<!-- fresa 1.0 | **Fresa: azul 1,0.** Archivo `2_limpieza_Z…`, el de la misma Z y **con el mismo mapa de alturas**. -->

1. Cambiá la fresa, cero Z en el punto de siempre y mandalo. Saca el cobre donde apoya la cabeza de cada tornillo.
2. **Antes de agujerear**, compará con el dibujo y revisá con la lupa que no quede cobre cruzando un surco. Si quedó en pocos lugares, abrilo con la trincheta. Si es en muchos, repetí los surcos con la Z siguiente, sin mover nada: después ya no se puede.

Entre las pistas quedan islas sueltas de cobre. Es normal: no hay que sacarlas.

### 6.3 Los agujeros

<!-- fresa 1.0 | **Sigue la azul 1,0** con `3_mecha_1,0.nc`. Después, **azul 0,8** con `4_mecha_0,8.nc`. Los dos **sin** mapa de alturas. -->

1. **Destildá *Use heightmap***: de acá en adelante no va más.
2. Mandá `3_mecha_1,0.nc` sin cambiar la fresa.%s%s
3. Cambiá a la azul 0,8, cero Z y mandá `4_mecha_0,8.nc`. Baja más lento: es la más frágil.

### 6.4 Los tornillos y el contorno

<!-- fresa 2.0 | **Fresa: azul 2,0.** `5_agujeros_M3.nc` y después, sin cambiarla, `6_contorno.nc`. Los dos **sin** mapa de alturas. -->

1. Cambiá la fresa, cero Z y mandá los dos. El contorno va **al final de todo**: deja 4 pestañas en cada placa, que la sostienen.
2. Despegá la virgen de a poco con una espátula de plástico; con alcohol la cinta afloja. Cortá las pestañas con la trincheta, lijá los bordes y pasá la esponja abrasiva y alcohol. Las esquinas de adentro quedan redondeadas: es normal.
''' % ('Los pasos son los mismos para las dos vírgenes: cambian la carpeta y el mapa de alturas.\n' if s.dos else '',
       ' Al final hace los %s agujeros alargados de la ficha: va y viene, bajando de a poco.' % LETRAS[ranuras] if ranuras else '',
       ''.join(' La virgen %d no lleva este archivo.' % t.t['virgen'] for t in s.ts if not t.archivos('3_')))
    if s.dos:
        a += '''
### 6.5 La virgen 2

Sacá todo el pegamento del MDF, pegá la virgen nueva y repetí las secciones 5 y 6 con la carpeta `%s/`: **cero X Y, cero Z y mapa de alturas nuevos**. La prueba de profundidad no se repite. La punta en V, mejor nueva.
''' % s.ts[1].t['carpeta']
    a += '\n<!-- pagina -->\n'
    for t in s.ts:
        n, de = t.t['virgen'], 'Virgen %d: ' % t.t['virgen'] if s.dos else ''
        if t.w / t.h < 0.5:                                           # las angostas, los dos dibujos en la misma hoja
            s.figuras['queda%d' % n] = fig.al_lado(fig.queda(t, 96, 222), fig.agujeros(t, 64, 222), aire=6)
            a += '\n### %sasí tiene que quedar, y dónde baja cada fresa\n\n<!-- fig queda%d | Vista como está en la máquina. Marrón, el cobre que queda. Beige, lo que se saca. Blanco, los agujeros y el corte. En negro, las pestañas. -->\n\n<!-- pagina -->\n' % (de, n)
            continue
        s.figuras['queda%d' % n], s.figuras['agujeros%d' % n] = fig.queda(t).svg(), fig.agujeros(t).svg()
        a += '\n### %sasí tiene que quedar\n\n<!-- fig queda%d | Vista como está en la máquina. Marrón, el cobre que queda. Beige, lo que se saca. Blanco, los agujeros y el corte. -->\n\n<!-- pagina -->\n' % (de, n)
        a += '\n### %sdónde baja cada fresa\n\n<!-- fig agujeros%d | El número es el del archivo. En negro, las pestañas. -->\n\n<!-- pagina -->\n' % (de, n)
    return a


def mapa(s):
    s.figuras['mapa'] = fig.mapa(s.ts, 160 if s.dos else 100)
    g = [fig.grilla(t) for t in s.ts]
    fila = lambda campo, v, que: [campo] + ['**%s**' % q for q in v] + [que]
    t = tabla(['Campo'] + (['Virgen %d' % t.t['virgen'] for t in s.ts] if s.dos else ['Valor']) + ['Qué es'], [
        fila('*Border* X / Y / W / H', [junto('0 / 0 / %d / %d' % q[:2]) for q in g], 'Todo lo que se fresa. No uses *Auto*, que toma solo el archivo abierto'),
        fila('*Probe grid* X / Y', ['%d / %d' % q[2:] for q in g], 'Cantidad de puntos por lado, no milímetros: %s, uno cada 10 mm' % enumerar([str(q[2] * q[3]) for q in g])),
        ['*Zt*'] + ['1'] * len(g) + ['Altura a la que viaja entre puntos'],
        ['*Zb*'] + ['−1'] * len(g) + ['Hasta dónde baja buscando el cobre'],
        ['*Heightmap probing feed*'] + ['20'] * len(g) + ['En *Service → Settings → Heightmap*. Viene en 0, y con 0 no sondea']])
    return '''## 7. El mapa de alturas en Candle

La placa nunca queda perfectamente plana, y un par de décimas alcanzan para que la punta en V no llegue al cobre en un lado y corte de más en el otro. Candle toca el cobre en una grilla de puntos y después corrige cada movimiento. **Se hace uno por virgen**, con la punta en V puesta y los ceros hechos.

%s
<!-- fig mapa | La grilla de puntos, sobre el cobre todavía entero. -->

1. La pinza de la sonda va en la punta en V, y el cable de la plaquita, contra el cobre. Lo más cómodo: una tira angosta de cinta de aluminio que salga para un costado, con el cocodrilo mordiéndola afuera de la virgen. **Nada más alto que 1 mm en toda la zona de los puntos.**
2. *Open* con la primera parte de los surcos. En el panel *Heightmap*, **Create**, y cargá los valores.
3. Mano en la parada de emergencia y **Probe**. El husillo no gira. **Mirá el primer punto**: si la punta toca el cobre y sigue bajando, pará y revisá la pinza y el cable.
4. Al terminar, guardá el mapa (*File → Save as…*), salí de *Edit* y **sacá la pinza y el cable**.
5. En los surcos y en la limpieza: *Open*, tildá **Use heightmap** y mandá. En todo lo demás, destildado.

<!-- pagina -->
''' % t


def problemas(s):
    return '''## 8. Si algo sale mal

%s''' % tabla(['Qué pasó', 'Qué hacer'], [
        ('Se cortó la luz o Candle perdió el cero', 'Homing, andá a las coordenadas de máquina anotadas y poné ahí el cero X Y. Cero Z con la sonda. Después, repetí entero el archivo que quedó por la mitad'),
        ('Se rompió o se gastó la punta en V', 'Otra del pack, cero Z en el punto de siempre y repetí esa parte. El mapa sigue valiendo'),
        ('Queda cobre sin cortar', 'Si es poco, trincheta: dos cortes y sacás la tirita. Si es mucho, repetí los surcos con la Z siguiente, sin mover la virgen y con el mismo mapa'),
        ('Los surcos salen anchos o con rebaba', 'La punta está gastada o baila en la pinza. Limpiá la pinza y ponela de nuevo; si sigue, cambiala'),
        ('El mapa de alturas para con una alarma', 'Un punto no hizo contacto. Limpiá el cobre con alcohol, revisá la cinta y el cocodrilo, y empezá el mapa de nuevo'),
        ('La vista previa de Candle muestra los textos al revés', 'Ese archivo no es de esta carpeta, o alguien lo espejó: usá los de `fresar/` como vienen'),
        ('Se rompe la azul 0,8', 'Sigue la dorada 0,8: cero Z y repetí `4_mecha_0,8.nc` entero, que pasa por los agujeros ya hechos sin problema'),
        ('Se despegó la virgen', 'Si se movió, lo que falta ya no cae en su lugar. Si las placas ya estaban agujereadas, cortá el contorno a mano; si no, a otra virgen')])


def otra(t):
    """la misma placa otra vez, al lado de la primera en la misma virgen. None si no entra"""
    (x, y), (vw, vh) = t.t['cero'], cam.VIRGEN
    x2 = 5.0 * math.ceil((x + t.w + 2 * cam.GRANDE + cam.ORILLA) / 5)
    if x2 + t.w + cam.GRANDE + cam.ORILLA > vw:
        return None
    r = copy.copy(t)
    r.t = dict(t.t, virgen=None, cero=(x2, y), libre=(x + t.w + cam.GRANDE - x2, -y, vw - x2, vh - y))
    return r


def rehacer(s):
    solas = [t for t in s.ts if len(t.t['lista']) == 1]
    lista_ = s.sueltos + [q for q in map(otra, solas) if q]
    if not lista_:
        return '\n'
    s.figuras['sueltos'] = fig.ceros(lista_, 55 * len(lista_) + 10)
    f = []
    for t in lista_:
        (x, y), libre = t.t['cero'], t.t['libre']
        donde = 'virgen %d, la franja de arriba' % s.ts[0].t['virgen'] if libre[1] > 0.1 - y else 'la misma, al costado' if libre[0] > 0.1 - x else 'nueva'
        w, h, nx, ny = fig.grilla(t)
        f.append((corta(t.t['lista'][0][0]).capitalize(), '`%s/`' % t.t['carpeta'], donde if s.dos else donde.replace('virgen 1, la', 'la'), junto('%s y %s mm' % tuple(map(corto, t.t['cero']))), junto('0 / 0 / %d / %d' % (w, h)) + ' y ' + junto('%d / %d' % (nx, ny)), tiempo(t.tarda())))
    sobra = [corta(t.t['lista'][0][0]) for t in lista_ if t.t['libre'][1] > 0.1 - t.t['cero'][1] or t.t['libre'][0] > 0.1 - t.t['cero'][0]]
    return '''
## 9. Rehacer una sola placa

Si una sale mal, no hace falta repetir las demás. Los archivos y el orden son los mismos. Cada una lleva su propio cero X Y y su propio mapa de alturas:

%s%s
<!-- fig sueltos | El cero X Y de cada una. El cero Z, contado desde ahí: %s. -->

<!-- pagina -->
''' % (tabla(['Placa', 'Carpeta', 'Virgen', 'Cero X Y', 'Mapa: *Border* y *Probe grid*', 'Tiempo'], f),
       '\n%s %s en lo que sobró de la virgen. El cero se mide igual: desde la esquina de abajo a la izquierda de la virgen entera.%s\n' % (
           mayus(enumerar(sobra)), 'entran' if len(sobra) > 1 else 'entra', ''.join(
               ' En la virgen %d hay lugar de sobra para hacer otra vez %s, al lado de la primera: van los mismos archivos y solo se corre el cero.' % (t.t['virgen'], nombres(t)) for t in solas if otra(t))) if sobra else '',
       '; '.join(junto('%s y %s mm' % tuple(map(corto, fig.punto_z(t)))) + ' en ' + nombres(t) for t in lista_))


def _no_suena(p):
    """lo que no tiene que estar unido, de una placa"""
    r, v = [], mon.vecinas(p)
    dos = [z for z in p.piezas if not z.atras and {'+5V', 'GND'} <= {q.red for q in z.patas}]
    z = next((z for k in (r'ficha', r'electrol', r'^C\d', r'cable') for z in dos if z.es(k) and len(z.patas) < 5), None)
    if z:
        n = {q.red: q for q in z.patas}
        que = ' (el centro y el borde de la ficha)' if z.es('ficha') else ''
        r.append('**5 V y GND**: las patas %s y %s de `%s`%s' % (n['+5V'].numero, n['GND'].numero, z.ref, que))
    else:
        r += ['Los dos cables: las patas de `%s`' % z.ref for z in p.buscar('cable') if len([q for q in z.patas if q.cobre]) == 2]
    muchas, pocas = [z for z in v if len(z.patas) > 2], [z for z in v if len(z.patas) == 2]
    if muchas:
        r.append('Cada pata y la de al lado, en %s' % enumerar(['`%s`%s' % (z.ref, ' (%s)' % mon.valor(z) if re.match(r'U|RN', z.ref) else '') for z in muchas]))
    if pocas:
        r.append('Las dos patas de %s' % lista([z.ref for z in pocas]).replace('` a `', '` a `'))
    return r


def _si_suena(p):
    """lo que tiene que estar unido: 5 V, GND y las otras pistas largas que van a un cable"""
    r = []
    for t in sorted(p.tramos, key=lambda t: -len(t)):
        red = {q.red for _, q in t}.pop()
        cable = any(z.es('cable') for z, _ in t)
        if len(t) > 2 and (red in ('+5V', 'GND') or cable and len(t) > 3 or len(t) > 6):
            r.append((mon.nombre_red(red).replace('5V', '5 V'), mon.patas(t)))
    return r


def soldar(s):
    t = '''## 10. Antes de soldar

1. Recorré los surcos con la lupa, contra el dibujo.
2. Si algún agujero quedó tapado de cobre o de viruta, limpialo con la misma fresa, a mano.
3. Con el tester en continuidad, **nada de esto tiene que sonar**. Los nombres están en el mapa de montaje, al final%s:

''' % ' del PDF'
    t += tabla(['Placa', 'Entre'], [(corta(p.nombre).capitalize() if k == 0 else '', q) for p in s.placas for k, q in enumerate(_no_suena(p))])
    t += '\n4. Y **esto sí tiene que sonar**, todas entre sí:\n\n'
    t += tabla(['Placa', 'Pista', 'Patas'], [((corta(p.nombre).capitalize() if k == 0 else ''),) + q for p in s.placas for k, q in enumerate(_si_suena(p))])
    for p in s.placas:
        pp = [z for z in p.buscar(r'^P\d') if len({q.red for q in z.patas}) == 1 and len(z.patas) == 2]
        if pp:
            de = [z for z in pp if z.patas[0].red == '+5V']
            t += '\nEn %s, los dos agujeros de %s **no suenan entre sí hasta soldar el alambre**: es normal.%s Con el alambre puesto tienen que sonar.\n' % (
                corta(p.nombre), 'cada puente (%s)' % lista([z.ref for z in pp]) if len(pp) > 1 else '`%s`, el puente,' % pp[0].ref,
                ' Por eso, los 5 V de la ficha y los del Nano tampoco.' if de and p.buscar('ficha') else '')
    t += '''
<!-- pagina -->

## 11. En qué orden soldar

Lo más bajo primero y lo más alto al final. **Pad cuadrado = pata larga, positivo o pata 1.** Lo que hay que cuidar en cada pieza y las pruebas están en [README.md](README.md), y cómo se arma todo, en [ARMADO.md](../ARMADO.md).

'''
    for p in s.placas:
        f = mon.para_soldar(p)
        t += '### %s\n\n' % corta(p.nombre).capitalize()
        t += tabla(['', 'Pieza', 'Valor', 'Qué es'], [(k, r, v, q) for k, (r, v, q) in enumerate(f, 1)])
        if mon.al_armar(p):
            t += '\n**Al armar, no ahora:** %s.\n' % '; '.join('`%s`, porque %s' % (r, q) for r, _, q in mon.al_armar(p))
        if mon.apoyadas(p):
            t += '\n**%s, bien apoyadas contra la placa**: por arriba pasa el borde de la de luces.\n' % lista(mon.apoyadas(p))
        gotas = p.buscar(r'puente_5v|puente de soldadura')
        if gotas:
            g = {z.ref: re.search(r'PIN (\d)', z.valor).group(1) for z in gotas if re.search(r'PIN (\d)', z.valor)}
            t += '\n**Las dos gotas de estaño de la pantalla**, del lado del cobre, según el orden de los pines que diga tu módulo:\n\n'
            t += tabla(['Tu pantalla dice'] + ['`%s` (pin %s)' % q for q in g.items()], [
                ['GND VCC SCL SDA'] + ['a la barra de %s' % {'1': 'GND', '2': '5 V'}[n] for n in g.values()],
                ['VCC GND SCL SDA'] + ['a la barra de %s' % {'1': '5 V', '2': 'GND'}[n] for n in g.values()]])
            t += '\nNunca unas un pin con las dos barras: es un cortocircuito.\n'
        t += '\n'
    return t + _patitas(s)


def _patitas(s):
    """como se prueba y se une la placa de luces"""
    a, b = (next(((p, z) for p in s.placas for z in p.buscar(q)), None) for q in ('patitas_placa', 'patitas_luces'))
    if not a or not b:
        return ''
    (luces, j), (otra_, k) = a, b
    nano = next(iter(otra_.buscar('nano')), None)
    pines = []
    for q in sorted((q for q in k.patas if q.red not in ('+5V', 'GND')), key=lambda q: int(q.numero)):      # DIN a D11: la pata n del Nano, de la 5 a la 15, es D(n - 3)
        n = next((int(r.numero) for r in nano.patas if r.red == q.red), 0) if nano else 0
        if not 5 <= n <= 15:
            raise SystemExit('La pata %s de %s no llega a una D del Nano' % (q.red, k.ref))
        pines.append('%s al `%d`' % (mon.nombre_red(q.red), n - 3))
    leds, tornillos = luces.buscar(r'\bLED de'), lambda p: len(p.buscar(r'^H\d'))
    return '''### Probar la de luces y unirla con la principal

1. **Las %s patitas (`%s`) van al final**: antes, molestan para soldar lo demás. Son puntas de patas cortadas. Metelas en los agujeros `%s` de la principal, así quedan derechas, soldalas solo en la de luces y después separá las placas. Cortalas en escalera, de 10 a 8 mm para el lado del cobre: así, al armar, embocan de a una.
2. **Probala antes de unirla**, con el programita `programa/prueba_luces` y %s cablecitos macho-hembra a un Arduino Uno: 5V a `5V`, GND a `GND`, %s. Prende los %d LED de a uno y gasta 75 mA como mucho.
3. **Al armar**, primero va %s, con %d tornillos M3 × 10, y encima %s, con %d: las patitas entran en los agujeros `%s`. **Recién ahí se sueldan** a la principal y se corta lo que sobra.

Cables de luces no hay. Los únicos que se sueldan son los dos del brazo.
''' % (LETRAS[len(j.patas)], j.ref, k.ref, LETRAS[len(j.patas)], enumerar(pines), len(leds), corta(luces.nombre), tornillos(luces), corta(otra_.nombre), tornillos(otra_), k.ref)


def escribir(s):
    t = '\n'.join(f(s) for f in (tapa, resumen, antes, materiales, maquina, prueba, ceros, fresar, mapa, problemas, rehacer, soldar))
    t = re.sub(r'\n{3,}', '\n\n', t)
    existen = {f for t_ in s.ts + s.sueltos for f in t_.nombres} | set(os.listdir(os.path.join(s.carpeta, '0_prueba')))
    falta = set(re.findall(r'`(\d_[^`]*\.nc)`', t)) - existen
    if falta:
        raise SystemExit('La guia nombra archivos que no estan: ' + ', '.join(sorted(falta)))
    return t


# ------------------------------------------------------------------ del texto al PDF
ESTILO = '''
@page { size: A4; margin: 15mm 18mm 17mm;
  @bottom-left { content: "%s"; font: 7.5pt "DejaVu Sans"; color: #666 }
  @bottom-right { content: "página " counter(page); font: 7.5pt "DejaVu Sans"; color: #666 } }
@page acostada { size: A4 landscape; margin: 11mm 12mm 14mm }
* { box-sizing: border-box }
body { margin: 0; font: 9.5pt/13.5pt "DejaVu Sans", sans-serif; color: #000; -webkit-print-color-adjust: exact; print-color-adjust: exact }
h1 { font-size: 21pt; line-height: 27pt; color: #7a3e0b; text-align: center; margin: 6mm 0 6mm }
h2 { font-size: 15pt; line-height: 19pt; color: #7a3e0b; margin: 6mm 0 2.5mm; break-after: avoid }
h3 { font-size: 11.5pt; line-height: 15pt; margin: 4mm 0 2mm; break-after: avoid }
.corte + h2, .corte + h3 { margin-top: 0 }
.corte { break-before: page }
p { margin: 0 0 2.4mm }
code { font: 8.5pt "DejaVu Sans Mono", monospace; white-space: nowrap }
.item { display: flex; margin: 0 0 1.5mm; break-inside: avoid }
.item > span { flex: 0 0 6.5mm; text-align: right; padding-right: 2.4mm }
.item > div { flex: 1 }
table { border-collapse: collapse; width: 100%%; margin: 1.5mm 0 3mm; font-size: 8.5pt; line-height: 11pt }
table, tr { break-inside: avoid }
thead { break-after: avoid }
th { background: #ead7c2; text-align: left }
th, td { border: 0.4pt solid #999; padding: 1.1mm 1.7mm; vertical-align: top }
td code { font-size: 7.8pt }
.archivo { table-layout: fixed }
.archivo th:nth-child(1) { width: 34%% } .archivo th:nth-child(2) { width: 12.5%% } .archivo th:nth-child(4) { width: 12%% } .archivo th:nth-child(5) { width: 11.5%% }
.placa td:first-child { white-space: nowrap }
.aviso { background: #fff3cd; border: 0.7pt solid #c9a227; padding: 2.4mm 3mm; margin: 3mm 0; break-inside: avoid }
.fresa { display: flex; align-items: center; background: #eef3fb; border: 0.7pt solid #7f9cc9; padding: 1.2mm 3mm; margin: 2mm 0 2.6mm; break-inside: avoid; break-after: avoid }
.fresa svg { flex: none; margin-right: 4mm }
figure { margin: 2.5mm 0 3mm; text-align: center; break-inside: avoid }
figure svg { max-width: 100%% }
figcaption { font-size: 8pt; line-height: 11pt; color: #444; margin-top: 1.2mm }
.montaje { page: acostada; break-before: page }
.montaje .arriba { display: flex; align-items: baseline; justify-content: space-between }
.montaje h2 { margin: 0; font-size: 14pt }
.montaje .escala { font-weight: bold; font-size: 8.5pt }
.montaje .cuerpo { display: flex; gap: 5mm; margin-top: 2mm }
.montaje .notas { flex: 0 0 62mm; font-size: 8pt; line-height: 11pt }
.montaje .notas p { margin: 0 0 1.8mm }
.montaje .notas .roja { color: #c81e1e; font-weight: bold }
.montaje .notas .orden { margin: 3mm 0 1.2mm; font-weight: bold }
.montaje .notas .paso { display: flex; margin: 0 0 0.9mm }
.montaje .notas .paso span { flex: 0 0 5.5mm; color: #555 }
.montaje .notas .paso i { font-style: normal }
.montaje .dibujo { flex: 1; text-align: center }
.montaje.ancha .notas { columns: 3; column-gap: 7mm; margin-top: 1.5mm }
.montaje.ancha .notas p { break-inside: avoid }
.montaje.ancha .notas .orden { margin-top: 0; break-after: avoid }
.montaje.ancha h3 { margin: 2mm 0 0; font-size: 9.5pt; line-height: 12pt; text-align: center }
.montaje.ancha svg { display: block; margin: 0 auto }
.montaje.ancha .dibujo { text-align: center }
''' % PIE


def _linea(t):
    t = t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'\*([^*]+?)\*', r'<i>\1</i>', t)
    return re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', t)


def a_html(texto, figuras):
    """lo que usa esta guia de Markdown, y nada mas. Las figuras, las fresas y los cortes de hoja van en comentarios"""
    r, parrafo, filas = [], [], []

    def cerrar():
        if parrafo:
            r.append('<p>%s</p>' % _linea(' '.join(parrafo)))
            parrafo.clear()
        if filas:
            c = ['<tr>%s</tr>' % ''.join('<%s>%s</%s>' % (e, _linea(q), e) for q in f) for k, f in enumerate(filas) if k != 1 for e in ['td' if k else 'th']]
            r.append('<table%s><thead>%s</thead><tbody>%s</tbody></table>' % (' class="%s"' % filas[0][0].lower() if filas[0][0] in ('Archivo', 'Placa') else '', c[0], ''.join(c[1:])))
            filas.clear()
    for l in texto.splitlines():
        l = l.rstrip()
        m = re.match(r'<!-- (\w+)(?: ([\w.]+) \| (.*))? -->', l)
        if l.startswith('|'):
            filas.append([q.strip() for q in l.strip('|').split('|')])
            continue
        if not l or m or re.match(r'#|> |- |\d+\. ', l):
            cerrar()
        if m and m.group(1) == 'pagina':
            r.append('<div class="corte"></div>')
        elif m and m.group(1) == 'fig':
            r.append('<figure>%s<figcaption>%s</figcaption></figure>' % (figuras[m.group(2)], _linea(m.group(3))))
        elif m and m.group(1) == 'fresa':
            r.append('<div class="fresa">%s<div>%s</div></div>' % (fig.icono('v' if m.group(2) == 'v' else float(m.group(2)), 12.5), _linea(m.group(3))))
        elif l.startswith('#'):
            n, t = re.match(r'(#+) (.*)', l).groups()
            r.append('<h%d>%s</h%d>' % (len(n), _linea(t), len(n)))
        elif l.startswith('> '):
            r.append('<div class="aviso">%s</div>' % _linea(l[2:]))
        elif re.match(r'- |\d+\. ', l):
            n, t = re.match(r'(-|\d+)\.? (.*)', l).groups()
            r.append('<div class="item"><span>%s</span><div>%s</div></div>' % ('•' if n == '-' else n, _linea(t)))
        elif l:
            parrafo.append(l)
    cerrar()
    return '\n'.join(r)


def montaje(s):
    """las hojas del mapa de montaje, acostadas"""
    r = []
    for p in s.placas:
        for h in mon.hojas(p, corta(p.nombre).replace('la ', 'Placa ', 1) if p.nombre != 'principal' else 'Placa principal'):
            notas = ''.join('<p class="roja">%s</p>' % _linea(n) for n in h['notas'])
            if h['lista']:
                notas += '<p class="orden">El orden para soldar</p>' + ''.join('<p class="paso"><span>%d</span><i><b>%s</b> %s</i></p>' % ((k,) + tuple(map(_linea, n))) for k, n in enumerate(h['lista'], 1))
            if h['armar']:
                notas += '<p class="orden">Al armar, no ahora</p>' + ''.join('<p class="paso"><span></span><i><b>%s</b> %s</i></p>' % tuple(map(_linea, n)) for n in h['armar'])
            r.append('<section class="montaje%s"><div class="arriba"><h2>%s</h2><span class="escala">Agrandado %s:1 para leer mejor. NO es tamaño real</span></div>' % (' ancha' if h['ancha'] else '', h['titulo'], corto(h['escala'])))
            if h['ancha']:
                r.append('<div class="notas">%s</div>' % notas + ''.join('<h3>%s</h3><div class="dibujo">%s</div>' % c for c in h['caras']))
            else:
                r.append('<div class="cuerpo"><div class="notas">%s</div><div class="dibujo">%s</div></div>' % (notas, h['caras'][0][1]))
            r.append('</section>')
    return '\n'.join(r)


def imprimir(html, pdf):
    """del HTML al PDF con Edge (o Chrome) sin ventana. Lo temporal va al lado del PDF y se borra"""
    nav = next((n for n in NAVEGADORES if os.path.exists(n)), None)
    if not nav:
        raise SystemExit('No encuentro Edge ni Chrome para hacer el PDF')
    pdf = os.path.abspath(pdf)
    d = tempfile.mkdtemp(prefix='_guia_', dir=os.path.dirname(pdf))
    try:
        h, listo = os.path.join(d, 'guia.html'), os.path.join(d, 'guia.pdf')
        with open(h, 'w', encoding='utf-8') as f:
            f.write(html)
        subprocess.run([nav, '--headless', '--disable-gpu', '--no-first-run', '--user-data-dir=' + os.path.join(d, 'perfil'), '--no-pdf-header-footer',
                        '--print-to-pdf=' + listo, 'file:///' + h.replace('\\', '/')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        if not os.path.exists(listo):
            raise SystemExit('El navegador no pudo hacer el PDF')
        os.replace(listo, pdf)
    finally:
        for _ in range(20):                                           # el navegador suelta sus archivos un rato despues de terminar
            shutil.rmtree(d, ignore_errors=True)
            if not os.path.exists(d):
                break
            time.sleep(0.5)


def hacer(carpeta, pdf, md, placas=None, juntas=None):
    """Escribe la guia en PDF y en texto con los .nc de `carpeta`. Las placas y su lugar, como en cam.trabajos()"""
    with cam._callado():
        s = Datos(carpeta, placas, juntas)
        texto = escribir(s)
        cuerpo = a_html(texto, s.figuras) + montaje(s)
    for f in (pdf, md):
        os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True)
    imprimir('<!doctype html><html lang="es"><head><meta charset="utf-8"><title>%s</title><style>%s</style></head><body>%s</body></html>' % (TITULO, ESTILO, cuerpo), pdf)
    enlace = os.path.relpath(pdf, os.path.dirname(os.path.abspath(md))).replace('\\', '/')
    texto = texto.replace('\n\n', '\n\nLa misma guía, con los dibujos y el mapa de montaje: [%s](%s).\n\n' % (enlace, enlace), 1).replace('\u00a0', ' ')
    texto = re.sub(r'<!-- fresa [\w.]+ \| (.*) -->', r'\1', texto)
    texto = re.sub(r'<!-- fig \w+ \| (.*) -->', r'*Dibujo, en el PDF:* \1', texto)
    texto = re.sub(r'\n{3,}', '\n\n', re.sub(r'<!-- pagina -->\n?', '', texto)).rstrip() + '\n'
    with open(md, 'w', encoding='utf-8', newline='\n') as f:
        f.write(texto)
    return pdf, md
