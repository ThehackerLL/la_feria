"""El «ojo IA» de la supervisión: un ojo vigilante rodeado de circuitos.

Diseño (medido sobre la imagen de referencia de 512 px):
- el ojo en forma de almendra (dos arcos que se juntan en punta), negro;
- un iris grande (aro negro) que toca los dos párpados;
- la PUPILA: un círculo turquesa relleno, perfectamente redondo;
- ocho líneas de circuito (dos arriba, dos abajo y dos a cada costado) que
  doblan una vez y terminan en una bolita turquesa hueca. En el programa el
  ojo va SIN circuitos (solo el ojo); los PNG exportados los llevan.
Fondo transparente (sirve sobre blanco, rojo o verde sin parches).

Te mira siempre de frente y solo parpadea de vez en cuando (`parpadeo()`).
`secuencia()` guarda el movimiento completo del modelo (parpadea, mira a un
lado y al otro), que ya no se usa: un ojo que mira a otro lado vigila menos. Cuando algo se cobra, se quita o se descuenta, la pupila
se dilata, vuelve a su tamaño y el ojo parpadea una vez (ver `dilatar()`).

`cuadro()` da un dibujo con:
    parpado: 0 abierto … 1 cerrado      mira_x, mira_y: hacia dónde mira (-1…1)
    giro: grados que se mece            pupila: ancho de la pupila / ancho del iris
    linea, acento: colores (negro y turquesa; iguales = de un solo color)
`exportar()` guarda los 9 cuadros en PNG de 512 px (y de un solo color) y un
SVG con capas. Los dibujos se guardan en caché; las CTkImage no.
"""
import math
from functools import lru_cache
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageDraw

NEGRO, TURQUESA = "#1B2430", "#1FB5BF"

# ----------------------------------------------------------------- medidas
_LADO = 512
_C = 256                         # centro del ojo
_X0, _X1 = 113, 399              # puntas del ojo
_ALTO = 83.5                     # mitad del alto del ojo (hasta el centro de la línea)
_RADIO_ARCO = ((_X1 - _X0) ** 2 / 4 + _ALTO ** 2) / (2 * _ALTO)
_GROSOR = 20                     # líneas negras (un poco más gruesas: se ven chicas)
_R_IRIS = 83                     # aro del iris (al centro de la línea)
_R_BOLA, _HUECO, _GROSOR_BOLA = 16, 7.5, 17
_MIRA_X, _MIRA_Y = 45, 12        # cuánto se corre el iris al mirar
PUPILA_NORMAL = 0.40             # ancho de la pupila respecto al iris
PUPILA_DILATADA = 0.78           # casi toca el aro del iris
_ANCHO_IRIS = 2 * (_R_IRIS + _GROSOR / 2)

# En el programa va SOLO EL OJO (sin circuitos): se recorta justo al ojo.
# Los PNG exportados sí llevan los circuitos (el diseño completo).
_RECORTE = (96, 156, 416, 356)   # el ojo con su borde
_FINAL = (128, 80)               # tamaño que se entrega al programa
PROPORCION = (_RECORTE[2] - _RECORTE[0]) / (_RECORTE[3] - _RECORTE[1])


def _y_arriba(x):
    """Altura del borde de arriba del ojo en el punto x (arco de círculo)."""
    centro = _C - _ALTO + _RADIO_ARCO
    return centro - math.sqrt(max(_RADIO_ARCO ** 2 - (x - _C) ** 2, 0))


def _y_abajo(x):
    return 2 * _C - _y_arriba(x)


# Los circuitos de arriba a la izquierda (desde el borde del ojo hasta el
# centro de la bolita); los otros seis salen por espejo.
_PISTAS_BASE = [
    [(240, _y_arriba(240)), (216, 125), (175, 125)],   # arriba, el de adentro
    [(138, _y_arriba(138)), (98, 206), (97, 168)],      # costado, el de arriba
]


def _espejos(pista):
    return [pista,
            [(_LADO - x, y) for x, y in pista],
            [(x, _LADO - y) for x, y in pista],
            [(_LADO - x, _LADO - y) for x, y in pista]]


_PISTAS = [p for base in _PISTAS_BASE for p in _espejos(base)]


def _rgba(texto):
    texto = texto.lstrip("#")
    return tuple(int(texto[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def _borde(funcion, k, n=72):
    return [((_X0 + (_X1 - _X0) * i / n) * k,
             funcion(_X0 + (_X1 - _X0) * i / n) * k) for i in range(n + 1)]


def _circulo(d, cx, cy, r, k, **opciones):
    d.ellipse(((cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k), **opciones)


def _dibujar(k, parpado, mira_x, mira_y, pupila, linea, acento, circuitos=True):
    """El ojo completo en un lienzo de 512·k píxeles (sin recortar ni girar).
    circuitos=False: solo el ojo, sin las líneas ni las bolitas."""
    pistas = _PISTAS if circuitos else []
    lado = int(_LADO * k)
    negro, turquesa = _rgba(linea), _rgba(acento)
    g = max(int(_GROSOR * k), 1)
    img = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Circuitos: línea negra que dobla una vez y bolita turquesa hueca
    for pista in pistas:
        d.line([(x * k, y * k) for x, y in pista], fill=negro, width=g,
               joint="curve")
        for x, y in pista[1:-1]:                       # codos redondeados
            _circulo(d, x, y, _GROSOR / 2, k, fill=negro)
    for pista in pistas:
        bx, by = pista[-1]
        _circulo(d, bx, by, _R_BOLA + _GROSOR_BOLA / 2, k, fill=turquesa)

    arriba, abajo = _borde(_y_arriba, k), _borde(_y_abajo, k)
    # Huecos transparentes: dentro del ojo y en el centro de cada bolita
    huecos = Image.new("L", (lado, lado), 0)
    h = ImageDraw.Draw(huecos)
    h.polygon(arriba + abajo[::-1], fill=255)
    for pista in pistas:
        _circulo(h, *pista[-1], _HUECO, k, fill=255)
    img.putalpha(Image.composite(Image.new("L", (lado, lado), 0),
                                 img.getchannel("A"), huecos))

    # Iris y pupila: solo lo que se ve entre el párpado y el borde de abajo
    linea_parpado = _borde(lambda x: _y_arriba(x) + (_y_abajo(x) - _y_arriba(x))
                           * parpado, k)
    if parpado < 0.97:
        visible = Image.new("L", (lado, lado), 0)
        ImageDraw.Draw(visible).polygon(linea_parpado + abajo[::-1], fill=255)
        capa = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
        c = ImageDraw.Draw(capa)
        px, py = _C + mira_x * _MIRA_X, _C + mira_y * _MIRA_Y
        _circulo(c, px, py, _R_IRIS, k, outline=negro, width=g)
        _circulo(c, px, py, pupila * _ANCHO_IRIS / 2, k, fill=turquesa)
        img.alpha_composite(Image.composite(
            capa, Image.new("RGBA", (lado, lado), (0, 0, 0, 0)), visible))
        d = ImageDraw.Draw(img)

    # El borde del ojo y, si baja, la línea del párpado
    d.line(arriba, fill=negro, width=g, joint="curve")
    d.line(abajo, fill=negro, width=g, joint="curve")
    for x in (_X0, _X1):                               # puntas redondeadas
        _circulo(d, x, _C, _GROSOR / 2, k, fill=negro)
    if parpado > 0.03:
        d.line(linea_parpado, fill=negro, width=g, joint="curve")
    return img


@lru_cache(maxsize=1024)
def _cuadro(parpado, mira_x, mira_y, giro, pupila, linea, acento):
    k = 4 * _FINAL[0] / (_RECORTE[2] - _RECORTE[0])   # 4 veces: bordes suaves
    img = _dibujar(k, parpado, mira_x, mira_y, pupila, linea, acento,
                   circuitos=False)
    final = img.crop(tuple(int(v * k) for v in _RECORTE)).resize(
        _FINAL, Image.LANCZOS)
    if giro:
        final = final.rotate(giro, resample=Image.BICUBIC)
    return final


def cuadro(parpado=0.0, mira_x=0.0, mira_y=0.0, giro=0.0, pupila=PUPILA_NORMAL,
           linea=NEGRO, acento=TURQUESA):
    """Imagen PIL del ojo para el programa: solo el ojo, recortado (128×80)."""
    return _cuadro(round(parpado, 2), round(mira_x, 2), round(mira_y, 2),
                   round(giro, 1), round(pupila, 3), linea, acento)


def imagen(alto=26, **valores):
    """CTkImage del ojo (más ancha que alta), o None si no se puede dibujar."""
    try:
        return ctk.CTkImage(light_image=cuadro(**valores),
                            size=(round(alto * PROPORCION), alto))
    except Exception:
        return None


# ----------------------------------------------------------------- movimiento
# Momentos clave: (segundo, parpado, mira_x, mira_y, giro, pupila).
# Entre momento y momento se pasa de a poco (20 cuadros por segundo).
_P = PUPILA_NORMAL
_RONDA = [                       # como el modelo: parpadea, mira, parpadea
    (0.00, 0, 0, 0, 0, _P),
    (0.15, 0, 0, 0, 0, _P),
    (0.24, 0.55, 0, 0, 0, _P),
    (0.31, 1.00, 0, 0, 0, _P),
    (0.40, 0.50, 0, 0, 0, _P),
    (0.50, 0, 0, 0, 0, _P),
    (0.58, 0.60, 0, 0, 0, _P),
    (0.66, 1.00, 0, 0, 0, _P),
    (0.76, 0.45, 0, 0, 0, _P),
    (0.88, 0, 0, 0, 0, _P),
    (1.05, 0, -1.0, 0, 3, _P),   # mira a la izquierda y se mece
    (1.35, 0, -1.0, 0, 3, _P),
    (1.55, 0, 0, 0, -1, _P),
    (1.75, 0, 0.8, -0.8, -3, _P),  # mira a la derecha (un poco arriba)
    (2.05, 0, 0.8, -0.8, -3, _P),
    (2.25, 0, 0, 0, 0, _P),      # vuelve a mirarte de frente
    (2.35, 0.55, 0, 0, 0, _P),
    (2.43, 1.00, 0, 0, 0, _P),
    (2.52, 0.50, 0, 0, 0, _P),
    (2.62, 0, 0, 0, 0, _P),
]
_PARPADEO = [                    # un parpadeo suelto (lo de siempre ahora)
    (0.00, 0, 0, 0, 0, _P),
    (0.09, 0.55, 0, 0, 0, _P),
    (0.16, 1.00, 0, 0, 0, _P),
    (0.25, 0.50, 0, 0, 0, _P),
    (0.35, 0, 0, 0, 0, _P),
]
_D = PUPILA_DILATADA
# Al quitar o descontar: mientras la pupila se dilata, mira hacia la venta
# (abajo a la izquierda, donde está la lista) y al volver te mira de frente.
_VENTA_X, _VENTA_Y = -0.75, 2.0
_DILATAR_MIRANDO = [
    (0.00, 0, 0, 0, 0, _P),
    (0.60, 0, _VENTA_X, _VENTA_Y, 0, _D),   # se dilata (0.6 s) y mira la venta
    (0.65, 0, _VENTA_X, _VENTA_Y, 0, _D),   # se queda así 0.05 segundos
    (1.05, 0, 0, 0, 0, _P),                 # vuelve a mirarte y a su tamaño
    (1.14, 0.55, 0, 0, 0, _P),              # y parpadea una vez
    (1.21, 1.00, 0, 0, 0, _P),
    (1.30, 0.50, 0, 0, 0, _P),
    (1.40, 0, 0, 0, 0, _P),
]
_DILATAR = [                     # solo la pupila: se abre rápido y vuelve
    (0.00, 0, 0, 0, 0, _P),
    (0.60, 0, 0, 0, 0, _D),      # se dilata en 0.6 segundos
    (0.65, 0, 0, 0, 0, _D),      # se queda dilatada 0.05 segundos
    (1.05, 0, 0, 0, 0, _P),      # y vuelve a su tamaño en 0.4 segundos
    (1.14, 0.55, 0, 0, 0, _P),   # después parpadea una vez (cierra y abre)
    (1.21, 1.00, 0, 0, 0, _P),
    (1.30, 0.50, 0, 0, 0, _P),
    (1.40, 0, 0, 0, 0, _P),
]
CUADROS_POR_SEGUNDO = 20
_NOMBRES = ("parpado", "mira_x", "mira_y", "giro", "pupila")


def _suave(t):
    return t * t * (3 - 2 * t)


def _armar(claves):
    pasos = []
    for i in range(int(claves[-1][0] * CUADROS_POR_SEGUNDO) + 1):
        s = i / CUADROS_POR_SEGUNDO
        for a, b in zip(claves, claves[1:]):
            if a[0] <= s <= b[0]:
                t = _suave((s - a[0]) / (b[0] - a[0]))
                pasos.append(tuple(a[j] + (b[j] - a[j]) * t
                                   for j in range(1, len(a))))
                break
        else:
            pasos.append(claves[-1][1:])
    return [dict(zip(_NOMBRES, p)) for p in pasos]


def secuencia():
    """El movimiento de siempre (unos 2.6 s): lista de valores para cuadro()."""
    return _armar(_RONDA)


def parpadeo():
    """Un parpadeo suelto (0.35 s): lo único que hace el ojo de vez en cuando."""
    return _armar(_PARPADEO)


def dilatar(mirar_venta=False):
    """La reacción (1.4 s): la pupila se dilata y vuelve, y el ojo parpadea.
    mirar_venta=True: mientras tanto mira hacia la venta y vuelve a mirarte."""
    return _armar(_DILATAR_MIRANDO if mirar_venta else _DILATAR)


# ----------------------------------------------------------------- exportar
CUADROS = [                      # los 9 cuadros pedidos
    dict(),                                          # 1 abierto, de frente
    dict(parpado=0.5),                               # 2 párpado a la mitad
    dict(parpado=1.0),                               # 3 cerrado
    dict(mira_x=-1.0),                               # 4 mira a la izquierda
    dict(mira_x=1.0),                                # 5 mira a la derecha
    dict(mira_x=0.8, mira_y=-1.0),                   # 6 mira arriba a la derecha
    dict(pupila=0.55),                               # 7 pupila algo dilatada
    dict(pupila=0.68),                               # 8 pupila dilatada
    dict(pupila=PUPILA_DILATADA),                    # 9 pupila muy dilatada
]


def exportar(carpeta):
    """Guarda eye_01.png … eye_09.png (512 px, fondo transparente), las mismas
    de un solo color (eye_XX_mono.png) y eye_01.svg con capas."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    for i, valores in enumerate(CUADROS, start=1):
        for sufijo, acento in (("", TURQUESA), ("_mono", NEGRO)):
            v = dict(parpado=0, mira_x=0, mira_y=0, pupila=PUPILA_NORMAL)
            v.update(valores)
            img = _dibujar(4, linea=NEGRO, acento=acento, **v)
            img.resize((_LADO, _LADO), Image.LANCZOS).save(
                carpeta / f"eye_{i:02d}{sufijo}.png")
    (carpeta / "eye_01.svg").write_text(_svg(), encoding="utf-8")
    return carpeta


def _svg():
    """SVG del cuadro 1 con capas: outline, traces, nodes, iris, pupil, eyelid."""
    r = round(_RADIO_ARCO, 1)
    pistas = "\n".join(
        '    <polyline points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in p) + '"/>'
        for p in _PISTAS)
    bolas = "\n".join(f'    <circle cx="{p[-1][0]}" cy="{p[-1][1]}" r="{_R_BOLA}"/>'
                      for p in _PISTAS)
    r_pupila = round(PUPILA_NORMAL * _ANCHO_IRIS / 2, 1)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <g id="traces" fill="none" stroke="{NEGRO}" stroke-width="{_GROSOR}" stroke-linecap="round" stroke-linejoin="round">
{pistas}
  </g>
  <g id="nodes" fill="none" stroke="{TURQUESA}" stroke-width="{_GROSOR_BOLA}">
{bolas}
  </g>
  <g id="iris" fill="none" stroke="{NEGRO}" stroke-width="{_GROSOR}">
    <circle cx="{_C}" cy="{_C}" r="{_R_IRIS}"/>
  </g>
  <g id="pupil" fill="{TURQUESA}">
    <circle cx="{_C}" cy="{_C}" r="{r_pupila}"/>
  </g>
  <g id="outline" fill="none" stroke="{NEGRO}" stroke-width="{_GROSOR}" stroke-linecap="round" stroke-linejoin="round">
    <path d="M{_X0},{_C} A{r},{r} 0 0,1 {_X1},{_C} A{r},{r} 0 0,1 {_X0},{_C} Z"/>
  </g>
  <g id="eyelid" fill="none" stroke="{NEGRO}" stroke-width="{_GROSOR}" stroke-linecap="round"/>
</svg>
'''
