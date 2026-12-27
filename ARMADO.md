# Armar el cuadro

**La guía con dibujos está en PDF: [guia/guia-armado.pdf](guia/guia-armado.pdf).** Tiene cómo soldar cada placa, cómo probarlas, el armado en ocho pasos, las pilas, los botones y qué mirar si algo no anda.

Acá está lo que une todo: qué hacer primero y qué tiene que esperar.

Todavía no se imprimió ni se fresó nada: está todo revisado en la compu, y este va a ser el primero de verdad. Las piezas impresas van todas de una, sin pruebas. Lo que sí hay que probar está más abajo, y son tres cosas.

## Qué hacer, y qué tiene que esperar

| | Qué | Detalle | Cuándo |
|---|---|---|---|
| 1 | Imprimir todo: dos archivos | [Piezas](3d/cuadro/README.md) | Ya |
| 2 | Pedir las compras | [PLAN.md](PLAN.md) | Ya: es lo que más tarda |
| 3 | Probar los LED infrarrojos y los sensores, con el Uno | [prueba_sensor](programa/prueba_sensor/prueba_sensor.ino) | Ya, si tenés las dos resistencias: si alguno sale malo, lo sumás al pedido. Y siempre antes de soldarlos |
| 4 | Fresar las tres placas | [Guía de fresado](placas/pdf/guia-fresado.pdf) | Cuando lleguen las compras: antes se apoyan las piezas sobre el papel |
| 5 | Soldarlas | Guía de armado, hojas 6 a 10, y [Placas](placas/README.md) | La principal necesita el bloque de sensores y el marco, ya impresos. La del brazo, su tapa |
| 6 | Probarlas en la mesa | Guía de armado, hojas 11 a 13 | A medida que las sueldes. La última, la de la hoja 12, se hace con el brazo impreso |
| 7 | Armar | Guía de armado, desde la hoja 14 | Con todo lo anterior listo |

## Lo que hay que probar sí o sí

1. **Los ocho LED infrarrojos y los ocho sensores, antes de soldarlos.** Con el Uno, dos resistencias y [prueba_sensor](programa/prueba_sensor/prueba_sensor.ino), sobre la mesa. Los LED ya trabajaron en el prototipo y alguno puede estar flojo, y hay sensores que vienen con las patas al revés.
2. **Que cada pieza comprada entre en su lugar, antes de fresar.** Se apoyan sobre [el dibujo en tamaño real](placas/pdf/piezas-1a1.pdf), impreso en papel.
3. **La fuente, antes de enchufarla.** Con el tester: de 4,9 a 5,4 V, con el + en el centro.

El motor ya anduvo en el prototipo: fijate nada más que su etiqueta diga 5 V, y no 12. Si no se lee, [prueba_motor](programa/prueba_motor/prueba_motor.ino) te lo dice.

Y tres cosas que conviene hacer **antes de soldar**, porque después cuesta mucho más:

- **Separar los LED de las luces: ocho blancos cálidos y ocho rojos.** Si los de tu pack son transparentes, apagados son todos iguales. Prendelos de a uno con los 5 V del Uno y la resistencia de 220 Ω, con la pata larga al +. Elegí ocho blancos que brillen parecido.
- **Cargarle el programa al Nano**, enchufado solo. Si está fallado o no es el modelo correcto, te enterás a tiempo.
- **Limpiar las ocho ranuras del bloque de sensores** con una aguja fina y mirarlas a trasluz. Los sensores las tapan.

## Tornillos y tuercas

La tuerca entra de costado por su ranura, con una punta adelante, y queda atrapada: no gira ni se cae. Para sacarla, empujala con un clip por el agujerito de enfrente.

| Dónde va | Tornillo | Tuerca |
|---|---|---|
| Plato y motor | 2 M3×10, desde el frente | Dos comunes, en la abrazadera del motor |
| Base del brazo | 2 M3×10, desde el frente | Dos comunes, en el marco |
| Eje del brazo | 1 M3×35, desde el frente | Autofrenante, en el marco |
| Placa de las luces | 2 M3×10, desde atrás | Dos comunes, en sus postes |
| Placa principal | 4 M3×10, desde atrás | Cuatro comunes, en sus postes |
| Tapa trasera | 4 M3×10, desde atrás | Cuatro comunes, en sus postes |

En total, 14 M3×10, 1 M3×35, 14 tuercas comunes y 1 autofrenante. Todos con cabeza Allen: una sola llave, de 2,5 mm.

## Los ocho pasos, en corto

![El cuadro visto de atrás, sin la tapa, con los tornillos de cada paso](comun/armado.svg)

El dibujo es **de atrás**, sin la tapa, y los números son los pasos. En el texto, izquierda y derecha son siempre mirando el cuadro de frente.

1. **Las 15 tuercas.** Van todas ahora, con el marco vacío. La autofrenante, con el anillo de plástico hacia vos.
2. **Plato y motor.** El plato va en el frente y el motor atrás, con el cable hacia la izquierda. La abrazadera lo abraza, y dos M3×10 desde el frente aprietan todo junto.
3. **Brazo.** Se arma en la mano, con su placa y su tapa. La base se atornilla floja, los cables pasan por la ranura curva y el brazo se sujeta con el M3×35. Mirando desde atrás por la ventana inclinada, girá la base hasta que los ocho LED queden en el medio de la ranura, y recién ahí apretala.
4. **Luces y botones.** Con el marco boca abajo sobre dos libros: difusor, placa de las luces con sus dos tornillos apenas flojos, marquito pegado y botones.
5. **Placa principal.** Enchufá el motor, bajala pareja y poné sus cuatro tornillos. Apretá los dos de las luces. Después soldá las cinco patitas y los dos cables del brazo: el + va en el pad cuadrado.
6. **Primera prueba, sin disco y sin tapa.** Medí la fuente antes: de 4,9 a 5,4 V, con el + en el centro. Tienen que prender las ocho luces, y apagarse de a una al pasar una tirita de cartulina negra.
7. **Discos.** Pegá los centros, por fuera del aro chico. Hacé coincidir la parte chata del eje y empujá desde el centro. Con el primero puesto, hacé los ajustes de **La primera vez**, en la [guía del programa](programa/README.md).
8. **Tapa, y a su lugar.** Cuatro tornillos, y el otro disco se guarda atrás. En la mesa van los dos pies, con el puente entre ellos si va a pilas; en la pared, dos tornillos marcados con [la plantilla](3d/cuadro/plantilla-pared.pdf).

Si algo no cierra, la guía tiene una tabla en la hoja 29. Lo demás está en las tablas del [programa](programa/README.md) y de [la app](app/README.md).

Para verlo en la compu, abrí [la app](app/README.md). Para usarlo con los chicos está [la guía de clase](CLASE.md).
