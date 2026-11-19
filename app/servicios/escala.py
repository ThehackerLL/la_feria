"""Tamaño del programa (Configuración → Tamaño del programa).

Agranda todo el programa por igual (letra, botones, tablas). Es algo SOLO VISUAL
y de cada PC: se guarda en ajustes.json, igual que las pestañas ocultas. Se
aplica al abrir el programa.
"""
from app.servicios import respaldos

OPCIONES = (100, 115, 130)
_CLAVE = "tamano_programa"


def porcentaje():
    """Porcentaje elegido en esta PC (100 si no se eligió nada)."""
    valor = respaldos.leer_ajustes().get(_CLAVE, 100)
    return valor if valor in OPCIONES else 100


def factor():
    """1.0, 1.15 o 1.3."""
    return porcentaje() / 100


def poner(porcentaje_nuevo):
    if porcentaje_nuevo not in OPCIONES:
        raise ValueError("Ese tamaño no existe.")
    ajustes = respaldos.leer_ajustes()
    if porcentaje_nuevo == 100:
        ajustes.pop(_CLAVE, None)
    else:
        ajustes[_CLAVE] = porcentaje_nuevo
    respaldos.guardar_ajustes(ajustes)


# Lo que el programa necesita (sin agrandar) para verse completo.
ALTO_NECESARIO = 700        # alto útil de la ventana
MARGEN_VERTICAL = 70        # barra de tareas + barra de título de Windows


def cabe(porcentaje_nuevo, ancho_pantalla, alto_pantalla, ancho_barra):
    """¿Entra el programa en la pantalla con ese tamaño?

    ancho_barra: ancho de la barra de pestañas a tamaño normal (100 %)."""
    if porcentaje_nuevo == 100:
        return True                      # el tamaño normal siempre se ofrece
    f = porcentaje_nuevo / 100
    return ((alto_pantalla - MARGEN_VERTICAL) / f >= ALTO_NECESARIO
            and ancho_pantalla / f >= ancho_barra + 40)