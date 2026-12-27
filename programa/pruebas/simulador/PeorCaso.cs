// EL PEOR CASO DE UNA INTERRUPCIÓN
//
// Sigue todos los caminos posibles del código compilado, desde el vector hasta
// la vuelta, y se queda con el más largo. Es un tope: no hace falta que ocurra.

using System;
using System.Collections.Generic;

public sealed partial class Avr
{
    readonly Dictionary<int, int> peor = new Dictionary<int, int>();
    readonly HashSet<int> enCurso = new HashSet<int>();

    // Ciclos del camino más largo desde esa dirección hasta RET o RETI.
    public int PeorCaso(int desde)
    {
        int yaEsta;
        if (peor.TryGetValue(desde, out yaEsta)) return yaEsta;
        if (!enCurso.Add(desde)) throw new Exception("hay un lazo en 0x" + (2 * desde).ToString("X"));

        int k = rk[desde], sigue = desde + (DosPalabras(desde) ? 2 : 1), r;
        switch (op[desde])
        {
            case RET: case RETI: r = 4; break;
            case RJMP: r = 2 + PeorCaso(desde + 1 + k & 0x3FFF); break;
            case JMP: r = 3 + PeorCaso(k); break;
            case RCALL: r = 3 + PeorCaso(desde + 1 + k & 0x3FFF) + PeorCaso(sigue); break;
            case CALL: r = 4 + PeorCaso(k) + PeorCaso(sigue); break;
            case IJMP: case ICALL: throw new Exception("salto calculado en 0x" + (2 * desde).ToString("X"));
            case BRBS: case BRBC: r = Math.Max(1 + PeorCaso(sigue), 2 + PeorCaso(desde + 1 + k)); break;
            case CPSE: case SBRC: case SBRS: case SBIC: case SBIS:
                {
                    int saltea = DosPalabras(sigue) ? 2 : 1;
                    r = Math.Max(1 + PeorCaso(sigue), 1 + saltea + PeorCaso(sigue + saltea));
                    break;
                }
            default: r = Ciclos(op[desde]) + PeorCaso(sigue); break;
        }
        enCurso.Remove(desde);
        peor[desde] = r;
        return r;
    }

    static int Ciclos(byte o)
    {
        if (o == LPM0 || o == LPMZ || o == LPMZP) return 3;
        bool dos = o == ADIW || o == SBIW || o == MUL || o == MULS || o == MULSU || o == FMUL || o == FMULS || o == FMULSU
            || o == SBI || o == CBI || o == PUSH || o == POP || o == LDS || o == STS
            || (o >= LDDZ && o <= LDMZ) || (o >= LDYP && o <= LDMX) || (o >= STZP && o <= STMX);
        return dos ? 2 : 1;
    }

    // Desde que se dispara la interrupción: 4 ciclos de entrada y el salto del vector.
    public int PeorCasoDelVector(int numero) { return 4 + PeorCaso((numero - 1) * 2); }
}
