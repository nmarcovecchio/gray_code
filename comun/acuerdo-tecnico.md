# Acuerdo técnico del Cuadro Código Gray

Versión 1.10. Lo comparten las cuatro partes del proyecto (modelo 3D, placas, programa del Nano y app de la compu), para que después todo encaje.

## 1. Reglas

- Las medidas están en `comun/medidas.json`. Se controlan con `python comun/verificar.py`, y con `--dibujar` se rehacen `comun/vista.svg` y `comun/armado.svg`, el dibujo de [ARMADO.md](../ARMADO.md).
- Cada parte tiene su carpeta:

| Parte | Carpeta |
|---|---|
| Modelo 3D | `3d/cuadro/` |
| Placas | `placas/` |
| Programa del Nano | `programa/` |
| App de la compu | `app/` |

- Si hay que cambiar una medida, un pin o un mensaje, se cambia primero acá y en `medidas.json`, se corre `verificar.py`, y recién después se corrige cada parte.
- Los archivos viejos de `3d/gray_code/` y `fotos/` son de referencia y no se tocan.
- El diseño original es "Parametric Rotary Encoder Gray and Natural Code", de fpetrac (thingiverse.com/thing:1957311), con licencia CC BY-NC: al compartir los archivos se nombra al autor, y no se venden. El cuadro no lleva esa frase escrita. Está en el [README](../README.md).

## 2. Ejes y discos

Mirando el cuadro de frente: x a la derecha, y hacia arriba, z hacia quien mira. El origen es el centro del panel y z=0 es su cara delantera. Los ángulos crecen en sentido antihorario.

- Hay dos discos intercambiables de 8 bits y 256 posiciones: uno en binario natural y otro en Gray.
- La posición `n` ocupa en el disco el ángulo de `n*360/256` a `(n+1)*360/256`, en sentido antihorario visto de frente.
- Ranura = bit 1 = pasa la luz. El bit 7 (peso 128) va adentro, en r=35. El bit 0 (peso 1) va afuera, en r=70.
- El disco gira en sentido horario visto de frente y la lectura crece: 0, 1, 2 … 255, 0.
- Natural: `codigo = n`. Gray: `codigo = n ^ (n >> 1)`.
- Cada disco tiene dos capas: 1,0 mm de color al frente y 1,4 mm de PLA negro atrás, junto con el cubo. El negro tapa el infrarrojo. Se imprime con el frente contra la cama y un solo cambio de filamento, a 1,0 mm de altura. En `3d/cuadro/imprimir/cuadro_pla.3mf` cada color es un cuerpo aparte de la misma pieza, y el cambio lo hace el AMS lite.

| n | Natural | Gray |
|---|---|---|
| 0 | 0 | 0 |
| 1 | 1 | 1 |
| 2 | 2 | 3 |
| 3 | 3 | 2 |
| 70 | 70 | 101 |
| 127 | 127 | 64 |
| 128 | 128 | 192 |
| 255 | 255 | 128 |

## 3. Pines del Arduino Nano (ATmega328P)

| Pin | Uso |
|---|---|
| D0, D1 | Puerto serie por USB |
| D2 … D9 | Sensores: bit 0 en D2, bit 1 en D3 … bit 7 en D9 |
| D10 | Luces: carga (LOAD) del MAX7219 |
| D11 | Luces: datos (DIN). La misma pata lee el pulsador A |
| D12 | Luces: reloj (CLK). La misma pata lee el pulsador B |
| D13 | Enciende los LED infrarrojos del brazo, por el canal 5 del ULN2003 |
| A3, A2, A1, A0 | Motor: IN1, IN2, IN3, IN4 del ULN2003 |
| A4, A5 | Pantalla OLED: SDA, SCL (dirección 0x3C) |
| A6 | Libre (solo sirve como entrada analógica) |
| A7 | Unido a GND en la placa, para dejar pasar una pista. No se usa |

- Con luz, el fototransistor conduce y el pin queda en 0. Por eso la lectura se invierte: `raw = ~((PIND >> 2) | (PINB << 6))` en 8 bits, y ahí 1 = ranura.
- Con el brazo levantado no llega luz a ningún sensor: `raw = 0`.
- Si en `prueba_sensor` los sensores reciben poca luz, hay un plan B sin tocar la placa: no se suelda la fila de resistencias (RN1) y el programa prende las internas del Nano, de 20 a 50 kΩ. Así necesitan de 2 a 5 veces menos luz, pero también ven más la que se cuela: tapado tiene que dar más de 4,7 V en la prueba.
- Motor: `PORTC = (PORTC & 0xF0) | patron`, con IN1 en el bit 3 e IN4 en el bit 0.
- D11 y D12 son entradas con la resistencia interna, y pasan a ser salidas solo mientras se manda algo a las luces: 0,14 milisegundos.

## 4. Conexiones de las placas

**Placa principal** (una sola cara, con el cobre atrás. Todas las piezas son comunes, de patas, y van del otro lado):

- Alimentación: una ficha DC-005 (hembra, para plug de 5,5 × 2,1 mm, positivo al centro) soldada en el borde de abajo, para una fuente de 5 V y 1 A o más. Va directo a los 5 V de la placa, sin regulador ni protección: con una de 9 o 12 V se quema todo.
- El USB del Nano queda para la compu y como segunda entrada. Pueden estar los dos enchufados: el diodo del Nano no deja que la fuente empuje corriente hacia la compu.
- A pilas: cuatro AA en un portapilas con llave y plug de 5,5 × 2,1 mm, positivo al centro. Va en la misma ficha que la fuente, así que nunca están las dos cosas a la vez. En el cable rojo lleva un diodo en serie, con la raya hacia el plug: **1N5819 si son recargables, 1N4007 si son alcalinas**. Cruzados no sirven: las alcalinas nuevas con 1N5819 dan unos 6 V, más de lo que aguantan el Nano y el MAX7219, y las recargables con 1N4007 quedan en 4 V. El diodo también evita que el USB les mande corriente a las pilas, porque el del Nano deja pasar de los 5 V del USB a los de la placa. No va en la placa.
- Un solo puente de alambre, P1, de unos 24 mm: lleva los 5 V de la ficha al resto de la placa.
- Ocho fototransistores LPT2021/A-PF de 3 mm. Emisor (pata larga) a GND. Colector (pata corta) al pin del Nano y, con 10 kΩ, a 5 V. Las ocho resistencias van en fila (RN1): una red de 9 patas A103J, u ocho comunes paradas, con las patas de arriba unidas.
- ULN2003A en zócalo DIP-16. Entradas: 1←A3, 2←A2, 3←A1, 4←A0, 5←D13. Pin 8 a GND, pin 9 a 5 V. Las entradas 6 y 7 quedan sin usar.
- Motor, conector JST-XH de 5: 1 azul←OUT1 (pin 16), 2 rosa←OUT2 (15), 3 amarillo←OUT3 (14), 4 naranja←OUT4 (13), 5 rojo←5 V.
- Brazo, dos puntos para soldar cable: 5 V y OUT5 (pin 12).
- Pantalla, zócalo hembra de 4: GND, VCC (5 V), SCL (A5), SDA (A4), de izquierda a derecha visto de frente. GND y VCC llevan puentes de soldadura, porque algunos módulos los traen al revés.
- Pulsador A entre D11 y GND, pulsador B entre D12 y GND, cada uno con 1 kΩ en el medio (R8 y R9): apretarlos mientras el Nano manda algo a las luces no hace un corto ni cambia los datos.
- Luces, cinco patitas rígidas (J4) que vienen soldadas de la placa de las luces: 5 V, GND, DIN (D11), CLK (D12) y LOAD (D10). No llevan cable.
- El Nano va soldado directo, con sus tiras de pines y sin zócalo, porque no hay altura. Los 6 pines ICSP no se sueldan; si ya vienen puestos, rozan el panel (llegan a z=-2.8 y el panel termina en -3.0), así que el marco lleva un rebaje de 1,2 mm en ese lugar.
- 100 nF junto a la pantalla (C1) y un electrolítico de 220 µF, acostado, en los 5 V (C2).

**Placa de las luces** (una sola cara, 125,9 × 32,6 mm, con el cobre atrás; va 3 mm adelante de la principal): un MAX7219 en DIP-24, soldado sin zócalo, maneja 16 LED comunes de 3 mm como si fueran dos dígitos de siete segmentos y punto. El dígito 0 son los ocho rojos y el 1, los ocho blancos cálidos. La luz del bit 0 está en el segmento D, y las que siguen, hasta la del bit 7, en DP, E, C, G, B, F y A. Con 33 kΩ en ISET son de 15 a 17 mA por LED, un turno sí y uno no. Lleva 100 nF al lado del chip y cuatro puentes de alambre, todos en la línea de los rojos.

**Placa del brazo** (una sola cara, 48 × 13 mm): cuatro ramas iguales de 5 V → 100 Ω → LED → LED → OUT5, con resistencias comunes acostadas del lado de los LED. Los LED se agrupan de a dos vecinos: bits 7-6, 5-4, 3-2 y 1-0.

**Consumo:** con la fuente a 5,25 V, que es la peor, y todo al máximo son unos 600 mA: con 1 A sobra. Por USB, el de una compu da 500 mA. Los motores de 5 V medidos dan de 22 a 27 Ω entre el rojo y otro cable, y gastan unos 170 mA por bobina prendida (los 50 Ω de la hoja de datos parecen ser entre dos bobinas). En modo clase hay una sola prendida, y el peor caso son 400: motor 175, luces 75, LED infrarrojos 70, pantalla 50 y Nano 30. En los otros modos hay ratitos con dos, y ahí el peor caso son 545. Con el USB solo, los 5 V de las placas son en realidad de 4,4 a 4,7 V, por el diodo del Nano.

**Lo de todos los días** es bastante menos. Con el programa en el Nano simulado y 4,8 V: modo cuadro, 192 mA con Gray y 206 con natural; clase a 3 rpm, 302 y 320; cámara lenta y pausa, 135; apagado con los pulsadores, 28. Con cuatro recargables de 2000 mAh son unas 9 horas en modo cuadro y 6 en modo clase. Son cuentas: falta medirlo en el de verdad.

**Reglas para la CNC Genmitsu 3018-PROVer V2:** pistas de 0,8 mm o más (1,2 mm en 5 V, GND y motor), separación de 0,5 mm (0,4 mm como mínimo entre pines de integrados), pads de 1,9 mm o más, agujeros de 0,8, 1,0 y 3,2 mm, y tres ranuras de 1,2 mm para la ficha. La principal y la del brazo salen de una misma placa virgen de 100 × 150 mm, y la de las luces, de otra igual.

## 5. Motor

- 28BYJ-48 de 5 V, en medios pasos. Orden de IN1 a IN4: 1000, 1100, 0100, 0110, 0010, 0011, 0001, 1001.
- En modo clase va en pasos enteros, con una bobina por vez: 1000, 0100, 0010, 0001. Gasta la mitad y calienta menos. La cuenta sigue en medios pasos.
- Da unos 4076 medios pasos por vuelta, y se mide en cada vuelta con el propio disco. El sentido de giro se confirma con el motor real y queda en una constante.
- Velocidad máxima: 8 rpm (543 medios pasos por segundo), con aceleración gradual.
- En modo cuadro las bobinas se energizan solo unos milisegundos por paso: menos calor cerca del PLA y menos consumo.

## 6. Mensajes entre el Nano y la compu

Puerto serie a 115200, 8N1. Una línea de texto por mensaje, terminada en `\n`, con campos separados por comas y números en decimal. Quien recibe una línea que no entiende la ignora.

**Del Nano a la compu**

| Línea | Cuándo | Campos |
|---|---|---|
| `H,1,<version>,<mpv>,8` | Al arrancar y con `?` | 1 = versión del protocolo; `mpv` = medios pasos por vuelta × 10; 8 = bits |
| `E,<t>,<mp>,<raw>` | Cada vez que cambia la lectura | `t` = microsegundos (32 bits, da la vuelta a los 71 min); `mp` = contador de medios pasos con signo, crece cuando la lectura crece; `raw` = 0 a 255, bit 7 = peso 128 |
| `S,<modo>,<rpm10>,<disco>,<brazo>,<raw>,<pos>,<real>,<err>,<saltos>,<vueltas>` | 5 veces por segundo | ver abajo |
| `Z,<mp>,<mpv>` | Al pasar por el cero | `mp` del cruce y `mpv` medido × 10. El primero llega unas 5 posiciones después del cruce, porque el Nano espera a confirmar que no fue el brazo |
| `P,<perdidos>` | Si se perdieron cambios | total desde el arranque |
| `V,<vista>` | Al cambiar y con `?` | 0 = las luces muestran lo que leen los sensores; 1 = muestran la misma posición en el otro código |
| `K,<orden>` / `X,<orden>` | Respuesta a cada orden | aceptada / no entendida |

Campos de `S`: `modo` 0 pausa, 1 cuadro, 2 clase, 3 cámara lenta. `rpm10` velocidad × 10. `disco` 0 sin identificar, 1 natural, 2 Gray. `brazo` 0 leyendo, 1 levantado. `pos` posición leída (−1 sin identificar). `real` posición según el motor (−1 hasta el primer cero). `err` = `pos − real` por el camino más corto, de −128 a 127; 0 si falta alguno de los dos. `saltos` y `vueltas` desde la última puesta a cero.

**De la compu al Nano**

| Orden | Efecto |
|---|---|
| `?` | Pide `H`, `V` y `S` |
| `M<0-3>` | Cambia el modo |
| `R<0-80>` | Velocidad del modo en curso, en décimas de rpm. En pausa cambia la del modo anterior |
| `N<n>` | En pausa o cámara lenta, avanza `n` medios pasos (admite negativos). El primero después del modo clase puede mover uno de más, porque ahí el motor va de a pasos enteros |
| `D<0-2>` | Disco: 0 automático, 1 natural, 2 Gray |
| `B<0-255>` | Brillo de las luces. El chip tiene 16 escalones; con 0 se apagan |
| `L<0-1>` | Apaga o enciende los LED infrarrojos, para probar |
| `C` | Pone en cero saltos y vueltas |
| `V<0-1>` | Qué muestran las luces: 0 lo leído, 1 la misma posición en el otro código |

**Definiciones**

- Posición real: `floor(((mp − mp0) mod mpv) * 256 / mpv)`, donde `mp0` es el contador cuando el bit 7 pasa de 1 a 0 girando hacia adelante (de 255 a 0).
- Salto: dos lecturas seguidas distintas cuya posición cambia en algo que no es +1 ni −1, contando la vuelta de 255 a 0 como +1. Con Gray tiene que dar cero. Los que aparecen al levantar o bajar el brazo no se cuentan, porque ahí los bits se apagan de a uno.

Ejemplo de una pasada de 127 a 128 en binario natural a 3 rpm, con los bits cambiando a destiempo. Las tres lecturas del medio son falsas:

```
E,1000000,2022,127
E,1078400,2038,255
E,1083300,2039,251
E,1088200,2040,248
E,1093100,2041,128
```

## 7. Comportamiento

- Al encender arranca solo en modo cuadro, a 1 rpm, sin necesidad de la compu.
- Pulsador A, "código": un toque cambia lo que muestran las luces y la pantalla, entre lo leído y la misma posición en el otro código (de Gray a binario natural, o al revés). Apretado más de un segundo, cambia de modo.
- Pulsador B, "velocidad": un toque pasa a la velocidad siguiente; en cámara lenta avanza una posición. Apretado más de un segundo pone en cero los contadores.
- Los dos pulsadores juntos, más de un segundo: el cuadro se apaga. Frena el motor y apaga las bobinas, los LED infrarrojos, las luces y la pantalla. Mientras están los dos apretados, ninguno hace lo suyo. Cualquier pulsador lo enciende, en el modo, la velocidad y la vista que tenía, y esa vez no hace nada más. También lo enciende una orden de la compu que no sea `?`. Para la compu no hay mensaje nuevo: apagado se ve como el brazo levantado. Si se corta la corriente, al volver arranca encendido. Apagado gasta unos 30 mA: muchos power bank se cortan solos con tan poco, y entonces hay que encenderlos con su propio botón.
- Vista en el otro código: se calcula con la posición leída. Los saltos se siguen contando, y marcando en rojo, según lo leído. Si el disco todavía no se identificó, se muestra lo leído. Al encender arranca mostrando lo leído.
- La pantalla dice siempre en qué código están las luces y cuántas cambiaron la última vez: con Gray es siempre 1 y con binario natural llega a 8.
- Los dos códigos se llaman igual en todos lados: "Natural" y "Gray". Es lo que dicen los discos.
- Brazo levantado: el motor frena solo y la pantalla lo avisa. Al volver el brazo, el disco retoma. Se reconoce porque `raw` queda en 0 mucho más tiempo que lo que dura la posición 0.
- El tipo de disco se reconoce solo, en una vuelta como mucho. Si es de otro tipo que el anterior, `saltos` y `vueltas` vuelven a 0.
- En pausa y en cámara lenta el disco para cerca del centro de una posición, donde los ocho sensores leen bien.
- En los modos pausa y cuadro la pantalla se apaga sola a los 5 minutos; el motor y las luces siguen. Vuelve con cualquier pulsador (esa primera pulsación solo la enciende), al levantar o bajar el brazo, o con una orden de la compu. En clase y en cámara lenta no se apaga.
- Pilas bajas: el Nano mide su propia tensión contra su referencia interna de 1,1 V, sin usar ningún pin. Promedia unos 3 segundos. Con menos de 3,9 V, la pantalla dice "Pilas bajas" 2 segundos de cada 16, en cualquier modo, y deja de avisar cuando pasa de 4,1 V. La referencia puede venir corrida un 10 %: el aviso sale entre 3,5 y 4,3 V, y nunca con la fuente. Para la compu no hay mensaje nuevo.
- Las ocho luces muestran `raw`, o la vista en el otro código, con el peso 128 a la izquierda. Son blanco cálido. En un salto, las que están prendidas se ponen rojas por un instante; las apagadas siguen apagadas. Si en el cuadro los saltos vienen a menos de 0,4 segundos, quedan rojas de corrido: un rojo que parpadea más rápido le puede hacer mal a alguien con epilepsia fotosensible.

## 8. Materiales y piezas agregadas

| Pieza | Material |
|---|---|
| Marco | PLA beige |
| Discos | PLA de color adelante, PLA negro atrás |
| Centro de cada disco | PLA negro con letras de PLA blanco |
| Bloque de sensores | PETG negro |
| Plato | PETG negro |
| Brazo | PETG gris |
| Tapa trasera, abrazadera del motor, pulsadores, marquito de la pantalla, pies y puente para las pilas | PETG negro |
| Difusor de las luces | PLA blanco o natural |

- PLA y PETG no se pegan entre sí: nunca van juntos en una misma pieza.
- Lo que frena el infrarrojo es el pigmento, no el plástico, y no todos los negros lo frenan. Se confirma con `prueba_sensor`, poniendo la parte negra de un disco ya impreso entre el LED y el sensor.
- El brazo puede ser de cualquier color: los ocho LED están siempre encendidos, así que solo tienen que tapar el disco y el bloque de sensores.
- Colores: panel beige, disco Gray naranja, disco natural azul, centro negro con letras blancas, brazo gris, pulsadores negros con "01" (código) y "»" (velocidad) grabados.
- Plato: lámina negra de 0,8 mm apoyada en el panel, detrás del disco. Las ranuras se ven negras y se disimula el bloque de sensores.
- Centro del disco: dice "GRAY" o "NATURAL", y debajo "8 bits". Base negra de 0,4 mm y letras blancas de 0,4 mm en relieve. El disco trae los mismos números grabados, así que se lee también sin el centro.
- Disco de repuesto: bolsillo detrás de la tapa trasera, 8 mm más de fondo.
- Tornillos y tuercas: M3 de cabeza Allen, y cada uno con su tuerca. La tuerca entra de costado por una ranura y queda atrapada sin girar; enfrente hay un agujerito de 2 mm para empujarla con un clip y sacarla. Ningún tornillo muerde el plástico. Están todos en `medidas.json`, bloque `tornilleria`.
- Para las pilas hay un puente optativo que calza en los dos pies y lleva el portapilas, de hasta 71 × 66 × 20 mm.
- La tapa trasera lleva cuatro tornillos: tres en las esquinas y el cuarto en (91, −36), porque la placa principal ocupa la esquina de abajo a la derecha.
- Para colgarlo, la tapa trasera tiene dos ojales con un asiento más hondo al final: la cabeza del tornillo cae ahí y, para salir, el cuadro tiene que subir 12 mm. Las medidas están en `medidas.json`, bloque `colgado`, y de ahí sale la plantilla para la pared (`comun/plantilla_pared.py`).
- Texto del frente: "Un bit a la vez", como parámetro fácil de cambiar. El texto y los números de las luces van en negro.

## Cambios

- 1.10 (26/12/2026): las piezas se imprimen desde dos archivos, uno por material, con los colores para el AMS lite, y ya no hay que imprimir piezas de prueba. El lugar de las tuercas queda en 5,6 mm entre caras, una medida que ya anduvo impresa. No cambia ninguna medida, pin ni mensaje.
- 1.9 (26/12/2026): las 15 tuercas pasan a ir atrapadas, y la base del brazo se atornilla desde el frente. Se agregan la abrazadera del motor, que lleva sus dos tuercas, y el puente para las pilas. El cuadro puede andar con cuatro AA por la ficha de 5 V, y la pantalla avisa cuando quedan pocas. En `medidas.json` se agregan `tornilleria` y `pilas`. No cambian las placas, los pines, los mensajes ni nada del disco y los sensores.
- 1.8 (25/12/2026): las ocho luces dejan de ser una tira WS2812B y pasan a ser 16 LED comunes de 3 mm, ocho blancos cálidos y ocho rojos, con un MAX7219 y en su propia placa, que se une a la principal con cinco patitas soldadas. Cambian tres pines: D10 es la carga del chip, y los pulsadores pasan a D11 y D12, que comparten con los datos y el reloj. En `medidas.json` se agregan `placa_luces` y `colgado`, y se van `luces.tira` y `cables.luces`. No cambian los mensajes, ni nada del disco, el brazo, el motor y los sensores.
- 1.7 (25/12/2026): el cuadro va a quedar siempre enchufado, así que se alimenta con una fuente de 5 V y 1 A por una ficha soldada en la placa, al lado del USB, que queda como segunda entrada. Las dos placas pasan a piezas comunes, sin nada de montaje superficial, con un puente de alambre. Cambian de lugar los cables de las luces. En `medidas.json` se agregan `alimentacion`, `cables` y dos zonas de la placa. No cambian los pines, los mensajes ni nada del disco, el brazo y las luces.
- 1.6 (25/12/2026): el motor gasta cerca del doble de lo supuesto. En modo clase prende una bobina por vez, y así el cuadro no pasa de 445 mA. No cambian los pines, los mensajes ni las medidas.
- 1.5 (25/12/2026): queda la pantalla OLED con dos pulsadores. La pantalla se corre 4 mm a la izquierda, con el mismo margen que las luces, y pasa a las medidas del módulo común (35,4 × 33,5 mm). Su hueco en el marco deja entrar módulos de hasta 36 × 34 mm, y sigue hasta el borde de atrás para que no se traben en la esquina redonda. La esquina de abajo a la derecha de la placa principal va cortada a 45°, 4 mm. Los dos pulsadores juntos apagan el cuadro, y hay un plan B si los sensores reciben poca luz. No cambian los pines, los mensajes ni nada del disco, el brazo y las luces.
- 1.4 (24/12/2026): aclaraciones de lo que el Nano y la app ya hacen (`Z`, `?`, `R`, `err`, saltos al mover el brazo, luces rojas de corrido, dónde para el disco), disco natural azul y una sola palabra para cada código. En `medidas.json` se agregaron los tornillos de la tapa y de la base del brazo, tal como ya estaban en las piezas. No cambió ninguna medida, pin ni mensaje.
- 1.3 (24/12/2026): el pulsador A pasa de Gray a binario y, apretado, cambia de modo; mensaje y orden `V`. Las luces son ámbar. Lo anterior sigue igual.
- 1.2 (24/12/2026): el plato queda fijo, centro del disco con letras blancas, y el bolsillo pasa de 7 a 8 mm porque ese centro suma 0,8 mm.
- 1.1 (24/12/2026): disco de dos capas, materiales, bolsillo para el disco de repuesto, plato opcional y pantalla que se apaga sola. No cambió ninguna medida, pin ni mensaje anterior.
