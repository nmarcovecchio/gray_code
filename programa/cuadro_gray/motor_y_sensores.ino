// ====================================================================
//  EL MOTOR Y LOS SENSORES
//
//  Una interrupción corre 4000 veces por segundo, haga lo que haga el resto
//  del programa. Cada vez lee los ocho sensores, anota si algo cambió y mueve
//  el motor. Así no se escapa ninguna lectura falsa, ni las más cortas, mientras
//  se dibuja la pantalla.
//
//  Los cambios quedan en una cola. loop() los va sacando cuando puede.
// ====================================================================

// Las cuatro bobinas en los ocho medios pasos. Cada 1 es una bobina prendida:
// IN1 a la izquierda (pin A3) e IN4 a la derecha (pin A0).
const uint8_t MEDIOS_PASOS[8] = {0b1000, 0b1100, 0b0100, 0b0110,
                                 0b0010, 0b0011, 0b0001, 0b1001};

// Con 7 los usa todos: una bobina, dos, una, dos. Con 6 se queda con los pares, que
// son los de una sola: cada dos medios pasos da uno entero.
volatile uint8_t cualesPasos = 7;

// La cola de cambios. La interrupción agrega al final y loop() saca del principio.
const uint8_t LARGO_COLA = 48;
Cambio cola[LARGO_COLA];
volatile uint8_t colaPrincipio = 0;
volatile uint8_t colaFin = 0;
volatile uint32_t cambiosPerdidos = 0;   // no entraron en la cola, desde el arranque

// El motor. El "ritmo" es qué parte de un medio paso avanza en cada muestra:
// 65536 sería un medio paso entero.
volatile int32_t mp = 0;                 // contador de medios pasos
volatile uint16_t ritmoPedido = 0;
volatile uint16_t ritmo = 0;             // va hacia el pedido de a poco
volatile bool contando = false;          // girar hasta cumplir una cantidad de pasos
volatile int16_t faltan = 0;             // los que faltan, con signo
volatile uint16_t muestrasConCorriente = 0;

const uint8_t ACELERACION = 2;           // de 0 a 8 rpm en un segundo


void iniciarMotorYSensores() {
  DDRC |= 0x0F;                          // A0 a A3 son salidas, para el motor
  // D2 a D9 ya son entradas, para los sensores. En el plan B les prende la resistencia
  // de adentro. Los otros pines de esos puertos (serie, pulsadores) quedan como están.
  if (RESISTENCIAS_DEL_NANO) {
    PORTD |= 0b11111100;
    PORTB |= 0b00000011;
    delay(1);                            // para que lleguen a subir
  }
  bobinasDelModo();
  anotarCambio(leerSensores(), 0);       // la primera lectura

  // Timer 1: cuenta 500 veces medio microsegundo y vuelve a empezar.
  noInterrupts();
  TCCR1A = 0;
  TCCR1B = _BV(WGM12) | _BV(CS11);
  OCR1A = 2000000UL / MUESTRAS_POR_SEGUNDO - 1;
  TCNT1 = 0;
  TIFR1 = _BV(OCF1A);
  TIMSK1 = _BV(OCIE1A);
  interrupts();
}


// Los ocho sensores de una sola vez. Con luz el pin queda en 0, por eso se
// invierte: 1 es que hay ranura.
inline uint8_t leerSensores() {
  return ~((PIND >> 2) | (PINB << 6));
}


uint8_t ultimaLectura = 0;
bool huboHueco = false;

inline void anotarCambio(uint8_t lectura, uint32_t muestra) {
  uint8_t siguienteLugar = colaFin + 1;
  if (siguienteLugar == LARGO_COLA) siguienteLugar = 0;

  if (siguienteLugar == colaPrincipio) {      // no hay lugar
    if (lectura != ultimaLectura) cambiosPerdidos++;
    huboHueco = true;
  } else {
    Cambio &nuevo = cola[colaFin];
    nuevo.muestra = muestra;
    nuevo.mp = mp;
    nuevo.lectura = lectura;
    nuevo.hueco = huboHueco;
    huboHueco = false;
    colaFin = siguienteLugar;
  }
  ultimaLectura = lectura;
}


ISR(TIMER1_COMPA_vect) {
  static uint32_t muestra = 0;
  static uint16_t fase = 0;              // cuánto del medio paso ya avanzó
  static uint16_t corriente = 0;         // muestras hasta apagar las bobinas
  muestra++;

  // Primero lee. El motor se movió hace por lo menos 250 microsegundos, así que
  // el ruido eléctrico ya pasó. Si algo cambió, lee otra vez: si no coincide fue
  // un chispazo, y se resuelve en la próxima muestra.
  const uint8_t lectura = leerSensores();
  if ((lectura != ultimaLectura || huboHueco) && leerSensores() == lectura) {
    anotarCambio(lectura, muestra);
  }

  // Acerca la velocidad a la pedida, de a poco: así arranca y frena suave.
  uint16_t r = ritmo;
  const uint16_t pedido = ritmoPedido;
  if (r < pedido) {
    r = pedido - r > ACELERACION ? r + ACELERACION : pedido;
  } else if (r > pedido) {
    r = r - pedido > ACELERACION ? r - ACELERACION : pedido;
  }

  // Suma el ritmo. Cuando la cuenta da la vuelta, toca un medio paso.
  const uint16_t antes = fase;
  fase += r;
  if (fase < antes) {
    int8_t hacia = 1;
    if (contando) {
      const int16_t f = faltan;
      hacia = f > 0 ? 1 : f < 0 ? -1 : 0;
      faltan = f - hacia;
      if (f == hacia) r = ritmoPedido = 0;      // era el último
    }
    if (hacia != 0) {
      const int32_t nuevo = mp + hacia;
      mp = nuevo;
      const uint8_t cual = SENTIDO_DE_GIRO > 0 ? (uint8_t)nuevo : -(uint8_t)nuevo;
      PORTC = (PORTC & 0xF0) | MEDIOS_PASOS[cual & cualesPasos];
      corriente = muestrasConCorriente;
    }
  } else if (corriente != 0 && --corriente == 0) {
    PORTC &= 0xF0;                       // bobinas apagadas
  }
  ritmo = r;
}


// ---------------------------------------------------------------- para loop()

bool sacarCambio(Cambio &cambio) {
  if (colaPrincipio == colaFin) return false;
  noInterrupts();
  cambio = cola[colaPrincipio];
  colaPrincipio = colaPrincipio + 1 == LARGO_COLA ? 0 : colaPrincipio + 1;
  interrupts();
  return true;
}


// Las variables de más de un byte se copian con las interrupciones frenadas,
// para que no cambien por la mitad.
int32_t medioPasos() {
  noInterrupts();
  const int32_t copia = mp;
  interrupts();
  return copia;
}


uint32_t cuantosPerdidos() {
  noInterrupts();
  const uint32_t copia = cambiosPerdidos;
  interrupts();
  return copia;
}


int16_t pasosQueFaltan() {
  noInterrupts();
  const int16_t copia = contando ? faltan : 0;
  interrupts();
  return copia;
}


// Pasa de décimas de rpm a la parte de un medio paso que toca en cada muestra:
// (decimas / 10) * (mpv / 10) / 60 / 4000 * 65536, con las cuentas ya hechas.
uint16_t ritmoPara(uint8_t decimas) {
  return (uint32_t)decimas * lector.mpv * 128 / 46875;
}


// Gira sin parar para adelante, a la velocidad pedida.
void girar(uint8_t decimas) {
  const uint16_t nuevo = ritmoPara(decimas);
  noInterrupts();
  contando = false;
  ritmoPedido = nuevo;
  interrupts();
}


// Frena de a poco. Da true cuando ya no viene girando. Si está cumpliendo una
// cantidad de pasos no lo toca.
bool frenar() {
  if (contando) return true;
  girar(0);
  noInterrupts();
  const bool quieto = ritmo == 0;
  interrupts();
  return quieto;
}


// Avanza una cantidad justa de medios pasos (negativa para volver) y para. Se
// suma a lo que falte. Hay que haber frenado antes.
void avanzar(int16_t pasos, uint8_t decimas) {
  if (pasos == 0) return;
  // Como frena de golpe al llegar, nunca va a más de 4 rpm.
  const uint16_t nuevo = ritmoPara(constrain(decimas, 1, 40));
  noInterrupts();
  faltan = sumarPasos(contando ? faltan : 0, pasos);
  contando = true;
  ritmoPedido = faltan != 0 ? nuevo : 0;
  interrupts();
}


void dejarDeContar() {
  noInterrupts();
  if (contando) {
    contando = false;
    ritmoPedido = 0;
  }
  interrupts();
}


// En modo cuadro la corriente dura unos milisegundos por paso. En los demás
// sigue hasta 0,2 segundos después del último: ahí también se apaga. En modo
// clase, además, nunca hay dos bobinas prendidas a la vez.
void bobinasDelModo() {
  const uint16_t muestras = modo == CUADRO ? BOBINAS_MS * 4 : 800;
  const uint8_t cuales = UNA_BOBINA_EN_CLASE && modo == CLASE ? 6 : 7;
  noInterrupts();
  muestrasConCorriente = muestras;
  cualesPasos = cuales;
  interrupts();
}

