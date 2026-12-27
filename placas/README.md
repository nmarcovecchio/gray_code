# Placas del Cuadro Código Gray

Son tres placas de una sola cara, con piezas comunes de patas. Salen de dos vírgenes de 10 × 15 cm.

| Placa | Medida | Qué lleva |
|---|---|---|
| Principal, `GRAY v4` | 90 × 99,5 mm | El Nano, los ocho sensores, el ULN2003A, la pantalla, los dos botones y la ficha de 5 V |
| Brazo, `BRAZO v2` | 48 × 13 mm | Los ocho LED infrarrojos |
| Luces, `LUCES v1` | 126 × 32,6 mm | Las ocho luces, con un LED blanco cálido y uno rojo cada una, y el MAX7219 que las maneja |

| Acá | Hay |
|---|---|
| [`pdf/guia-fresado.pdf`](pdf/guia-fresado.pdf) | **Cómo fresarlas, paso a paso**, con dibujos. El texto solo está en [FRESADO.md](FRESADO.md) |
| `fresar/` | Los archivos listos para mandar desde Candle |
| [`pdf/piezas-1a1.pdf`](pdf/piezas-1a1.pdf) y [`pdf/cobre-1a1.pdf`](pdf/cobre-1a1.pdf) | Cada lado en tamaño real. Las páginas que siguen están al doble, con nombres y valores |
| `pdf/esquema-….pdf` | Los tres circuitos |
| `principal/`, `brazo/` y `luces/` | Los proyectos de KiCad |
| `gerber/` | Lo mismo en Gerber, por si algún día usás otro programa |

## 1. Antes de fresar

- **Medí tu pantalla.** Tiene que medir hasta 36 mm de ancho y 34 de alto, con las cuatro patas arriba, centradas y a 2 mm del borde. Si es distinta, hay que corregir la principal antes de fresarla.
- Imprimí `piezas-1a1.pdf` al 100 %. La regla dibujada tiene que medir 50 mm justos.
- Apoyá sobre el papel las piezas de verdad: el Nano, la ficha de 5 V, el MAX7219, el zócalo, el conector del motor, la pantalla y los pulsadores. Cada pata tiene que caer en su agujero.

## 2. Fresar

Seguí [la guía de fresado](pdf/guia-fresado.pdf). No hay que espejar ni convertir nada.

## 3. Soldar

El orden, de lo más bajo a lo más alto, está en la guía de fresado, junto con lo que hay que medir antes. Acá va lo que hay que cuidar en cada pieza, y en [la guía de armado](../guia/guia-armado.pdf) está dibujado. "Arriba", "abajo" y "derecha" son mirando el cuadro de frente, del lado de las piezas.

**Antes de soldar los LED infrarrojos y los sensores**, pasalos a todos por [prueba_sensor](../programa/prueba_sensor/prueba_sensor.ino). Se hace sobre la mesa, con el Uno y sin nada impreso, y desoldarlos después cuesta mucho.

**Pad cuadrado = pata larga, positivo o pata 1.**

### Luces

1. **Los cuatro puentes** son alambre pelado. Usá las puntas que les sobran a las resistencias: cortáselas antes de soldarlas.
2. **El MAX7219** va soldado, sin zócalo, porque no hay altura. La muesca mira a la derecha. Al lado va el capacitor **C21**: entre la placa y el frente hay 7,8 mm, así que si pasa de 7 acostalo hacia la derecha antes de soldarlo.
3. **Los LED**, bien apoyados y derechos, con la pata larga hacia arriba. En cada luz hay uno blanco (B) y uno rojo (R), y el orden se va cruzando: seguí el dibujo. Antes de soldarlos, opacales la punta con lija fina: así la luz sale más pareja. Después, cortá las patas a menos de 2 mm, porque a 3 mm va la placa principal.
4. **Las cinco patitas** (J21) son puntas de patas cortadas. Para que queden en su lugar, dejalas largas y metelas en los cinco agujeros J4 de la principal mientras las soldás, solo a la de las luces. Después separá las placas y cortalas en escalera, de 10 a 8 mm para el lado del cobre: así, al armar, embocan de a una.

### Principal

1. **P1** es el único puente: 24 mm de cable forrado.
2. **R8 y R9** (1 kΩ), acostadas y bien apoyadas. Arriba de R8 pasa el borde de la placa de las luces.
3. **Puentes de la pantalla, del lado del cobre.** Son los dos pads cuadrados del zócalo; mirando el cobre, JP1 es el de la derecha. Va una gota de estaño en cada uno, según el orden de los pines de tu módulo:

   | Tu módulo dice | JP1 (pin 1) | JP2 (pin 2) |
   |---|---|---|
   | GND VCC SCL SDA | Con la barra de abajo (GND) | Con la barra de arriba (5 V) |
   | VCC GND SCL SDA | Con la barra de arriba (5 V) | Con la barra de abajo (GND) |

   Nunca unas un pin con las dos barras: es un cortocircuito.
4. **Zócalo del ULN2003A**, con la muesca hacia arriba.
5. **Ficha de 5 V**, bien apoyada. Si queda levantada, no calza en la muesca del marco.
6. **RN1**, las ocho resistencias de 10 kΩ. Si es la red A103J, la pata 1, la de la marca, va en el pad cuadrado, a la derecha. Si son ocho sueltas, van paradas, una por agujero y con el cuerpo pegado a la placa. Arriba se unen todas a un alambre, que baja al pad cuadrado. No pueden pasar de 10 mm de alto.
7. **C2**, el electrolítico, acostado hacia la izquierda, con la pata larga en el pad cuadrado.
8. **Conector del motor.** Antes de soldarlo, enchufale el cable: el rojo tiene que quedar a la derecha, junto a los pads BRAZO.
9. **Nano.** Antes de soldarlo, enchufalo solo y cargale `programa/cuadro_gray`, como dice [su guía](../programa/README.md). Si no se deja cargar, no lo sueldes: puede estar fallado o ser un 168P, donde el programa no entra. Va sin zócalo y con el USB hacia abajo, con sus dos tiras de 15 pines: el plástico negro queda entre las dos placas y las patas largas entran en la principal. Así el USB queda a la altura de su muesca. No sueldes los 6 pines sueltos (ICSP) de la punta contraria al USB.
10. **Fototransistores**, con el bloque negro puesto. Antes, limpiá las ocho ranuras del bloque con una aguja fina, sin agrandarlas, y miralas a trasluz: después quedan tapadas. La pata larga va al pad cuadrado, el de más arriba; si en la prueba de la mesa anduvieron con las patas al revés, va al redondo. Cortá lo que sobra recién después de soldar.

Los agujeros **J4** quedan vacíos hasta el armado.

### Brazo

1. **R11 a R14**, acostadas del lado de los LED.
2. **LED infrarrojos**, con la pata larga en el pad cuadrado. Después de soldar, cortá las patas a menos de 2 mm: adentro del brazo tienen 2,5 mm de lugar.
3. **Dos cables finos** de 20 cm, de distinto color, soldados **solo en esta placa**. La otra punta queda suelta hasta el armado, porque ahí pasa por una ranura curva de 3 mm. El pad cuadrado es el +.

## 4. Componentes

| Placa principal | Cantidad |
|---|---|
| Arduino Nano (U1) | 1 |
| ULN2003A con zócalo DIP-16 (U2) | 1 |
| Fototransistor LPT2021 (Q0 a Q7) | 8 |
| Red de resistencias A103J, de 9 patas, u ocho comunes de 10 kΩ (RN1) | 1 |
| Resistencia de 1 kΩ (R8 y R9) | 2 |
| Capacitor cerámico multicapa de 100 nF, patas a 5 mm (C1) | 1 |
| Electrolítico de 220 µF y 10 V o más, de hasta 8 × 12 mm (C2) | 1 |
| Ficha hembra DC-005, de 5,5 × 2,1 mm (J5) | 1 |
| Conector JST-XH macho para plaqueta, recto, de 5 pines (J1) | 1 |
| Zócalo hembra de 4 pines, paso 2,54 (J2) | 1 |
| Pulsador de 6 × 6 × 5 mm (SW1 y SW2) | 2 |

| Placa de las luces | Cantidad |
|---|---|
| MAX7219CNG, en DIP-24 (U3) | 1 |
| LED de 3 mm blanco cálido (LB0 a LB7) | 8 |
| LED de 3 mm rojo (LR0 a LR7) | 8 |
| Resistencia de 33 kΩ (R21) | 1 |
| Capacitor cerámico multicapa de 100 nF, patas a 5 mm y hasta 7 de alto (C21) | 1 |

| Placa del brazo | Cantidad |
|---|---|
| LED infrarrojo de 3 mm (LED0 a LED7) | 8 |
| Resistencia de 100 Ω (R11 a R14) | 4 |

Todas las resistencias son comunes, de 1/4 W.

## 5. Probar la de las luces

Sola, con el Uno. Primero, con el tester, 5V y GND no tienen que sonar entre sí. Después cargá [prueba_luces](../programa/prueba_luces/prueba_luces.ino) y conectá las cinco patitas con cablecitos macho-hembra. Prende los 16 LED de a uno y el Monitor Serie dice cuál va. Las conexiones, y qué mirar si algo no coincide, están al principio del programa.

## 6. Probar la principal con el brazo

Las luces todavía no están: en esta prueba, los ocho sensores se ven en los cuadritos de la pantalla.

1. **Sin enchufar nada**, con el tester en continuidad: el centro y el borde de la ficha de 5 V no se tocan. Un pitido corto está bien, es C2 que se carga.
2. **Medí la fuente antes de enchufarla.** Entre el centro del plug y el borde de afuera tiene que dar de 4,9 a 5,4 V, con el + en el centro. Las de 9 y 12 V de Arduino usan el mismo plug, y queman todo.
3. **Sin el ULN2003A en el zócalo**, enchufá la fuente. Entre las dos patas de abajo del zócalo (8 y 9) tiene que haber lo mismo que dio la fuente.
4. Desenchufá la fuente y enchufá el USB. En el mismo lugar tiene que haber entre 4,4 y 4,8 V: el diodo del Nano se queda con un poco. **Si da 5 V o más, tu Nano no trae ese diodo: nunca enchufes las dos cosas a la vez, ni las pilas y el USB.**
5. Desenchufá y poné el ULN2003A, la pantalla y el motor. Armá el brazo en la mano, como en los pasos 1 y 2 de la hoja 17 de la guía de armado: ya queda así. Sus cables, para esta prueba, van sin soldar:
   - Pelá 3 mm y retorcé las puntas. Metelas en los agujeros de BRAZO desde el lado de las piezas.
   - Doblalas sobre su pad, para el lado contrario al agujero del tornillo. Junto al − pasa la pista de 5 V: si la punta la toca, es un cortocircuito.
   - Con el tester, fijate que el + y el − no suenen entre sí.
6. Enchufá la fuente y mirá los LED del brazo con la cámara del celular: se ven violetas. Si no aparecen, probá con la cámara de adelante.
7. Enfrentá el brazo a los sensores, lejos del sol. **Tienen que prender los ocho cuadritos y girar el motor**, despacio: una vuelta por minuto. La pantalla dice "¿Qué disco es?", porque todavía no hay ninguno. Pasá entre los dos una tirita angosta de cartulina negra: al tapar un sensor se apaga su cuadrito. El de la derecha es Q0.
8. Con el brazo enfrentado, medí entre GND y cada pin de D2 (sensor Q0) a D9 (Q7). Tiene que dar menos de 1 V con luz y más de 4 V al taparlo.
9. Probá los dos pulsadores mirando la pantalla. Un toque en B, el de la derecha (en el cuadro es **»**), tiene que mostrar la velocidad nueva. A, el de la izquierda (en el cuadro es **01**), apretado más de un segundo, tiene que mostrar el modo nuevo.
10. Desenchufá y sacá las puntas de los agujeros de BRAZO: se sueldan recién al armar.

Si un sensor da siempre 5 V, le falta luz o tiene las patas al revés. Si da siempre 0 V, buscá un corto con la lupa.

## 7. Montar

Los pasos, con dibujos, están en [la guía de armado](../guia/guia-armado.pdf). Las dos placas van con tornillos M3, **con cabeza de hasta 6 mm y sin arandela metálica**: en el agujero que está junto a los pads BRAZO, la pista de 5 V pasa a 3,5 mm del centro, y una arandela de 7 mm la toca.

## 8. Si cambia una medida

Corré estas dos órdenes desde la carpeta del proyecto. La segunda tiene que terminar con "Todo bien.".

```powershell
& "C:\Program Files\KiCad\10.0\bin\python.exe" placas\generar.py
```

```powershell
& "C:\Program Files\KiCad\10.0\bin\python.exe" placas\comprobar.py
```

`generar.py` rehace todo, también los archivos para Candle y la guía de fresado, así que borra lo que hayas tocado a mano.
