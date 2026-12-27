# -*- coding: utf-8 -*-
"""Archivos de proyecto de KiCad con las reglas del acuerdo ya cargadas."""
import json
import os

from huellas import LIB, n

# Reglas de comun/acuerdo-tecnico.md, seccion 4, en milimetros
PISTA, PISTA_POTENCIA, SEPARACION, BORDE, ARO = 0.8, 1.2, 0.5, 0.8, 0.45
MECHAS = (0.8, 1.0, 3.2)
RANURAS = (1.2, 3.6)      # ancho y largo maximo de las ranuras de la ficha de 5 V
TORNILLO = 1.9            # cobre lejos del borde de los agujeros M3: ahi apoya la cabeza del tornillo


def reglas():
    r = lambda nombre, condicion, limite: '(rule "%s"\n%s   (constraint %s))\n' % (
        nombre, '   (condition "%s")\n' % condicion if condicion else '', limite)
    return ('(version 1)\n# Reglas para la fresadora: comun/acuerdo-tecnico.md, seccion 4\n'
            + r('Pistas', '', 'track_width (min %smm)' % n(PISTA))
            + r('Pistas de 5 V, GND y motor', "A.hasNetclass('Potencia')", 'track_width (min %smm)' % n(PISTA_POTENCIA))
            + r('Separacion', '', 'clearance (min %smm)' % n(SEPARACION))
            + r('Borde de la placa', '', 'edge_clearance (min %smm)' % n(BORDE))
            + r('Aro de cobre alrededor del agujero', '', 'annular_width (min %smm)' % n(ARO))
            + r('Agujeros', '', 'hole_size (min %smm) (max %smm)' % (n(MECHAS[0]), n(MECHAS[-1])))
            + r('Ranuras de la ficha', "A.memberOfFootprint('J5')", 'hole_size (min %smm) (max %smm)' % tuple(map(n, RANURAS)))
            + r('Ranura suelta de la ficha', "A.memberOfFootprint('J5') || B.memberOfFootprint('J5')", 'edge_clearance (min %smm)' % n(SEPARACION))
            + r('Cabeza de los tornillos', "A.memberOfFootprint('H*')", 'hole_clearance (min %smm)' % n(TORNILLO)))


def escribir(carpeta, nombre, redes_potencia):
    """proyecto, reglas y tablas de bibliotecas"""
    clase = lambda nom, ancho, prio: {
        'name': nom, 'clearance': SEPARACION, 'track_width': ancho, 'via_diameter': 1.9, 'via_drill': 0.8, 'priority': prio,
        'microvia_diameter': 0.3, 'microvia_drill': 0.1, 'diff_pair_gap': SEPARACION, 'diff_pair_via_gap': SEPARACION, 'diff_pair_width': PISTA,
        'bus_width': 12, 'wire_width': 6, 'line_style': 0, 'pcb_color': 'rgba(0, 0, 0, 0.000)', 'schematic_color': 'rgba(0, 0, 0, 0.000)'}
    d = {
        'board': {'design_settings': {
            'defaults': {'copper_line_width': PISTA, 'copper_text_size_h': 2.0, 'copper_text_size_v': 2.0, 'copper_text_thickness': 0.5},
            'meta': {'version': 2},
            'rule_severities': {'missing_courtyard': 'error', 'lib_footprint_issues': 'error', 'lib_footprint_mismatch': 'error',
                                'net_conflict': 'error', 'missing_footprint': 'error', 'extra_footprint': 'error',
                                'footprint_symbol_mismatch': 'error', 'track_dangling': 'error', 'isolated_copper': 'error'},
            'rules': {'max_error': 0.005, 'min_clearance': SEPARACION, 'min_copper_edge_clearance': BORDE, 'min_hole_clearance': SEPARACION,
                      'min_hole_to_hole': SEPARACION, 'min_through_hole_diameter': MECHAS[0], 'min_track_width': PISTA,
                      'min_via_annular_width': ARO, 'min_via_diameter': 1.9, 'min_text_height': 0.8, 'min_text_thickness': 0.08},
            'track_widths': [0.0, PISTA, 1.0, PISTA_POTENCIA, 1.6, 2.0]}},
        'meta': {'filename': nombre + '.kicad_pro', 'version': 3},
        'net_settings': {'classes': [clase('Default', 1.0, 2147483647), clase('Potencia', 1.6, 0)], 'meta': {'version': 5},
                         'netclass_patterns': [{'netclass': 'Potencia', 'pattern': p} for r in redes_potencia for p in (r, '/' + r)]},
        'sheets': [], 'text_variables': {}}
    with open(os.path.join(carpeta, nombre + '.kicad_pro'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(d, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write('\n')
    with open(os.path.join(carpeta, nombre + '.kicad_dru'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(reglas())
    for tabla, tipo, ruta in (('sym-lib-table', 'sym_lib_table', LIB + '.kicad_sym'), ('fp-lib-table', 'fp_lib_table', LIB + '.pretty')):
        with open(os.path.join(carpeta, tabla), 'w', encoding='utf-8', newline='\n') as f:
            f.write('(%s\n  (version 7)\n  (lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/../lib/%s") (options "") (descr "Piezas del cuadro"))\n)\n'
                    % (tipo, LIB, ruta))
