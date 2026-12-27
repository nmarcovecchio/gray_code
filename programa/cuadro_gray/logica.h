/*
  LÓGICA DEL CUADRO CÓDIGO GRAY

  Acá están las cuentas: pasar del código a la posición, contar los saltos,
  reconocer el disco, encontrar el cero y darse cuenta de que levantaron el
  brazo. No usa nada de Arduino, así se puede probar en la compu
  (ver programa/pruebas).

  Palabras que se repiten:
    lectura   los ocho bits que ven los sensores, de 0 a 255 (1 = pasa la luz)
    posición  en cuál de los 256 lugares está el disco
    mp        contador de medios pasos del motor
    mpv       medios pasos por vuelta, multiplicados por 10 (40760 = 4076,0)
*/

#ifndef LOGICA_H
#define LOGICA_H

#include <stdint.h>

// ---------------------------------------------------------------- discos

const uint8_t DISCO_SIN_IDENTIFICAR = 0;
const uint8_t DISCO_NATURAL = 1;
const uint8_t DISCO_GRAY = 2;

// ---------------------------------------------------------------- cuentas

// El código Gray de una posición: 70 -> 101.
uint8_t codigoGray(uint8_t posicion);

// Al revés, la posición de un código Gray: 101 -> 70.
uint8_t posicionDeGray(uint8_t codigo);

// La posición que indica una lectura, según el disco que esté puesto.
uint8_t posicionDe(uint8_t lectura, uint8_t disco);

// Al revés, el código de una posición: natural o Gray.
uint8_t codigoDe(uint8_t posicion, uint8_t disco);

// En cuántos bits se diferencian dos códigos.
uint8_t bitsDistintos(uint8_t a, uint8_t b);

// Cuánto hay que girar para ir de una posición a otra por el camino más
// corto, de -128 a 127. De 255 a 0 hay +1.
int8_t diferencia(uint8_t desde, uint8_t hasta);

// Hay un salto cuando la posición no pasa a la vecina.
bool esSalto(uint8_t antes, uint8_t despues);

// La posición que corresponde según lo que giró el motor desde el cero.
uint8_t posicionReal(int32_t mp, int32_t mpCero, uint16_t mpv);

// Si ya pasaron esos minutos. Con 0 minutos, nunca.
bool pasaronLosMinutos(uint8_t minutos, uint32_t milisegundos);

// ---------------------------------------------------------------- cambios

// Un cambio en la lectura, tal como lo anota la interrupción.
struct Cambio {
  uint32_t muestra;   // número de muestra en que apareció
  int32_t mp;         // contador de medios pasos en ese momento
  uint8_t lectura;    // los ocho bits nuevos
  bool hueco;         // antes de este se perdieron otros
};

// ---------------------------------------------------------------- lector

// Lo que avisa Lector::cambio(). Pueden venir los dos juntos.
const uint8_t HUBO_SALTO = 1;
const uint8_t HUBO_CERO = 2;

// Sigue al disco: recibe cada cambio de lectura y sabe en qué anda.
class Lector {
 public:
  // ---- lo que se sabe en este momento (solo para leer) ----
  uint8_t lectura;        // la última
  uint8_t disco;          // sin identificar, natural o Gray
  bool brazoLevantado;
  bool ceroConocido;      // ya pasó por el cero, así que se sabe la posición real
  bool vioElCero;         // lo vio desde que se prendió, aunque hayan levantado el brazo
  int32_t mpCero;         // contador en el último paso por el cero
  uint16_t mpv;           // medido con el propio disco, vuelta a vuelta
  uint32_t saltos;        // desde la última puesta a cero
  uint32_t vueltas;       // desde la última puesta a cero

  void iniciar(uint16_t mpvInicial, int8_t desfaseDelCero);

  // Para cada cambio de lectura, en orden. Devuelve HUBO_SALTO y HUBO_CERO.
  uint8_t cambio(const Cambio &nuevo, uint32_t milisegundos);

  // Para llamar seguido, aunque no cambie nada: es lo que nota el brazo.
  void revisar(int32_t mp, uint32_t milisegundos);

  // DISCO_NATURAL o DISCO_GRAY para fijarlo; DISCO_SIN_IDENTIFICAR para que
  // lo reconozca solo.
  void elegirDisco(uint8_t cual);

  void contadoresEnCero();

  // Vuelve a creer que el brazo está puesto, hasta que se demuestre lo contrario.
  void suponerBrazoPuesto(int32_t mp);

  // Para cuando apagan o prenden el cuadro. Es como si levantaran el brazo, hasta
  // que vea luz por un rato.
  void quedarseSinLuz(uint32_t milisegundos);

  // ---- preguntas ----
  int16_t posicion() const;             // -1 si no se sabe qué disco es
  int16_t real(int32_t mp) const;       // -1 hasta el primer cero
  int8_t error(int32_t mp) const;       // posición menos real; 0 si falta alguna
  bool vaAlReves() const;               // la lectura baja cuando tendría que subir

  // Cuántos bits cambiaron a la vez en el último paso de una posición a la de al
  // lado, contados en natural o en Gray. 0 si todavía no dio ninguno.
  uint8_t cambiaron(uint8_t codigo) const;

  // Medios pasos desde mp hasta el centro de una posición: 0 es la actual,
  // 1 la siguiente. Parado en el centro, la lectura queda firme.
  int16_t hastaElCentro(int32_t mp, uint8_t cuantasMas) const;

  // Con el brazo levantado se ve lo mismo que en la posición 0: todo oscuro.
  // Si el disco quedó ahí, al bajar el brazo no nos enteraríamos. Para saberlo
  // tiene que haber visto el cero alguna vez.
  bool convieneCorrerse(int32_t mp) const;

 private:
  int8_t desfase;            // corrección del cero, en medios pasos
  uint8_t discoElegido;      // el que fijó el usuario, o sin identificar
  uint8_t ultimoDisco;       // el último reconocido, para saber si lo cambiaron

  bool hayAnterior;          // hay una lectura anterior con la que comparar
  int32_t mpLectura;         // desde cuándo está la lectura actual
  uint32_t msLectura;

  int8_t empiezaTarde;       // para saber dónde parar: ver mirarMargen()
  int8_t terminaTemprano;
  int8_t corrimiento;

  uint32_t saltosFirmes;     // la cuenta cuando la lectura era confiable
  uint8_t seguidas;          // cuántas veces seguidas avanzó justo una posición
  uint8_t firme;             // la última lectura que duró un buen rato
  uint8_t bajadas;           // cuántas veces seguidas bajó una posición

  uint8_t llegada;           // la posición a la que llegó en el último paso
  int8_t sentido;            // para dónde gira: 1 o -1
  int8_t ultimoPaso;         // para dónde fue el último paso, o 0 si no hubo

  bool haySubida;            // para reconocer el disco con la pista de afuera
  int32_t mpSubida;
  int32_t mpBajada;
  uint8_t candidato;
  uint8_t votos;

  bool ceroAVerificar;       // vio pasar un cero y espera confirmarlo
  int32_t mpAVerificar;
  uint8_t vueltasMedidas;

  int32_t mpVisto;           // para saber si el motor está quieto
  uint32_t msMovimiento;
  uint32_t msLuz;            // desde cuándo ve luz
  bool seApagoQuieto;        // la lectura cayó a 0 con el motor parado

  bool revisarSalto(uint8_t antes, uint8_t ahora);
  void mirarSentido(uint8_t antes, int32_t giro);
  void mirarPaso(uint8_t antes, uint8_t ahora, int32_t giro);
  bool eraConfiable(int32_t mp, uint32_t milisegundos) const;
  void reconocerDisco(uint8_t antes, uint8_t ahora, int32_t mp);
  void fijarDisco(uint8_t cual);
  bool buscarCero(uint8_t antes, uint8_t ahora, int32_t mp);
  void anotarCero(int32_t mp);
  void mirarMargen(int32_t mp);
  int16_t hastaLaMitad(int32_t mp, uint8_t cuantasMas) const;
  void empezarReconocimiento();
  void notarMovimiento(int32_t mp, uint32_t milisegundos);
  bool puedeEstarOscuro(int32_t mp) const;
  void seLevantoElBrazo();
};

#endif
