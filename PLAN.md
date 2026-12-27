# Plan del cuadro

Lo que se decidió, qué hay que comprar, cómo está hecho cada cosa y qué conviene vigilar. Qué es y cómo se ve está en [el README](README.md); el orden de trabajo, en [ARMADO.md](ARMADO.md).

Versión 7, del 26/12/2026: último repaso antes de comprar e imprimir. Todo está probado solo en la compu. Todavía no se imprimió, fresó ni cargó nada de verdad.

## Lo que se decidió

- Dos discos intercambiables de 8 bits: el Gray, naranja; el natural, azul.
- Brazo tipo tocadiscos. Se gira hacia la derecha y el disco sale sin destornillar nada.
- Arduino Nano y un motor 28BYJ-48.
- Pantallita OLED de 1,3" y dos botones, por el aire vintage. No va pantalla táctil.
- Ocho luces grandes debajo del disco, una por bit, con dos LED comunes de 3 mm cada una: uno blanco cálido y uno rojo, que prende cuando hay un salto.
- Panel beige con el texto "Un bit a la vez", plato negro, centro de los discos negro con letras blancas y brazo gris.
- El disco que no está puesto se guarda detrás del cuadro.
- Un botón pasa las luces de un código al otro y cambia de modo. El otro cambia la velocidad y pone los contadores en cero. Los dos juntos lo apagan.
- En casa va a 1 vuelta por minuto, y la pantalla se apaga sola a los 5 minutos. Las luces siguen.
- En casa queda siempre enchufado, con una fuente de 5 V. En la escuela anda con cuatro pilas AA, el USB de la compu o un power bank.
- Cada tuerca queda atrapada en su lugar, con medidas que ya anduvieron impresas, y sale empujándola con un clip por un agujerito.
- No se imprimen piezas de prueba. Lo que hay que probar sí o sí son tres cosas, y están en [ARMADO.md](ARMADO.md).

## Lista de compras

**Ya tenés:** los fototransistores LPT2021 (contá que haya ocho), los LED infrarrojos del prototipo, el pack de LED de 3 mm de colores, el motor, los tornillos y tuercas M3, PLA de varios colores, PETG negro y gris, y los pulsadores de 6 × 6 × 5 mm. También el ULN2003A: es el integrado de la plaquita verde del motor, que está en un zócalo y sale haciendo palanca parejo.

**Para comprar**

- [ ] **Fuente de 5 V**, de 1 A o más, con plug redondo de 5,5 × 2,1 mm y el + en el centro. Las de 5 V 2 A son las más comunes y sirven igual. Como va a quedar siempre enchufada, elegí una de marca y con sello de seguridad eléctrica. **Nunca de 9 o 12 V**: usan el mismo plug y queman todo
- [ ] Ficha hembra para plaqueta **DC-005**, de 5,5 × 2,1 mm y tres patas. Se suele vender de a tres
- [ ] Chip **MAX7219CNG**, en formato **DIP-24**: es el que maneja las luces. No sirven el **CWG**, ni los que dicen SOP o SMD, ni los módulos ya armados. También viene en los kits de matriz de LED 8×8 para soldar uno mismo. Pedí dos, por las dudas
- [ ] Arduino Nano V3 con **ATmega328P** y CH340, con los pines sin soldar. No sirven los que dicen 168P o LGT8F328P
- [ ] Cable USB para ese Nano, de los que pasan datos y no solo cargan. Si es USB-C, que del otro lado sea USB-A: algunos clones no prenden con un cable de C a C
- [ ] Pantalla OLED de 1,3" I2C (SH1106), de 4 pines en el orden **GND, VCC, SCL, SDA**. Hasta 36 × 34 mm. Mejor blanca que azul: va más con el beige y las luces cálidas. Y mejor si trae los pines ya soldados
- [ ] Un motor 28BYJ-48 de **5 V**, de repuesto. Si la etiqueta del tuyo dice 12 V, este hace falta sí o sí
- [ ] Resistencias comunes de 1/4 W: 4 de 100 Ω, 2 de 1 kΩ, 1 de 33 kΩ y 8 de 10 kΩ. En lugar de las ocho podés usar una red **A103J**, de 9 patas
- [ ] Para probar los LED y los sensores, dos resistencias más: una de 220 Ω (sirve de 150 a 330) y una de 10 kΩ
- [ ] 2 capacitores cerámicos **multicapa** de 100 nF (dicen 104), con las patas a 5 mm y de hasta 7 mm de alto. Los de disco son más altos, y el de las luces no entra parado
- [ ] 1 electrolítico de 220 µF, de 10 V o más y hasta 8 × 12 mm. Va acostado
- [ ] Zócalo DIP-16, conector JST-XH **macho para plaqueta**, recto y de 5 pines (B5B-XH-A), y zócalo hembra de 4 pines, de paso 2,54 y 8,5 mm de alto. Si viene de 40, se corta
- [ ] Para las pilas: un **portapilas de 4 AA**, con tapa, llave y plug de 5,5 × 2,1 mm con el + en el centro, de hasta 71 × 66 × 20 mm. Y un diodo **1N5819** si vas a usar recargables, que es lo que conviene, o **1N4007** para alcalinas
- [ ] Cuatro AA recargables, de 2000 mAh o más, y su cargador
- [ ] 3 placas vírgenes de cobre, simple faz, de 10 × 15 cm y **1,5 o 1,6 mm de espesor**. Se usan dos; la otra es por si la principal sale mal
- [ ] Por las dudas, 10 LED infrarrojos de 3 mm y **940 nm**, de los que emiten: son transparentes o celestes. El cuadro usa ocho, y alguno de los del prototipo puede salir flojo
- [ ] Cable fino de dos colores, 20 cm de cada uno, para el brazo. Sirven los de protoboard, cortados
- [ ] Alambre para los puentes: 24 mm forrado. Para los demás sirven las puntas que les sobran a las resistencias

**Para la CNC, fijate que tengas:** 3 o 4 puntas en V de 30° y 0,1 mm, y **fresas** rectas de 0,8, 1,0 y 2,0 mm, que son las azules del kit MC40A. Mechas comunes no, porque la de 1,0 también corta de costado. Lo demás está en [la guía de fresado](placas/pdf/guia-fresado.pdf).

**De la mesa, fijate que tengas:** estaño, pegamento instantáneo, cinta negra, cartulina negra, lija fina, dos escarbadientes, un clip, una aguja fina y seis cablecitos macho-hembra, para las pruebas con el Uno.

**Tornillos que se usan:** 14 M3×10, 1 M3×35, 14 tuercas comunes y 1 autofrenante, de cabeza Allen, con llave de 2,5 mm. Si lo colgás, sumá dos tornillos de pared, con cabeza de 7 a 9 mm y rosca de hasta 4,5, y dos tacos de 6 mm.

## Cómo está hecho

**Piezas.** Los discos llevan 1 mm de color adelante y 1,4 mm de negro atrás, que es el que tapa la luz. El bloque de sensores es una pieza negra aparte, así el marco puede ser de cualquier color.

**Placas.** La principal lleva el Nano, los ocho sensores, el ULN2003, la pantalla y la ficha de 5 V. La de las luces va adelante, y se une con cinco patitas soldadas. La tercera, chiquita, va dentro del brazo. Cables quedan solo tres: el del motor y los dos del brazo.

**Programa.** Mueve el motor, lee los ocho sensores al mismo tiempo, reconoce solo qué disco pusiste y cuenta los saltos. Si levantás el brazo, el disco se detiene. Cuando quedan pocas pilas, avisa en la pantalla.

**App.** Dibuja el disco, los bits y una línea de tiempo con cada lectura falsa.

Las medidas, los pines y los mensajes que comparten las cuatro partes están en [comun/acuerdo-tecnico.md](comun/acuerdo-tecnico.md), y el corte a escala, en [comun/vista.svg](comun/vista.svg).

## Lo que hay que vigilar

- **Luz justa.** En el peor caso el sensor recibe unas dos veces la luz que necesita. La cuenta es con un LED infrarrojo común, porque no se sabe el modelo de los del prototipo. Por eso, antes de soldarlos, los ocho LED y los ocho sensores se pasan por [prueba_sensor](programa/prueba_sensor/prueba_sensor.ino), acostados sobre la mesa y a 2 cm. Ahí llega cerca de la mitad de la luz que va a haber en el cuadro: si con eso dan menos de 1 V, en el cuadro sobra.
- **Filamento y luz infrarroja.** La frena el pigmento, no el tipo de plástico, y hay negros que la dejan pasar. Se ve con la misma prueba: con la parte negra de un disco en el medio, tiene que decir TAPADO.
- **Patas de los sensores.** La más corta tiene 12 mm y alcanza: asoma 1,4 mm para soldar. Cortalas recién después de soldar. La pata larga es el emisor, al revés de lo que uno espera.
- **La fuente.** Con todo al máximo el cuadro pide unos 600 mA, así que con 1 A sobra. No lleva ninguna protección: antes de enchufarla por primera vez, medila. Tiene que dar de 4,9 a 5,4 V, con el + en el centro.
- **El USB solo.** El de una compu da 500 mA. Los motores como este que midieron otras personas gastan cerca del doble de lo que dice su hoja de datos: 170 mA por cada bobina prendida. Por eso en modo clase el programa prende una por vez, y el cuadro no pasa de 400 mA.
- **Las pilas.** Con cuatro recargables de 2000 mAh las cuentas dan unas 9 horas en modo cuadro y 6 en modo clase. Con alcalinas, entre 3 y 5. Llevan un diodo en el cable rojo, y cada tipo de pila pide el suyo: [la guía de armado](guia/guia-armado.pdf) muestra cómo va. Sin el diodo, las alcalinas nuevas pasan de 6 V.
- **El desgaste del motor.** Andando siempre, son más de 500.000 vueltas por año con engranajes de plástico. No hay un dato firme de cuánto duran: conviene tener uno de repuesto.
- **El motor.** En el prototipo no se movía con el USB del Uno y con otra fuente anduvo: por eso el cuadro lleva la de 5 V. Fijate que la etiqueta del motor diga 5 V, porque hay uno igual de 12. Si no se lee, [prueba_motor](programa/README.md) te lo dice.
- **Ruido y calor del motor.** La caja puede amplificar el zumbido. Se ajusta con el cuadro armado.
- **Medidas de la pantalla.** Cambian según el vendedor. Medila cuando llegue, antes de fresar la placa principal: tiene que entrar en 36 × 34 mm, con las patas arriba, centradas y a 2 mm del borde.

## Fuentes

La idea y los discos del prototipo: [Parametric Rotary Encoder, de fpetrac](https://www.thingiverse.com/thing:1957311), con licencia CC BY-NC, sin uso comercial. Sensor: hoja de datos del [LPT2021-PF](https://www.alldatasheet.com/datasheet-pdf/pdf/322412/LIGITEK/LPT2021-PF.html). Pantalla: [hoja de datos del DM-OLED13-637](https://cdn.shopify.com/s/files/1/0264/7629/files/DM-OLED13-637_Datasheet.pdf) y [plano de Pololu](https://www.pololu.com/product/3760). Consumo del motor: [medición con 5 V](https://hackaday.io/project/206490-psu-ext/log/250454-step-motor-current-and-power-profiling), [otra medición](https://github.com/mgesteiro/steppers) y [resistencia de varios motores](https://github.com/scottbez1/splitflap/wiki/Motor-info). Luz infrarroja y filamentos: [estudio de la Universidad Estatal de Montana](https://scholarworks.montana.edu/items/9d24c694-f877-43cc-9ac5-a53e2f4a421b/full) y [estudio en PLoS ONE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0253181).
