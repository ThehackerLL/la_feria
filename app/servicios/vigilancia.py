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


# ------------------------------------------------------------------ consulta
# Lo que se anota es una frase; para la vista «Acción» (Huella digital) se
# separa en columnas: qué hizo, sobre qué producto o venta, cuántas unidades,
# el monto y un detalle corto.
import re as _re

QUITO, BAJO_PRECIO, DESCUENTO, DESCARTO = (
    "Quitó producto", "Bajó precio", "Descuento", "Venta descartada")
TIPOS = (QUITO, BAJO_PRECIO, DESCUENTO, DESCARTO)

_DINERO = r"S/ ([\d,]+\.\d{2})"
_PATRONES = (
    (QUITO, _re.compile(rf"Quitó de la venta: (.+) · ([\d,]+) unidad(?:es)? · {_DINERO}")),
    (BAJO_PRECIO, _re.compile(rf"Bajó el precio: (.+) · de {_DINERO} a {_DINERO} por unidad")),
    (DESCUENTO, _re.compile(rf"Descuento de {_DINERO} en la venta (\S+) \(cobró {_DINERO}\)")),
    (DESCARTO, _re.compile(rf"Descartó una venta en espera: (.+) · ([\d,]+) unidad(?:es)? · {_DINERO}")),
)


def _num(texto):
    return float(texto.replace(",", ""))


def separar(detalle):
    """De la frase anotada saca {accion, sobre, cantidad, monto, detalle}.
    monto: lo quitado, la rebaja por unidad, el descuento o lo descartado."""
    for tipo, patron in _PATRONES:
        m = patron.fullmatch(detalle.strip())
        if not m:
            continue
        g = m.groups()
        if tipo == QUITO:
            return dict(accion=tipo, sobre=g[0], cantidad=int(_num(g[1])),
                        monto=_num(g[2]), detalle="-")
        if tipo == BAJO_PRECIO:
            antes, despues = _num(g[1]), _num(g[2])
            return dict(accion=tipo, sobre=g[0], cantidad=None,
                        monto=round(antes - despues, 2),
                        detalle=f"De {moneda(antes)} a {moneda(despues)} por unidad")
        if tipo == DESCUENTO:
            return dict(accion=tipo, sobre=f"Venta {g[1]}", cantidad=None,
                        monto=_num(g[0]), detalle=f"Cobró {moneda(_num(g[2]))}")
        return dict(accion=tipo, sobre=f"En espera de {g[0]}",
                    cantidad=int(_num(g[1])), monto=_num(g[2]), detalle="-")
    return dict(accion="Otra", sobre="-", cantidad=None, monto=None,
                detalle=detalle or "-")


def listar(periodo="hoy", hoy=None, con=None):
    """Las acciones del vendedor en Ventas, la más nueva primero, ya separadas
    en columnas (más fecha, vendedor y si fue fuera de horario)."""
    filas = []
    for f in accesos.listar(periodo, hoy, con=con):
        if f["tipo"] != "caja":
            continue
        d = separar(f["detalle"])
        d.update(id=f["id"], fecha=f["fecha"], vendedor=f["usuario"],
                 fuera_horario=accesos._fuera_de_horario(f["fecha"]))
        filas.append(d)
    return filas


def totales(filas):
    """{tipo: (cuántas, monto)} para las tarjetas de arriba."""
    r = {t: [0, 0.0] for t in TIPOS}
    for f in filas:
        if f["accion"] in r:
            r[f["accion"]][0] += 1
            r[f["accion"]][1] += f["monto"] or 0
    return {t: (n, round(m, 2)) for t, (n, m) in r.items()}
