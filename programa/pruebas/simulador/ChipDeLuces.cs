// EL CHIP DE LAS LUCES
//
// Un MAX7219, según su hoja de datos: cada vez que sube el reloj anota el bit que hay en
// los datos, y cuando sube la carga usa los últimos dieciséis. Cada luz tiene un LED
// blanco y uno rojo, soldados como dice placas/partes/circuito.py.

using System;

public sealed class ChipDeLuces
{
    public readonly byte[] registro = new byte[16];
    public Action<string> falla = delegate { };
    public Action<int> cargo = delegate { };           // qué registro acaba de cambiar

    int corredor, relojes;
    bool reloj = true, carga;

    public void Mirar(bool nuevoReloj, bool datos, bool nuevaCarga)
    {
        if (nuevoReloj && !reloj)
        {
            corredor = (corredor << 1 | (datos ? 1 : 0)) & 0xFFFF;
            relojes++;
        }
        reloj = nuevoReloj;
        if (nuevaCarga && !carga) Cargar();
        carga = nuevaCarga;
    }

    void Cargar()
    {
        int cual = corredor >> 8 & 15;
        if (relojes < 16) falla("las luces recibieron " + relojes + " bits en vez de 16");
        if (Array.IndexOf(new int[] { 1, 2, 9, 10, 11, 12, 15 }, cual) < 0) falla("las luces recibieron un registro que no se usa: " + cual);
        relojes = 0;
        registro[cual] = (byte)(corredor & 255);
        cargo(cual);
    }

    // Qué bit de los datos prende la luz 0, la 1 ... la 7.
    static readonly int[] SOLDADA = { 3, 7, 2, 4, 0, 5, 1, 6 };

    byte Color(int cual)
    {
        if ((registro[12] & 1) == 0) return 0;         // dormido
        if ((registro[15] & 1) != 0) return 0xFF;      // prueba: todo prendido
        if ((registro[11] & 7) < cual - 1) return 0;   // a ese color no le da turno
        int v = registro[cual], r = 0;
        if ((registro[9] >> cual - 1 & 1) != 0) v = 0x5A;       // lo tomaría como un número
        for (int i = 0; i < 8; i++) r |= (v >> SOLDADA[i] & 1) << i;
        return (byte)r;
    }

    // Las que están prendidas, con el bit 0 en la luz 0, y qué parte del tiempo.
    public byte Rojas { get { return Color(1); } }
    public byte Blancas { get { return Color(2); } }
    public double Nivel { get { return (2 * (registro[10] & 15) + 1) / 32.0; } }

    // En miliamperes, con el chip incluido: cada LED lleva hasta 17 mA, un turno sí y uno no.
    public double Consumo
    {
        get
        {
            double mA = 8;
            for (int i = 0; i < 8; i++) mA += ((Blancas >> i & 1) + (Rojas >> i & 1)) * 17 * Nivel / 2;
            return mA;
        }
    }
}
