# -*- coding: utf-8 -*-
"""Arma las tres placas en KiCad: ubica las piezas y tiende las pistas.

Todo se escribe en las coordenadas del acuerdo y cada placa sabe pasarlas a KiCad, que muestra el lado de
los componentes. Principal y luces: (x, y) mirando el cuadro de frente. Brazo: (d, t), con d desde el pivote hacia
la punta y t hacia arriba si la punta esta a la derecha, mirando el cuadro de frente.
"""
import math
import os

import pcbnew

from circuito import CABLES, PATITAS
from huellas import BARRA_PUENTE, HUECO_PUENTE, LIB, PAD

COBRE = pcbnew.B_Cu
mm = pcbnew.FromMM
KICAD_PRINCIPAL = lambda x, y: (x + 50.0, 60.0 - y)
KICAD_BRAZO = lambda d, t: (100.0 + d, 80.0 + t)
KICAD_LUCES = lambda x, y: (x + 150.0, 10.0 - y)


class Placa:
    def __init__(self, archivo, titulo, fecha, rev, biblioteca, circuito, redes, hoja, a_kicad):
        self.archivo, self.biblioteca, self.circuito, self.redes, self.hoja = archivo, biblioteca, circuito, redes, hoja
        self.a_kicad = a_kicad
        self.b = pcbnew.NewBoard(archivo)
        self.b.SetCopperLayerCount(2)
        t = self.b.GetTitleBlock()
        t.SetTitle(titulo)
        t.SetDate(fecha)
        t.SetRevision(rev)
        for r in sorted(set(redes.values())):
            self.b.Add(pcbnew.NETINFO_ITEM(self.b, r))
        self.red = {k.lstrip('/'): v for k, v in ((str(a), b) for a, b in self.b.GetNetsByName().items())}
        self.fp = {}

    def v(self, x, y):
        a, b = self.a_kicad(x, y)
        return pcbnew.VECTOR2I(mm(round(a, 6)), mm(round(b, 6)))

    # ---- piezas
    def _cargar(self, ref):
        huella, valor, patas = self.circuito[ref]
        f = pcbnew.FootprintLoad(self.biblioteca, huella)
        f.SetFPID(pcbnew.LIB_ID(LIB, huella))
        f.SetReference(ref)
        f.SetValue(valor)
        f.SetPath(pcbnew.KIID_PATH('/' + self.hoja.uid(ref)))
        f.SetSheetname('/')
        f.SetSheetfile(os.path.basename(self.archivo).replace('.kicad_pcb', '.kicad_sch'))
        for p in f.Pads():
            r = self.redes.get((ref, p.GetNumber()))
            if r:
                p.SetNet(self.red[r.lstrip('/')])
        self.b.Add(f)
        self.fp[ref] = f
        return f

    def pieza(self, ref, x, y, giro=0):
        """pieza comun, del lado de los componentes; giro como en KiCad (antihorario en la pantalla)"""
        f = self._cargar(ref)
        f.SetPosition(self.v(x, y))
        f.SetOrientationDegrees(giro)
        return f

    def gota(self, ref, x, y):
        """puente de soldadura, del lado del cobre"""
        f = self._cargar(ref)
        f.SetPosition(self.v(x, y))
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        return f

    # ---- cobre
    def pista(self, red, ancho, *pts):
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(self.v(*a))
            t.SetEnd(self.v(*b))
            t.SetWidth(mm(ancho))
            t.SetLayer(COBRE)
            t.SetNet(self.red[red])
            self.b.Add(t)

    def texto(self, t, x, y, tam, trazo, giro=0):
        """texto de cobre: se lee derecho mirando el lado del cobre"""
        k = pcbnew.PCB_TEXT(self.b)
        k.SetText(t)
        k.SetLayer(COBRE)
        k.SetTextSize(pcbnew.VECTOR2I(mm(tam), mm(tam)))
        k.SetTextThickness(mm(trazo))
        k.SetMirrored(True)
        k.SetTextAngleDegrees(giro)
        k.SetPosition(self.v(x, y))
        self.b.Add(k)
        return k

    def contorno(self, pts):
        for a, b in zip(pts, pts[1:] + pts[:1]):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(self.v(*a))
            s.SetEnd(self.v(*b))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(mm(0.05))
            self.b.Add(s)

    def guardar(self):
        caja = self.b.GetBoardEdgesBoundingBox()
        self.b.GetDesignSettings().SetAuxOrigin(pcbnew.VECTOR2I(caja.GetLeft() + mm(0.025), caja.GetBottom() - mm(0.025)))
        pcbnew.SaveBoard(self.archivo, self.b)


# ------------------------------------------------------------------ placa principal
def principal(M, **datos):
    """Coordenadas mirando el cuadro de frente = lado de los componentes. El cobre queda atras."""
    p = Placa(a_kicad=KICAD_PRINCIPAL, **datos)
    na, sen, pl, pa, al = M['nano'], M['lectura'], M['placa_principal'], M['pantalla'], M['alimentacion']
    p.contorno([tuple(q) for q in pl['contorno']])
    for i, q in enumerate(pl['agujeros_m3']):
        p.pieza('H%d' % (i + 1), *q)

    # --- donde esta cada pata
    IZQ, DER, PASO = na['fila_izquierda_x'], na['fila_derecha_x'], na['paso']
    yn = lambda pin: na['primer_pin_y'] + (15 - pin if pin <= 15 else pin - 16) * PASO     # y de una pata del Nano
    a = math.radians(sen['angulo'])
    nx, ny = -abs(math.sin(a)), -math.cos(a)                    # del centro del sensor hacia el colector
    S = {int(k): v for k, v in sen['sensores_xy'].items()}
    col = {b: (S[b][0] + 1.27 * nx, S[b][1] + 1.27 * ny) for b in S}
    emi = {b: (S[b][0] - 1.27 * nx, S[b][1] - 1.27 * ny) for b in S}
    UX, UY = M['zonas_placa']['uln2003']['centro']
    u1, u9 = UX - 3.81, UX + 3.81                               # filas 1-8 y 16-9
    yu = lambda pin: UY + (3.5 - (pin - 1 if pin <= 8 else 16 - pin)) * PASO
    JX, JY = M['zonas_placa']['conector_motor']['centro'][0], M['zonas_placa']['conector_motor']['centro'][1] + 0.525
    oled = [pa['conector_xy'][k] for k in ('GND', 'VCC', 'SCL', 'SDA')]
    OY = oled[0][1]
    A, B = M['pulsadores']['A'], M['pulsadores']['B']
    MAS, MENOS = al['patas_xy']['centro'], al['patas_xy']['manga']                          # la ficha de 5 V
    B5, BM = CABLES['J3'][1], CABLES['J3'][2]                   # cables del brazo: + y -
    L5, LG, LD, LC, LL = (PATITAS[k] for k in range(1, 6))      # patitas de las luces: 5 V, GND, DIN, CLK y LOAD
    P0, P1 = CABLES['P1'][1], CABLES['P1'][2]                   # puente de alambre de los 5 V
    RX, RY = P1[0], -36.0                                       # fila de resistencias: el comun, y a su izquierda bit 0 ... bit 7
    xr = {b: RX - PASO * (b + 1) for b in S}
    YL, YD, Y5, YC = -77.3, -79.2, -81.27, -82.8                # LOAD, DIN, 5 V y CLK: van juntas hacia la izquierda y suben a sus patitas
    R8X, R9X, R9Y = 21.6, 34.1, YC - 1.9                        # las de los pulsadores: R8 vertical entre los dos, R9 acostada arriba de B
    CP, CN = (51.6, -45.45), (51.6, -48.95)                     # electrolitico: + y -. Su cuerpo pasa justo por arriba del Nano
    CX = 67.8                                                   # capacitor de la pantalla

    # --- piezas
    p.pieza('U1', na['centro_x'], yn(8))
    p.pieza('U2', UX, UY)
    for b in S:
        p.pieza('Q%d' % b, S[b][0], S[b][1], math.degrees(math.atan2(nx, -ny)))
    p.pieza('RN1', RX, RY, 180)
    p.pieza('J5', al['centro_x'], al['frente_y'])
    p.pieza('P1', *P0)
    p.pieza('J1', JX, JY)
    p.pieza('J2', (oled[0][0] + oled[3][0]) / 2, OY)
    p.gota('JP1', *oled[0])
    p.gota('JP2', *oled[1])
    p.pieza('SW1', *A)
    p.pieza('SW2', *B, 180)                                     # al reves que SW1: su GND queda del lado de la ficha
    p.pieza('J3', *B5)
    p.pieza('J4', *L5)
    p.pieza('R8', R8X, YD, 270)
    p.pieza('R9', R9X, R9Y, 180)
    p.pieza('C2', CP[0], (CP[1] + CN[1]) / 2)
    dy = PAD / 2 + HUECO_PUENTE + BARRA_PUENTE / 2              # barras de los puentes de la pantalla
    y5, yg = OY + dy + 0.25, OY - dy - 0.25
    p.pieza('C1', CX, OY + PASO, 270)

    # --- 5 V: de la ficha a las luces y, por el puente de alambre, al electrolitico. De ahi pasa por arriba del Nano
    XD, YT = 67.4, -50.5
    p.pista('+5V', 2.0, MAS, P0)
    p.pista('+5V', 1.2, P0, (P0[0] + P0[1] - Y5, Y5), (L5[0], Y5), L5)
    p.pista('+5V', 2.0, P1, (P1[0], CP[1]), CP)
    p.pista('+5V', 1.6, CP, (51.9, CP[1]), (51.9 + CP[1] - YT, YT), (XD - 1.0, YT))
    p.pista('+5V', 1.6, (P1[0], CP[1]), (RX, RY))
    p.pista('+5V', 1.6, (XD - 1.0, YT), (XD, YT), (XD, yn(27)), (DER, yn(27)))
    p.pista('+5V', 1.6, (XD, YT), (68.7, -49.2), B5)
    p.pista('+5V', 1.6, (JX + 5, -49.2), (JX + 5, JY))
    p.pista('+5V', 1.2, B5, (84.9, -49.2), (86.3, -50.6), (86.3, 32.7 - 86.3), (93.3, 32.7 - 93.3), (93.3, -91.7),
            (93.3 + yu(9) + 91.7, yu(9)), (u9, yu(9)))
    p.pista('+5V', 1.2, (XD, y5), (oled[0][0] - 1.44, y5))

    # --- GND: de la ficha sale una pista ancha por el borde de abajo. A la derecha, el ULN2003A y, por debajo del
    #     Nano, todo lo demas; a la izquierda, pulsadores, sensores y luces
    YB, XT = -94.4, na['centro_x']
    xb, xa = B[0] + 2.25, A[0] - 2.25
    p.pista('GND', 2.4, MENOS, (MENOS[0], YB))
    p.pista('GND', 2.0, (xb, YB), (u1 - 1.4, YB), (u1, yu(8)))
    p.pista('GND', 2.4, (XT, YB), (XT, CN[1] - (XT - CN[0]) - 1.0))
    p.pista('GND', 1.6, CN, (CN[0], CN[1] - 1.0), (XT, CN[1] - (XT - CN[0]) - 1.0))
    p.pista('GND', 1.6, (IZQ, yn(4)), (XT, yn(4)))
    p.pista('GND', 1.6, (DER, yn(29)), (XT, yn(29)))
    p.pista('GND', 1.2, (XT, yn(26)), (DER, yn(26)), (66.0, yn(26)), (66.0 + yn(26) - yg, yg), (oled[0][0] - 1.44, yg))
    p.pista('GND', 1.6, (xb, YB), (xb, B[1] + 3.25))
    p.pista('GND', 1.6, (xb, A[1]), (xa, A[1]))
    p.pista('GND', 1.6, (xa, A[1] - 3.25), (xa, A[1] + 3.25))
    p.pista('GND', 1.6, *[emi[b] for b in range(7, -1, -1)])
    p.pista('GND', 1.6, emi[7], (16.1, emi[7][1] + (emi[7][0] - 16.1) * abs(math.tan(a))),
            (7.5, emi[7][1] + (emi[7][0] - 16.1) * abs(math.tan(a)) - 8.6), (7.5, -75.0), (xa, -75.0 - (xa - 7.5)), (xa, A[1] + 3.25))

    p.pista('GND', 1.2, (7.5, LG[1]), LG)

    # --- los ocho sensores: cada uno pasa por su resistencia y baja en orden hasta D2 ... D9
    XB, YR = IZQ - 0.93, RY + 2.5                               # donde cada diagonal llega a su pata, y donde baja derecho a la fila
    for b in range(8):
        p.pista('BIT%d' % b, 1.0, col[b], (col[b][0], YR + abs(col[b][0] - xr[b])), (xr[b], YR), (xr[b], RY))
        p.pista('BIT%d' % b, 1.0, (xr[b], RY), (xr[b], yn(5 + b) + XB - xr[b]), (XB, yn(5 + b)), (IZQ, yn(5 + b)))

    # --- luces y pulsadores. R8 y R9 hacen ademas de puente: por debajo pasan las pistas que les quedan en el camino
    for red, pin, k, yh, xy in (('LOAD', 13, -38.1, YL, LL), ('DIN', 14, -40.45, YD, LD)):                                  # diagonal x + y = k
        p.pista(red, 0.8, (IZQ, yn(pin)), (k - yn(pin), yn(pin)), (k - yh, yh), (xy[0] + 0.6, yh), (xy[0], yh + 0.6), xy)
    xl, ym = 42.95, (MAS[1] + MENOS[1]) / 2                     # pasa entre la pata suelta de la ficha y las otras dos
    p.pista('CLK', 0.8, (IZQ, yn(15)), (xl + 0.95, yn(15)), (xl, yn(15) + 0.95), (xl, ym - 0.95), (xl - 0.95, ym), (R9X + 1.25, ym),
            (R9X + 0.3, ym + 0.95), (R9X + 0.3, R9Y - 0.3), (R9X, R9Y), (R9X, YC - 0.6), (R9X - 0.6, YC), (LC[0] + 0.6, YC), (LC[0], YC + 0.6), LC)
    xa2, xb1, y8 = A[0] + 2.25, B[0] - 2.25, A[1] + 3.25
    p.pista('PULS_A', 0.8, (R8X, YD - 7.62), (xa2, YD - 7.62), (xa2, y8))
    p.pista('PULS_B', 0.8, (R9X - 7.62, R9Y), (xb1, R9Y - xb1 + R9X - 7.62), (xb1, y8))

    # --- entradas del ULN2003A y pantalla
    for i, pin in enumerate((22, 21, 20, 19)):
        p.pista('IN%d' % (i + 1), 1.0, (DER, yn(pin)), (u1, yu(i + 1)))
    p.pista('LED_IR', 1.0, (DER, yn(16)), (66.9, yn(16)), (68.6, yn(16) + 1.7), (68.6, yu(5) - 1.3), (69.9, yu(5)), (u1, yu(5)))
    p.pista('SCL', 1.0, (DER, yn(24)), (oled[2][0] - 2.72, yn(24)), (oled[2][0], yn(24) + 2.72), tuple(oled[2]))
    p.pista('SDA', 1.0, (DER, yn(23)), (oled[3][0] - 3.06, yn(23)), (oled[3][0], yn(23) + 3.06), tuple(oled[3]))

    # --- salidas del ULN2003A: suben por la derecha y entran al conector por abajo, sin cruzarse
    #     (corredor vertical, diagonal x + y = k, altura del tramo horizontal, diagonal final)
    filas = ((16, 84.7, 1.4, 20.89, -61.35), (15, 86.5, 1.6, 23.37, -59.6), (14, 88.3, 1.8, 25.84, -57.85), (13, 90.1, 2.0, 28.32, -56.1))
    for i, (pin, xc, ch, k, yh) in enumerate(filas):
        xj = JX + 2.5 * (i - 2)
        kj = xj + JY - 1.225
        p.pista('OUT%d' % (i + 1), 1.2, (u9, yu(pin)), (xc - ch, yu(pin)), (xc, yu(pin) + ch), (xc, k - xc), (k - yh, yh), (kj - yh, yh),
                (xj, kj - xj), (xj, JY))
    p.pista('OUT5', 0.8, (u9, yu(12)), (89.5, yu(12)), (91.7, yu(12) + 2.2), (91.7, 30.51 - 91.7), (BM[0], 30.51 - BM[0]), BM)

    # --- textos de cobre
    p.texto('GRAY v' + datos['rev'], 16.6, -45.0, 2.3, 0.5)
    return p


# ------------------------------------------------------------------ placa del brazo
def brazo(M, ramas, **datos):
    """(d, t): en KiCad se ve el lado de los LED, que en el cuadro miran al disco. El cobre queda hacia quien mira."""
    p = Placa(a_kicad=KICAD_BRAZO, **datos)
    br = M['brazo']
    (d0, d1), an = br['placa']['d'], br['placa']['ancho']
    p.contorno([(d0, -an / 2), (d1, -an / 2), (d1, an / 2), (d0, an / 2)])
    D = {int(k): v for k, v in br['led_distancia_al_pivote_por_bit'].items()}
    for b, d in D.items():
        p.pieza('LED%d' % b, d, 0)
    p.pieza('J11', *CABLES['J11'][1])
    A, K = {b: d + 1.27 for b, d in D.items()}, {b: d - 1.27 for b, d in D.items()}
    T5, TO = 5.1, -2.6                                          # pista de 5 V y pista de salida
    TR, TP = 3.05, 4.1                                          # patas de cada resistencia: la del LED y la de 5 V
    C5, CM = CABLES['J11'][1], CABLES['J11'][2]
    for i, (a, b) in enumerate(ramas):
        xr = A[a] + 2.0                                         # corrida hacia la punta: asi el cuerpo no toca la pestana del LED
        p.pieza('R%d' % (11 + i), xr - 7.62, TP)
        p.pista('+5V', 1.2, (xr - 7.62, TP), (xr - 7.62, T5))
        p.pista('R%d%d' % (a, b), 1.2, (xr, TR), (A[a], TR - 2.0), (A[a], 0))
        p.pista('M%d%d' % (a, b), 1.2, (K[a], 0), (A[b], 0))
        p.pista('OUT5', 1.2, (K[b], 0), (K[b], TO))
    p.pista('+5V', 1.2, (A[ramas[0][0]] + 2.0 - 7.62, T5), (C5[0] + T5 - C5[1], T5), C5)
    p.pista('OUT5', 1.2, (K[ramas[0][1]], TO), (CM[0], TO), CM)
    p.texto('BRAZO v' + datos['rev'], 37.0, -4.65, 1.5, 0.35)
    return p


# ------------------------------------------------------------------ placa de las luces
def luces(M, **datos):
    """Coordenadas mirando el cuadro de frente = lado de los componentes. El cobre queda atras, mirando a la placa principal.

    Los segmentos del chip bajan en abanico hasta los anodos. Los catodos blancos se juntan abajo de todo; los rojos, en
    cuatro grupos unidos por los puentes de alambre, que saltan por encima de lo que les queda en el camino."""
    p = Placa(a_kicad=KICAD_LUCES, **datos)
    pl, lu = M['placa_luces'], M['luces']
    p.contorno([tuple(q) for q in pl['contorno']])
    for i, q in enumerate(pl['agujeros_m3']):
        p.pieza('H%d' % (21 + i), *q)
    X, DX = ({int(b): v for b, v in d.items()} for d in (lu['x_por_bit'], pl['led']['blanco_dx']))
    LB, LR = {b: X[b] + DX[b] for b in X}, {b: X[b] - DX[b] for b in X}
    CX, CY = pl['chip']['centro']
    xs = lambda pin: CX + ((6.5 - pin) if pin <= 12 else (pin - 18.5)) * 2.54           # pata 1 arriba a la derecha, 13 abajo a la izquierda
    AR, AB = CY + 3.81, CY - 3.81                               # fila de arriba (1 a 12) y de abajo (13 a 24)
    AN, CA = lu['y'] + 1.27, lu['y'] - 1.27                     # anodos arriba, catodos abajo
    N1, N2, N3 = AN + 1.85, AN + 3.15, AN + 4.45                # tres carriles entre los anodos y el chip
    BR, BB, YP, YB = CA - 1.85, CA - 3.15, CA - 1.18, CA + 0.67       # carril rojo, carril blanco, puentes, y union de cada par de blancos
    L5, LG, LD, LC, LL = (PATITAS[k] for k in range(1, 6))      # 5 V, GND, DIN, CLK y LOAD

    # --- piezas
    p.pieza('U3', CX, CY, 270)
    for b in X:
        p.pieza('LB%d' % b, LB[b], lu['y'], 90)
        p.pieza('LR%d' % b, LR[b], lu['y'], 90)
    RY, KX, K5, KG = AB - 3.42, pl['capacitor']['centro'][0], L5[1], L5[1] + 5.08
    p.pieza('R21', xs(20), RY, 180)
    p.pieza('C21', KX, K5, 90)
    p.pieza('J21', *L5)
    JX, JY = -11.6, AR - 2.22                                   # puente largo: del chip a los catodos rojos, por arriba de todo
    p.pieza('P21', JX, JY, 270)
    MB = (-62.3, -28.97, 4.37)                                  # entre los dos blancos de cada par: ahi bajan al carril blanco
    for k, x in enumerate(MB):
        p.pieza('P%d' % (22 + k), x - 2.54, YP)

    # --- anodos: los de la izquierda, 7 a 4, y los de la derecha, 3 a 0
    for b in X:
        p.pista('LUZ%d' % b, 0.8, (LB[b], AN), (LR[b], AN))
    d = 0.15                                                    # un pasito derecho antes de doblar: asi pasan a mas de medio milimetro de la pata de al lado
    p.pista('LUZ4', 0.8, (xs(17), AB), (xs(17), AB - d), (xs(17) - 1.85, AB - d - 1.85), (xs(17) - 1.85, AN), (LB[4], AN))
    p.pista('LUZ5', 0.8, (xs(16), AB), (xs(16), AB - d), (xs(16) - 4.48 + d, N1), (-41.5, N1), (-43.35, AN), (LR[5], AN))
    p.pista('LUZ6', 0.8, (xs(15), AB), (xs(15), AB - d), (xs(15) - 3.18 + d, N2), (-44.5, N2), (-45.8, N1), (-58.2, N1), (-60.05, AN), (LB[6], AN))
    p.pista('LUZ7', 0.8, (xs(14), AB), (xs(14), AB - 0.6), (xs(14) - 1.28, N3), (-45.04, N3), (-46.34, N2), (-58.74, N2), (-60.04, N1),
            (-74.9, N1), (-76.75, AN), (LR[7], AN))
    p.pista('LUZ3', 0.8, (xs(20), AB), (xs(20), AB - d), (xs(20) + 1.85, AB - d - 1.85), (xs(20) + 1.85, AN), (LB[3], AN))
    p.pista('LUZ2', 0.8, (xs(21), AB), (xs(21), AB - d), (xs(21) + 4.48 - d, N1), (-16.44, N1), (-14.59, AN), (LR[2], AN))
    p.pista('LUZ1', 0.8, (xs(22), AB), (xs(22), AB - d), (xs(22) + 3.18 - d, N2), (-13.44, N2), (-12.14, N1), (0.26, N1), (2.11, AN), (LB[1], AN))
    p.pista('LUZ0', 0.8, (xs(23), AB), (xs(23), AB - 0.6), (xs(23) + 1.28, N3), (-12.9, N3), (-11.6, N2), (0.8, N2), (2.1, N1),
            (16.96, N1), (18.81, AN), (LR[0], AN))

    # --- blancos: del chip dan la vuelta por la punta izquierda y siguen por abajo de todo
    p.pista('BLANCOS', 0.8, (xs(11), AR), (xs(11), AR - 1.72), (xs(11) - 0.6, AR - 2.32), (-44.9, AR - 2.32), (-45.5, AR - 2.92), (-45.5, N3 + 1.38),
            (-46.88, N3), (-59.28, N3), (-60.58, N2), (-75.44, N2), (-76.74, N1), (-90.9, N1), (-91.4, N1 - 0.5), (-91.4, CA + 0.5), (-90.9, CA), (LB[7], CA))
    p.pista('BLANCOS', 0.8, (LB[7], CA), (LB[7], BB + 0.52), (LB[7] + 0.52, BB), (LB[0] - 0.52, BB), (LB[0], BB + 0.52), (LB[0], CA))
    for (a, b), x in zip(((6, 5), (4, 3), (2, 1)), MB):
        p.pista('BLANCOS', 0.8, (LB[a], CA), (LB[a] + 0.67, YB), (LB[b] - 0.67, YB), (LB[b], CA))
        p.pista('BLANCOS', 0.8, (x, YB), (x, BB))

    # --- rojos: cuatro pares, y de par a par pasan por abajo del blanco vecino hasta el puente
    p.pista('ROJOS', 0.8, (xs(2), AR), (xs(2), JY + 0.6), (xs(2) + 0.6, JY), (JX, JY))
    for a, b in ((7, 6), (5, 4), (3, 2), (1, 0)):
        p.pista('ROJOS', 0.8, (LR[a], CA), (LR[b], CA))
    for a, b, x in ((6, 5, MB[0]), (4, 3, MB[1]), (2, 1, MB[2])):
        for q, s in ((a, 1), (b, -1)):                          # a la izquierda del puente y a la derecha, en espejo
            p.pista('ROJOS', 0.8, (LR[q], CA), (LR[q] + 1.85 * s, BR), (x - 4.6 * s, BR), (x - 3.93 * s, YP), (x - 2.54 * s, YP))

    # --- alimentacion y datos, del chip a las patitas
    p.pista('+5V', 1.2, (xs(19), AB), (xs(19), K5), L5)
    p.pista('+5V', 1.2, (xs(19), AB), (xs(19), AB - 2.0), (xs(19) + 1.42, RY), (xs(20), RY))
    p.pista('ISET', 0.8, (xs(18), AB), (xs(18), AB - 2.0), (xs(18) - 1.42, RY), (xs(17), RY))
    YG = AR + 2.05
    for pin in (4, 9):
        p.pista('GND', 1.2, (xs(pin), AR), (xs(pin), YG))
    p.pista('GND', 1.2, (xs(9), YG), (-8.3, YG), (-8.3 + YG - LG[1], LG[1]), LG)
    p.pista('GND', 1.2, (KX, LG[1]), (KX, KG))
    p.pista('LOAD', 0.8, (xs(12), AR), (xs(12), LL[1] - 0.6), (xs(12) + 0.6, LL[1]), LL)
    p.pista('CLK', 0.8, (xs(13), AB), (xs(13), K5 + 0.9), (xs(13) + 0.6, K5 + 1.5), (-10.2, K5 + 1.5), (-9.85, K5 + 1.85), (-1.0, K5 + 1.85),
            (-1.0 + LC[1] - K5 - 1.85, LC[1]), LC)
    p.pista('DIN', 0.8, (xs(1), AR), (-10.3, AR), (-10.3 + AR - K5 - 3.2, K5 + 3.2), (-4.5, K5 + 3.2), (-4.5 + LD[1] - K5 - 3.2, LD[1]), LD)
    p.texto('LUCES v' + datos['rev'], 12.0, -67.75, 2.0, 0.45)
    return p
