// LÓGICA DEL CUADRO CÓDIGO GRAY. La explicación general está en logica.h.

#include "logica.h"

// ---------------------------------------------------------------- medidas
//
// Una posición son unos 16 medios pasos del motor (4076 / 256). Las distancias
// de acá abajo están en medios pasos, así valen a cualquier velocidad.

const int32_t POSICION = 16;

// Un cambio que dura menos que esto es un rebote en el borde de una ranura.
const int32_t REBOTE = 6;

// La pista de afuera (bit 0) se destapa cada 2 posiciones en el disco natural
// y cada 4 en el Gray.
const int32_t NATURAL_MINIMO = 24, NATURAL_MAXIMO = 44;
const int32_t GRAY_MINIMO = 52, GRAY_MAXIMO = 80;
const uint8_t VOTOS_PARA_RECONOCER = 3;    // tramos seguidos que tienen que coincidir
const uint8_t VOTOS_PARA_CAMBIAR = 6;      // si ya había otro disco reconocido

// La posición 0 dura 16 medios pasos. Si queda todo oscuro mucho más que eso,
// es que levantaron el brazo. Lejos del cero alcanza con menos.
const int32_t OSCURO_CERCA_DEL_CERO = 80;
const int32_t OSCURO_LEJOS_DEL_CERO = 40;

// Una lectura es confiable si dura por lo menos esto...
const int32_t CONFIABLE = 4;               // en medios pasos, y además tiene que coincidir
const uint32_t CONFIABLE_MS = 1000;        // o en tiempo, si el disco está quieto
// ...y si vino avanzando de a una posición. En natural alcanza con una vez,
// porque cada dos posiciones hay lecturas falsas. Al Gray se le pide más.
const uint8_t SEGUIDAS_NATURAL = 1;
const uint8_t SEGUIDAS_GRAY = 8;

const uint32_t QUIETO_MS = 300;            // sin pasos por este tiempo: está parado
const uint32_t OSCURO_QUIETO_MS = 600;     // todo oscuro por este tiempo, estando parado
const int32_t BORDE = 6;                   // hasta dónde se corren las pistas, en medios pasos
const uint32_t LUZ_MS = 800;               // vuelve a ver luz: bajaron el brazo

const int32_t FIRME = POSICION / 2;        // una lectura falsa no llega a durar esto
const int32_t DUDOSA = POSICION / 4;       // más corta que esto puede ser un rebote
const uint8_t BAJADAS_AL_REVES = 12;       // para avisar que gira para el otro lado

// ---------------------------------------------------------------- cuentas

uint8_t codigoGray(uint8_t posicion) {
  return posicion ^ (posicion >> 1);
}

uint8_t posicionDeGray(uint8_t codigo) {
  // Cada bit de la posición es la suma, sin acarreo, de todos los bits del
  // código que están a su izquierda más el propio.
  codigo ^= codigo >> 4;
  codigo ^= codigo >> 2;
  codigo ^= codigo >> 1;
  return codigo;
}

uint8_t posicionDe(uint8_t lectura, uint8_t disco) {
  return disco == DISCO_GRAY ? posicionDeGray(lectura) : lectura;
}

uint8_t codigoDe(uint8_t posicion, uint8_t disco) {
  return disco == DISCO_GRAY ? codigoGray(posicion) : posicion;
}

uint8_t bitsDistintos(uint8_t a, uint8_t b) {
  uint8_t cuantos = 0;
  for (uint8_t distintos = a ^ b; distintos != 0; distintos >>= 1) cuantos += distintos & 1;
  return cuantos;
}

int8_t diferencia(uint8_t desde, uint8_t hasta) {
  // En 8 bits la resta da la vuelta sola: 0 - 255 = 1.
  return (int8_t)(uint8_t)(hasta - desde);
}

bool esSalto(uint8_t antes, uint8_t despues) {
  const int8_t d = diferencia(antes, despues);
  return d < -1 || d > 1;
}

// Lo avanzado desde el cero dentro de la vuelta, en décimas de medio paso.
static uint16_t avanceEnLaVuelta(int32_t mp, int32_t mpCero, uint16_t mpv) {
  int32_t avance = (mp - mpCero) * 10 % (int32_t)mpv;
  if (avance < 0) avance += mpv;
  return (uint16_t)avance;
}

uint8_t posicionReal(int32_t mp, int32_t mpCero, uint16_t mpv) {
  return (uint8_t)((uint32_t)avanceEnLaVuelta(mp, mpCero, mpv) * 256 / mpv);
}

bool pasaronLosMinutos(uint8_t minutos, uint32_t milisegundos) {
  return minutos != 0 && milisegundos >= minutos * 60000UL;
}

static int32_t distancia(int32_t a, int32_t b) {
  return a > b ? a - b : b - a;
}

// ---------------------------------------------------------------- lector

void Lector::iniciar(uint16_t mpvInicial, int8_t desfaseDelCero) {
  mpv = mpvInicial;
  desfase = desfaseDelCero;

  lectura = 0;
  hayAnterior = false;
  mpLectura = 0;
  msLectura = 0;

  disco = DISCO_SIN_IDENTIFICAR;
  discoElegido = DISCO_SIN_IDENTIFICAR;
  ultimoDisco = DISCO_SIN_IDENTIFICAR;

  brazoLevantado = false;
  seApagoQuieto = false;
  msLuz = 0;
  mpVisto = 0;
  msMovimiento = 0;

  ceroConocido = false;
  vioElCero = false;
  mpCero = 0;
  vueltasMedidas = 0;
  corrimiento = 0;

  contadoresEnCero();
  empezarReconocimiento();
}

void Lector::contadoresEnCero() {
  saltos = 0;
  saltosFirmes = 0;
  vueltas = 0;
}

void Lector::empezarReconocimiento() {
  haySubida = false;
  mpBajada = mpLectura - 2 * REBOTE;
  candidato = DISCO_SIN_IDENTIFICAR;
  votos = 0;
  seguidas = 0;
  firme = 0;
  bajadas = 0;
  llegada = 0;
  sentido = 1;
  ultimoPaso = 0;
  ceroAVerificar = false;
}

uint8_t Lector::cambio(const Cambio &nuevo, uint32_t milisegundos) {
  const uint8_t antes = lectura;
  const uint8_t ahora = nuevo.lectura;
  notarMovimiento(nuevo.mp, milisegundos);

  // Con el brazo levantado no hay nada que comparar. Y si se perdió algo en el
  // medio, esta lectura no es la siguiente de la anterior: compararlas
  // inventaría un salto.
  uint8_t avisos = 0;
  if (hayAnterior && !brazoLevantado && !nuevo.hueco) {
    if (disco != DISCO_SIN_IDENTIFICAR) {
      if (eraConfiable(nuevo.mp, milisegundos)) saltosFirmes = saltos;
      if (revisarSalto(antes, ahora)) avisos |= HUBO_SALTO;
      if (ceroConocido) mirarMargen(nuevo.mp);
      mirarSentido(antes, nuevo.mp - mpLectura);
      mirarPaso(antes, ahora, nuevo.mp - mpLectura);
    }
    reconocerDisco(antes, ahora, nuevo.mp);
    if (buscarCero(antes, ahora, nuevo.mp)) avisos |= HUBO_CERO;
  }

  if (ahora != 0 && antes == 0) msLuz = milisegundos;
  if (ahora == 0) seApagoQuieto = hayAnterior && milisegundos - msMovimiento >= QUIETO_MS;

  lectura = ahora;
  mpLectura = nuevo.mp;
  msLectura = milisegundos;
  hayAnterior = true;
  if (nuevo.hueco) empezarReconocimiento();
  return avisos;
}

// ---------------------------------------------------------------- saltos

bool Lector::revisarSalto(uint8_t antes, uint8_t ahora) {
  const int8_t d = diferencia(posicionDe(antes, disco), posicionDe(ahora, disco));
  if (d != 1) seguidas = 0;
  else if (seguidas < 255) seguidas++;

  if (d >= -1 && d <= 1) return false;
  saltos++;
  return true;
}

// Si el motor avanza y la lectura baja de a una posición, SENTIDO_DE_GIRO está
// mal. Las lecturas falsas del natural suben y bajan de todo, pero son cortas:
// por eso compara solo las que duraron. "giro" es cuánto giró el motor con la
// lectura de antes.
void Lector::mirarSentido(uint8_t antes, int32_t giro) {
  if (giro < FIRME) return;                         // corta, o el motor retrocedía
  const int8_t d = diferencia(posicionDe(firme, disco), posicionDe(antes, disco));
  firme = antes;
  if (d == 1) bajadas = 0;
  if (d == -1 && bajadas < 255) bajadas++;
}

// Al levantar el brazo las pistas se apagan de a una, y eso parece una
// seguidilla de saltos. Para poder descontarlos después, se guarda la cuenta
// cada vez que termina una lectura confiable: una que vino de la posición de al
// lado, duró lo suficiente y coincide con lo que giró el motor.
bool Lector::eraConfiable(int32_t mp, uint32_t milisegundos) const {
  if (milisegundos - msLectura >= CONFIABLE_MS) return true;
  if (seguidas < (disco == DISCO_GRAY ? SEGUIDAS_GRAY : SEGUIDAS_NATURAL)) return false;
  if (mp - mpLectura < CONFIABLE) return false;
  return !ceroConocido || !esSalto(posicionReal(mp, mpCero, mpv), posicionDe(lectura, disco));
}

// Un paso termina cuando la lectura llega a la posición de al lado. En el medio
// el disco natural muestra otras, que no cuentan.
void Lector::mirarPaso(uint8_t antes, uint8_t ahora, int32_t giro) {
  if (giro != 0) sentido = giro < 0 ? -1 : 1;
  if (distancia(giro, 0) >= FIRME) llegada = posicionDe(antes, disco);
  const uint8_t posicionNueva = posicionDe(ahora, disco);
  if (diferencia(llegada, posicionNueva) != sentido) return;
  llegada = posicionNueva;
  ultimoPaso = sentido;
}

// ---------------------------------------------------------------- qué disco es

// Usa el motor como regla: mide cuánto gira entre una vez que se destapa la
// pista de afuera y la siguiente. En el natural son 2 posiciones; en el Gray, 4.
void Lector::reconocerDisco(uint8_t antes, uint8_t ahora, int32_t mp) {
  const bool veiaLuz = antes & 1;
  const bool veLuz = ahora & 1;
  if (veiaLuz == veLuz) return;                     // no fue la pista de afuera
  if (!veLuz) {                                     // se tapó
    mpBajada = mp;
    return;
  }
  if (distancia(mp, mpBajada) < REBOTE) return;     // se destapó, pero era un rebote

  const int32_t tramo = distancia(mp, mpSubida);
  const bool hayTramo = haySubida;
  mpSubida = mp;
  haySubida = true;
  if (!hayTramo) return;

  uint8_t voto = DISCO_SIN_IDENTIFICAR;
  if (tramo >= NATURAL_MINIMO && tramo <= NATURAL_MAXIMO) voto = DISCO_NATURAL;
  if (tramo >= GRAY_MINIMO && tramo <= GRAY_MAXIMO) voto = DISCO_GRAY;

  if (voto != candidato) {
    candidato = voto;
    votos = 0;
  }
  if (votos < 255) votos++;

  if (discoElegido != DISCO_SIN_IDENTIFICAR) return;   // lo fijó el usuario
  if (voto == DISCO_SIN_IDENTIFICAR || voto == disco) return;
  if (disco == DISCO_SIN_IDENTIFICAR) {
    if (votos >= VOTOS_PARA_RECONOCER) fijarDisco(voto);
  } else if (votos >= VOTOS_PARA_CAMBIAR) {
    fijarDisco(voto);
    ceroConocido = false;                              // el disco nuevo puede estar girado
  }
}

void Lector::fijarDisco(uint8_t cual) {
  // Los saltos de un disco no se mezclan con los del otro.
  if (ultimoDisco != DISCO_SIN_IDENTIFICAR && cual != ultimoDisco) contadoresEnCero();
  ultimoDisco = cual;
  disco = cual;
}

void Lector::elegirDisco(uint8_t cual) {
  if (cual != DISCO_SIN_IDENTIFICAR) {
    fijarDisco(cual);
  } else if (discoElegido != DISCO_SIN_IDENTIFICAR) {
    disco = DISCO_SIN_IDENTIFICAR;                     // que lo reconozca de nuevo
    empezarReconocimiento();
  }
  discoElegido = cual;
}

// ---------------------------------------------------------------- el cero

// El cero es cuando la pista de adentro (bit 7) se tapa girando hacia adelante:
// ahí el disco pasa de 255 a 0, sea natural o Gray. También se tapa al levantar
// el brazo, así que no hay que creerle enseguida.
bool Lector::buscarCero(uint8_t antes, uint8_t ahora, int32_t mp) {
  if (ceroAVerificar) {
    const int32_t lejos = mp - mpAVerificar;
    if (lejos < -POSICION) {
      ceroAVerificar = false;                          // el disco volvió para atrás
    } else {
      // Miro qué lectura había unas posiciones más allá. Es la anterior, porque
      // esta es la primera que aparece después de ese lugar. Entre las posiciones
      // 4 y 7, los dos discos dan siempre algo entre 4 y 7; y entre la 32 y la
      // 63, algo entre 32 y 63. La primera vez alcanza con mirar en la 5. Si ya
      // había un cero y este aparece en otro lado, desconfío y espero a la 37.
      const uint8_t donde = ceroConocido ? 37 : 5;
      const uint8_t minimo = ceroConocido ? 32 : 4;
      if (lejos <= donde * POSICION + POSICION / 2) return false;
      ceroAVerificar = false;
      if (antes >= minimo && antes < 2 * minimo) {
        anotarCero(mpAVerificar);
        return true;
      }
    }
  }

  const bool seTapo = (antes & 0x80) && !(ahora & 0x80);
  if (!seTapo) return false;

  const int32_t cero = mp + desfase;
  if (ceroConocido) {
    const int32_t vuelta = mpv / 10;
    const int32_t recorrido = cero - mpCero;
    if (distancia(recorrido, 0) < vuelta / 2) return false;      // es el mismo de recién
    if (distancia(recorrido, vuelta) <= POSICION) {              // justo una vuelta: es seguro
      anotarCero(cero);
      return true;
    }
  }
  ceroAVerificar = true;
  mpAVerificar = cero;
  return false;
}

void Lector::anotarCero(int32_t mp) {
  if (ceroConocido) {
    const int32_t vuelta = mpv / 10;
    const int32_t recorrido = mp - mpCero;
    if (distancia(recorrido, vuelta) <= vuelta / 30) {
      // Promedio de las últimas vueltas, para que un medio paso de más o de
      // menos no mueva la medida.
      if (vueltasMedidas < 8) vueltasMedidas++;
      mpv += (int16_t)((recorrido * 10 - (int32_t)mpv) / vueltasMedidas);
      corrimiento = (empiezaTarde + terminaTemprano) / 2;
    }
  }
  empiezaTarde = -POSICION / 2;
  terminaTemprano = POSICION / 2;
  mpCero = mp;
  ceroConocido = true;
  vioElCero = true;
  vueltas++;
}

// ---------------------------------------------------------------- dónde parar

// En cámara lenta el disco para en la mitad de cada posición. Con sensores
// perfectos alcanzaría con contar desde el cero. Pero cada uno está un poquito
// corrido: unas lecturas empiezan tarde y otras terminan temprano. Para que quede
// firme en las 256 posiciones, en cada vuelta busca la que empezó más tarde y la
// que terminó más temprano, y para justo en el medio de las dos.
void Lector::mirarMargen(int32_t mp) {
  const int32_t giro = mp - mpLectura;                 // lo que duró la lectura
  if (giro < DUDOSA || sentido < 0) return;            // un rebote, o entró marcha atrás

  // ¿Era la que tocaba en ese lugar, o una falsa?
  const int32_t mitad = mp - giro / 2;
  const int8_t lejos = diferencia(posicionReal(mitad, mpCero, mpv), posicionDe(lectura, disco));
  if (lejos < -1 || lejos > 1) return;
  const int32_t centro = mitad + hastaLaMitad(mitad, 0) + lejos * POSICION;
  if (distancia(mitad, centro) > POSICION * 3 / 4) return;

  if (mpLectura - centro > empiezaTarde) empiezaTarde = mpLectura - centro;
  if (mp - centro < terminaTemprano) terminaTemprano = mp - centro;

  // Hasta completar la primera vuelta, se arregla con lo que vio.
  if (vueltasMedidas == 0) corrimiento = (empiezaTarde + terminaTemprano) / 2;
}

// ---------------------------------------------------------------- el brazo

void Lector::notarMovimiento(int32_t mp, uint32_t milisegundos) {
  if (mp == mpVisto) return;
  mpVisto = mp;
  msMovimiento = milisegundos;
}

void Lector::revisar(int32_t mp, uint32_t milisegundos) {
  notarMovimiento(mp, milisegundos);
  if (!hayAnterior) return;

  if (brazoLevantado) {
    if (lectura != 0 && milisegundos - msLuz >= LUZ_MS) {
      brazoLevantado = false;
      empezarReconocimiento();
    }
    return;
  }

  if (lectura != 0) return;

  // Todo oscuro: o es la posición 0 o levantaron el brazo.
  int32_t limite = OSCURO_CERCA_DEL_CERO;
  if (ceroConocido) {
    const int8_t lejos = diferencia(0, posicionReal(mpLectura, mpCero, mpv));
    if (lejos < -3 || lejos > 3) limite = OSCURO_LEJOS_DEL_CERO;
  } else if (disco == DISCO_GRAY && saltos != saltosFirmes) {
    limite = OSCURO_LEJOS_DEL_CERO;      // el Gray llega al cero sin saltos: no es el cero
  }
  const bool giroDemasiado = distancia(mp, mpLectura) >= limite;

  // Con el disco parado no lo pudo apagar el disco.
  const bool parado = milisegundos - msMovimiento >= QUIETO_MS &&
                      milisegundos - msLectura >= OSCURO_QUIETO_MS;
  const bool loApagoElBrazo = seApagoQuieto || !puedeEstarOscuro(mp);

  if (giroDemasiado || (parado && loApagoElBrazo)) seLevantoElBrazo();
}

// Con el brazo puesto se ve todo oscuro en la posición 0 y, en el disco natural,
// en bordes como el de 127 a 128, si unas pistas se tapan antes de que las otras
// se destapen. Una pista destapada a los dos lados del borde no se tapa nunca.
bool Lector::puedeEstarOscuro(int32_t mp) const {
  if (!ceroConocido || disco == DISCO_SIN_IDENTIFICAR) return true;     // no se sabe
  mp -= corrimiento;
  uint8_t antes = posicionReal(mp - BORDE, mpCero, mpv);
  uint8_t despues = posicionReal(mp + BORDE, mpCero, mpv);
  if (disco == DISCO_GRAY) {
    antes = codigoGray(antes);
    despues = codigoGray(despues);
  }
  return (antes & despues) == 0;
}

void Lector::seLevantoElBrazo() {
  brazoLevantado = true;
  saltos = saltosFirmes;                 // los de recién eran por levantarlo
  if (discoElegido == DISCO_SIN_IDENTIFICAR) disco = DISCO_SIN_IDENTIFICAR;
  ceroConocido = false;                  // cuando vuelva puede haber otro disco
  ceroAVerificar = false;
}

void Lector::quedarseSinLuz(uint32_t milisegundos) {
  saltosFirmes = saltos;                 // los que contó hasta acá son de verdad
  seLevantoElBrazo();
  vioElCero = false;                     // al volver la luz puede estar en otro lado
  msLuz = milisegundos;
}

void Lector::suponerBrazoPuesto(int32_t mp) {
  if (!brazoLevantado) return;
  brazoLevantado = false;
  seApagoQuieto = false;
  mpLectura = mp;
  empezarReconocimiento();
}

// ---------------------------------------------------------------- preguntas

int16_t Lector::posicion() const {
  if (disco == DISCO_SIN_IDENTIFICAR) return -1;
  return posicionDe(lectura, disco);
}

int16_t Lector::real(int32_t mp) const {
  if (!ceroConocido) return -1;
  return posicionReal(mp, mpCero, mpv);
}

int8_t Lector::error(int32_t mp) const {
  if (disco == DISCO_SIN_IDENTIFICAR || !ceroConocido) return 0;
  return diferencia(posicionReal(mp, mpCero, mpv), posicionDe(lectura, disco));
}

bool Lector::vaAlReves() const {
  return bajadas >= BAJADAS_AL_REVES;
}

uint8_t Lector::cambiaron(uint8_t codigo) const {
  if (ultimoPaso == 0) return 0;
  return bitsDistintos(codigoDe(llegada, codigo), codigoDe(llegada - ultimoPaso, codigo));
}

int16_t Lector::hastaElCentro(int32_t mp, uint8_t cuantasMas) const {
  return hastaLaMitad(mp - corrimiento, cuantasMas);
}

// Lo mismo, si los sensores estuvieran perfectos.
int16_t Lector::hastaLaMitad(int32_t mp, uint8_t cuantasMas) const {
  if (!ceroConocido) return (int16_t)(((int32_t)cuantasMas * mpv + 1280) / 2560);

  // Todo en décimas de medio paso. Una posición mide mpv / 256, así que el
  // centro de la posición p está en (2p + 1) * mpv / 512.
  const int32_t avance = avanceEnLaVuelta(mp, mpCero, mpv);
  const int32_t actual = avance * 256 / mpv;
  const int32_t centro = (2 * (actual + cuantasMas) + 1) * mpv / 512;
  const int32_t falta = centro - avance;
  return (int16_t)((falta + (falta < 0 ? -5 : 5)) / 10);
}

bool Lector::convieneCorrerse(int32_t mp) const {
  if (!vioElCero) return false;
  // El eje tiene dos caras planas: el disco puede volver girado media vuelta,
  // y entonces el cero queda en la posición 128.
  const uint8_t p = posicionReal(mp, mpCero, mpv) & 127;
  return p <= 2 || p >= 126;
}
