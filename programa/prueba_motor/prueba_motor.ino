/*
  PRUEBA DEL MOTOR
  Para saber, antes de fabricar nada, si tu motor anda bien solo con el USB.
  Sirve con un Arduino Uno o Nano y la plaquita verde del motor.

  Primero mide cuánto bajan los 5 V cuando el motor gasta. Después lo hace girar
  como en el cuadro, cada vez más rápido.


  ANTES DE ENCHUFAR, MEDÍ EL MOTOR

    Con el motor desconectado de la plaquita y el tester en ohms, medí entre el
    cable rojo y cualquiera de los otros cuatro:

      hasta 55 ohm     es el de 5 V: sirve
      más de 60 ohm    es el de 12 V, que por fuera es igual. Con el USB le queda
                       muy poca fuerza: conviene comprar el de 5 V


  CONEXIONES (las mismas que en el cuadro)

      Plaquita verde        Arduino
        IN1 ................ A3
        IN2 ................ A2
        IN3 ................ A1
        IN4 ................ A0
        +  ................. 5V
        -  ................. GND

    El puentecito negro que está al lado del + y el - va puesto.

    ¡OJO! No conectes ninguna otra fuente. Con 9 o 12 V en el pin 5V se quema
    el Arduino.


  CÓMO SE USA

    1. Pegale al eje una banderita de cinta, para ver las vueltas.
    2. Cargá el programa y abrí el Monitor Serie a 115200 baudios.
    3. Mirá la banderita: después de cada vuelta tiene que quedar donde empezó.
       Probá también frenarla apenas con un dedo: tiene que seguir.

    Para repetir, apretá el botón RESET del Arduino.
*/

#if !defined(__AVR_ATmega328P__)
#error "En Herramientas, elegi la placa Arduino Uno o Arduino Nano"
#endif

// Las cuatro bobinas en los ocho medios pasos, igual que en el cuadro. Cada 1 es
// una bobina prendida: IN1 a la izquierda (pin A3) e IN4 a la derecha (pin A0).
const uint8_t MEDIOS_PASOS[8] = {0b1000, 0b1100, 0b0100, 0b0110,
                                 0b0010, 0b0011, 0b0001, 0b1001};

const uint16_t VUELTA = 4076;        // medios pasos en una vuelta del eje
const float ACELERACION = 543;       // de 0 a 8 vueltas por minuto en un segundo

const float BAJA_POCO = 1.2;         // en %: menos que esto es que casi no gasta
const float BAJA_MUCHO = 10;         // en %: más que esto es demasiado

uint8_t paso = 0;                    // en cuál de los ocho medios pasos está


void setup() {
  DDRC |= 0x0F;                      // A0 a A3 son salidas
  Serial.begin(115200);
  Serial.println();
  Serial.println(F("PRUEBA DEL MOTOR"));
  Serial.println(F("Si esto vuelve a empezar solo, el Arduino se reinició: no le alcanza la corriente."));
  Serial.println();

  medirLos5V();

  Serial.println(F("2. UNA VUELTA A CADA VELOCIDAD"));
  Serial.println(F("   Después de cada una, la banderita tiene que quedar donde empezó."));
  delay(3000);
  darUnaVuelta(F("como en casa, "), 3, true);
  darUnaVuelta(F("como en clase, "), 3, false);
  darUnaVuelta(F("como en clase, "), 5, false);
  darUnaVuelta(F("como en clase, "), 8, false);
  darUnaVuelta(F("de más, "), 10, false);
  darUnaVuelta(F("de más, "), 12, false);
  Serial.println();

  Serial.println(F("3. TERMINÓ"));
  Serial.println(F("   Si hasta 8 volvió siempre a su lugar, el motor sirve y alcanza con el USB."));
  Serial.println(F("   Las de 10 y 12 son para ver cuánta fuerza sobra: si ahí falla, no importa."));
  Serial.println(F("   Mirando el eje de frente, tuvo que girar como las agujas del reloj. Si giró"));
  Serial.println(F("   al revés también sirve: anotalo, y en cuadro_gray poné SENTIDO_DE_GIRO en -1."));
}


void loop() {}


void bobinas(uint8_t cuales) {
  PORTC = (PORTC & 0xF0) | cuales;
}


// ------------------------------------------------------- cuánto bajan los 5 V

// Dos bobinas juntas gastan casi lo mismo que el cuadro entero en modo clase. Si con
// eso el voltaje baja poco, el puerto y el cable alcanzan.
void medirLos5V() {
  Serial.println(F("1. LOS 5 V, CUANDO EL MOTOR GASTA"));
  const float apagado = medirCon(F("   motor apagado   "), 0b0000);
  medirCon(F("   una bobina      "), 0b1000);
  const float dos = medirCon(F("   dos bobinas     "), 0b1100);
  bobinas(0);

  const float baja = 100 * (apagado - dos) / apagado;
  Serial.print(F("   Con dos bobinas baja un "));
  Serial.print(baja, 1);
  Serial.println(F(" %."));
  if (baja < BAJA_POCO) {
    Serial.println(F("   CASI NO GASTA: fijate que la plaquita tenga los 5 V y el puentecito puesto."));
    Serial.println(F("   Si están bien, el motor puede ser el de 12 V: medilo con el tester."));
  } else if (baja < BAJA_MUCHO) {
    Serial.println(F("   BIEN: este puerto y este cable alcanzan."));
  } else {
    Serial.println(F("   JUSTO: baja demasiado. Probá con un cable más corto o con otro puerto."));
  }
  Serial.println();
}


float medirCon(const __FlashStringHelper *nombre, uint8_t cuales) {
  bobinas(cuales);
  delay(300);
  const float voltios = voltaje();
  Serial.print(nombre);
  Serial.print(voltios, 2);
  Serial.println(F(" V"));
  return voltios;
}


// Cuántos voltios hay en el pin 5V. El chip los compara con una referencia de 1,1 V
// que trae adentro. Esa referencia puede estar corrida hasta un 10 %, así que el
// valor es aproximado, pero cuánto baja es confiable.
float voltaje() {
  ADMUX = _BV(REFS0) | 0b1110;       // medir la referencia, con los 5 V como máximo
  delay(5);
  uint32_t suma = 0;
  for (uint16_t i = 0; i < 500; i++) {
    ADCSRA |= _BV(ADSC);
    while (ADCSRA & _BV(ADSC)) {}
    suma += ADC;
  }
  return 1.1 * 1024 * 500 / suma;
}


// ------------------------------------------------------------- las vueltas

// En casa va de a medios pasos, con 4 milisegundos de corriente en cada uno. En
// clase prende una bobina por vez, sin cortar.
void darUnaVuelta(const __FlashStringHelper *nombre, uint8_t rpm, bool enCasa) {
  Serial.print(F("   "));
  Serial.print(nombre);
  Serial.print(rpm);
  Serial.print(F(" vueltas por minuto... "));

  const float tope = rpm * (VUELTA / 60.0);           // en medios pasos por segundo
  for (uint16_t i = 1; i <= VUELTA; i++) {
    const uint32_t empezo = micros();

    // Arranca y frena de a poco, como en el cuadro.
    const uint16_t hastaLaPunta = i <= VUELTA / 2 ? i : VUELTA + 1 - i;
    float velocidad = sqrt(2 * ACELERACION * hastaLaPunta);
    if (velocidad > tope) velocidad = tope;
    const uint32_t dura = 1000000 / velocidad;        // en microsegundos

    paso++;
    bobinas(MEDIOS_PASOS[enCasa ? paso & 7 : paso & 6]);
    while (micros() - empezo < dura) {
      if (enCasa && micros() - empezo >= 4000) bobinas(0);
    }
  }
  delay(200);
  bobinas(0);
  Serial.println(F("lista"));
  delay(2500);                                        // para mirar la banderita
}
