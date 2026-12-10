"""Sección Productos (dentro de Caja y reportes): qué se vende y qué no.

Una sola tabla con TODOS los productos, del que más se vendió al que menos en el
periodo (Hoy, Semana, Mes o Año). Los 10 primeros salen en verde y los 10
últimos en rojo. «Los primeros» y «Los últimos» muestran solo esos 10 (juntos,
los 20). La ganancia y el dinero parado (stock x costo) son datos de costos:
salen ocultos hasta pulsar «Mostrar costos».
"""
from datetime import date

import customtkinter as ctk

from app.interfaz import estilos as e, iconos
from app.interfaz.componentes import Tabla
from app.servicios import reportes
from app.utilidades.formato import entero, moneda

OCULTO = "••••"
COLUMNAS = [
    ("pos", "N.º", 50, "e"),
    ("nombre", "Producto", 150, "w", True),
    ("stock", "Stock", 75, "e"),
    ("unidades", "Unidades", 90, "e"),
    ("vendido", "Vendido", 110, "e"),
    ("ganancia", "Ganancia", 110, "e"),
    ("ultima", "Última venta", 130, "w"),
    ("valor", "Dinero parado", 125, "e"),
]
_COLOR = {"primeros": "bueno", "ultimos": "peligro", "": ""}


def _hace(dias):
    if dias is None:
        return "Nunca"
    if dias == 0:
        return "Hoy"
    return "Ayer" if dias == 1 else f"Hace {dias} días"


class PantallaMovimiento(ctk.CTkFrame):
    def __init__(self, padre):
        super().__init__(padre, fg_color="transparent")
        self._periodo = "mes"
        self._ver_costos = False
        self._crear_barra()
        self.tabla = Tabla(self, COLUMNAS, alto=16, scroll_x=True)
        self.tabla.pack(fill="both", expand=True)
        self._nota = ctk.CTkLabel(self, text="", anchor="w", justify="left",
                                  wraplength=1100, text_color=e.COLOR_TEXTO_SUAVE)
        self._nota.pack(fill="x", pady=(6, 0))
        self.refrescar()

    def _crear_barra(self):
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", pady=(0, e.ESPACIO))
        self._b_periodo = {}
        for p in reportes.PERIODOS:
            b = ctk.CTkButton(fila, text=p.capitalize(), width=100,
                              height=e.ALTO_CONTROL, font=ctk.CTkFont(weight="bold"),
                              command=lambda x=p: self._elegir(x))
            b.pack(side="left", padx=(0, 8))
            self._b_periodo[p] = b
        self._b_ojo = ctk.CTkButton(
            fila, text="Mostrar costos", width=140, height=e.ALTO_CONTROL,
            fg_color=e.COLOR_NEUTRO, hover_color=e.COLOR_NEUTRO_HOVER,
            text_color=e.COLOR_TEXTO, font=ctk.CTkFont(weight="bold"),
            command=self._alternar_costos)
        iconos.marcar(self._b_ojo, "Ver", e.COLOR_TEXTO)
        self._b_ojo.pack(side="right")
        self._solo_ultimos = ctk.CTkCheckBox(fila, text="Los últimos",
                                             command=self.refrescar)
        self._solo_ultimos.pack(side="right", padx=(0, e.MARGEN))
        self._solo_primeros = ctk.CTkCheckBox(fila, text="Los primeros",
                                              command=self.refrescar)
        self._solo_primeros.pack(side="right", padx=(0, e.MARGEN))

    def _elegir(self, periodo):
        self._periodo = periodo
        self.refrescar()

    def _alternar_costos(self):
        self._ver_costos = not self._ver_costos
        self.refrescar()

    def refrescar(self):
        hoy = date.today()
        p = self._periodo
        for clave, b in self._b_periodo.items():
            activo = clave == p
            b.configure(fg_color=e.COLOR_PRIMARIO if activo else e.COLOR_NEUTRO,
                        hover_color=e.COLOR_PRIMARIO_HOVER if activo else e.COLOR_NEUTRO_HOVER,
                        text_color="#FFFFFF" if activo else e.COLOR_TEXTO)
            iconos.periodo(b, clave, activo)
        self._b_ojo.configure(text="Ocultar costos" if self._ver_costos
                              else "Mostrar costos")
        # En un solo día no se puede saber qué está parado: no hay «últimos».
        if p == "hoy":
            self._solo_ultimos.deselect()
            self._solo_ultimos.configure(state="disabled")
        else:
            self._solo_ultimos.configure(state="normal")

        todos = reportes.ranking_productos(p, hoy)
        quiere = set()
        if self._solo_primeros.get():
            quiere.add("primeros")
        if self._solo_ultimos.get():
            quiere.add("ultimos")
        filas = [f for f in todos if f["marca"] in quiere] if quiere else todos
        self.tabla.cargar([
            (f["id"], (entero(f["posicion"]), f["nombre"], entero(f["stock"]),
                       entero(f["unidades"]), moneda(f["vendido"]),
                       moneda(f["ganancia"]) if self._ver_costos else OCULTO,
                       _hace(f["dias_sin_vender"]),
                       moneda(f["valor_parado"]) if self._ver_costos else OCULTO),
             _COLOR[f["marca"]])
            for f in filas])

        if not todos:
            self._nota.configure(text="No hubo ventas en este periodo."
                                 if p == "hoy" else "No hay productos para mostrar.")
        else:
            nota = ("Verde: los 10 más vendidos. Rojo: los 10 menos vendidos. "
                    "Un producto de los últimos con mucho stock es el que más "
                    "dinero tiene parado.")
            if p == "hoy":
                nota = ("Hoy: solo se ven los productos vendidos hoy (no hay "
                        "«últimos»). Verde: los 10 más vendidos.")
            self._nota.configure(text=nota)