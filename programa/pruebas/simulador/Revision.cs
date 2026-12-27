// LO QUE TIENE QUE CUMPLIRSE SIEMPRE
//
// Mira todo lo que el Nano mandó por el puerto serie y lo compara con el acuerdo
// técnico, con las cuentas hechas aparte y con lo que pasó de verdad delante de
// los sensores.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text.RegularExpressions;

public sealed class Estado
{
    public long ciclo;
    public int modo, rpm, disco, brazo, raw, pos, real, err;
    public long saltos, vueltas;
}

public static class Revision
{
    public static readonly Regex FORMATO = new Regex(
        @"^(H,1,1,\d{5},8" +
        @"|E,\d{1,10},-?\d{1,10},\d{1,3}" +
        @"|S,[0-3],\d{1,2},[0-2],[01],\d{1,3},(-1|\d{1,3}),(-1|\d{1,3}),(0|-?[1-9]\d{0,2}),\d+,\d+" +
        @"|Z,-?\d{1,10},\d{5}" +
        @"|P,\d+" +
        @"|V,[01]" +
        @"|[KX],[ -~]+)$");

    public static long[] Numeros(string texto)
    {
        string[] partes = texto.Split(',');
        long[] n = new long[partes.Length - 1];
        for (int i = 0; i < n.Length; i++) n[i] = long.Parse(partes[i + 1], CultureInfo.InvariantCulture);
        return n;
    }

    public static Estado LeerEstado(Linea l)
    {
        long[] n = Numeros(l.texto);
        Estado e = new Estado();
        e.ciclo = l.ciclo;
        e.modo = (int)n[0]; e.rpm = (int)n[1]; e.disco = (int)n[2]; e.brazo = (int)n[3]; e.raw = (int)n[4];
        e.pos = (int)n[5]; e.real = (int)n[6]; e.err = (int)n[7]; e.saltos = n[8]; e.vueltas = n[9];
        return e;
    }

    // Las cuentas del acuerdo, escritas de otra manera que en el Nano.
    public static int Decodificar(int raw, int disco)
    {
        if (disco == 0) return -1;
        if (disco == 1) return raw;
        for (int n = 0; n < 256; n++) if ((n ^ n / 2) == raw) return n;
        return -1;
    }
    public static int Corta(int d) { d = (d % 256 + 256) % 256; return d > 127 ? d - 256 : d; }
    public static bool EsSalto(int antes, int ahora, int disco)
    {
        int d = Corta(Decodificar(ahora, disco) - Decodificar(antes, disco));
        return d != 0 && Math.Abs(d) != 1;
    }

    public static void Revisar(Cuadro c, bool hayHuecos)
    {
        if (c.lineas.Count == 0) { c.Falla("no mandó nada"); return; }
        if (!c.lineas[0].texto.StartsWith("H,")) c.Falla("lo primero no fue H");

        Estado antes = null;
        int saltosEntreEstados = 0, rawE = -1, anteriorE = -1;
        long tE = -1, mpE = 0, vista = 0;
        bool trasSaludo = false;                  // la línea anterior fue H
        bool cuentaClara = false;                 // se puede comparar con el S anterior
        foreach (Linea l in c.lineas)
        {
            string cuando = string.Format(CultureInfo.InvariantCulture, " (a los {0:0.0} ms: {1})", l.ciclo / 16000.0, l.texto);
            if (!FORMATO.IsMatch(l.texto)) { c.Falla("mensaje fuera del acuerdo" + cuando); continue; }
            switch (l.texto[0])
            {
                case 'E':
                    {
                        long[] n = Numeros(l.texto);
                        if (n[0] % 250 != 0 && !c.tiempoCorrido) c.Falla("t no es múltiplo de 250" + cuando);
                        if (n[2] > 255) c.Falla("raw mayor que 255" + cuando);
                        if (n[2] == rawE && !hayHuecos) c.Falla("repitió la lectura anterior" + cuando);
                        long paso = (n[0] - tE + 4294967296L) % 4294967296L;
                        if (tE >= 0 && (paso == 0 || paso > 3000000000L) && !(c.tiempoCorrido && tE == 0)) c.Falla("el tiempo no avanza" + cuando);
                        anteriorE = rawE; rawE = (int)n[2]; tE = n[0]; mpE = n[1];
                        if (antes != null && antes.disco != 0 && anteriorE >= 0 && EsSalto(anteriorE, rawE, antes.disco)) saltosEntreEstados++;
                        break;
                    }
                case 'Z':
                    {
                        long[] n = Numeros(l.texto);
                        if ((rawE & 0x80) != 0) c.Falla("Z con el bit 7 en 1" + cuando);
                        if ((int)(n[0] - mpE) > 8) c.Falla("Z de un lugar al que no llegó" + cuando);
                        if (Math.Abs(n[1] - 40757.7) > 60) c.Falla("medida de la vuelta muy corrida" + cuando);
                        break;
                    }
                case 'V':
                    if (Numeros(l.texto)[0] == vista && !trasSaludo) c.Falla("V sin que cambie nada" + cuando);
                    vista = Numeros(l.texto)[0];
                    break;
                case 'P': cuentaClara = false; break;
                case 'K': if (l.texto == "K,C" || l.texto.StartsWith("K,D")) cuentaClara = false; break;
                case 'S':
                    {
                        Estado e = LeerEstado(l);
                        if (e.raw != rawE && rawE >= 0) c.Falla("S con una lectura que no es la última E" + cuando);
                        if (e.pos != Decodificar(e.raw, e.disco)) c.Falla("pos no corresponde a raw" + cuando);
                        if (e.err != (e.pos < 0 || e.real < 0 ? 0 : Corta(e.pos - e.real))) c.Falla("err no es pos - real" + cuando);
                        if (e.modo == 0 && e.rpm != 0) c.Falla("en pausa tiene velocidad" + cuando);
                        if (antes != null)
                        {
                            double ms = (e.ciclo - antes.ciclo) / 16000.0;
                            if (ms > c.sinEstadoMs && !hayHuecos) c.Falla("pasaron " + (int)ms + " ms sin S" + cuando);
                            // Si apretaron B más de un segundo o la cuenta bajó, volvió a cero en el medio.
                            foreach (long z in c.puestasEnCero) if (z > antes.ciclo - 16000 * 100 && z < e.ciclo + 16000 * 10) cuentaClara = false;
                            bool sigue = cuentaClara && antes.disco == e.disco && e.disco != 0 && antes.brazo == 0 && e.brazo == 0 && e.saltos >= antes.saltos;
                            if (sigue && e.saltos - antes.saltos != saltosEntreEstados)
                                c.Falla("contó " + (e.saltos - antes.saltos) + " saltos y fueron " + saltosEntreEstados + cuando);
                        }
                        antes = e; saltosEntreEstados = 0; cuentaClara = true;
                        break;
                    }
            }
            trasSaludo = l.texto[0] == 'H';
        }

        if (c.nano.rxPerdidos > 0) c.Falla("se perdieron letras de la compu: " + c.nano.rxPerdidos);
        if (c.nano.isr[12].perdidas > 0) c.Falla("se perdieron muestras: " + c.nano.isr[12].perdidas);
        if (c.nano.isr[17].perdidas > 0) c.Falla("se atrasó el reloj de millis(): " + c.nano.isr[17].perdidas);
        if (c.consumoMaximo > 75) c.Falla("las luces llegaron a " + (int)c.consumoMaximo + " mA");
        if (c.envioMaximoUs > 250) c.Falla("mandar las luces tardó " + (int)c.envioMaximoUs + " us");
    }

    // Compara cada E con lo que de verdad pasó delante de los sensores. Todo lo
    // que dura más que una muestra tiene que estar, y nada tiene que sobrar.
    public static string ContraLaVerdad(Cuadro c, long desplazamiento)
    {
        List<long> t = new List<long>(); List<int> raw = new List<int>();
        foreach (Linea l in c.lineas)
        {
            if (l.texto[0] != 'E') continue;
            long[] n = Numeros(l.texto);
            t.Add(c.nano.inicioTimer1 + n[0] * 16 - desplazamiento); raw.Add((int)n[2]);
        }
        const long TOLERANCIA = 16 * 330;         // una muestra, más lo que demora en entrar
        int e = 0, faltan = 0, cortas = 0, vistas = 0;
        double demora = 0;
        long hasta = t.Count > 0 ? t[t.Count - 1] : 0;
        for (int i = 1; i < c.verdad.Count - 1; i++)
        {
            Vista v = c.verdad[i];
            if (v.ciclo < c.nano.inicioTimer1 + 8000 || v.ciclo > hasta - TOLERANCIA) continue;
            long dura = c.verdad[i + 1].ciclo - v.ciclo;
            while (e < t.Count && t[e] < v.ciclo - 1600) e++;
            bool esta = false;
            for (int k = e; k < t.Count && t[k] <= v.ciclo + 2 * TOLERANCIA; k++)
                if (raw[k] == v.lectura) { esta = true; demora = Math.Max(demora, (t[k] - v.ciclo) / 16.0); break; }
            if (esta) vistas++;
            else if (dura >= TOLERANCIA) { faltan++; c.Falla("no avisó la lectura " + v.lectura + ", que duró " + dura / 16 + " us"); }
            else cortas++;
        }
        int sobran = 0, w = 0;
        for (int k = 1; k < t.Count; k++)
        {
            while (w + 1 < c.verdad.Count && c.verdad[w + 1].ciclo < t[k] - 3200) w++;
            bool existio = false;
            for (int j = w; j < c.verdad.Count && c.verdad[j].ciclo <= t[k] + 3200; j++) if (c.verdad[j].lectura == raw[k]) { existio = true; break; }
            if (!existio) { sobran++; c.Falla("avisó una lectura que no existió: " + raw[k]); }
        }
        return string.Format("{0} lecturas vistas, {1} faltan, {2} sobran, {3} duraron menos que una muestra", vistas, faltan, sobran, cortas);
    }
}
