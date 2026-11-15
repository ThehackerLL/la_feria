"""Pestaña «Huella digital»: cada producto vendido, sin poder borrar ni cambiar nada.

Una fila por producto vendido, con lo que valía ese día. Si una venta se anula
o se devuelve o cambia un producto, la fila sigue aquí y solo cambia «Estado» (rojo: anulada; amarillo: cambio).
Arriba hay cinco tarjetas (productos vendidos, total vendido, ganancia, anulados
y cambios) del periodo elegido; lo anulado no cuenta en los totales. «Solo
anulados» y «Solo cambios» filtran la tabla (juntos muestran ambos).
Si alguien edita la base de datos por fuera, aparece un aviso rojo.
"""
import customtkinter as ctk

from app.interfaz import estilos as e
from app.interfaz.componentes import Tabla, TarjetaResumen
from app.servicios import huella
from app.utilidades.formato import entero, moneda

_COLUMNAS = [
    # En pantallas chicas (o con escala de Windows alta) aparece la barra de
    # desplazamiento horizontal. «Producto» se estira.
    ("fecha", "Fecha y hora", 130, "w"),
    ("vendedor", "Vendedor", 150, "w"),
    ("cliente", "Cliente", 250, "w"),
    ("codigo", "Código", 75, "w"),
    ("producto", "Producto", 110, "w", True),
    ("tipo", "Tipo de venta", 115, "w"),
    ("cantidad", "Cantidad", 90, "center"),
    ("costo", "Costo", 72, "e"),
    ("descuento", "Descuento", 96, "e"),
    ("precio", "Precio de venta", 150, "e"),
    ("ganancia", "Ganancia", 90, "e"),
    ("forma", "Forma de pago", 150, "w"),
    ("estado", "Estado", 150, "w"),
]


def _fecha_hora(texto):
    """'2026-11-02 14:40:05' -> '02/11/2026 14:40'."""
    dia, _, hora = str(texto).partition(" ")
    a, m, d = (dia.split("-") + ["", "", ""])[:3]
    return f"{d}/{m}/{a} {hora[:5]}".strip()


class PantallaHuella(ctk.CTkFrame):
    def __init__(self, padre):
        super().__init__(padre, fg_color="transparent")
        self._periodo = "hoy"
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", pady=(0, e.ESPACIO))
        self._b_periodo = {}
        for p in huella.PERIODOS:
            b = ctk.CTkButton(fila, text=p.capitalize(), width=100,
                              height=e.ALTO_CONTROL, font=ctk.CTkFont(weight="bold"),
                              command=lambda x=p: self._elegir(x))
            b.pack(side="left", padx=(0, 8))
            self._b_periodo[p] = b
        self._cuenta = ctk.CTkLabel(fila, text="", text_color=e.COLOR_TEXTO_SUAVE)
        self._cuenta.pack(side="left", padx=(8, 0))
        self._solo_cambios = ctk.CTkCheckBox(fila, text="Solo cambios",
                                             command=self.refrescar)
        self._solo_cambios.pack(side="right")
        self._solo_anulados = ctk.CTkCheckBox(fila, text="Solo anulados",
                                              command=self.refrescar)
        self._solo_anulados.pack(side="right", padx=(0, e.MARGEN))
        tarjetas = ctk.CTkFrame(self, fg_color="transparent")
        tarjetas.pack(fill="x", pady=(0, e.ESPACIO))
        self._t = {}
        for i, (clave, titulo) in enumerate([
                ("productos", "Productos vendidos"), ("vendido", "Total vendido"),
                ("ganancia", "Ganancia"), ("anulados", "Anulados"),
                ("cambios", "Cambios")]):
            tarjetas.grid_columnconfigure(i, weight=1, uniform="tarjeta")
            t = TarjetaResumen(tarjetas, titulo)
            t.grid(row=0, column=i, sticky="ew",
                   padx=(0 if i == 0 else e.ESPACIO // 2,
                         0 if i == 4 else e.ESPACIO // 2))
            self._t[clave] = t
        self._alerta = ctk.CTkLabel(
            self, text="", anchor="w", justify="left", wraplength=900,
            fg_color=e.COLOR_PELIGRO_FONDO, text_color=e.COLOR_PELIGRO,
            corner_radius=e.RADIO, font=ctk.CTkFont(weight="bold"))
        self.tabla = Tabla(self, _COLUMNAS, alto=18, scroll_x=True)
        self.tabla.pack(fill="both", expand=True)

    def _elegir(self, periodo):
        self._periodo = periodo
        self.refrescar()

    def refrescar(self):
        for clave, b in self._b_periodo.items():
            activo = clave == self._periodo
            b.configure(fg_color=e.COLOR_PRIMARIO if activo else e.COLOR_NEUTRO,
                        hover_color=e.COLOR_PRIMARIO_HOVER if activo else e.COLOR_NEUTRO_HOVER,
                        text_color="#FFFFFF" if activo else e.COLOR_TEXTO)
        todas = huella.listar(self._periodo)
        r = huella.totales(todas)
        self._t["productos"].actualizar(entero(r["productos"]))
        self._t["vendido"].actualizar(moneda(r["vendido"]))
        self._t["ganancia"].actualizar(moneda(r["ganancia"]))
        self._t["anulados"].actualizar(
            f"{entero(r['anulados'])} · {moneda(r['valor_anulado'])}",
            e.COLOR_PELIGRO if r["anulados"] else None)
        self._t["cambios"].actualizar(entero(r["cambios"]),
                                      e.COLOR_AVISO if r["cambios"] else None)
        solo_a, solo_c = self._solo_anulados.get(), self._solo_cambios.get()
        filas = todas
        if solo_a or solo_c:
            filas = [f for f in todas
                     if (solo_a and f["unid_anuladas"]) or (solo_c and f["unid_cambiadas"])]
        self.tabla.cargar([
            (f["id"], (_fecha_hora(f["fecha"]), f["vendedor"] or "-", f["cliente"],
                       f["codigo"], f["producto"], f["tipo_venta"],
                       entero(f["cantidad"]), moneda(f["costo"]),
                       moneda(f["descuento"]) if f["descuento"] else "-",
                       moneda(f["precio"]), moneda(f["ganancia"]),
                       f["forma_pago"], f["estado"]),
             f["color"])
            for f in filas])
        texto = f"{len(filas)} {'producto' if len(filas) == 1 else 'productos'}"
        if len(filas) >= huella.LIMITE:
            texto += f" (se muestran los últimos {huella.LIMITE})"
        self._cuenta.configure(text=texto)
        malo = huella.verificar()
        if malo is None:
            self._alerta.pack_forget()
        else:
            self._alerta.configure(
                text=f"  ATENCIÓN: este registro fue modificado fuera del programa "
                     f"(línea {malo}). Los datos pueden no ser confiables.  ")
            self._alerta.pack(fill="x", pady=(0, e.ESPACIO), before=self.tabla)