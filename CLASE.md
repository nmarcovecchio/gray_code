# Una clase con el cuadro

Se puede dar solo con el cuadro. Las luces se ven de lejos, pero la pantallita es chica: para mirarla, que se acerquen en grupos. Si hay proyector, sumá [la app](app/README.md), que muestra lo mismo en grande y en el mismo orden. Conectala antes de empezar, porque al conectarla el cuadro se reinicia.

**Llevá** el cuadro con los dos pies, los dos discos (uno va guardado atrás) y el portapilas con cuatro AA cargadas. El cable USB, solo si vas a usar la app; con él puesto no hacen falta las pilas. **Ponelo lejos del sol** y de las lámparas halógenas: traen infrarrojo y confunden a los sensores.

| Botón | Un toque | Apretado más de un segundo |
|---|---|---|
| **01** | Pasa las luces de un código al otro | Pasa al modo siguiente: cuadro, clase, cámara lenta, pausa y otra vez cuadro |
| **»** | Cambia la velocidad. En cámara lenta avanza una posición | Pone en cero los saltos |
| **Los dos juntos** | Nada | Apaga el cuadro. Un toque en cualquiera lo prende |

Al enchufarlo arranca en modo cuadro. Si la pantalla está apagada, la primera vez que apretás un botón solo la enciende. Si la pantalla dice **Pilas bajas**, cambialas antes de seguir: con poca luz las lecturas empiezan a fallar, y se confunden con los saltos. Al terminar, apagalo con la llave del portapilas.

También anda con un power bank. Si lo apagaste con los botones y no vuelve, es que el power bank se cortó solo porque gastaba muy poco: prendelo desde su botón.

## 1. La pregunta

Con el disco **natural** puesto, apretá **01** más de un segundo para pasar a modo clase. El disco gira parejo, pero las luces quedan rojas y el contador de saltos no para de subir.

> El disco nunca salta. ¿Por qué el cuadro lee números que no van?

## 2. Dónde se equivoca

1. Bajá a 1 rpm: son tres toques en **»**.
2. Cuando ande por **110**, mantené apretado **01** hasta que diga "Cámara lenta". El disco para unas seis posiciones después.
3. Arriba tiene que decir Natural. Si dice Gray, soltaste el 01 antes de tiempo: otro toque lo arregla, y probá de nuevo en la vuelta siguiente.
4. Avanzá con **»**, de a un toque, y esperá a que el disco pare. Que anoten cuántas luces cambian en cada paso; arriba, la pantalla lo dice. De 116 a 127 sale 1, 2, 1, 4, 1, 2, 1, 3, 1, 2, 1.
5. Pará en **127** y que lo piensen: ¿cuántas van a cambiar de 127 a 128? **Las ocho.**
6. Que miren la pantalla, y avanzá. Durante un segundo dice **¡Falsa!** y muestra lo que leyó en el medio. También puede haber salido antes, en cualquier paso en que cambia más de una.

Si te pasaste, volvé a modo clase y esperá la vuelta siguiente: es un minuto.

**La idea:** los ocho sensores tendrían que ver el borde en el mismo instante, y siempre hay alguno corrido unas décimas de milímetro. Por un ratito, algunos bits ya son los del número nuevo y otros todavía los del viejo. De 01111111 a 10000000, si se adelanta el de la izquierda se lee 11111111, que es **255**.

## 3. Los mismos sensores, con el disco Gray

1. Volvé a modo clase: **01** apretado tres veces, soltando entre una y otra.
2. Girá el brazo hacia la derecha: el disco frena solo. Cambialo y volvé el brazo.
3. Dejalo dar una vuelta: **cero saltos**, a cualquier velocidad. Los sensores siguen igual de corridos. Lo que cambió es el código.
4. Pasá a cámara lenta. Un toque en **01** muestra en las luces la misma posición en natural, sin tocar el disco. Que comparen cuántas cambian en cada código. Al terminar, otro toque.

Si preguntan por qué ahí no falla de 127 a 128: el cuadro lee Gray y recién después lo pasa a natural, cuando ya no hay mezcla.

## 4. Por qué anda

De una posición a la siguiente cambia un solo bit. No hay mezcla posible: en el borde se lee el número viejo o el nuevo, y los dos están bien.

| n | Natural | Gray | | n | Natural | Gray |
|---|---|---|---|---|---|---|
| 0 | 0000 | 0000 | | 8 | 1000 | 1100 |
| 1 | 0001 | 0001 | | 9 | 1001 | 1101 |
| 2 | 0010 | 0011 | | 10 | 1010 | 1111 |
| 3 | 0011 | 0010 | | 11 | 1011 | 1110 |
| 4 | 0100 | 0110 | | 12 | 1100 | 1010 |
| 5 | 0101 | 0111 | | 13 | 1101 | 1011 |
| 6 | 0110 | 0101 | | 14 | 1110 | 1001 |
| 7 | 0111 | 0100 | | 15 | 1111 | 1000 |

**Cómo se arma, espejando:** escribí la lista 0, 1. Debajo, copiala empezando por el último: 0, 1, 1, 0. A la primera mitad ponele un 0 adelante y a la copia, un 1: queda 00, 01, 11, 10. Repetí con esa lista hasta tener los bits que quieras.

**Cómo se pasa de natural a Gray:** el bit de la izquierda queda igual. Cada uno de los otros es el XOR de dos bits del natural: el que está en ese lugar y el que tiene a la izquierda. En el programa es `n ^ (n >> 1)`.

**Cómo se vuelve:** el de la izquierda queda igual. Cada uno de los otros es el XOR del bit de Gray que está en ese lugar con el bit natural que acabás de sacar.

## Ejercicios

1. Pasá a Gray, con 5 bits, el 20 y el 25.
2. Un disco Gray de 5 bits lee 11011. ¿En qué posición está?
3. ¿Cuántos bits cambian de 63 a 64 en natural? ¿Y en Gray?
4. De la última posición a la primera, de 255 a 0, ¿cuántos cambian en cada código? ¿Por qué importa en un disco?
5. Con 8 bits, ¿cuántos grados mide cada posición? ¿Cuántos bits hacen falta para distinguir medio grado?
6. Mirá cómo se numeran las columnas de un mapa de Karnaugh: 00, 01, 11, 10. ¿Qué código es?

**Respuestas**

1. El 20 es 10100 en natural y 11110 en Gray. El 25 es 11001 y 10101.
2. En la 18: en natural es 10010.
3. Siete en natural (00111111 a 01000000) y uno en Gray (00100000 a 01100000).
4. Ocho en natural y uno en Gray. En un disco, la última posición está al lado de la primera.
5. 360 / 256 = 1,4 grados. Para medio grado hacen falta 720 posiciones, o sea 10 bits (1024).
6. Gray. Por eso dos casilleros vecinos difieren en una sola variable y se pueden agrupar.

## Para contar

- **Dónde se usa:** en sensores que dicen en qué ángulo está un eje, como los de robots, máquinas CNC, antenas y veletas. Saben la posición apenas se encienden. (El cuadro a veces dice "Buscando el cero", pero es para compararse con el motor: el disco no lo necesita).
- **Los números del disco:** en una vuelta, los bits del natural cambian 510 veces, y los del Gray, 256. En la mitad de los pasos del natural cambia más de uno a la vez.
- **El nombre:** Frank Gray trabajaba en los laboratorios Bell. Pidió la patente en 1947, se la dieron en 1953, y él lo llamaba "código binario reflejado", por cómo se arma. La idea es más vieja: hay un código parecido en los telégrafos de Baudot, de la década de 1870.

Fuentes de la historia: [la patente de Gray](https://patents.google.com/patent/US2632058) y [Gray code, en Wikipedia](https://en.wikipedia.org/wiki/Gray_code).
