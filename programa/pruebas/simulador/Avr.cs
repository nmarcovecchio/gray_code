// UN ATmega328P SIMULADO
//
// Ejecuta el mismo archivo .hex que se carga en el Nano, instrucción por
// instrucción y con los ciclos de la hoja de datos. Tiene lo que usa el cuadro:
// timers 0 y 1, puerto serie, I2C, conversor analógico, pines e interrupciones.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

public sealed partial class Avr
{
    public const double FRECUENCIA = 16e6;

    public readonly ushort[] flash = new ushort[16384];
    public readonly byte[] mem = new byte[2304];     // registros, E/S y RAM
    public int pc;
    public long ciclo;
    public int spMinimo = 0x8FF;

    // Banderas del registro de estado
    int C, Z, N, V, S, H, T, I;

    // Instrucciones ya decodificadas
    readonly byte[] op = new byte[16384];
    readonly byte[] rd = new byte[16384];
    readonly int[] rk = new int[16384];

    // ---------------------------------------------------------------- conexiones con el mundo

    public Func<int, byte> nivelExterno = delegate(int puerto) { return 0xFF; };   // 0=B 1=C 2=D
    public Action<int, byte, byte> cambioDePuerto = delegate { };                  // puerto, antes, ahora
    public Action<byte, long> salioByte = delegate { };                            // por el puerto serie
    public Func<int, int> valorAnalogico = delegate(int canal) { return 1023; };
    public Func<byte, bool> i2cDireccion = delegate { return false; };             // true = contesta
    public Action<byte> i2cByte = delegate { };
    public Action i2cFin = delegate { };

    // ---------------------------------------------------------------- mediciones

    public sealed class Medida
    {
        public long veces, total, maximo, demoraMaxima, perdidas;
    }
    public readonly Medida[] isr = new Medida[27];
    readonly long[] pedida = new long[27];
    int vectorActual;
    long inicioIsr;
    long sinInterrupcionesDesde = 0;
    public long sinInterrupcionesMaximo;             // tramo más largo con las interrupciones frenadas
    public bool medirCerradas;

    public Avr()
    {
        for (int i = 0; i < isr.Length; i++) isr[i] = new Medida();
        mem[0x5D] = 0xFF; mem[0x5E] = 0x08;
        mem[0xC0] = 0x20;                            // UDRE0
        mem[0xB9] = 0xF8;
    }

    public void CargarHex(string archivo)
    {
        byte[] bytes = new byte[32768];
        for (int i = 0; i < bytes.Length; i++) bytes[i] = 0xFF;
        foreach (string linea in File.ReadAllLines(archivo))
        {
            if (linea.Length < 11 || linea[0] != ':') continue;
            int cuantos = Hex(linea, 1), dir = Hex(linea, 3) << 8 | Hex(linea, 5), tipo = Hex(linea, 7);
            if (tipo != 0) continue;
            for (int i = 0; i < cuantos; i++) bytes[dir + i] = (byte)Hex(linea, 9 + 2 * i);
        }
        for (int i = 0; i < flash.Length; i++) flash[i] = (ushort)(bytes[2 * i] | bytes[2 * i + 1] << 8);
        for (int i = 0; i < flash.Length; i++) Decodificar(i);
    }

    static int Hex(string s, int en) { return int.Parse(s.Substring(en, 2), NumberStyles.HexNumber); }

    // ---------------------------------------------------------------- decodificación

    const byte NOP = 0, MOVW = 1, MULS = 2, MULSU = 3, FMUL = 4, FMULS = 5, FMULSU = 6, CPC = 7, SBC = 8, ADD = 9,
        CPSE = 10, CP = 11, SUB = 12, ADC = 13, AND = 14, EOR = 15, OR = 16, MOV = 17, CPI = 18, SBCI = 19, SUBI = 20,
        ORI = 21, ANDI = 22, LDDZ = 23, LDDY = 24, STDZ = 25, STDY = 26, LDS = 27, LDZP = 28, LDMZ = 29, LPMZ = 30,
        LPMZP = 31, LDYP = 32, LDMY = 33, LDX = 34, LDXP = 35, LDMX = 36, POP = 37, STS = 38, STZP = 39, STMZ = 40,
        STYP = 41, STMY = 42, STX = 43, STXP = 44, STMX = 45, PUSH = 46, COM = 47, NEG = 48, SWAP = 49, INC = 50,
        ASR = 51, LSR = 52, ROR = 53, DEC = 54, BSET = 55, BCLR = 56, IJMP = 57, RET = 58, ICALL = 59, RETI = 60,
        SLEEP = 61, WDR = 62, LPM0 = 63, JMP = 64, CALL = 65, ADIW = 66, SBIW = 67, CBI = 68, SBIC = 69, SBI = 70,
        SBIS = 71, MUL = 72, IN = 73, OUT = 74, RJMP = 75, RCALL = 76, LDI = 77, BRBS = 78, BRBC = 79, BLD = 80,
        BST = 81, SBRC = 82, SBRS = 83, MALA = 255;

    void Decodificar(int dir)
    {
        int w = flash[dir];
        int d5 = w >> 4 & 31, r5 = (w >> 5 & 16) | (w & 15), d4 = 16 + (w >> 4 & 15), k8 = (w >> 4 & 0xF0) | (w & 15);
        int sig = dir + 1 < flash.Length ? flash[dir + 1] : 0;
        byte o = MALA; int d = d5, r = r5;
        switch (w >> 12)
        {
            case 0:
                switch (w >> 10 & 3)
                {
                    case 0:
                        switch (w >> 8 & 3)
                        {
                            case 0: o = w == 0 ? NOP : MALA; break;
                            case 1: o = MOVW; d = (w >> 4 & 15) * 2; r = (w & 15) * 2; break;
                            case 2: o = MULS; d = d4; r = 16 + (w & 15); break;
                            default:
                                d = 16 + (w >> 4 & 7); r = 16 + (w & 7);
                                o = (w & 0x88) == 0 ? MULSU : (w & 0x88) == 8 ? FMUL : (w & 0x88) == 0x80 ? FMULS : FMULSU;
                                break;
                        }
                        break;
                    case 1: o = CPC; break;
                    case 2: o = SBC; break;
                    default: o = ADD; break;
                }
                break;
            case 1: o = new byte[] { CPSE, CP, SUB, ADC }[w >> 10 & 3]; break;
            case 2: o = new byte[] { AND, EOR, OR, MOV }[w >> 10 & 3]; break;
            case 3: o = CPI; d = d4; r = k8; break;
            case 4: o = SBCI; d = d4; r = k8; break;
            case 5: o = SUBI; d = d4; r = k8; break;
            case 6: o = ORI; d = d4; r = k8; break;
            case 7: o = ANDI; d = d4; r = k8; break;
            case 8:
            case 10:
                r = (w >> 8 & 0x20) | (w >> 7 & 0x18) | (w & 7);
                if ((w & 0x200) == 0) o = (w & 8) == 0 ? LDDZ : LDDY; else o = (w & 8) == 0 ? STDZ : STDY;
                break;
            case 9: Decodificar9(w, sig, ref o, ref d, ref r); break;
            case 11:
                o = (w & 0x800) == 0 ? IN : OUT; r = 0x20 + ((w >> 5 & 0x30) | (w & 15));
                break;
            case 12: case 13:
                o = w >> 12 == 12 ? RJMP : RCALL; r = w & 0xFFF; if (r >= 2048) r -= 4096;
                break;
            case 14: o = LDI; d = d4; r = k8; break;
            default:
                if ((w & 0x800) == 0)
                {
                    o = (w & 0x400) == 0 ? BRBS : BRBC; d = w & 7; r = w >> 3 & 127; if (r >= 64) r -= 128;
                }
                else if ((w & 8) == 0)
                {
                    o = new byte[] { BLD, BST, SBRC, SBRS }[w >> 9 & 3]; r = w & 7;
                }
                break;
        }
        op[dir] = o; rd[dir] = (byte)d; rk[dir] = r;
    }

    void Decodificar9(int w, int sig, ref byte o, ref int d, ref int r)
    {
        switch (w >> 9 & 7)
        {
            case 0:
                switch (w & 15)
                {
                    case 0: o = LDS; r = sig; break;
                    case 1: o = LDZP; break;
                    case 2: o = LDMZ; break;
                    case 4: o = LPMZ; break;
                    case 5: o = LPMZP; break;
                    case 9: o = LDYP; break;
                    case 10: o = LDMY; break;
                    case 12: o = LDX; break;
                    case 13: o = LDXP; break;
                    case 14: o = LDMX; break;
                    case 15: o = POP; break;
                }
                break;
            case 1:
                switch (w & 15)
                {
                    case 0: o = STS; r = sig; break;
                    case 1: o = STZP; break;
                    case 2: o = STMZ; break;
                    case 9: o = STYP; break;
                    case 10: o = STMY; break;
                    case 12: o = STX; break;
                    case 13: o = STXP; break;
                    case 14: o = STMX; break;
                    case 15: o = PUSH; break;
                }
                break;
            case 2:
                switch (w & 15)
                {
                    case 0: o = COM; break;
                    case 1: o = NEG; break;
                    case 2: o = SWAP; break;
                    case 3: o = INC; break;
                    case 5: o = ASR; break;
                    case 6: o = LSR; break;
                    case 7: o = ROR; break;
                    case 10: o = DEC; break;
                    case 8:
                        if ((w & 0x100) == 0) { o = (w & 0x80) == 0 ? BSET : BCLR; d = w >> 4 & 7; }
                        else switch (w)
                            {
                                case 0x9508: o = RET; break;
                                case 0x9518: o = RETI; break;
                                case 0x9588: o = SLEEP; break;
                                case 0x95A8: o = WDR; break;
                                case 0x95C8: o = LPM0; break;
                            }
                        break;
                    case 9: if (w == 0x9409) o = IJMP; else if (w == 0x9509) o = ICALL; break;
                    case 12: case 13: o = JMP; r = (w & 1) << 16 | sig; break;
                    case 14: case 15: o = CALL; r = (w & 1) << 16 | sig; break;
                }
                break;
            case 3:
                o = (w & 0x100) == 0 ? ADIW : SBIW; d = 24 + (w >> 3 & 6); r = (w >> 2 & 0x30) | (w & 15);
                break;
            case 4: case 5:
                o = new byte[] { CBI, SBIC, SBI, SBIS }[w >> 8 & 3]; d = 0x20 + (w >> 3 & 31); r = w & 7;
                break;
            default: o = MUL; break;
        }
    }

    bool DosPalabras(int dir) { byte o = op[dir]; return o == LDS || o == STS || o == JMP || o == CALL; }

    // ---------------------------------------------------------------- memoria

    public byte Leer(int dir)
    {
        if (dir >= 0x20 && dir < 0x100) return LeerES(dir);
        if (dir >= mem.Length) throw new Exception("lectura fuera de la memoria: 0x" + dir.ToString("X"));
        return mem[dir];
    }

    public void Escribir(int dir, byte v)
    {
        if (dir >= 0x20 && dir < 0x100) { EscribirES(dir, v); return; }
        if (dir >= mem.Length) throw new Exception("escritura fuera de la memoria: 0x" + dir.ToString("X"));
        mem[dir] = v;
    }

    public long Leer32(int dir) { return (uint)(mem[dir] | mem[dir + 1] << 8 | mem[dir + 2] << 16 | mem[dir + 3] << 24); }
    public void Escribir32(int dir, long v) { for (int i = 0; i < 4; i++) mem[dir + i] = (byte)(v >> 8 * i); }

    int SP { get { return mem[0x5D] | mem[0x5E] << 8; } set { mem[0x5D] = (byte)value; mem[0x5E] = (byte)(value >> 8); } }

    void Apilar(int v)
    {
        int sp = SP;
        if (sp < 0x100) throw new Exception("la pila se comió toda la memoria");
        mem[sp] = (byte)v; SP = sp - 1;
        if (sp - 1 < spMinimo) spMinimo = sp - 1;
    }
    int Desapilar() { int sp = SP + 1; SP = sp; return mem[sp]; }

    int SREG
    {
        get { return C | Z << 1 | N << 2 | V << 3 | S << 4 | H << 5 | T << 6 | I << 7; }
        set
        {
            C = value & 1; Z = value >> 1 & 1; N = value >> 2 & 1; V = value >> 3 & 1; S = value >> 4 & 1;
            H = value >> 5 & 1; T = value >> 6 & 1; PonerI(value >> 7 & 1);
        }
    }

    void PonerI(int nuevo)
    {
        if (nuevo == I) return;
        I = nuevo;
        if (I == 1) { espera = true; if (medirCerradas) sinInterrupcionesMaximo = Math.Max(sinInterrupcionesMaximo, ciclo - sinInterrupcionesDesde); }
        else sinInterrupcionesDesde = ciclo;
    }

    // ---------------------------------------------------------------- entrada y salida

    // timer 0
    long t0Base; long t0Desborde = long.MaxValue;
    // timer 1
    long t1Base; long t1Iguala = long.MaxValue; byte t1Temp;
    public long inicioTimer1;                        // cuándo lo pusieron en cero: ahí empieza a contar "t"
    // puerto serie: salida
    bool txCorriendo, txEspera; byte txDato, txProximo; long txFin = long.MaxValue;
    // puerto serie: entrada
    struct Entrante { public long inicio; public byte dato; }
    readonly Queue<Entrante> porLlegar = new Queue<Entrante>();
    readonly Queue<byte> rxCola = new Queue<byte>();
    bool rxRetenido; byte rxRetenidoDato;
    bool rxLlegando; Entrante rxActual; long rxEvento = long.MaxValue; long rxLibre;
    public int rxPerdidos;
    // i2c
    long twiFin = long.MaxValue; int twiEstado; bool twiEnBus, twiParando; bool twiContesta;
    public bool i2cTrabada;                          // un cable en corto: nunca termina nada
    // analógico
    long adcFin = long.MaxValue; bool adcPrimera = true;

    long proximoEvento = 0;
    bool hayPendiente, espera;

    void CalcularProximo()
    {
        long p = t0Desborde;
        if (t1Iguala < p) p = t1Iguala;
        if (txFin < p) p = txFin;
        if (rxEvento < p) p = rxEvento;
        if (twiFin < p) p = twiFin;
        if (adcFin < p) p = adcFin;
        proximoEvento = p;
    }

    static readonly int[] DIV01 = { 0, 1, 8, 64, 256, 1024, 0, 0 };

    byte LeerES(int dir)
    {
        switch (dir)
        {
            case 0x23: return Pin(0);
            case 0x26: return Pin(1);
            case 0x29: return Pin(2);
            case 0x46: { int d = DIV01[mem[0x45] & 7]; return d == 0 ? mem[0x46] : (byte)((ciclo - t0Base) / d); }
            case 0x5F: return (byte)SREG;
            case 0x84: { int v = Cuenta1(); t1Temp = (byte)(v >> 8); return (byte)v; }
            case 0x85: return t1Temp;
            case 0xC0: return (byte)((mem[0xC0] & 0x7F) | (rxCola.Count > 0 ? 0x80 : 0));
            case 0xC6:
                {
                    byte v = rxCola.Count > 0 ? rxCola.Dequeue() : (byte)0;
                    if (rxRetenido) { rxRetenido = false; rxCola.Enqueue(rxRetenidoDato); }
                    Pendientes();
                    return v;
                }
        }
        return mem[dir];
    }

    int Cuenta1()
    {
        int d = DIV01[mem[0x81] & 7];
        if (d == 0) return mem[0x84] | mem[0x85] << 8;
        long n = (ciclo - t1Base) / d;
        return (int)(EsCtc() ? n % (Tope1() + 1) : n & 0xFFFF);
    }
    bool EsCtc() { return (mem[0x81] & 0x18) == 0x08 && (mem[0x80] & 3) == 0; }
    int Tope1() { return mem[0x88] | mem[0x89] << 8; }

    void ProgramarT1()
    {
        int d = DIV01[mem[0x81] & 7];
        if (d == 0 || !EsCtc()) { t1Iguala = long.MaxValue; CalcularProximo(); return; }
        long periodo = (long)(Tope1() + 1) * d;
        long k = (ciclo - t1Base) / periodo + 1;
        t1Iguala = t1Base + k * periodo;
        CalcularProximo();
    }

    byte Pin(int puerto)
    {
        int b = 0x23 + 3 * puerto;
        byte ddr = mem[b + 1], port = mem[b + 2];
        return (byte)((port & ddr) | (nivelExterno(puerto) & ~ddr));
    }

    void EscribirPuerto(int puerto, byte v)
    {
        int dir = 0x25 + 3 * puerto;
        byte antes = mem[dir];
        mem[dir] = v;
        if (antes != v) cambioDePuerto(puerto, antes, v);
    }

    int CiclosPorBit()
    {
        return ((mem[0xC0] & 2) != 0 ? 8 : 16) * ((mem[0xC4] | (mem[0xC5] & 15) << 8) + 1);
    }

    void EscribirES(int dir, byte v)
    {
        switch (dir)
        {
            case 0x23: EscribirPuerto(0, (byte)(mem[0x25] ^ v)); return;
            case 0x26: EscribirPuerto(1, (byte)(mem[0x28] ^ v)); return;
            case 0x29: EscribirPuerto(2, (byte)(mem[0x2B] ^ v)); return;
            case 0x24: mem[dir] = v; cambioDePuerto(0, mem[0x25], mem[0x25]); return;      // cambiar un pin de entrada a salida mueve la línea
            case 0x25: EscribirPuerto(0, v); return;
            case 0x28: EscribirPuerto(1, v); return;
            case 0x2B: EscribirPuerto(2, v); return;
            case 0x35: case 0x36: case 0x37: case 0x3B: mem[dir] &= (byte)~v; Pendientes(); return;
            case 0x45:
                mem[dir] = v;
                { int d = DIV01[v & 7]; if (d > 0) { t0Base = ciclo; t0Desborde = ciclo + 256 * d; } else t0Desborde = long.MaxValue; CalcularProximo(); }
                return;
            case 0x5F: SREG = v; return;
            case 0x5D: case 0x5E: mem[dir] = v; if (dir == 0x5D && SP < spMinimo && SP > 0x100) spMinimo = SP; return;
            case 0x6E: case 0x6F: case 0x68: mem[dir] = v; Pendientes(); return;
            case 0x80: case 0x81:
                if (mem[dir] == v) return;                       // digitalRead() del pin 10 lo reescribe igual
                mem[dir] = v; if (dir == 0x81) t1Base = ciclo; ProgramarT1();
                return;
            case 0x85: case 0x89: t1Temp = v; return;
            case 0x84:
                { int d = DIV01[mem[0x81] & 7]; mem[0x85] = t1Temp; mem[0x84] = v; t1Base = inicioTimer1 = ciclo - (long)(t1Temp << 8 | v) * Math.Max(d, 1); ProgramarT1(); }
                return;
            case 0x88: mem[0x89] = t1Temp; mem[0x88] = v; ProgramarT1(); return;
            case 0x7A:
                mem[dir] = (byte)((v & ~0x10) | (mem[dir] & 0x10 & ~v));
                if ((v & 0xC0) == 0xC0 && adcFin == long.MaxValue)
                {
                    int d = Math.Max(2, 1 << (v & 7));
                    adcFin = ciclo + (adcPrimera ? 25 : 13) * d; adcPrimera = false; CalcularProximo();
                }
                return;
            case 0xBC: EscribirTwcr(v); return;
            case 0xB9: mem[dir] = (byte)((mem[dir] & 0xF8) | (v & 3)); return;
            case 0xC0: mem[dir] = (byte)((mem[dir] & ~0x43 & 0xFF) | (v & 3) | (mem[dir] & 0x40 & ~v)); Pendientes(); return;
            case 0xC1: mem[dir] = v; Pendientes(); return;
            case 0xC6:
                if ((mem[0xC1] & 8) == 0) return;
                if (!txCorriendo) { txCorriendo = true; txDato = v; txFin = ciclo + 10 * CiclosPorBit(); CalcularProximo(); }
                else { txEspera = true; txProximo = v; mem[0xC0] &= 0xDF; }
                Pendientes();
                return;
        }
        mem[dir] = v;
    }

    // I2C, solo como maestro que escribe.
    void EscribirTwcr(byte v)
    {
        mem[0xBC] = (byte)((v & 0x7F) | (mem[0xBC] & 0x80 & ~v));
        if ((v & 4) == 0) { twiFin = long.MaxValue; twiEnBus = false; CalcularProximo(); Pendientes(); return; }
        if ((v & 0x80) != 0)
        {
            int scl = 16 + 2 * mem[0xB8] * (1 << 2 * (mem[0xB9] & 3));
            if ((v & 0x10) != 0) { twiParando = true; twiFin = ciclo + scl; }
            else if ((v & 0x20) != 0) { twiParando = false; twiEstado = twiEnBus ? 0x10 : 0x08; twiFin = ciclo + scl; }
            else if (twiEnBus)
            {
                twiParando = false;
                twiFin = ciclo + 9 * scl;
                int ahora = mem[0xB9] & 0xF8;
                if (ahora == 0x08 || ahora == 0x10) { twiContesta = i2cDireccion(mem[0xBB]); twiEstado = twiContesta ? 0x18 : 0x20; }
                else { if (twiContesta) i2cByte(mem[0xBB]); twiEstado = twiContesta ? 0x28 : 0x30; }
            }
            if (i2cTrabada) twiFin = long.MaxValue;
            CalcularProximo();
        }
        Pendientes();
    }

    // ---------------------------------------------------------------- lo que entra por el puerto serie

    // La compu manda a 115200 justos. "desde" es el ciclo en que empieza.
    public void MandarDesdeLaCompu(string texto, long desde)
    {
        double bit = FRECUENCIA / 115200;
        if (desde < rxLibre) desde = rxLibre;
        if (desde < ciclo) desde = ciclo;
        double t = desde;
        foreach (char c in texto) { Entrante e; e.inicio = (long)t; e.dato = (byte)c; porLlegar.Enqueue(e); t += 10 * bit; }
        rxLibre = (long)t;
        ProgramarRx();
    }

    int rxBit;
    void ProgramarRx()
    {
        double bit = FRECUENCIA / 115200;
        if (rxLlegando) rxEvento = rxActual.inicio + (long)(rxBit * bit);
        else rxEvento = porLlegar.Count > 0 ? porLlegar.Peek().inicio : long.MaxValue;
        CalcularProximo();
    }

    // Avanza de a un bit, para marcar los cambios de la línea RX.
    void EventoRx()
    {
        bool cambio = false;
        if (!rxLlegando)
        {
            rxActual = porLlegar.Dequeue(); rxLlegando = true; rxBit = 1; cambio = true;      // bit de inicio
            if (rxRetenido) { rxRetenido = false; rxPerdidos++; mem[0xC0] |= 8; }             // no había lugar
        }
        else
        {
            int previo = rxBit == 1 ? 0 : rxActual.dato >> (rxBit - 2) & 1;
            if (rxBit <= 8) { cambio = (rxActual.dato >> (rxBit - 1) & 1) != previo; rxBit++; }
            else if (rxBit == 9) { cambio = previo == 0; rxBit++; }                           // bit de parada
            else
            {
                rxLlegando = false;
                if ((mem[0xC1] & 0x10) != 0)
                {
                    if (rxCola.Count < 2) rxCola.Enqueue(rxActual.dato); else { rxRetenido = true; rxRetenidoDato = rxActual.dato; }
                }
            }
        }
        if (cambio && (mem[0x6D] & 1) != 0) mem[0x3B] |= 4;                                   // PCINT16
        ProgramarRx();
    }

    // ---------------------------------------------------------------- eventos e interrupciones

    void Eventos()
    {
        if (ciclo >= t0Desborde)
        {
            Pedir(17, (mem[0x35] & 1) != 0, t0Desborde); mem[0x35] |= 1;
            t0Desborde += 256 * DIV01[mem[0x45] & 7];
        }
        if (ciclo >= t1Iguala)
        {
            Pedir(12, (mem[0x36] & 2) != 0, t1Iguala); mem[0x36] |= 2;
            t1Iguala += (long)(Tope1() + 1) * DIV01[mem[0x81] & 7];
        }
        if (ciclo >= txFin)
        {
            byte dato = txDato; long cuando = txFin;
            if (txEspera) { txEspera = false; txDato = txProximo; txFin += 10 * CiclosPorBit(); mem[0xC0] |= 0x20; }
            else { txCorriendo = false; txFin = long.MaxValue; mem[0xC0] |= 0x40; }
            salioByte(dato, cuando);
        }
        if (ciclo >= rxEvento) EventoRx();
        if (ciclo >= twiFin)
        {
            twiFin = long.MaxValue;
            if (twiParando) { mem[0xBC] &= 0xEF; twiEnBus = false; twiParando = false; mem[0xB9] = (byte)(0xF8 | (mem[0xB9] & 3)); i2cFin(); }
            else { twiEnBus = true; mem[0xB9] = (byte)(twiEstado | (mem[0xB9] & 3)); mem[0xBC] |= 0x80; }
        }
        if (ciclo >= adcFin)
        {
            int v = valorAnalogico(mem[0x7C] & 15);
            mem[0x78] = (byte)v; mem[0x79] = (byte)(v >> 8);
            mem[0x7A] = (byte)((mem[0x7A] & ~0x40) | 0x10); adcFin = long.MaxValue;
        }
        CalcularProximo();
        Pendientes();
    }

    void Pedir(int vector, bool yaEstaba, long cuando)
    {
        if (yaEstaba) { if (isr[vector].veces > 0) isr[vector].perdidas++; }
        else pedida[vector] = cuando;
    }

    int VectorPendiente()
    {
        if ((mem[0x3B] & mem[0x68] & 4) != 0) return 6;
        if ((mem[0x36] & mem[0x6F] & 2) != 0) return 12;
        if ((mem[0x35] & mem[0x6E] & 1) != 0) return 17;
        if ((mem[0xC1] & 0x80) != 0 && rxCola.Count > 0) return 19;
        if ((mem[0xC1] & 0x20) != 0 && (mem[0xC0] & 0x20) != 0) return 20;
        if ((mem[0xC1] & 0x40) != 0 && (mem[0xC0] & 0x40) != 0) return 21;
        if ((mem[0x7A] & 0x18) == 0x18) return 22;
        if ((mem[0xBC] & 0x81) == 0x81) return 25;
        return 0;
    }

    void Pendientes() { hayPendiente = VectorPendiente() != 0; }

    void Interrumpir()
    {
        int v = VectorPendiente();
        if (v == 0) { hayPendiente = false; return; }
        switch (v)
        {
            case 6: mem[0x3B] &= 0xFB; break;
            case 12: mem[0x36] &= 0xFD; break;
            case 17: mem[0x35] &= 0xFE; break;
            case 21: mem[0xC0] &= 0xBF; break;
            case 22: mem[0x7A] &= 0xEF; break;
        }
        inicioIsr = ciclo; vectorActual = v;
        if (v == 12 || v == 17) isr[v].demoraMaxima = Math.Max(isr[v].demoraMaxima, ciclo - pedida[v]);
        Apilar(pc); Apilar(pc >> 8);
        PonerI(0);
        pc = (v - 1) * 2;
        ciclo += 4;
        Pendientes();
    }

    // ---------------------------------------------------------------- el procesador

    void Logica(int r) { V = 0; N = r >> 7 & 1; Z = (r & 255) == 0 ? 1 : 0; S = N; }

    void FlagsResta(int d, int r, int res)
    {
        int c = (~d & r) | (r & res) | (res & ~d);
        H = c >> 3 & 1; C = c >> 7 & 1;
        V = ((d & ~r & ~res) | (~d & r & res)) >> 7 & 1;
        N = res >> 7 & 1; S = N ^ V;
    }

    void FlagsSuma(int d, int r, int res)
    {
        int c = (d & r) | (r & ~res) | (~res & d);
        H = c >> 3 & 1; C = c >> 7 & 1;
        V = ((d & r & ~res) | (~d & ~r & res)) >> 7 & 1;
        N = res >> 7 & 1; S = N ^ V; Z = (res & 255) == 0 ? 1 : 0;
    }

    int Bandera(int s) { switch (s) { case 0: return C; case 1: return Z; case 2: return N; case 3: return V; case 4: return S; case 5: return H; case 6: return T; default: return I; } }
    void PonerBandera(int s, int v) { switch (s) { case 0: C = v; break; case 1: Z = v; break; case 2: N = v; break; case 3: V = v; break; case 4: S = v; break; case 5: H = v; break; case 6: T = v; break; default: PonerI(v); break; } }

    void Saltear() { int n = DosPalabras(pc) ? 2 : 1; pc += n; ciclo += n; }

    int Par(int r) { return mem[r] | mem[r + 1] << 8; }
    void PonerPar(int r, int v) { mem[r] = (byte)v; mem[r + 1] = (byte)(v >> 8); }
    void Producto(int p, int desplaza) { C = p >> 15 & 1; p = p << desplaza & 0xFFFF; Z = p == 0 ? 1 : 0; mem[0] = (byte)p; mem[1] = (byte)(p >> 8); }

    int LeerFlash(int dir) { int w = flash[dir >> 1 & 0x3FFF]; return (dir & 1) == 0 ? w & 255 : w >> 8; }

    public void Correr(long hasta)
    {
        while (ciclo < hasta)
        {
            if (ciclo >= proximoEvento) Eventos();
            if (espera) espera = false;
            else if (hayPendiente && I == 1) { Interrumpir(); continue; }
            Paso();
        }
    }

    void Paso()
    {
        int en = pc;
        int d = rd[en], k = rk[en], a, b, res;
        pc = en + 1;
        switch (op[en])
        {
            case NOP: ciclo++; break;
            case MOVW: mem[d] = mem[k]; mem[d + 1] = mem[k + 1]; ciclo++; break;
            case MOV: mem[d] = mem[k]; ciclo++; break;
            case LDI: mem[d] = (byte)k; ciclo++; break;
            case ADD: a = mem[d]; b = mem[k]; res = a + b; mem[d] = (byte)res; FlagsSuma(a, b, res); ciclo++; break;
            case ADC: a = mem[d]; b = mem[k]; res = a + b + C; mem[d] = (byte)res; FlagsSuma(a, b, res); ciclo++; break;
            case SUB: a = mem[d]; b = mem[k]; res = a - b; mem[d] = (byte)res; FlagsResta(a, b, res); Z = (res & 255) == 0 ? 1 : 0; ciclo++; break;
            case SUBI: a = mem[d]; res = a - k; mem[d] = (byte)res; FlagsResta(a, k, res); Z = (res & 255) == 0 ? 1 : 0; ciclo++; break;
            case SBC: a = mem[d]; b = mem[k]; res = a - b - C; mem[d] = (byte)res; FlagsResta(a, b, res); if ((res & 255) != 0) Z = 0; ciclo++; break;
            case SBCI: a = mem[d]; res = a - k - C; mem[d] = (byte)res; FlagsResta(a, k, res); if ((res & 255) != 0) Z = 0; ciclo++; break;
            case CP: a = mem[d]; b = mem[k]; res = a - b; FlagsResta(a, b, res); Z = (res & 255) == 0 ? 1 : 0; ciclo++; break;
            case CPI: a = mem[d]; res = a - k; FlagsResta(a, k, res); Z = (res & 255) == 0 ? 1 : 0; ciclo++; break;
            case CPC: a = mem[d]; b = mem[k]; res = a - b - C; FlagsResta(a, b, res); if ((res & 255) != 0) Z = 0; ciclo++; break;
            case AND: res = mem[d] & mem[k]; mem[d] = (byte)res; Logica(res); ciclo++; break;
            case ANDI: res = mem[d] & k; mem[d] = (byte)res; Logica(res); ciclo++; break;
            case OR: res = mem[d] | mem[k]; mem[d] = (byte)res; Logica(res); ciclo++; break;
            case ORI: res = mem[d] | k; mem[d] = (byte)res; Logica(res); ciclo++; break;
            case EOR: res = mem[d] ^ mem[k]; mem[d] = (byte)res; Logica(res); ciclo++; break;
            case COM: res = ~mem[d] & 255; mem[d] = (byte)res; Logica(res); C = 1; ciclo++; break;
            case NEG: a = mem[d]; res = -a & 255; mem[d] = (byte)res; FlagsResta(0, a, res); Z = res == 0 ? 1 : 0; ciclo++; break;
            case INC: res = mem[d] + 1 & 255; mem[d] = (byte)res; V = res == 128 ? 1 : 0; N = res >> 7; S = N ^ V; Z = res == 0 ? 1 : 0; ciclo++; break;
            case DEC: res = mem[d] - 1 & 255; mem[d] = (byte)res; V = res == 127 ? 1 : 0; N = res >> 7; S = N ^ V; Z = res == 0 ? 1 : 0; ciclo++; break;
            case ASR: a = mem[d]; res = a >> 1 | (a & 128); mem[d] = (byte)res; Desplazado(a, res); break;
            case LSR: a = mem[d]; res = a >> 1; mem[d] = (byte)res; Desplazado(a, res); break;
            case ROR: a = mem[d]; res = a >> 1 | C << 7; mem[d] = (byte)res; Desplazado(a, res); break;
            case SWAP: a = mem[d]; mem[d] = (byte)(a >> 4 | a << 4); ciclo++; break;
            case ADIW: a = Par(d); res = a + k & 0xFFFF; PonerPar(d, res); V = (~a & res) >> 15 & 1; C = (~res & a) >> 15 & 1; N = res >> 15; S = N ^ V; Z = res == 0 ? 1 : 0; ciclo += 2; break;
            case SBIW: a = Par(d); res = a - k & 0xFFFF; PonerPar(d, res); V = (a & ~res) >> 15 & 1; C = (res & ~a) >> 15 & 1; N = res >> 15; S = N ^ V; Z = res == 0 ? 1 : 0; ciclo += 2; break;
            case MUL: Producto(mem[d] * mem[k], 0); ciclo += 2; break;
            case MULS: Producto((sbyte)mem[d] * (sbyte)mem[k] & 0xFFFF, 0); ciclo += 2; break;
            case MULSU: Producto((sbyte)mem[d] * mem[k] & 0xFFFF, 0); ciclo += 2; break;
            case FMUL: Producto(mem[d] * mem[k], 1); ciclo += 2; break;
            case FMULS: Producto((sbyte)mem[d] * (sbyte)mem[k] & 0xFFFF, 1); ciclo += 2; break;
            case FMULSU: Producto((sbyte)mem[d] * mem[k] & 0xFFFF, 1); ciclo += 2; break;

            case RJMP: pc = en + 1 + k & 0x3FFF; ciclo += 2; break;
            case JMP: pc = k; ciclo += 3; break;
            case IJMP: pc = Par(30); ciclo += 2; break;
            case RCALL: Apilar(pc); Apilar(pc >> 8); pc = en + 1 + k & 0x3FFF; ciclo += 3; break;
            case ICALL: Apilar(pc); Apilar(pc >> 8); pc = Par(30); ciclo += 3; break;
            case CALL: Apilar(en + 2); Apilar(en + 2 >> 8); pc = k; ciclo += 4; break;
            case RET: a = Desapilar(); pc = a << 8 | Desapilar(); ciclo += 4; break;
            case RETI:
                a = Desapilar(); pc = a << 8 | Desapilar(); ciclo += 4; PonerI(1); espera = true;
                {
                    Medida m = isr[vectorActual]; long dura = ciclo - inicioIsr;
                    m.veces++; m.total += dura; if (dura > m.maximo) m.maximo = dura;
                }
                break;
            case BRBS: ciclo++; if (Bandera(d) == 1) { pc = en + 1 + k; ciclo++; } break;
            case BRBC: ciclo++; if (Bandera(d) == 0) { pc = en + 1 + k; ciclo++; } break;
            case CPSE: ciclo++; if (mem[d] == mem[k]) Saltear(); break;
            case SBRC: ciclo++; if ((mem[d] >> k & 1) == 0) Saltear(); break;
            case SBRS: ciclo++; if ((mem[d] >> k & 1) == 1) Saltear(); break;
            case SBIC: a = LeerES(d); ciclo++; if ((a >> k & 1) == 0) Saltear(); break;
            case SBIS: a = LeerES(d); ciclo++; if ((a >> k & 1) == 1) Saltear(); break;
            case SBI: ciclo++; EscribirBit(d, k, true); ciclo++; break;
            case CBI: ciclo++; EscribirBit(d, k, false); ciclo++; break;
            case BSET: ciclo++; PonerBandera(d, 1); break;
            case BCLR: ciclo++; PonerBandera(d, 0); break;
            case BST: T = mem[d] >> k & 1; ciclo++; break;
            case BLD: mem[d] = (byte)((mem[d] & ~(1 << k)) | T << k); ciclo++; break;

            case IN: mem[d] = LeerES(k); ciclo++; break;
            case OUT: ciclo++; EscribirES(k, mem[d]); break;
            case LDS: ciclo += 2; mem[d] = Leer(k); pc++; break;
            case STS: ciclo += 2; Escribir(k, mem[d]); pc++; break;
            case LDDZ: ciclo += 2; mem[d] = Leer(Par(30) + k); break;
            case LDDY: ciclo += 2; mem[d] = Leer(Par(28) + k); break;
            case STDZ: ciclo += 2; Escribir(Par(30) + k, mem[d]); break;
            case STDY: ciclo += 2; Escribir(Par(28) + k, mem[d]); break;
            case LDZP: ciclo += 2; a = Par(30); mem[d] = Leer(a); PonerPar(30, a + 1); break;
            case LDYP: ciclo += 2; a = Par(28); mem[d] = Leer(a); PonerPar(28, a + 1); break;
            case LDXP: ciclo += 2; a = Par(26); mem[d] = Leer(a); PonerPar(26, a + 1); break;
            case LDX: ciclo += 2; mem[d] = Leer(Par(26)); break;
            case LDMZ: ciclo += 2; a = Par(30) - 1; PonerPar(30, a); mem[d] = Leer(a & 0xFFFF); break;
            case LDMY: ciclo += 2; a = Par(28) - 1; PonerPar(28, a); mem[d] = Leer(a & 0xFFFF); break;
            case LDMX: ciclo += 2; a = Par(26) - 1; PonerPar(26, a); mem[d] = Leer(a & 0xFFFF); break;
            case STZP: ciclo += 2; a = Par(30); Escribir(a, mem[d]); PonerPar(30, a + 1); break;
            case STYP: ciclo += 2; a = Par(28); Escribir(a, mem[d]); PonerPar(28, a + 1); break;
            case STXP: ciclo += 2; a = Par(26); Escribir(a, mem[d]); PonerPar(26, a + 1); break;
            case STX: ciclo += 2; Escribir(Par(26), mem[d]); break;
            case STMZ: ciclo += 2; a = Par(30) - 1; PonerPar(30, a); Escribir(a & 0xFFFF, mem[d]); break;
            case STMY: ciclo += 2; a = Par(28) - 1; PonerPar(28, a); Escribir(a & 0xFFFF, mem[d]); break;
            case STMX: ciclo += 2; a = Par(26) - 1; PonerPar(26, a); Escribir(a & 0xFFFF, mem[d]); break;
            case PUSH: ciclo += 2; Apilar(mem[d]); break;
            case POP: ciclo += 2; mem[d] = (byte)Desapilar(); break;
            case LPMZ: ciclo += 3; mem[d] = (byte)LeerFlash(Par(30)); break;
            case LPMZP: ciclo += 3; a = Par(30); mem[d] = (byte)LeerFlash(a); PonerPar(30, a + 1); break;
            case LPM0: ciclo += 3; mem[0] = (byte)LeerFlash(Par(30)); break;
            case WDR: ciclo++; break;
            default: throw new Exception("instrucción que no conozco: 0x" + flash[en].ToString("X4") + " en 0x" + (2 * en).ToString("X"));
        }
    }

    void Desplazado(int a, int res) { C = a & 1; N = res >> 7 & 1; V = N ^ C; S = N ^ V; Z = res == 0 ? 1 : 0; ciclo++; }

    void EscribirBit(int dir, int bit, bool uno)
    {
        // En los registros de avisos, SBI escribe solo ese bit.
        if (dir == 0x35 || dir == 0x36 || dir == 0x37 || dir == 0x3B) { if (uno) EscribirES(dir, (byte)(1 << bit)); return; }
        byte v = mem[dir];
        EscribirES(dir, (byte)(uno ? v | 1 << bit : v & ~(1 << bit)));
    }
}
