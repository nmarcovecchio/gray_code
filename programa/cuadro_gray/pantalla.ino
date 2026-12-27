// ====================================================================
//  LA PANTALLITA
//
//  La pantalla tiene ocho franjas de ocho puntos de alto. En cada vuelta de
//  loop() se arma y se manda una sola: así el resto del programa nunca espera
//  más que unos milisegundos.
//
//    franjas 0 y 1   en qué código están las luces y cuántas cambiaron a la vez
//    franjas 2 a 5   la posición, bien grande, y al lado lo propio de cada modo
//    franjas 6 y 7   los ocho bits, igual que en las luces
// ====================================================================

const uint8_t DIRECCION_PANTALLA = 0x3C;
const uint8_t ENTRE_DIBUJOS_MS = 40;     // no más de 25 dibujos por segundo
const uint16_t REPASO_MS = 10000;        // cada tanto dibuja todo, por las dudas
const uint16_t CARTEL_MS = 1200;         // lo que dura el cartel de un cambio
const uint16_t PORTADA_MS = 2500;
const uint16_t FALSA_MS = 700;           // en cámara lenta, cuánto deja ver una falsa

const uint8_t IZQUIERDA = 0, CENTRO = 1, DERECHA = 2;

U8G2_SH1106_128X64_NONAME_1_HW_I2C pantalla(U8G2_R0);

// Todo lo que hace falta para un dibujo. Se copia antes de empezar, así todas las
// franjas muestran lo mismo aunque el disco siga girando. Las pruebas miran las
// dos primeras filas: si cambiás su orden, cambialo también en Pruebas.cs.
struct Dibujo {
  uint8_t cartel, modo, velocidad;
  uint8_t codigo, cambiaron, luces;
  uint8_t posicion;
  int16_t real;
  uint32_t saltos;
  bool falsa;
};
Dibujo ahora;                            // lo que habría que mostrar
Dibujo dibujo;                           // lo que se está mostrando
bool dibujando = false;                  // está por la mitad
uint32_t msDibujo = 0;
uint32_t msCompleto = 0;

bool hayPantalla = false;                // contesta
bool brazoVisto = false;
uint32_t msActividad = 0;                // la última vez que alguien usó el cuadro

uint8_t cartelBreve = PORTADA;
uint32_t msCartel = 0;

// La última lectura falsa, para que en cámara lenta se alcance a leer.
bool hayFalsa = false;
uint8_t lecturaFalsa, realFalsa;
uint32_t msFalsa;


void iniciarPantalla() {
  Wire.begin();
  Wire.setWireTimeout(3000, true);       // si se suelta un cable, no se queda esperando
  buscarPantalla();
}


// Se fija si la pantalla contesta. Si recién la enchufaron, la prepara.
bool buscarPantalla() {
  Wire.beginTransmission(DIRECCION_PANTALLA);
  const bool contesta = Wire.endTransmission() == 0;
  if (contesta && !hayPantalla) {
    pantalla.begin();
    pantalla.setFlipMode(PANTALLA_AL_REVES);
    msCompleto = millis() - REPASO_MS;
  }
  hayPantalla = contesta;
  return contesta;
}


// Cada tanto le repite a la pantalla los ajustes con los que arranca. Si un chispazo
// del motor o un contacto flojo la dejó mal, se acomoda sola. No se nota.
void repasarAjustes() {
  static uint32_t msAjustes = 0;
  if (millis() - msAjustes < REPASO_MS) return;
  msAjustes = millis();
  pantalla.sendF("cacacacacacacacacccc",
                 0xD5, 0x80, 0xA8, 0x3F, 0xD3, 0x00, 0x8D, 0x14, 0x20, 0x00,
                 0xDA, 0x12, 0xD9, 0xF1, 0xDB, 0x40, 0x40, 0x2E, 0xA4, 0xA6);
  pantalla.setFlipMode(PANTALLA_AL_REVES);
}


// Muestra un cartel por un momento.
void avisar(uint8_t cual) {
  cartelBreve = cual;
  msCartel = millis();
}


// Alguien está usando el cuadro.
void despertarPantalla() {
  pantallaDormida = false;
  msActividad = millis();
}


void atenderPantalla() {
  if (lector.brazoLevantado != brazoVisto) {
    brazoVisto = lector.brazoLevantado;
    despertarPantalla();
  }

  if (dibujando) {
    dibujar();
    dibujando = pantalla.nextPage();
    if (!dibujando) pantalla.setPowerSave(false);    // terminó: que se vea
    return;
  }

  if (tocaDormir()) {
    if (!pantallaDormida) pantalla.setPowerSave(true);
    pantallaDormida = true;
    msCompleto = millis() - REPASO_MS;             // al despertar dibuja todo
    return;
  }

  if (millis() - msDibujo < ENTRE_DIBUJOS_MS) return;
  msDibujo = millis();
  mirarTodo();
  const uint8_t desde = primeraFranjaDistinta();
  if (desde > 7 || !buscarPantalla()) return;

  if (desde == 0) msCompleto = millis();
  dibujo = ahora;
  repasarAjustes();
  pantalla.setContrast(modo == CUADRO ? BRILLO_PANTALLA_CUADRO : BRILLO_PANTALLA_CLASE);
  pantalla.firstPage();
  pantalla.setBufferCurrTileRow(desde);
  dibujando = true;
}


bool tocaDormir() {
  if (!prendido || pantallaDormida) return true;
  if (!hayPantalla || (modo != CUADRO && modo != PAUSA)) return false;
  return pasaronLosMinutos(PANTALLA_MINUTOS, millis() - msActividad);
}


// ---------------------------------------------------------------- qué mostrar

void mirarTodo() {
  ahora.cartel = elegirCartel();
  ahora.modo = modo;
  ahora.velocidad = velocidad[modo];
  ahora.codigo = codigoDeLasLuces();
  ahora.cambiaron = lector.cambiaron(ahora.codigo);
  ahora.real = modo == LENTA ? lector.real(medioPasos()) : 0;
  ahora.saltos = modo == CLASE ? lector.saltos : 0;

  uint8_t lectura = lector.lectura;
  ahora.falsa = modo == LENTA && hayFalsa && millis() - msFalsa < FALSA_MS;
  if (ahora.falsa) {
    lectura = lecturaFalsa;
    ahora.real = realFalsa;
  } else {
    hayFalsa = false;
  }
  ahora.posicion = posicionDe(lectura, lector.disco);
  ahora.luces = enLasLuces(lectura);
}


// Desde qué franja hay que dibujar. Más de 7 es que no cambió nada.
uint8_t primeraFranjaDistinta() {
  if (millis() - msCompleto >= REPASO_MS) return 0;
  if (ahora.cartel != dibujo.cartel || ahora.modo != dibujo.modo ||
      ahora.velocidad != dibujo.velocidad || ahora.codigo != dibujo.codigo ||
      ahora.cambiaron != dibujo.cambiaron || ahora.falsa != dibujo.falsa) return 0;
  if (memcmp(&ahora, &dibujo, sizeof(dibujo)) == 0) return 8;
  return ahora.cartel == SIN_CARTEL ? 2 : 6;
}


uint8_t elegirCartel() {
  if (cartelBreve != SIN_CARTEL) {
    if (millis() - msCartel < (cartelBreve == PORTADA ? PORTADA_MS : CARTEL_MS)) return cartelBreve;
    cartelBreve = SIN_CARTEL;
  }
  if (tocaAvisarPilas()) return PILAS_BAJAS;
  if (!infrarrojos) return LUZ_APAGADA;
  if (lector.brazoLevantado) return BRAZO_LEVANTADO;
  if (lector.vaAlReves()) return GIRA_AL_REVES;
  if (buscando) return BUSCANDO_EL_CERO;
  if (lector.disco == DISCO_SIN_IDENTIFICAR) return RECONOCIENDO;
  return SIN_CARTEL;
}


// Para llamar después de un salto. Si saltó a la posición correcta no es falsa.
void guardarFalsa(uint8_t lectura, int32_t mp) {
  const int16_t real = lector.real(mp);
  if (real < 0 || !esSalto(real, lector.posicion())) return;
  hayFalsa = true;
  lecturaFalsa = lectura;
  realFalsa = real;
  msFalsa = millis();
}


// ---------------------------------------------------------------- los dibujos

void dibujar() {
  pantalla.setFont(u8g2_font_helvB10_tf);
  switch (dibujo.cartel) {
    case PORTADA:
      cartel(F("Código Gray"), F("Un bit a la vez"));
      break;
    case CAMBIO_DE_MODO:
      if (dibujo.modo == CUADRO) cartel(F("Cuadro"), F(""));
      if (dibujo.modo == CLASE) cartel(F("Clase"), F(""));
      if (dibujo.modo == LENTA) cartel(F("Cámara lenta"), F(""));
      if (dibujo.modo == PAUSA) cartel(F("Pausa"), F(""));
      else escribirVelocidad(64, 48, CENTRO);
      break;
    case CAMBIO_DE_VELOCIDAD:
      cartel(F("Velocidad"), F(""));
      escribirVelocidad(64, 48, CENTRO);
      break;
    case CONTADORES_EN_CERO:
      cartel(F("Saltos y vueltas"), F("en cero"));
      break;
    case LUZ_APAGADA:
      cartel(F("Luz del brazo"), F("apagada"));
      break;
    case BRAZO_LEVANTADO:
      dibujarTocadiscos();
      escribir(F("Brazo"), 60, 28, IZQUIERDA);
      escribir(F("levantado"), 60, 44, IZQUIERDA);
      break;
    case GIRA_AL_REVES:
      cartel(F("Gira al revés"), F("(ver el README)"));
      break;
    case BUSCANDO_EL_CERO:
      cartel(F("Buscando el cero"), F(""));
      dibujarBits();
      break;
    case RECONOCIENDO:
      cartel(F("¿Qué disco es?"), F(""));
      dibujarBits();
      break;
    case PILAS_BAJAS:
      cartel(F("Pilas bajas"), F(""));
      dibujarBits();
      break;
    default:
      dibujarPosicion();
      dibujarBits();
  }
}


void cartel(const __FlashStringHelper *arriba, const __FlashStringHelper *abajo) {
  escribir(arriba, 64, 28, CENTRO);
  escribir(abajo, 64, 48, CENTRO);
}


// El disco y el brazo, corrido hacia afuera.
void dibujarTocadiscos() {
  pantalla.drawDisc(21, 32, 20);
  pantalla.setDrawColor(0);
  pantalla.drawCircle(21, 32, 15);
  pantalla.drawCircle(21, 32, 10);
  pantalla.drawDisc(21, 32, 2);
  pantalla.setDrawColor(1);
  pantalla.drawLine(45, 50, 51, 13);
  pantalla.drawLine(46, 50, 52, 13);
  pantalla.drawDisc(45, 50, 4);
}


void dibujarPosicion() {
  dibujarCodigo();
  if (dibujo.modo == CUADRO) {
    numeroGrande(dibujo.posicion, 64);
    return;
  }

  numeroGrande(dibujo.posicion, 28);
  if (dibujo.falsa) {
    // Números negros sobre blanco, con un margen arriba y otro abajo.
    invertir(0, 58);
    pantalla.drawBox(0, 14, 58, 2);
    pantalla.drawBox(0, 48, 58, 2);
  }

  if (dibujo.modo == PAUSA) {
    escribir(F("Pausa"), 128, 37, DERECHA);
  } else if (dibujo.modo == CLASE) {
    escribir(F("Saltos"), 128, 28, DERECHA);
    numeroChico(dibujo.saltos, 128);
  } else if (dibujo.real >= 0) {
    // Dónde está el disco de verdad, según el motor.
    escribir(dibujo.falsa ? F("¡Falsa!") : F("Real"), 128, 28, DERECHA);
    const uint8_t izquierda = numeroChico(dibujo.real, 128);
    if (dibujo.falsa) escribir(F("es"), izquierda - 2, 46, DERECHA);
  }
}


// En qué código están las luces y cuántas cambiaron en el último paso: "Gray: 1 a
// la vez". Con Gray es siempre 1 y con el natural llega a 8.
void dibujarCodigo() {
  uint8_t x;
  if (dibujo.codigo == DISCO_GRAY) {
    x = sizeof(GRAY) / 2;
    estampar(GRAY, x, 2, 0, 0);
  } else {
    x = sizeof(NATURAL) / 2;
    estampar(NATURAL, x, 2, 0, 0);
  }
  if (dibujo.cambiaron == 0) return;               // todavía no dio ningún paso

  char numero[] = ": 0";
  numero[2] += dibujo.cambiaron;
  escribir(numero, x, 11, IZQUIERDA);
  estampar(A_LA_VEZ, sizeof(A_LA_VEZ) / 2, 2, x + 21, 0);
}


// Con el de peso 128 a la izquierda, igual que las luces.
void dibujarBits() {
  for (uint8_t bit = 0; bit < 8; bit++) {
    estampar(CUADRITOS[bitRead(dibujo.luces, bit)], 14, 2, 113 - 16 * bit, 6);
  }
}


// ---------------------------------------------------------------- estampar

// Copia un dibujo de dibujos.h en la franja que se está armando, si le toca.
void estampar(const uint8_t *cual, uint8_t ancho, uint8_t franjas, uint8_t x, uint8_t franjaDeArriba) {
  const uint8_t parte = pantalla.getBufferCurrTileRow() - franjaDeArriba;
  if (parte >= franjas) return;
  uint8_t *destino = pantalla.getBufferPtr() + x;
  cual += parte * ancho;
  while (ancho-- > 0) *destino++ |= pgm_read_byte(cual++);
}


// De tres cifras como mucho, con el centro en x.
void numeroGrande(uint8_t n, uint8_t x) {
  const uint8_t cifras = n > 99 ? 3 : n > 9 ? 2 : 1;
  x += 10 * cifras - 18;                 // donde empieza la última
  for (uint8_t i = 0; i < cifras; i++) {
    estampar(NUMEROS_GRANDES[n % 10], 16, 4, x, 2);
    n /= 10;
    x -= 20;
  }
}


// De seis cifras como mucho, con el borde derecho en x. Devuelve el izquierdo.
uint8_t numeroChico(uint32_t n, uint8_t x) {
  for (uint8_t i = 0; i < 6; i++) {
    x -= 10;
    estampar(NUMEROS_CHICOS[n % 10], 8, 2, x + 2, 4);
    n /= 10;
    if (n == 0) break;
  }
  return x;
}


// Cambia blanco por negro en las franjas de los números.
void invertir(uint8_t x, uint8_t ancho) {
  const uint8_t franja = pantalla.getBufferCurrTileRow();
  if (franja < 2 || franja > 5) return;
  uint8_t *destino = pantalla.getBufferPtr() + x;
  while (ancho-- > 0) *destino++ ^= 0xFF;
}


// ---------------------------------------------------------------- escribir

// x es el borde izquierdo del texto, el centro o el borde derecho, según "donde".
// Las letras van de 11 puntos arriba de y a 3 abajo: si no tocan la franja que se
// está armando, no pierde tiempo.
void escribir(const char *texto, uint8_t x, uint8_t y, uint8_t donde) {
  const uint8_t franja = 8 * pantalla.getBufferCurrTileRow();
  if (franja > y + 3 || franja + 7 < y - 11) return;
  pantalla.drawUTF8(x - pantalla.getUTF8Width(texto) * donde / 2, y, texto);
}

void escribir(const __FlashStringHelper *enPrograma, uint8_t x, uint8_t y, uint8_t donde) {
  char texto[24];
  strcpy_P(texto, (PGM_P)enPrograma);
  escribir(texto, x, y, donde);
}

// La velocidad viene en décimas: 5 se escribe "0,5 rpm" y 30, "3 rpm".
void escribirVelocidad(uint8_t x, uint8_t y, uint8_t donde) {
  char texto[] = "0,0 rpm";
  const uint8_t decimas = dibujo.velocidad % 10;
  texto[0] += dibujo.velocidad / 10;
  texto[2] += decimas;
  if (decimas == 0) strcpy_P(texto + 1, PSTR(" rpm"));
  escribir(texto, x, y, donde);
}
