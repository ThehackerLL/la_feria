"""Pestañas que se pueden ocultar (Configuración → Pestañas).

Es algo SOLO VISUAL y de cada PC: se guarda en ajustes.json (fuera de la base de
datos, igual que la carpeta de respaldos), así que restaurar un respaldo no lo
cambia y cada computadora puede tener su propio menú. Ocultar una pestaña no
borra nada: los datos y el resto del programa siguen funcionando.

Ventas y Configuración nunca se pueden ocultar.

Aparte, guarda qué clave abre cada pestaña: la de administración, la de stock,
una clave propia de esa pestaña, o ninguna. Eso sí va en la BASE DE DATOS (no
en ajustes.json), porque las claves viven ahí. Se elige en Configuración, en la
zona oculta; Ventas no entra en esto porque ya se entra con el usuario.
"""
import json

from app.servicios import respaldos, seguridad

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


# ------------------------------------------------------------ claves por pestaña
# Toda pestaña menos Ventas (esa ya entra con el usuario) puede pedir una clave.
# Se elige en Configuración → zona oculta. Se guarda en la BASE DE DATOS, así
# vale para cualquier PC y un respaldo la conserva.
CON_CLAVE = ("Gastos", "Compras", "Inventario", "Envíos", "Crédito",
             "Proveedores", "Clientes", "Huella digital", "Caja y reportes",
             "Configuración")
POR_DEFECTO = {
    "Inventario": seguridad.ROL_STOCK,
    "Compras": seguridad.ROL_STOCK,
    "Proveedores": seguridad.ROL_STOCK,
    "Clientes": seguridad.ROL_ADMIN,
    "Huella digital": seguridad.ROL_ADMIN,
    "Caja y reportes": seguridad.ROL_ADMIN,
}
SIN_CLAVE = ""
_AJUSTE = "pestanas_roles"


def _guardados():
    try:
        datos = json.loads(seguridad.leer_ajuste(_AJUSTE) or "{}")
    except ValueError:
        return {}
    return datos if isinstance(datos, dict) else {}


def rol_de(nombre):
    """Qué clave abre esa pestaña hoy, o None si entra cualquiera."""
    if nombre not in CON_CLAVE:
        return None
    rol = _guardados().get(nombre, POR_DEFECTO.get(nombre, SIN_CLAVE))
    return rol or None


def pide_clave(nombre):
    """True si la pestaña pide clave al entrar."""
    return rol_de(nombre) is not None


def poner_rol(nombre, rol):
    """Elige qué clave abre esa pestaña. `rol` vacío o None = sin clave.

    Quien lo llama debe haber comprobado antes la clave de administración."""
    if nombre not in CON_CLAVE:
        raise ValueError("Esa pestaña no lleva clave.")
    rol = rol or SIN_CLAVE
    if rol and rol != seguridad.ROL_ADMIN and rol != seguridad.ROL_STOCK \
            and rol != seguridad.rol_propio(nombre):
        raise ValueError("Esa clave no es de esta pestaña.")
    guardados = dict(_guardados())
    if rol == POR_DEFECTO.get(nombre, SIN_CLAVE):
        guardados.pop(nombre, None)
    else:
        guardados[nombre] = rol
    seguridad.guardar_ajuste(_AJUSTE, json.dumps(guardados, ensure_ascii=False))