# App del Cuadro Código Gray

Muestra en vivo lo que lee el cuadro y marca en rojo los saltos del binario natural.

## Abrirla

Doble clic en [cuadro-gray.html](cuadro-gray.html), con Chrome o Edge. No hay que instalar nada ni tener internet.

Arranca con un **simulador** que hace de cuadro, así que ya la podés usar.

## Conectar el cuadro

1. Enchufá el cuadro al USB y cerrá el Arduino IDE.
2. Tocá **Conectar el cuadro** y elegí en la lista el que dice **USB-SERIAL CH340**. La CNC usa el mismo chip: si aparecen dos, desenchufá la CNC.
3. Esperá unos segundos. El cuadro arranca de nuevo y reconoce el disco solo.

La próxima vez, tocá el mismo botón. Si está enchufado en el mismo lugar, ya no pregunta cuál es.

## Una clase en cinco pasos

1. **El disco natural.** Poné el modo **Clase**. El disco gira parejo, pero a cada rato aparece en rojo un número que no va. En el papel, cada pico rojo es un salto.
2. **Dónde falla.** Abrí **Pasos que más fallan**. Cuantos más bits cambian juntos, más saltos hay. Tocá **127 → 128**.
3. **Por qué falla.** Ese paso se ve en cámara lenta. Tienen que cambiar los ocho bits, pero no cambian todos en el mismo instante, y en el medio se leen números falsos. Para hacerlo con el disco, tocá **Cámara lenta** cuando ande por 110 y avanzá con **▶▶**.
4. **El disco Gray.** En el simulador, tocá la funda naranja. En el cuadro, girá el brazo hacia la derecha, cambiá el disco y volvé a poner el brazo. Ahora da la vuelta entera sin un salto, porque en cada paso cambia una sola luz. Con **Luces en Natural** se ve que en binario cambiarían hasta ocho.
5. **Los dos juntos.** Abrí **Natural y Gray**. En el simulador, mové además la **Desalineación** de los sensores: en cero no falla ninguno. Cuanto más corridos están, más tiempo lee mal el natural. El Gray sigue en cero.

## Teclas

| Tecla | Qué hace |
|---|---|
| Espacio | Pausa y sigue |
| ← → | Mueve el disco medio paso del motor |
| Mayúscula + ← → | Mueve el disco una posición |
| C | Cambia el código de las luces, como el pulsador Código del cuadro |
| 0 | Pone los saltos en cero |
| F | Pantalla completa |

## Si algo no anda

| Qué pasa | Qué mirar |
|---|---|
| No aparece en la lista | Probá con otro cable USB: algunos solo cargan |
| "No se pudo abrir el puerto" | Lo está usando otro programa, casi siempre el Arduino IDE |
| "No contesta" | Ese puerto es de otro aparato, o al Nano le falta el programa del cuadro |
| Se queda en "Reconociendo el disco" | El disco tiene que estar girando y con el brazo puesto |
| Dice "Brazo levantado" y el brazo está puesto | El cuadro puede estar apagado: tocá uno de sus botones. Si está prendido, esperá diez segundos. Si sigue igual, revisá los dos cables del brazo |

**Descargar datos** guarda en Descargas una planilla para Excel con todas las lecturas.
