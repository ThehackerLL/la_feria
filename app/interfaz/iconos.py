"""Iconos de las pestañas.

Se dibujan con la fuente de iconos que ya trae Windows 10 y 11 (Segoe Fluent
Icons / Segoe MDL2 Assets, la misma de los menús de Windows): no hay que
descargar nada ni pagar licencia. Si en una PC no está esa fuente, las pestañas
siguen igual, solo que sin icono.
"""
import os
from functools import lru_cache

import customtkinter as ctk

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:                      # sin Pillow: pestañas sin icono
    Image = None

_WINDOWS = os.environ.get("WINDIR", "C:/Windows")
FUENTES = (os.path.join(_WINDOWS, "Fonts", "SegoeIcons.ttf"),   # Windows 11
           os.path.join(_WINDOWS, "Fonts", "segmdl2.ttf"))      # Windows 10
_LIENZO = 64          # se dibuja grande y CustomTkinter lo achica (se ve nítido)

# Código del dibujo en la fuente de Windows, por pestaña.
GLIFOS = {
    # Iconos del aviso flotante (componentes.Alerta)
    "Aviso error": 0xEA39,       # ✕ dentro de un círculo
    "Aviso atención": 0xE7BA,    # triángulo con «!»
    "Aviso ok": 0xE930,          # ✓ dentro de un círculo
    # Botones de periodo (Gastos, Huella digital, Reportes, Movimiento)
    "periodo hoy": 0xE8BF,       # calendario de un día
    "periodo 7 días": 0xE8C0,    # calendario por semanas
    "periodo semana": 0xE8C0,
    "periodo este mes": 0xE787,  # calendario del mes
    "periodo mes": 0xE787,
    "periodo año": 0xEC92,       # calendario con reloj (tiempo largo)
    "periodo todas": 0xE81C,     # historial completo
    "Ventas": 0xE7BF,            # carrito
    "Gastos": 0xE8C7,            # tarjeta / dinero que sale
    "Compras": 0xE719,           # bolsa de compras
    "Inventario": 0xE7B8,        # caja
    "Envíos": 0xE724,            # enviar
    "Crédito": 0xE823,           # reloj (cuotas que vencen)
    "Proveedores": 0xE821,       # maletín
    "Clientes": 0xE716,          # personas
    "Huella digital": 0xE928,    # huella
    "Caja y reportes": 0xE9D2,   # gráfico
    "Configuración": 0xE713,     # engranaje
    "Cerrar sesión": 0xF3B1,     # salir
    # Tarjetas de resumen de cada pestaña (se buscan por su título)
    "Venta del día": 0xE7BF,     # carrito
    "Ganancia del día": 0xEAFC,  # flecha que sube
    "Efectivo": 0xE8EF,          # caja registradora / calculadora
    "Digital": 0xE8C7,           # tarjeta (Yape, transferencia, tarjeta)
    "Digital (Yape, Plin, transf., tarjeta)": 0xE8C7,
    "Productos": 0xE7B8,                     # Inventario
    "Unidades en stock": 0xE8FD,
    "Valor del stock (a costo)": 0xE825,
    "Con stock bajo": 0xE814,
    "Clientes guardados": 0xE716,            # Clientes
    "Con compras": 0xE719,
    "Total comprado por todos": 0xE9D2,
    "Total por cobrar": 0xE8C7,              # Crédito
    "Total vencido": 0xE814,
    "Créditos pendientes": 0xE823,
    "Total que debemos": 0xE821,             # Proveedores
    "Proveedores con deuda": 0xE716,
    "Total gastado": 0xE8C7,                 # Gastos
    "Gastos anotados": 0xE8FD,
    "Categoría con más gasto": 0xEB05,
    "Productos vendidos": 0xE7B8,            # Huella digital
    "Total vendido": 0xE7BF,
    "Ganancia": 0xEAFC,
    "Anulados": 0xE711,
    "Cambios": 0xE8AB,
    "Intentos fallidos": 0xE711,             # Huella digital → Seguridad
    "Con el programa bloqueado": 0xE72E,
    "Entradas correctas": 0xE73E,
    "Cambios hechos": 0xE70F,
    "Señales": 0xE814,
    "Gravedad alta": 0xE814,
    "Acción": 0xE890,                       # ojo: lo que hizo el vendedor
    "Productos quitados": 0xE74D,           # tacho
    "Precios bajados": 0xE74B,              # flecha hacia abajo
    "Descuentos": "S/",
    "Ventas descartadas": 0xE711,           # X
    "Número de ventas": 0xE9F9,              # Reportes
    "Ganancia bruta": 0xEAFC,
    "Gastos": 0xE8C7,
    "Ganancia neta": 0xE9D2,
    "Venta promedio": 0xE8EF,
    # Botones del precio por mayor (Inventario y Compras)
    "Por unidad": 0xF158,        # una caja
    "Por docena": 0xE81E,        # varias, apiladas
    # Botones y campos de la pantalla Ventas
    "Agregar": 0xECC8,           # más dentro de un círculo
    "Limpiar": 0xE74D,           # tacho de basura
    "Quitar línea": 0xE74D,
    "Poner en espera": 0xE823,   # reloj
    "A crédito": 0xE8C7,         # tarjeta
    "Forma de pago": 0xE8C7,
    "Cliente": 0xEA8C,           # persona (rellena)
    "Envío": 0xE725,             # avión de papel (relleno)
    "Cobrar": "S/",              # «S/» en un círculo (soles, no dólares)
    "Descuento": "S/",
    # Secciones dentro de las pestañas
    "Caja del día": 0xE8EF,
    "Ventas hechas": 0xE7BF,
    "Reportes": 0xE9D2,
    "Seguridad": 0xE72E,
    "Deuda": 0xE8C7,
    "Compras realizadas": 0xE719,
    "Ver": 0xE890,               # ojo (mostrar ganancia / costos)
}

# Icono de cada botón según lo que dice. «Cancelar», «Cerrar» y el «Cobrar» de la
# ventanita de confirmación van SIN icono (así lo pidió el dueño). Se busca por cómo EMPIEZA el texto
# (sin mayúsculas), de lo más específico a lo más general: así un botón nuevo
# recibe su icono solo. Si no coincide con nada, queda sin icono.
ACCIONES = (
    ("cerrar sesión", 0xF3B1),
    ("cerrar caja", 0xE72E), ("cerrar ese día", 0xE72E), ("cerrar sin contar", 0xE72E),
    ("aceptar proveedor", 0xE930),   # ✓ dentro de un círculo
    ("aceptar", 0xE73E), ("sí,", 0xE73E), ("usar", 0xE73E),
    ("crear y continuar", 0xE72A), ("continuar", 0xE72A),
    ("guardar", 0xE74E),
    ("nueva clave", 0xE8D7), ("crear clave", 0xE8D7), ("crear la clave", 0xE8D7),
    ("clave de stock", 0xE8D7), ("contraseña", 0xE8D7),
    ("cambiar mi contraseña", 0xE8D7), ("cambiar contraseña", 0xE8D7),
    ("cambiar clave", 0xE8D7), ("cambiar su clave", 0xE8D7), ("cambiar la clave", 0xE8D7),
    ("cambiar nombre", 0xE70F), ("cambiar datos", 0xE70F),
    ("cambiar", 0xE8AB),
    ("nuevo", 0xECC8), ("nueva", 0xECC8), ("crear", 0xECC8), ("agregar", 0xECC8),
    ("proveedor nuevo", 0xECC8),
    ("quitar", 0xE74D), ("descartar", 0xE74D),
    ("limpiar", 0xE74D),
    ("anular", 0xE733),          # círculo tachado (anulado)
    ("devolver", 0xE7A7), ("restaurar", 0xE7A7), ("recuperar", 0xE7A7),
    ("respaldar", 0xE753),
    ("abrir carpeta", 0xE8B7), ("elegir carpeta", 0xE8B7),
    ("abrir caja", 0xE785), ("abrir", 0xE785), ("entrar", 0xE785),
    ("elegir cliente", 0xE77B),
    ("editar", 0xE70F), ("anotar", 0xE70F),
    ("pagar", 0xE8C7), ("a crédito", 0xE8C7), ("ver créditos", 0xE8C7),
    ("registrar compra", 0xE719),
    ("exportar", 0xE9F9),
    ("nota de venta", 0xE8A5),      # hoja de documento
    ("ver nota", 0xE8A5),
    ("enviar", 0xE724),
    ("nombres", 0xE8FD),
    ("copiar", 0xE8C8),
    ("unir", 0xE71B),
    ("ver historial", 0xE81C), ("ver ganancia", 0xE890),
    ("mostrar", 0xE890), ("ocultar", 0xE890),
    ("poner en espera", 0xE823), ("en espera", 0xE823), ("más tarde", 0xE823),
)


def periodo(boton, clave, activo):
    """Icono de un botón de periodo (Hoy, 7 días, Mes…): blanco si está
    elegido, oscuro si no (igual que su texto)."""
    from app.interfaz import estilos as e
    marcar(boton, f"periodo {clave}", "#FFFFFF" if activo else e.COLOR_TEXTO)


def marcar(boton, nombre, color, tamano=18):
    """Para botones que cambian de color al elegirlos (secciones): pone el
    icono de `nombre` en el color del texto actual."""
    imagen = icono(nombre, color, tamano)
    if imagen is not None:
        boton.configure(image=imagen, compound="left")


def _codigo_de(texto):
    t = " ".join(str(texto or "").lower().replace("…", "").split())
    return next((c for prefijo, c in ACCIONES if t.startswith(prefijo)), None)


def por_texto(boton, texto, color, tamano=18):
    """Pone a un botón el icono que corresponde a lo que dice (si hay)."""
    codigo = _codigo_de(texto)
    if codigo is None or _fuente() is None:
        return boton
    try:
        boton.configure(image=ctk.CTkImage(light_image=_dibujo(codigo, color),
                                           size=(tamano, tamano)),
                        compound="left")
    except Exception:
        pass
    return boton


@lru_cache(maxsize=1)
def _fuente():
    if Image is None:
        return None
    for ruta in FUENTES:
        try:
            return ImageFont.truetype(ruta, _LIENZO - 8)
        except OSError:
            continue
    return None


@lru_cache(maxsize=None)
def _dibujo(codigo, color):
    """La imagen (Pillow) del icono en ese color. Se guarda para no redibujar.

    Si `codigo` es un texto (como «S/»), se dibuja un círculo de ese color con
    el texto calado, para el dinero en soles."""
    img = Image.new("RGBA", (_LIENZO, _LIENZO), (0, 0, 0, 0))
    lapiz = ImageDraw.Draw(img)
    if isinstance(codigo, str):
        lapiz.ellipse((4, 4, _LIENZO - 4, _LIENZO - 4), fill=color)
        try:
            letra = ImageFont.truetype(os.path.join(_WINDOWS, "Fonts", "segoeuib.ttf"), 26)
        except OSError:
            letra = ImageFont.load_default()
        lapiz.text((_LIENZO / 2, _LIENZO / 2 + 1), codigo, font=letra,
                   fill=(0, 0, 0, 0), anchor="mm")       # calado: deja ver el fondo
        return img
    lapiz.text((_LIENZO / 2, _LIENZO / 2), chr(codigo),
               font=_fuente(), fill=color, anchor="mm")
    return img


def poner(boton, nombre, color, tamano=18):
    """Pone el icono a la izquierda del texto de un botón (si se puede)."""
    imagen = icono(nombre, color, tamano)
    if imagen is not None:
        boton.configure(image=imagen, compound="left")
    return boton


def dentro(caja, nombre, color, tamano=18):
    """Pone el icono DENTRO de una caja de texto o una lista desplegable,
    a la izquierda, y corre el texto para que no se monten."""
    imagen = icono(nombre, color, tamano)
    if imagen is None:
        return
    interno = getattr(caja, "_entry", None) or getattr(caja, "_text_label", None)
    try:
        # Solo se corre el lado IZQUIERDO: el derecho queda como estaba (ahí
        # va la flechita de las listas desplegables).
        padx = interno.grid_info().get("padx", 0)
        derecha = padx[-1] if isinstance(padx, (tuple, list)) else padx
        interno.grid_configure(padx=(34, int(str(derecha))))
    except Exception:
        return                               # versión distinta: sin icono
    ctk.CTkLabel(caja, text="", image=imagen, width=tamano,
                 fg_color="transparent").place(x=10, rely=0.5, anchor="w")


@lru_cache(maxsize=None)
def _circulo(codigo, color, fondo):
    """Círculo perfecto de color suave con el icono encima (dibujado grande y
    luego achicado, para que el borde salga liso)."""
    grande = _LIENZO * 2
    img = Image.new("RGBA", (grande, grande), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((0, 0, grande - 1, grande - 1), fill=fondo)
    dibujo = _dibujo(codigo, color).resize((int(grande * 0.62),) * 2, Image.LANCZOS)
    lugar = (grande - dibujo.width) // 2
    img.alpha_composite(dibujo, (lugar, lugar))
    return img


def en_circulo(nombre, color, fondo, tamano=30):
    """CTkImage: el icono de `nombre` dentro de un círculo de color `fondo`
    (como el de Cliente en Ventas). None si no se puede dibujar."""
    codigo = GLIFOS.get(nombre)
    if codigo is None or _fuente() is None:
        return None
    try:
        return ctk.CTkImage(light_image=_circulo(codigo, color, fondo),
                            size=(tamano, tamano))
    except Exception:
        return None


def icono(nombre, color, tamano=16):
    """CTkImage del icono de esa pestaña, o None si no se puede dibujar.

    La CTkImage se crea cada vez (no se guarda): al cerrar sesión se abre una
    ventana nueva y una imagen de la ventana anterior ya no serviría.
    """
    codigo = GLIFOS.get(nombre)
    if codigo is None or _fuente() is None:
        return None
    try:
        return ctk.CTkImage(light_image=_dibujo(codigo, color),
                            size=(tamano, tamano))
    except Exception:
        return None
