"""La nota de venta que se le da al cliente: imagen y PDF.

Se arma con los datos de la venta que ya están guardados, así que una venta de
hace un mes sale igual que la de hoy. **No se guarda en el disco de forma
permanente**: se dibuja al momento en una carpeta temporal y quien la use la
borra. Si el cliente la vuelve a pedir, se vuelve a dibujar.

No es un comprobante de pago electrónico (boleta o factura): abajo lleva la
línea «No válido para efectos tributarios», y es a propósito.

El dibujo usa las fuentes de Windows (Segoe UI). Si no estuvieran, cae en la
fuente que traiga Pillow para que nunca reviente.
"""
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.servicios import anulaciones, clientes, tienda
from app.utilidades.formato import moneda

DOCENA = 12
ANCHO = 900                 # ancho de la imagen, en puntos
_FUENTES = Path("C:/Windows/Fonts")
_REGULAR, _MEDIA, _NEGRA = "segoeui.ttf", "seguisb.ttf", "seguibl.ttf"
AVISO_LEGAL = "No válido para efectos tributarios"

# Los mismos colores del programa (app/interfaz/estilos.py), en RGB para Pillow.
_BARRA = (1, 53, 107)
_PRIMARIO = (0, 73, 167)
_TINTA = (27, 36, 48)
_SUAVE = (91, 102, 117)
_BORDE = (203, 216, 230)
_FILA = (244, 248, 252)
_OK = (2, 128, 44)
_OK_FONDO = (225, 243, 234)
_PELIGRO = (180, 35, 24)
_PELIGRO_FONDO = (253, 232, 230)
_AVISO = (180, 83, 9)
_AVISO_FONDO = (254, 243, 199)


def _fuente(archivo, tamano):
    try:
        return ImageFont.truetype(str(_FUENTES / archivo), tamano)
    except OSError:
        return ImageFont.load_default(tamano)


def _docenas(cantidad):
    """'2 doc' si la cantidad son docenas justas; si no, '—'."""
    if cantidad >= DOCENA and cantidad % DOCENA == 0:
        return f"{cantidad // DOCENA} doc"
    return "—"


def _fecha_hora(texto):
    """'2026-12-12 10:42:07' -> ('12/12/2026', '10:42 a. m.')."""
    try:
        dia, hora = str(texto).split(" ")
        a, m, d = dia.split("-")
        h, mi = hora.split(":")[:2]
        h24 = int(h)
        sufijo = "a. m." if h24 < 12 else "p. m."
        h12 = h24 % 12 or 12
        return f"{d}/{m}/{a}", f"{h12}:{mi} {sufijo}"
    except (ValueError, AttributeError):
        return str(texto), ""


def _formas_de_pago(venta):
    formas = []
    for pago in venta["pagos"]:
        if pago["forma_pago"] not in formas:
            formas.append(pago["forma_pago"])
    return " y ".join(formas) if formas else "—"


def _estado(venta):
    """El sello de arriba a la derecha: (texto, color, fondo)."""
    if venta["estado"] != "activa":
        return "ANULADA", _PELIGRO, _PELIGRO_FONDO
    if venta["debe"] > 0:
        return f"DEBE {moneda(venta['debe'])}", _AVISO, _AVISO_FONDO
    return "PAGADO", _OK, _OK_FONDO


def _telefono_cliente(cliente_id, con=None):
    """El teléfono del cliente de la venta, o '' si fue a público general."""
    if not cliente_id:
        return ""
    cliente = clientes.obtener_cliente(cliente_id, con=con)
    return cliente.telefono if cliente else ""


def datos(venta_id, con=None):
    """Todo lo que sale en la nota de venta. None si la venta no existe."""
    venta = anulaciones.detalle_venta(venta_id, con=con)
    if venta is None:
        return None
    fecha, hora = _fecha_hora(venta["fecha"])
    lineas = [{"nombre": l["nombre"], "codigo": l["codigo"],
               "cantidad": l["cantidad"], "docenas": _docenas(l["cantidad"]),
               "precio": l["precio_unitario"], "importe": l["subtotal"]}
              for l in venta["lineas"]]
    sello, color, fondo = _estado(venta)
    return {"tienda": tienda.datos(con), "numero": venta["numero"],
            "fecha": fecha, "hora": hora, "cliente": venta["cliente"],
            "cliente_telefono": _telefono_cliente(venta["cliente_id"], con),
            "vendedor": venta["vendedor"] or "—", "lineas": lineas,
            "subtotal": venta["subtotal"], "descuento": venta["descuento"],
            "total": venta["total"], "pagado": venta["pagado"],
            "debe": venta["debe"], "pago": _formas_de_pago(venta),
            "unidades": sum(l["cantidad"] for l in lineas),
            "sello": sello, "_color": color, "_fondo": fondo}


def texto(venta_id, con=None):
    """La misma nota en texto, para mandarla por chat sin archivo."""
    d = datos(venta_id, con=con)
    if d is None:
        return ""
    t = d["tienda"]
    lineas = [t["nombre"]]
    if t["direccion"]:
        lineas.append(t["direccion"])
    if t["telefono"]:
        lineas.append(f"Tel. {t['telefono']}")
    lineas += ["", f"NOTA DE VENTA {d['numero']}", f"{d['fecha']}  {d['hora']}",
               f"Cliente: {d['cliente']}", f"Le atendió: {d['vendedor']}", ""]
    for l in d["lineas"]:
        cantidad = (f"{l['docenas']} ({l['cantidad']} unid)"
                    if l["docenas"] != "—" else f"{l['cantidad']} unid")
        lineas.append(f"- {l['nombre']}")
        lineas.append(f"  {cantidad} x {l['precio']:.2f} = "
                      f"{moneda(l['importe'])}")
    lineas.append("")
    if d["descuento"]:
        lineas.append(f"Subtotal: {moneda(d['subtotal'])}")
        lineas.append(f"Descuento: -{moneda(d['descuento'])}")
    lineas.append(f"TOTAL: {moneda(d['total'])}")
    if d["debe"] > 0:
        lineas.append(f"DEBE: {moneda(d['debe'])}")
    lineas += [f"Forma de pago: {d['pago']}", _resumen(d), "",
               "¡Gracias por su compra!", AVISO_LEGAL]
    return "\n".join(lineas)


def _centrado_en(dibujo, texto_, fuente, x, ancho):
    return x + (ancho - dibujo.textlength(texto_, font=fuente)) / 2


def _derecha_en(dibujo, texto_, fuente, derecha):
    return derecha - dibujo.textlength(texto_, font=fuente)


def imagen(venta_id, con=None):
    """Dibuja la nota de venta. Devuelve una imagen de Pillow (o None)."""
    d = datos(venta_id, con=con)
    if d is None:
        return None
    return _dibujar(d)


def _dibujar(d):
    f_reg = lambda t: _fuente(_REGULAR, t)
    f_med = lambda t: _fuente(_MEDIA, t)
    f_neg = lambda t: _fuente(_NEGRA, t)

    margen, alto_fila = 56, 62
    alto = 470 + alto_fila * max(len(d["lineas"]), 1) + 320
    img = Image.new("RGB", (ANCHO, alto), "white")
    dib = ImageDraw.Draw(img)
    derecha = ANCHO - margen
    t = d["tienda"]

    # --------------------------------------------------------- cabecera
    dib.rectangle((0, 0, ANCHO, 190), fill=_BARRA)
    dib.text((margen, 46), t["nombre"].upper(), font=f_neg(40), fill="white")
    y = 100
    for dato in (t["direccion"], f"Tel. {t['telefono']}" if t["telefono"] else ""):
        if dato:
            dib.text((margen, y), dato, font=f_reg(22), fill=(191, 211, 236))
            y += 30

    sello, color, fondo = d["sello"], d["_color"], d["_fondo"]
    ancho_sello = dib.textlength(sello, font=f_neg(30)) + 84
    izq = derecha - ancho_sello
    dib.rounded_rectangle((izq, 56, derecha, 120), 10, fill=fondo)
    dib.text((_centrado_en(dib, sello, f_neg(30), izq, ancho_sello), 70),
             sello, font=f_neg(30), fill=color)

    # ------------------------------------------------ número y cliente
    y = 230
    dib.text((margen, y), "NOTA DE VENTA", font=f_med(24), fill=_SUAVE)
    dib.text((margen, y + 30), d["numero"], font=f_neg(46), fill=_PRIMARIO)
    dib.text((margen, y + 104), "Cliente", font=f_reg(20), fill=_SUAVE)
    dib.text((margen, y + 130), d["cliente"], font=f_med(26), fill=_TINTA)
    col = ANCHO - margen - 250
    dib.text((col, y + 4), "Fecha", font=f_reg(20), fill=_SUAVE)
    dib.text((col, y + 30), f"{d['fecha']}   {d['hora']}", font=f_med(24),
             fill=_TINTA)
    dib.text((col, y + 68), "Le atendió", font=f_reg(20), fill=_SUAVE)
    dib.text((col, y + 94), d["vendedor"], font=f_med(24), fill=_TINTA)

    # ------------------------------------------------------------ tabla
    ty = y + 190
    x_doc, x_uni, x_pre = 430, 530, 660
    dib.rectangle((margen, ty, derecha, ty + 44), fill=(218, 223, 230))
    dib.text((margen + 14, ty + 12), "Producto", font=f_med(21), fill=_TINTA)
    for titulo, x in (("Docenas", x_doc), ("Unid.", x_uni), ("P. unit.", x_pre)):
        dib.text((_centrado_en(dib, titulo, f_med(21), x, 90), ty + 12),
                 titulo, font=f_med(21), fill=_TINTA)
    dib.text((_derecha_en(dib, "Importe", f_med(21), derecha - 14), ty + 12),
             "Importe", font=f_med(21), fill=_TINTA)

    fy = ty + 44
    for i, l in enumerate(d["lineas"]):
        if i % 2:
            dib.rectangle((margen, fy, derecha, fy + alto_fila), fill=_FILA)
        dib.text((margen + 14, fy + 18), _acortar(dib, l["nombre"], f_med(24),
                                                  x_doc - margen - 28),
                 font=f_med(24), fill=_TINTA)
        for valor, x in ((l["docenas"], x_doc), (str(l["cantidad"]), x_uni),
                         (f"{l['precio']:.2f}", x_pre)):
            dib.text((_centrado_en(dib, valor, f_reg(23), x, 90), fy + 19),
                     valor, font=f_reg(23), fill=_SUAVE)
        importe = moneda(l["importe"])
        dib.text((_derecha_en(dib, importe, f_med(24), derecha - 14), fy + 18),
                 importe, font=f_med(24), fill=_TINTA)
        fy += alto_fila
    dib.rectangle((margen, ty, derecha, fy), outline=_BORDE, width=2)

    # --------------------------------------------------------- totales
    x_tot = 470
    fy += 26
    if d["descuento"]:
        for etiqueta, valor, color_t in (
                ("Subtotal", moneda(d["subtotal"]), _SUAVE),
                ("Descuento", "- " + moneda(d["descuento"]), _OK)):
            dib.text((x_tot, fy), etiqueta, font=f_reg(24), fill=color_t)
            dib.text((_derecha_en(dib, valor, f_reg(24), derecha), fy),
                     valor, font=f_reg(24), fill=color_t)
            fy += 40
        fy += 6

    total = moneda(d["total"])
    dib.rounded_rectangle((x_tot - 20, fy, derecha, fy + 76), 12, fill=_OK_FONDO)
    dib.text((x_tot, fy + 22), "TOTAL", font=f_neg(28), fill=_OK)
    dib.text((_derecha_en(dib, total, f_neg(34), derecha - 20), fy + 16),
             total, font=f_neg(34), fill=_OK)
    dib.text((margen, fy + 4), _resumen(d), font=f_reg(22), fill=_SUAVE)
    dib.text((margen, fy + 38), f"Forma de pago: {d['pago']}",
             font=f_reg(22), fill=_SUAVE)

    # -------------------------------------------------------------- pie
    py = fy + 130
    dib.line((margen, py, derecha, py), fill=_BORDE, width=2)
    dib.text((margen, py + 28), "¡Gracias por su compra!", font=f_med(26),
             fill=_PRIMARIO)
    dib.text((margen, py + 68),
             "Conserve esta nota para cualquier cambio o reclamo.",
             font=f_reg(21), fill=_SUAVE)
    dib.text((_derecha_en(dib, AVISO_LEGAL, f_reg(19), derecha), py + 72),
             AVISO_LEGAL, font=f_reg(19), fill=(150, 158, 168))
    return img.crop((0, 0, ANCHO, py + 130))


def _resumen(d):
    """'3 productos · 42 unidades', en singular cuando toca."""
    productos, unidades = len(d["lineas"]), d["unidades"]
    return (f"{productos} {'producto' if productos == 1 else 'productos'} · "
            f"{unidades} {'unidad' if unidades == 1 else 'unidades'}")


def _acortar(dibujo, texto_, fuente, ancho):
    """Corta con «…» un nombre que no entra en la columna."""
    if dibujo.textlength(texto_, font=fuente) <= ancho:
        return texto_
    while texto_ and dibujo.textlength(texto_ + "…", font=fuente) > ancho:
        texto_ = texto_[:-1]
    return texto_.rstrip() + "…"


def carpeta_temporal():
    """Donde se dejan las notas mientras se mandan o se imprimen."""
    return Path(tempfile.gettempdir()) / "la_feria_notas"


def _limpiar_viejas(carpeta, horas=24):
    """Borra las notas de días anteriores que quedaron ahí.

    No se pueden borrar apenas se mandan: si el PDF está en el portapapeles,
    quien atiende todavía no lo pegó. Entonces se limpian las de antes, cada
    vez que se hace una nueva.
    """
    limite = time.time() - horas * 3600
    for archivo in carpeta.glob("Nota de venta *"):
        try:
            if archivo.stat().st_mtime < limite:
                archivo.unlink()
        except OSError:
            pass


def archivos(venta_id, carpeta=None, con=None, con_imagen=False):
    """Dibuja la nota y la deja en PDF. Devuelve (pdf, png o None).

    Por omisión va a una carpeta temporal de Windows: es para mandarla o
    imprimirla en el momento, no para guardarla. Las de más de un día se
    borran solas en la siguiente llamada.

    con_imagen=True deja también un PNG al lado. No se hace siempre porque
    escribirlo tarda tanto como el PDF y casi nunca hace falta.
    """
    img = imagen(venta_id, con=con)
    if img is None:
        raise ValueError("Esa venta no existe.")
    destino = Path(carpeta) if carpeta else carpeta_temporal()
    destino.mkdir(parents=True, exist_ok=True)
    _limpiar_viejas(destino)
    nombre = f"Nota de venta {datos(venta_id, con=con)['numero']}"
    pdf = destino / f"{nombre}.pdf"
    img.save(pdf, "PDF", resolution=150)
    png = None
    if con_imagen:
        png = destino / f"{nombre}.png"
        img.save(png)
    return pdf, png


def borrar(*rutas):
    """Borra notas temporales. Nunca falla (y los None se ignoran)."""
    for ruta in rutas:
        if ruta is None:
            continue
        try:
            Path(ruta).unlink(missing_ok=True)
        except OSError:
            pass
