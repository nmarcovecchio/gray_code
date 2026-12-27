// ====================================================================
//  LOS MENSAJES CON LA COMPU
//
//  Puerto serie a 115200. Cada mensaje es una línea de texto con campos
//  separados por comas. Están explicados en comun/acuerdo-tecnico.md.
// ====================================================================

const uint8_t PROTOCOLO = 1;             // versión de los mensajes
const uint16_t ESTADO_MS = 200;          // manda el estado 5 veces por segundo

char orden[12];                          // la que está llegando
uint8_t largoOrden = 0;
uint32_t msEstado = 0;


void campo(int32_t valor) {
  Serial.print(',');
  Serial.print(valor);
}

void finDeLinea() {
  Serial.write('\n');                    // println() agregaría una letra de más
}


// ---------------------------------------------------------------- del Nano a la compu

// H: quién soy.
void mandarSaludo() {
  Serial.print('H');
  campo(PROTOCOLO);
  campo(VERSION);
  campo(lector.mpv);
  campo(8);                              // bits del disco
  finDeLinea();
}

// E: cambió la lectura.
void mandarCambio(const Cambio &cambio) {
  Serial.print(F("E,"));
  Serial.print(cambio.muestra * (1000000UL / MUESTRAS_POR_SEGUNDO));
  campo(cambio.mp);
  campo(cambio.lectura);
  finDeLinea();
}

// Z: pasó por el cero.
void mandarCero() {
  Serial.print('Z');
  campo(lector.mpCero);
  campo(lector.mpv);
  finDeLinea();
}

// P: se perdieron cambios. Cuántos van desde el arranque.
void mandarPerdidos() {
  Serial.print(F("P,"));
  Serial.print(cuantosPerdidos());
  finDeLinea();
}

// V: qué muestran las luces. 0 es lo leído y 1, la misma posición en el otro código.
void mandarVista() {
  Serial.print('V');
  campo(otroCodigo);
  finDeLinea();
}

// S: cómo está todo.
void mandarEstado() {
  const int32_t contador = medioPasos();
  Serial.print('S');
  campo(modo);
  campo(velocidad[modo]);
  campo(lector.disco);
  campo(lector.brazoLevantado);
  campo(lector.lectura);
  campo(lector.posicion());
  campo(lector.real(contador));
  campo(lector.error(contador));
  campo(lector.saltos);
  campo(lector.vueltas);
  finDeLinea();
}

void mandarEstadoSiToca() {
  if (millis() - msEstado < ESTADO_MS) return;
  msEstado += ESTADO_MS;
  if (millis() - msEstado >= ESTADO_MS) msEstado = millis();   // venía atrasado
  mandarEstado();
}


// ---------------------------------------------------------------- de la compu al Nano

// Junta las letras hasta el fin de línea y ahí cumple la orden.
void atenderCompu() {
  while (Serial.available() > 0) {
    const char letra = Serial.read();
    if (letra == '\n' || letra == '\r') {
      orden[largoOrden] = '\0';
      if (largoOrden > 0) contestar();
      largoOrden = 0;
    } else if (letra >= ' ' && letra <= '~' && largoOrden < sizeof(orden) - 1) {
      orden[largoOrden++] = letra;
    }
  }
}

void contestar() {
  // Una orden que llenó todo el lugar vino cortada: no hay ninguna tan larga.
  const bool entendida = largoOrden < sizeof(orden) - 1 && cumplir(orden[0], orden + 1);
  Serial.print(entendida ? F("K,") : F("X,"));
  Serial.print(orden);
  finDeLinea();
  if (!entendida) return;
  despertarPantalla();
  if (orden[0] != '?') {
    prenderCuadro(true);
  } else {
    mandarSaludo();
    mandarVista();
    mandarEstado();
  }
}

// Da true si la entendió.
bool cumplir(char letra, const char *resto) {
  if (letra == '?' || letra == 'C') {              // las que no llevan número
    if (*resto != '\0') return false;
    if (letra == 'C') lector.contadoresEnCero();
    return true;
  }

  int16_t n;
  if (!leerNumero(resto, n)) return false;
  switch (letra) {
    case 'M':
      if (n < 0 || n > 3) return false;
      cambiarModo(n);
      return true;
    case 'R':
      if (n < 0 || n > 80) return false;
      cambiarVelocidad(n);
      return true;
    case 'N':
      if (modo != PAUSA && modo != LENTA) return false;
      moverPasos(n);
      return true;
    case 'D':
      if (n < 0 || n > 2) return false;
      lector.elegirDisco(n);
      return true;
    case 'B':
      if (n < 0 || n > 255) return false;
      cambiarBrillo(n);
      return true;
    case 'L':
      if (n < 0 || n > 1) return false;
      prenderInfrarrojos(n == 1);
      return true;
    case 'V':
      if (n < 0 || n > 1) return false;
      cambiarVista(n == 1);
      return true;
  }
  return false;
}

// Un número entero, con signo menos si hace falta y nada más atrás.
bool leerNumero(const char *texto, int16_t &numero) {
  const bool negativo = *texto == '-';
  if (negativo) texto++;
  if (*texto == '\0') return false;
  int32_t n = 0;
  for (; *texto != '\0'; texto++) {
    if (*texto < '0' || *texto > '9') return false;
    n = n * 10 + (*texto - '0');
    if (n > 32767) return false;
  }
  numero = negativo ? -n : n;
  return true;
}
