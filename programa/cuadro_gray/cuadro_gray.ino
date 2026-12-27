/*
  CUADRO CÓDIGO GRAY

  Un disco con ocho pistas de ranuras gira delante de ocho sensores. Este
  programa mueve el motor, lee los sensores, muestra la posición en la
  pantallita y en ocho luces, y le cuenta todo a la compu por el USB.

  Placa: Arduino Nano. Librería: U8g2.

  Cómo está repartido (son las pestañas de arriba):
    cuadro_gray           los valores para ajustar, los modos y los pulsadores
    logica.h, logica.cpp  las cuentas: posición, saltos, qué disco es, el cero
    dibujos.h             el dibujo de los números de la pantallita
    luces                 las ocho luces
    mensajes              lo que se habla con la compu
    motor_y_sensores      la interrupción que lee los sensores y mueve el motor
    pantalla              el dibujo de la pantallita
    pilas                 avisa cuando les queda poco
*/

#include <U8g2lib.h>
#include <Wire.h>
#include "dibujos.h"
#include "logica.h"


// ====================================================================
//  VALORES PARA AJUSTAR
// ====================================================================

// Sentido de giro del motor: 1 o -1. Visto de frente, el disco tiene que girar
// como las agujas del reloj y los números tienen que subir. Si bajan, cambialo.
const int8_t SENTIDO_DE_GIRO = 1;

// Velocidad de cada modo al encender, en décimas de vuelta por minuto (10 es
// una vuelta por minuto). De 1 a 80.
const uint8_t VELOCIDAD_CUADRO = 10;
const uint8_t VELOCIDAD_CLASE = 30;
const uint8_t VELOCIDAD_LENTA = 2;       // un poco más de un segundo por posición
const uint8_t VELOCIDAD_BUSQUEDA = 50;   // la vuelta para encontrar el cero

// Las velocidades que recorre el pulsador B, de menor a mayor.
const uint8_t OPCIONES_CUADRO[] = {5, 10, 20, 30};
const uint8_t OPCIONES_CLASE[] = {10, 30, 50, 80};

// Desfase del cero, en medios pasos del motor (una posición son 16). El cero se
// toma cuando se tapa la pista de adentro. Si ese sensor está un poco corrido, el
// programa se acomoda solo. Si está muy corrido, en cámara lenta el disco lee
// siempre un número más que el real: poné -16. Si lee siempre uno menos, poné 16.
const int8_t DESFASE_DEL_CERO = 0;

// Plan B, por si en la prueba de un sensor la luz da justa. No se suelda la fila de
// resistencias de 10 k (RN1) y acá se pone true, para usar las que el Nano trae
// adentro: así alcanza con 2 a 5 veces menos luz. Pero los sensores también ven
// más la que se cuela. Sirve solo si en la prueba, tapado, da más de 4,7 V.
const bool RESISTENCIAS_DEL_NANO = false;

// Cuánto quedan prendidas las bobinas en cada paso del modo cuadro, en
// milisegundos. Menos es más silencioso y más fresco. Si el motor pierde pasos
// o no arranca, subilo.
const uint8_t BOBINAS_MS = 4;

// En modo clase el motor gira sin parar. Con true prende una bobina por vez: gasta
// la mitad y calienta menos, y para mover el disco le sobra fuerza. Con false tiene
// algo más, pero entonces no alcanza el USB de la compu: enchufá la fuente.
const bool UNA_BOBINA_EN_CLASE = true;

// Brillo de las luces, de 0 a 255. Cambia de a 16: son los escalones que tiene su chip.
const uint8_t BRILLO_LUCES = 120;

// En un salto se ponen rojas por este tiempo, y más fuertes: los LED rojos dan menos
// luz que los blancos. Con el disco natural, a 1 rpm pasa dos veces por segundo; más
// rápido quedan rojas de corrido. Si en tu casa molesta, poné false y en modo cuadro
// no lo hacen.
const uint16_t ROJO_MS = 200;
const uint8_t ROJO_VECES = 2;            // cuántas veces más fuertes
const bool ROJO_EN_CUADRO = true;

// Brillo de la pantalla, de 1 a 255: en modo cuadro y en los demás.
const uint8_t BRILLO_PANTALLA_CUADRO = 30;
const uint8_t BRILLO_PANTALLA_CLASE = 255;

// En modo cuadro y en pausa, a los cuántos minutos se apaga sola la pantalla,
// para que no se gaste. El disco y las luces siguen. Con 0 no se apaga nunca.
const uint8_t PANTALLA_MINUTOS = 5;

// Si la pantalla se ve cabeza abajo, poné true.
const bool PANTALLA_AL_REVES = false;

// Con pilas: cuando la tensión del Nano baja de esto, en milivoltios, la pantalla dice
// cada tanto "Pilas bajas". Si avisa con las pilas recién cargadas, bajalo de a 100.
// Con 0 no avisa nunca.
const uint16_t PILAS_BAJAS_MV = 3900;


// ====================================================================
//  LO QUE NO HACE FALTA TOCAR
// ====================================================================

const uint8_t VERSION = 1;               // versión de este programa

// Medios pasos por vuelta del motor, por 10. Es para arrancar: después se mide.
const uint16_t MPV_INICIAL = 40760;

const uint16_t MUESTRAS_POR_SEGUNDO = 4000;     // cuántas veces se leen los sensores

const uint16_t CORRERSE_MS = 10000;      // con el brazo levantado, ver esperarElBrazo()

// Las luces y los pulsadores comparten dos pines. Casi siempre son entradas, para los
// pulsadores; cada vez que cambian las luces son salidas por un instante. Cada pulsador
// tiene su resistencia: si justo está apretado, no pasa nada.
const uint8_t PIN_LUCES_CARGA = 10;
const uint8_t PIN_LUCES_DATOS = 11, PIN_PULSADOR_A = 11;
const uint8_t PIN_LUCES_RELOJ = 12, PIN_PULSADOR_B = 12;
const uint8_t PIN_INFRARROJOS = 13;
// Los sensores van en D2 a D9 y el motor en A3, A2, A1 y A0. Se usan todos
// juntos, de a un puerto entero: están en motor_y_sensores.

const uint8_t PAUSA = 0, CUADRO = 1, CLASE = 2, LENTA = 3;

// Los carteles que puede mostrar la pantalla en lugar de la posición.
enum Cartel : uint8_t {
  SIN_CARTEL, PORTADA, CAMBIO_DE_MODO, CAMBIO_DE_VELOCIDAD, CONTADORES_EN_CERO,
  LUZ_APAGADA, BRAZO_LEVANTADO, BUSCANDO_EL_CERO, GIRA_AL_REVES, RECONOCIENDO, PILAS_BAJAS
};

Lector lector;                           // sabe en qué anda el disco
uint8_t modo = CUADRO;
uint8_t velocidad[4] = {0, VELOCIDAD_CUADRO, VELOCIDAD_CLASE, VELOCIDAD_LENTA};
uint8_t modoAntesDePausa = CUADRO;
bool prendido = true;                    // se apaga con los dos pulsadores juntos
bool infrarrojos = true;
bool otroCodigo = false;                 // las luces muestran la posición en el otro código

// Lo pedido en pausa y en cámara lenta, donde el disco avanza de a poco.
uint8_t posicionesPedidas = 0;
int16_t pasosPedidos = 0;
bool acomodar = false;                   // falta terminar en el centro de una posición
bool buscando = false;                   // está dando una vuelta para encontrar el cero
bool revisarCero = false;                // hay que ver si hace falta buscarlo
bool corrido = false;                    // el disco ya está donde va a notar que el brazo vuelve
uint32_t msCorrido = 0;
int32_t mpBusqueda = 0;
bool pantallaDormida = false;            // se apagó sola
bool soltados = true;                    // los dos pulsadores, desde que se prendió o se apagó


void setup() {
  Serial.begin(115200);
  lector.iniciar(MPV_INICIAL, DESFASE_DEL_CERO);
  prenderInfrarrojos(true);
  iniciarPulsadores();
  iniciarLuces();
  iniciarPantalla();
  iniciarPilas();
  mandarSaludo();
  iniciarMotorYSensores();               // desde acá corre la interrupción
}


void loop() {
  atenderCambios();
  if (prendido) lector.revisar(medioPasos(), millis());
  atenderCompu();
  atenderPulsadores();
  manejarMotor();
  atenderLuces();
  atenderPilas();
  atenderPantalla();
  mandarEstadoSiToca();
}


// Saca de la cola los cambios que anotó la interrupción, los manda a la compu y
// se los pasa a la lógica.
void atenderCambios() {
  Cambio nuevo;
  while (Serial.availableForWrite() >= 30 && sacarCambio(nuevo)) {
    if (nuevo.hueco) mandarPerdidos();   // antes del cambio, para que se note dónde faltan
    mandarCambio(nuevo);
    const uint8_t avisos = lector.cambio(nuevo, millis());
    if (avisos & HUBO_CERO) mandarCero();
    if (avisos & HUBO_SALTO) {
      if (modo != CUADRO || ROJO_EN_CUADRO) ponerseRojas();
      guardarFalsa(nuevo.lectura, nuevo.mp);
    }
  }
}


void prenderInfrarrojos(bool prender) {
  infrarrojos = prender;                 // si está apagado, queda para cuando se prenda
  pinMode(PIN_INFRARROJOS, OUTPUT);
  digitalWrite(PIN_INFRARROJOS, prender && prendido);
}


// Apagado, solo queda despierto el Nano: espera un pulsador o una orden de la compu.
// El motor, las luces y la pantalla se apagan cada uno en su parte.
void prenderCuadro(bool prender) {
  if (prender == prendido) return;
  prendido = prender;
  soltados = false;
  lector.quedarseSinLuz(millis());       // antes de tocar la luz: así no cuenta saltos
  prenderInfrarrojos(infrarrojos);
  avisar(PORTADA);
}


// ====================================================================
//  EN QUÉ CÓDIGO SE MUESTRA
//
//  Las luces y la pantalla muestran lo que leen los sensores o, si se elige, la
//  misma posición escrita en el otro código. Los saltos se cuentan siempre con
//  lo leído.
// ====================================================================

void cambiarVista(bool alOtro) {
  if (alOtro == otroCodigo) return;
  otroCodigo = alOtro;
  mandarVista();
}


uint8_t codigoDeLasLuces() {
  if (!otroCodigo || lector.disco == DISCO_SIN_IDENTIFICAR) return lector.disco;
  return lector.disco == DISCO_GRAY ? DISCO_NATURAL : DISCO_GRAY;
}


// Cómo se ve una lectura en las luces.
uint8_t enLasLuces(uint8_t lectura) {
  const uint8_t codigo = codigoDeLasLuces();
  if (codigo == lector.disco) return lectura;
  return codigoDe(posicionDe(lectura, lector.disco), codigo);
}


// ====================================================================
//  LOS MODOS
// ====================================================================

void cambiarModo(uint8_t nuevo) {
  if (nuevo == modo) return;
  if (modo != PAUSA) modoAntesDePausa = modo;
  modo = nuevo;

  posicionesPedidas = 0;
  pasosPedidos = 0;
  buscando = false;
  acomodar = true;
  revisarCero = true;
  corrido = false;
  dejarDeContar();
  bobinasDelModo();

  // Si se creía que el brazo estaba levantado, vuelve a probar.
  if (modo == CUADRO || modo == CLASE) lector.suponerBrazoPuesto(medioPasos());
  avisar(CAMBIO_DE_MODO);
}


// En pausa no hay velocidad: se cambia la del modo de antes.
void cambiarVelocidad(uint8_t decimas) {
  velocidad[modo == PAUSA ? modoAntesDePausa : modo] = decimas;
}


void moverPasos(int16_t pasos) {
  buscando = false;
  pasosPedidos = sumarPasos(pasosPedidos, pasos);
}


// Si piden demasiado junto se queda en el máximo, que son ocho vueltas.
int16_t sumarPasos(int16_t a, int16_t b) {
  return constrain((int32_t)a + b, -32767, 32767);
}


// Decide qué hace el motor en este momento.
void manejarMotor() {
  if (!prendido) {
    girar(0);                            // frena de a poco
    corrido = true;                      // y al prenderlo se corre enseguida, por si
    msCorrido = millis() - CORRERSE_MS;  // quedó a oscuras: ver esperarElBrazo()
    return;
  }

  const bool giraSolo = modo == CUADRO || modo == CLASE;
  if (lector.brazoLevantado) {
    esperarElBrazo();
    if (!giraSolo && corrido && frenar()) avanzarLoPedido();
    return;
  }

  corrido = false;
  if (giraSolo) {
    girar(velocidad[modo]);
  } else if (modo == LENTA && buscarElCero()) {
    girar(VELOCIDAD_BUSQUEDA);
  } else if (frenar()) {
    avanzarLoPedido();
  }
}


// El brazo está levantado: frena. Con el brazo así se ve lo mismo que en la
// posición 0, todo oscuro. Si al volver el disco quedara justo ahí, no habría
// cómo darse cuenta: por eso, si está cerca, lo corre cinco posiciones. Si nunca
// vio el cero no sabe si está cerca. Entonces lo corre cada diez segundos, hasta
// que se apague la pantalla.
void esperarElBrazo() {
  buscando = false;
  revisarCero = true;                    // cuando vuelva puede haber otro disco
  if (!frenar()) return;

  bool correrlo = false;
  if (!corrido) {
    corrido = true;
    msCorrido = millis();
    correrlo = lector.convieneCorrerse(medioPasos());
  } else if (!lector.vioElCero && millis() - msCorrido >= CORRERSE_MS) {
    msCorrido = millis();
    correrlo = !pantallaDormida;
  }
  if (correrlo && modo != PAUSA) avanzar(80, VELOCIDAD_CUADRO);
}


// En cámara lenta hace falta saber qué disco es y dónde está el cero. Si no se
// sabe, da una vuelta. Devuelve true mientras la está dando.
bool buscarElCero() {
  const bool faltaAlgo = lector.disco == DISCO_SIN_IDENTIFICAR || !lector.ceroConocido;
  if (revisarCero) {
    revisarCero = false;
    buscando = faltaAlgo;
    mpBusqueda = medioPasos();
  } else if (buscando) {
    const bool yaDioLaVuelta = medioPasos() - mpBusqueda > MPV_INICIAL / 10 * 5L / 4;
    if (!faltaAlgo || yaDioLaVuelta) {
      buscando = false;
      acomodar = true;
    }
  }
  return buscando;
}


void avanzarLoPedido() {
  const int32_t destino = medioPasos() + pasosQueFaltan();
  if (posicionesPedidas != 0) {
    avanzar(lector.hastaElCentro(destino, posicionesPedidas), velocidad[LENTA]);
    posicionesPedidas = 0;
    acomodar = false;
  } else if (acomodar) {
    // Termina en el centro de una posición: en el borde la lectura titila.
    acomodar = false;
    int16_t falta = lector.hastaElCentro(destino, 0);
    if (falta < 0) falta = lector.hastaElCentro(destino, 1);
    avanzar(falta, VELOCIDAD_CUADRO);
  } else if (pasosPedidos != 0) {
    avanzar(pasosPedidos, velocidad[LENTA]);
    pasosPedidos = 0;
  }
}


// ====================================================================
//  LOS PULSADORES
// ====================================================================

const uint8_t REBOTE_MS = 20;            // el contacto rebota unos milisegundos
const uint16_t LARGO_MS = 1000;

const uint8_t NADA = 0, TOQUE = 1, APRETADO_LARGO = 2;

class Pulsador {
 public:
  bool apretado = false;                 // cómo quedó firme
  bool yaSirvio = false;                 // esta vez ya hizo algo

  Pulsador(uint8_t numeroDePin) : pin(numeroDePin) {}

  // Da TOQUE cuando lo sueltan, o APRETADO_LARGO apenas pasa un segundo. Si el
  // cuadro o la pantalla estaban apagados, esa vez solo los enciende.
  uint8_t mirar() {
    const bool ahora = digitalRead(pin) == LOW;
    if (ahora != visto) {
      visto = ahora;
      desde = millis();
    }

    if (visto != apretado && millis() - desde >= REBOTE_MS) {        // quedó firme
      apretado = visto;
      if (apretado) {
        yaSirvio = !prendido || pantallaDormida;
        prenderCuadro(true);
        despertarPantalla();
      } else if (!yaSirvio) {
        return TOQUE;
      }
    }
    if (!yaSirvio && largo()) {
      yaSirvio = true;
      return APRETADO_LARGO;
    }
    return NADA;
  }

  // Si lleva más de un segundo apretado.
  bool largo() const { return apretado && millis() - desde > LARGO_MS; }

 private:
  const uint8_t pin;
  bool visto = false;                    // cómo está ahora, aunque sea un rebote
  uint32_t desde = 0;
};

Pulsador pulsadorA(PIN_PULSADOR_A);
Pulsador pulsadorB(PIN_PULSADOR_B);


void iniciarPulsadores() {
  pinMode(PIN_PULSADOR_A, INPUT_PULLUP);
  pinMode(PIN_PULSADOR_B, INPUT_PULLUP);
}


void atenderPulsadores() {
  const uint8_t a = pulsadorA.mirar();
  const uint8_t b = pulsadorB.mirar();

  // Los dos juntos, más de un segundo: apagan el cuadro. Mientras están los dos
  // apretados ninguno hace lo suyo, ni tampoco al soltarlos.
  if (!pulsadorA.apretado && !pulsadorB.apretado) soltados = true;
  if (pulsadorA.apretado && pulsadorB.apretado) {
    pulsadorA.yaSirvio = pulsadorB.yaSirvio = true;
    if (soltados && pulsadorA.largo() && pulsadorB.largo()) prenderCuadro(false);
    return;
  }

  // A, "código": pasa las luces de un código al otro. Apretado, cambia de modo:
  // cuadro, clase, cámara lenta, pausa y otra vez cuadro.
  if (a == TOQUE) cambiarVista(!otroCodigo);
  if (a == APRETADO_LARGO) cambiarModo((modo + 1) % 4);

  // B, "velocidad": pasa a la siguiente. Apretado, pone en cero los contadores.
  if (b == TOQUE) tocaronB();
  if (b == APRETADO_LARGO) {
    lector.contadoresEnCero();
    avisar(CONTADORES_EN_CERO);
  }
}


void tocaronB() {
  if (modo == CUADRO) {
    cambiarVelocidad(siguiente(OPCIONES_CUADRO, sizeof(OPCIONES_CUADRO)));
    avisar(CAMBIO_DE_VELOCIDAD);
  } else if (modo == CLASE) {
    cambiarVelocidad(siguiente(OPCIONES_CLASE, sizeof(OPCIONES_CLASE)));
    avisar(CAMBIO_DE_VELOCIDAD);
  } else if (modo == LENTA) {
    buscando = false;
    posicionesPedidas++;
  }
}


// La primera opción más rápida que la velocidad actual. Después de la última
// vuelve a la primera.
uint8_t siguiente(const uint8_t *opciones, uint8_t cuantas) {
  for (uint8_t i = 0; i < cuantas; i++) {
    if (opciones[i] > velocidad[modo]) return opciones[i];
  }
  return opciones[0];
}
