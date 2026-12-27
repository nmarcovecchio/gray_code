// ====================================================================
//  LAS PILAS
//
//  El Nano trae adentro una referencia de 1,1 V que no cambia aunque bajen las
//  pilas. La mide todo el tiempo contra su propia tensión: cuanto más alto da,
//  menos queda en las pilas.
//
//  La referencia puede venir corrida hasta un 10 %. Con 3,9 V de aviso, ni así se
//  confunde con la fuente o con un USB que dé 4,4 V.
// ====================================================================

const uint8_t ENTRE_MEDICIONES_MS = 100;
const uint8_t MEDICIONES = 32;           // promedia unos segundos: el motor la hace temblar
const uint32_t REFERENCIA_MV = 1100;
const uint8_t VUELVE_MV = 200;           // tiene que subir esto para dejar de avisar

bool pilasBajas = false;


void iniciarPilas() {
  ADMUX = bit(REFS0) | 0x0E;             // la referencia, medida contra la tensión del Nano
}


void atenderPilas() {
  static uint32_t msMedicion = 0;
  static uint16_t suma = 0;              // arranca en cero: al encender nunca avisa de más

  if (millis() - msMedicion < ENTRE_MEDICIONES_MS) return;
  msMedicion = millis();
  suma += ADC - suma / MEDICIONES;       // lo que midió la vez pasada
  bitSet(ADCSRA, ADSC);                  // que mida otra vez: tarda 0,1 ms y no se espera

  const uint32_t mv = REFERENCIA_MV * 1024 * MEDICIONES / max(suma, 1);
  if (mv < PILAS_BAJAS_MV) pilasBajas = true;
  if (mv > PILAS_BAJAS_MV + VUELVE_MV) pilasBajas = false;
}


// El aviso sale dos segundos de cada dieciséis: el resto se ve lo de siempre.
bool tocaAvisarPilas() {
  return pilasBajas && millis() % 16384 < 2048;
}
