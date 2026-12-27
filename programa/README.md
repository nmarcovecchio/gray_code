# Programa del cuadro

- [prueba_sensor](prueba_sensor/prueba_sensor.ino): prueba un LED infrarrojo con un sensor. **Esta hay que hacerla sí o sí, antes de soldarlos.** La podés hacer ya, sobre la mesa, con un Uno o un Nano y sin nada impreso.
- [prueba_motor](prueba_motor/prueba_motor.ino): optativa. Dice si tu motor es el de 5 V y si anda bien solo con el USB. Se hace con el Uno y la plaquita verde del motor.
- [prueba_luces](prueba_luces/prueba_luces.ino): prende de a uno los 16 LED de la placa de las luces. Es para revisarla recién soldada, antes de unirla a la principal. Anda con un Uno o un Nano.
- [cuadro_gray](cuadro_gray/cuadro_gray.ino): el programa del cuadro.

Las conexiones de las tres pruebas están al principio de cada programa.

## Cargarlo

1. Abrí el archivo `.ino` con el Arduino IDE.
2. En **Herramientas**, elegí la placa y el puerto: **Arduino Nano**, o **Arduino Uno** si hacés una prueba con el Uno.
3. Apretá **Subir**. Si no puede conectarse, en **Herramientas > Procesador** elegí **ATmega328P (Old Bootloader)**: lo usan muchos clones.

La app y el Arduino IDE no pueden usar el puerto a la vez: desconectá la app antes de subir. En otra compu hay que instalar la librería **U8g2**.

## Los pulsadores

| | Un toque | Más de un segundo |
|---|---|---|
| **01** (A en la placa), código | Pasa las luces y la pantalla al otro código: de Gray a natural, o al revés | Cambia de modo: cuadro, clase, cámara lenta, pausa |
| **»** (B en la placa), velocidad | Cambia la velocidad. En cámara lenta avanza una posición | Pone en cero los saltos y las vueltas |
| **Los dos juntos** | Nada | Apaga el cuadro. Un toque de cualquiera lo prende como estaba |

- **De noche no hace falta desenchufarlo.** Apagado no gira, y quedan a oscuras las luces, la pantalla y el brazo. Adentro solo sigue despierto el Nano, con su propia lucecita. Si se corta la corriente, al volver arranca prendido.
- **Con un power bank:** apagado, el cuadro gasta tan poco que muchos se cortan solos. Ahí los pulsadores no lo pueden prender: apretá el botón del power bank.
- **A pilas:** cuando queda poco, la pantalla dice **Pilas bajas** dos segundos cada tanto. Cargalas o cambialas, porque con menos luz las lecturas empiezan a fallar. Para guardarlo usá la llave del portapilas: apagado con los pulsadores sigue gastando unos 30 mA. El aviso se ajusta con `PILAS_BAJAS_MV`; con 0 no avisa nunca.
- **Arriba, la pantalla dice** en qué código están las luces, Gray o Natural, y cuántas cambiaron en el último paso: con Gray siempre 1, con el natural hasta 8. Los saltos son siempre los del disco puesto, aunque las luces muestren el otro código.
- **Cámara lenta** muestra lo que lee el disco al lado de dónde está de verdad. Una lectura falsa queda un momento con los colores invertidos. Si todavía no sabe dónde está el cero, antes da una vuelta.
- **Para cambiar el disco**, corré el brazo: el motor frena solo. Al volver el brazo, arranca y reconoce el disco en unos segundos.
- **Si lo encendés con el brazo corrido**, el motor se mueve un poquito cada 10 segundos. Es para darse cuenta de cuándo vuelve el brazo.
- En cuadro y en pausa **la pantalla se apaga a los 5 minutos**. El primer toque solo la enciende. El tiempo se cambia con `PANTALLA_MINUTOS`; con 0 no se apaga nunca.
- **Para dejarlo siempre andando**, usá el modo **cuadro**: es el que menos calienta y menos gasta el motor. El programa puede quedar encendido meses: está probado con sus relojes internos dando la vuelta, a los 49 días y al año. Y si un chispazo del motor le desacomoda la pantalla, se arregla sola en unos segundos.

## La primera vez

Lo que se ajusta está al principio de `cuadro_gray.ino`, con su explicación.

1. **Sensores.** Sin disco y con el brazo puesto, las ocho luces tienen que estar prendidas. Tapá los sensores de a uno: el de afuera apaga la luz de la derecha y el de adentro, la de la izquierda.
2. **Sentido.** Con un disco puesto, de frente, tiene que girar como las agujas del reloj. Si va para el otro lado, la pantalla lo avisa: cambiá `SENTIDO_DE_GIRO` a `-1`.
3. **Cero.** Dejá que el disco dé dos vueltas y pasá a cámara lenta. Con el disco quieto, los dos números tienen que coincidir: si los sensores están apenas corridos, el programa se acomoda solo. Si el del disco es siempre uno más, poné `DESFASE_DEL_CERO` en `-16`. Si es siempre uno menos, en `16`.
4. **Ruido y calor.** En modo cuadro, probá bajar `BOBINAS_MS` a 3 o a 2: menos ruido y menos calor. Si el disco se traba o no arranca, subilo.
5. **Luces.** `BRILLO_LUCES` cambia el brillo, de a 16, y `ROJO_VECES`, cuánto más fuerte es el rojo de los saltos. Con el disco natural se ponen rojas dos veces por segundo: si en casa molesta, poné `ROJO_EN_CUADRO` en `false`. A 2 rpm o más quedan rojas de corrido, a propósito: un rojo que parpadea tan rápido le puede hacer mal a alguien con epilepsia.

## Si algo no anda

| Qué pasa | Qué mirar |
|---|---|
| No prende nada | Puede estar apagado: tocá un pulsador. Con un power bank, apretá también su botón. Con pilas, mirá la llave del portapilas |
| No sale de "¿Qué disco es?" | No anda el sensor de afuera. Es el cuadrito de la derecha |
| "Brazo levantado" con el brazo puesto | No llega luz: revisá los dos cables del brazo. Para que pruebe otra vez, tené apretado **01** un segundo |
| El motor vibra y no gira, o todo se reinicia | Le falta corriente. Si está a pilas, cargalas o cambialas. Si está solo con el USB, enchufá también la fuente de 5 V: pueden ir las dos juntas, salvo que en la prueba de la hoja 11 de la guía de armado el USB solo haya dado 5 V o más. Si ya estaba con la fuente, medila con el motor andando: tiene que dar entre 4,8 y 5,3 V |
| "Pilas bajas" con pilas recién cargadas, o sin pilas | Le llegan menos de 4,3 V. Con pilas, fijate que el diodo sea el que corresponde: 1N5819 para las recargables, 1N4007 para las alcalinas. Sin pilas, medí la fuente o el USB con el motor andando |
| A 8 rpm zumba, se frena o cuenta saltos con el disco Gray | Al motor no le da la fuerza para ir tan rápido. En `cuadro_gray.ino`, sacá el 80 de `OPCIONES_CLASE`; en la app, no pases de 5 rpm. O poné `UNA_BOBINA_EN_CLASE` en `false`: tiene más fuerza, pero gasta el doble y necesita la fuente |
| Cuenta saltos con el disco Gray | Si fue una sola vez, alguien movió el brazo: poné los contadores en cero. Si sigue, hay un sensor corrido de su lugar o con poca luz |
| La imagen sale corrida, con puntitos en un borde | La pantalla es del otro tipo: en `pantalla.ino` cambiá `SH1106` por `SSD1306` |
| La imagen sale cabeza abajo | Poné `PANTALLA_AL_REVES` en `true` |
| Todo anda, pero no prende ninguna luz | Las cinco patitas que unen las dos placas: repasá las soldaduras. Si sigue igual, probá la placa de las luces con `prueba_luces` |
| Una luz se pone roja cuando las otras están blancas | Esos dos LED están cambiados de lugar en la placa de las luces |

## Las pruebas

El cuadro todavía no está armado, así que el programa se probó en la compu: la lógica, con miles de discos simulados, y el programa ya compilado, en un Nano simulado con su motor, su disco, su pantalla y sus luces. Para repetirlo:

```powershell
powershell -ExecutionPolicy Bypass -File programa\pruebas\probar.ps1
```

Las pruebas suponen los valores de fábrica. Si cambiaste alguno, puede protestar la que lo mira: por ejemplo, "pulsadores" si sacaste el 80.

En [ejemplos](ejemplos/) está lo que recibe la compu, línea por línea: un arranque y tres vueltas con cada disco, un cambio de disco y las luces pasando de un código al otro. Sirve para probar la app sin el cuadro.
