"""Datos de la tienda: nombre, dirección y teléfono.

El nombre se ve en la barra, en el título de la ventana, en el ingreso y en
los Excel. Los tres salen en la cabecera de la nota de venta que se le da al
cliente, así que son de la tienda que compró el programa, no de «La Feria».

Se guardan en la base de datos (no en el programa): quien compra el programa
los pone la primera vez y puede cambiarlos en Configuración. La dirección y el
teléfono son opcionales: si están vacíos, la nota de venta simplemente no los
muestra. Si todavía no hay nombre guardado se usa `config.NOMBRE_TIENDA`
(«LA FERIA»), que es lo que pasa con una base creada antes de existir el dato.

La tabla se crea sola (CREATE TABLE IF NOT EXISTS).
"""
import re

from app import config
from app.servicios.inventario import _usar

MAX_NOMBRE = 40
MAX_DIRECCION = 80
MAX_TELEFONO = 30

_TABLA = """
CREATE TABLE IF NOT EXISTS tienda_ajustes (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
)
"""


def _preparar(con):
    con.execute(_TABLA)
    return con


def validar_nombre(nombre):
    """Devuelve el nombre limpio (sin espacios de más) o falla con ValueError."""
    limpio = " ".join(str(nombre or "").split())
    if not limpio:
        raise ValueError("Escribe el nombre de la tienda.")
    if len(limpio) > MAX_NOMBRE:
        raise ValueError(f"El nombre de la tienda es muy largo "
                         f"(máximo {MAX_NOMBRE} letras).")
    return limpio


def validar_direccion(direccion):
    """Devuelve la dirección limpia, o '' si no se puso. Falla si es muy larga."""
    limpia = " ".join(str(direccion or "").split())
    if len(limpia) > MAX_DIRECCION:
        raise ValueError(f"La dirección es muy larga "
                         f"(máximo {MAX_DIRECCION} letras).")
    return limpia


def validar_telefono(telefono):
    """Devuelve el teléfono limpio, o '' si no se puso.

    Se acepta como lo escriba la tienda («987 654 321», «(01) 423-5566»): es
    para mostrarlo en la nota de venta, no para llamar desde el programa.
    """
    limpio = " ".join(str(telefono or "").split())
    if not limpio:
        return ""
    if len(limpio) > MAX_TELEFONO:
        raise ValueError(f"El teléfono es muy largo "
                         f"(máximo {MAX_TELEFONO} caracteres).")
    if len(re.sub(r"[^0-9]", "", limpio)) < 6:
        raise ValueError("Teléfono de la tienda: escribe al menos 6 números, "
                         "por ejemplo 987654321.")
    if not re.fullmatch(r"[0-9+()\-. ]+", limpio):
        raise ValueError("Teléfono de la tienda: usa solo números, espacios y "
                         "los signos + ( ) - .")
    return limpio


def _leer(clave, con=None):
    with _usar(con) as c:
        _preparar(c)
        fila = c.execute("SELECT valor FROM tienda_ajustes WHERE clave = ?",
                         (clave,)).fetchone()
        return fila["valor"] if fila else ""


def _guardar(clave, valor, con=None):
    with _usar(con) as c:
        _preparar(c)
        c.execute("INSERT INTO tienda_ajustes (clave, valor) VALUES (?, ?) "
                  "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
                  (clave, valor))


def direccion(con=None):
    """La dirección de la tienda, o '' si no se puso."""
    return _leer("direccion", con)


def telefono(con=None):
    """El teléfono de la tienda, o '' si no se puso."""
    return _leer("telefono", con)


def guardar_direccion(nueva, con=None):
    """Guarda la dirección (puede quedar vacía) y la devuelve ya limpia."""
    limpia = validar_direccion(nueva)
    _guardar("direccion", limpia, con)
    return limpia


def guardar_telefono(nuevo, con=None):
    """Guarda el teléfono (puede quedar vacío) y lo devuelve ya limpio."""
    limpio = validar_telefono(nuevo)
    _guardar("telefono", limpio, con)
    return limpio


def datos(con=None):
    """Los tres datos juntos, como los usa la nota de venta."""
    return {"nombre": nombre(con), "direccion": direccion(con),
            "telefono": telefono(con)}


def hay_nombre(con=None):
    """True si ya se guardó un nombre de tienda."""
    with _usar(con) as c:
        _preparar(c)
        return c.execute("SELECT 1 FROM tienda_ajustes WHERE clave = 'nombre'"
                         ).fetchone() is not None


def nombre(con=None):
    """El nombre de la tienda (o «LA FERIA» si nunca se guardó uno)."""
    with _usar(con) as c:
        _preparar(c)
        fila = c.execute("SELECT valor FROM tienda_ajustes WHERE clave = 'nombre'"
                         ).fetchone()
        return fila["valor"] if fila else config.NOMBRE_TIENDA


def guardar_nombre(nuevo, con=None):
    """Guarda el nombre de la tienda y lo devuelve ya limpio."""
    limpio = validar_nombre(nuevo)
    with _usar(con) as c:
        _preparar(c)
        c.execute("INSERT INTO tienda_ajustes (clave, valor) VALUES ('nombre', ?) "
                  "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
                  (limpio,))
    return limpio