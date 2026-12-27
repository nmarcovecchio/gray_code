/*
  PRUEBAS DE LA LÓGICA

  Usa el archivo real del programa, cuadro_gray/logica.cpp, y le da de comer dos
  discos simulados. Cada pista tiene su sensor un poco corrido y su ranura un
  poco más ancha o más angosta, así los bits cambian a destiempo, como en el
  cuadro de verdad.

  Se compila y se corre en la compu con probar.ps1.
*/

#include "../cuadro_gray/logica.cpp"

extern "C" int printf(const char *formato, ...);

// ---------------------------------------------------------------- ayudas

int fallas = 0;
int fallasDeEsta = 0;

void controlar(bool bien, const char *que, long a = 0, long b = 0) {
  if (bien) return;
  fallas++;
  if (++fallasDeEsta <= 5) printf("      FALLA: %s (%ld, %ld)\n", que, a, b);
}

void titulo(const char *texto) {
  printf("  %s\n", texto);
  fallasDeEsta = 0;
}

void resultado(const char *texto, long a = 0, long b = 0) {
  printf(fallasDeEsta ? "      MAL. " : "      bien. ");
  printf(texto, a, b);
  printf("\n");
}

// Azar siempre igual, para que una falla se pueda repetir.
uint32_t semilla = 12345;
double azar(double desde, double hasta) {
  semilla = semilla * 1664525u + 1013904223u;
  return desde + (hasta - desde) * ((semilla >> 8) / 16777216.0);
}

void sembrar(int a, int b, int c) {
  semilla = 12345u + a * 1000003u + b * 7919u + c * 104729u;
}

double VUELTA = 4075.7728;                   // la de casi todos los 28BYJ-48
double LUGAR = VUELTA / 256;                 // medios pasos por posición

// ---------------------------------------------------------------- disco simulado

struct DiscoSimulado {
  uint8_t tipo;
  double cero;           // dónde está el borde entre 255 y 0, en medios pasos
  double corrido[8];     // cuánto se atrasa cada pista
  double ancho[8];       // cuánto más ancha se ve cada ranura

  void perfecto(uint8_t cual, double dondeEstaElCero) {
    tipo = cual;
    cero = dondeEstaElCero;
    for (int b = 0; b < 8; b++) corrido[b] = ancho[b] = 0;
  }

  // Los corrimientos de la vida real: hasta 0,3 mm de costado y 0,2 mm de ancho.
  // En la pista de adentro (bit 7) un medio paso son 0,054 mm; en la de afuera, el doble.
  void desparejo(uint8_t cual, double dondeEstaElCero, double mm = 0.3) {
    tipo = cual;
    cero = dondeEstaElCero;
    for (int b = 0; b < 8; b++) {
      const double mmPorPaso = (70 - 5 * b) * 2 * 3.14159265 / VUELTA;
      corrido[b] = azar(-mm, mm) / mmPorPaso;
      ancho[b] = azar(-0.2, 0.2) / mmPorPaso;
    }
  }

  uint8_t codigo(double mp) const {
    double x = (mp - cero) / LUGAR;
    long n = (long)x;
    if (x < n) n--;
    const uint8_t p = (uint8_t)(n & 255);
    return tipo == DISCO_GRAY ? (uint8_t)(p ^ (p >> 1)) : p;
  }

  uint8_t leer(double mp) const {
    uint8_t r = 0;
    for (int b = 0; b < 8; b++) {
      const double medio = (ancho[b] < 0 ? -ancho[b] : ancho[b]) / 2;
      const bool x = codigo(mp - corrido[b] - medio) >> b & 1;
      const bool y = codigo(mp - corrido[b] + medio) >> b & 1;
      if (ancho[b] >= 0 ? (x || y) : (x && y)) r |= 1 << b;
    }
    return r;
  }

  int posicion(double mp) const {
    double x = (mp - cero) / LUGAR;
    long n = (long)x;
    if (x < n) n--;
    return (int)(n & 255);
  }
};

// ---------------------------------------------------------------- banco de pruebas

// Junta el disco, el motor y la lógica.
struct Banco {
  Lector lector;
  DiscoSimulado disco;
  long mp;
  double ms;
  double msPorPaso;
  bool primera;
  uint8_t mascara;        // pistas que reciben luz: 255 con el brazo puesto
  int ultima;             // última lectura que se le pasó a la lógica
  long saltosContados;    // la misma cuenta, hecha acá por separado
  long ceros;
  long mpUltimoCero;
  double rebote;          // probabilidad de que un cambio rebote

  void iniciar(double rpm) {
    lector.iniciar(40760, 0);
    mp = 0;
    ms = 1000;
    msPorPaso = 60000.0 / (rpm * VUELTA);
    primera = true;
    mascara = 255;
    ultima = -1;
    saltosContados = ceros = mpUltimoCero = 0;
    rebote = 0;
  }

  void avisar(uint8_t lectura, bool hueco = false) {
    if (lectura == ultima) return;
    const uint8_t antes = (uint8_t)ultima;
    const bool conocido = lector.disco != 0 && !lector.brazoLevantado && ultima >= 0 && !hueco;
    ultima = lectura;
    Cambio c;
    c.muestra = (uint32_t)(ms * 4);
    c.mp = mp;
    c.lectura = lectura;
    c.hueco = hueco;
    if (conocido) {
      // La definición del acuerdo, escrita de otra manera.
      int a = lector.disco == 2 ? grayLento(antes) : antes;
      int b = lector.disco == 2 ? grayLento(lectura) : lectura;
      if ((a + 1) % 256 != b && (b + 1) % 256 != a) saltosContados++;
    }
    const uint8_t avisos = lector.cambio(c, (uint32_t)ms);
    if (avisos & HUBO_CERO) {
      ceros++;
      mpUltimoCero = lector.mpCero;
    }
  }

  static int grayLento(int codigo) {
    for (int n = 0; n < 256; n++) if ((n ^ (n >> 1)) == codigo) return n;
    return -1;
  }

  void mirar(double donde) {
    const uint8_t r = disco.leer(donde) & mascara;
    if (r != ultima && rebote > 0 && ultima >= 0 && azar(0, 1) < rebote) {
      const uint8_t antes = (uint8_t)ultima;
      avisar(r);
      avisar(antes);
    }
    avisar(r);
  }

  // Un medio paso para adelante o para atrás. El disco se mueve de a poco.
  void paso(int sentido = 1) {
    if (primera) {
      primera = false;
      mirar(mp);
    }
    mp += sentido;
    for (int s = 1; s <= 4; s++) mirar(mp - sentido + sentido * s / 4.0);
    ms += msPorPaso;
    lector.revisar(mp, (uint32_t)ms);
  }

  void girar(long pasos, int sentido = 1) {
    for (long i = 0; i < pasos; i++) paso(sentido);
  }

  void esperar(double cuantoMs) {
    for (double t = 0; t < cuantoMs; t += 10) {
      ms += 10;
      mirar(mp);
      lector.revisar(mp, (uint32_t)ms);
    }
  }
};

// ---------------------------------------------------------------- pruebas

void probarCodigos() {
  titulo("Códigos de las 256 posiciones");
  const int tabla[8][3] = {{0, 0, 0}, {1, 1, 1}, {2, 2, 3}, {3, 3, 2},
                           {70, 70, 101}, {127, 127, 64}, {128, 128, 192}, {255, 255, 128}};
  for (int i = 0; i < 8; i++) {
    controlar(codigoGray(tabla[i][0]) == tabla[i][2], "tabla del acuerdo", tabla[i][0]);
    controlar(posicionDe(tabla[i][1], DISCO_NATURAL) == tabla[i][0], "tabla natural", tabla[i][0]);
    controlar(posicionDe(tabla[i][2], DISCO_GRAY) == tabla[i][0], "tabla Gray", tabla[i][0]);
  }
  for (int n = 0; n < 256; n++) {
    controlar(posicionDeGray(codigoGray(n)) == n, "ida y vuelta", n);
    int cambian = codigoGray(n) ^ codigoGray((n + 1) & 255), bits = 0;
    while (cambian) { bits += cambian & 1; cambian >>= 1; }
    controlar(bits == 1, "en Gray cambia un solo bit", n, bits);
  }
  resultado("La tabla del acuerdo coincide y entre vecinas de Gray cambia un solo bit.");
}

void probarSaltos() {
  titulo("Definición de salto, con todos los pares posibles");
  for (int a = 0; a < 256; a++) {
    for (int b = 0; b < 256; b++) {
      const bool vecinas = (a + 1) % 256 == b || (b + 1) % 256 == a;
      controlar(esSalto(a, b) == (a != b && !vecinas), "salto", a, b);
    }
  }
  controlar(!esSalto(255, 0) && !esSalto(0, 255), "vuelta de 255 a 0");
  controlar(diferencia(255, 0) == 1 && diferencia(0, 255) == -1, "diferencia");
  resultado("65536 pares; de 255 a 0 cuenta como +1.");
}

void probarPosicionReal() {
  titulo("Posición real según el motor");
  const int vueltas[4] = {40758, 40760, 40770, 40960};
  for (int v = 0; v < 4; v++) {
    const long long mpv = vueltas[v];
    for (long mp = -9000; mp < 9000; mp++) {
      const long mp0 = 1234;
      long long resto = ((mp - mp0) * 10LL) % mpv;
      if (resto < 0) resto += mpv;
      controlar(posicionReal(mp, mp0, (uint16_t)mpv) == resto * 256 / mpv, "posición real", mp, (long)mpv);
    }
  }
  resultado("Igual a la fórmula del acuerdo en 72000 casos, también antes del cero.");
}

// Vueltas completas con los sensores corridos. Devuelve la cantidad de saltos.
void probarVueltas(uint8_t tipo) {
  titulo(tipo == DISCO_GRAY ? "Disco Gray, bits a destiempo" : "Disco natural, bits a destiempo");
  const int DISCOS = 150;
  long saltos = 0, minimo = 1000000, peorCero = 0, peorMpv = 0;
  for (int d = 0; d < DISCOS; d++) {
    sembrar(tipo, 7, d);
    Banco b;
    b.iniciar(d % 2 ? 1 : 8);
    b.disco.desparejo(tipo, azar(0, VUELTA));
    if (d % 3 == 0) b.rebote = 0.3;
    b.girar(4 * 4076 + 300);
    controlar(b.lector.disco == tipo, "disco reconocido", d, b.lector.disco);
    controlar(!b.lector.brazoLevantado, "brazo puesto", d);
    controlar(b.lector.ceroConocido, "encontró el cero", d);
    controlar((long)b.lector.saltos == b.saltosContados, "cuenta de saltos", b.lector.saltos, b.saltosContados);
    controlar((long)b.lector.vueltas == b.ceros, "vueltas", b.lector.vueltas, b.ceros);
    const double borde = b.disco.cero + b.disco.corrido[7] + b.disco.ancho[7] / 2;
    long pasadas = 0;
    for (int k = -1; k < 6; k++) if (borde + k * VUELTA > 0 && borde + k * VUELTA < b.mp) pasadas++;
    controlar(b.ceros == pasadas, "pasadas por el cero", b.ceros, pasadas);
    if (tipo == DISCO_GRAY) controlar(b.lector.saltos == 0, "saltos con Gray", d, b.lector.saltos);
    saltos += b.lector.saltos;
    if ((long)b.lector.saltos < minimo) minimo = b.lector.saltos;

    // El cero tiene que coincidir con el momento en que se tapa la pista del bit 7.
    double dif = (b.lector.mpCero - borde) / VUELTA;
    dif = (dif - (long)(dif + (dif < 0 ? -0.5 : 0.5))) * VUELTA;
    if (dif < 0) dif = -dif;
    if (dif > peorCero) peorCero = (long)(dif + 0.999);
    controlar(dif <= 1.01, "lugar del cero", d, (long)(dif * 100));
    long difMpv = (long)b.lector.mpv - 40758;
    if (difMpv < 0) difMpv = -difMpv;
    if (difMpv > peorMpv) peorMpv = difMpv;
    controlar(difMpv <= 15, "medios pasos por vuelta", d, b.lector.mpv);
  }
  if (tipo == DISCO_GRAY) {
    resultado("%ld discos de 4 vueltas: %ld saltos.", DISCOS, saltos);
  } else {
    controlar(minimo > 100, "el natural tiene que dar saltos", minimo);
    resultado("%ld discos de 4 vueltas: %ld saltos en promedio.", DISCOS, saltos / DISCOS);
  }
  printf("             Cero a menos de %ld medio paso; vuelta medida a menos de %ld décimas.\n", peorCero, peorMpv);
}

void probarNaturalPerfecto() {
  titulo("Disco natural con todos los bits cambiando a la vez");
  // No existe en la vida real. Sirve para ver que los saltos vienen del destiempo.
  Banco b;
  b.iniciar(1);
  b.disco.perfecto(DISCO_NATURAL, 500.5);
  b.girar(3 * 4076);
  controlar(b.lector.saltos == 0, "saltos", b.lector.saltos);
  controlar(b.lector.disco == DISCO_NATURAL, "disco", b.lector.disco);
  resultado("Cero saltos: los falsos aparecen solo cuando los bits cambian a destiempo.");
}

// Qué pasos entre posiciones dan lecturas falsas en el natural.
void probarCadaPaso() {
  titulo("Paso por paso, las 256 posiciones de cada disco");
  for (int tipo = 1; tipo <= 2; tipo++) {
    Banco b;
    b.iniciar(1);
    b.disco.desparejo(tipo, 0);
    // Todos los sensores en lugares distintos, así ningún par cambia a la vez.
    for (int i = 0; i < 8; i++) { b.disco.corrido[i] = (i * 3 % 8) * 0.9 - 3; b.disco.ancho[i] = 0; }
    b.mp = -800;
    b.girar(800 + 4076);                       // primero reconoce el disco y encuentra el cero
    int conSaltos = 0;
    for (int n = 0; n < 256; n++) {
      // Desde el centro de n hasta el centro de la siguiente.
      const long desde = (long)(b.disco.cero + VUELTA + (n + 0.5) * LUGAR);
      const long hasta = (long)(b.disco.cero + VUELTA + (n + 1.5) * LUGAR);
      while (b.mp < desde) b.paso();
      controlar(b.lector.posicion() == n, "posición en el centro", n, b.lector.posicion());
      controlar(b.lector.real(b.mp) == n, "posición real en el centro", n, b.lector.real(b.mp));
      controlar(b.lector.error(b.mp) == 0, "error en el centro", n);
      const uint32_t antes = b.lector.saltos;
      while (b.mp < hasta) b.paso();
      const bool hubo = b.lector.saltos != antes;
      if (hubo) conSaltos++;
      // En natural cambian varios bits a la vez en los pasos de impar a par.
      controlar(hubo == (tipo == DISCO_NATURAL && n % 2 == 1), "saltos en el paso", n, hubo);
    }
    resultado(tipo == 1 ? "Natural: %ld pasos con lecturas falsas (todos los de impar a par)."
                        : "Gray: %ld pasos con lecturas falsas.", conSaltos);
  }
}

void probarReconocimiento() {
  titulo("Reconocer el disco, arrancando en cada una de las 256 posiciones");
  for (int tipo = 1; tipo <= 2; tipo++) {
    double peor = 0, suma = 0;
    int casos = 0;
    for (int vez = 0; vez < 6; vez++) {
      for (int n = 0; n < 256; n++) {
        sembrar(tipo, vez, n);
        Banco b;
        b.iniciar(1);
        b.disco.desparejo(tipo, -(n + azar(0, 1)) * LUGAR);
        if (vez % 2) b.rebote = 0.3;
        long pasos = 0;
        while (b.lector.disco == 0 && pasos < 4076) { b.paso(); pasos++; }
        controlar(b.lector.disco == tipo, "disco equivocado", n, b.lector.disco);
        const double lugares = pasos / LUGAR;
        if (lugares > peor) peor = lugares;
        suma += lugares;
        casos++;
      }
    }
    resultado(tipo == 1 ? "Natural: tarda %ld posiciones en promedio, %ld en el peor caso."
                        : "Gray: tarda %ld posiciones en promedio, %ld en el peor caso.",
              (long)(suma / casos + 0.5), (long)(peor + 0.999));
  }
}

// Levanta el brazo en una posición. Las pistas se apagan de a una: primero la
// del bit 7, que es la punta del brazo.
void levantar(Banco &b, double tardaMs) {
  const double porPista = tardaMs / 8;
  for (int bit = 7; bit >= 0; bit--) {
    b.mascara &= ~(1 << bit);
    b.mirar(b.mp);
    double falta = porPista;
    while (falta >= b.msPorPaso) { b.paso(); falta -= b.msPorPaso; }
    b.ms += falta;
  }
}

void bajar(Banco &b, double tardaMs) {
  for (int bit = 0; bit <= 7; bit++) {
    b.mascara |= 1 << bit;
    b.esperar(tardaMs / 8);
  }
}

void probarBrazo() {
  titulo("Levantar el brazo en cada una de las 256 posiciones, y cambiar el disco");
  const double velocidades[4] = {0.5, 1, 3, 8};
  double peorMs[4] = {0, 0, 0, 0};
  int casos = 0;
  for (int tipo = 1; tipo <= 2; tipo++) {
    for (int v = 0; v < 4; v++) {
      for (int n = 0; n < 256; n += (v == 1 ? 1 : 3)) {
        sembrar(tipo, v, n);
        Banco b;
        b.iniciar(velocidades[v]);
        b.disco.desparejo(tipo, 60);
        // Una pasada por el cero y sigue hasta la posición n.
        b.girar(60 + 4076 + (long)((n + 0.5) * LUGAR));
        controlar(b.lector.disco == tipo && b.lector.ceroConocido, "arranque", n);
        const long antes = b.lector.saltos;

        levantar(b, 60 + (n * 37 % 400));
        const double oscuro = b.ms;
        long pasos = 0;
        while (!b.lector.brazoLevantado && pasos < 400) { b.paso(); pasos++; }
        controlar(b.lector.brazoLevantado, "no se dio cuenta", n, tipo);
        controlar(b.lector.posicion() == -1, "posición con el brazo levantado", n);
        controlar(b.lector.real(b.mp) == -1, "real con el brazo levantado", n);
        if (b.ms - oscuro > peorMs[v]) peorMs[v] = b.ms - oscuro;

        // Los saltos de levantarlo no cuentan. En natural se confunden con los
        // de la última posición: a lo sumo se pierden esos.
        const long de_mas = (long)b.lector.saltos - antes;
        if (tipo == DISCO_GRAY) controlar(de_mas == 0, "saltos al levantar", v * 1000 + n, de_mas);
        controlar(de_mas >= -8, "descontó saltos buenos", v * 1000 + n, de_mas);
        const long quedaron = b.lector.saltos;

        // Se corre si quedó donde no vería volver al brazo.
        if (b.lector.convieneCorrerse(b.mp)) b.girar(80);
        b.esperar(3000);
        controlar(b.lector.brazoLevantado, "siguió levantado", n);

        // Vuelve el mismo disco, el otro, o el mismo girado media vuelta.
        const int que = n % 3;
        const uint8_t nuevo = que == 1 ? 3 - tipo : tipo;
        const double giro = que == 2 ? VUELTA / 2 : 0;
        b.disco.desparejo(nuevo, 60 + giro);
        bajar(b, 200);
        b.esperar(1500);
        controlar(!b.lector.brazoLevantado, "no vio volver el brazo", n, tipo);
        controlar(b.lector.disco == 0, "disco a reconocer de nuevo", n, b.lector.disco);
        controlar((long)b.lector.saltos == quedaron, "saltos al bajar", n, b.lector.saltos);

        b.girar((long)(24 * LUGAR));
        controlar(b.lector.disco == nuevo, "disco nuevo", n, b.lector.disco);
        if (nuevo != tipo) {
          controlar(b.lector.saltos < 200 && (nuevo != DISCO_GRAY || b.lector.saltos == 0),
                    "contadores al cambiar de disco", n, b.lector.saltos);
        } else {
          controlar((long)b.lector.saltos >= quedaron, "contadores con el mismo disco", n);
        }
        b.girar(4076);
        controlar(b.lector.ceroConocido, "cero nuevo", n);
        const int e = b.lector.error(b.mp);
        controlar(tipo != nuevo || nuevo != DISCO_GRAY || (e >= -1 && e <= 1), "error después", n, e);
        casos++;
      }
    }
  }
  resultado("%ld casos. Con Gray no quedó ningún salto de más.", casos);
  printf("             Tarda en darse cuenta, a 0,5 / 1 / 3 / 8 rpm: %ld, %ld, %ld y %ld ms.\n",
         (long)peorMs[0], (long)peorMs[1], (long)peorMs[2], (long)peorMs[3]);
}

// Como levantar y bajar, pero sin que el motor frene.
void moverGirando(Banco &b, bool arriba, double tardaMs) {
  for (int i = 0; i < 8; i++) {
    if (arriba) b.mascara &= ~(0x80 >> i); else b.mascara |= 1 << i;
    b.mirar(b.mp);
    b.girar((long)(tardaMs / 8 / b.msPorPaso + azar(0, 1)));
  }
}

// Corren el brazo y lo vuelven a poner enseguida: queda oscuro por tres o cuatro
// posiciones. El Gray tiene que seguir en cero saltos, haya visto el cero o no.
void probarBrazoRapido() {
  titulo("Levantar el brazo y bajarlo enseguida, con el disco Gray girando");
  const double velocidades[4] = {0.5, 1, 3, 8};
  int casos = 0, alLado = 0;
  for (int v = 0; v < 4; v++) {
    for (int n = 0; n < 256; n++) {
      for (int vueltas = 0; vueltas <= 1; vueltas++) {
        for (int fijo = 0; fijo <= 1; fijo++) {
          sembrar(v, 16 + fijo, 2 * n + vueltas);
          Banco b;
          b.iniciar(velocidades[v]);
          // Llega a la posición n después de 40 posiciones, o de una vuelta y pico.
          const long hasta = (long)((40 + 256 * vueltas) * LUGAR);
          b.disco.desparejo(DISCO_GRAY, hasta - (n + 0.5) * LUGAR);
          if (fijo) b.lector.elegirDisco(DISCO_GRAY);
          b.girar(hasta);
          controlar(b.lector.disco == DISCO_GRAY && b.lector.saltos == 0, "arranque", n, b.lector.saltos);

          moverGirando(b, true, azar(30, 90));
          b.girar((long)azar(41, 70));
          moverGirando(b, false, azar(30, 90));
          b.esperar(1500);
          // Si el disco quedó justo en la posición 0 no ve volver al brazo. El
          // programa lo corre cinco posiciones, como acá.
          if (b.lector.brazoLevantado) { b.girar(80); b.esperar(1500); }
          controlar(!b.lector.brazoLevantado, "no vio volver el brazo", v * 1000 + n);
          b.girar((long)(40 * LUGAR));
          controlar(!b.lector.brazoLevantado && b.lector.disco == DISCO_GRAY, "no siguió normal", v * 1000 + n);
          // Pegado al cero hay que esperar más, para no confundirlo con la posición 0.
          const int lejos = n > 128 ? 256 - n : n;
          if (lejos > 6) controlar(b.lector.saltos == 0, "quedaron saltos", v * 1000 + n, b.lector.saltos);
          else if (b.lector.saltos != 0) alLado++;
          casos++;
        }
      }
    }
  }
  resultado("%ld veces: no queda ningún salto contado...", casos);
  printf("             ...salvo en %d, todas a menos de siete posiciones del cero.\n", alLado);
}

// Con un sensor que no anda, el disco pasa por posiciones oscuras que no
// tendría que tener. No hay que creer que es el brazo.
void probarSensorMuerto() {
  titulo("Un sensor que nunca ve luz no se confunde con el brazo levantado");
  const double velocidades[8] = {0.5, 1, 2, 3, 4, 5, 6, 8};
  int casos = 0;
  for (int tipo = 1; tipo <= 2; tipo++) {
    for (int bit = 0; bit < 8; bit++) {
      for (int vez = 0; vez < 24; vez++) {
        sembrar(tipo, 18 + bit, vez);
        Banco b;
        b.iniciar(velocidades[vez % 8]);
        b.disco.desparejo(tipo, 300);
        b.mascara = ~(1 << bit);
        bool algunaVez = false;
        for (int i = 0; i < 9000; i++) { b.paso(); algunaVez |= b.lector.brazoLevantado; }
        controlar(!algunaVez, "falso brazo levantado", 100 * tipo + bit, vez % 8);
        casos++;
      }
    }
  }
  resultado("%ld casos, con cada uno de los ocho sensores y los dos discos.", casos);

  // O un sensor muy corrido de su lugar: hasta un milímetro y medio.
  casos = 0;
  for (int bit = 0; bit < 8; bit++) {
    for (int vez = 0; vez < 160; vez++) {
      sembrar(2, 30 + bit, vez);
      Banco b;
      b.iniciar(velocidades[vez % 8]);
      b.disco.desparejo(DISCO_GRAY, 300);
      b.disco.corrido[bit] = azar(-1.5, 1.5) / ((70 - 5 * bit) * 2 * 3.14159265 / VUELTA);
      bool algunaVez = false;
      for (int i = 0; i < 9000; i++) { b.paso(); algunaVez |= b.lector.brazoLevantado; }
      controlar(!algunaVez, "falso brazo levantado con un sensor corrido", bit, vez % 8);
      casos++;
    }
  }
  resultado("%ld casos con un sensor hasta 1,5 mm fuera de su lugar.", casos);
}

void probarBrazoQuieto() {
  titulo("Levantar el brazo con el disco parado");
  int avisos = 0, ciegas = 0;
  for (int tipo = 1; tipo <= 2; tipo++) {
    for (int n = 0; n < 256; n++) {
      sembrar(tipo, 9, n);
      Banco b;
      b.iniciar(1);
      b.disco.desparejo(tipo, 60);
      b.girar(60 + 4076 + (long)((n + 0.5) * LUGAR));
      const int16_t alCentro = b.lector.hastaElCentro(b.mp, 0);
      if (alCentro > 0) b.girar(alCentro);
      b.esperar(5000);
      controlar(!b.lector.brazoLevantado, "parado no es levantado", n, tipo);
      const long antes = b.lector.saltos;
      // Se apagan de a una, con el motor quieto.
      for (int bit = 7; bit >= 0; bit--) { b.mascara &= ~(1 << bit); b.esperar(30); }
      b.esperar(1500);
      if (n == 0) {
        // Todo oscuro antes y después: imposible notarlo hasta que gire.
        if (!b.lector.brazoLevantado) ciegas++;
      } else {
        controlar(b.lector.brazoLevantado, "no se dio cuenta parado", n, tipo);
        controlar((long)b.lector.saltos == antes, "saltos al levantar parado", n, b.lector.saltos - antes);
        avisos++;
      }
    }
  }
  resultado("%ld de 510. En la posición 0 recién se nota al girar (%ld casos).", avisos, ciegas);

  // Más difícil: se apagan mientras el disco da sus últimos pasos y se detiene. De
  // 254 a 255 no se puede: apagarse justo ahí es igual que pasar por el cero.
  avisos = 0;
  for (int tipo = 1; tipo <= 2; tipo++) {
    for (int n = 0; n < 254; n++) {
      sembrar(tipo, 10, n);
      Banco b;
      b.iniciar(1);
      b.disco.desparejo(tipo, 60);
      b.girar(60 + 4076 + (long)((n + 0.5) * LUGAR));
      b.msPorPaso = 73;                                 // cámara lenta
      b.girar(b.lector.hastaElCentro(b.mp, 1) - 4);
      const long antes = b.lector.saltos;
      for (int i = 0; i < 4; i++) { b.mascara &= ~(0x81 << i); b.mascara &= ~(0x10 << i); b.paso(); }
      b.mascara = 0;
      b.esperar(1500);
      controlar(b.lector.brazoLevantado, "no se dio cuenta al detenerse", n, tipo);
      controlar((long)b.lector.saltos - antes <= (tipo == 2 ? 0 : 3), "saltos al levantar deteniéndose", n, b.lector.saltos - antes);
      avisos++;
    }
  }
  resultado("%ld de 508 levantándolo justo mientras el disco se detiene.", avisos);
}

// En el natural, de 127 a 128 se pueden tapar siete pistas antes de que se
// destape la otra. Si el disco para justo ahí se ve todo oscuro, con el brazo puesto.
void probarOscuroEnElBorde() {
  titulo("Parar en un borde oscuro del disco natural");
  int oscuros = 0;
  for (int bit = 1; bit < 8; bit++) {
    Banco b;
    b.iniciar(1);
    b.disco.perfecto(1, 60);
    for (int k = 0; k < bit; k++) b.disco.corrido[k] = -4;
    b.disco.corrido[bit] = 4;
    b.girar(60 + 4076 + (long)((1 << bit) * LUGAR + 0.5));
    b.esperar(4000);
    controlar(b.lector.ceroConocido, "el cero tendría que saberse", bit);
    controlar(b.lector.lectura == 0, "tendría que estar oscuro", bit, b.lector.lectura);
    controlar(!b.lector.brazoLevantado, "creyó que levantaron el brazo", bit);
    if (b.lector.lectura == 0) oscuros++;
  }
  resultado("%ld bordes a oscuras y en ninguno creyó que levantaron el brazo.", oscuros);
}

void probarQueNoSeConfunda() {
  titulo("La posición 0 no se confunde con el brazo levantado");
  const double velocidades[6] = {0.1, 0.2, 0.5, 1, 3, 8};
  for (int tipo = 1; tipo <= 2; tipo++) {
    for (int v = 0; v < 6; v++) {
      for (int vez = 0; vez < 40; vez++) {
        Banco b;
        b.iniciar(velocidades[v]);
        b.disco.desparejo(tipo, 300);
        // El juego de los engranajes: el disco se frena 30 medios pasos justo
        // en la posición 0, que es el peor lugar.
        bool algunaVez = false;
        for (int i = 0; i < 330; i++) { b.paso(); algunaVez |= b.lector.brazoLevantado; }
        b.disco.cero += 30;
        for (int i = 0; i < 5000; i++) { b.paso(); algunaVez |= b.lector.brazoLevantado; }
        controlar(!algunaVez, "falso brazo levantado", v, vez);
      }
    }
  }
  resultado("Ni a 0,1 rpm ni con el disco trabado 30 medios pasos justo ahí.");
}

void probarBrazoDeEntrada() {
  titulo("Encender con el brazo levantado");
  for (int tipo = 1; tipo <= 2; tipo++) {
    Banco b;
    b.iniciar(1);
    b.disco.desparejo(tipo, 700);
    b.mascara = 0;
    b.girar(100);
    controlar(b.lector.brazoLevantado, "se da cuenta", tipo);
    b.mascara = 255;
    b.esperar(1500);
    controlar(!b.lector.brazoLevantado, "lo ve bajar", tipo);
    b.girar(2 * 4076);
    controlar(b.lector.disco == tipo && b.lector.ceroConocido, "sigue normal", tipo);
  }
  resultado("Frena, espera y arranca cuando lo bajan.");
}

void probarHueco() {
  titulo("Si se pierden cambios, no inventa saltos");
  for (int n = 0; n < 256; n++) {
    Banco b;
    b.iniciar(8);
    b.disco.perfecto(DISCO_GRAY, 60.3);
    b.girar(60 + 4076 + (long)((n + 0.5) * LUGAR));
    controlar(b.lector.saltos == 0, "antes", n);
    // El disco avanza 20 posiciones sin que la lógica se entere.
    b.mp += (long)(20 * LUGAR);
    b.avisar(b.disco.leer(b.mp), true);
    b.girar(500);
    controlar(b.lector.saltos == 0, "saltos después del hueco", n, b.lector.saltos);
    controlar(b.lector.disco == DISCO_GRAY && b.lector.ceroConocido, "sigue ubicado", n);
  }
  resultado("256 huecos de 20 posiciones con Gray: 0 saltos.");
}

// Da una vuelta parando en cada posición, como en cámara lenta, y cuenta en cuántas
// la leída no coincide con la real.
long paradasMalas(Banco &b) {
  long malas = 0;
  b.girar(b.lector.hastaElCentro(b.mp, 10));
  int esperada = b.lector.real(b.mp);
  for (int n = 0; n < 256; n++) {
    if (b.lector.posicion() != esperada) malas++;
    controlar(b.lector.real(b.mp) == esperada, "posición real", esperada, b.lector.real(b.mp));
    const int pasos = b.lector.hastaElCentro(b.mp, 1);
    controlar(pasos >= 8 && pasos <= 24, "medios pasos por posición", pasos);
    b.girar(pasos);
    esperada = (esperada + 1) & 255;
  }
  return malas;
}

// Parado, el disco tiene que leer bien aunque los sensores estén corridos.
void probarCentros() {
  titulo("Parar siempre en el centro de una posición");
  const char *CASOS[] = {
    "recién encendido, con hasta 0,2 mm: %ld paradas mal leídas de %ld.",
    "después de una vuelta, con hasta 0,2 mm: %ld de %ld.",
    "después de una vuelta, con hasta 0,3 mm: %ld de %ld.",
    "con 0,3 mm, yendo y viniendo a mano: %ld de %ld.",
    "con 0,3 mm, recién cambiado el disco: %ld de %ld.",
  };
  const long PERMITIDAS[] = {50, 0, 0, 0, 50};
  for (int caso = 0; caso < 5; caso++) {
    fallasDeEsta = 0;
    long malas = 0, paradas = 0;
    for (int tipo = 1; tipo <= 2; tipo++) {
      for (int i = 0; i < 100; i++) {
        sembrar(tipo, 20 + caso, i);
        Banco b;
        b.iniciar(1);
        b.disco.desparejo(tipo, azar(0, VUELTA), caso < 2 ? 0.2 : 0.3);
        while (!b.lector.ceroConocido) b.paso();
        if (caso > 0) b.girar((long)VUELTA);
        if (caso == 3) {
          for (int k = 0; k < 60; k++) {
            b.girar((long)azar(1, 60));
            b.girar((long)azar(1, 60), -1);
          }
          b.girar((long)(VUELTA * 1.1));
        }
        if (caso == 4) {
          // El otro disco: los mismos sensores, otras ranuras y girado media vuelta.
          b.mascara = 0;
          b.girar(100);
          b.disco.tipo = 3 - tipo;
          b.disco.cero += VUELTA / 2;
          for (int bit = 0; bit < 8; bit++) b.disco.ancho[bit] = -b.disco.ancho[bit];
          b.mascara = 255;
          b.esperar(1000);
          while (!b.lector.ceroConocido) b.paso();
        }
        malas += paradasMalas(b);
        paradas += 256;
      }
    }
    controlar(malas <= PERMITIDAS[caso], "demasiadas paradas mal leídas", malas, PERMITIDAS[caso]);
    resultado(CASOS[caso], malas, paradas);
  }
}

// Lo que dice la pantalla: "Gray: 1 a la vez", "Natural: 8 a la vez". Tiene que
// salir bien con cualquiera de los dos discos, y también retrocediendo.
void probarCuantosCambian() {
  titulo("Cuántas luces cambian a la vez en cada paso");
  long veces[9] = {0};
  for (int tipo = 1; tipo <= 2; tipo++) {
    for (int vez = 0; vez < 20; vez++) {
      sembrar(tipo, 15, vez);
      Banco b;
      b.iniciar(1);
      b.disco.desparejo(tipo, 60);
      while (b.lector.disco == 0) b.paso();
      controlar(b.lector.cambiaron(DISCO_NATURAL) == 0, "todavía no completó ningún paso", tipo, vez);
      long lugar = (long)((b.mp - b.disco.cero) / LUGAR) + 2;
      b.girar((long)(b.disco.cero + (lugar + 0.5) * LUGAR) - b.mp);
      for (int i = 0; i < 540; i++) {
        const int hacia = i < 270 ? 1 : -1;
        lugar += hacia;
        const long destino = (long)(b.disco.cero + (lugar + 0.5) * LUGAR);
        b.girar((destino - b.mp) * hacia, hacia);
        const int ahora = b.disco.posicion(b.mp), antes = (ahora - hacia) & 255;
        int cambian = 0;
        for (int n = ahora ^ antes; n; n &= n - 1) cambian++;
        controlar(b.lector.cambiaron(DISCO_NATURAL) == cambian, "en natural", ahora, b.lector.cambiaron(DISCO_NATURAL));
        controlar(b.lector.cambiaron(DISCO_GRAY) == 1, "en Gray", ahora, b.lector.cambiaron(DISCO_GRAY));
        veces[cambian]++;
      }
    }
  }
  controlar(veces[8] > 0, "nunca cambiaron las ocho");
  resultado("21600 pasos para los dos lados: en Gray siempre 1; en natural de 1 a 8 (las ocho, %ld veces).", veces[8]);
}

// El sensor de adentro es el que marca el cero. Si está corrido hasta tres cuartos
// de posición, el programa encuentra solo dónde parar. Si está más corrido, el disco
// lee siempre un número de más o de menos: se corrige con DESFASE_DEL_CERO.
void probarDesfase() {
  titulo("El sensor del cero fuera de lugar");
  for (int tipo = 1; tipo <= 2; tipo++) {
    for (int corrido = -20; corrido <= 20; corrido += 4) {
      const bool seArreglaSolo = corrido >= -12 && corrido <= 12;
      for (int desfase = 0; desfase <= (seArreglaSolo ? 0 : 16); desfase += 16) {
        Banco b;
        b.iniciar(1);
        b.lector.iniciar(40760, corrido > 0 ? -desfase : desfase);
        b.disco.perfecto(tipo, 60);
        b.disco.corrido[7] = corrido;
        b.girar(60 + 2 * 4076 + 500);
        int cuantas[3] = {0, 0, 0};                  // uno menos, igual, uno más
        for (int n = 0; n < 256; n++) {
          b.girar(b.lector.hastaElCentro(b.mp, 1));
          const int error = b.lector.error(b.mp);
          if (error >= -1 && error <= 1) cuantas[error + 1]++;
        }
        const int espero = seArreglaSolo || desfase ? 0 : corrido > 0 ? 1 : -1;
        // Muy corrido, además lee mal las dos posiciones donde cambia ese sensor.
        controlar(cuantas[espero + 1] >= (seArreglaSolo ? 256 : 254), "leída menos real", corrido, cuantas[espero + 1]);
      }
    }
  }
  resultado("Hasta 12 medios pasos se arregla solo. Con más, si lee uno de más, lo arregla -16; si lee uno de menos, 16.");
}

// Algunos 28BYJ-48 traen otra reducción: 4096 medios pasos justos.
void probarOtraReduccion() {
  titulo("Un motor de 4096 medios pasos por vuelta");
  const double comun = VUELTA;
  VUELTA = 4096;
  LUGAR = 16;
  for (int tipo = 1; tipo <= 2; tipo++) {
    for (int vez = 0; vez < 20; vez++) {
      sembrar(tipo, 12, vez);
      Banco b;
      b.iniciar(3);
      b.disco.desparejo(tipo, 500);
      b.girar(500 + 4 * 4096 + 900);
      controlar(b.lector.vueltas == 5, "pasadas por el cero", b.lector.vueltas);
      controlar(b.lector.mpv > 40930 && b.lector.mpv < 40990, "medida de la vuelta", b.lector.mpv);
      controlar(b.lector.disco == tipo, "disco", b.lector.disco);
      if (tipo == DISCO_GRAY) controlar(b.lector.saltos == 0, "saltos con Gray", b.lector.saltos);
    }
  }
  VUELTA = comun;
  LUGAR = VUELTA / 256;
  resultado("Mide la vuelta solo y sigue bien.");
}

void probarMarchaAtras() {
  titulo("Marcha atrás a propósito");
  for (int vez = 0; vez < 100; vez++) {
    sembrar(2, 13, vez);
    Banco b;
    b.iniciar(1);
    b.disco.desparejo(DISCO_GRAY, 60);
    b.girar(60 + 4076 + 100);
    const long vueltas = b.lector.vueltas;
    b.girar(400, -1);                                    // vuelve a pasar por el cero
    controlar(b.lector.saltos == 0, "saltos hacia atrás", b.lector.saltos);
    controlar((long)b.lector.vueltas == vueltas, "vueltas hacia atrás", b.lector.vueltas, vueltas);
    controlar(!b.lector.vaAlReves(), "no gira al revés: es a propósito", vez);
    b.girar(600);
    controlar((long)b.lector.vueltas == vueltas, "no cuenta dos veces el mismo cero", b.lector.vueltas, vueltas);
    controlar(b.lector.error(b.mp) >= -1 && b.lector.error(b.mp) <= 1, "error", b.lector.error(b.mp));
  }
  resultado("100 discos: hacia atrás no hay saltos ni vueltas de más.");
}

// Con SENTIDO_DE_GIRO mal puesto el contador sube y la lectura baja.
void probarAlReves() {
  titulo("Avisar que SENTIDO_DE_GIRO está mal");
  long peor = 0;
  for (int tipo = 1; tipo <= 2; tipo++) {
    for (int vez = 0; vez < 150; vez++) {
      sembrar(tipo, 14, vez);
      Banco c;
      c.iniciar(1);
      c.disco.desparejo(tipo, 0);
      double lugar = azar(0, VUELTA);
      long aviso = -1;
      for (int i = 0; i < 4200; i++) {
        c.mp++;
        lugar--;
        c.mirar(lugar);
        c.ms += c.msPorPaso;
        c.lector.revisar(c.mp, (uint32_t)c.ms);
        if (aviso < 0 && c.lector.vaAlReves()) aviso = c.mp;
      }
      controlar(aviso >= 0, "no se dio cuenta de que gira al revés", tipo, vez);
      controlar(c.lector.vaAlReves(), "se arrepintió", tipo, vez);
      controlar(!c.lector.ceroConocido, "inventó un cero", tipo, vez);
      if (aviso > peor) peor = aviso;

      // Y girando bien, que no avise nunca.
      Banco d;
      d.iniciar(3);
      d.disco = c.disco;
      for (int i = 0; i < 4200; i++) {
        d.paso();
        controlar(!d.lector.vaAlReves(), "avisó girando bien", tipo, vez);
      }
    }
  }
  resultado("300 discos: avisa en %ld posiciones como mucho, y nunca si gira bien.", (long)(peor / LUGAR));
}

void probarDiscoFijo() {
  titulo("Elegir el disco a mano");
  Banco b;
  b.iniciar(1);
  b.disco.desparejo(DISCO_GRAY, 60);
  b.lector.elegirDisco(DISCO_NATURAL);                   // a propósito, el equivocado
  controlar(b.lector.disco == DISCO_NATURAL, "queda fijo", b.lector.disco);
  b.girar(5000);
  controlar(b.lector.disco == DISCO_NATURAL, "sigue fijo", b.lector.disco);
  controlar(b.lector.saltos > 0, "leer Gray como natural da saltos", b.lector.saltos);
  b.lector.elegirDisco(DISCO_SIN_IDENTIFICAR);
  controlar(b.lector.disco == 0, "vuelve a buscar", b.lector.disco);
  b.girar(500);
  controlar(b.lector.disco == DISCO_GRAY, "lo reconoce", b.lector.disco);
  controlar(b.lector.saltos == 0, "contadores en cero al cambiar", b.lector.saltos);
  resultado("Queda fijo hasta que se vuelve al automático.");
}

void probarMinutos() {
  titulo("A los cuántos minutos se apaga la pantalla");
  long casos = 0;
  for (int minutos = 0; minutos < 256; minutos++) {
    const uint32_t justo = minutos * 60000u;
    for (uint32_t ms = 0; ms < 4294000000u; ms += 997001u) {
      controlar(pasaronLosMinutos(minutos, ms) == (minutos > 0 && ms >= justo), "minutos", minutos, ms);
      casos++;
    }
    if (minutos == 0) continue;
    controlar(!pasaronLosMinutos(minutos, justo - 1), "se apagó antes", minutos);
    controlar(pasaronLosMinutos(minutos, justo), "no se apagó", minutos);
  }
  controlar(!pasaronLosMinutos(0, 0) && !pasaronLosMinutos(0, 4294967295u), "con 0 no se apaga nunca");
  resultado("%ld casos: justo cuando se cumplen, y con 0 no se apaga nunca, ni a los 49 días.", casos);
}

int main() {
  printf("PRUEBAS DE LA LÓGICA (cuadro_gray/logica.cpp)\n\n");
  probarCodigos();
  probarSaltos();
  probarPosicionReal();
  probarNaturalPerfecto();
  probarVueltas(DISCO_NATURAL);
  probarVueltas(DISCO_GRAY);
  probarCadaPaso();
  probarReconocimiento();
  probarBrazo();
  probarBrazoRapido();
  probarSensorMuerto();
  probarBrazoQuieto();
  probarOscuroEnElBorde();
  probarQueNoSeConfunda();
  probarBrazoDeEntrada();
  probarHueco();
  probarCentros();
  probarCuantosCambian();
  probarDesfase();
  probarOtraReduccion();
  probarMarchaAtras();
  probarAlReves();
  probarDiscoFijo();
  probarMinutos();
  printf("\n%s\n", fallas ? "HAY FALLAS" : "TODO BIEN");
  if (fallas) printf("%d fallas\n", fallas);
  return fallas ? 1 : 0;
}
