/*
  PRUEBA DE LAS LUCES
  Para revisar la plaquita de las luces sola, antes de unirla a la principal.
  Sirve con un Arduino Uno o Nano.

  Prende los 16 LED de a uno, y el Monitor Serie dice cuál tiene que estar
  prendido. Después van los ocho blancos juntos y los ocho rojos juntos. Se
  repite todo el tiempo.


  ANTES DE ENCHUFAR

    Con el tester, 5V y GND no tienen que sonar entre sí. Son las patas 19 y 4
    del chip.


  CONEXIONES

    Van cinco cablecitos macho-hembra: la hembra en cada patita y el macho en el
    Uno. Mirando la placa del lado del cobre, con las luces abajo, están así:

        LOAD o
                             o GND
              DIN o
                        o CLK
                   o 5V

        5V ........ 5V
        GND ....... GND
        DIN ....... 11
        CLK ....... 12
        LOAD ...... 10

    Antes de tocar un cable, desenchufá el USB.


  CÓMO SE USA

    1. Cargá el programa y abrí el Monitor Serie a 115200 baudios.
    2. Mirá los LED de frente, con el chip arriba: el 128 es el de la izquierda.
    3. Comparalos con lo que dice el Monitor Serie.


  SI ALGO NO COINCIDE

    No prende ninguno ........ mirá los cinco cables. Después, la muesca del chip:
                               de frente, va hacia la derecha
    Falta un LED solo ........ está al revés o mal soldado. Al revés, a veces
                               brilla un poco cuando no le toca
    Falta una luz entera,
    la blanca y la roja ...... la pata del chip que va a esa luz
    Faltan todos los rojos,
    o los de una punta ....... uno de los cuatro puentes de alambre
    Prenden dos luces juntas . hay estaño uniendo dos patas del chip
    Sale rojo donde dice
    blanco, y al revés ....... esos dos LED están cambiados de lugar
*/

const uint8_t PIN_CARGA = 10;        // LOAD. Son los mismos que en el cuadro
const uint8_t PIN_DATOS = 11;        // DIN
const uint8_t PIN_RELOJ = 12;        // CLK

const uint16_t DE_A_UNO_MS = 700;    // cuánto dura prendido cada LED
const uint16_t JUNTOS_MS = 1500;     // y cuánto los ocho de un color

// Los registros del chip, el MAX7219: uno para cada color, y los de ajuste.
const uint8_t ROJOS = 1, BLANCOS = 2;
const uint8_t DECODIFICAR = 9, INTENSIDAD = 10, ULTIMO_COLOR = 11, DESPIERTO = 12, PRUEBA = 15;

// Qué bit prende cada luz, de la izquierda (la del 128) a la derecha (la del 1).
const uint8_t LUZ[8] = {0x40, 0x02, 0x20, 0x01, 0x10, 0x04, 0x80, 0x08};


void setup() {
  pinMode(PIN_CARGA, OUTPUT);
  pinMode(PIN_DATOS, OUTPUT);
  pinMode(PIN_RELOJ, OUTPUT);
  Serial.begin(115200);
  Serial.println();
  Serial.println(F("PRUEBA DE LAS LUCES"));
  Serial.println(F("Miralas de frente, con el chip arriba: el 128 es el de la izquierda."));
  Serial.println();
}


void loop() {
  deAUno(F("Blanco del "), BLANCOS);
  deAUno(F("Rojo del "), ROJOS);
  Serial.println(F("Los ocho blancos"));
  prender(BLANCOS, 0xFF);
  delay(JUNTOS_MS);
  Serial.println(F("Los ocho rojos"));
  prender(ROJOS, 0xFF);
  delay(JUNTOS_MS);
  Serial.println();
}


void deAUno(const __FlashStringHelper *nombre, uint8_t color) {
  for (uint8_t i = 0; i < 8; i++) {
    Serial.print(nombre);
    Serial.println(128 >> i);
    prender(color, LUZ[i]);
    delay(DE_A_UNO_MS);
  }
}


// Prende los LED de un color y apaga los del otro. Los ajustes van cada vez: si un cable
// hace un falso contacto, el chip se acomoda solo en el paso siguiente.
void prender(uint8_t color, uint8_t cuales) {
  alChip(PRUEBA, 0);
  alChip(DECODIFICAR, 0);            // son luces sueltas, no números
  alChip(ULTIMO_COLOR, 1);
  alChip(INTENSIDAD, 7);             // el brillo que trae el cuadro
  alChip(color == ROJOS ? BLANCOS : ROJOS, 0);
  alChip(color, cuales);
  alChip(DESPIERTO, 1);
}


// Manda un valor a un registro del chip: 16 bits, y la carga para que los use.
void alChip(uint8_t registro, uint8_t valor) {
  shiftOut(PIN_DATOS, PIN_RELOJ, MSBFIRST, registro);
  shiftOut(PIN_DATOS, PIN_RELOJ, MSBFIRST, valor);
  digitalWrite(PIN_CARGA, HIGH);
  digitalWrite(PIN_CARGA, LOW);
}
