// EL CUADRO SIMULADO
//
// Todo lo que va enchufado al Nano: el motor, el disco con sus ocho pistas, el
// brazo, los pulsadores, las luces y la pantalla. Cada uno se conecta a los
// mismos pines que en el cuadro de verdad (comun/acuerdo-tecnico.md).

using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.Text;

public struct Linea { public long ciclo; public string texto; }
public struct Vista { public long ciclo; public byte lectura; }

public sealed class Cuadro
{
    public const long MS = 16000;                      // ciclos del Nano por milisegundo
    public const double MPV = 4075.7728;               // medios pasos por vuelta de un 28BYJ-48
    public const double POSICION = MPV / 256;

    public readonly Avr nano = new Avr();
    public readonly Oled oled;
    public readonly List<string> fallas = new List<string>();
    public readonly Random azar;
    public double sinEstadoMs = 420;                   // lo más que puede pasar sin un S
    public bool tiempoCorrido;                         // se adelantaron los contadores a mano
    public double voltios = 5;                         // lo que le llega al Nano
    public double referencia = 1.1;                    // la que trae adentro: de 1,0 a 1,2 según cada uno

    public Cuadro(string hex, int semilla)
    {
        azar = new Random(semilla);
        oled = new Oled(this);
        nano.CargarHex(hex);
        nano.nivelExterno = NivelExterno;
        nano.cambioDePuerto = CambioDePuerto;
        nano.salioByte = SalioByte;
        nano.i2cDireccion = oled.Direccion;
        nano.i2cByte = oled.Byte;
        nano.valorAnalogico = delegate(int canal) { return canal == 14 ? Math.Min(1023, (int)(referencia * 1024 / voltios + azar.NextDouble())) : 1023; };
        chip.falla = Falla;
        chip.cargo = CargoRegistro;
    }

    public void Falla(string que)
    {
        if (fallas.Count < 40) fallas.Add(string.Format("{0,8:0.0} ms  {1}", nano.ciclo / (double)MS, que));
    }

    // ---------------------------------------------------------------- el tiempo

    readonly List<KeyValuePair<long, Action>> agenda = new List<KeyValuePair<long, Action>>();

    public void Dentro(double ms, Action accion)
    {
        agenda.Add(new KeyValuePair<long, Action>(nano.ciclo + (long)(ms * MS), accion));
    }

    // Lo que ven los sensores de verdad: se mira cinco veces más seguido que el
    // Nano, y también justo cuando el Nano lee.
    public readonly List<Vista> verdad = new List<Vista>();
    public Action cadaTanto = delegate { };

    byte MirarSensores()
    {
        byte luz = Luz();
        if (verdad.Count == 0 || verdad[verdad.Count - 1].lectura != luz)
        {
            Vista v; v.ciclo = nano.ciclo; v.lectura = luz; verdad.Add(v);
        }
        return luz;
    }

    public void Correr(double ms)
    {
        long fin = nano.ciclo + (long)(ms * MS);
        while (nano.ciclo < fin)
        {
            nano.Correr(Math.Min(fin, nano.ciclo + 800));
            for (int i = 0; i < agenda.Count; i++)
            {
                if (agenda[i].Key > nano.ciclo) continue;
                Action accion = agenda[i].Value;
                agenda.RemoveAt(i--);
                accion();
            }
            MirarSensores();
            cadaTanto();
        }
    }

    // Corre hasta que se cumpla algo. Si no pasa a tiempo, es una falla.
    public bool Esperar(string que, double maximoMs, Func<bool> listo)
    {
        long fin = nano.ciclo + (long)(maximoMs * MS);
        while (!listo())
        {
            if (nano.ciclo >= fin) { Falla("no llegó a tiempo: " + que); return false; }
            Correr(5);
        }
        return true;
    }

    // ---------------------------------------------------------------- el motor

    static readonly int[] SECUENCIA = { 8, 12, 4, 6, 2, 3, 1, 9 };    // del acuerdo técnico
    const double ARRANQUE_MS = 1.0;                    // lo que tarda el rotor en seguir a las bobinas

    int indice = -1;                                   // en qué medio paso quedaron
    long pedido;                                       // medios pasos pedidos en total
    double rotor;
    long cicloRotor;
    bool conCorriente;
    long corrienteDesde;
    public long ultimoPaso;

    public int sentidoDelMotor = 1;                    // -1: con las mismas bobinas gira para el otro lado
    public double juego = 0;                           // de los engranajes, en medios pasos
    double salida;                                     // el eje que lleva el disco

    public long pasos;
    public double entrePasosMinimo = 1e9;              // en milisegundos
    public double corrienteMaxima;                     // el tramo más largo con corriente, en ms
    public long ciclosConCorriente;
    public readonly List<double> entrePasos = new List<double>();
    public bool anotarPasos;
    public int bobinasALaVez;                          // lo más que hubo prendido junto

    void MoverRotor()
    {
        double ms = (nano.ciclo - cicloRotor) / (double)MS;
        cicloRotor = nano.ciclo;
        if (conCorriente) rotor += (pedido - rotor) * (1 - Math.Exp(-ms / ARRANQUE_MS));
        // El disco se mueve cuando los dientes tocan: de un lado o del otro.
        if (salida < rotor) salida = rotor;
        if (salida > rotor + juego) salida = rotor + juego;
    }

    public double Giro { get { MoverRotor(); return rotor * sentidoDelMotor; } }      // crece hacia adelante
    public bool ConCorriente { get { return conCorriente; } }

    void Bobinas(int patron)
    {
        MoverRotor();
        if (patron == 0)
        {
            if (!conCorriente) return;
            conCorriente = false;
            ciclosConCorriente += nano.ciclo - corrienteDesde;
            corrienteMaxima = Math.Max(corrienteMaxima, (nano.ciclo - corrienteDesde) / (double)MS);
            if (Math.Abs(pedido - rotor) > 0.15) Falla("el motor no llegó a completar el paso antes de quedarse sin corriente");
            return;
        }
        int nuevo = Array.IndexOf(SECUENCIA, patron);
        if (nuevo < 0) { Falla("bobinas en un orden que no existe: " + Convert.ToString(patron, 2)); return; }
        bobinasALaVez = Math.Max(bobinasALaVez, nuevo % 2 + 1);
        if (!conCorriente) { conCorriente = true; corrienteDesde = nano.ciclo; }
        if (indice < 0) { indice = nuevo; pedido = nuevo; rotor = salida = nuevo; return; }
        int d = (nuevo - indice + 12) % 8 - 4;
        if (d == 0) return;
        // De una bobina sola a la siguiente es un paso entero, que vale por dos medios.
        int cuantos = Math.Abs(d);
        if (cuantos != 1 && !(cuantos == 2 && nuevo % 2 == 0)) Falla("el motor se salteó pasos: " + d);
        indice = nuevo; pedido += d; pasos += cuantos;
        double entre = (nano.ciclo - ultimoPaso) / (double)MS / cuantos;
        ultimoPaso = nano.ciclo;
        entrePasosMinimo = Math.Min(entrePasosMinimo, entre);
        if (anotarPasos) entrePasos.Add(entre);
        if (Math.Abs(pedido - rotor) > cuantos + 1) Falla("el motor quedó atrasado");
    }

    // ---------------------------------------------------------------- el disco

    public bool gray;
    double cero;                                       // dónde está la posición 0
    public readonly double[] corrimiento = new double[8];    // cada pista, en posiciones
    public readonly double[] ancho = new double[8];          // ranura más ancha o más angosta

    // Pone un disco con la posición indicada delante de los sensores.
    public void PonerDisco(bool esGray, double posicion)
    {
        MoverRotor();
        gray = esGray;
        cero = salida * sentidoDelMotor - posicion * POSICION;
    }

    // Desprolijidades de armado: cada sensor corrido hasta tantos milímetros, y
    // cada ranura más ancha o angosta. Radios en comun/medidas.json.
    public void Desalinear(double corridoMm, double anchoMm)
    {
        for (int b = 0; b < 8; b++)
        {
            double mmPorPosicion = 2 * Math.PI * (70 - 5 * b) / 256;
            corrimiento[b] = (azar.NextDouble() * 2 - 1) * corridoMm / mmPorPosicion;
            ancho[b] = (azar.NextDouble() * 2 - 1) * anchoMm / 2 / mmPorPosicion;
        }
    }

    public double Posicion
    {
        get
        {
            MoverRotor();
            double p = (salida * sentidoDelMotor - cero) / POSICION % 256;
            return p < 0 ? p + 256 : p;
        }
    }

    // El mejor lugar para parar dentro de una posición: en el medio, entre la pista que
    // cambia más tarde y la que cambia más temprano. Con todo perfecto, 0,5.
    public double DondeConvieneParar
    {
        get { double tarde, temprano; Bordes(out tarde, out temprano); return 0.5 + (tarde + temprano) / 2; }
    }

    // Cuánto se puede alejar de ahí sin que cambie ningún sensor. Con todo perfecto, 0,5.
    public double LugarParaParar
    {
        get { double tarde, temprano; Bordes(out tarde, out temprano); return 0.5 - (tarde - temprano) / 2; }
    }

    void Bordes(out double tarde, out double temprano)
    {
        tarde = -9; temprano = 9;
        for (int b = 0; b < 8; b++)
        {
            tarde = Math.Max(tarde, Math.Abs(ancho[b]) - corrimiento[b]);
            temprano = Math.Min(temprano, -Math.Abs(ancho[b]) - corrimiento[b]);
        }
    }

    bool Codigo(int bit, double p)
    {
        int n = (int)Math.Floor(p) & 255;
        return ((gray ? n ^ n >> 1 : n) >> bit & 1) == 1;
    }

    // ---------------------------------------------------------------- el brazo y los sensores

    readonly bool[] sinLuz = new bool[8];              // el brazo no está delante de esa pista
    readonly bool[] iluminado = new bool[8];           // ya notó que los LED infrarrojos están prendidos
    public bool infrarrojos;
    public long cambioInfrarrojos;                     // cuándo los prendieron o apagaron
    public Func<byte, byte> interferencia = delegate(byte luz) { return luz; };
    public bool resistencias = true;                   // las ocho de 10 k de los sensores están soldadas

    byte Luz()
    {
        double p = Posicion;
        int r = 0;
        for (int b = 0; b < 8; b++)
        {
            if (sinLuz[b] || !iluminado[b]) continue;
            double q = p + corrimiento[b], a = Math.Abs(ancho[b]);
            bool pasa = ancho[b] >= 0 ? Codigo(b, q - a) || Codigo(b, q + a) : Codigo(b, q - a) && Codigo(b, q + a);
            if (pasa) r |= 1 << b;
        }
        return interferencia((byte)r);
    }

    // Los sensores no son iguales: cada uno tarda un poquito distinto en notarlo.
    void PrenderInfrarrojos(bool prender)
    {
        infrarrojos = prender;
        cambioInfrarrojos = nano.ciclo;
        for (int b = 0; b < 8; b++)
        {
            int bit = b;
            Dentro(azar.NextDouble() * 0.5, delegate { iluminado[bit] = prender; });
        }
    }

    // Al girar el brazo, cada pista se apaga en un momento distinto.
    public void LevantarBrazo() { MoverBrazo(true); }
    public void BajarBrazo() { MoverBrazo(false); }

    void MoverBrazo(bool arriba)
    {
        for (int b = 0; b < 8; b++)
        {
            int bit = b;
            Dentro(azar.NextDouble() * 120, delegate { sinLuz[bit] = arriba; });
        }
    }

    // ---------------------------------------------------------------- los pulsadores

    readonly bool[] apretado = new bool[2];
    public readonly List<long> puestasEnCero = new List<long>();     // cuándo B cumplió un segundo apretado

    // Aprieta A (0) o B (1). El contacto rebota al apretar y al soltar.
    public void Apretar(int cual, double ms)
    {
        if (cual == 1 && ms > 950) puestasEnCero.Add(nano.ciclo + 1000 * MS);
        Rebotar(cual, 0, true);
        Rebotar(cual, ms, false);
        Dentro(ms + 12, delegate { Contacto(cual, false); });      // si fue muy corto, se mezclan los rebotes
        Correr(ms + 60);
    }

    // Los dos juntos: el segundo llega un poco después, y tampoco los sueltan a la vez.
    public void ApretarLosDos(int primero, double despues, double juntos)
    {
        int suelta = azar.Next(2);
        double final = despues + juntos, otro = final + azar.NextDouble() * 150;
        Rebotar(primero, 0, true);
        Rebotar(1 - primero, despues, true);
        Rebotar(suelta, final, false);
        Rebotar(1 - suelta, otro, false);
        Correr(otro + 60);
    }

    void Rebotar(int cual, double desde, bool final)
    {
        double t = desde;
        for (int i = 0; i < 6; i++)
        {
            bool estado = i % 2 == 0 ? final : !final;
            Dentro(t, delegate { Contacto(cual, estado); });
            t += 0.2 + azar.NextDouble() * 1.5;
        }
        Dentro(t, delegate { Contacto(cual, final); });
    }

    void Contacto(int cual, bool cerrado) { apretado[cual] = cerrado; MirarLineas(); }

    // ---------------------------------------------------------------- los pines

    byte NivelExterno(int puerto)
    {
        if (puerto == 1) return 0xFF;
        int oscuro = ~MirarSensores() & 0xFF;          // con luz, el pin queda en 0
        // Un pin sin ninguna resistencia queda en el aire. Acá, en 0.
        if (!resistencias) oscuro &= ResistenciasDelNano;
        if (puerto == 2) return (byte)(oscuro << 2 | 3);
        // Los pulsadores, en D11 y D12. Sueltos, solo los sostiene la resistencia de adentro.
        int b = nano.mem[0x25];
        return (byte)(0xE4 | oscuro >> 6 | (apretado[0] ? 0 : b & 8) | (apretado[1] ? 0 : b & 16));
    }

    // Qué sensores tienen prendida la resistencia de adentro del Nano.
    public int ResistenciasDelNano { get { return (nano.mem[0x2B] >> 2 | nano.mem[0x25] << 6) & 0xFF; } }

    void CambioDePuerto(int puerto, byte antes, byte ahora)
    {
        if (puerto == 1) { if (((antes ^ ahora) & 15) != 0) Bobinas(ahora & 15); return; }
        if (puerto != 0) return;
        if (((antes ^ ahora) & 0x20) != 0) PrenderInfrarrojos((ahora & 0x20) != 0);
        MirarLineas();
    }

    // ---------------------------------------------------------------- las luces
    //
    // La carga va en D10, los datos en D11 y el reloj en D12. Los dos últimos son también los
    // de los pulsadores: apretarlos le mete bits de más al chip.

    readonly ChipDeLuces chip = new ChipDeLuces();
    long empezoEnvio;
    bool desordenadas;                                 // recibió un chispazo y el programa todavía no lo arregló
    public int envios;                                 // cuántas veces se mandaron
    public double envioMaximoUs;                       // lo que tarda el envío entero
    public double consumoMaximo;                       // en miliamperes

    // Cómo está cada línea: la maneja el Nano, la baja un pulsador o la sostiene la resistencia de adentro.
    bool Linea(int bit, bool abajo)
    {
        bool salida = (nano.mem[0x24] >> bit & 1) == 1, alto = (nano.mem[0x25] >> bit & 1) == 1;
        return salida ? alto : alto && !abajo;
    }

    void MirarLineas() { chip.Mirar(Linea(4, apretado[1]), Linea(3, apretado[0]), Linea(2, false)); }

    void CargoRegistro(int cual)
    {
        if (cual == 15) empezoEnvio = nano.ciclo;      // el primero que manda
        if (cual == 12) { envios++; envioMaximoUs = Math.Max(envioMaximoUs, (nano.ciclo - empezoEnvio) / 16.0); desordenadas = false; }
        if (!desordenadas) consumoMaximo = Math.Max(consumoMaximo, chip.Consumo);
    }

    // Un chispazo que le cambia todo al chip: tiene que volver a la normalidad solo.
    public void DesordenarLuces() { azar.NextBytes(chip.registro); desordenadas = true; }

    public byte Rojas { get { return chip.Rojas; } }
    public byte Blancas { get { return chip.Blancas; } }
    public double NivelDeLuces { get { return chip.Nivel; } }

    public bool LucesApagadas { get { return (Rojas | Blancas) == 0; } }
    public bool LucesRojas { get { return Rojas != 0; } }
    public byte LecturaEnLuces() { return (byte)(Rojas | Blancas); }

    // ---------------------------------------------------------------- el puerto serie

    readonly StringBuilder renglon = new StringBuilder();
    public readonly List<Linea> lineas = new List<Linea>();

    void SalioByte(byte b, long ciclo)
    {
        if (b == '\n')
        {
            Linea l; l.ciclo = ciclo; l.texto = renglon.ToString();
            lineas.Add(l);
            renglon.Length = 0;
        }
        else
        {
            if (b < 32 || b > 126) Falla("salió una letra rara por el puerto serie: " + b);
            renglon.Append((char)b);
        }
    }

    public void Mandar(string texto) { nano.MandarDesdeLaCompu(texto, nano.ciclo); }

    // Notas para el registro de una falla.
    public readonly List<Linea> notas = new List<Linea>();
    public void Anotar(string que) { Linea l; l.ciclo = nano.ciclo; l.texto = "      <-- " + que; notas.Add(l); }
}

// La pantalla: un SH1106 de 128 x 64 por I2C.
public sealed class Oled
{
    readonly Cuadro cuadro;
    public Oled(Cuadro c) { cuadro = c; }

    public bool enchufada = true;
    public bool prendida;
    public int contraste;
    public long bytes;
    public int dibujos;
    public int vecesPrendida;
    public double dibujoMaximoMs;                      // lo que tarda un dibujo completo
    long empezoDibujo;
    readonly byte[,] ram = new byte[8, 132];
    int pagina, columna, comando, inicioLinea;
    bool primero, datos, sentidoColumnas, sentidoFilas, invertida;
    readonly SortedDictionary<int, int> valores = new SortedDictionary<int, int>();     // los ajustes que llevan un número

    // Todo lo que queda guardado en la pantalla, para comparar. El brillo no, porque va en cada dibujo.
    public string Ajustes()
    {
        StringBuilder s = new StringBuilder(string.Format("{0} {1} {2} {3}", inicioLinea, sentidoColumnas, sentidoFilas, invertida));
        foreach (KeyValuePair<int, int> v in valores) s.AppendFormat(" {0:X2}={1:X2}", v.Key, v.Value);
        return s.ToString();
    }

    // Un chispazo: se apaga y le quedan los ajustes cambiados.
    public void Golpear(Random azar)
    {
        prendida = false; inicioLinea = (inicioLinea + 1 + azar.Next(63)) & 63; sentidoColumnas = !sentidoColumnas; sentidoFilas = !sentidoFilas; invertida = !invertida;
        foreach (int k in new List<int>(valores.Keys)) valores[k] ^= 1 + azar.Next(255);
    }

    public void Desenchufar() { enchufada = false; prendida = false; Array.Clear(ram, 0, ram.Length); sentidoColumnas = sentidoFilas = false; }

    public bool Direccion(byte b)
    {
        primero = true;
        if (enchufada && b >> 1 != 0x3C) cuadro.Falla("I2C a otra dirección: 0x" + (b >> 1).ToString("X"));
        return enchufada && b == 0x3C << 1;
    }

    public void Byte(byte b)
    {
        bytes++;
        if (primero)
        {
            primero = false; comando = 0; datos = (b & 0x40) != 0;
            if (b != 0x00 && b != 0x40) cuadro.Falla("la pantalla recibió un encabezado raro: " + b);
        }
        else if (datos)
        {
            if (columna < 132) ram[pagina, columna++] = b;
            if (pagina == 7 && columna == 130 && empezoDibujo > 0)
            {
                dibujoMaximoMs = Math.Max(dibujoMaximoMs, (cuadro.nano.ciclo - empezoDibujo) / (double)Cuadro.MS);
                dibujos++;
            }
        }
        else Comando(b);
    }

    void Comando(byte b)
    {
        if (comando != 0)
        {
            if (comando == 0x81) { contraste = b; empezoDibujo = cuadro.nano.ciclo; }     // cada dibujo empieza por el brillo
            else valores[comando] = b;
            comando = 0;
        }
        else if (b <= 0x0F) columna = (columna & 0xF0) | b;
        else if (b <= 0x1F) columna = (columna & 0x0F) | (b & 15) << 4;
        else if (b >= 0x40 && b <= 0x7F) inicioLinea = b & 63;
        else if (b >= 0xB0 && b <= 0xB7) pagina = b & 7;
        else switch (b)
            {
                case 0x20: case 0x81: case 0x8D: case 0xA8: case 0xD3: case 0xD5: case 0xD9: case 0xDA: case 0xDB: comando = b; break;
                case 0xA0: case 0xA1: sentidoColumnas = b == 0xA1; break;
                case 0xC0: case 0xC8: sentidoFilas = b == 0xC8; break;
                case 0xA6: case 0xA7: invertida = b == 0xA7; break;
                case 0xAE: prendida = false; break;
                case 0xAF: if (!prendida) vecesPrendida++; prendida = true; break;
                case 0x2E: case 0xA4: break;
                default: cuadro.Falla("comando de pantalla que no conozco: 0x" + b.ToString("X")); break;
            }
    }

    // Lo que se ve, con la pantalla derecha (los pines arriba).
    public bool Pixel(int x, int y)
    {
        if (!prendida || !enchufada) return false;
        if (!sentidoColumnas) x = 127 - x;
        if (!sentidoFilas) y = 63 - y;
        y = (y + inicioLinea) & 63;
        return (ram[y >> 3, x + 2] >> (y & 7) & 1) == 1 != invertida;
    }

    public int Prendidos()
    {
        int n = 0;
        for (int y = 0; y < 64; y++) for (int x = 0; x < 128; x++) if (Pixel(x, y)) n++;
        return n;
    }

    public void Guardar(string archivo)
    {
        const int E = 4, B = 12;
        using (Bitmap foto = new Bitmap(128 * E + 2 * B, 64 * E + 2 * B))
        {
            using (Graphics g = Graphics.FromImage(foto))
            using (Brush luz = new SolidBrush(Color.FromArgb(225, 242, 255)))
            {
                g.Clear(Color.FromArgb(8, 10, 14));
                for (int y = 0; y < 64; y++)
                    for (int x = 0; x < 128; x++)
                        if (Pixel(x, y)) g.FillRectangle(luz, B + x * E, B + y * E, E, E);
            }
            foto.Save(archivo, ImageFormat.Png);
        }
    }
}
