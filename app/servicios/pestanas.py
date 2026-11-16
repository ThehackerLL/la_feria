"""Pestañas que se pueden ocultar (Configuración → Pestañas).

Es algo SOLO VISUAL y de cada PC: se guarda en ajustes.json (fuera de la base de
datos, igual que la carpeta de respaldos), así que restaurar un respaldo no lo
cambia y cada computadora puede tener su propio menú. Ocultar una pestaña no
borra nada: los datos y el resto del programa siguen funcionando.

Ventas y Configuración nunca se pueden ocultar.
"""
from app.servicios import respaldos

OCULTABLES = ("Crédito", "Proveedores", "Envíos", "Clientes")
_CLAVE = "pestanas_ocultas"


def ocultas():
    """Nombres de las pestañas ocultas en esta PC (solo las ocultables)."""
    guardadas = respaldos.leer_ajustes().get(_CLAVE, [])
    if not isinstance(guardadas, list):
        return []
    return [n for n in OCULTABLES if n in guardadas]


def esta_oculta(nombre):
    return nombre in ocultas()


def poner_visible(nombre, visible):
    """Muestra u oculta una pestaña. Solo las de OCULTABLES."""
    if nombre not in OCULTABLES:
        raise ValueError("Esa pestaña no se puede ocultar.")
    actuales = set(ocultas())
    if visible:
        actuales.discard(nombre)
    else:
        actuales.add(nombre)
    ajustes = respaldos.leer_ajustes()
    nuevas = [n for n in OCULTABLES if n in actuales]
    if nuevas:
        ajustes[_CLAVE] = nuevas
    else:
        ajustes.pop(_CLAVE, None)
    respaldos.guardar_ajustes(ajustes)