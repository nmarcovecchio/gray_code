# Piezas de prueba: optativas

**No hace falta imprimirlas.** Para saber si un LED y un sensor sirven alcanza con [`prueba_sensor`](../../../programa/prueba_sensor/prueba_sensor.ino), sobre la mesa y sin nada impreso.

Quedan acá por si algún sensor no anda y querés ver por qué: la base sostiene el LED y el sensor en el lugar exacto que tienen en el cuadro.

| Archivo | Material | Qué trae | Tiempo |
|---|---|---|---|
| `1_petg_negro.3mf` | El PETG negro del bloque de sensores | Base, puente y regla (14 g) | 46 min |
| `2_pla_de_los_discos.3mf` | El PLA de los discos | Regla y muestras del eje (9 g) | 29 min |

Van con capas de 0,2 mm, boquilla de 0,4 y **sin soportes**. En el archivo de PLA la impresora frena sola a 1,0 mm: ahí tocá **Unload**, poné el negro, tocá **Load** hasta que salga limpio y después **Resume**. Los `.stl` son las mismas piezas sueltas: la regla y las muestras van 100 % macizas.

## Armar

1. Limpiá las ranuras y los agujeros con una aguja fina, sin agrandarlos.
2. Deslizá el puente sobre la base hasta que traben las dos uñas. Para sacarlo, apretalas.
3. Meté el sensor desde atrás en el canal del medio, marcado 8. Tiene que hacer tope.
4. Meté el LED desde adelante en el agujero del medio. La pestaña apoya en el puente.
5. Pasá la regla por el hueco, entre el LED y el sensor.
6. Conectá todo como dice `prueba_sensor`. Apoyalo de costado y tapá la parte de atrás del sensor con cinta negra.

## Qué mirar

| Prueba | Cómo | Bien si |
|---|---|---|
| Ranura | Una ranura de la regla enfrente, en los canales 7, 8 y 9 (0,7, 0,8 y 0,9 mm). El cuadro usa el 8 | Menos de 1 V |
| Opacidad | Cada escalón enfrente: 0,8, 1,2, 1,6, 2,0 y 2,4 mm, con las dos reglas | Más de 4 V |
| Agujero del sensor | Probalo en los agujeros 3,1, 3,2 y 3,3. El cuadro lleva 3,4, para que entren los ocho a la vez | Entra con la mano en el de 3,3 |
| Eje del motor | Probalo en A, B y C, entrando por atrás. El cuadro usa el B | Entra firme y no se inclina |

- En el disco, el negro tiene 1,4 mm: es el escalón de 2,4.
- El bloque de sensores tiene 1 mm de PETG: alcanza si la regla de PETG ya da más de 4 V en el escalón de 0,8.
- Si anduvo mejor otra medida, alcanza con corregir esa pieza.
