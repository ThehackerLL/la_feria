"""Sección «Ventas hechas» (dentro de Caja y reportes).

Lista las ventas (también las anuladas), muestra el detalle de la que se elige
y permite anularla, devolver solo un producto o cambiarlo por otro. Anular devuelve el stock y el
dinero cobrado; la venta no se borra: queda marcada como anulada con su motivo.
Devolver un producto (o parte de sus unidades) deja la venta con el resto.

Arriba: el buscador y el periodo, y cinco tarjetas (ventas, total vendido,
venta promedio, anuladas y por cobrar). La tabla dice de cada venta: número, fecha y hora,
cliente, vendedor, forma de pago, unidades, total y estado (Pagada, Debe,
Con devolución o Anulada, con color). A la derecha, el detalle de la elegida:
quién la vendió, sus productos (con unidad o por mayor), el resumen de dinero,
los pagos y lo devuelto o cambiado.
"""
from datetime import date, timedelta

import tkinter as tk

import customtkinter as ctk

from app.interfaz import estilos as e
from app.interfaz import iconos
from app.interfaz.componentes import (Alerta, Campo, CampoLista, Tabla,
                                      TarjetaResumen, boton, confirmar)
from app.interfaz.dialogo_comprobante import ver_comprobante
from app.interfaz.dialogo_credito import fecha_corta
from app.servicios import anulaciones, inventario
from app.servicios.ventas import FORMAS_PAGO
from app.utilidades.formato import entero, moneda

PERIODOS = ["Hoy", "7 días", "Este mes", "Todas"]

# Lo más importante a la izquierda (número, fecha, total y estado); los
# textos largos (vendedor y cliente) al final, donde la tabla se estira.
COLUMNAS_VENTAS = [
    ("numero", "Venta", 80, "w"),
    ("fecha", "Fecha y hora", 132, "w"),
    ("total", "Total", 85, "e"),
    ("estado", "Estado", 115, "w"),
    ("forma", "Forma de pago", 116, "w"),
    ("unidades", "Unid.", 50, "center"),
    ("vendedor", "Vendedor", 132, "w"),
    ("cliente", "Cliente", 80, "w", True),
]
LIMITE_LISTA = 300          # ventas que se muestran a la vez (avisa si hay más)
COLUMNAS_NUEVO = [
    ("codigo", "Código", 70, "w"),
    ("nombre", "Producto", 150, "w", True),
    ("precio", "Precio", 75, "e"),
]
COLUMNAS_LINEAS = [
    ("producto", "Producto", 110, "w", True),   # crece con el panel
    ("tipo", "Tipo", 58, "w"),
    ("cant", "Cant.", 45, "e"),
    ("precio", "Precio", 72, "e"),
    ("subtotal", "Subtotal", 80, "e"),
]
COLUMNAS_PAGOS = [
    ("fecha", "Fecha", 90, "w"),
    ("forma", "Forma de pago", 150, "w", True),
    ("monto", "Monto", 90, "e"),
]
_TIPO = {"unidad": "Unidad", "mayor": "Mayor"}


def _rango(periodo):
    hoy = date.today()
    if periodo == "Hoy":
        return hoy.isoformat(), hoy.isoformat()
    if periodo == "7 días":
        return (hoy - timedelta(days=6)).isoformat(), hoy.isoformat()
    if periodo == "Este mes":
        return hoy.replace(day=1).isoformat(), hoy.isoformat()
    return None, None


class _DialogoAnular(ctk.CTkToplevel):
    """Pide el motivo y muestra lo que va a pasar.

    resultado = (motivo, volver_al_stock) o None si se canceló.
    """

    def __init__(self, padre, venta):
        super().__init__(padre)
        self.resultado = None
        self.title("Anular venta")
        self.resizable(False, False)
        self.configure(fg_color=e.COLOR_FONDO)
        cuerpo = ctk.CTkFrame(self)
        cuerpo.pack(fill="both", expand=True, padx=e.MARGEN, pady=e.MARGEN)
        ctk.CTkLabel(cuerpo, text=f"Anular la venta {venta['numero']}", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=18, pady=(16, 4))
        self._unidades = sum(l["cantidad"] for l in venta["lineas"])
        texto = []
        if venta["pagado"] > 0:
            formas = ", ".join(f"{moneda(m)} en {f}" for f, m in
                               venta["por_forma"])
            texto.append(f"• Se devuelve {moneda(venta['pagado'])} al cliente "
                         f"({formas}). Sale de la caja de hoy.")
        if venta["debe"] > 0:
            texto.append(f"• La deuda de {moneda(venta['debe'])} se cancela.")
        texto.append("• La venta queda en el historial como anulada.")
        self._stock = ctk.CTkLabel(cuerpo, anchor="w", justify="left",
                                   wraplength=400, text_color=e.COLOR_TEXTO_SUAVE)
        self._stock.pack(fill="x", padx=18, pady=(0, 0))
        ctk.CTkLabel(cuerpo, text="\n".join(texto), anchor="w", justify="left",
                     wraplength=400, text_color=e.COLOR_TEXTO_SUAVE
                     ).pack(fill="x", padx=18, pady=(0, 10))
        self.danado = ctk.CTkCheckBox(
            cuerpo, text="No volver al stock (mercadería dañada)",
            command=self._actualizar_stock)
        self.danado.pack(anchor="w", padx=18, pady=(0, 10))
        self._actualizar_stock()
        self.campo = Campo(cuerpo, "Motivo (obligatorio)", ancho=400,
                           ayuda="Ej.: el cliente devolvió todo, error al cobrar")
        self.campo.pack(fill="x", padx=18, pady=(0, 6))
        self.error = ctk.CTkLabel(cuerpo, text="", anchor="w",
                                  text_color=e.COLOR_PELIGRO)
        self.error.pack(fill="x", padx=18)
        fila = ctk.CTkFrame(cuerpo, fg_color="transparent")
        fila.pack(fill="x", padx=18, pady=(6, 16))
        boton(fila, "Anular venta", self._aceptar, tipo="peligro",
              ancho=130).pack(side="right", padx=(8, 0))
        boton(fila, "Cancelar", self._cerrar, tipo="secundario",
              ancho=110).pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.bind("<Escape>", lambda _ev: self._cerrar())
        self.campo.al_enter(self._aceptar)
        self._centrar(padre)
        self.campo.foco()

    def _actualizar_stock(self):
        if self.danado.get():
            texto = "• Las unidades NO vuelven al stock."
        else:
            texto = f"• {self._unidades:g} unidades vuelven al stock."
        self._stock.configure(text=texto)

    def _aceptar(self):
        motivo = self.campo.obtener()
        if len(motivo) < 3:
            self.error.configure(text="Escribe el motivo de la anulación.")
            return
        self.resultado = (motivo, not self.danado.get())
        self._cerrar()

    def _cerrar(self):
        self.grab_release()
        self.destroy()

    def _centrar(self, padre):
        self.update_idletasks()
        ancho, alto = self.winfo_reqwidth(), self.winfo_reqheight()
        raiz = padre.winfo_toplevel()
        x = raiz.winfo_rootx() + (raiz.winfo_width() - ancho) // 2
        y = raiz.winfo_rooty() + (raiz.winfo_height() - alto) // 2
        self.geometry(f"{ancho}x{alto}+{max(x, 0)}+{max(y, 0)}")
        self.transient(raiz)
        self.wait_visibility()
        self.grab_set()
        self.focus_set()


class _DialogoDevolver(ctk.CTkToplevel):
    """Devolución de un producto. resultado = (unidades, forma, al_stock) o None."""

    def __init__(self, padre, venta, linea):
        super().__init__(padre)
        self.resultado = None
        self._venta, self._linea = venta, linea
        self.title("Devolver producto")
        self.resizable(False, False)
        self.configure(fg_color=e.COLOR_FONDO)
        cuerpo = ctk.CTkFrame(self)
        cuerpo.pack(fill="both", expand=True, padx=e.MARGEN, pady=e.MARGEN)
        ctk.CTkLabel(cuerpo, text=f"Devolver «{linea['nombre']}»", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=18, pady=(16, 2))
        ctk.CTkLabel(cuerpo, text=f"Venta {venta['numero']}  ·  se vendieron "
                     f"{linea['cantidad']:g} a {moneda(linea['precio_unitario'])}",
                     anchor="w", text_color=e.COLOR_TEXTO_SUAVE
                     ).pack(fill="x", padx=18, pady=(0, 10))
        self.unidades = Campo(cuerpo, "Unidades que devuelve", ancho=400)
        self.unidades.pack(fill="x", padx=18, pady=(0, 8))
        self.unidades.poner(f"{linea['cantidad']:g}")
        self.unidades.al_escribir(self._actualizar)
        self.unidades.al_enter(self._aceptar)
        self.resumen = ctk.CTkLabel(cuerpo, text="", anchor="w", justify="left",
                                    wraplength=400, text_color=e.COLOR_TEXTO_SUAVE)
        self.resumen.pack(fill="x", padx=18, pady=(0, 8))
        self.forma = CampoLista(cuerpo, "El dinero se devuelve en",
                                valores=FORMAS_PAGO, ancho=400)
        self.forma.pack(fill="x", padx=18, pady=(0, 8))
        usada = venta["por_forma"][0][0] if venta["por_forma"] else FORMAS_PAGO[0]
        self.forma.poner(usada)
        self.danado = ctk.CTkCheckBox(
            cuerpo, text="No volver al stock (mercadería dañada)")
        self.danado.pack(anchor="w", padx=18, pady=(0, 6))
        self.error = ctk.CTkLabel(cuerpo, text="", anchor="w",
                                  text_color=e.COLOR_PELIGRO, wraplength=400,
                                  justify="left")
        self.error.pack(fill="x", padx=18)
        fila = ctk.CTkFrame(cuerpo, fg_color="transparent")
        fila.pack(fill="x", padx=18, pady=(6, 16))
        boton(fila, "Devolver", self._aceptar, tipo="peligro",
              ancho=130).pack(side="right", padx=(8, 0))
        boton(fila, "Cancelar", self._cerrar, tipo="secundario",
              ancho=110).pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.bind("<Escape>", lambda _ev: self._cerrar())
        self._actualizar()
        self._centrar(padre)
        self.unidades.foco()

    def _actualizar(self):
        try:
            p = anulaciones.vista_previa_devolucion(
                self._venta["id"], self._linea["id"], self.unidades.obtener())
        except ValueError as error:
            self.resumen.configure(text="")
            self.error.configure(text=str(error))
            return
        self.error.configure(text="")
        lineas = [f"• El producto vale {moneda(p['valor'])}."]
        if p["baja_deuda"] > 0:
            lineas.append(f"• Baja la deuda del cliente en {moneda(p['baja_deuda'])}.")
        if p["dinero"] > 0:
            lineas.append(f"• Se le devuelve {moneda(p['dinero'])}. "
                          "Sale de la caja de hoy.")
        self.resumen.configure(text="\n".join(lineas))

    def _aceptar(self):
        try:
            p = anulaciones.vista_previa_devolucion(
                self._venta["id"], self._linea["id"], self.unidades.obtener())
        except ValueError as error:
            self.error.configure(text=str(error))
            return
        forma = self.forma.obtener()
        if p["dinero"] > 0 and forma not in FORMAS_PAGO:
            self.error.configure(text="Elige en qué forma se devuelve el dinero.")
            return
        self.resultado = (p["cantidad"], forma, not self.danado.get())
        self._cerrar()

    def _cerrar(self):
        self.grab_release()
        self.destroy()

    def _centrar(self, padre):
        self.update_idletasks()
        ancho, alto = self.winfo_reqwidth(), self.winfo_reqheight()
        raiz = padre.winfo_toplevel()
        x = raiz.winfo_rootx() + (raiz.winfo_width() - ancho) // 2
        y = raiz.winfo_rooty() + (raiz.winfo_height() - alto) // 2
        self.geometry(f"{ancho}x{alto}+{max(x, 0)}+{max(y, 0)}")
        self.transient(raiz)
        self.wait_visibility()
        self.grab_set()
        self.focus_set()


PAGADO, NO_PAGADO = "Pagado diferencia", "No pagado diferencia"


class _ElegirPago(ctk.CTkFrame):
    """«Pagado diferencia» / «No pagado diferencia»: dos botones con icono;
    el elegido en azul y el otro en gris (como Unidad / Docena)."""

    ICONOS = {PAGADO: "Cobrar", NO_PAGADO: "Crédito"}

    def __init__(self, padre, al_cambiar):
        super().__init__(padre, fg_color="transparent")
        self._valor, self._al_cambiar = PAGADO, al_cambiar
        self.grid_columnconfigure((0, 1), weight=1, uniform="pago")
        self._botones, self._iconos = {}, {}
        for col, texto in enumerate((PAGADO, NO_PAGADO)):
            self._iconos[texto] = (
                iconos.icono(self.ICONOS[texto], "#FFFFFF", tamano=18),
                iconos.icono(self.ICONOS[texto], e.COLOR_TEXTO, tamano=18))
            b = ctk.CTkButton(self, text=texto, height=e.ALTO_CONTROL,
                              compound="left", font=ctk.CTkFont(weight="bold"),
                              command=lambda t=texto: self.set(t, avisar=True))
            b.grid(row=0, column=col, sticky="ew",
                   padx=(0, 4) if col == 0 else (4, 0))
            self._botones[texto] = b
        self._pintar()

    def get(self):
        return self._valor

    def set(self, valor, avisar=False):
        self._valor = valor
        self._pintar()
        if avisar:
            self._al_cambiar()

    def _pintar(self):
        for texto, b in self._botones.items():
            activo = texto == self._valor
            b.configure(
                fg_color=e.COLOR_PRIMARIO if activo else e.COLOR_NEUTRO,
                hover_color=e.COLOR_PRIMARIO_HOVER if activo else e.COLOR_NEUTRO_HOVER,
                text_color="#FFFFFF" if activo else e.COLOR_TEXTO,
                image=self._iconos[texto][0 if activo else 1])


class _DialogoCambiar(ctk.CTkToplevel):
    """Cambio: devuelve un producto y se lleva otro.

    resultado = dict(unidades, nuevo_id, unidades_nuevas, precio, forma,
    al_stock) o None si se canceló.
    """

    def __init__(self, padre, venta, linea):
        super().__init__(padre)
        self.resultado = None
        self._venta, self._linea, self._nuevo = venta, linea, None
        # Si lo devuelto se vendió por mayor, lo nuevo también va a precio por
        # mayor (si no, se cobraría a precio de unidad).
        self._por_mayor = (linea.get("tipo") == "mayor")
        self._sugerido = None          # (texto mostrado, precio exacto)
        self.title("Cambiar producto")
        self.resizable(False, False)
        self.configure(fg_color=e.COLOR_FONDO)
        cuerpo = ctk.CTkFrame(self)
        cuerpo.pack(fill="both", expand=True, padx=e.MARGEN, pady=e.MARGEN)
        ctk.CTkLabel(cuerpo, text=f"Cambiar «{linea['nombre']}»", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=18, pady=(16, 2))
        ctk.CTkLabel(cuerpo, text=f"Venta {venta['numero']}  ·  se vendieron "
                     f"{linea['cantidad']:g} a {moneda(linea['precio_unitario'])}",
                     anchor="w", text_color=e.COLOR_TEXTO_SUAVE
                     ).pack(fill="x", padx=18, pady=(0, 10))
        # Venta a crédito con deuda: ¿la diferencia se paga hoy o va a la deuda?
        self._pago = None
        if venta.get("debe", 0) > 0:
            ctk.CTkLabel(cuerpo, text=f"Esta venta es a crédito (debe "
                         f"{moneda(venta['debe'])})", anchor="w",
                         font=ctk.CTkFont(weight="bold"),
                         text_color=e.COLOR_AVISO
                         ).pack(fill="x", padx=18, pady=(0, 4))
            # Dos botones con icono: el elegido en azul, el otro en gris
            self._pago = _ElegirPago(cuerpo, self._actualizar)
            self._pago.pack(fill="x", padx=18, pady=(0, 10))
        self.unidades = Campo(cuerpo, "Unidades que devuelve", ancho=440)
        self.unidades.pack(fill="x", padx=18, pady=(0, 8))
        self.unidades.poner(f"{linea['cantidad']:g}")
        self.unidades.al_escribir(self._actualizar)

        self.buscar = Campo(cuerpo, "Producto que se lleva (código o nombre)",
                            ancho=440)
        self.buscar.pack(fill="x", padx=18, pady=(0, 4))
        self.buscar.al_escribir(self._buscar)
        self.lista = Tabla(cuerpo, COLUMNAS_NUEVO, alto=4)
        for hijo in self.lista.winfo_children():
            if isinstance(hijo, ctk.CTkScrollbar):
                hijo.configure(height=60)
        self.lista.pack(fill="x", padx=18, pady=(0, 6))
        self.lista.al_elegir(self._elegir_nuevo)
        self.elegido = ctk.CTkLabel(cuerpo, text="Elige el producto de la lista.",
                                    anchor="w", text_color=e.COLOR_TEXTO_SUAVE)
        self.elegido.pack(fill="x", padx=18)

        fila = ctk.CTkFrame(cuerpo, fg_color="transparent")
        fila.pack(fill="x", padx=18, pady=(6, 8))
        self.unidades_nuevas = Campo(fila, "Unidades que se lleva", ancho=139)
        self.unidades_nuevas.pack(side="left")
        self.unidades_nuevas.poner(f"{linea['cantidad']:g}")
        self.unidades_nuevas.al_escribir(self._actualizar)
        self.precio = Campo(fila, "Precio por unidad", ancho=139)
        self.precio.pack(side="left", padx=(12, 0))
        self.precio.al_escribir(self._actualizar)
        # Total = unidades × precio: lo calcula el programa (no se escribe)
        self.total = Campo(fila, "Total", ancho=138)
        self.total.pack(side="left", padx=(12, 0))
        self.total.caja.configure(state="disabled", fg_color=e.COLOR_NEUTRO,
                                  text_color=e.COLOR_TEXTO)

        # (El resumen en líneas se quitó a pedido del dueño: confundía.)
        self.resumen = ctk.CTkLabel(cuerpo, text="")
        self.forma = CampoLista(cuerpo, "Forma de pago de la diferencia",
                                valores=FORMAS_PAGO, ancho=440)
        self.forma.pack(fill="x", padx=18, pady=(0, 8))
        usada = venta["por_forma"][0][0] if venta["por_forma"] else FORMAS_PAGO[0]
        self.forma.poner(usada)
        self.danado = ctk.CTkCheckBox(
            cuerpo, text="No volver al stock lo que devuelve (dañado)")
        self.danado.pack(anchor="w", padx=18, pady=(0, 6))
        self.error = ctk.CTkLabel(cuerpo, text="", anchor="w",
                                  text_color=e.COLOR_PELIGRO, wraplength=440,
                                  justify="left")
        self.error.pack(fill="x", padx=18)
        pie = ctk.CTkFrame(cuerpo, fg_color="transparent")
        pie.pack(fill="x", padx=18, pady=(6, 16))
        boton(pie, "Cambiar", self._aceptar, tipo="principal",
              ancho=130).pack(side="right", padx=(8, 0))
        boton(pie, "Cancelar", self._cerrar, tipo="secundario",
              ancho=110).pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.bind("<Escape>", lambda _ev: self._cerrar())
        self._buscar()
        self._centrar(padre)
        self.buscar.foco()

    def _buscar(self):
        propio = self._linea["producto_id"]
        encontrados = [p for p in inventario.buscar_productos(
            self.buscar.obtener(), modo=inventario.AMBOS)
                       if p.id != propio and p.stock > 0][:30]
        self.lista.cargar([
            (p.id, (p.codigo, p.nombre, moneda(self._precio_de(p))), "")
            for p in encontrados])
        self._productos = {p.id: p for p in encontrados}

    def _elegir_nuevo(self, id_):
        p = self._productos.get(int(id_))
        if p is None:
            return
        self._nuevo = p
        self.elegido.configure(
            text=f"Se lleva: {p.nombre}",
            text_color=e.COLOR_TEXTO)
        exacto = self._precio_de(p)
        texto = f"{exacto:.2f}".rstrip("0").rstrip(".")
        self.precio.poner(texto)
        self._sugerido = (texto, exacto)
        self._actualizar()

    def _calcular(self):
        if self._nuevo is None:
            raise ValueError("Elige el producto que se lleva.")
        return anulaciones.vista_previa_cambio(
            self._venta["id"], self._linea["id"], self.unidades.obtener(),
            self._nuevo.id, self.unidades_nuevas.obtener(), self._precio(),
            a_deuda=self._a_deuda())

    def _precio_de(self, producto):
        """Precio por unidad del producto según cómo se vendió lo devuelto."""
        if self._por_mayor and producto.precio_mayor:
            return producto.precio_mayor
        return producto.precio_unidad

    def _precio(self):
        """El precio escrito; si no se tocó, el exacto (1.833333, no 1.83),
        para que 12 a S/ 22 la docena sumen 22.00."""
        texto = self.precio.obtener()
        if self._sugerido and texto == self._sugerido[0]:
            return self._sugerido[1]
        return texto

    def _poner_total(self, valor):
        caja = self.total.caja
        caja.configure(state="normal")
        caja.delete(0, "end")
        if valor is not None:
            caja.insert(0, moneda(valor))
        caja.configure(state="disabled")

    def _a_deuda(self):
        return self._pago is not None and self._pago.get() == NO_PAGADO

    def _actualizar(self):
        try:
            p = self._calcular()
        except ValueError as error:
            self.resumen.configure(text="")
            self._poner_total(None)
            self.error.configure(
                text="" if self._nuevo is None else str(error))
            return
        self.error.configure(text="")
        self._poner_total(p["valor_nuevo"])
        lineas = [f"• Cambia productos de {moneda(p['valor'])} por "
                  f"{moneda(p['valor_nuevo'])}."]
        if p["baja_deuda"] > 0:
            lineas.append(f"• Baja su deuda en {moneda(p['baja_deuda'])}.")
        if p["sube_deuda"] > 0:
            lineas.append(f"• Se suma a su deuda: {moneda(p['sube_deuda'])}.")
        if p["diferencia"] > 0:
            lineas.append(f"• Paga la diferencia: {moneda(p['diferencia'])}.")
        elif p["diferencia"] < 0:
            lineas.append(f"• Se le devuelve la diferencia: "
                          f"{moneda(-p['diferencia'])}.")
        elif not p["sube_deuda"] and not p["baja_deuda"]:
            lineas.append("• No paga ni se le devuelve dinero.")
        self.resumen.configure(text="\n".join(lineas))
        # La forma de pago solo se pide si hay plata de por medio.
        if p["diferencia"] != 0:
            if not self.forma.winfo_ismapped():
                self.forma.pack(fill="x", padx=18, pady=(0, 8),
                                before=self.danado)
        else:
            self.forma.pack_forget()
        # La ventana se ajusta a lo que muestra (sin hueco abajo), cuando la
        # pantalla ya terminó de acomodarse.
        self.after(120, self._ajustar_alto)

    def _ajustar_alto(self):
        if not self.winfo_exists() or not self.winfo_ismapped():
            return
        self.update_idletasks()
        if abs(self.winfo_height() - self.winfo_reqheight()) > 2:
            self.geometry(f"{self.winfo_width()}x{self.winfo_reqheight()}"
                          f"+{self.winfo_x()}+{self.winfo_y()}")

    def _aceptar(self):
        try:
            p = self._calcular()
        except ValueError as error:
            self.error.configure(text=str(error))
            return
        forma = self.forma.obtener()
        if p["diferencia"] != 0 and forma not in FORMAS_PAGO:
            self.error.configure(text="Elige la forma de pago de la diferencia.")
            return
        self.resultado = {
            "unidades": self.unidades.obtener(), "nuevo_id": self._nuevo.id,
            "unidades_nuevas": self.unidades_nuevas.obtener(),
            "precio": self._precio(), "forma": forma,
            "al_stock": not self.danado.get(), "a_deuda": self._a_deuda()}
        self._cerrar()

    def _cerrar(self):
        self.grab_release()
        self.destroy()

    def _centrar(self, padre):
        self.update_idletasks()
        ancho, alto = self.winfo_reqwidth(), self.winfo_reqheight()
        raiz = padre.winfo_toplevel()
        x = raiz.winfo_rootx() + (raiz.winfo_width() - ancho) // 2
        y = raiz.winfo_rooty() + (raiz.winfo_height() - alto) // 2
        self.geometry(f"{ancho}x{alto}+{max(x, 0)}+{max(y, 0)}")
        self.transient(raiz)
        self.wait_visibility()
        self.grab_set()
        self.focus_set()


class PantallaVentasHechas(ctk.CTkFrame):
    def __init__(self, padre):
        super().__init__(padre, fg_color="transparent")
        self._venta = None
        self._periodo = "Hoy"

        self.alerta = Alerta(self)
        self.alerta.pack(fill="x")

        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", pady=(0, e.ESPACIO))
        self.buscar = Campo(barra, "Buscar: cliente, producto, monto o número de venta",
                            ancho=300)
        self.buscar.pack(side="left")
        self.buscar.al_escribir(self.refrescar)
        self.selector = ctk.CTkSegmentedButton(
            barra, values=PERIODOS, command=self._cambiar_periodo,
            height=e.ALTO_CONTROL)
        self.selector.set(self._periodo)
        self.selector.pack(side="right", anchor="s")
        self._cuenta = ctk.CTkLabel(barra, text="", text_color=e.COLOR_TEXTO_SUAVE)
        self._cuenta.pack(side="left", padx=(16, 0), anchor="s", pady=(0, 6))

        tarjetas = ctk.CTkFrame(self, fg_color="transparent")
        tarjetas.pack(fill="x", pady=(0, e.ESPACIO))
        self._t = {}
        for i, (clave, titulo, icono) in enumerate([
                ("ventas", "Ventas", "Ventas"), ("total", "Total vendido", "Cobrar"),
                ("promedio", "Venta promedio", "Venta promedio"),
                ("anuladas", "Anuladas", "Anulados"),
                ("debe", "Por cobrar", "Crédito")]):
            tarjetas.grid_columnconfigure(i, weight=1, uniform="tarjeta")
            t = TarjetaResumen(tarjetas, titulo, icono=icono)
            t.grid(row=0, column=i, sticky="ew",
                   padx=(0 if i == 0 else e.ESPACIO // 2,
                         0 if i == 4 else e.ESPACIO // 2))
            self._t[clave] = t

        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True)
        # Misma grilla que las 5 tarjetas de arriba: la lista ocupa el ancho de
        # las 3 primeras y el detalle el de las 2 últimas, con el mismo espacio
        # entre medio. Así los bordes quedan alineados en cualquier tamaño.
        cuerpo.grid_columnconfigure((0, 1, 2, 3, 4), weight=1, uniform="tarjeta")
        cuerpo.grid_rowconfigure(0, weight=1)

        # La lista va en un contenedor que no pide ancho propio: así ocupa
        # justo el ancho de sus 3 tarjetas (si sus columnas no entran, en una
        # ventana chica, aparece la barra de abajo).
        caja_lista = tk.Frame(cuerpo, width=1, height=1, bg=e.COLOR_FONDO,
                              highlightthickness=0, bd=0)
        caja_lista.grid(row=0, column=0, columnspan=3, sticky="nsew",
                        padx=(0, e.ESPACIO // 2))
        caja_lista.pack_propagate(False)
        self.tabla = Tabla(caja_lista, COLUMNAS_VENTAS, alto=12, scroll_x=True)
        self.tabla.pack(fill="both", expand=True)
        self.tabla.al_elegir(self._elegir)

        self._detalle = ctk.CTkFrame(cuerpo, width=1)
        self._detalle.grid(row=0, column=3, columnspan=2, sticky="nsew",
                           padx=(e.ESPACIO // 2, 0))
        self._detalle.grid_propagate(False)
        self._detalle.pack_propagate(False)     # tampoco pide ancho propio
        self._crear_detalle()
        self.refrescar()

    # ------------------------------------------------------------ detalle
    def _crear_detalle(self):
        d = self._detalle
        self._titulo = ctk.CTkLabel(
            d, text="Elige una venta de la lista", anchor="w",
            font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold"))
        self._titulo.pack(fill="x", padx=14, pady=(12, 0))
        self._sub = ctk.CTkLabel(d, text="", anchor="w", justify="left",
                                 text_color=e.COLOR_TEXTO_SUAVE, wraplength=390)
        self._sub.pack(fill="x", padx=14)
        self.t_lineas = Tabla(d, COLUMNAS_LINEAS, alto=3).solo_sus_filas()
        self.t_lineas.pack(fill="x", padx=14, pady=(8, 6))
        # Resumen de dinero: subtotal, descuento, total, pagado y debe
        self._resumen = ctk.CTkFrame(d, fg_color=e.COLOR_FONDO, border_width=1,
                                     border_color=e.COLOR_BORDE)
        self._resumen.pack(fill="x", padx=14, pady=(0, 6))
        self._resumen.grid_columnconfigure(1, weight=1)
        self._cifras = {}
        for fila, (clave, texto) in enumerate([
                ("subtotal", "Subtotal"), ("descuento", "Descuento"),
                ("total", "Total"), ("pagado", "Pagado"), ("debe", "Debe")]):
            negrita = clave in ("total", "debe")
            ctk.CTkLabel(self._resumen, text=texto, anchor="w", height=20,
                         text_color=e.COLOR_TEXTO if negrita else e.COLOR_TEXTO_SUAVE,
                         font=ctk.CTkFont(weight="bold" if negrita else "normal")
                         ).grid(row=fila, column=0, sticky="w", padx=10,
                                pady=(6 if fila == 0 else 0, 6 if fila == 4 else 0))
            self._cifras[clave] = ctk.CTkLabel(
                self._resumen, text="", anchor="e", height=20,
                font=ctk.CTkFont(weight="bold" if negrita else "normal"))
            self._cifras[clave].grid(row=fila, column=1, sticky="e", padx=10,
                                     pady=(6 if fila == 0 else 0, 6 if fila == 4 else 0))
        ctk.CTkLabel(d, text="Pagos", anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(fill="x", padx=14)
        self.t_pagos = Tabla(d, COLUMNAS_PAGOS, alto=3).solo_sus_filas()
        self.t_pagos.pack(fill="x", padx=14, pady=(2, 4))
        self._pagos = ctk.CTkLabel(d, text="", anchor="w", justify="left",
                                   wraplength=390)
        self._pagos.pack(fill="x", padx=14)
        self._nota = ctk.CTkLabel(d, text="", anchor="w", justify="left",
                                  wraplength=390, text_color=e.COLOR_PELIGRO)
        self._nota.pack(fill="x", padx=14, pady=(6, 0))
        pie = ctk.CTkFrame(d, fg_color="transparent")
        pie.pack(side="bottom", fill="x", padx=14, pady=14)
        self.b_anular = boton(pie, "Anular venta", self._anular, tipo="peligro",
                              ancho=125)
        self.b_anular.pack(side="right")
        self.b_cambiar = boton(pie, "Cambiar", self._cambiar,
                               tipo="secundario", ancho=100)
        self.b_cambiar.pack(side="right", padx=(0, 8))
        self.b_devolver = boton(pie, "Devolver", self._devolver,
                                tipo="secundario", ancho=100)
        self.b_devolver.pack(side="right", padx=(0, 8))
        self.b_cambiar.configure(state="disabled")
        self.b_anular.configure(state="disabled")
        self.b_devolver.configure(state="disabled")
        # La nota de venta va en su propia fila: los tres botones de arriba ya
        # ocupan todo el ancho del panel en la ventana chica.
        pie_nota = ctk.CTkFrame(d, fg_color="transparent")
        pie_nota.pack(side="bottom", fill="x", padx=14, pady=(6, 0))
        self.b_nota = boton(pie_nota, "Nota de venta", self._ver_nota,
                            tipo="secundario", ancho=150)
        self.b_nota.pack(side="right")
        self.b_nota.configure(state="disabled")
        # Los botones van primero en el reparto: siempre se ven, aunque la
        # ventana sea chica (lo de arriba se achica, no ellos).
        pie.pack_configure(before=self._titulo)
        pie_nota.pack_configure(after=pie)
        self._ayuda = ctk.CTkLabel(
            d, text="", anchor="w", justify="left", wraplength=390,
            text_color=e.COLOR_PRIMARIO, font=ctk.CTkFont(weight="bold"))
        self._ayuda.pack(side="bottom", fill="x", padx=14, before=self._titulo)
        self.t_lineas.al_elegir(self._elegir_linea)

    def _mostrar(self, v):
        self._venta = v
        self._titulo.configure(text=f"Venta {v['numero']}")
        sub = (f"{fecha_corta(v['fecha'])} {v['fecha'][11:16]}  ·  {v['cliente']}"
               f"\nVendió: {v['vendedor'] or '—'}")
        self._sub.configure(text=sub)
        self._cifras["subtotal"].configure(text=moneda(v["subtotal"]))
        self._cifras["descuento"].configure(
            text=moneda(v["descuento"]) if v["descuento"] else "-")
        self._cifras["total"].configure(text=moneda(v["total"]))
        self._cifras["pagado"].configure(text=moneda(v["pagado"]))
        debe = v["debe"] if v["estado"] == "activa" else 0
        self._cifras["debe"].configure(
            text=moneda(debe) if debe else "-",
            text_color=e.COLOR_AVISO if debe else e.COLOR_TEXTO)
        self.t_pagos.cargar([
            (i, (fecha_corta(p["fecha"]), p["forma_pago"], moneda(p["monto"])), "")
            for i, p in enumerate(v["pagos"])])
        filas = [
            (l["id"], (f"{l['nombre']}", _TIPO.get(l["tipo"], "-"),
                       f"{l['cantidad']:g}",
                       moneda(l["precio_unitario"]), moneda(l["subtotal"])), "")
            for l in v["lineas"]]
        # Lo devuelto o cambiado NO desaparece de la venta: sigue en la lista,
        # en rojo (Anulada) o amarillo (Cambio).
        for i, x in enumerate(v["devoluciones"]):
            cambio = bool(x["nombre_nuevo"])
            precio = x["valor"] / x["cantidad"] if x["cantidad"] else 0
            filas.append((f"dev-{i}",
                          (f"{x['nombre']}  ({'Cambio' if cambio else 'Devuelto'})",
                           "-", f"{x['cantidad']:g}", moneda(precio),
                           moneda(x["valor"])),
                          "aviso" if cambio else "peligro"))
        self.t_lineas.cargar(filas)
        texto = "" if v["pagos"] else "Sin pagos registrados."
        if v["devoluciones"]:
            texto += "Devoluciones y cambios:\n" + "\n".join(
                f"{fecha_corta(x['fecha'])}  {x['cantidad']:g} × {x['nombre']}"
                + (f" → cambio por {x['cantidad_nueva']:g} × {x['nombre_nuevo']}"
                   if x["nombre_nuevo"] else f" ({moneda(x['valor'])})")
                for x in v["devoluciones"])
        self._pagos.configure(text=texto.strip())
        if v["anulacion"]:
            self._nota.configure(
                text=f"ANULADA el {fecha_corta(v['anulacion']['fecha'])}.\n"
                     f"Motivo: {v['anulacion']['motivo']}\n"
                     + ("Las unidades volvieron al stock."
                        if v["anulacion"]["al_stock"]
                        else "Las unidades NO volvieron al stock (dañadas)."))
        else:
            self._nota.configure(text="")
        activa = v["estado"] == "activa"
        self.b_nota.configure(state="normal")
        self.b_anular.configure(state="normal" if activa else "disabled")
        self.b_devolver.configure(state="disabled")
        self.b_cambiar.configure(state="disabled")
        self._ayuda.configure(
            text="Para devolver o cambiar un producto, haz clic en él en la "
                 "tabla de productos." if activa else "")

    def _elegir_linea(self, _id):
        if str(_id).startswith("dev-"):       # fila ya devuelta o cambiada
            self.b_devolver.configure(state="disabled")
            self.b_cambiar.configure(state="disabled")
            return
        if self._venta and self._venta["estado"] == "activa":
            self.b_devolver.configure(state="normal")
            self.b_cambiar.configure(state="normal")
            self._ayuda.configure(text="")

    def _limpiar_detalle(self):
        self._venta = None
        self._titulo.configure(text="Elige una venta de la lista")
        for et in (self._sub, self._pagos, self._nota):
            et.configure(text="")
        for cifra in self._cifras.values():
            cifra.configure(text="")
        self.t_lineas.vaciar()
        self.t_pagos.vaciar()
        self.b_nota.configure(state="disabled")
        self.b_anular.configure(state="disabled")
        self.b_devolver.configure(state="disabled")
        self.b_cambiar.configure(state="disabled")
        self._ayuda.configure(text="")

    # ------------------------------------------------------------ acciones
    def _ver_nota(self):
        """La nota de venta de la venta elegida, para dársela al cliente."""
        if self._venta:
            ver_comprobante(self, self._venta["id"])

    def _cambiar_periodo(self, periodo):
        self._periodo = periodo
        self.refrescar()

    def _elegir(self, id_):
        v = anulaciones.detalle_venta(int(id_))
        if v:
            self._mostrar(v)

    def _anular(self):
        v = self._venta
        if not v or v["estado"] != "activa":
            return
        dialogo = _DialogoAnular(self, v)
        self.wait_window(dialogo)
        if not dialogo.resultado:
            return
        motivo, al_stock = dialogo.resultado
        try:
            r = anulaciones.anular_venta(v["id"], motivo, volver_al_stock=al_stock)
        except ValueError as error:
            self.alerta.mostrar(str(error), "error", 6)
            return
        msg = (f"Venta {r['numero']} anulada. " + (
            "Las unidades volvieron al stock." if r["volvio_al_stock"]
            else "Las unidades no volvieron al stock."))
        if r["total_devuelto"] > 0:
            msg += f" Devuelve {moneda(r['total_devuelto'])} al cliente."
        self.alerta.mostrar(msg, "ok", 8)
        self.refrescar()
        self._elegir(v["id"])

    def _devolver(self):
        v, id_linea = self._venta, self.t_lineas.seleccionado()
        if not v or id_linea is None or v["estado"] != "activa":
            return
        linea = next((l for l in v["lineas"] if str(l["id"]) == str(id_linea)), None)
        if linea is None:
            return
        dialogo = _DialogoDevolver(self, v, linea)
        self.wait_window(dialogo)
        if not dialogo.resultado:
            return
        unidades, forma, al_stock = dialogo.resultado
        try:
            r = anulaciones.devolver_producto(
                v["id"], linea["id"], unidades, forma_pago=forma,
                volver_al_stock=al_stock)
        except ValueError as error:
            self.alerta.mostrar(str(error), "error", 6)
            return
        msg = (f"Devolución registrada: {r['cantidad']:g} × {r['producto']}. "
               + ("Volvió al stock." if r["volvio_al_stock"]
                  else "No volvió al stock."))
        if r["baja_deuda"] > 0:
            msg += f" La deuda bajó {moneda(r['baja_deuda'])}."
        if r["dinero"] > 0:
            msg += f" Devuelve {moneda(r['dinero'])} al cliente."
        self.alerta.mostrar(msg, "ok", 8)
        self.refrescar()
        self._elegir(v["id"])

    def _cambiar(self):
        v, id_linea = self._venta, self.t_lineas.seleccionado()
        if not v or id_linea is None or v["estado"] != "activa":
            return
        linea = next((l for l in v["lineas"] if str(l["id"]) == str(id_linea)), None)
        if linea is None:
            return
        dialogo = _DialogoCambiar(self, v, linea)
        self.wait_window(dialogo)
        d = dialogo.resultado
        if not d:
            return
        try:
            r = anulaciones.cambiar_producto(
                v["id"], linea["id"], d["unidades"], d["nuevo_id"],
                d["unidades_nuevas"], d["precio"], forma_pago=d["forma"],
                volver_al_stock=d["al_stock"], a_deuda=d["a_deuda"])
        except ValueError as error:
            self.alerta.mostrar(str(error), "error", 6)
            return
        msg = (f"Cambio registrado: {r['cantidad']:g} × {r['devuelto']} por "
               f"{r['cantidad_nueva']:g} × {r['nuevo']}.")
        if r["sube_deuda"] > 0:
            msg += f" Se sumó {moneda(r['sube_deuda'])} a su deuda."
        if r["diferencia"] > 0:
            msg += f" El cliente pagó {moneda(r['diferencia'])} de diferencia."
        elif r["diferencia"] < 0:
            msg += f" Se le devolvió {moneda(-r['diferencia'])}."
        self.alerta.mostrar(msg, "ok", 8)
        self.refrescar()
        self._elegir(v["id"])

    def refrescar(self):
        """Vuelve a leer la lista (se llama al entrar y al filtrar)."""
        desde, hasta = _rango(self._periodo)
        filas = anulaciones.listar_ventas(desde, hasta, self.buscar.obtener(),
                                          limite=LIMITE_LISTA + 1)
        hay_mas = len(filas) > LIMITE_LISTA
        filas = filas[:LIMITE_LISTA]
        elegida = self._venta["id"] if self._venta else None

        def estado(f):
            if f["estado"] == "anulada":
                return "Anulada", "peligro"
            if f["debe"] > 0:
                return f"Debe {moneda(f['debe'])}", "aviso"
            if f["con_devolucion"]:
                return "Con devolución", "aviso"
            return "Pagada", ""

        self.tabla.cargar([
            (f["id"], (f["numero"], f"{fecha_corta(f['fecha'])} {f['fecha'][11:16]}",
                       moneda(f["total"]), estado(f)[0], f["forma"] or "-",
                       entero(f["unidades"]), f["vendedor"] or "-", f["cliente"]),
             estado(f)[1])
            for f in filas])
        activas = [f for f in filas if f["estado"] != "anulada"]
        anuladas = [f for f in filas if f["estado"] == "anulada"]
        self._t["ventas"].actualizar(entero(len(activas)))
        vendido = sum(f["total"] for f in activas)
        self._t["total"].actualizar(moneda(vendido))
        self._t["promedio"].actualizar(
            moneda(vendido / len(activas)) if activas else moneda(0))
        self._t["anuladas"].actualizar(
            f"{entero(len(anuladas))} · {moneda(sum(f['total'] for f in anuladas))}",
            e.COLOR_PELIGRO if anuladas else None)
        debe = sum(f["debe"] for f in activas)
        self._t["debe"].actualizar(moneda(debe), e.COLOR_AVISO if debe else None)
        n = len(filas)
        texto = f"{n} {'venta' if n == 1 else 'ventas'}"
        if hay_mas:
            texto += f" (se muestran las últimas {LIMITE_LISTA}: elige un periodo más corto)"
        self._cuenta.configure(text=texto)
        if elegida is not None and self.tabla.arbol.exists(str(elegida)):
            self.tabla.arbol.selection_set(str(elegida))
        elif elegida is not None:
            self._limpiar_detalle()