"""Huella digital → Acción: lo delicado que hizo el vendedor en Ventas.

Una fila por acción (quitar un producto de la venta, bajar un precio, dar un
descuento o descartar una venta en espera), con quién, cuándo, sobre qué
producto o venta, cuántas unidades y el monto. Sale del registro sellado
(servicios/vigilancia.py): no se puede borrar ni cambiar.

Arriba: el periodo, un filtro por tipo de acción (marcados juntos muestran
todo lo marcado; ninguno = todo) y una tarjeta por tipo con cuántas hubo y el
monto. La más nueva va primero (hoy, después ayer…).
Las acciones hechas fuera de horario salen en amarillo.
"""
import customtkinter as ctk

from app.interfaz import estilos as e, iconos
from app.interfaz.componentes import Tabla, TarjetaResumen
from app.servicios import accesos, vigilancia
from app.utilidades.formato import entero, moneda

_COLUMNAS = [
    ("fecha", "Fecha y hora", 135, "w"),
    ("vendedor", "Vendedor", 170, "w"),
    ("accion", "Acción", 140, "w"),
    ("sobre", "Producto o venta", 260, "w"),
    ("cantidad", "Cantidad", 85, "center"),
    ("monto", "Monto", 110, "e"),
    ("horario", "Horario", 130, "w"),
    ("detalle", "Detalle", 260, "w", True),
]
# Qué significa «Monto» en cada acción (se explica en el título de la tarjeta)
_TARJETAS = [
    (vigilancia.QUITO, "Productos quitados"),
    (vigilancia.BAJO_PRECIO, "Precios bajados"),
    (vigilancia.DESCUENTO, "Descuentos"),
    (vigilancia.DESCARTO, "Ventas descartadas"),
]


def _fecha_hora(texto):
    """'2026-11-02 14:40:05' -> '02/11/2026 14:40'."""
    dia, _, hora = str(texto).partition(" ")
    a, m, d = (dia.split("-") + ["", "", ""])[:3]
    return f"{d}/{m}/{a} {hora[:5]}".strip()


class PantallaAcciones(ctk.CTkFrame):
    def __init__(self, padre):
        super().__init__(padre, fg_color="transparent")
        self._periodo = "7 días"
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", pady=(0, e.ESPACIO))
        self._b_periodo = {}
        for p in accesos.PERIODOS:
            b = ctk.CTkButton(fila, text=p.capitalize(), width=100,
                              height=e.ALTO_CONTROL, font=ctk.CTkFont(weight="bold"),
                              command=lambda x=p: self._elegir(x))
            b.pack(side="left", padx=(0, 8))
            self._b_periodo[p] = b
        self._cuenta = ctk.CTkLabel(fila, text="", text_color=e.COLOR_TEXTO_SUAVE)
        self._cuenta.pack(side="left", padx=(8, 0))
        # Filtro por tipo de acción
        self._filtros = {}
        for tipo in reversed(vigilancia.TIPOS):
            c = ctk.CTkCheckBox(fila, text=tipo, command=self.refrescar)
            c.pack(side="right", padx=(12, 0))
            self._filtros[tipo] = c
        tarjetas = ctk.CTkFrame(self, fg_color="transparent")
        tarjetas.pack(fill="x", pady=(0, e.ESPACIO))
        self._t = {}
        for i, (tipo, titulo) in enumerate(_TARJETAS):
            tarjetas.grid_columnconfigure(i, weight=1, uniform="tarjeta")
            t = TarjetaResumen(tarjetas, titulo)
            t.grid(row=0, column=i, sticky="ew",
                   padx=(0 if i == 0 else e.ESPACIO // 2,
                         0 if i == len(_TARJETAS) - 1 else e.ESPACIO // 2))
            self._t[tipo] = t
        self.tabla = Tabla(self, _COLUMNAS, alto=14, scroll_x=True)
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
            iconos.periodo(b, clave, activo)
        filas = vigilancia.listar(self._periodo)
        tot = vigilancia.totales(filas)
        for tipo, _titulo in _TARJETAS:
            n, monto = tot[tipo]
            texto = entero(n) if tipo == vigilancia.BAJO_PRECIO else \
                f"{entero(n)} · {moneda(monto)}"
            self._t[tipo].actualizar(texto)
        marcados = {t for t, c in self._filtros.items() if c.get()}
        mostrar = [f for f in filas if f["accion"] in marcados] if marcados else filas
        self.tabla.cargar([
            (f["id"], (_fecha_hora(f["fecha"]), f["vendedor"], f["accion"],
                       f["sobre"],
                       entero(f["cantidad"]) if f["cantidad"] else "-",
                       moneda(f["monto"]) if f["monto"] is not None else "-",
                       "Fuera de horario" if f["fuera_horario"] else "-",
                       f["detalle"]),
             "aviso" if f["fuera_horario"] else "")
            for f in mostrar])
        n = len(mostrar)
        self._cuenta.configure(text=f"{n} {'acción' if n == 1 else 'acciones'}")
