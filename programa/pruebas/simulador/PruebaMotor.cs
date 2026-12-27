// EL PROGRAMA prueba_motor
//
// Un motor en A0 a A3 y una alimentación que baja cuando el motor gasta. Mira qué
// contesta con un cable bueno, con uno malo y con un motor que casi no gasta. En la
// primera corrida, la entera, cuenta los pasos de cada vuelta.

using System;
using System.Collections.Generic;
using System.Text;

public static partial class Pruebas
{
    static int ProbarMotor(string programa, List<string> informe)
    {
        int[] orden = { 8, 12, 4, 6, 2, 3, 1, 9 };                   // del acuerdo técnico
        int[] rpm = { 3, 3, 5, 8, 10, 12 };
        object[][] casos = {
            // qué es, ohms del puerto y del cable, amperes por bobina, qué tiene que decir
            new object[] { "puerto y cable buenos", 0.7, 0.165, "BIEN" },
            new object[] { "cable malo", 2.5, 0.165, "JUSTO" },
            new object[] { "motor de 12 V", 0.7, 0.02, "CASI NO GASTA" },
            new object[] { "plaquita sin los 5 V", 0.7, 0.0, "CASI NO GASTA" },
        };
        int malas = 0;
        foreach (object[] caso in casos)
        {
            bool entera = caso == casos[0];
            double ohms = (double)caso[1], amperes = (double)caso[2];
            Random ruido = new Random(1);
            Avr nano = new Avr();
            nano.CargarHex(programa);
            List<string> lineas = new List<string>();
            StringBuilder renglon = new StringBuilder();
            int patron = 0, indice = -1;
            string mal = null;
            // Por vuelta: cuánto avanzó, cuántas bobinas juntas, el paso más corto y el tiempo con corriente.
            List<long> avance = new List<long>(), desde = new List<long>(), hasta = new List<long>(), prendido = new List<long>();
            List<int> juntas = new List<int>();
            List<double> corto = new List<double>();
            long ultimo = 0, prendio = 0;
            nano.cambioDePuerto = delegate(int puerto, byte antes, byte ahora)
            {
                if (puerto != 1 || (ahora & 15) == patron) return;
                if (patron != 0 && avance.Count > 0) prendido[avance.Count - 1] += nano.ciclo - prendio;
                patron = ahora & 15; prendio = nano.ciclo;
                if (patron == 0) return;
                int nuevo = Array.IndexOf(orden, patron);
                if (nuevo < 0) { mal = "bobinas en un orden que no existe"; return; }
                int d = indice < 0 ? 0 : (nuevo - indice + 12) % 8 - 4, cuantos = Math.Abs(d);
                indice = nuevo;
                if (d == 0) return;
                if (cuantos != 1 && !(cuantos == 2 && nuevo % 2 == 0)) mal = "se salteó pasos: " + d;
                double us = (nano.ciclo - ultimo) / 16.0 / cuantos;
                ultimo = nano.ciclo;
                if (us > 1000000 || avance.Count == 0)               // empieza otra vuelta
                { avance.Add(0); desde.Add(nano.ciclo); hasta.Add(0); prendido.Add(0); juntas.Add(0); corto.Add(1e9); }
                else corto[corto.Count - 1] = Math.Min(corto[corto.Count - 1], us);
                int v = avance.Count - 1;
                avance[v] += d; hasta[v] = nano.ciclo; juntas[v] = Math.Max(juntas[v], nuevo % 2 + 1);
            };
            nano.valorAnalogico = delegate(int canal)
            {
                int bobinas = 0;
                for (int b = 0; b < 4; b++) bobinas += patron >> b & 1;
                double voltios = 5 - ohms * (0.05 + bobinas * amperes);
                return canal == 14 ? (int)(1.1 * 1024 / voltios + ruido.NextDouble()) : 1023;
            };
            nano.salioByte = delegate(byte b, long ciclo)
            {
                if (b == '\n') { lineas.Add(Encoding.UTF8.GetString(Encoding.GetEncoding(28591).GetBytes(renglon.ToString())).TrimEnd('\r')); renglon.Length = 0; }
                else renglon.Append((char)b);
            };

            double tope = entera ? 120 : 3;
            while (nano.ciclo < tope * 16e6 && !(lineas.Count > 0 && lineas[lineas.Count - 1].Contains("SENTIDO_DE_GIRO"))) nano.Correr(nano.ciclo + 16000L * 100);
            if (!lineas.Exists(delegate(string l) { return l.StartsWith("   " + caso[3] + ":"); })) mal = "esperaba " + caso[3];
            if (entera && mal == null)
            {
                nano.Correr(nano.ciclo + 16000L * 1000);
                // Lo primero que mueve es de la medición de los 5 V: un medio paso solo.
                if (avance.Count > 0 && avance[0] == 1) { avance.RemoveAt(0); juntas.RemoveAt(0); corto.RemoveAt(0); desde.RemoveAt(0); hasta.RemoveAt(0); prendido.RemoveAt(0); }
                if (avance.Count != rpm.Length) mal = "dio " + avance.Count + " vueltas";
                else if (patron != 0) mal = "terminó con el motor prendido";
                else for (int v = 0; v < rpm.Length; v++)
                {
                    double nominal = 60e6 / rpm[v] / 4076, parte = prendido[v] / (double)(hasta[v] - desde[v]);
                    if (Math.Abs(avance[v] - 4076) > 1) mal = "la vuelta " + (v + 1) + " fue de " + avance[v] + " medios pasos";
                    if (juntas[v] != (v == 0 ? 2 : 1)) mal = "la vuelta " + (v + 1) + " prendió " + juntas[v] + " bobinas a la vez";
                    if (corto[v] < nominal * 0.97 || corto[v] > nominal * 1.03) mal = "a " + rpm[v] + " rpm el paso más corto dura " + corto[v] + " us, no " + nominal;
                    if (v == 0 ? parte > 0.9 : parte < 0.99) mal = "la vuelta " + (v + 1) + " tuvo corriente el " + (int)(100 * parte) + " % del tiempo";
                }
            }
            if (mal != null) { malas++; informe.Add("FALLA  prueba_motor, " + caso[0] + ": " + mal); }
            if (entera && carpetaVer != null) System.IO.File.WriteAllLines(System.IO.Path.Combine(carpetaVer, "prueba_motor.txt"), lineas.ToArray());
        }
        if (malas == 0) informe.Add("bien   prueba_motor                     los tres veredictos y seis vueltas justas, de 3 a 12 rpm");
        return malas;
    }
}
