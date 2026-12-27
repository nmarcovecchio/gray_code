# -*- coding: utf-8 -*-
"""El circuito de las tres placas: que piezas llevan y a que red va cada pata.

Es la unica lista: de aca salen el esquema y la placa. Las redes siguen comun/acuerdo-tecnico.md,
secciones 3 y 4. None = pata sin usar.
"""

MM5, GND = '+5V', 'GND'

# pata del Nano -> red (numeracion de KiCad: 1 = TX arriba a la izquierda, USB abajo)
NANO = {
    1: None, 2: None, 3: None, 4: GND,                                                  # TX RX RST GND
    5: 'BIT0', 6: 'BIT1', 7: 'BIT2', 8: 'BIT3', 9: 'BIT4', 10: 'BIT5', 11: 'BIT6', 12: 'BIT7',   # D2 ... D9
    13: 'LOAD', 14: 'DIN', 15: 'CLK',                                                   # D10 D11 D12
    16: 'LED_IR', 17: None, 18: None,                                                   # D13 3V3 AREF
    19: 'IN4', 20: 'IN3', 21: 'IN2', 22: 'IN1',                                         # A0 A1 A2 A3
    23: 'SDA', 24: 'SCL', 25: None, 26: GND,                                            # A4 A5 A6 A7 (A7: paso de GND)
    27: MM5, 28: None, 29: GND, 30: None,                                               # 5V RST GND VIN
}
ULN = {1: 'IN1', 2: 'IN2', 3: 'IN3', 4: 'IN4', 5: 'LED_IR', 6: None, 7: None, 8: GND,
       9: MM5, 10: None, 11: None, 12: 'OUT5', 13: 'OUT4', 14: 'OUT3', 15: 'OUT2', 16: 'OUT1'}

PRINCIPAL = {
    'U1': ('Nano', 'Arduino Nano', NANO),
    'U2': ('DIP16_zocalo', 'ULN2003A', ULN),
    'J5': ('Ficha_5V', '5V 1A', {1: MM5, 2: GND}),                      # la tercera pata de la ficha no se usa
    'P1': ('Puente_alambre', 'PUENTE', {1: MM5, 2: MM5}),
    'J1': ('JST_XH_5', 'MOTOR', {1: 'OUT1', 2: 'OUT2', 3: 'OUT3', 4: 'OUT4', 5: MM5}),
    'J2': ('Zocalo_OLED', 'PANTALLA', {1: 'OLED_1', 2: 'OLED_2', 3: 'SCL', 4: 'SDA'}),
    'J3': ('Cables_brazo', 'BRAZO', {1: MM5, 2: 'OUT5'}),
    'J4': ('Patitas_luces', 'LUCES', {1: MM5, 2: GND, 3: 'DIN', 4: 'CLK', 5: 'LOAD'}),
    'JP1': ('Puente_5V_GND', 'PIN 1 PANTALLA', {1: MM5, 2: 'OLED_1', 3: GND}),
    'JP2': ('Puente_5V_GND', 'PIN 2 PANTALLA', {1: MM5, 2: 'OLED_2', 3: GND}),
    'SW1': ('Pulsador_6x6', 'A', {1: GND, 2: 'PULS_A'}),
    'SW2': ('Pulsador_6x6', 'B', {1: GND, 2: 'PULS_B'}),
    'RN1': ('Fila_8_resistencias', '8x10k', dict([(1, MM5)] + [(_b + 2, 'BIT%d' % _b) for _b in range(8)])),
    'R8': ('Resistencia_7mm', '1k', {1: 'DIN', 2: 'PULS_A'}),            # los pulsadores comparten pata con las luces:
    'R9': ('Resistencia_7mm', '1k', {1: 'CLK', 2: 'PULS_B'}),            # con 1k, apretar uno no pone la salida en corto
    'C1': ('Ceramico_5mm', '100n', {1: MM5, 2: GND}),
    'C2': ('Electrolitico_acostado', '220u', {1: MM5, 2: GND}),
}
for _b in range(8):
    PRINCIPAL['Q%d' % _b] = ('LPT2021', 'LPT2021', {1: 'BIT%d' % _b, 2: GND})
for _i in range(1, 5):
    PRINCIPAL['H%d' % _i] = ('Agujero_M3', 'M3', {})

# Brazo: cuatro ramas iguales 5V -> 100 ohm -> LED -> LED -> OUT5
BRAZO = {'J11': ('Cables_placa', 'A LA PLACA', {1: MM5, 2: 'OUT5'})}
RAMAS = ((7, 6), (5, 4), (3, 2), (1, 0))
for _i, (_a, _b) in enumerate(RAMAS):
    BRAZO['R%d' % (11 + _i)] = ('Resistencia_brazo', '100', {1: MM5, 2: 'R%d%d' % (_a, _b)})
    BRAZO['LED%d' % _a] = ('LED_3mm', 'IR 3mm', {2: 'R%d%d' % (_a, _b), 1: 'M%d%d' % (_a, _b)})
    BRAZO['LED%d' % _b] = ('LED_3mm', 'IR 3mm', {2: 'M%d%d' % (_a, _b), 1: 'OUT5'})

# Luces: un MAX7219 maneja 16 LED como si fueran dos digitos. El digito 0 son los ocho rojos y el 1, los ocho blancos;
# cada segmento prende los dos LED de una misma luz. DIN, CLK y LOAD vienen del Nano
MAX = {1: 'DIN', 2: 'ROJOS', 3: None, 4: GND, 5: None, 6: None, 7: None, 8: None, 9: GND, 10: None, 11: 'BLANCOS', 12: 'LOAD',
       13: 'CLK', 14: 'LUZ7', 15: 'LUZ6', 16: 'LUZ5', 17: 'LUZ4', 18: 'ISET', 19: MM5, 20: 'LUZ3', 21: 'LUZ2', 22: 'LUZ1', 23: 'LUZ0', 24: None}
LUCES = {
    'U3': ('DIP24', 'MAX7219', MAX),
    'R21': ('Resistencia_7mm', '33k', {1: MM5, 2: 'ISET'}),              # fija la corriente de todos los LED: unos 16 mA
    'C21': ('Ceramico_5mm', '100n', {1: MM5, 2: GND}),
    'J21': ('Patitas_placa', 'A LA PLACA', {1: MM5, 2: GND, 3: 'DIN', 4: 'CLK', 5: 'LOAD'}),
    'P21': ('Puente_14mm', 'PUENTE', {1: 'ROJOS', 2: 'ROJOS'}),
    'H21': ('Agujero_M3', 'M3', {}), 'H22': ('Agujero_M3', 'M3', {}),
}
for _i in (22, 23, 24):
    LUCES['P%d' % _i] = ('Puente_5mm', 'PUENTE', {1: 'ROJOS', 2: 'ROJOS'})
for _b in range(8):
    LUCES['LB%d' % _b] = ('LED_3mm_luz', 'blanco', {2: 'LUZ%d' % _b, 1: 'BLANCOS'})
    LUCES['LR%d' % _b] = ('LED_3mm_luz', 'rojo', {2: 'LUZ%d' % _b, 1: 'ROJOS'})

POTENCIA = (MM5, GND, 'OUT1', 'OUT2', 'OUT3', 'OUT4')     # 1,2 mm o mas

# las cinco patitas que unen la principal con la de luces: las dos placas las tienen en el mismo lugar
PATITAS = {1: (18.1, -64.35), 2: (12.9, -57.75), 3: (20.7, -59.9), 4: (15.5, -62.0), 5: (23.3, -55.23)}     # 5 V, GND, DIN, CLK, LOAD
# donde se suelda cada cable: la principal en (x, y) mirando el cuadro de frente, el brazo en (d, t)
CABLES = {
    'J3': {1: (83.9, -49.2), 2: (83.9, -52.9)},                          # al brazo: + y -
    'P1': {1: (39.8, -83.6), 2: (46.0, -60.5)},                          # puente de alambre que lleva los 5 V
    'J11': {1: (15.2, 3.4), 2: (15.2, -3.4)},                            # del brazo a la principal: + y -
}
