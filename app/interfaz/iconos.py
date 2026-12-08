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
}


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
    """La imagen (Pillow) del icono en ese color. Se guarda para no redibujar."""
    img = Image.new("RGBA", (_LIENZO, _LIENZO), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((_LIENZO / 2, _LIENZO / 2), chr(codigo),
                             font=_fuente(), fill=color, anchor="mm")
    return img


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
