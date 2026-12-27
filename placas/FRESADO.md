# Fresado de las placas del cuadro en la Genmitsu 3018-PROVer V2

La misma guía, con los dibujos y el mapa de montaje: [pdf/guia-fresado.pdf](pdf/guia-fresado.pdf).

Para las **tres placas del cuadro código Gray**: la principal (v4), la del brazo (v2) y la de luces (v1). Van en dos vírgenes de 100 × 150 mm, con **cobre de un solo lado**. Los archivos ya vienen hechos, en la carpeta `placas/fresar/`: no hace falta ningún programa más que Candle.

*Dibujo, en el PDF:* Las vírgenes como quedan en la máquina, con el cobre para arriba.

Es una sola cara: no hay nada que dar vuelta ni espejar. Para tener en cuenta: la principal y la del brazo van juntas en la virgen 1 y la ficha de 5 V lleva tres agujeros alargados, que salen solos con la fresa de 1,0.

> **Cómo leer esta guía.** Los archivos ya están hechos y controlados: se mandan en el orden de las tablas. Los dibujos salen de esos mismos archivos y muestran la placa como se ve en la máquina; no son capturas de Candle. El recuadro celeste dice qué fresa va y qué archivo se manda. El amarillo, lo que no hay que pasar por alto.

## Resumen

1. **Imprimir las placas en papel a tamaño real** y apoyarles las piezas de verdad.
2. **Prueba de profundidad** en un recorte: dice qué archivos usar. Se hace una sola vez.
3. **Pegar la virgen**, poner los ceros y hacer el mapa de alturas.
4. **Surcos** con la punta en V y **limpieza** con la azul 1,0.
5. **Agujeros** con la 1,0 y la 0,8. **Tornillos y contorno** con la 2,0.
6. **Lo mismo con la virgen 2**, con sus propios ceros y su mapa de alturas.

### Primero, la prueba de profundidad: carpeta `0_prueba/`

| Archivo | Fresa | Qué hace | Mapa de alturas | Tiempo |
| --- | --- | --- | --- | --- |
| `0_prueba_Z0,06.nc` … `0_prueba_Z0,15.nc` | punta en V | cuatro cuadritos en un recorte | no | 3 min |

### Virgen 1, la principal y la del brazo: carpeta `virgen-1-principal-y-brazo/`

| Archivo | Fresa | Qué hace | Mapa de alturas | Tiempo |
| --- | --- | --- | --- | --- |
| `1_aislacion_Z0,12_1de2.nc` y `2de2` | punta en V | surcos alrededor de cada pista, en 2 partes | **sí** | 1 h 26 min |
| `2_limpieza_Z0,12.nc` | azul 1,0 | saca el cobre alrededor de los tornillos | **sí** | 2 min |
| `3_mecha_1,0.nc` | azul 1,0 | 58 agujeros y 3 alargados | no | 7 min |
| `4_mecha_0,8.nc` | azul 0,8 | 73 agujeros | no | 8 min |
| `5_agujeros_M3.nc` | azul 2,0 | 4 agujeros de tornillo | no | 2 min |
| `6_contorno.nc` | azul 2,0 | corta las dos placas y deja 4 pestañas en cada una | no | 27 min |

### Virgen 2, la de luces: carpeta `virgen-2-luces/`

| Archivo | Fresa | Qué hace | Mapa de alturas | Tiempo |
| --- | --- | --- | --- | --- |
| `1_aislacion_Z0,12.nc` | punta en V | surcos alrededor de cada pista | **sí** | 48 min |
| `2_limpieza_Z0,12.nc` | azul 1,0 | saca el cobre alrededor de los tornillos | **sí** | 2 min |
| `4_mecha_0,8.nc` | azul 0,8 | 73 agujeros | no | 8 min |
| `5_agujeros_M3.nc` | azul 2,0 | 2 agujeros de tornillo | no | 1 min |
| `6_contorno.nc` | azul 2,0 | corta la placa y deja 4 pestañas | no | 18 min |

Los tiempos son con `Z0,12`, lo más común, al 100 % de avance: **2 h 10 min en la virgen 1 y 1 h 15 min en la virgen 2**, más los cambios de fresa y el mapa de alturas (unos 11 y 6 minutos). Con `Z0,09` los surcos tardan 38 min más; con las otras Z, casi lo mismo. Cada archivo dice su tiempo en la segunda línea.

> **Tres cosas que no se tocan.** El **cero X Y** se pone una sola vez por virgen y no se cambia hasta el final. **La virgen no se despega** hasta haber cortado el contorno. Y se usa **una sola Z**, la que dio la prueba, en los surcos y en la limpieza.

## 1. Antes de fresar

- **Imprimí `placas/pdf/piezas-1a1.pdf` y `placas/pdf/cobre-1a1.pdf` al 100 %** (sin «ajustar a la página») y medí la regla dibujada: tiene que dar 50 mm justos.
- **Apoyá las piezas de verdad sobre el papel de las piezas**: cada pata tiene que caer en su círculo. Lo que más cambia de una marca a otra: **la ficha de 5 V (`J5`) y el Nano (`U1`)**. Después, la pantalla (`J2`), el MAX7219 (`U3`), los botones (`SW1` y `SW2`) y el conector del motor (`J1`).
- Es lo último que se corrige gratis. Si algo no coincide, no freses: primero hay que corregir la placa.

## 2. Qué hace falta

| Qué | Para qué |
| --- | --- |
| Dos vírgenes de **una cara**, FR-4 o FR-1, cobre de 35 µm, de 100 × 150 mm y 1,5 o 1,6 mm de espesor | Una para la principal y la del brazo y una para la de luces |
| Recorte de 60 × 25 mm o más | La prueba de profundidad. Si no tenés, sirve la franja libre de arriba de la virgen 1, del centro a la derecha: cero en X 50, Y 111 desde la esquina de abajo a la izquierda. La otra mitad queda por si hay que repetir la del brazo |
| Kit Genmitsu MC40A | Azules de 1,0 / 0,8 / 2,0 mm. Las doradas son el repuesto. Mechas comunes no: la de 1,0 también corta de costado |
| 3 o 4 puntas en V de 30° y 0,1 mm | Una por virgen y alguna de más: es lo que más se gasta |
| Base de MDF plana | Bien agarrada a la mesa. El contorno la marca apenas, 0,2 mm |
| Cinta bifaz fina, alcohol isopropílico, esponja abrasiva fina, trincheta, espátula de plástico, tester, calibre, lupa, cinta de aluminio o de cobre | Pegar, limpiar, medir, revisar y sondear |
| **Anteojos de protección**, barbijo y aspiradora | Una fresa que se rompe salta en pedazos, y el polvo de FR-4 es fibra de vidrio |

*Dibujo, en el PDF:* Las fresas en el orden en que se usan. Son dibujos: el color y la forma son los de cada una.

- **La punta en V termina en punta; la azul 0,8 termina plana.** Los surcos van siempre con la punta en V.
- La 0,8 y la 1,0 se ven casi iguales: ante la duda, medí la parte que corta con el calibre.
- Todas entran en la misma pinza ER11 (vástago de 1/8"). Que asomen unos 20 mm.

## 3. La máquina, antes de empezar

**Si la usaste con el láser, pasala a fresadora.** Desenchufá el láser, enchufá el motor en la salida del husillo y mandá en la consola de Candle, una línea por vez y **sin fresa puesta**:

| Mandar | Qué hace y qué tenés que ver |
| --- | --- |
| `$$` | Muestra la configuración. **Sacale una foto antes de cambiar nada** |
| `$32=0` | **Apaga el modo láser.** Con `$32=1` el husillo se apaga en cada movimiento rápido y la fresa se rompe |
| `$30=10000` | Máximo del husillo. Los archivos piden `S10000`, que así es «a fondo» |
| `$31=0` y `$13=0` | Mínimo del husillo, y posiciones en milímetros |
| `$$` | Confirmá que quedaron los cuatro valores |
| `M3 S10000` | El husillo gira a fondo |
| `M3 S5000` | Tiene que bajar de vueltas: se escucha |
| `M5` | Se detiene. Para volver al láser: `$32=1` y el `$30` de la foto |

- **Sacá la pinza de la sonda de la fresa antes de mandar cualquier archivo**: todos prenden el husillo al arrancar.
- **Cada archivo nuevo, una vez en modo *Check*** (botón *Check*, o `$C` en la consola; otra vez `$C` para salir): GRBL lo lee entero sin moverse y avisa si algo no le gusta.
- **La parada de emergencia, a mano.** No dejes la máquina sola. Las fresas se tocan solo con el husillo parado.
- **Un archivo no se retoma desde la mitad**: si algo se corta, se repite entero. Por eso los surcos vienen en partes de una hora o menos.

### La punta en V, lo que más se gasta

- Que asome poco, y con la pinza bien limpia. Antes de cortar, prendé el husillo y mirá la punta: si dibuja un circulito en vez de un punto, sacala y volvé a ponerla.
- Mandá los archivos al 100 %. Más lento no la cuida: en FR-4 el filo se gasta por roce. Si querés acortar, hasta 130 % como mucho.
- Cada media hora mirá con la lupa lo último que cortó. Si el surco es más ancho que al principio, tiene rebaba o cambió el sonido, poné otra.

## 4. Prueba de profundidad

**Fresa: punta en V.** En un recorte, con su propio cero. Carpeta `0_prueba/`, sin mapa de alturas.

1. Pegá el recorte con bifaz. Homing. Llevá la punta a la esquina de abajo a la izquierda del recorte y poné ahí el **cero X Y** (solo para esta prueba).
2. **Cero Z** con la sonda: la pinza en la punta, la plaquita sobre el cobre y el botón *Z-probe*. Sacá la pinza y la plaquita.
3. Mandá los cuatro archivos, uno tras otro y sin tocar el cero.
4. Con el tester, en cada grupo: **A contra el cobre de afuera, y B contra C.** Con la lupa, B y C enteros. El primero, de izquierda a derecha, que no suena en ninguna de las dos dice qué archivos usar:

| El primero que abrió | Archivos para la placa |
| --- | --- |
| 1, a −0,06 | los que dicen `Z0,09` |
| 2, a −0,09 | los que dicen `Z0,12` (lo más común) |
| 3, a −0,12 | los que dicen `Z0,15` |
| 4, a −0,15 | los que dicen `Z0,18` |

Si no abrió ninguno, revisá el cero Z y la punta, y repetí. No sigas con la placa.

*Dibujo, en el PDF:* Los cuatro grupos de la prueba. Entre B y C hay 0,5 mm, el paso más fino de las placas.

## 5. Pegar la virgen y poner los ceros

**Fresa: punta en V.** La misma para los ceros, el mapa de alturas y los surcos.

1. Agarrá el MDF a la mesa y no lo muevas más. Limpiá el cobre con alcohol.
2. Pegá la virgen con bifaz en toda la superficie, **con el cobre para arriba y el lado de 150 mm de adelante hacia atrás**. Apretá bien: no puede moverse ni vibrar. Que quede derecha: en todo el largo se puede torcer 1 mm como mucho.
3. Homing. Llevá la punta a la esquina de abajo a la izquierda de la virgen, **5 mm hacia adentro en X y 7 mm en Y**, y poné ahí el **cero X Y**. **Anotá las coordenadas de máquina** que muestra Candle en ese punto: si se corta la luz, con esas dos se vuelve al mismo cero.
4. Con la punta en el aire, andá a las otras tres esquinas: en la virgen 1, (90; 0), (90; 101,5) y (0; 101,5); en la virgen 2, (32,6; 0), (32,6; 125,9) y (0; 125,9). Tienen que caer sobre el cobre, con margen.
5. **Cero Z** con la sonda, sobre el cobre, en el punto del dibujo: contando desde el cero X Y, 8 mm en X y 8 en Y en la virgen 1; 11 mm en X y 9,5 en Y en la virgen 2. Sacá la pinza y la plaquita. **Todos los ceros Z de esa virgen se hacen en ese mismo punto.**
6. **La primera vez, probalo en el aire:** subí 5 mm, poné ahí el cero Z, mandá la primera parte de los surcos y mirá los primeros minutos. Tiene que arrancar adentro de la virgen y no tocar nada. Frená y rehacé el cero Z con la sonda.
7. Hacé el **mapa de alturas** (sección 7) y sacá la pinza y el cable.

*Dibujo, en el PDF:* En rojo, los dos ceros. En azul, las esquinas que se miran con la punta en el aire.

## 6. Fresar

Los pasos son los mismos para las dos vírgenes: cambian la carpeta y el mapa de alturas.

### 6.1 Los surcos

**Fresa: punta en V.** Archivos `1_aislacion_Z…`, los de la Z que dio la prueba, en orden y **con mapa de alturas**.

1. *Open* con la primera parte, tildá **Use heightmap** y mandala. En cada archivo que sigue, destildalo y volvé a tildarlo: así toma el archivo nuevo.
2. A los pocos minutos, y entre parte y parte, mirá el surco con la lupa. Si se ensancha o sale con rebaba, cambiá la punta y rehacé el cero Z en el punto de siempre. X, Y y el mapa siguen valiendo.

### 6.2 La limpieza

**Fresa: azul 1,0.** Archivo `2_limpieza_Z…`, el de la misma Z y **con el mismo mapa de alturas**.

1. Cambiá la fresa, cero Z en el punto de siempre y mandalo. Saca el cobre donde apoya la cabeza de cada tornillo.
2. **Antes de agujerear**, compará con el dibujo y revisá con la lupa que no quede cobre cruzando un surco. Si quedó en pocos lugares, abrilo con la trincheta. Si es en muchos, repetí los surcos con la Z siguiente, sin mover nada: después ya no se puede.

Entre las pistas quedan islas sueltas de cobre. Es normal: no hay que sacarlas.

### 6.3 Los agujeros

**Sigue la azul 1,0** con `3_mecha_1,0.nc`. Después, **azul 0,8** con `4_mecha_0,8.nc`. Los dos **sin** mapa de alturas.

1. **Destildá *Use heightmap***: de acá en adelante no va más.
2. Mandá `3_mecha_1,0.nc` sin cambiar la fresa. Al final hace los tres agujeros alargados de la ficha: va y viene, bajando de a poco. La virgen 2 no lleva este archivo.
3. Cambiá a la azul 0,8, cero Z y mandá `4_mecha_0,8.nc`. Baja más lento: es la más frágil.

### 6.4 Los tornillos y el contorno

**Fresa: azul 2,0.** `5_agujeros_M3.nc` y después, sin cambiarla, `6_contorno.nc`. Los dos **sin** mapa de alturas.

1. Cambiá la fresa, cero Z y mandá los dos. El contorno va **al final de todo**: deja 4 pestañas en cada placa, que la sostienen.
2. Despegá la virgen de a poco con una espátula de plástico; con alcohol la cinta afloja. Cortá las pestañas con la trincheta, lijá los bordes y pasá la esponja abrasiva y alcohol. Las esquinas de adentro quedan redondeadas: es normal.

### 6.5 La virgen 2

Sacá todo el pegamento del MDF, pegá la virgen nueva y repetí las secciones 5 y 6 con la carpeta `virgen-2-luces/`: **cero X Y, cero Z y mapa de alturas nuevos**. La prueba de profundidad no se repite. La punta en V, mejor nueva.

### Virgen 1: así tiene que quedar

*Dibujo, en el PDF:* Vista como está en la máquina. Marrón, el cobre que queda. Beige, lo que se saca. Blanco, los agujeros y el corte.

### Virgen 1: dónde baja cada fresa

*Dibujo, en el PDF:* El número es el del archivo. En negro, las pestañas.

### Virgen 2: así tiene que quedar, y dónde baja cada fresa

*Dibujo, en el PDF:* Vista como está en la máquina. Marrón, el cobre que queda. Beige, lo que se saca. Blanco, los agujeros y el corte. En negro, las pestañas.

## 7. El mapa de alturas en Candle

La placa nunca queda perfectamente plana, y un par de décimas alcanzan para que la punta en V no llegue al cobre en un lado y corte de más en el otro. Candle toca el cobre en una grilla de puntos y después corrige cada movimiento. **Se hace uno por virgen**, con la punta en V puesta y los ceros hechos.

| Campo | Virgen 1 | Virgen 2 | Qué es |
| --- | --- | --- | --- |
| *Border* X / Y / W / H | **0 / 0 / 90 / 102** | **0 / 0 / 33 / 126** | Todo lo que se fresa. No uses *Auto*, que toma solo el archivo abierto |
| *Probe grid* X / Y | **10 / 11** | **4 / 14** | Cantidad de puntos por lado, no milímetros: 110 y 56, uno cada 10 mm |
| *Zt* | 1 | 1 | Altura a la que viaja entre puntos |
| *Zb* | −1 | −1 | Hasta dónde baja buscando el cobre |
| *Heightmap probing feed* | 20 | 20 | En *Service → Settings → Heightmap*. Viene en 0, y con 0 no sondea |

*Dibujo, en el PDF:* La grilla de puntos, sobre el cobre todavía entero.

1. La pinza de la sonda va en la punta en V, y el cable de la plaquita, contra el cobre. Lo más cómodo: una tira angosta de cinta de aluminio que salga para un costado, con el cocodrilo mordiéndola afuera de la virgen. **Nada más alto que 1 mm en toda la zona de los puntos.**
2. *Open* con la primera parte de los surcos. En el panel *Heightmap*, **Create**, y cargá los valores.
3. Mano en la parada de emergencia y **Probe**. El husillo no gira. **Mirá el primer punto**: si la punta toca el cobre y sigue bajando, pará y revisá la pinza y el cable.
4. Al terminar, guardá el mapa (*File → Save as…*), salí de *Edit* y **sacá la pinza y el cable**.
5. En los surcos y en la limpieza: *Open*, tildá **Use heightmap** y mandá. En todo lo demás, destildado.

## 8. Si algo sale mal

| Qué pasó | Qué hacer |
| --- | --- |
| Se cortó la luz o Candle perdió el cero | Homing, andá a las coordenadas de máquina anotadas y poné ahí el cero X Y. Cero Z con la sonda. Después, repetí entero el archivo que quedó por la mitad |
| Se rompió o se gastó la punta en V | Otra del pack, cero Z en el punto de siempre y repetí esa parte. El mapa sigue valiendo |
| Queda cobre sin cortar | Si es poco, trincheta: dos cortes y sacás la tirita. Si es mucho, repetí los surcos con la Z siguiente, sin mover la virgen y con el mismo mapa |
| Los surcos salen anchos o con rebaba | La punta está gastada o baila en la pinza. Limpiá la pinza y ponela de nuevo; si sigue, cambiala |
| El mapa de alturas para con una alarma | Un punto no hizo contacto. Limpiá el cobre con alcohol, revisá la cinta y el cocodrilo, y empezá el mapa de nuevo |
| La vista previa de Candle muestra los textos al revés | Ese archivo no es de esta carpeta, o alguien lo espejó: usá los de `fresar/` como vienen |
| Se rompe la azul 0,8 | Sigue la dorada 0,8: cero Z y repetí `4_mecha_0,8.nc` entero, que pasa por los agujeros ya hechos sin problema |
| Se despegó la virgen | Si se movió, lo que falta ya no cae en su lugar. Si las placas ya estaban agujereadas, cortá el contorno a mano; si no, a otra virgen |

## 9. Rehacer una sola placa

Si una sale mal, no hace falta repetir las demás. Los archivos y el orden son los mismos. Cada una lleva su propio cero X Y y su propio mapa de alturas:

| Placa | Carpeta | Virgen | Cero X Y | Mapa: *Border* y *Probe grid* | Tiempo |
| --- | --- | --- | --- | --- | --- |
| La principal | `solo-principal/` | nueva | 5 y 7 mm | 0 / 0 / 90 / 100 y 10 / 11 | 1 h 51 min |
| La del brazo | `solo-brazo/` | virgen 1, la franja de arriba | 5 y 125 mm | 0 / 0 / 48 / 13 y 6 / 3 | 20 min |
| La de luces | `virgen-2-luces/` | la misma, al costado | 45 y 7 mm | 0 / 0 / 33 / 126 y 4 / 14 | 1 h 15 min |

La del brazo y la de luces entran en lo que sobró de la virgen. El cero se mide igual: desde la esquina de abajo a la izquierda de la virgen entera. En la virgen 2 hay lugar de sobra para hacer otra vez la de luces, al lado de la primera: van los mismos archivos y solo se corre el cero.

*Dibujo, en el PDF:* El cero X Y de cada una. El cero Z, contado desde ahí: 8 y 8 mm en la principal; 8 y 9,5 mm en la del brazo; 11 y 9,5 mm en la de luces.

## 10. Antes de soldar

1. Recorré los surcos con la lupa, contra el dibujo.
2. Si algún agujero quedó tapado de cobre o de viruta, limpialo con la misma fresa, a mano.
3. Con el tester en continuidad, **nada de esto tiene que sonar**. Los nombres están en el mapa de montaje, al final del PDF:

| Placa | Entre |
| --- | --- |
| La principal | **5 V y GND**: las patas 1 y 2 de `J5` (el centro y el borde de la ficha) |
|  | Cada pata y la de al lado, en `J1`, `J2`, `J4`, `RN1` (8 × 10 kΩ), `U1` (Arduino Nano) y `U2` (ULN2003A) |
|  | Las dos patas de `Q0` a `Q7` |
| La del brazo | Los dos cables: las patas de `J11` |
|  | Las dos patas de `LED0` a `LED7` |
| La de luces | **5 V y GND**: las patas 1 y 2 de `C21` |
|  | Cada pata y la de al lado, en `J21` y `U3` (MAX7219) |
|  | Las dos patas de `LB0` a `LB7` y `LR0` a `LR7` |

4. Y **esto sí tiene que sonar**, todas entre sí:

| Placa | Pista | Patas |
| --- | --- | --- |
| La principal | GND | `C1` y `C2` pata 2, `J4` y `J5` pata 2, `JP1` y `JP2` pata 3, `Q0` a `Q7` pata 2, `SW1` y `SW2` pata 1, `U1` pines GND (el de al lado de D2), A7 y GND (el de al lado de VIN), `U2` pata 8 |
|  | 5 V | `C1` y `C2` pata 1, `J1` pata 5, `J3` pata 1, `JP1` y `JP2` pata 1, `P1` pata 2, `RN1` pata 1, `U1` pin 5V, `U2` pata 9 |
|  | 5 V | `J4` y `J5` pata 1, `P1` pata 1 |
| La del brazo | 5 V | `J11` pata 1, `R11` a `R14` pata 1 |
|  | OUT5 | `J11` pata 2, `LED0`, `LED2`, `LED4` y `LED6` pata 1 |
| La de luces | BLANCOS | `LB0` a `LB7` pata 1, `U3` pata 11 |
|  | 5 V | `C21` pata 1, `J21` pata 1, `R21` pata 1, `U3` pata 19 |
|  | GND | `C21` pata 2, `J21` pata 2, `U3` patas 4 y 9 |

En la principal, los dos agujeros de `P1`, el puente, **no suenan entre sí hasta soldar el alambre**: es normal. Por eso, los 5 V de la ficha y los del Nano tampoco. Con el alambre puesto tienen que sonar.

En la de luces, los dos agujeros de cada puente (`P21` a `P24`) **no suenan entre sí hasta soldar el alambre**: es normal. Con el alambre puesto tienen que sonar.

## 11. En qué orden soldar

Lo más bajo primero y lo más alto al final. **Pad cuadrado = pata larga, positivo o pata 1.** Lo que hay que cuidar en cada pieza y las pruebas están en [README.md](README.md), y cómo se arma todo, en [ARMADO.md](../ARMADO.md).

### La principal

|  | Pieza | Valor | Qué es |
| --- | --- | --- | --- |
| 1 | `P1` | PUENTE | Puente de alambre del lado de las piezas |
| 2 | `R8` y `R9` | 1 kΩ | Resistencia de 1/4 W acostada |
| 3 | `C1` | 100 nF | Capacitor cerámico multicapa, patas a 5 mm |
| 4 | `J2` | PANTALLA | Zócalo hembra de 4 pines para la pantalla OLED |
| 5 | `U2` | ULN2003A | ULN2003A en zócalo DIP-16 |
| 6 | `SW1` y `SW2` | A y B | Pulsador de 6 × 6 × 5 mm |
| 7 | `J5` | 5V 1A | Hembra DC-005 para plug de 5,5 × 2,1 mm. 1 = centro (+), pad cuadrado. 2 = manga (−) |
| 8 | `RN1` | 8 × 10 kΩ | Red de 8 resistencias con común (SIP-9), u ocho de 1/4 W paradas. 1 = común, pad cuadrado |
| 9 | `C2` | 220 µF | Electrolítico de hasta 8 × 12 mm, acostado. Pad cuadrado = positivo |
| 10 | `J1` | MOTOR | Conector JST-XH de 5 pines, para el motor |
| 11 | `U1` | Arduino Nano | Arduino Nano con sus dos tiras de 15 pines, soldado directo y con el USB hacia abajo |
| 12 | `Q0` a `Q7` | LPT2021 | Fototransistor de 3 mm LPT2021. 1 = colector, pata corta. 2 = emisor, pata larga |

**Al armar, no ahora:** `J3`, porque los dos cables del brazo tienen que pasar antes por la ranura del marco; `J4`, porque las patitas de la placa de luces se sueldan con las dos placas ya atornilladas.

**`R8` y `R9`, bien apoyadas contra la placa**: por arriba pasa el borde de la de luces.

**Las dos gotas de estaño de la pantalla**, del lado del cobre, según el orden de los pines que diga tu módulo:

| Tu pantalla dice | `JP1` (pin 1) | `JP2` (pin 2) |
| --- | --- | --- |
| GND VCC SCL SDA | a la barra de GND | a la barra de 5 V |
| VCC GND SCL SDA | a la barra de 5 V | a la barra de GND |

Nunca unas un pin con las dos barras: es un cortocircuito.

### La del brazo

|  | Pieza | Valor | Qué es |
| --- | --- | --- | --- |
| 1 | `R11` a `R14` | 100 Ω | Resistencia de 1/4 W acostada, del lado de los LED |
| 2 | `LED0` a `LED7` | IR 3mm | LED infrarrojo de 3 mm. 1 = cátodo. 2 = ánodo, pata larga, pad cuadrado |
| 3 | `J11` | A LA PLACA | Dos cables a la placa principal. Pad cuadrado = positivo |

### La de luces

|  | Pieza | Valor | Qué es |
| --- | --- | --- | --- |
| 1 | `P21` | PUENTE | Puente de alambre de 14,3 mm, del lado de las piezas |
| 2 | `P22` a `P24` | PUENTE | Puente de alambre de 5,1 mm, del lado de las piezas |
| 3 | `R21` | 33 kΩ | Resistencia de 1/4 W acostada |
| 4 | `U3` | MAX7219 | MAX7219 en DIP-24 angosto, soldado sin zócalo |
| 5 | `C21` | 100 nF | Capacitor cerámico multicapa, patas a 5 mm |
| 6 | `LB0` a `LB7` | blanco | LED de color de 3 mm. 1 = cátodo. 2 = ánodo, pata larga, pad cuadrado |
| 7 | `LR0` a `LR7` | rojo | LED de color de 3 mm. 1 = cátodo. 2 = ánodo, pata larga, pad cuadrado |
| 8 | `J21` | A LA PLACA | Cinco patitas a la placa principal. Pad cuadrado = 5 V |

### Probar la de luces y unirla con la principal

1. **Las cinco patitas (`J21`) van al final**: antes, molestan para soldar lo demás. Son puntas de patas cortadas. Metelas en los agujeros `J4` de la principal, así quedan derechas, soldalas solo en la de luces y después separá las placas. Cortalas en escalera, de 10 a 8 mm para el lado del cobre: así, al armar, embocan de a una.
2. **Probala antes de unirla**, con el programita `programa/prueba_luces` y cinco cablecitos macho-hembra a un Arduino Uno: 5V a `5V`, GND a `GND`, DIN al `11`, CLK al `12` y LOAD al `10`. Prende los 16 LED de a uno y gasta 75 mA como mucho.
3. **Al armar**, primero va la de luces, con 2 tornillos M3 × 10, y encima la principal, con 4: las patitas entran en los agujeros `J4`. **Recién ahí se sueldan** a la principal y se corta lo que sobra.

Cables de luces no hay. Los únicos que se sueldan son los dos del brazo.
