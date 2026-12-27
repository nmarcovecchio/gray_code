# -*- coding: utf-8 -*-
"""Las placas acomodadas en la plancha virgen, y sus Gerber: cobre, contornos y agujeros separados por mecha.

Ya salen vistas desde el cobre, como quedan sobre la fresadora: no hay que espejar nada. El cero esta en la esquina de
abajo a la izquierda. El G-code sale de cam.py; los Gerber son para controlar, y por si alguna vez hace falta otro programa.
"""
import math
import os
import shutil

import pcbnew

mm = pcbnew.FromMM
CERO = pcbnew.VECTOR2I(mm(50), mm(150))          # donde cae el (0, 0) de la fresadora dentro de KiCad


def _acomodar(items, esquina, giro):
    """da vuelta las piezas para verlas desde el cobre y apoya el contorno en `esquina` (milimetros de la fresadora)"""
    o = pcbnew.VECTOR2I(0, 0)
    for i in items:
        i.Flip(o, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        if giro:
            i.Rotate(o, pcbnew.EDA_ANGLE(giro, pcbnew.DEGREES_T))
    borde = [i for i in items if i.GetLayer() == pcbnew.Edge_Cuts]
    pts = [p for i in borde for p in (i.GetStart(), i.GetEnd())]
    izq, abajo = min(p.x for p in pts), max(p.y for p in pts)
    v = pcbnew.VECTOR2I(CERO.x + mm(esquina[0]) - izq, CERO.y - mm(esquina[1]) - abajo)
    for i in items:
        i.Move(v)


def _todo(b):
    return list(b.GetFootprints()) + list(b.GetTracks()) + list(b.GetDrawings())


def armar(partes):
    """partes = [(archivo .kicad_pcb, esquina, giro)] -> placa virgen con todo puesto, vista desde el cobre"""
    b = None
    for archivo, esquina, giro in partes:
        if b is None:
            b = pcbnew.LoadBoard(archivo)
            nuevos = _todo(b)
        else:
            antes = {i.m_Uuid.AsString() for i in _todo(b)}
            pcbnew.PCB_IO_MGR.Load(pcbnew.PCB_IO_MGR.KICAD_SEXP, archivo, b)
            nuevos = [i for i in _todo(b) if i.m_Uuid.AsString() not in antes]
        _acomodar(nuevos, esquina, giro)
    b.GetDesignSettings().SetAuxOrigin(CERO)
    for p in list(b.GetPads()):
        _sin_arcos(b, p)
    return b


def _sin_arcos(b, p):
    """KiCad escribe con arcos los pads ovalados puestos en diagonal. Un trazo redondo da la misma figura y lo entiende
    cualquier programa"""
    ang = p.GetOrientationDegrees() % 180
    if p.GetShape() != pcbnew.PAD_SHAPE_OVAL or min(ang % 90, 90 - ang % 90) < 0.01:
        return
    w, h = p.GetSizeX(), p.GetSizeY()
    if p.GetOffset().x or p.GetOffset().y:
        raise SystemExit('Pad ovalado en diagonal y corrido: falta contemplarlo')
    a = math.radians(ang if w > h else ang + 90)
    k, c = abs(w - h) / 2, p.GetPosition()
    v = pcbnew.VECTOR2I(round(k * math.cos(a)), round(-k * math.sin(a)))
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(c - v)
    t.SetEnd(c + v)
    t.SetWidth(min(w, h))
    t.SetLayer(pcbnew.F_Cu)
    b.Add(t)
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    p.SetSize(pcbnew.VECTOR2I(min(w, h), min(w, h)))


def gerber(b, capa, destino):
    c = pcbnew.PLOT_CONTROLLER(b)
    o = c.GetPlotOptions()
    o.SetOutputDirectory(os.path.dirname(destino))
    for poner, valor in ((o.SetPlotFrameRef, False), (o.SetUseAuxOrigin, True), (o.SetUseGerberX2format, False),
                         (o.SetIncludeGerberNetlistInfo, False), (o.SetUseGerberProtelExtensions, False), (o.SetDisableGerberMacros, True),
                         (o.SetCreateGerberJobFile, False), (o.SetSkipPlotNPTH_Pads, True), (o.SetGerberPrecision, 6), (o.SetMirror, False),
                         (o.SetDrillMarksType, 0), (o.SetSubtractMaskFromSilk, False)):
        poner(valor)
    c.SetLayer(capa)
    c.OpenPlotfile('x', pcbnew.PLOT_FORMAT_GERBER, '')
    hecho = c.GetPlotFileName()
    if not c.PlotLayer():
        raise SystemExit('No se pudo escribir ' + destino)
    c.ClosePlot()
    if os.path.exists(destino):
        os.remove(destino)
    shutil.move(hecho, destino)


def _punto(q):
    """de KiCad a milimetros de la fresadora"""
    return round(pcbnew.ToMM(q.x - CERO.x), 4), round(pcbnew.ToMM(CERO.y - q.y), 4)


def agujeros(b):
    """{diametro: [(x, y)]} en milimetros de la fresadora. Solo los redondos"""
    r = {}
    for p in b.GetPads():
        if p.GetDrillSizeX() and p.GetDrillSizeX() == p.GetDrillSizeY():
            r.setdefault(round(pcbnew.ToMM(p.GetDrillSizeX()), 3), []).append(_punto(p.GetPosition()))
    return r


def ranuras(b):
    """{ancho: [((x, y), (x, y))]}: los centros de las dos puntas de cada agujero alargado"""
    r = {}
    for p in b.GetPads():
        w, h = p.GetDrillSizeX(), p.GetDrillSizeY()
        if w == h:
            continue
        a, k, c = math.radians(p.GetOrientationDegrees() + (0 if w > h else 90)), abs(w - h) / 2, p.GetPosition()
        v = pcbnew.VECTOR2I(round(k * math.cos(a)), round(-k * math.sin(a)))
        r.setdefault(round(pcbnew.ToMM(min(w, h)), 3), []).append((_punto(c - v), _punto(c + v)))
    return r


def _recorrido(pts):
    """de cada agujero al mas cercano, para no pasear"""
    pts, r = sorted(pts), []
    x, y = 0, 0
    while pts:
        q = min(pts, key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)
        pts.remove(q)
        r.append(q)
        x, y = q
    return r


def excellon(d, pts, destino):
    s = ['M48', '; Mecha de %.1f mm, %d agujeros. Vista desde el cobre' % (d, len(pts)), '; FORMAT={-:-/ absolute / metric / decimal}',
         'FMAT,2', 'METRIC', 'T1C%.3f' % d, '%', 'G90', 'G05', 'T1'] + ['X%.3fY%.3f' % p for p in _recorrido(pts)] + ['M30']
    with open(destino, 'w', encoding='ascii', newline='\n') as f:
        f.write('\n'.join(s) + '\n')


def excellon_ranuras(d, lineas, destino):
    s = ['M48', '; Ranuras de %.1f mm de ancho, %d en total. Vista desde el cobre' % (d, len(lineas)), '; FORMAT={-:-/ absolute / metric / decimal}',
         'FMAT,2', 'METRIC', 'T1C%.3f' % d, '%', 'G90', 'G05', 'T1'] + ['X%.3fY%.3fG85X%.3fY%.3f' % (a + b) for a, b in sorted(lineas)] + ['M30']
    with open(destino, 'w', encoding='ascii', newline='\n') as f:
        f.write('\n'.join(s) + '\n')


def juego(carpeta, partes):
    """un juego completo. partes = [(nombre, archivo, esquina, giro)]"""
    if os.path.isdir(carpeta):
        for f in os.listdir(carpeta):
            if f.endswith(('.gbr', '.drl')):
                os.remove(os.path.join(carpeta, f))
    os.makedirs(carpeta, exist_ok=True)
    for nombre, *parte in partes:
        gerber(armar([parte]), pcbnew.Edge_Cuts, os.path.join(carpeta, 'contorno-%s.gbr' % nombre))
    b = armar([p[1:] for p in partes])
    gerber(b, pcbnew.F_Cu, os.path.join(carpeta, 'cobre.gbr'))
    for d, pts in sorted(agujeros(b).items()):
        excellon(d, pts, os.path.join(carpeta, 'agujeros-%.1f.drl' % d))
    for d, lineas in sorted(ranuras(b).items()):
        excellon_ranuras(d, lineas, os.path.join(carpeta, 'ranuras-%.1f.drl' % d))
