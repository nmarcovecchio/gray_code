# Piezas impresas del cuadro

![El cuadro desarmado, con el nombre de cada pieza](imagenes/desarmado.png)

Más dibujos: [de frente](imagenes/frente.png), [en la mesa](imagenes/mesa.png) y [de atrás](imagenes/atras.png).

**Para verlas en 3D acá mismo**, abrí cualquier STL de [`piezas/`](piezas/): GitHub lo muestra y se puede girar. **Para modificarlas**, en [`step/`](step/) están las mismas piezas en STEP, que abren Fusion, FreeCAD y casi cualquier programa de diseño. El modelo original, escrito en texto, está en [`fuente/`](fuente/).

**Para armar el cuadro**, seguí [la guía con dibujos](../../guia/guia-armado.pdf). El orden de todo el trabajo está en [ARMADO.md](../../ARMADO.md).

## Qué imprimir

Son dos archivos, uno por material. Abrilos con Bambu Studio: ya vienen laminados, una cama atrás de otra, con los colores puestos para el AMS lite. **No hay piezas de prueba**: podés mandar todo de una, en el orden que quieras.

| [`imprimir/cuadro_pla.3mf`](imprimir/cuadro_pla.3mf) | Colores | Tiempo | Filamento |
|---|---|---|---|
| Cama 1: disco Gray | Naranja y negro | 1 h 52 min | 39 g |
| Cama 2: marco | Beige y negro | 5 h 11 min | 173 g |
| Cama 3: difusor de las luces | Blanco | 20 min | 4 g |
| Cama 4: centros de los dos discos | Negro y blanco | 20 min | 4 g |
| Cama 5: disco natural | Azul y negro | 2 h 6 min | 38 g |

| [`imprimir/cuadro_petg.3mf`](imprimir/cuadro_petg.3mf) | Color | Tiempo | Filamento |
|---|---|---|---|
| Cama 1: bloque de sensores | Negro | 32 min | 7 g |
| Cama 2: plato | Negro | 41 min | 17 g |
| Cama 3: dos pies, abrazadera del motor, marquito de la pantalla y dos botones (01 = código, » = velocidad) | Negro | 1 h 57 min | 45 g |
| Cama 4: tapa trasera | Negro | 3 h 27 min | 94 g |
| Cama 5: base, brazo y tapa del brazo | Gris | 52 min | 13 g |
| Cama 6: puente para las pilas, **optativo** | Negro | 1 h 13 min | 27 g |

Son unas 17 horas y cuarto y unos 435 g, según Bambu Studio, sin contar el puente. Está pensado para la A1 con boquilla de 0,4, capas de 0,2 mm y la bandeja PEI texturada. **Nada lleva soportes.**

- **El perfil de cada material ya está cargado:** «Generic PETG» y «Generic PLA». Sirven para cualquier marca. Si tu rollo tiene su propio perfil en Bambu Studio, podés elegirlo y tocar **Laminar**.
- **Rollos de PLA:** beige, negro, naranja y blanco. Con esos cuatro salen las camas 1 a 4. Para la 5, cambiá el naranja por el azul.
- **Rollos de PETG:** negro y gris.
- **Al mandar cada cama**, fijate que cada color apunte al rollo que corresponde. Si alguna aparece sin laminar, tocá **Laminar**: los ajustes ya están puestos.
- **La torrecita** que sale al costado de las camas de dos colores es para limpiar la boquilla. Se tira.
- **Los cuatro redondeles** finitos en las puntas de la tapa trasera y del puente evitan que se levanten de la cama. Arrancalos con la mano.
- **Conviene empezar por la cama 1 de cada archivo.** Apenas salen, probá el disco en el eje del motor y un sensor en el bloque. Si algo queda flojo o muy justo, alcanza con corregir esa pieza.
- **Los botones** están hechos para pulsadores de 6 × 6 × 5 mm. Si ponés otros, que tengan entre 4,6 y 5,3 mm de alto, desde la base de plástico hasta la punta del botoncito.

**El marco es la más larga. Antes de mandarla:**

- **Medí la pantalla, si ya la tenés.** Entran las de hasta 36 × 34 mm, con las patas arriba, centradas y a 2 mm del borde. Si la tuya es más grande o las tiene en otro lado, primero hay que agrandar el hueco. Si todavía no llegó, podés imprimirlo igual: la más común mide 35,4 × 33,5 mm.
- **Medí la ficha de 5 V, si ya la tenés.** Su frente puede medir hasta 9,5 mm de ancho y 11 mm de alto. La común, que se llama DC-005, mide 9 × 11 y entra.
- **Si cambiás algo y volvés a laminar,** mirá la capa 4 en la vista previa: los ocho agujeros de las luces tienen que verse abiertos.

## Qué tiene que ser negro

El **bloque de sensores**, el **plato**, la **tapa trasera** y la **parte de atrás de los discos** tapan la luz infrarroja. No todos los negros la frenan. Se ve en un minuto, sin imprimir nada aparte: con [`prueba_sensor`](../../programa/prueba_sensor/prueba_sensor.ino) andando, poné la parte negra del disco entre el LED y el sensor. Tiene que decir TAPADO.

Nunca juntes PLA y PETG en una misma pieza, porque no se pegan.

## Antes de armar

- **Hilos:** el PETG los hace. Limpiá las ocho ranuras del bloque de sensores con una aguja fina, sin agrandarlas, y miralas a trasluz. Hacelo **antes de soldar los sensores**, porque después quedan tapadas.
- **Abrazadera del motor:** entra a presión por atrás de las orejas del motor, con la abertura hacia el cable. Lleva las dos tuercas que sujetan el motor y el plato.
- **Marquito de la pantalla:** va pegado con dos gotitas en la pestaña. Dejalas secar bien antes de poner la placa.
- **Botones:** poné el costado plano de uno contra el del otro. Así no se dan vuelta y los símbolos quedan derechos. Con la placa ya atornillada, apretalos: tienen que hacer clic.
- **Pies:** calzan en el borde de abajo, a 1,5 cm de cada costado. Más adentro chocan con la tapa, y más afuera, con uno de sus tornillos.
- **Puente para las pilas (optativo):** une los dos pies y lleva acostado un portapilas de 4 AA. Levantalo unos 5 mm, pasá cada punta por la ventana de atrás de un pie y bajalo. Hacelo antes de apoyar el cuadro en los pies.
- **Difusor:** no lleva pegamento. Va con los tubos hacia atrás, y lo sujeta la placa de las luces.
- **Centros:** poné dos escarbadientes en los agujeritos para alinear cada uno con su disco. Pegalo solo por fuera del aro chico: adentro está la lámina que aprieta el eje y tiene que moverse. Los discos también tienen los números grabados, así que andan sin el centro.

## Colores

Marco beige, disco Gray naranja, disco natural azul, centros negros con letras blancas, brazo gris y lo demás negro. El color del natural lo elegís vos. Para cambiar cualquiera alcanza con poner otro filamento, salvo en lo que tiene que ser negro y en el difusor.

En el marco, el negro es el fondo de las letras. También deja una línea negra muy fina en el bisel.

## Una pieza sola

En `piezas/` está cada una suelta, en 3MF y en STL, por si tenés que repetir alguna. `montaje.json` dice dónde va cada STL en el cuadro armado.

**Los 3MF** ya traen los ajustes, pero son para cambiar el rollo a mano, sin el AMS. La impresora frena sola: en su pantalla tocá **Unload**, cambiá el rollo, tocá **Load** hasta que salga limpio el color nuevo y después **Resume**.

| Pieza | Empezás con | Cuando frena |
|---|---|---|
| Marco | Beige | Capa 4 (0,6 mm): poné negro. Capa 6 (1,0 mm): volvé al beige |
| Discos | El color | Capa 6 (1,0 mm): poné negro. Es obligatorio |
| Centros | Negro | Capa 3 (0,4 mm): poné blanco |

**Los STL** vienen apoyados del lado correcto. Los ajustes los ponés vos:

| Pieza | Contra la cama | Paredes | Relleno |
|---|---|---|---|
| Marco | El frente | 3 | 15 %, con 5 capas macizas abajo |
| Tapa trasera | La cara de adentro | 3 | 20 % |
| Pie (hacé dos) | De costado | 3 | 20 % |
| Brazo | El frente | 3 | 30 % |
| Discos, marquito y botones | El frente | 3 | 100 % |
| Bloque de sensores | El frente | 4 | 100 % |
| Plato | El frente | 2 | 100 % |
| Centros | La cara de atrás | 2 | 100 % |
| Difusor | La punta de los tubos | 3 | 100 % |
| Tapa del brazo | La cara de atrás | 3 | 100 % |
| Base del brazo | La cara de atrás | 4 | 100 % |
| Abrazadera del motor | La cara que apoya en las orejas del motor | 4 | 40 % |
| Puente para las pilas | La cara de abajo | 3 | 100 % |

## Tornillos y tuercas

14 M3×10, 1 M3×35, 14 tuercas M3 y 1 autofrenante. Los tornillos son de cabeza Allen (DIN 912) y las tuercas, las comunes (DIN 934).

Ningún tornillo muerde el plástico. Cada tuerca entra de costado en su ranura, con una punta hacia adentro, hasta el fondo. Ahí queda atrapada y no gira.

Enfrente de cada ranura hay un agujerito de 2 mm: **para sacar la tuerca, empujala por ahí con un clip.** Las dos del motor salen con la abrazadera en la mano, fuera del motor.

## Para colgarlo

La tapa trasera tiene dos ojales, como los de un router. Van dos tornillos de pared, y [la plantilla de papel](plantilla-pared.pdf) te marca dónde:

| Qué | Medida |
|---|---|
| Entre uno y otro | 174 mm, a la misma altura |
| Hacia abajo, desde donde quieras el borde de arriba | 28 mm |
| Cabeza | De 7 a 9 mm |
| Rosca | Hasta 4,5 mm |
| Cuánto queda salido de la pared, contando la cabeza | Entre 8 y 9 mm. **Nunca más de 9** |

Sacale los pies, meté las dos cabezas en los agujeros redondos, bajá el cuadro y soltalo. Cada cabeza cae en un asiento hundido y queda trabada. Para sacarlo, apoyá la parte de arriba contra la pared y levantalo.

El asiento lo frena, pero no lo ata: para cambiar el disco, que alguien sostenga el marco, o descolgalo primero.

Conviene que alguien con experiencia revise el diseño antes de usarlo.
