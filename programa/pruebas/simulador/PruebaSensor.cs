// EL PROGRAMA prueba_sensor
//
// Un LED en el pin 8 y un sensor en A0. Le pone delante cada situación que puede
// encontrar el usuario y mira qué contesta.

using System;
using System.Collections.Generic;
using System.Text;

public static partial class Pruebas
{
    static int ProbarSensor(string programa)
    {
        Avr nano = new Avr();
        nano.CargarHex(programa);
        bool led = false;
        double conLuz = 0, sinLuz = 0;                    // voltaje con el LED prendido y apagado
        List<string> lineas = new List<string>();
        StringBuilder renglon = new StringBuilder();
        nano.cambioDePuerto = delegate(int puerto, byte antes, byte ahora) { if (puerto == 0) led = (ahora & 1) != 0; };
        nano.valorAnalogico = delegate(int canal) { return canal == 0 ? (int)((led ? conLuz : sinLuz) * 1023 / 5) : 1023; };
        nano.salioByte = delegate(byte b, long ciclo)
        {
            if (b == '\n') { lineas.Add(Encoding.UTF8.GetString(Encoding.GetEncoding(28591).GetBytes(renglon.ToString())).TrimEnd('\r')); renglon.Length = 0; }
            else renglon.Append((char)b);
        };

        object[][] casos = {
            new object[] { "bien alineado", 0.3, 4.9, "BIEN" },
            new object[] { "tapado con el disco", 4.8, 4.9, "TAPADO" },
            new object[] { "corrido, o con las patas al revés", 2.5, 4.9, "POCA LUZ" },
            new object[] { "lámpara cerca", 0.4, 3.0, "DUDOSO" },
            new object[] { "al sol, o en corto", 0.2, 0.2, "MAL" },
        };
        int malas = 0;
        nano.Correr(16000 * 50);
        foreach (object[] caso in casos)
        {
            conLuz = (double)caso[1]; sinLuz = (double)caso[2];
            nano.Correr(nano.ciclo + 16000L * 800);
            int desde = lineas.Count;
            nano.Correr(nano.ciclo + 16000L * 900);
            bool bien = false;
            // Que las patas pueden estar al revés lo dice solo cuando no le llega la luz.
            bool alReves = conLuz > 1 && sinLuz > 4;
            for (int i = desde; i < lineas.Count; i++) if (lineas[i].Contains("V   " + caso[3]) && lineas[i].Contains("patas al revés") == alReves) bien = true;
            if (!bien) { malas++; Console.WriteLine("FALLA  prueba_sensor, " + caso[0] + ": esperaba " + caso[3]); }
        }
        int completa = 0;
        foreach (string l in lineas) if (l.Contains("PRUEBA COMPLETA")) completa++;
        if (completa != 1) { malas++; Console.WriteLine("FALLA  prueba_sensor dijo PRUEBA COMPLETA " + completa + " veces"); }
        if (malas == 0) Console.WriteLine("bien   prueba_sensor                    los cinco veredictos y el aviso de prueba completa");
        if (carpetaVer != null) System.IO.File.WriteAllLines(System.IO.Path.Combine(carpetaVer, "prueba_sensor.txt"), lineas.ToArray());
        return malas;
    }
}
