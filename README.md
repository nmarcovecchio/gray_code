<p align="center">
  <img src="imagenes/portada.webp" alt="El cuadro colgado en la pared: el disco naranja gira, el brazo lo lee y ocho luces muestran la posición" width="100%">
</p>

<p align="center">
  <a href="#qué-muestra">Qué muestra</a> ·
  <a href="#cómo-está-hecho">Cómo está hecho</a> ·
  <a href="#las-placas">Placas</a> ·
  <a href="#las-piezas-impresas">Piezas impresas</a> ·
  <a href="#lista-de-partes">Lista de partes</a> ·
  <a href="#el-programa">Programa</a> ·
  <a href="#la-app">App</a> ·
  <a href="#cómo-hacerlo">Cómo hacerlo</a> ·
  <a href="#para-la-clase">Clase</a>
</p>

Un cuadro de 20 × 20 cm con aspecto de tocadiscos. Un disco de 15 cm gira, y un brazo con luz infrarroja lee en qué posición está. En casa decora y marca su posición. En clase muestra por qué los sensores que miden giros usan código Gray y no el binario de siempre.

| Para armarlo | Para imprimir | Para fresar | Para dar clase |
|:---:|:---:|:---:|:---:|
| [**Guía de armado**](guia/guia-armado.pdf)<br>PDF, 30 hojas con dibujos | [**PLA**](3d/cuadro/imprimir/cuadro_pla.3mf) y [**PETG**](3d/cuadro/imprimir/cuadro_petg.3mf)<br>Dos archivos, once camas | [**Guía de fresado**](placas/pdf/guia-fresado.pdf)<br>PDF, con los archivos listos | [**Recorrido con ejercicios**](CLASE.md)<br>y [la app](app/README.md) para el proyector |

> **Cómo está hoy.** Está todo diseñado y revisado en la compu, pero todavía no se imprimió, fresó ni cargó nada de verdad. Por eso las imágenes del cuadro y de las placas son dibujos hechos con sus archivos, no fotos. Conviene que alguien con experiencia revise el diseño antes de usarlo.

## Qué muestra

Los dos discos giran igual y los leen los mismos ocho sensores. Con el natural, en unos 100 de los 256 pasos el cuadro lee números que no van, y las luces quedan rojas. Con el Gray, en ninguno.

<p align="center">
  <img src="imagenes/natural-y-gray.webp" alt="Una vuelta con cada disco: el natural suma 244 saltos y el Gray, ninguno" width="100%">
</p>

**Por qué pasa.** Los ocho sensores tendrían que ver el borde en el mismo instante, y siempre hay alguno corrido unas décimas de milímetro. De 127 a 128, en natural cambian los ocho bits: por un ratito algunos ya son los del número nuevo y otros todavía los del viejo. En Gray, entre dos posiciones vecinas cambia siempre un solo bit, así que no hay mezcla posible.

<p align="center">
  <img src="imagenes/por-que-falla.svg" alt="El paso de 127 a 128 en cámara lenta: con el disco natural se leen siete números falsos en el medio, y con el Gray ninguno" width="100%">
</p>

| En una vuelta de 256 posiciones | Natural | Gray |
|---|:---:|:---:|
| Bits que cambian, en total | 510 | 256 |
| Pasos en los que cambia más de uno a la vez | 128 | 0 |
| De 127 a 128, y de 255 a 0 | los 8 | 1 |
| Saltos en la animación, con sensores corridos hasta 0,2 mm | 244 | 0 |

## Cómo está hecho

<p align="center">
  <img src="imagenes/armado.webp" alt="Las piezas del cuadro, sueltas, se van juntando hasta quedar armado" width="100%">
</p>

<p align="center">
  <img src="imagenes/esquema.webp" alt="Esquema: la luz de los ocho LED infrarrojos pasa o no por las ranuras del disco, la ven los ocho sensores y el Arduino Nano recibe ocho bits. El Nano mueve el motor, prende las ocho luces, escribe en la pantalla OLED y habla por USB con la app. Los dos botones van al Nano" width="100%">
</p>

- **Los discos se cambian sin herramientas.** El brazo se corre como el de un tocadiscos, el motor frena solo y el cuadro reconoce qué disco le pusiste. El que no se usa se guarda atrás.
- **Una luz grande por bit**, con un LED blanco cálido y uno rojo: el rojo prende cuando hay una lectura falsa.
- **Tres cables en total**: el del motor y los dos del brazo. Lo demás va en las placas.
- **Se cuelga de dos tornillos**, como un router, o se apoya con dos pies.
- **Con una fuente de 5 V** queda siempre enchufado. En la escuela anda con cuatro pilas AA, el USB de la compu o un power bank.

## Las placas

Son tres, de una sola cara y con piezas comunes de patas. Salen de dos placas vírgenes de 10 × 15 cm, en una CNC Genmitsu 3018-PROVer V2.

<p align="center">
  <img src="imagenes/placas.webp" alt="Las tres placas dando una vuelta: de un lado las piezas y del otro el cobre" width="100%">
</p>

| Principal, 90 × 99,5 mm | Luces, 126 × 32,6 mm | Brazo, 48 × 13 mm |
|---|---|---|
| El Nano, los ocho sensores, el ULN2003A, la pantalla, los dos botones y la ficha de 5 V | Las ocho luces y el MAX7219 que las maneja | Los ocho LED infrarrojos |
| [KiCad](placas/principal/) · [circuito](placas/pdf/esquema-principal.pdf) | [KiCad](placas/luces/) · [circuito](placas/pdf/esquema-luces.pdf) | [KiCad](placas/brazo/) · [circuito](placas/pdf/esquema-brazo.pdf) |

<p align="center">
  <img src="imagenes/placa-principal.webp" alt="La placa principal, del lado de las piezas y del lado del cobre, con el nombre de cada parte" width="100%">
</p>
<p align="center">
  <img src="imagenes/placa-luces.webp" alt="La placa de las luces, de los dos lados" width="100%">
</p>
<p align="center">
  <img src="imagenes/placa-brazo.webp" alt="La placa del brazo, de los dos lados" width="100%">
</p>

<details>
<summary><b>Ver los tres circuitos</b></summary>
<br>
<a href="placas/pdf/esquema-principal.pdf"><img src="imagenes/circuito-principal.webp" alt="Circuito de la placa principal" width="100%"></a>
<a href="placas/pdf/esquema-luces.pdf"><img src="imagenes/circuito-luces.webp" alt="Circuito de la placa de las luces" width="100%"></a>
<a href="placas/pdf/esquema-brazo.pdf"><img src="imagenes/circuito-brazo.webp" alt="Circuito de la placa del brazo" width="100%"></a>
</details>

**Así se fresan.** La animación sale de los mismos archivos que van a la máquina, que ya están listos para mandar desde Candle.

<p align="center">
  <img src="imagenes/fresado.webp" alt="El fresado de las dos placas vírgenes: surcos, limpieza, agujeros y contorno" width="100%">
</p>

[Guía de fresado](placas/pdf/guia-fresado.pdf) · [Archivos para la CNC](placas/fresar/) · [Gerber](placas/gerber/) · [Dibujo en tamaño real](placas/pdf/piezas-1a1.pdf) · [Cómo soldarlas y probarlas](placas/README.md)

## Las piezas impresas

Son dos archivos de Bambu Studio, uno por material, ya laminados y con los colores puestos para el AMS lite. Pensados para una Bambu Lab A1 con boquilla de 0,4. **Nada lleva soportes, y no hace falta imprimir pruebas.**

<p align="center">
  <a href="3d/cuadro/README.md"><img src="imagenes/camas.webp" alt="Las once camas, con el tiempo y el filamento de cada una" width="100%"></a>
</p>

Cada pieza está también suelta, en [STL](3d/cuadro/piezas/) y en [STEP](3d/cuadro/step/). Abrí cualquier STL acá mismo y vas a poder girarla. Los detalles de cada una están en [la hoja de las piezas](3d/cuadro/README.md).

## Lista de partes

### Impresas

| | Pieza | Cuántas | | Pieza | Cuántas |
|:---:|---|:---:|:---:|---|:---:|
| <img src="imagenes/partes/marco.webp" width="72" alt=""> | **Marco**<br>PLA beige, con letras negras<br>[STL](3d/cuadro/piezas/marco.stl) · [STEP](3d/cuadro/step/marco.step) | 1 | <img src="imagenes/partes/tapa.webp" width="72" alt=""> | **Tapa trasera**<br>PETG negro<br>[STL](3d/cuadro/piezas/tapa_trasera.stl) · [STEP](3d/cuadro/step/tapa_trasera.step) | 1 |
| <img src="imagenes/partes/disco_gray.webp" width="72" alt=""> | **Disco Gray**<br>PLA naranja, negro atrás<br>[STL](3d/cuadro/piezas/disco_gray.stl) · [STEP](3d/cuadro/step/disco_gray.step) | 1 | <img src="imagenes/partes/disco_natural.webp" width="72" alt=""> | **Disco natural**<br>PLA azul, negro atrás<br>[STL](3d/cuadro/piezas/disco_natural.stl) · [STEP](3d/cuadro/step/disco_natural.step) | 1 |
| <img src="imagenes/partes/centro_gray.webp" width="72" alt=""> | **Centros de los discos**<br>PLA negro, con letras blancas<br>STL [Gray](3d/cuadro/piezas/centro_gray.stl) y [natural](3d/cuadro/piezas/centro_natural.stl) · STEP [Gray](3d/cuadro/step/centro_gray.step) y [natural](3d/cuadro/step/centro_natural.step) | 2 | <img src="imagenes/partes/difusor.webp" width="72" alt=""> | **Difusor de las luces**<br>PLA blanco<br>[STL](3d/cuadro/piezas/difusor_luces.stl) · [STEP](3d/cuadro/step/difusor_luces.step) | 1 |
| <img src="imagenes/partes/plato.webp" width="72" alt=""> | **Plato**<br>PETG negro<br>[STL](3d/cuadro/piezas/plato.stl) · [STEP](3d/cuadro/step/plato.step) | 1 | <img src="imagenes/partes/bloque.webp" width="72" alt=""> | **Bloque de sensores**<br>PETG negro<br>[STL](3d/cuadro/piezas/bloque_sensores.stl) · [STEP](3d/cuadro/step/bloque_sensores.step) | 1 |
| <img src="imagenes/partes/abrazadera.webp" width="72" alt=""> | **Abrazadera del motor**<br>PETG negro<br>[STL](3d/cuadro/piezas/abrazadera_motor.stl) · [STEP](3d/cuadro/step/abrazadera_motor.step) | 1 | <img src="imagenes/partes/marquito.webp" width="72" alt=""> | **Marquito de la pantalla**<br>PETG negro<br>[STL](3d/cuadro/piezas/marquito_pantalla.stl) · [STEP](3d/cuadro/step/marquito_pantalla.step) | 1 |
| <img src="imagenes/partes/brazo.webp" width="72" alt=""> | **Brazo**<br>PETG gris<br>[STL](3d/cuadro/piezas/brazo.stl) · [STEP](3d/cuadro/step/brazo.step) | 1 | <img src="imagenes/partes/brazo_tapa.webp" width="72" alt=""> | **Tapa del brazo**<br>PETG gris<br>[STL](3d/cuadro/piezas/brazo_tapa.stl) · [STEP](3d/cuadro/step/brazo_tapa.step) | 1 |
| <img src="imagenes/partes/base.webp" width="72" alt=""> | **Base del brazo**<br>PETG gris<br>[STL](3d/cuadro/piezas/brazo_base.stl) · [STEP](3d/cuadro/step/brazo_base.step) | 1 | <img src="imagenes/partes/botones.webp" width="72" alt=""> | **Botones**<br>PETG negro<br>STL [01](3d/cuadro/piezas/boton_a.stl) y [»](3d/cuadro/piezas/boton_b.stl) · STEP [01](3d/cuadro/step/boton_a.step) y [»](3d/cuadro/step/boton_b.step) | 2 |
| <img src="imagenes/partes/pies.webp" width="72" alt=""> | **Pies**<br>PETG negro<br>[STL](3d/cuadro/piezas/pie.stl) · [STEP](3d/cuadro/step/pie.step) | 2 | <img src="imagenes/partes/puente_pilas.webp" width="72" alt=""> | **Puente para las pilas, optativo**<br>PETG negro<br>[STL](3d/cuadro/piezas/puente_pilas.stl) · [STEP](3d/cuadro/step/puente_pilas.step) | 1 |

### Electrónica

| | Parte | Cuántas | | Parte | Cuántas |
|:---:|---|:---:|:---:|---|:---:|
| <img src="imagenes/partes/nano.webp" width="56" alt=""> | Arduino Nano, con ATmega328P | 1 | <img src="imagenes/partes/pantalla.webp" width="56" alt=""> | Pantalla OLED de 1,3", I2C, SH1106 | 1 |
| <img src="imagenes/partes/motor.webp" width="56" alt=""> | Motor 28BYJ-48, **de 5 V** | 1 | <img src="imagenes/partes/uln.webp" width="56" alt=""> | ULN2003A, con zócalo DIP-16 | 1 |
| <img src="imagenes/partes/max.webp" width="56" alt=""> | MAX7219CNG, en DIP-24 | 1 | <img src="imagenes/partes/sensor.webp" width="56" alt=""> | Fototransistor LPT2021, de 3 mm | 8 |
| <img src="imagenes/partes/led_ir.webp" width="56" alt=""> | LED infrarrojo de 3 mm, 940 nm | 8 | <img src="imagenes/partes/boton.webp" width="56" alt=""> | Pulsador de 6 × 6 × 5 mm | 2 |
| <img src="imagenes/partes/led_blanco.webp" width="56" alt=""> | LED blanco cálido de 3 mm | 8 | <img src="imagenes/partes/led_rojo.webp" width="56" alt=""> | LED rojo de 3 mm | 8 |
| <img src="imagenes/partes/red.webp" width="56" alt=""> | Red A103J, u ocho de 10 kΩ sueltas | 1 | <img src="imagenes/partes/r100.webp" width="56" alt=""> | Resistencia de 100 Ω | 4 |
| <img src="imagenes/partes/r1k.webp" width="56" alt=""> | Resistencia de 1 kΩ | 2 | <img src="imagenes/partes/r33k.webp" width="56" alt=""> | Resistencia de 33 kΩ | 1 |
| <img src="imagenes/partes/c104.webp" width="56" alt=""> | Capacitor multicapa de 100 nF | 2 | <img src="imagenes/partes/electrolitico.webp" width="56" alt=""> | Electrolítico de 220 µF, hasta 8 × 12 mm | 1 |
| <img src="imagenes/partes/ficha5v.webp" width="56" alt=""> | Ficha DC-005, de 5,5 × 2,1 mm | 1 | <img src="imagenes/partes/xh.webp" width="56" alt=""> | Conector JST-XH macho, de 5 pines | 1 |
| <img src="imagenes/partes/zocalo4.webp" width="56" alt=""> | Zócalo hembra de 4 pines | 1 | <img src="imagenes/partes/cables.webp" width="56" alt=""> | Cable fino de 20 cm, uno por color | 2 |
| <img src="imagenes/partes/virgen.webp" width="56" alt=""> | Placa virgen 10 × 15, de una cara | 2 | <img src="imagenes/partes/patitas.webp" width="56" alt=""> | Patitas que unen dos placas | 5 |

### Alimentación

| | Parte | Cuántas | | Parte | Cuántas |
|:---:|---|:---:|:---:|---|:---:|
| <img src="imagenes/partes/fuente.webp" width="56" alt=""> | **Fuente de 5 V**, 1 A o más<br>Plug de 5,5 × 2,1, con el + al centro | 1 | <img src="imagenes/partes/portapilas.webp" width="56" alt=""> | **Portapilas de 4 AA**<br>Optativo, con llave y el mismo plug | 1 |
| <img src="imagenes/partes/pilas_aa.webp" width="56" alt=""> | **Pilas AA recargables**<br>Solo si va a pilas | 4 | <img src="imagenes/partes/diodo.webp" width="56" alt=""> | **Diodo 1N5819**<br>Solo si va a pilas | 1 |

### Tornillos y tuercas

| | Parte | Cuántas | | Parte | Cuántas |
|:---:|---|:---:|:---:|---|:---:|
| <img src="imagenes/partes/m3x10.webp" width="56" alt=""> | Tornillo M3×10, Allen | 14 | <img src="imagenes/partes/tuerca.webp" width="56" alt=""> | Tuerca M3 | 14 |
| <img src="imagenes/partes/m3x35.webp" width="56" alt=""> | Tornillo M3×35, Allen | 1 | <img src="imagenes/partes/auto.webp" width="56" alt=""> | Tuerca M3 autofrenante | 1 |
| <img src="imagenes/partes/tornillo_pared.webp" width="56" alt=""> | Tornillo de pared, para colgarlo | 2 | <img src="imagenes/partes/llave.webp" width="56" alt=""> | Llave Allen de 2,5 mm | 1 |

Ningún tornillo muerde el plástico: cada tuerca queda atrapada en su lugar y sale empujándola con un clip.

Qué modelo comprar de cada cosa, y cuáles no sirven, está en [la lista de compras](PLAN.md#lista-de-compras).

## El programa

El [programa del Nano](programa/README.md) mueve el motor, lee los ocho sensores a la vez, reconoce el disco y cuenta los saltos. Trae además tres programas chiquitos para probar los LED, el motor y las luces antes de armar.

<p align="center">
  <img src="imagenes/pantallas.webp" alt="Ocho pantallas del cuadro: al prender, reconociendo el disco, con cada disco, una lectura falsa, el brazo levantado, la velocidad y pilas bajas" width="100%">
</p>

| Botón | Un toque | Apretado más de un segundo |
|:---:|---|---|
| **01** | Pasa las luces y la pantalla de un código al otro | Cambia de modo: cuadro, clase, cámara lenta y pausa |
| **»** | Cambia la velocidad. En cámara lenta avanza una posición | Pone en cero los saltos |
| **Los dos** | Nada | Apaga el cuadro. Un toque lo prende |

## La app

Muestra en vivo lo que lee el cuadro y marca en rojo cada lectura falsa. Es [un solo archivo](app/cuadro-gray.html): se baja, se abre con Chrome o Edge y anda sin instalar nada ni tener internet. Trae un simulador, así que se puede usar sin el cuadro.

<p align="center">
  <img src="imagenes/app.webp" alt="La app: con el disco natural aparecen saltos rojos, se cambia al Gray y no hay más" width="100%">
</p>

## Cómo hacerlo

<p align="center">
  <a href="guia/guia-armado.pdf"><img src="imagenes/guia-armado.webp" alt="Cinco hojas de la guía de armado" width="100%"></a>
</p>

1. **Imprimir** los dos archivos: [PLA](3d/cuadro/imprimir/cuadro_pla.3mf) y [PETG](3d/cuadro/imprimir/cuadro_petg.3mf). Son unas 17 horas y cuarto, en diez camas, más el puente de las pilas si lo querés.
2. **Comprar** lo que falte, con [la lista](PLAN.md#lista-de-compras).
3. **Probar los LED infrarrojos y los sensores** antes de soldarlos, con [este programa](programa/prueba_sensor/prueba_sensor.ino).
4. **Fresar** las placas, con [la guía de fresado](placas/pdf/guia-fresado.pdf). Antes, apoyar las piezas de verdad sobre [el dibujo en tamaño real](placas/pdf/piezas-1a1.pdf).
5. **Soldar, probar y armar**, con [la guía de armado](guia/guia-armado.pdf).

El orden completo, con lo que tiene que esperar a otra cosa, está en [ARMADO.md](ARMADO.md).

**Cuidado con la fuente.** Tiene que ser de 5 V y con el + en el centro. Las de 9 y 12 V usan el mismo plug y queman todo: medila antes de enchufarla.

## Para la clase

[CLASE.md](CLASE.md) trae un recorrido para dar con el cuadro, solo o con la app en el proyector: la pregunta, dónde se equivoca, los mismos sensores con el otro disco y por qué anda. Suma cómo armar el código Gray espejando, seis ejercicios con respuestas y un poco de historia.

## Qué hay en cada carpeta

| Carpeta | Qué tiene |
|---|---|
| [`3d/cuadro`](3d/cuadro/) | Las piezas del cuadro: camas, STL, 3MF, STEP, el modelo original y la plantilla para colgarlo |
| [`3d/gray_code`](3d/gray_code/) | Las del primer prototipo |
| [`placas`](placas/) | Los proyectos de KiCad, los archivos para la CNC, los Gerber y los PDF |
| [`programa`](programa/) | El programa del Nano, los tres de prueba y las pruebas automáticas |
| [`app`](app/) | La app de la compu |
| [`guia`](guia/) | La guía de armado, en PDF |
| [`comun`](comun/) | Las medidas, los pines y los mensajes que comparten todas las partes, y un control que revisa que coincidan |
| [`fotos`](fotos/) | Las fotos del prototipo |
| [`PLAN.md`](PLAN.md) | Lo que se decidió y por qué, la lista de compras y lo que hay que vigilar |

## Cómo empezó

<img src="imagenes/prototipo.jpg" align="right" width="46%" alt="El prototipo de 2025: el disco negro impreso, el motor, la plaquita con los sensores y una pantalla de dos renglones">

En 2025, con un Arduino Uno, una placa perforada, un disco impreso y muchos cables sobre la mesa. Era para mostrarles a los alumnos cómo lee un disco codificado, y quedó por la mitad. Esto es el mismo experimento, rehecho desde cero para que además quede lindo colgado.

La idea y los discos de aquel prototipo salen de [Parametric Rotary Encoder - Gray and Natural Code](https://www.thingiverse.com/thing:1957311), de **fpetrac**, con licencia Creative Commons BY-NC: se puede usar y modificar nombrando al autor, pero no vender. Sus archivos están en [`3d/gray_code`](3d/gray_code/README.md).
<br clear="right">

## Licencia

[**CC BY-NC 4.0**](LICENSE.md). Se puede fabricar, usar en clase, modificar y compartir, nombrando al autor y con el link a la licencia. No se puede vender ni usar para ganar plata. [Cómo nombrarlo y qué partes son de otros](LICENSE.md#cómo-nombrarlo).
