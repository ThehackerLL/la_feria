"""Supervisión de la pestaña Ventas: lo delicado que hace el vendedor queda anotado.

En Ventas el vendedor ve una señal de «Supervisión IA activa» y su nombre.
Cada vez que hace algo con lo que se podría perder plata, el programa lo anota
DE VERDAD (no es solo de adorno) y le muestra un aviso corto:

- quitar un producto de la venta (botón «Quitar línea» o Ctrl+Z),
- vender a un precio más bajo que el de la lista,
- cobrar con descuento,
- descartar una venta en espera.

Se guarda en el mismo registro sellado que los accesos (no se puede borrar ni
editar) y el dueño lo ve en Huella digital → Seguridad, como «Acción» en
«Ventas». Cada función devuelve el texto corto que se le muestra al vendedor.
"""
from app.servicios import accesos
from app.utilidades.formato import entero, moneda

LUGAR = "Ventas"
LARGO_NOMBRE = 15          # en el aviso de pantalla el nombre va recortado
                           # (así cabe aun con la ventana chica)


def _usuario():
    from app.servicios import seguridad
    return seguridad.nombre_usuario() or "-"


def _anotar(detalle, ahora=None, con=None):
    return accesos.registrar("caja", LUGAR, _usuario(), "accion", detalle,
                             ahora, con)


def _corto(nombre):
    nombre = str(nombre)
    return nombre if len(nombre) <= LARGO_NOMBRE else nombre[:LARGO_NOMBRE - 1] + "…"


def _unidades(cantidad):
    return f"{entero(cantidad)} {'unidad' if cantidad == 1 else 'unidades'}"


def quito_producto(nombre, cantidad, precio, ahora=None, con=None):
    """Sacó un producto de la venta antes de cobrar."""
    _anotar(f"Quitó de la venta: {nombre} · {_unidades(cantidad)} · "
            f"{moneda(cantidad * precio)}", ahora, con)
    return f"Registrado: quitaste «{_corto(nombre)}»"


def bajo_precio(nombre, precio_lista, precio, ahora=None, con=None):
    """Si vendió más barato que el precio de la lista, lo anota y devuelve el
    aviso; si no, devuelve None (no anota nada)."""
    if not precio_lista or round(precio, 2) >= round(precio_lista, 2):
        return None
    _anotar(f"Bajó el precio: {nombre} · de {moneda(precio_lista)} a "
            f"{moneda(precio)} por unidad", ahora, con)
    return "Registrado: bajaste el precio"


LARGO_VENDIDO = 12         # letras del primer producto (con espacios) en el aviso


def vendio(nombre):
    """Aviso al cobrar, con el primer producto de la venta: sus 12 primeras
    letras (contando los espacios) y «...» si es más largo. No anota nada:
    la venta ya queda guardada."""
    nombre = str(nombre or "")
    if len(nombre) > LARGO_VENDIDO:
        nombre = nombre[:LARGO_VENDIDO] + "..."
    return f"Registrado: Vendiste: «{nombre}»"


def descuento(numero_venta, monto, total, ahora=None, con=None):
    """Cobró una venta con descuento."""
    if not monto:
        return None
    _anotar(f"Descuento de {moneda(monto)} en la venta {numero_venta} "
            f"(cobró {moneda(total)})", ahora, con)
    return "Venta revisada ✓ · descuento registrado"


def descarto_espera(cliente, unidades, total, ahora=None, con=None):
    """Borró una venta que estaba en espera."""
    _anotar(f"Descartó una venta en espera: {cliente} · {_unidades(unidades)} · "
            f"{moneda(total)}", ahora, con)
    return "Registrado: venta descartada"
