/*
  PRUEBA DE UN SENSOR
  Va antes de soldar nada. Sirve con un Arduino Uno o Nano, sobre la mesa y
  sin ninguna pieza impresa.

  Prende un LED infrarrojo, mira cuánta luz le llega a un fototransistor
  LPT2021 y dice si la pareja sirve para el cuadro.


  QUÉ HACE FALTA

    1 LED infrarrojo de 3 mm
    1 fototransistor LPT2021
    1 resistencia de 220 ohm, para el LED (sirve cualquiera de 150 a 330)
    1 resistencia de 10 k, para el fototransistor


  CONEXIONES

          SENSOR                              LED INFRARROJO

           5V                                     pin 8
           |                                        |
         [10 k]                                  [220 ohm]
           |                                        |
           +-------- A0                             | pata LARGA (+)
           |                                      (LED)
           | pata CORTA (colector)                  | pata corta (-)
       (LPT2021)                                    |
           | pata LARGA (emisor)                   GND
           |
          GND


  ¡OJO CON LAS PATAS! En el LPT2021 la pata LARGA es el emisor y va a GND.
  Es al revés que en un LED, donde la larga va al positivo.

  Hay una versión, la LPT2021-R-PF, que las trae invertidas. Si con la luz
  enfrente dice POCA LUZ o TAPADO, probá el sensor con las patas al revés: no
  se quema. Si así anda, anotalo: en la placa, la pata larga va al otro pad.


  CÓMO SE USA

    1. Acostá el LED y el sensor sobre la mesa, mirándose, con 2 cm entre las
       dos puntas. Lejos del sol. Unilos con cablecitos macho-hembra.
    2. Cargá el programa y abrí el Monitor Serie a 115200 baudios.
    3. Mové un poco el LED hasta encontrar el voltaje más bajo.
    4. Probá los ocho LED con un mismo sensor, y después los ocho sensores con
       un mismo LED. Apartá los que den mucho peor que los demás.


  QUÉ TIENE QUE DAR

    Menos de 1 V a 2 cm           Sirve, y en el cuadro le va a sobrar luz:
                                  ahí le llega más o menos el doble.
    Menos de 1 V recién a 1,5 cm  Sirve, pero justo. Antes de soldar mirá el
                                  plan B: está al principio de cuadro_gray, en
                                  RESISTENCIAS_DEL_NANO.
    Hay que acercarlos más        No alcanza. Probá el sensor con las patas al
                                  revés. Si sigue igual, cambialo.

  Con el LED apagado, o tapado, tiene que dar más de 4 V.

  Cuando tengas impreso un disco, poné su parte negra entre los dos: tiene que
  decir TAPADO. Si sigue viendo la luz, ese negro no sirve: hay negros que
  dejan pasar el infrarrojo.
*/

const uint8_t PIN_LED    = 8;     // LED infrarrojo, con su resistencia
const uint8_t PIN_SENSOR = A0;    // unión del fototransistor con la de 10 k

const float VOLTAJE_CON_LUZ = 1.0;   // con luz tiene que dar menos que esto
const float VOLTAJE_SIN_LUZ = 4.0;   // sin luz tiene que dar más que esto

bool vioLaLuz = false;       // alguna vez dio menos de 1 V con el LED prendido
bool vioTapado = false;      // alguna vez dio más de 4 V con el LED prendido
bool yaAvise = false;


void setup() {
  pinMode(PIN_LED, OUTPUT);
  Serial.begin(115200);
  Serial.println();
  Serial.println(F("PRUEBA DE UN SENSOR"));
  Serial.println(F("Recordá: en el LPT2021 la pata LARGA es el emisor y va a GND."));
  Serial.println(F("Algunos las traen invertidas. Probarlo al revés no lo quema."));
  Serial.println(F("Bueno: menos de 1 V con luz y más de 4 V sin luz."));
  Serial.println();
}


void loop() {
  float conLed = medir(HIGH);        // con el LED infrarrojo prendido
  float sinLed = medir(LOW);         // con el LED infrarrojo apagado

  Serial.print(F("LED prendido "));
  Serial.print(conLed, 2);
  Serial.print(F(" V  "));
  dibujarBarra(conLed);
  Serial.print(F("  LED apagado "));
  Serial.print(sinLed, 2);
  Serial.print(F(" V   "));
  darVeredicto(conLed, sinLed);

  // Cuando ya vio las dos cosas, lo dice una sola vez.
  if (vioLaLuz && vioTapado && !yaAvise) {
    yaAvise = true;
    Serial.println();
    Serial.println(F(">>> PRUEBA COMPLETA: ve la luz y el material la tapa. Esta pareja sirve."));
    Serial.println(F(">>> Si lo diste vuelta, anotalo: en la placa, la pata larga va al otro pad."));
    Serial.println();
  }
  delay(300);
}


// Prende o apaga el LED y devuelve el voltaje del sensor.
// Promedia durante 20 ms para que no moleste el parpadeo de las lámparas.
float medir(uint8_t estadoDelLed) {
  digitalWrite(PIN_LED, estadoDelLed);
  delay(20);                                  // tiempo para que se acomode

  uint32_t suma = 0;
  uint16_t cuantas = 0;
  uint32_t inicio = millis();
  while (millis() - inicio < 20) {
    suma += analogRead(PIN_SENSOR);
    cuantas++;
  }
  return suma * 5.0 / 1023.0 / cuantas;
}


void darVeredicto(float conLed, float sinLed) {
  if (sinLed < VOLTAJE_SIN_LUZ) {
    // Con el LED apagado tendría que estar a oscuras, y no lo está.
    if (sinLed < VOLTAJE_CON_LUZ) {
      Serial.println(F("MAL: ve luz con el LED apagado. Alejalo del sol o revisá las conexiones"));
    } else {
      Serial.println(F("DUDOSO: entra luz de afuera. Tapalo del sol y de las lámparas"));
    }
  } else if (conLed < VOLTAJE_CON_LUZ) {
    vioLaLuz = true;
    Serial.println(F("BIEN: ve la luz y descansa cuando se apaga"));
  } else if (conLed <= VOLTAJE_SIN_LUZ) {
    Serial.println(F("POCA LUZ: alinealos mejor, o probá el sensor con las patas al revés"));
  } else {
    vioTapado = true;
    Serial.println(F("TAPADO: no ve la luz. Si no lo tapaste vos, probá el sensor con las patas al revés"));
  }
}


// Una barra de 0 a 5 V: cuanto más corta, más luz llega.
void dibujarBarra(float voltaje) {
  Serial.print('[');
  for (uint8_t i = 0; i < 20; i++) {
    Serial.print(voltaje * 4 > i + 0.5 ? '#' : ' ');
  }
  Serial.print(']');
}
