// EL PROGRAMA prueba_luces
//
// La plaquita de las luces sola, en los pines 10, 11 y 12. Mira que en cada momento esté
// prendido justo lo que dice el Monitor Serie, y que pase por los 16 LED en orden.

using System;
using System.Collections.Generic;
using System.Text;

public static partial class Pruebas
{
    static int ProbarLuces(string programa)
    {
        Avr nano = new Avr();
        nano.CargarHex(programa);
        ChipDeLuces chip = new ChipDeLuces();
        List<string> lineas = new List<string>(), vistas = new List<string>();
        StringBuilder renglon = new StringBuilder();
        string mal = null;
        double consumo = 0;
        chip.falla = delegate(string que) { mal = que; };
        chip.cargo = delegate { consumo = Math.Max(consumo, chip.Consumo); };
        nano.cambioDePuerto = delegate(int puerto, byte antes, byte ahora) { if (puerto == 0) chip.Mirar((ahora & 16) != 0, (ahora & 8) != 0, (ahora & 4) != 0); };
        nano.salioByte = delegate(byte b, long ciclo)
        {
            if (b == '\n') { lineas.Add(Encoding.UTF8.GetString(Encoding.GetEncoding(28591).GetBytes(renglon.ToString())).TrimEnd('\r')); renglon.Length = 0; }
            else renglon.Append((char)b);
        };

        // Lo que tiene que decir y mostrar: primero los blancos, después los rojos y al final los ocho juntos.
        List<KeyValuePair<string, int>> esperado = new List<KeyValuePair<string, int>>();
        for (int i = 7; i >= 0; i--) esperado.Add(new KeyValuePair<string, int>("Blanco del " + (1 << i), 1 << i));
        for (int i = 7; i >= 0; i--) esperado.Add(new KeyValuePair<string, int>("Rojo del " + (1 << i), 256 << i));
        esperado.Add(new KeyValuePair<string, int>("Los ocho blancos", 0x00FF));
        esperado.Add(new KeyValuePair<string, int>("Los ocho rojos", 0xFF00));

        for (int i = 0; i < 700 && mal == null; i++)        // 35 segundos: dos vueltas y un poco más
        {
            nano.Correr(nano.ciclo + 16000L * 50);
            string dice = lineas.Count == 0 ? "" : lineas[lineas.Count - 1];
            int muestra = chip.Blancas | chip.Rojas << 8, cual = esperado.FindIndex(delegate(KeyValuePair<string, int> e) { return e.Key == dice; });
            if (cual < 0) continue;
            if (esperado[cual].Value != muestra) mal = "dice \"" + dice + "\" y están prendidas " + Convert.ToString(muestra, 2).PadLeft(16, '0');
            if (vistas.Count == 0 || vistas[vistas.Count - 1] != dice) vistas.Add(dice);
        }
        for (int i = 0; i < vistas.Count && mal == null; i++) if (vistas[i] != esperado[i % 18].Key) mal = "después de " + (i == 0 ? "empezar" : vistas[i - 1]) + " siguió con " + vistas[i];
        if (mal == null && vistas.Count < 36) mal = "en 35 segundos mostró " + vistas.Count + " pasos";
        if (mal == null && consumo > 75) mal = "gasta " + (int)consumo + " mA";
        Console.WriteLine(mal != null ? "FALLA  prueba_luces: " + mal : "bien   prueba_luces                     los 16 LED en orden, y siempre los que dice");
        if (carpetaVer != null) System.IO.File.WriteAllLines(System.IO.Path.Combine(carpetaVer, "prueba_luces.txt"), lineas.ToArray());
        return mal != null ? 1 : 0;
    }
}
