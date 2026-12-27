// ====================================================================
//  LAS OCHO LUCES
//
//  Una luz por bit, el de peso 128 a la izquierda. Cada una tiene dos LED, uno
//  blanco cálido y uno rojo. Muestran la lectura, o la misma posición en el otro
//  código. En un salto, las que están prendidas se ponen rojas por un instante.
//
//  Los LED los maneja un chip, el MAX7219. Prende los blancos y los rojos por
//  turnos, tan rápido que no se nota, y sigue solo: acá se le dice cuáles van.
// ====================================================================

const uint16_t SEGUIDOS_MS = 400;        // ver ponerseRojas()

// Los registros del chip: uno para cada color, y los de ajuste.
const uint8_t ROJOS = 1, BLANCOS = 2;
const uint8_t DECODIFICAR = 9, INTENSIDAD = 10, ULTIMO_COLOR = 11, DESPIERTO = 12, PRUEBA = 15;

// Está pensado para números de siete segmentos, y así se llaman sus salidas. Esta es
// la que prende cada luz, desde la del bit 0 (a la derecha) hasta la del bit 7.
const uint8_t SEG_DP = 0x80, SEG_A = 0x40, SEG_B = 0x20, SEG_C = 0x10;
const uint8_t SEG_D = 0x08, SEG_E = 0x04, SEG_F = 0x02, SEG_G = 0x01;
const uint8_t SEGMENTO[8] = {SEG_D, SEG_DP, SEG_E, SEG_C, SEG_G, SEG_B, SEG_F, SEG_A};

uint8_t brillo = BRILLO_LUCES;
bool enRojo = false;
uint32_t msSalto = 0;
uint16_t duraRojo = ROJO_MS;

// Lo que están mostrando.
uint8_t lucesPrendidas = 0;
bool lucesRojas = false;
bool lucesViejas = true;
uint32_t msLuces = 0;


void iniciarLuces() {
  pinMode(PIN_LUCES_CARGA, OUTPUT);      // al recibir corriente, el chip arranca apagado
}


void cambiarBrillo(uint8_t nuevo) {
  brillo = nuevo;
  lucesViejas = true;
}


// Un rojo que parpadea más de tres veces por segundo molesta, y a las personas con
// epilepsia fotosensible les puede provocar una convulsión. Si los saltos vienen
// tan seguidos, dura más y queda rojo de corrido. Un tercio de segundo son 333 ms,
// pero los saltos no vienen parejos: por eso el límite es 400.
void ponerseRojas() {
  if (!enRojo) duraRojo = millis() - msSalto < SEGUIDOS_MS ? SEGUIDOS_MS : ROJO_MS;
  enRojo = true;
  msSalto = millis();
}


void atenderLuces() {
  if (!prendido || millis() - msSalto >= duraRojo) enRojo = false;

  // Solo se mandan si algo cambió, y cada un segundo por si un chispazo movió algo.
  const uint8_t prender = prendido ? enLasLuces(lector.lectura) : 0;
  const bool cambiaron = lucesPrendidas != prender || lucesRojas != enRojo;
  if (!cambiaron && !lucesViejas && millis() - msLuces < 1000) return;
  mandarLuces(prender, enRojo);

  lucesPrendidas = prender;
  lucesRojas = enRojo;
  lucesViejas = false;
  msLuces = millis();
}


void mandarLuces(uint8_t cuales, bool rojas) {
  uint8_t segmentos = 0;
  for (uint8_t bit = 0; bit < 8; bit++) {
    if (bitRead(cuales, bit)) segmentos |= SEGMENTO[bit];
  }
  const uint8_t nivel = rojas ? min(brillo * ROJO_VECES, 255) : brillo;

  pinMode(PIN_LUCES_DATOS, OUTPUT);
  pinMode(PIN_LUCES_RELOJ, OUTPUT);
  alChip(PRUEBA, 0);
  alChip(DECODIFICAR, 0);                // son luces sueltas, no números
  alChip(ULTIMO_COLOR, 1);
  alChip(rojas ? BLANCOS : ROJOS, 0);    // apaga un color antes de prender el otro
  alChip(INTENSIDAD, nivel > 0 ? (nivel - 1) / 16 : 0);
  alChip(rojas ? ROJOS : BLANCOS, segmentos);
  alChip(DESPIERTO, prendido && nivel > 0);
  pinMode(PIN_LUCES_DATOS, INPUT_PULLUP);      // y vuelven a mirar los pulsadores
  pinMode(PIN_LUCES_RELOJ, INPUT_PULLUP);
}


// Manda un valor a un registro: 16 bits, del más alto al más bajo. El chip anota uno cada
// vez que sube el reloj, y los usa cuando sube la carga. En el puerto B, la carga (D10) es
// PB2; los datos (D11), PB3, y el reloj (D12), PB4. Así, mandar todo lleva 0,14 milisegundos;
// con digitalWrite() sería más de uno.
void alChip(uint8_t registro, uint8_t valor) {
  uint16_t dato = (uint16_t)registro << 8 | valor;
  for (uint8_t i = 0; i < 16; i++) {
    PORTB &= ~_BV(PB4);
    if (dato & 0x8000) PORTB |= _BV(PB3); else PORTB &= ~_BV(PB3);
    PORTB |= _BV(PB4);
    dato <<= 1;
  }
  PORTB |= _BV(PB3);                     // los datos quedan en alto, como los deja un pulsador suelto
  PORTB |= _BV(PB2);
  PORTB &= ~_BV(PB2);
}
