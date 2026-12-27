// LAS PRUEBAS DEL PROGRAMA ENTERO
//
// Cada escenario enciende un cuadro simulado, hace algo con él y mira si se
// portó como dice el acuerdo técnico. Corren varios a la vez.
//
//   simulador.exe programa.hex simbolos.txt [opciones]
//     ver=carpeta        guarda fotos de la pantalla y el registro de lo que falle
//     solo=nombre        corre solo los escenarios que digan eso; varios: solo=uno+otro
//     sensor=archivo     prueba también el programa prueba_sensor
//     giro=archivo       prueba también el programa prueba_motor
//     luces=archivo      prueba también el programa prueba_luces
//     motor=-1           un motor que gira para el otro lado, con SENTIDO_DE_GIRO en -1
//     resistencias=no    sin las de los sensores, con RESISTENCIAS_DEL_NANO en true
//     azar=número        otros cuadros mal armados y otras acciones al azar
//     largo=minutos      en lugar de los escenarios, corridas largas al azar
//     ejemplos=carpeta   en lugar de los escenarios, graba lo que recibe la compu

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using System.Threading;

public static partial class Pruebas
{
    static string hex, carpetaVer, carpetaEjemplos;
    static int motor = 1, azar = 0;
    static bool resistencias = true;
    static readonly Dictionary<string, int> simbolos = new Dictionary<string, int>();

    delegate string Escenario(Cuadro c);
    sealed class Prueba { public string nombre; public Escenario hacer; public string detalle = ""; public Cuadro cuadro; public double segundos; public int semilla; }

    const int A = 0, B = 1;
    const bool NATURAL = false, GRAY = true;

    // ---------------------------------------------------------------- ayudas

    static int Variable(string nombre)
    {
        int dir;
        if (!simbolos.TryGetValue(nombre, out dir)) throw new Exception("no encuentro la variable " + nombre);
        return dir;
    }

    static void Foto(Cuadro c, string nombre) { if (carpetaVer != null) c.oled.Guardar(Path.Combine(carpetaVer, nombre + ".png")); }

    static Estado Ultimo(Cuadro c)
    {
        for (int i = c.lineas.Count - 1; i >= 0; i--) if (c.lineas[i].texto.StartsWith("S,")) return Revision.LeerEstado(c.lineas[i]);
        return new Estado();
    }

    // El primer S que salga desde ahora.
    static Estado Fresco(Cuadro c) { int n = c.lineas.Count; c.Correr(20); n = c.lineas.Count; c.Esperar("un S", 400, delegate { for (int i = n; i < c.lineas.Count; i++) if (c.lineas[i].texto.StartsWith("S,")) return true; return false; }); return Ultimo(c); }

    static bool EsperarEstado(Cuadro c, string que, double ms, Predicate<Estado> listo)
    {
        return c.Esperar(que, ms, delegate { return listo(Ultimo(c)); });
    }

    static void Exigir(Cuadro c, bool bien, string que) { if (!bien) c.Falla(que); }

    static int Contar(Cuadro c, string empieza)
    {
        int n = 0;
        foreach (Linea l in c.lineas) if (l.texto.StartsWith(empieza, StringComparison.Ordinal)) n++;
        return n;
    }

    // Manda una orden y mira que la respuesta sea exactamente esa.
    static void Orden(Cuadro c, string orden, string respuesta)
    {
        int n = c.lineas.Count;
        c.Mandar(orden);
        string llego = null;
        c.Esperar("la respuesta a " + orden.Trim(), 400, delegate
        {
            for (int i = n; i < c.lineas.Count; i++)
            {
                char x = c.lineas[i].texto[0];
                if (x == 'K' || x == 'X') { llego = c.lineas[i].texto; return true; }
            }
            return false;
        });
        Exigir(c, llego == respuesta, "a \"" + orden.Trim() + "\" contestó " + llego + " y tenía que ser " + respuesta);
    }
    static void Orden(Cuadro c, string orden) { Orden(c, orden + "\n", "K," + orden); }

    // Hace de cuenta que pasó el tiempo, sin simularlo.
    static void Adelantar(Cuadro c, double ms)
    {
        int dir = Variable("timer0_millis");
        c.nano.Escribir32(dir, c.nano.Leer32(dir) + (long)ms);
    }

    // Lo que está mostrando la pantalla: los primeros campos de "Dibujo", en pantalla.ino.
    const int CARTEL = 0, CODIGO = 3, CAMBIARON = 4, LUCES = 5;
    const int PORTADA = 1, LUZ_APAGADA = 5, BRAZO_LEVANTADO = 6, GIRA_AL_REVES = 8, PILAS_BAJAS = 10;     // de la lista de carteles
    static int EnPantalla(Cuadro c, int campo) { return c.nano.mem[Variable("dibujo") + campo]; }

    // A cuánto quedó del mejor lugar para parar, en posiciones.
    static double FueraDeCentro(Cuadro c)
    {
        double lejos = c.Posicion - c.DondeConvieneParar;
        return Math.Abs(lejos - Math.Round(lejos));
    }

    // Compara las luces con los sensores cuando la lectura ya lleva un ratito quieta.
    static bool LucesComoLosSensores(Cuadro c)
    {
        c.Esperar("una lectura que dure", 900, delegate { return c.nano.ciclo - c.verdad[c.verdad.Count - 1].ciclo > 30 * Cuadro.MS; });
        return c.LecturaEnLuces() == c.verdad[c.verdad.Count - 1].lectura;
    }

    static double Parado(Cuadro c)
    {
        long antes = c.pasos;
        c.Correr(150);
        return c.pasos - antes;
    }

    // ---------------------------------------------------------------- escenarios

    static string EnCasa(Cuadro c, bool gray)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(gray, 228.3);
        c.Correr(1500); if (!gray) Foto(c, "portada");
        Exigir(c, c.oled.prendida, "la pantalla tendría que estar prendida");
        Exigir(c, c.oled.contraste == 30, "el brillo de la pantalla en casa es " + c.oled.contraste);
        EsperarEstado(c, "reconocer el disco", 6000, delegate(Estado e) { return e.disco != 0; });
        double reconocido = c.nano.ciclo / 16e6;
        EsperarEstado(c, "el primer cero", 12000, delegate(Estado e) { return e.real >= 0; });
        long desde = c.nano.ciclo, corriente = c.ciclosConCorriente, pasos = c.pasos;
        c.corrienteMaxima = 0; c.bobinasALaVez = 0;
        c.Correr(8000);
        double prendidas = (c.ciclosConCorriente - corriente) * 100.0 / (c.nano.ciclo - desde);
        double rpm = (c.pasos - pasos) / Cuadro.MPV / ((c.nano.ciclo - desde) / 16e6) * 60;
        Foto(c, gray ? "cuadro_gray" : "cuadro_natural");
        Estado u = Ultimo(c);
        Exigir(c, u.modo == 1 && u.rpm == 10, "tenía que arrancar en modo cuadro a 1 rpm");
        Exigir(c, u.disco == (gray ? 2 : 1), "reconoció mal el disco");
        Exigir(c, Math.Abs(rpm - 1) < 0.01, "la velocidad real es " + rpm);
        Exigir(c, c.corrienteMaxima < 4.4, "las bobinas quedaron prendidas " + c.corrienteMaxima + " ms");
        Exigir(c, c.bobinasALaVez == 2, "en casa el motor tiene que ir de a medios pasos");
        if (gray) Exigir(c, u.saltos == 0, "con Gray contó " + u.saltos + " saltos"); else Exigir(c, u.saltos > 10, "con natural casi no contó saltos");
        return string.Format(CultureInfo.InvariantCulture, "disco reconocido a los {0:0.0} s; bobinas prendidas el {1:0} % del tiempo", reconocido, prendidas);
    }

    static string EnClase(Cuadro c, bool gray, int rpm10, double segundos)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(gray, 245.0);
        c.Correr(2700);
        Orden(c, "M2"); c.bobinasALaVez = 0;
        c.Correr(500); if (rpm10 == 30 && !gray) Foto(c, "cartel_clase");
        if (rpm10 != 30) Orden(c, "R" + rpm10);
        c.anotarPasos = true;
        c.Correr(segundos * 1000);
        Foto(c, "clase_" + (gray ? "gray" : "natural") + "_" + rpm10);
        Estado u = Ultimo(c);
        Exigir(c, u.modo == 2 && u.rpm == rpm10, "modo o velocidad equivocados");
        Exigir(c, c.oled.contraste == 255, "en clase la pantalla va con todo el brillo");
        Exigir(c, Contar(c, "P,") == 0, "se perdieron cambios");
        Exigir(c, c.bobinasALaVez == 1, "en clase prendió " + c.bobinasALaVez + " bobinas a la vez: gasta el doble");
        if (gray) Exigir(c, u.saltos == 0, "con Gray contó " + u.saltos + " saltos"); else Exigir(c, u.saltos > 100, "con natural contó solo " + u.saltos);
        double cadaPaso = 600000.0 / rpm10 / Cuadro.MPV;
        Exigir(c, Math.Abs(c.entrePasosMinimo - cadaPaso) < 0.3, "el paso más corto dura " + c.entrePasosMinimo + " ms y tenía que ser " + cadaPaso);
        // Arranque suave: ningún paso mucho más corto que el anterior.
        for (int i = 3; i < c.entrePasos.Count; i++)
            if (c.entrePasos[i - 1] < 40 && c.entrePasos[i] < c.entrePasos[i - 1] * 0.55) { c.Falla("aceleró de golpe: de " + c.entrePasos[i - 1] + " a " + c.entrePasos[i] + " ms"); break; }
        return u.saltos + " saltos en " + u.vueltas + " vueltas; " + Revision.ContraLaVerdad(c, 0);
    }

    static string Brazo(Cuadro c)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(NATURAL, 240);
        Orden(c, "M2");
        EsperarEstado(c, "el primer cero", 9000, delegate(Estado e) { return e.real >= 0; });
        c.Correr(4000);
        long saltos = Fresco(c).saltos;
        double t0 = c.nano.ciclo;
        c.LevantarBrazo();
        EsperarEstado(c, "notar el brazo", 3000, delegate(Estado e) { return e.brazo == 1; });
        double demora = (c.nano.ciclo - t0) / 16e6;
        Estado u = Ultimo(c);
        Exigir(c, u.disco == 0 && u.pos == -1 && u.real == -1 && u.err == 0, "con el brazo levantado sigue diciendo posición");
        // Con los del brazo descuenta también los de la última pasada, que son ocho como mucho.
        Exigir(c, u.saltos >= saltos - 8 && u.saltos - saltos < 12, "al levantar el brazo los saltos pasaron de " + saltos + " a " + u.saltos);
        c.Correr(1500); Foto(c, "brazo_levantado");
        Exigir(c, Parado(c) == 0, "con el brazo levantado el disco sigue girando");
        c.Correr(300); Exigir(c, !c.ConCorriente, "el motor quedó con corriente estando quieto");

        // Otro disco, puesto en cualquier posición.
        c.PonerDisco(GRAY, 77);
        c.Correr(500);
        c.BajarBrazo();
        EsperarEstado(c, "notar que volvió", 2500, delegate(Estado e) { return e.brazo == 0; });
        c.Correr(700); Foto(c, "que_disco_es");
        EsperarEstado(c, "reconocer el Gray", 5000, delegate(Estado e) { return e.disco == 2; });
        Estado g = Ultimo(c);
        Exigir(c, g.saltos == 0 && g.vueltas == 0, "al cambiar de disco los contadores no volvieron a cero");
        EsperarEstado(c, "el cero del Gray", 16000, delegate(Estado e) { return e.real >= 0; });
        c.Correr(3000);
        Exigir(c, Ultimo(c).saltos == 0, "el Gray contó saltos después del cambio");
        return string.Format(CultureInfo.InvariantCulture, "se dio cuenta en {0:0.0} s", demora);
    }

    static string EncenderSinBrazo(Cuadro c)
    {
        c.PonerDisco(GRAY, 30);
        c.LevantarBrazo(); c.Correr(1);
        EsperarEstado(c, "notar el brazo", 6000, delegate(Estado e) { return e.brazo == 1; });
        c.Correr(1000);
        Exigir(c, Parado(c) == 0, "sigue girando con el brazo levantado");
        c.BajarBrazo();
        EsperarEstado(c, "arrancar al bajarlo", 9000, delegate(Estado e) { return e.brazo == 0 && e.disco == 2; });
        return "";
    }

    // Corren el brazo y lo vuelven a poner enseguida. El Gray sigue en cero saltos.
    static string BrazoRapido(Cuadro c)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(GRAY, 60);
        c.Correr(9000);                                       // a 1 rpm, antes del primer cero
        for (int i = 0; i < 6; i++)
        {
            if (i == 3) { Orden(c, "M2"); c.Correr(23000); }  // y en clase, después
            c.LevantarBrazo(); c.Correr((i < 3 ? 900 : 350) + c.azar.Next(200)); c.BajarBrazo();
            c.Correr(7000); Estado u = Fresco(c);
            Exigir(c, u.saltos == 0, "quedaron " + u.saltos + " saltos la vez " + i);
            Exigir(c, u.brazo == 0 && u.disco == 2, "no siguió andando la vez " + i);
        }
        return "seis veces, 0 saltos";
    }

    // Levantan el brazo antes de que el disco pase por el cero y lo bajan justo
    // cuando quedó en la posición 0: también es oscuro. No se tiene que trabar.
    static string OscuroSinCero(Cuadro c, bool gray)
    {
        c.PonerDisco(gray, 100);
        c.Correr(4000);
        c.LevantarBrazo();
        EsperarEstado(c, "notar el brazo", 6000, delegate(Estado e) { return e.brazo == 1; });
        c.Correr(1500);
        c.PonerDisco(gray, 0.5);
        c.BajarBrazo(); c.Correr(1500);
        Exigir(c, Ultimo(c).brazo == 1 && Ultimo(c).raw == 0, "el caso no quedó como tenía que quedar");
        double t0 = c.nano.ciclo;
        EsperarEstado(c, "darse cuenta de que volvió", 14000, delegate(Estado e) { return e.brazo == 0; });
        return string.Format(CultureInfo.InvariantCulture, "se da cuenta en {0:0} s", (c.nano.ciclo - t0) / 16e6);
    }

    static string Ordenes(Cuadro c)
    {
        c.Desalinear(0.1, 0.1);
        c.PonerDisco(NATURAL, 200);
        c.Correr(3500);
        int n = c.lineas.Count;
        Orden(c, "?"); c.Correr(15);
        int k = n; while (!c.lineas[k].texto.StartsWith("K,")) k++;
        Exigir(c, c.lineas.Count > k + 3 && c.lineas[k + 1].texto.StartsWith("H,1,1,") && c.lineas[k + 2].texto == "V,0" && c.lineas[k + 3].texto.StartsWith("S,"), "a ? no le siguieron H, V y S");

        // Las que no se entienden.
        foreach (string mala in new string[] { "M4", "M", "M-1", "M1x", "m1", "R81", "R-1", "R", "N", "N5", "N99999", "D3", "B256", "L2", "V2", "V", "V-1", "C1", "??", "Q", "hola", "R1,2", " M1", "-", "R 5" })
            Orden(c, mala + "\n", "X," + mala);
        Orden(c, "ESTAORDENESMUYLARGAYNOENTRAENTERA\n", "X,ESTAORDENES");
        Exigir(c, Fresco(c).modo == 1, "una orden mala cambió el modo");

        // Fin de línea de Windows, líneas vacías y letras raras.
        Orden(c, "\r\n\nR20\r\n", "K,R20");
        Orden(c, "\u00ff\u0001R10\n", "K,R10");
        Exigir(c, Fresco(c).rpm == 10, "no tomó R10");

        // Varias pegadas, sin esperar respuesta.
        n = c.lineas.Count;
        c.Mandar("M2\nR50\nB100\nD1\nC\nL1\n"); c.Correr(80);
        StringBuilder r = new StringBuilder();
        for (int i = n; i < c.lineas.Count; i++) if (c.lineas[i].texto[0] == 'K' || c.lineas[i].texto[0] == 'X') r.Append(c.lineas[i].texto + " ");
        Exigir(c, r.ToString() == "K,M2 K,R50 K,B100 K,D1 K,C K,L1 ", "órdenes pegadas: " + r);
        Estado e = Fresco(c);
        Exigir(c, e.modo == 2 && e.rpm == 50 && e.disco == 1 && e.saltos < 8, "no quedó como pedían las órdenes pegadas");

        // Cada modo recuerda su velocidad. En pausa es 0 y R cambia la del modo de antes.
        Orden(c, "M1"); Exigir(c, Fresco(c).rpm == 10, "el modo cuadro no recordó su velocidad");
        Orden(c, "M0"); Exigir(c, Fresco(c).rpm == 0, "en pausa la velocidad tiene que ser 0");
        Orden(c, "R25"); Exigir(c, Fresco(c).rpm == 0, "R en pausa no tiene que mover el disco");
        Orden(c, "M1"); Exigir(c, Fresco(c).rpm == 25, "R en pausa no cambió la del modo de antes");
        Orden(c, "M2"); Exigir(c, Fresco(c).rpm == 50, "el modo clase no recordó su velocidad");
        Orden(c, "R0"); c.Correr(1200); Exigir(c, Parado(c) == 0, "con R0 sigue girando");

        // N avanza la cantidad justa, para los dos lados. Salvo la primera después del modo clase: ahí
        // el motor va de a pasos enteros, y el disco puede haber quedado medio paso atrás de la cuenta.
        Orden(c, "M0"); c.Correr(1500);
        bool primera = true;
        foreach (int pasos in new int[] { 60, 100, -100, 1, -1, 333, -20 })
        {
            double antes = c.Giro;
            Orden(c, "N" + pasos); c.Correr(Math.Abs(pasos) * 80 + 300);
            double error = c.Giro - antes - pasos;
            Exigir(c, Math.Abs(error) < 0.2 || (primera && Math.Abs(error - 1) < 0.2), "N" + pasos + " movió " + (c.Giro - antes));
            primera = false;
        }
        double desde = c.Giro;
        c.Mandar("N40\nN40\nN-10\n"); c.Correr(6500);
        Exigir(c, Math.Abs(c.Giro - desde - 70) < 0.2, "tres N seguidas movieron " + (c.Giro - desde));
        desde = c.Giro;
        c.Mandar("N32767\nN32767\n"); c.Correr(200); c.Mandar("N32767\n"); c.Correr(1800);
        Exigir(c, c.Giro - desde > 10, "con muchos N enormes giró para atrás: " + (c.Giro - desde));
        Orden(c, "M2"); Orden(c, "M0"); c.Correr(1500);
        Exigir(c, Parado(c) == 0, "cambiar de modo no canceló los N");

        // Brillo.
        Orden(c, "M1"); Orden(c, "B0"); c.Correr(1500);
        Exigir(c, c.LucesApagadas, "con B0 quedan luces prendidas");
        Orden(c, "B255"); c.consumoMaximo = 0; c.Correr(6000);
        string consumo = string.Format(CultureInfo.InvariantCulture, "con B255 las luces llegan a {0:0} mA", c.consumoMaximo);
        double nivel = 0;
        foreach (int b in new int[] { 1, 16, 17, 120, 240, 241, 255 })
        {
            Orden(c, "M0"); Orden(c, "B" + b); c.Correr(700);
            Exigir(c, c.NivelDeLuces == (2 * ((b - 1) / 16) + 1) / 32.0 && c.NivelDeLuces >= nivel, "con B" + b + " el nivel es " + c.NivelDeLuces);
            nivel = c.NivelDeLuces;
        }
        Orden(c, "B120"); Orden(c, "M1");

        // Luz del brazo.
        Orden(c, "L0"); c.Correr(1500); Foto(c, "luz_apagada");
        Exigir(c, !c.infrarrojos, "L0 no apagó los LED infrarrojos");
        Orden(c, "L1"); EsperarEstado(c, "volver a leer con L1", 6000, delegate(Estado s) { return s.brazo == 0 && s.raw != 0; });

        // Disco fijo y automático.
        Orden(c, "D2"); Exigir(c, Fresco(c).disco == 2, "D2 no fijó el Gray");
        c.Correr(3000); Exigir(c, Ultimo(c).disco == 2, "lo elegido a mano no quedó fijo");
        Orden(c, "D0"); EsperarEstado(c, "reconocerlo solo otra vez", 9000, delegate(Estado s) { return s.disco == 1; });
        return consumo;
    }

    // Muchas órdenes en cualquier momento, con todo lo demás a máxima velocidad.
    static string OrdenesSinParar(Cuadro c)
    {
        c.Desalinear(0.25, 0.2);
        c.PonerDisco(NATURAL, 100);
        c.Correr(2700);
        Orden(c, "M2"); Orden(c, "R80");
        int mandadas = 0, antes = Contar(c, "K,");
        for (int i = 0; i < 260; i++)
        {
            string o = i % 7 == 0 ? "?" : i % 3 == 0 ? "B" + (50 + i % 20) : "R80";
            c.Mandar(o + "\n"); mandadas++;
            c.Correr(15 + c.azar.NextDouble() * 45);
        }
        c.Correr(300);
        Exigir(c, Contar(c, "X,") == 0, "alguna orden llegó mal");
        Exigir(c, Contar(c, "K,") - antes == mandadas, "contestó " + (Contar(c, "K,") - antes) + " de " + mandadas + " órdenes");
        Exigir(c, Contar(c, "P,") == 0, "se perdieron cambios");
        return mandadas + " órdenes; " + Revision.ContraLaVerdad(c, 0);
    }

    static string Pulsadores(Cuadro c)
    {
        c.Desalinear(0.1, 0.1);
        c.PonerDisco(NATURAL, 200);
        c.Correr(3500);
        foreach (int rpm in new int[] { 20, 30, 5, 10 }) { c.Apretar(B, 90); Exigir(c, Fresco(c).rpm == rpm, "B en modo cuadro: esperaba " + rpm + " y hay " + Ultimo(c).rpm); if (rpm == 5) Foto(c, "cartel_velocidad"); }
        c.Apretar(A, 120); Exigir(c, Fresco(c).modo == 1 && Contar(c, "V,1") == 1, "un toque de A no pasó al otro código");
        c.Apretar(A, 120); Exigir(c, Fresco(c).modo == 1 && Contar(c, "V,0") == 1, "otro toque de A no volvió a lo leído");
        c.Apretar(A, 900); Exigir(c, Fresco(c).modo == 1 && Contar(c, "V,") == 3, "menos de un segundo es un toque");
        c.Apretar(A, 1100); Exigir(c, Fresco(c).modo == 2 && Contar(c, "V,") == 3, "A apretado no pasó a clase");
        foreach (int rpm in new int[] { 50, 80, 10, 30 }) { c.Apretar(B, 90); Exigir(c, Fresco(c).rpm == rpm, "B en modo clase: esperaba " + rpm + " y hay " + Ultimo(c).rpm); }
        c.Correr(1500);
        Exigir(c, Ultimo(c).saltos > 5, "faltan saltos para probar la puesta a cero");
        c.Apretar(B, 1300); Foto(c, "cartel_en_cero");
        Estado e = Fresco(c);
        Exigir(c, e.saltos < 8 && e.vueltas == 0 && e.rpm == 30, "B largo no puso los contadores en cero, o cambió la velocidad");
        c.Apretar(A, 1300); Exigir(c, Fresco(c).modo == 3, "A no pasó a cámara lenta");
        c.Apretar(A, 1300); Exigir(c, Fresco(c).modo == 0, "A no pasó a pausa");
        c.Correr(3000); Foto(c, "pausa"); Exigir(c, Parado(c) == 0, "en pausa sigue girando");
        c.Apretar(A, 5); Exigir(c, Fresco(c).modo == 0 && Contar(c, "V,") == 3, "un toque de 5 ms tendría que ignorarse");
        c.Apretar(A, 4000); Exigir(c, Fresco(c).modo == 1, "A no volvió a cuadro, o cambió más de una vez");
        return "";
    }

    static string CamaraLenta(Cuadro c, bool gray)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(gray, 170);
        c.Correr(800);
        c.Mandar("M3\n");                                     // antes de saber nada del disco
        c.Correr(1700); if (gray) Foto(c, "buscando_el_cero");
        EsperarEstado(c, "encontrar el cero", 16000, delegate(Estado e) { return e.modo == 3 && e.real >= 0 && e.disco != 0; });
        EsperarEstado(c, "quedarse quieto", 2500, delegate(Estado e) { return Parado(c) == 0; });
        Estado antes = Fresco(c);
        Exigir(c, antes.err == 0, "quieto en cámara lenta lee " + antes.pos + " y la real es " + antes.real);
        int bien = 0;
        for (int i = 0; i < 14; i++)
        {
            c.Apretar(B, 80); c.Correr(1500);
            Estado e = Fresco(c);
            // Todavía no dio la vuelta entera: no conoce todos los bordes.
            if (Revision.Corta(e.pos - antes.pos) == 1 && e.err == 0 && FueraDeCentro(c) < 0.2) bien++;
            else c.Falla("B avanzó de " + antes.pos + " a " + e.pos + " (real " + e.real + ", disco en " + c.Posicion + ", conviene en " + c.DondeConvieneParar + ")");
            antes = e;
        }
        Foto(c, gray ? "lenta_gray" : "lenta_natural");
        // Tres toques seguidos son tres posiciones.
        c.Apretar(B, 60); c.Apretar(B, 60); c.Apretar(B, 60); c.Correr(4200);
        Exigir(c, Revision.Corta(Fresco(c).pos - antes.pos) == 3, "tres toques avanzaron " + (Ultimo(c).pos - antes.pos));

        // El paso de 127 a 128, para ver una lectura falsa en la pantalla.
        antes = Ultimo(c);
        int faltan = Revision.Corta(127 - antes.pos);
        Orden(c, "R80"); Orden(c, "N" + (int)Math.Round(faltan * Cuadro.POSICION)); c.Correr(Math.Abs(faltan) * 65 + 1500);
        Orden(c, "R2");
        Exigir(c, Fresco(c).pos == 127, "N lo tenía que dejar en 127 y quedó en " + Ultimo(c).pos);
        c.Apretar(B, 80);
        bool vista = false;
        for (int i = 0; i < 60; i++) { c.Correr(20); int leida = Revision.Decodificar(c.LecturaEnLuces(), gray ? 2 : 1); if (!vista && Math.Abs(Revision.Corta(leida - 127)) > 2) { vista = true; c.Correr(300); if (!gray) Foto(c, "lenta_falsa"); } }
        if (gray) Exigir(c, !vista && Ultimo(c).saltos == 0, "con Gray apareció una lectura falsa");
        Exigir(c, Ultimo(c).pos == 128, "de 127 no pasó a 128");

        // El peor lugar para cambiar el disco: está en la 128 y el otro entra
        // girado media vuelta, o sea en la 0. Ahí se ve todo oscuro, como con
        // el brazo levantado. Al bajarlo busca el cero otra vez.
        c.LevantarBrazo(); c.Correr(3500);
        Exigir(c, Ultimo(c).brazo == 1, "en cámara lenta no notó el brazo");
        c.PonerDisco(!gray, (c.Posicion + 128) % 256); c.BajarBrazo();
        EsperarEstado(c, "reconocer el otro disco y su cero", 17000, delegate(Estado e) { return e.brazo == 0 && e.real >= 0 && e.disco == (gray ? 1 : 2); });
        c.Correr(2000);
        Exigir(c, Fresco(c).err == 0 && Parado(c) == 0, "no quedó quieto y bien leído después de cambiar el disco");
        return bien + " avances de una posición";
    }

    // Con los sensores bastante corridos, igual tiene que parar bien lejos de los bordes.
    static string Centro(Cuadro c, bool gray)
    {
        c.Desalinear(0.3, 0.1);
        c.PonerDisco(gray, 230);
        c.Correr(3000); Orden(c, "M2"); Orden(c, "R80");
        c.Correr(15500);                                      // el cero y una vuelta entera
        double peor = 0, puede = c.LugarParaParar - 0.05;     // sin llegar a donde cambia algún sensor, y un poco más
        foreach (int pasos in new int[] { 0, 8, 0, -8, 5, 0 })
        {
            // Si N llega mientras frena, primero se centra y después avanza lo pedido.
            Orden(c, "M0"); if (pasos != 0) Orden(c, "N" + pasos);
            c.Correr(3500);
            double lejos = c.Posicion - pasos / Cuadro.POSICION - c.DondeConvieneParar;
            lejos = Math.Abs(lejos - Math.Round(lejos)); peor = Math.Max(peor, lejos);
            Exigir(c, lejos < puede && Parado(c) == 0, "con N" + pasos + " quedó a " + lejos + " de donde convenía");
            if (pasos == 0) Exigir(c, Fresco(c).err == 0 && Ultimo(c).pos == (int)Math.Floor(c.Posicion - c.DondeConvieneParar + 0.5), "parado lee " + Ultimo(c).pos + " y está en " + c.Posicion);
            Orden(c, "M2"); c.Correr(700 + c.azar.Next(600));
        }
        // De a una, por los dos lugares donde cambia el sensor de adentro.
        Orden(c, "M3"); c.Correr(1500);
        foreach (int desde in new int[] { 125, 253 })
        {
            int faltan = Revision.Corta(desde - Fresco(c).pos);
            Orden(c, "R80"); Orden(c, "N" + (int)Math.Round(faltan * Cuadro.POSICION)); c.Correr(Math.Abs(faltan) * 65 + 1500);
            Orden(c, "R10");
            for (int i = 0; i < 6; i++)
            {
                Estado e = Fresco(c);
                peor = Math.Max(peor, FueraDeCentro(c));
                Exigir(c, e.pos == (desde + i) % 256 && e.err == 0 && FueraDeCentro(c) < puede, "tenía que estar en " + (desde + i) % 256 + ", lee " + e.pos + " (real " + e.real + ") y está a " + FueraDeCentro(c) + " del centro");
                c.Apretar(B, 80); c.Correr(500);
            }
        }
        return string.Format(CultureInfo.InvariantCulture, "conviene parar en {0:0.00} de cada posición; lo más lejos que quedó, {1:0.00}, y el borde está a {2:0.00}", c.DondeConvieneParar, peor, c.LugarParaParar);
    }

    // El pulsador "código": la misma posición, escrita en el otro código.
    static string Codigo(Cuadro c, bool gray)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(gray, 120);
        c.Correr(600);
        c.Apretar(A, 80);                                     // antes de saber qué disco es
        Exigir(c, Contar(c, "V,1") == 1 && Fresco(c).disco == 0 && LucesComoLosSensores(c), "sin saber el disco tiene que mostrar lo leído");
        c.Apretar(A, 80);
        Orden(c, "M3");
        EsperarEstado(c, "encontrar el cero", 16000, delegate(Estado e) { return e.real >= 0 && e.disco != 0; });
        c.Correr(1500);
        Orden(c, "R80"); Orden(c, "N" + (int)Math.Round(Revision.Corta(124 - Fresco(c).pos) * Cuadro.POSICION));
        c.Correr(9500); Orden(c, "R4");

        int ocho = 0;
        for (int p = 124; p <= 130; p++)
        {
            c.Correr(1500);                                   // que se vaya la lectura falsa de la pantalla
            Estado e = Fresco(c);
            Exigir(c, e.pos == p, "tenía que estar en " + p + " y está en " + e.pos);
            for (int otro = 0; otro <= 1; otro++)
            {
                bool enGray = gray != (otro == 1);
                int luces = enGray ? p ^ p >> 1 : p, cambian = 0;
                for (int x = enGray ? 1 : p ^ p - 1; x > 0; x >>= 1) cambian += x & 1;
                Exigir(c, c.LecturaEnLuces() == luces, "en la " + p + " las luces muestran " + c.LecturaEnLuces() + " y tenían que mostrar " + luces);
                Exigir(c, EnPantalla(c, LUCES) == luces && EnPantalla(c, CODIGO) == (enGray ? 2 : 1), "la pantalla no dice lo mismo que las luces");
                if (p > 124) Exigir(c, EnPantalla(c, CAMBIARON) == cambian, "en la " + p + " dice " + EnPantalla(c, CAMBIARON) + " a la vez y son " + cambian);
                Exigir(c, !c.LucesRojas, "siguen rojas sin que haya un salto");
                if (p == 128) { ocho++; Foto(c, "codigo_" + (gray ? "gray" : "natural") + (otro == 1 ? "_al_otro" : "")); }
                int n = Contar(c, "V,");
                c.Apretar(A, 90); c.Correr(150);
                Exigir(c, Contar(c, "V,") == n + 1 && Fresco(c).modo == 3, "A tenía que mandar una V y nada más");
            }
            c.Apretar(B, 80);
        }

        // La orden de la compu hace lo mismo. Si ya estaba así, no manda V.
        int antes = Contar(c, "V,");
        Orden(c, "V1"); Exigir(c, Contar(c, "V,") == antes + 1, "V1 no avisó el cambio");
        Orden(c, "V1"); Exigir(c, Contar(c, "V,") == antes + 1, "avisó un cambio que no hubo");

        // En clase, los saltos y el rojo siguen según lo leído.
        Orden(c, "C"); Orden(c, "M2");
        int rojas = 0;
        for (int i = 0; i < 800; i++) { c.Correr(10); if (c.LucesRojas) rojas++; Exigir(c, c.Rojas == 0 || c.Blancas == 0, "blancas y rojas a la vez"); }
        Estado u = Ultimo(c);
        Exigir(c, gray ? u.saltos == 0 && rojas == 0 : u.saltos > 30 && rojas > 200, "saltos " + u.saltos + ", en rojo " + rojas);
        Foto(c, "clase_al_otro_" + (gray ? "gray" : "natural"));
        return ocho == 2 ? "la 128 con las luces en los dos códigos" : "";
    }

    // Las luces y los pulsadores comparten dos pines: que uno no le haga nada al otro.
    static string PinesCompartidos(Cuadro c)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(GRAY, 30);
        c.Correr(5000); Orden(c, "M2"); Orden(c, "R80"); c.Correr(6000);
        int miradas = 0, distintas = 0; bool alOtro = false;
        c.cadaTanto = delegate
        {
            // Cuando la lectura lleva 12 ms quieta, las luces ya la tienen que estar mostrando.
            Vista v = c.verdad[c.verdad.Count - 1];
            if (alOtro || c.nano.ciclo - v.ciclo < 12 * Cuadro.MS) return;
            miradas++;
            if (c.LecturaEnLuces() != v.lectura) distintas++;
        };
        for (int i = 0; i < 8; i++)
        {
            c.Apretar(B, 700);                                // aprieta todo lo que puede sin que sea largo: va a otra velocidad
            Orden(c, "R80"); c.Correr(300);
        }
        Exigir(c, Fresco(c).modo == 2 && Contar(c, "V,") == 0, "B cambió algo más que la velocidad");
        c.Apretar(B, 3000);                                   // largo: pone en cero los contadores
        Exigir(c, Fresco(c).vueltas <= 1 && Ultimo(c).modo == 2, "B largo no puso en cero los contadores");
        for (int i = 0; i < 6; i++) { alOtro = true; c.Apretar(A, 700); c.Correr(100); alOtro = i % 2 == 0; c.Correr(700); }
        Exigir(c, Contar(c, "V,") == 6 && Fresco(c).modo == 2 && Ultimo(c).rpm == 80, "A hizo algo más que cambiar de código");
        Exigir(c, miradas > 3000 && distintas < miradas / 100, "con un pulsador apretado las luces se atrasaron: " + distintas + " de " + miradas);
        c.cadaTanto = delegate { };

        // Un chispazo le desordena todo al chip. En un segundo tiene que estar bien otra vez.
        Orden(c, "M0"); c.Correr(1500);
        for (int i = 0; i < 20; i++)
        {
            c.DesordenarLuces(); c.Correr(1040);
            Exigir(c, LucesComoLosSensores(c) && !c.LucesRojas && c.NivelDeLuces == 15 / 32.0, "no se recuperó de un chispazo");
        }
        return string.Format(CultureInfo.InvariantCulture, "{0} miradas; mandarlas lleva {1:0} us", miradas, c.envioMaximoUs);
    }

    // El rojo de los saltos se tiene que notar al lado del blanco.
    // Y no puede dar más de tres destellos por segundo: a algunas personas les hace mal.
    static string Rojo(Cuadro c)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(NATURAL, 40);
        c.Correr(5000); Orden(c, "M2");
        string dice = "";
        foreach (int rpm in new int[] { 5, 10, 11, 12, 13, 14, 15, 16, 20, 30, 80 })
        {
            Orden(c, "R" + rpm); c.Correr(1500);
            int rojas = 0; double rojo = 0, blanco = 0; bool antes = c.LucesRojas;
            List<int> destellos = new List<int>();            // en qué momento empieza cada uno
            for (int i = 0; i < 1600; i++)
            {
                c.Correr(5);
                bool ahora = c.LucesApagadas ? antes : c.LucesRojas;      // en la posición 0 no hay ninguna prendida...
                double nivel = c.LucesApagadas ? 0 : c.NivelDeLuces;      // ...y el nivel que tenga el chip no se ve
                if (ahora) { rojas++; rojo = Math.Max(rojo, nivel); if (!antes) destellos.Add(5 * i); }
                else blanco = Math.Max(blanco, nivel);
                antes = ahora;
            }
            for (int i = 3; i < destellos.Count; i++)
                Exigir(c, destellos[i] - destellos[i - 3] >= 990, "a " + rpm / 10.0 + " rpm hace cuatro destellos en " + (destellos[i] - destellos[i - 3]) + " ms");
            Exigir(c, rojas > 0 && (blanco == 0 || rojo >= 1.9 * blanco), "el rojo (" + rojo + ") no es más fuerte que el blanco (" + blanco + ")");
            dice += string.Format(CultureInfo.InvariantCulture, "{0} rpm {1:0.0}/s {2} %; ", rpm / 10.0, destellos.Count / 8.0, rojas / 16);
        }
        return dice;
    }

    // Un sensor que titila sin parar llena la cola: hay que avisarlo con P.
    static string Desborde(Cuadro c)
    {
        c.PonerDisco(GRAY, 50);
        c.Correr(6000);
        Exigir(c, Contar(c, "P,") == 0, "avisó pérdidas sin que las hubiera");
        c.interferencia = delegate(byte luz) { return (byte)(luz ^ (c.nano.ciclo / 4000 % 2 == 0 ? 0x10 : 0)); };
        c.Correr(400);
        c.interferencia = delegate(byte luz) { return luz; };
        c.Correr(1500);
        long dice = 0; int p = 0;
        for (int i = 0; i < c.lineas.Count; i++)
        {
            if (!c.lineas[i].texto.StartsWith("P,")) continue;
            p++; dice = Revision.Numeros(c.lineas[i].texto)[0];
            Exigir(c, i + 1 < c.lineas.Count && c.lineas[i + 1].texto.StartsWith("E,"), "después de P no vino la E");
        }
        long real = c.nano.Leer32(Variable("cambiosPerdidos"));
        Exigir(c, p > 0 && dice == real && real > 500, "P dice " + dice + " y se perdieron " + real);
        c.Correr(4000);
        long saltos = Ultimo(c).saltos; c.Correr(4000);
        Exigir(c, Ultimo(c).saltos == saltos && Ultimo(c).disco == 2, "no se recuperó después de la interferencia");
        return p + " avisos, " + dice + " cambios perdidos";
    }

    static string SinPantalla(Cuadro c)
    {
        c.sinEstadoMs = 600;                                  // prepararla lleva 0,3 s
        c.oled.Desenchufar();
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(NATURAL, 240);
        c.Correr(9000);
        Exigir(c, Ultimo(c).disco == 1 && Ultimo(c).real >= 0, "sin pantalla no anda");
        c.oled.enchufada = true; c.Correr(2500);
        Exigir(c, c.oled.prendida && c.oled.Prendidos() > 300, "al enchufar la pantalla no apareció la imagen");
        c.oled.Desenchufar(); c.Correr(1500);
        Orden(c, "M2"); c.Apretar(A, 1200); Exigir(c, Fresco(c).modo == 3, "sin pantalla no andan los pulsadores");
        c.oled.enchufada = true; c.Correr(2500);
        Exigir(c, c.oled.prendida, "no volvió la pantalla");
        c.nano.i2cTrabada = true; c.Correr(4000);              // un cable en corto
        Orden(c, "M1");
        Exigir(c, Contar(c, "P,") == 0, "con el cable en corto se perdieron cambios");
        c.nano.i2cTrabada = false; c.Correr(3000);
        Exigir(c, c.oled.prendida && c.oled.Prendidos() > 300, "no se recuperó del cable en corto");

        // Un chispazo le cambia los ajustes. Ella sigue contestando, así que el Nano no se entera: se arregla en el repaso.
        string sana = c.oled.Ajustes();
        foreach (string orden in new[] { "M1", "M2", "M0" })
        {
            Orden(c, orden); c.Correr(1500 + c.azar.Next(9000));
            Exigir(c, c.oled.Ajustes() == sana, "los ajustes de la pantalla cambiaron solos");
            c.oled.Golpear(c.azar); Exigir(c, c.oled.Ajustes() != sana, "el chispazo no le hizo nada");
            c.Correr(20500); Exigir(c, c.oled.Ajustes() == sana && c.oled.prendida && c.oled.Prendidos() > 300, "la pantalla no se acomodó después de un chispazo");
        }
        return "";
    }

    static string Descanso(Cuadro c)
    {
        const double CINCO = 5 * 60000;
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(NATURAL, 200);
        c.Correr(4000);
        Adelantar(c, CINCO - 6000); c.Correr(1000);
        Exigir(c, c.oled.prendida, "se apagó antes de los 5 minutos");
        c.Correr(2500);
        Exigir(c, !c.oled.prendida, "a los 5 minutos no se apagó");
        int envios = c.envios; long pasos = c.pasos, bytes = c.oled.bytes;
        c.Correr(2500);
        Exigir(c, c.envios > envios && c.pasos > pasos, "con la pantalla apagada se detuvo todo");
        Exigir(c, c.oled.bytes == bytes, "apagada, le siguió hablando a la pantalla");

        c.Apretar(A, 100); c.Correr(100);
        Exigir(c, c.oled.prendida && Contar(c, "V,") == 0, "el primer toque de A tenía que encender y nada más");
        c.Apretar(A, 100); Exigir(c, Contar(c, "V,1") == 1, "el segundo toque tenía que cambiar de código");
        Adelantar(c, CINCO); c.Correr(500); Exigir(c, !c.oled.prendida, "no se volvió a apagar");
        c.Apretar(A, 1500); c.Correr(100);
        Exigir(c, c.oled.prendida && Fresco(c).modo == 1 && Contar(c, "V,") == 1, "la primera vez, aunque sea larga, A solo enciende");
        c.Apretar(A, 1500); Exigir(c, Fresco(c).modo == 2, "la segunda vez A tenía que cambiar de modo");
        Adelantar(c, 2 * CINCO); c.Correr(500); Exigir(c, c.oled.prendida, "en clase no se tiene que apagar");
        Orden(c, "M3"); Adelantar(c, 2 * CINCO); c.Correr(500); Exigir(c, c.oled.prendida, "en cámara lenta no se tiene que apagar");
        Orden(c, "M0"); c.Correr(500); Exigir(c, c.oled.prendida, "recién pasó a pausa: tiene que seguir prendida");
        Adelantar(c, CINCO); c.Correr(500); Exigir(c, !c.oled.prendida, "en pausa tenía que apagarse");
        Orden(c, "Z9\n", "X,Z9"); c.Correr(200); Exigir(c, !c.oled.prendida, "una orden que no existe la encendió");
        Orden(c, "?"); c.Correr(200); Exigir(c, c.oled.prendida, "una orden de la compu no la encendió");
        Orden(c, "M1"); c.Correr(3000);

        Adelantar(c, CINCO); c.Correr(500); Exigir(c, !c.oled.prendida, "no se apagó");
        long saltos = Fresco(c).saltos;
        c.Apretar(B, 1400); c.Correr(100);
        Estado e = Fresco(c);
        Exigir(c, c.oled.prendida && e.rpm == 10 && e.saltos >= saltos && saltos > 5, "la primera pulsación de B, aunque sea larga, solo la enciende");
        c.Apretar(B, 80); Exigir(c, Fresco(c).rpm == 20, "la segunda pulsación de B no cambió la velocidad");

        Adelantar(c, CINCO); c.Correr(500); Exigir(c, !c.oled.prendida, "no se apagó (2)");
        c.LevantarBrazo(); c.Correr(2500); Exigir(c, Ultimo(c).brazo == 1 && c.oled.prendida, "levantar el brazo no la encendió");
        Adelantar(c, CINCO); c.Correr(500); Exigir(c, !c.oled.prendida, "no se apagó con el brazo levantado");
        c.BajarBrazo(); c.Correr(2500); Exigir(c, Ultimo(c).brazo == 0 && c.oled.prendida, "bajar el brazo no la encendió");

        // En pausa el dibujo no cambia. Si la despiertan apenas se durmió, igual aparece enseguida.
        Orden(c, "M0"); c.Correr(2500);
        Adelantar(c, CINCO - 6000); c.Correr(4000); Exigir(c, !c.oled.prendida, "no se apagó (3)");
        c.Apretar(B, 80); c.Correr(150); Exigir(c, c.oled.prendida, "la despertaron enseguida y no apareció");
        return "";
    }

    // Cuántas veces y cuánto tiempo sale el aviso de las pilas, en segundos.
    static double AvisoDePilas(Cuadro c, double segundos)
    {
        int visto = 0;
        for (double t = 0; t < segundos * 1000; t += 50) { c.Correr(50); if (EnPantalla(c, CARTEL) == PILAS_BAJAS) visto++; }
        return visto * 0.05;
    }

    static string Pilas(Cuadro c)
    {
        // Lo peor que puede pasar sin pilas: un USB que da 4,4 V y un Nano con la referencia alta.
        c.voltios = 4.4; c.referencia = 1.2;
        c.PonerDisco(GRAY, 100);
        Exigir(c, AvisoDePilas(c, 20) == 0, "avisa con un USB de 4,4 V");
        c.voltios = 4.45; c.referencia = 1.1;                 // cuatro recargables, con su diodo
        Exigir(c, AvisoDePilas(c, 12) == 0, "avisa con las pilas cargadas");

        c.voltios = 3.8;
        c.Esperar("el aviso de las pilas", 40000, delegate { return EnPantalla(c, CARTEL) == PILAS_BAJAS; });
        c.Correr(300); Foto(c, "pilas_bajas");
        long pasos = c.pasos; int saltos = (int)Fresco(c).saltos;
        double visto = AvisoDePilas(c, 32);
        Exigir(c, visto > 3 && visto < 5, "en 32 segundos el aviso se vio " + visto);
        Exigir(c, c.pasos > pasos && Ultimo(c).saltos == saltos, "con el aviso se detuvo o contó saltos");
        c.LevantarBrazo(); visto = AvisoDePilas(c, 16.5); c.BajarBrazo();
        Exigir(c, visto > 1.5 && visto < 2.6, "con el brazo levantado el aviso se vio " + visto);

        // Un poco más de tensión no alcanza para que se calle: tiene que haber pilas nuevas.
        c.voltios = 4.0; c.Correr(12000); Exigir(c, AvisoDePilas(c, 16) > 1, "el aviso va y viene");
        c.voltios = 4.5; c.Correr(12000); Exigir(c, AvisoDePilas(c, 16.5) == 0, "con pilas nuevas sigue avisando");
        return "avisa abajo de 3,9 V";
    }

    // ---------------------------------------------------------------- apagar y prender

    // Lo apaga con los dos pulsadores y mira, por un rato, que esté apagado del todo.
    static Estado Apagar(Cuadro c, double ms)
    {
        int linea = c.lineas.Count, vistas = Contar(c, "V,");
        Estado antes = Fresco(c);
        double despues = c.azar.Next(950);
        long segundo = c.nano.ciclo + (long)(despues * Cuadro.MS);
        bool enseguida = false;
        c.Dentro(despues + 1130, delegate { enseguida = !c.oled.prendida && c.LucesApagadas; });
        c.ApretarLosDos(c.azar.Next(2), despues, 1080 + c.azar.Next(1500));
        double tardo = (c.cambioInfrarrojos - segundo) / 16000.0;
        Exigir(c, !c.infrarrojos && tardo > 995 && tardo < 1080, "no se apagó al segundo: " + tardo + " ms");
        Exigir(c, enseguida, "la pantalla o las luces no se apagaron enseguida");
        c.Esperar("que frene", 1500, delegate { return !c.ConCorriente; });
        c.Correr(200);
        long pasos = c.pasos, bytes = c.oled.bytes; bool algo = false;
        for (double t = 0; t < ms; t += 20) { c.Correr(20); algo |= c.infrarrojos || c.ConCorriente || c.oled.prendida || !c.LucesApagadas; }
        Exigir(c, !algo && c.pasos == pasos && c.oled.bytes == bytes, "apagado, algo siguió prendido");

        Estado e = Fresco(c);
        Exigir(c, e.modo == antes.modo && e.rpm == antes.rpm && Contar(c, "V,") == vistas, "al apagarse cambió el modo, la velocidad o la vista");
        Exigir(c, e.brazo == 1 && e.real == -1 && e.err == 0 && e.vueltas - antes.vueltas < 2, "no se ve como el brazo levantado");
        // Los saltos: los que hubo hasta que se fue la luz y ninguno más.
        int hubo = 0, recien = 0, raw = antes.raw;
        for (; linea < c.lineas.Count; linea++)
        {
            Linea l = c.lineas[linea];
            if (l.ciclo <= antes.ciclo || l.texto[0] != 'E') continue;
            long[] n = Revision.Numeros(l.texto);
            long cuando = c.nano.inicioTimer1 + n[0] * 16;
            if (cuando > c.cambioInfrarrojos) break;
            if (antes.disco != 0 && Revision.EsSalto(raw, (int)n[2], antes.disco)) { hubo++; if (cuando > c.cambioInfrarrojos - 10 * Cuadro.MS) recien++; }
            raw = (int)n[2];
        }
        Exigir(c, antes.disco == 0 || e.saltos <= antes.saltos + hubo && e.saltos >= antes.saltos + hubo - recien, "al apagarse pasó de " + antes.saltos + " a " + e.saltos + " saltos y hubo " + hubo);
        return e;
    }

    // Lo prende con un pulsador. Tiene que volver como estaba.
    static double Prender(Cuadro c, Estado antes, int cual, double ms)
    {
        int vistas = Contar(c, "V,");
        long t0 = c.nano.ciclo;
        c.Apretar(cual, ms); if (ms < 200) c.Correr(200 - ms);
        Exigir(c, c.infrarrojos && c.oled.prendida && EnPantalla(c, CARTEL) == PORTADA, "no se prendió");
        EsperarEstado(c, "leer el disco", 3500, delegate(Estado x) { return x.brazo == 0; });
        double tardo = (c.nano.ciclo - t0) / 16e6;
        Estado e = Ultimo(c);
        Exigir(c, e.modo == antes.modo && e.rpm == antes.rpm && Contar(c, "V,") == vistas, "no volvió como estaba, o el pulsador hizo algo más");
        // A 8 rpm lo reconoce tan rápido que ya puede haber contado alguno.
        Exigir(c, (e.saltos == antes.saltos || e.disco == 1 && e.saltos > antes.saltos) && e.vueltas == antes.vueltas, "al prenderse los contadores pasaron de " + antes.saltos + " y " + antes.vueltas + " a " + e.saltos + " y " + e.vueltas);
        return tardo;
    }

    // Los dos pulsadores juntos, en todos los modos.
    static string ApagarYPrender(Cuadro c, bool gray)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(gray, c.azar.NextDouble() * 256);
        c.Correr(3500); Orden(c, "V1");
        double peor = 0;
        foreach (int modo in new int[] { 1, 2, 3, 0, 2, 1 })
        {
            Orden(c, "M" + modo); if (modo != 0) Orden(c, "R" + new int[] { 0, 20, 80, 3 }[modo]);
            c.Correr(modo == 3 ? 17000 : 6000);
            Estado antes = Apagar(c, modo == 1 ? 12000 : 2000);    // más de los 10 s de esperarElBrazo()
            double freno = (c.ultimoPaso - c.cambioInfrarrojos) / 16e6;
            if (modo == 2) Exigir(c, freno > 0.9 && freno < 1.2, "de 8 rpm tenía que frenar de a poco, en un segundo, y frenó en " + freno);
            peor = Math.Max(peor, Prender(c, antes, c.azar.Next(2), c.azar.Next(2) == 0 ? 80 : 1400));
            if (modo == 0) { Exigir(c, Parado(c) == 0, "en pausa no se tiene que mover"); continue; }
            EsperarEstado(c, "reconocer el disco", 16000, delegate(Estado e) { return e.disco == (gray ? 2 : 1); });
            EsperarEstado(c, "el cero", 32000, delegate(Estado e) { return e.real >= 0; });
            c.Correr(1500); Estado u = Fresco(c);
            Exigir(c, gray ? u.saltos == 0 : u.saltos > antes.saltos, "contó " + u.saltos + " saltos");
            Exigir(c, u.vueltas == antes.vueltas + 1 && c.oled.prendida, "no siguió andando bien");
        }
        Orden(c, "?"); c.Correr(20);
        Exigir(c, Contar(c, "V,1") == 2 && Contar(c, "V,0") == 0, "se olvidó de la vista");
        return string.Format(CultureInfo.InvariantCulture, "vuelve a leer en {0:0.0} s como mucho", peor);
    }

    // Cuándo llega el segundo pulsador, cuánto los tienen apretados y cómo se prende.
    static string Juntos(Cuadro c)
    {
        c.Desalinear(0.1, 0.1);
        c.PonerDisco(NATURAL, 100);
        c.Correr(3000); Orden(c, "M2"); c.Correr(6000);
        foreach (double despues in new double[] { 0, 3, 25, 400, 960 })
            for (int primero = 0; primero < 2; primero++)
            {
                Estado antes = Fresco(c); int vistas = Contar(c, "V,");
                c.ApretarLosDos(primero, despues, 900); c.Correr(1200);
                Estado e = Fresco(c);
                Exigir(c, c.infrarrojos && antes.saltos > 5 && e.saltos >= antes.saltos && e.modo == 2 && e.rpm == 30 && Contar(c, "V,") == vistas,
                    "juntos menos de un segundo, algo hicieron (primero " + primero + ", el otro a los " + despues + ")");
            }

        // Aunque los tengan apretados mucho rato, se apaga y queda apagado.
        c.ApretarLosDos(A, 200, 6000); c.Correr(1000);
        Exigir(c, !c.infrarrojos && !c.oled.prendida && c.LucesApagadas, "apretados mucho rato no quedó apagado");
        // Si lo prenden con los dos no se vuelve a apagar, hasta que los suelten.
        c.ApretarLosDos(B, 100, 3000); c.Correr(300);
        Exigir(c, c.infrarrojos && c.oled.prendida && Fresco(c).modo == 2 && Ultimo(c).rpm == 30, "al prenderlo con los dos, no quedó prendido");
        // Se arrepiente: apaga y prende enseguida, con la pantalla mostrando lo mismo y el motor frenando.
        Orden(c, "R80"); c.Correr(4000);
        for (int i = 0; i < 3; i++)
        {
            c.ApretarLosDos(i % 2, 50, 1080); Exigir(c, !c.infrarrojos, "no se apagó la vez " + i);
            c.Correr(i * 150); c.Apretar(B, 60); c.Correr(200);
            Exigir(c, c.infrarrojos && c.oled.prendida && Fresco(c).rpm == 80, "no se prendió la vez " + i);
        }
        EsperarEstado(c, "seguir andando", 5000, delegate(Estado e) { return e.disco == 1; });

        // Con uno apretado hace rato, el otro no hace lo suyo. Juntos, apagan.
        int modo = Fresco(c).modo;
        c.Correr(100);
        c.ApretarLosDos(A, 1500, 500);
        Exigir(c, Fresco(c).modo == (modo + 1) % 4 && Ultimo(c).rpm == 2 && c.infrarrojos, "A apretado un segundo tenía que cambiar de modo, y B nada");
        c.ApretarLosDos(B, 1500, 1100);
        Exigir(c, !c.infrarrojos, "B y después A no lo apagaron");
        c.Apretar(A, 100); Exigir(c, c.infrarrojos && Fresco(c).modo == 3, "A tenía que prenderlo y nada más");
        return "";
    }

    // Con la pantalla dormida, con el brazo levantado, a oscuras y al sol.
    static string ApagadoDificil(Cuadro c, bool gray)
    {
        const double CINCO = 5 * 60000;
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(gray, 150);
        c.Correr(5000);

        // La pantalla dormida: el primer pulsador la despierta y los dos lo apagan.
        Adelantar(c, CINCO); c.Correr(500); Exigir(c, !c.oled.prendida, "no se durmió");
        Estado antes = Apagar(c, 500);
        Adelantar(c, 3 * CINCO); c.Correr(500);
        Prender(c, antes, B, 80); c.Correr(3000); Exigir(c, c.oled.prendida, "la pantalla no quedó prendida");

        // El brazo levantado. Mientras está apagado lo bajan y lo levantan: no pasa nada.
        c.LevantarBrazo(); EsperarEstado(c, "notar el brazo", 6000, delegate(Estado e) { return e.brazo == 1; });
        c.Correr(2500); antes = Apagar(c, 12000);
        c.BajarBrazo(); c.Correr(2000); c.LevantarBrazo(); c.Correr(2000);
        Exigir(c, Parado(c) == 0 && !c.oled.prendida && c.LucesApagadas && Ultimo(c).brazo == 1, "apagado, mover el brazo hizo algo");
        c.Apretar(A, 80); c.Correr(3500);
        Exigir(c, c.oled.prendida && EnPantalla(c, CARTEL) == BRAZO_LEVANTADO && Ultimo(c).brazo == 1, "prendido, tendría que decir que el brazo está levantado");
        c.BajarBrazo(); EsperarEstado(c, "leer al bajar el brazo", 3500, delegate(Estado e) { return e.brazo == 0; });
        EsperarEstado(c, "reconocerlo", 9000, delegate(Estado e) { return e.disco == (gray ? 2 : 1); });

        // Justo en un lugar donde se ve todo oscuro. En el natural, además de la 0, bordes
        // como el de 63 a 64 si las de afuera se tapan antes de que se destape la 64. Primero
        // da una vuelta: que ya sepa dónde está el cero no lo tiene que confundir.
        Orden(c, "M2"); Orden(c, "R80"); EsperarEstado(c, "el cero", 12000, delegate(Estado e) { return e.real >= 0; });
        if (!gray) for (int b = 0; b < 8; b++) c.corrimiento[b] = b == 6 || b == 7 ? -0.3 : 0.2;
        foreach (double lugar in gray ? new double[] { 0.1, 0.5, 0.9 } : new double[] { 0.5, 64.0, 128.0 })
            foreach (int modo in new int[] { 1, 2, 3 })
            {
                Orden(c, "M" + modo); c.Correr(1500);
                antes = Apagar(c, 300);
                c.PonerDisco(gray, lugar);
                c.Apretar(A, 80); c.Correr(5);
                Exigir(c, Ultimo(c).raw == 0, "en " + lugar + " no quedó a oscuras");
                EsperarEstado(c, "salir de la oscuridad de " + lugar, 3500, delegate(Estado e) { return e.brazo == 0; });
                Exigir(c, Fresco(c).modo == modo, "cambió el modo");
            }

        // El sol en dos sensores mientras está apagado. Con el disco fijado a mano y en
        // pausa, los contadores no se mueven ni un salto.
        c.Desalinear(0.2, 0.15);
        Orden(c, "M1"); Orden(c, gray ? "D2" : "D1"); c.Correr(9000);
        Orden(c, "M3"); Orden(c, "R40"); Orden(c, "M0"); c.Correr(2000);
        for (int i = 0; i < 6; i++)
        {
            long saltos = Fresco(c).saltos;
            Apagar(c, 100);
            c.interferencia = delegate(byte luz) { return (byte)(luz | 0x24); }; c.Correr(2500);
            Exigir(c, c.LucesApagadas && !c.oled.prendida && Fresco(c).brazo == 1, "el sol lo despertó");
            if (i % 2 == 0) c.interferencia = delegate(byte luz) { return luz; };
            if (i % 3 == 0) Orden(c, "M0"); else c.Apretar(i % 2, 80);
            c.Correr(400); c.interferencia = delegate(byte luz) { return luz; };
            c.Correr(2000);
            Exigir(c, Fresco(c).saltos == saltos && Ultimo(c).brazo == 0, "prenderlo sumó saltos: de " + saltos + " a " + Ultimo(c).saltos);
            Orden(c, "N" + (50 + 13 * i)); c.Correr(2500);
        }
        return "";
    }

    // Qué órdenes lo prenden. Todas las que entiende, menos la pregunta.
    static string ApagadoYLaCompu(Cuadro c)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(NATURAL, 40);
        c.Correr(6000);
        foreach (string orden in new string[] { "M1", "R20", "C", "D1", "D0", "B80", "L1", "V1", "M2", "M3", "N32" })
        {
            Apagar(c, 100);
            int n = c.lineas.Count;
            Orden(c, "?"); c.Correr(40);
            Exigir(c, c.lineas.Count > n + 3, "apagado no contestó la pregunta");
            Orden(c, "M7\n", "X,M7"); if (Ultimo(c).modo == 1) Orden(c, "N5\n", "X,N5");
            c.Correr(300);
            Exigir(c, !c.infrarrojos && !c.oled.prendida && c.LucesApagadas && Parado(c) == 0, "se prendió sin que se lo pidan, antes de " + orden);
            Orden(c, orden); c.Correr(200);
            Exigir(c, c.infrarrojos && c.oled.prendida, orden + " no lo prendió");
            EsperarEstado(c, "leer después de " + orden, 3500, delegate(Estado e) { return e.brazo == 0; });
            if (orden[0] == 'M') Exigir(c, Fresco(c).modo == orden[1] - '0', orden + " no cambió el modo");
            c.Correr(1500);
        }
        Exigir(c, Contar(c, "V,1") > 0 && Fresco(c).rpm == 2, "no cumplió las órdenes que lo prendieron");
        // Con L0 se prende, pero sin la luz del brazo.
        Orden(c, "M1"); Apagar(c, 100); Orden(c, "L0"); c.Correr(3500);
        Exigir(c, !c.infrarrojos && c.oled.prendida && EnPantalla(c, CARTEL) == LUZ_APAGADA, "L0 tenía que prenderlo sin la luz del brazo");
        return "";
    }

    // Los contadores que dan la vuelta: t a los 71 minutos, millis() a los 49
    // días y los medios pasos al año.
    static string MuchoTiempo(Cuadro c, bool gray)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(gray, 215);
        c.tiempoCorrido = true;
        c.Correr(330);                                        // todavía no arrancó el motor
        Exigir(c, c.pasos == 0, "el motor ya había arrancado");
        c.nano.Escribir32(Variable("__vector_11::muestra"), 17179869L - 4000 * 5);
        c.nano.Escribir32(Variable("mp"), 2147483648L - 500 * 8);
        c.nano.Escribir32(Variable("timer0_millis"), 4294967296L - 7000);
        Orden(c, "M2"); Orden(c, "R60");
        c.Correr(24000);
        Estado e = Ultimo(c);
        Exigir(c, e.disco == (gray ? 2 : 1) && e.vueltas == 3, "dio " + e.vueltas + " vueltas");
        Exigir(c, Math.Abs(e.err) <= 1 || !gray, "la posición real quedó mal: " + e.err);
        if (gray) Exigir(c, e.saltos == 0, "con Gray contó " + e.saltos + " saltos");
        Exigir(c, c.oled.prendida, "la pantalla se apagó");
        return "";
    }

    // SENTIDO_DE_GIRO mal puesto: lo tiene que decir la pantalla, sin inventar nada.
    static string AlReves(Cuadro c, bool gray)
    {
        c.Desalinear(0.2, 0.15);
        c.sentidoDelMotor *= -1;
        c.PonerDisco(gray, 100);
        c.Correr(3000); Orden(c, "M2"); c.Correr(1500);
        string cartel = null;
        double desde = c.nano.ciclo;
        c.Esperar("el cartel de que gira al revés", 9000, delegate
        {
            cartel = EnPantalla(c, CARTEL) == GIRA_AL_REVES ? "sí" : null;
            return cartel != null;
        });
        double demora = 4.5 + (c.nano.ciclo - desde) / 16e6;
        c.Correr(200); if (gray) Foto(c, "gira_al_reves");
        c.Correr(22000);
        Exigir(c, Ultimo(c).real == -1 && Ultimo(c).vueltas == 0 && Contar(c, "Z,") == 0, "girando al revés inventó un cero");
        Exigir(c, EnPantalla(c, CARTEL) == GIRA_AL_REVES, "sacó el cartel");
        return string.Format(CultureInfo.InvariantCulture, "avisa a los {0:0.0} s de encenderlo", demora);
    }

    // Un sensor mal soldado, que nunca ve luz.
    static string SensorMuerto(Cuadro c, int bit)
    {
        c.Desalinear(0.1, 0.1);
        c.PonerDisco(GRAY, 100);
        c.interferencia = delegate(byte luz) { return (byte)(luz & ~(1 << bit)); };
        c.Correr(15000);
        Exigir(c, Parado(c) > 0, "se detuvo");
        Exigir(c, Ultimo(c).disco == (bit == 0 ? 0 : 2), "disco " + Ultimo(c).disco);
        if (bit == 0) { Orden(c, "D2"); Exigir(c, Fresco(c).disco == 2, "a mano se tendría que poder igual"); }
        Orden(c, "M3"); c.Correr(16500);                      // busca el cero, pero no se queda girando
        Exigir(c, Ultimo(c).brazo == 0, "creyó que levantaron el brazo");
        if (bit == 7) Exigir(c, Ultimo(c).real == -1, "sin la pista de adentro no hay cero");
        Exigir(c, Parado(c) == 0, "se quedó girando para siempre");
        double antes = c.Giro; c.Apretar(B, 80); c.Correr(1500);
        Exigir(c, Math.Abs(c.Giro - antes - Cuadro.POSICION) < 1.2, "B avanzó " + (c.Giro - antes));
        return "";
    }

    // Un nene con el cuadro: aprieta, saca el brazo, cambia el disco, manda
    // cualquier cosa. Después se lo deja tranquilo y tiene que andar bien.
    static string ALoLoco(Cuadro c, double segundos)
    {
        c.sinEstadoMs = 800;
        c.Desalinear(0.25, 0.2);
        bool gray = c.azar.Next(2) == 0, arriba = false;
        c.PonerDisco(gray, c.azar.NextDouble() * 256);
        int acciones = 0, apagadas = 0, prendido = Variable("prendido");
        long desde = 0;
        c.cadaTanto = delegate
        {
            if (c.nano.mem[prendido] != 0) { desde = 0; return; }
            if (desde == 0) { desde = c.nano.ciclo; apagadas++; }
            if (c.nano.ciclo - desde > 1400 * Cuadro.MS && (c.infrarrojos || c.ConCorriente || c.oled.prendida || !c.LucesApagadas)) c.Falla("apagado, algo siguió prendido");
        };
        long fin = c.nano.ciclo + (long)(segundos * 16e6);
        string[] sueltas = { "?", "C", "M0", "M1", "M2", "M3", "R0", "R1", "R5", "R30", "R80", "N16", "N-200", "N500", "D0", "D1", "D2", "B0", "B60", "B255", "L0", "L1", "V0", "V1", "hola", "R99", "N", "M2\nR80\nC" };
        while (c.nano.ciclo < fin)
        {
            c.Correr(Math.Pow(c.azar.NextDouble(), 3) * 6000);
            acciones++;
            int cual = c.azar.Next(9);
            c.Anotar("acción " + cual + (arriba ? ", brazo levantado" : "") + ", posición " + c.Posicion.ToString("0.0", CultureInfo.InvariantCulture));
            switch (cual)
            {
                case 0: c.Apretar(A, 5 + c.azar.Next(300)); break;
                case 1: c.Apretar(A, 900 + c.azar.Next(700)); break;
                case 2: c.Apretar(B, 5 + c.azar.Next(300)); break;
                case 3: c.Apretar(B, 900 + c.azar.Next(700)); break;
                case 7: c.ApretarLosDos(c.azar.Next(2), c.azar.Next(1200), 20 + c.azar.Next(2200)); break;
                case 4: case 5: c.Mandar(sueltas[c.azar.Next(sueltas.Length)] + "\n"); break;
                case 6:
                    if (arriba) c.BajarBrazo(); else c.LevantarBrazo();
                    arriba = !arriba; c.Correr(130);
                    if (arriba && c.azar.Next(3) == 0) { gray = !gray; c.PonerDisco(gray, (c.Posicion + 128 * c.azar.Next(2)) % 256); c.Anotar("otro disco, posición " + c.Posicion.ToString("0.0", CultureInfo.InvariantCulture)); }
                    break;
                default:
                    if (c.azar.Next(4) == 0) { c.oled.Desenchufar(); c.Correr(c.azar.Next(900)); c.oled.enchufada = true; }
                    break;
            }
        }
        // Se terminó el recreo.
        if (arriba) c.BajarBrazo();
        c.Correr(300);
        foreach (string o in new string[] { "L1", "D0", "M1", "M2", "R80", "B60" }) { c.Mandar(o + "\n"); c.Correr(40); }
        c.Correr(26000);                                     // tres vueltas: el promedio de la vuelta se acomoda
        c.Mandar("C\n"); c.Correr(9000);
        Estado e = Fresco(c);                                // recién salido, para comparar con el disco
        Exigir(c, e.modo == 2 && e.rpm == 80 && e.brazo == 0, "no quedó en clase a 8 rpm");
        Exigir(c, e.disco == (gray ? 2 : 1), "disco " + e.disco + " y era " + (gray ? "Gray" : "natural"));
        Exigir(c, e.vueltas == 1 || e.vueltas == 2, "dio " + e.vueltas + " vueltas");
        Exigir(c, gray ? e.saltos == 0 : e.saltos > 60, "contó " + e.saltos + " saltos");
        Exigir(c, e.real >= 0 && Math.Abs(Revision.Corta(e.real - (int)c.Posicion)) <= 2, "la real es " + (int)c.Posicion + " y dice " + e.real);
        Exigir(c, c.oled.prendida && c.oled.Prendidos() > 300, "la pantalla quedó apagada");
        return acciones + " acciones al azar" + (apagadas > 0 ? ", " + apagadas + " veces apagado" : "");
    }

    // Horas de cuadro colgado, sin que nadie lo toque.
    static string Colgado(Cuadro c, bool gray, int modo, double minutos)
    {
        c.Desalinear(0.25, 0.2);
        c.PonerDisco(gray, c.azar.NextDouble() * 256);
        c.Correr(3000);
        Orden(c, "M" + modo);
        c.Correr(minutos * 60000);
        Estado e = Ultimo(c);
        Exigir(c, Contar(c, "P,") == 0, "se perdieron cambios");
        if (gray) Exigir(c, e.saltos == 0, "con Gray contó " + e.saltos + " saltos");
        Exigir(c, Math.Abs(e.vueltas - c.pasos / Cuadro.MPV) < 1.1, "dio " + e.vueltas + " vueltas");
        return e.saltos + " saltos en " + e.vueltas + " vueltas; " + Revision.ContraLaVerdad(c, 0);
    }

    // ---------------------------------------------------------------- los ejemplos para la app

    static string Ejemplo(Cuadro c, string nombre, bool gray, bool cambiarDisco)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(gray, 206);
        c.Correr(2600); Orden(c, "?");                        // lo que hace la app al conectarse
        c.Correr(1400); Orden(c, "M2");
        if (!cambiarDisco)
        {
            c.Correr(25000);
            Orden(c, "V1"); c.Correr(6000); Orden(c, "V0");   // las luces en el otro código, un rato
            c.Correr(16000);
        }
        else
        {
            c.Correr(17000);
            c.LevantarBrazo(); c.Correr(2500);
            c.PonerDisco(!gray, 61); c.Correr(1500);
            c.BajarBrazo(); c.Correr(21000);
        }
        return GrabarEjemplo(c, nombre);
    }

    // El disco Gray en clase. Las luces cambian de código con el pulsador A y con órdenes.
    static string EjemploVista(Cuadro c, string nombre)
    {
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(GRAY, 206);
        c.Correr(2600); Orden(c, "?");
        c.Correr(1400); Orden(c, "M2"); c.Correr(3000);
        c.Apretar(A, 120); c.Correr(11000);                   // con el pulsador sale solo V,1
        c.Apretar(A, 120); c.Correr(3000);                    // y al volver, V,0
        Orden(c, "V1"); c.Correr(1500);                       // con la orden, V,1 y K,V1
        Orden(c, "V1"); c.Correr(1000);                       // ya estaba así: solo K,V1
        Orden(c, "?"); c.Correr(1000);
        Orden(c, "V0"); c.Correr(3000);
        Exigir(c, Contar(c, "V,") == 6 && Contar(c, "K,V") == 3, "no salieron las V que tenían que salir");
        return GrabarEjemplo(c, nombre);
    }

    static string GrabarEjemplo(Cuadro c, string nombre)
    {
        StringBuilder s = new StringBuilder();
        foreach (Linea l in c.lineas) s.Append(l.texto + "\n");
        File.WriteAllText(Path.Combine(carpetaEjemplos, nombre), s.ToString(), new ASCIIEncoding());
        Estado e = Ultimo(c);
        return c.lineas.Count + " líneas; termina con " + e.saltos + " saltos en " + e.vueltas + " vueltas";
    }

    static string PantallaPareja(Cuadro c)
    {
        // Cuánto tarda en dibujarse entera.
        c.Desalinear(0.2, 0.15);
        c.PonerDisco(NATURAL, 100);
        c.Correr(3000); Orden(c, "M2"); Orden(c, "R80"); c.Correr(1500);
        c.oled.dibujoMaximoMs = 0; c.oled.dibujos = 0;
        c.Correr(6000);
        Exigir(c, c.oled.dibujoMaximoMs < 100 && c.oled.dibujos > 90, "la pantalla va lenta");
        return string.Format(CultureInfo.InvariantCulture, "{0:0} dibujos por segundo; el más largo, {1:0} ms", c.oled.dibujos / 6.0, c.oled.dibujoMaximoMs);
    }

    // ---------------------------------------------------------------- correr todo

    public static int Main(string[] args)
    {
        StreamWriter salida = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false));
        salida.AutoFlush = true;
        Console.SetOut(salida);
        hex = args[0];
        foreach (string linea in File.ReadAllLines(args[1]))
        {
            string[] p = linea.Split(new char[] { ' ' }, 3, StringSplitOptions.RemoveEmptyEntries);
            int dir;
            if (p.Length == 3 && p[0].StartsWith("008") && int.TryParse(p[0].Substring(3), NumberStyles.HexNumber, null, out dir)) simbolos[p[2]] = dir;
        }
        string solo = null, sensor = null, giro = null, luces = null;
        double largo = 0;
        for (int i = 2; i < args.Length; i++)
        {
            string[] p = args[i].Split(new char[] { '=' }, 2);
            if (p[0] == "ver") carpetaVer = p[1];
            if (p[0] == "ejemplos") carpetaEjemplos = p[1];
            if (p[0] == "solo") solo = p[1];
            if (p[0] == "sensor") sensor = p[1];
            if (p[0] == "giro") giro = p[1];
            if (p[0] == "luces") luces = p[1];
            if (p[0] == "motor") motor = int.Parse(p[1], CultureInfo.InvariantCulture);
            if (p[0] == "resistencias") resistencias = p[1] != "no";
            if (p[0] == "azar") azar = int.Parse(p[1], CultureInfo.InvariantCulture);
            if (p[0] == "largo") largo = double.Parse(p[1], CultureInfo.InvariantCulture);
        }

        List<Prueba> pruebas = new List<Prueba>();
        if (carpetaEjemplos != null)
        {
            Agregar(pruebas, "natural.txt", delegate(Cuadro c) { return Ejemplo(c, "natural.txt", NATURAL, false); });
            Agregar(pruebas, "gray.txt", delegate(Cuadro c) { return Ejemplo(c, "gray.txt", GRAY, false); });
            Agregar(pruebas, "cambio_de_disco.txt", delegate(Cuadro c) { return Ejemplo(c, "cambio_de_disco.txt", NATURAL, true); });
            Agregar(pruebas, "cambio_de_codigo.txt", delegate(Cuadro c) { return EjemploVista(c, "cambio_de_codigo.txt"); });
        }
        else if (largo > 0)
        {
            Agregar(pruebas, "colgado en casa, natural", delegate(Cuadro c) { return Colgado(c, NATURAL, 1, largo); });
            Agregar(pruebas, "colgado en casa, Gray", delegate(Cuadro c) { return Colgado(c, GRAY, 1, largo); });
            Agregar(pruebas, "en clase sin parar, natural", delegate(Cuadro c) { return Colgado(c, NATURAL, 2, largo); });
            Agregar(pruebas, "en clase sin parar, Gray", delegate(Cuadro c) { return Colgado(c, GRAY, 2, largo); });
            for (int i = 1; i <= 8; i++) Agregar(pruebas, "a lo loco " + i, delegate(Cuadro c) { return ALoLoco(c, largo * 30); });
        }
        else Escenarios(pruebas);
        if (solo != null) pruebas.RemoveAll(delegate(Prueba p) { return !Array.Exists(solo.Split('+'), delegate(string s) { return p.nombre.IndexOf(s, StringComparison.OrdinalIgnoreCase) >= 0; }); });

        // Son casi dos minutos de Nano simulado: van a la par de los escenarios.
        List<string> delMotor = new List<string>();
        int malasDelMotor = 0;
        Thread hilo = new Thread(delegate() { if (giro != null) malasDelMotor = ProbarMotor(giro, delMotor); });
        hilo.Start();

        Stopwatch reloj = Stopwatch.StartNew();
        CorrerTodas(pruebas);
        int malas = Informar(pruebas, reloj.Elapsed.TotalSeconds);
        hilo.Join();
        malas += malasDelMotor;
        foreach (string l in delMotor) Console.WriteLine(l);
        if (sensor != null) malas += ProbarSensor(sensor);
        if (luces != null) malas += ProbarLuces(luces);
        return malas == 0 ? 0 : 1;
    }

    static void Escenarios(List<Prueba> pruebas)
    {
        Agregar(pruebas, "en casa, natural", delegate(Cuadro c) { return EnCasa(c, NATURAL); });
        Agregar(pruebas, "en casa, Gray", delegate(Cuadro c) { return EnCasa(c, GRAY); });
        Agregar(pruebas, "en clase, natural", delegate(Cuadro c) { return EnClase(c, NATURAL, 30, 32); });
        Agregar(pruebas, "en clase, Gray", delegate(Cuadro c) { return EnClase(c, GRAY, 30, 32); });
        Agregar(pruebas, "natural a 8 rpm", delegate(Cuadro c) { return EnClase(c, NATURAL, 80, 20); });
        Agregar(pruebas, "Gray a 8 rpm", delegate(Cuadro c) { return EnClase(c, GRAY, 80, 20); });
        Agregar(pruebas, "brazo y cambio de disco", Brazo);
        Agregar(pruebas, "encender con el brazo levantado", EncenderSinBrazo);
        Agregar(pruebas, "levantar y bajar rápido, Gray", BrazoRapido);
        Agregar(pruebas, "brazo antes del cero, natural", delegate(Cuadro c) { return OscuroSinCero(c, NATURAL); });
        Agregar(pruebas, "brazo antes del cero, Gray", delegate(Cuadro c) { return OscuroSinCero(c, GRAY); });
        Agregar(pruebas, "órdenes de la compu", Ordenes);
        Agregar(pruebas, "órdenes sin parar a 8 rpm", OrdenesSinParar);
        Agregar(pruebas, "pulsadores", Pulsadores);
        Agregar(pruebas, "cámara lenta, natural", delegate(Cuadro c) { return CamaraLenta(c, NATURAL); });
        Agregar(pruebas, "cámara lenta, Gray", delegate(Cuadro c) { return CamaraLenta(c, GRAY); });
        Agregar(pruebas, "parar en el centro, natural", delegate(Cuadro c) { return Centro(c, NATURAL); });
        Agregar(pruebas, "parar en el centro, Gray", delegate(Cuadro c) { return Centro(c, GRAY); });
        Agregar(pruebas, "pulsador código, natural", delegate(Cuadro c) { return Codigo(c, NATURAL); });
        Agregar(pruebas, "pulsador código, Gray", delegate(Cuadro c) { return Codigo(c, GRAY); });
        Agregar(pruebas, "el rojo de los saltos", Rojo);
        Agregar(pruebas, "luces y pulsadores, mismos pines", PinesCompartidos);
        Agregar(pruebas, "cola llena", Desborde);
        Agregar(pruebas, "pantalla suelta o en corto", SinPantalla);
        Agregar(pruebas, "la pantalla se apaga sola", Descanso);
        Agregar(pruebas, "pilas bajas", Pilas);
        Agregar(pruebas, "los dos pulsadores juntos", Juntos);
        Agregar(pruebas, "apagar y prender, natural", delegate(Cuadro c) { return ApagarYPrender(c, NATURAL); });
        Agregar(pruebas, "apagar y prender, Gray", delegate(Cuadro c) { return ApagarYPrender(c, GRAY); });
        Agregar(pruebas, "apagado difícil, natural", delegate(Cuadro c) { return ApagadoDificil(c, NATURAL); });
        Agregar(pruebas, "apagado difícil, Gray", delegate(Cuadro c) { return ApagadoDificil(c, GRAY); });
        Agregar(pruebas, "apagado y la compu", ApagadoYLaCompu);
        Agregar(pruebas, "meses encendido, natural", delegate(Cuadro c) { return MuchoTiempo(c, NATURAL); });
        Agregar(pruebas, "meses encendido, Gray", delegate(Cuadro c) { return MuchoTiempo(c, GRAY); });
        Agregar(pruebas, "gira al revés, natural", delegate(Cuadro c) { return AlReves(c, NATURAL); });
        Agregar(pruebas, "gira al revés, Gray", delegate(Cuadro c) { return AlReves(c, GRAY); });
        Agregar(pruebas, "sensor de afuera muerto", delegate(Cuadro c) { return SensorMuerto(c, 0); });
        Agregar(pruebas, "sensor de adentro muerto", delegate(Cuadro c) { return SensorMuerto(c, 7); });
        Agregar(pruebas, "velocidad de la pantalla", PantallaPareja);
        for (int i = 1; i <= 4; i++) Agregar(pruebas, "a lo loco " + i, delegate(Cuadro c) { return ALoLoco(c, 25); });
    }

    static void CorrerTodas(List<Prueba> pruebas)
    {
        int proxima = 0;
        Thread[] hilos = new Thread[Math.Max(1, Math.Min(pruebas.Count, Environment.ProcessorCount - 1))];
        for (int h = 0; h < hilos.Length; h++)
        {
            hilos[h] = new Thread(delegate()
            {
                while (true)
                {
                    int i = Interlocked.Increment(ref proxima) - 1;
                    if (i >= pruebas.Count) return;
                    Correr(pruebas[i]);
                }
            });
            hilos[h].Priority = ThreadPriority.BelowNormal;
            hilos[h].Start();
        }
        foreach (Thread h in hilos) h.Join();
    }

    static void Agregar(List<Prueba> lista, string nombre, Escenario hacer)
    {
        Prueba p = new Prueba(); p.nombre = nombre; p.hacer = hacer;
        p.semilla = 1000 * (azar + 1) + lista.Count;
        lista.Add(p);
    }

    static void Correr(Prueba p)
    {
        Cuadro c = p.cuadro = new Cuadro(hex, p.semilla);
        c.sentidoDelMotor = motor;
        c.resistencias = resistencias;
        try
        {
            c.Correr(3); c.nano.medirCerradas = true;
            p.detalle = p.hacer(c);
            Revision.Revisar(c, p.nombre == "cola llena");
            Exigir(c, c.ResistenciasDelNano == (resistencias ? 0 : 0xFF) && (c.nano.mem[0x2B] & 3) == 0, "las resistencias internas no son las que tienen que ser");
        }
        catch (Exception e) { c.Falla("se cortó: " + e.Message + " (instrucción 0x" + (2 * c.nano.pc).ToString("X") + ")"); }
        p.segundos = c.nano.ciclo / 16e6;
    }

    static int Informar(List<Prueba> pruebas, double reloj)
    {
        int malas = 0, spMinimo = 0x900;
        double simulado = 0;
        long isrMaximo = 0, isrTotal = 0, isrVeces = 0, demora = 0, cerradas = 0;
        foreach (Prueba p in pruebas)
        {
            bool bien = p.cuadro.fallas.Count == 0;
            if (!bien) malas++;
            Console.WriteLine("{0}  {1,-32} {2}", bien ? "bien " : "FALLA", p.nombre, p.detalle);
            for (int i = 0; i < p.cuadro.fallas.Count; i++)
            {
                if (i == 6) { Console.WriteLine("         ... y " + (p.cuadro.fallas.Count - i) + " más"); break; }
                Console.WriteLine("         " + p.cuadro.fallas[i]);
            }
            if (!bien && carpetaVer != null) GuardarRegistro(p);
            simulado += p.segundos;
            Avr n = p.cuadro.nano;
            spMinimo = Math.Min(spMinimo, n.spMinimo);
            isrMaximo = Math.Max(isrMaximo, n.isr[12].maximo); isrTotal += n.isr[12].total; isrVeces += n.isr[12].veces;
            demora = Math.Max(demora, n.isr[12].demoraMaxima); cerradas = Math.Max(cerradas, n.sinInterrupcionesMaximo);
        }
        Console.WriteLine();
        int tope = new Avr2(hex).PeorCaso(12);
        Console.WriteLine("Interrupción de los sensores y el motor: {0:0.0} us de promedio, {1:0.0} la más larga que se vio y {2:0.0} de tope. Hay 250.",
            isrTotal / (double)isrVeces / 16, isrMaximo / 16.0, tope / 16.0);
        Console.WriteLine("Demora más larga en entrar: {0:0.0} us. Rato más largo con las interrupciones frenadas: {1:0.0} us.", demora / 16.0, cerradas / 16.0);
        int libres = spMinimo - Variable("__bss_end");
        Console.WriteLine("Memoria: la pila llegó a usar {0} bytes y quedaron {1} sin tocar.", 0x8FF - spMinimo, libres);
        Console.WriteLine("{0} escenarios, {1:0} segundos de cuadro en {2:0} de reloj. {3}", pruebas.Count, simulado, reloj, malas == 0 ? "TODO BIEN" : malas + " CON FALLAS");
        return malas;
    }

    // Para buscar qué pasó: todo lo que salió por el puerto serie, con la hora.
    static void GuardarRegistro(Prueba p)
    {
        StringBuilder s = new StringBuilder();
        List<Linea> todo = new List<Linea>(p.cuadro.lineas);
        todo.AddRange(p.cuadro.notas);
        todo.Sort(delegate(Linea a, Linea b) { return a.ciclo.CompareTo(b.ciclo); });
        foreach (Linea l in todo) s.AppendFormat(CultureInfo.InvariantCulture, "{0,10:0.0}  {1}\r\n", l.ciclo / 16000.0, l.texto);
        File.WriteAllText(Path.Combine(carpetaVer, "falla " + p.nombre + ".txt"), s.ToString());
    }

    sealed class Avr2
    {
        readonly Avr nano = new Avr();
        public Avr2(string archivo) { nano.CargarHex(archivo); }
        public int PeorCaso(int vector) { return nano.PeorCasoDelVector(vector); }
    }
}
