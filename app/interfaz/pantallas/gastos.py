"""Pestaña «Gastos»: lo que sale de la caja y no es mercadería (desayuno, luz,
bolsas, transporte…).

- Cualquier usuario anota un gasto; queda su cuenta como «Anotado por».
- Todo gasto sale del efectivo de la caja de hoy.
- Se elige primero la categoría; Concepto ofrece solo los nombres de esa
  categoría (Servicios: luz, agua…). «Para quién» ofrece las personas. Salen de
  una lista de nombres, no de lo escrito en los gastos.
- Si lo escrito no está en la lista, pregunta antes de agregarlo; si se parece a
  uno que ya existe, pregunta cuál es el bueno. Cerrar la pregunta (X o Esc)
  CANCELA: no se anota nada y el formulario queda como estaba.
- El botón «Nombres» (lo puede abrir cualquier usuario) agrega, quita y une nombres.
- Sin clave solo se ven los gastos de hoy. El historial (7 días, este mes,
  todas) y sus totales piden la clave de administración; al salir de la pestaña
  se vuelve a bloquear.
- Un gasto no se borra: cualquier usuario lo anula (con motivo, queda su nombre)
  y queda en rojo.
"""
import customtkinter as ctk

from app.interfaz import estilos as e, iconos
from app.interfaz.clave_dueno import DialogoClaveDueno
from app.interfaz.componentes import (Alerta, Campo, CampoLista, Tabla,
                                      TarjetaResumen, _Dialogo, boton)
from app.interfaz.dialogo_formulario import pedir_formulario
from app.interfaz.nombres_gastos import VentanaNombres
from app.servicios import caja, gastos, seguridad
from app.utilidades.formato import moneda

_COLUMNAS = [
    ("fecha", "Fecha y hora", 135, "w"),
    ("usuario", "Anotado por", 150, "w"),
    ("concepto", "Concepto", 180, "w", True),
    ("para", "Para quién", 130, "w"),
    ("categoria", "Categoría", 100, "w"),
    ("monto", "Monto", 90, "e"),
    ("estado", "Estado", 90, "w"),
    ("motivo", "Motivo", 200, "w"),
]


def _fecha_hora(texto):
    """'2026-11-02 14:40:05' -> '02/11/2026 14:40'."""
    dia, _, hora = str(texto).partition(" ")
    a, m, d = (dia.split("-") + ["", "", ""])[:3]
    return f"{d}/{m}/{a} {hora[:5]}".strip()


class PantallaGastos(ctk.CTkFrame):
    def __init__(self, padre):
        super().__init__(padre, fg_color="transparent")
        self._periodo = "hoy"
        self._historial = False          # True mientras el dueño lo desbloquea
        self._filas = []
        self.alerta = Alerta(self)
        self.alerta.pack(fill="x")
        self._crear_formulario()
        self._crear_resumen()
        self._crear_lista()
        self.bind("<Unmap>", self._al_salir)

    # ------------------------------------------------------------ formulario
    def _crear_formulario(self):
        tarjeta = ctk.CTkFrame(self, border_width=1, border_color=e.COLOR_BORDE)
        tarjeta.pack(fill="x", pady=(0, e.ESPACIO))
        ctk.CTkLabel(tarjeta, text="Anotar un gasto", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=14, pady=(10, 0))
        self._texto_caja = ctk.CTkLabel(tarjeta, text="", anchor="w",
                                        text_color=e.COLOR_TEXTO_SUAVE)
        self._texto_caja.pack(fill="x", padx=14)
        fila = ctk.CTkFrame(tarjeta, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=(6, 12))
        # Primero la categoría: Concepto solo ofrece lo ya anotado en ESA categoría
        # (en «Servicios»: luz, agua…; no desayuno). Concepto y «Para quién»
        # recuerdan lo escrito: se escribe una vez y después sale en la lista.
        self.f_categoria = CampoLista(fila, "Categoría", gastos.CATEGORIAS, ancho=140)
        self.f_categoria.poner(gastos.CATEGORIAS[0])
        self.f_categoria.pack(side="left", padx=(0, 10))
        self.f_categoria.caja.configure(command=lambda _v: self._cargar_sugerencias())
        self.f_concepto = CampoLista(fila, "Concepto (desayuno, luz, bolsas…)",
                                     ancho=250)
        self.f_concepto.pack(side="left", padx=(0, 10))
        self.f_concepto.caja.bind("<Return>", lambda _ev: self.f_para.caja.focus_set())
        self.f_para = CampoLista(fila, "Para quién (opcional)", ancho=170)
        self.f_para.pack(side="left", padx=(0, 10))
        self.f_para.caja.bind("<Return>", lambda _ev: self.f_monto.foco())
        self.f_monto = Campo(fila, "Monto (S/)", ancho=110)
        self.f_monto.pack(side="left", padx=(0, 10))
        self.f_monto.al_enter(self._anotar)
        self.b_anotar = boton(fila, "Anotar gasto", self._anotar, "ok", ancho=130)
        self.b_anotar.pack(side="left", pady=(18, 0))

    # --------------------------------------------------------------- resumen
    def _crear_resumen(self):
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", pady=(0, e.ESPACIO))
        for i in range(3):
            fila.grid_columnconfigure(i, weight=1, uniform="tarjetas")
        self.t_total = TarjetaResumen(fila, "Total gastado", moneda(0))
        self.t_cuantos = TarjetaResumen(fila, "Gastos anotados", "0")
        self.t_mayor = TarjetaResumen(fila, "Categoría con más gasto", "-")
        for i, t in enumerate((self.t_total, self.t_cuantos, self.t_mayor)):
            t.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 8, 0))

    # ----------------------------------------------------------------- lista
    def _crear_lista(self):
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", pady=(0, e.ESPACIO))
        self._b_periodo = {}
        for p in gastos.PERIODOS:
            b = ctk.CTkButton(fila, text=p.capitalize(), width=100,
                              height=e.ALTO_CONTROL, font=ctk.CTkFont(weight="bold"),
                              command=lambda x=p: self._elegir(x))
            b.pack(side="left", padx=(0, 8))
            self._b_periodo[p] = b
        self._cuenta = ctk.CTkLabel(fila, text="", text_color=e.COLOR_TEXTO_SUAVE)
        self._cuenta.pack(side="left", padx=(8, 0))
        self.b_anular = boton(fila, "Anular gasto", self._anular, "peligro", ancho=130)
        self.b_anular.pack(side="right")
        self.b_nombres = boton(fila, "Nombres", self._nombres, "secundario", ancho=110)
        self.b_nombres.pack(side="right", padx=(0, 8))
        self.b_anular.configure(state="disabled")
        self._alerta_sello = ctk.CTkLabel(
            self, text="", anchor="w", justify="left", wraplength=900,
            fg_color=e.COLOR_PELIGRO_FONDO, text_color=e.COLOR_PELIGRO,
            corner_radius=e.RADIO, font=ctk.CTkFont(weight="bold"))
        self.tabla = Tabla(self, _COLUMNAS, alto=12, scroll_x=True)
        self.tabla.pack(fill="both", expand=True)
        self.tabla.al_elegir(self._elegir_fila)

    # --------------------------------------------------------------- acciones
    def _cargar_sugerencias(self):
        """Concepto: lo anotado en la categoría elegida. Para quién: todos."""
        self.f_concepto.cambiar_valores(
            gastos.conceptos_usados(self.f_categoria.obtener()))
        self.f_para.cambiar_valores(gastos.personas_usadas())

    def _confirmar_nombres(self):
        """Antes de anotar: un nombre nuevo se agrega a la lista solo si se
        confirma, y uno parecido a otro pregunta cuál es el bueno. Devuelve
        False si se cancela (X, Esc o «Cancelar»): entonces no se anota nada."""
        categoria = self.f_categoria.obtener()
        for columna, campo, lista in (
                ("concepto", self.f_concepto, f"la lista de «{categoria}»"),
                ("para", self.f_para, "la lista de personas")):
            escrito = " ".join(campo.obtener().split())
            if not escrito:
                continue
            bueno = gastos.existe(columna, escrito, categoria)
            if bueno:
                campo.poner(bueno)            # misma persona, otra escritura
                continue
            parecido = gastos.parecido(columna, escrito, categoria)
            if parecido:
                dialogo = _Dialogo(
                    self, "¿Es el mismo?",
                    f"Escribiste «{escrito}», pero ya existe «{parecido}».",
                    [("Cancelar", "secundario", False),
                     (f"Es otro: agregar «{escrito}»", "secundario", "nuevo"),
                     (f"Usar «{parecido}»", "principal", "usar")])
            else:
                dialogo = _Dialogo(
                    self, "¿Agregar a la lista?",
                    f"«{escrito}» es nuevo. ¿Lo agrego a {lista}?",
                    [("Cancelar", "secundario", False),
                     ("Agregar", "principal", "nuevo")])
            self.wait_window(dialogo)
            if not dialogo.resultado:
                return False
            campo.poner(parecido if dialogo.resultado == "usar" else escrito)
        return True

    def _anotar(self):
        if not self._confirmar_nombres():
            self.alerta.mostrar("No se anotó el gasto.", "aviso", 4)
            return
        try:
            g = gastos.registrar(self.f_concepto.obtener(), self.f_para.obtener(),
                                 self.f_categoria.obtener(), self.f_monto.obtener())
        except ValueError as error:
            self.alerta.mostrar(str(error), "error", 6)
            return
        for campo in (self.f_concepto, self.f_para, self.f_monto):
            campo.limpiar()            # la categoría se queda: suele repetirse
        self.f_concepto.caja.focus_set()     # (CampoLista no tiene foco())
        if g["aviso"]:
            self.alerta.mostrar(g["aviso"], "aviso", 8)
        else:
            self.alerta.mostrar(f"Gasto anotado: {g['concepto']} "
                                f"({moneda(g['monto'])}).", "ok")
        self.refrescar()

    def _elegir(self, periodo):
        """Hoy lo ve cualquiera; el historial pide la clave de administración."""
        if periodo != "hoy" and not self._historial:
            dialogo = DialogoClaveDueno(
                self, titulo="Ver el historial de gastos",
                texto="Escribe la clave de administración. Al salir de esta "
                      "pestaña se vuelve a bloquear.",
                texto_boton="Ver historial",
                accion=seguridad.comprobar_clave_dueno,
                encabezado="Clave de administración", etiqueta="Clave")
            self.wait_window(dialogo)
            if not dialogo.resultado:
                return
            self._historial = True
        self._periodo = periodo
        self.refrescar()

    def _al_salir(self, evento):
        if evento.widget is self:        # solo cuando se oculta la pestaña
            self._historial = False
            self._periodo = "hoy"

    def _nombres(self):
        """Administrar la lista de nombres: la puede abrir cualquier usuario."""
        self.wait_window(VentanaNombres(self))
        self.refrescar()

    def _elegir_fila(self, _id):
        self.b_anular.configure(state="normal")

    def _anular(self):
        id_ = self.tabla.seleccionado()
        if id_ is None:
            return
        fila = next((f for f in self._filas if str(f["id"]) == str(id_)), None)
        if fila is None:
            return
        if fila["anulado"]:
            self.alerta.mostrar("Ese gasto ya está anulado.", "error", 5)
            return

        def accion(v):
            gastos.anular(fila["id"], v["motivo"])
        if pedir_formulario(
                self, "Anular gasto",
                [("motivo", "Motivo", False)],
                "Anular gasto", accion, peligro=True,
                texto=f"{fila['concepto']} · {moneda(fila['monto'])}\n"
                      "El gasto no se borra: queda en rojo como anulado y "
                      "el efectivo vuelve a la caja."):
            self.alerta.mostrar("El gasto se anuló.", "ok")
            self.refrescar()

    # --------------------------------------------------------------- refrescar
    def refrescar(self):
        for clave, b in self._b_periodo.items():
            activo = clave == self._periodo
            b.configure(fg_color=e.COLOR_PRIMARIO if activo else e.COLOR_NEUTRO,
                        hover_color=e.COLOR_PRIMARIO_HOVER if activo else e.COLOR_NEUTRO_HOVER,
                        text_color="#FFFFFF" if activo else e.COLOR_TEXTO)
            iconos.periodo(b, clave, activo)
        self._estado_caja()
        self._cargar_sugerencias()
        self._filas = gastos.listar(self._periodo)
        self.tabla.cargar([
            (f["id"], (_fecha_hora(f["fecha"]), f["usuario"] or "-", f["concepto"],
                       f["para"] or "-", f["categoria"], moneda(f["monto"]),
                       f["estado"], f["motivo"] or ""),
             "peligro" if f["anulado"] else "")
            for f in self._filas])
        self.b_anular.configure(state="disabled")
        n = len(self._filas)
        self._cuenta.configure(text=f"{n} {'gasto' if n == 1 else 'gastos'}")
        r = gastos.resumen(self._periodo)
        self.t_total.actualizar(moneda(r["total"]))
        self.t_cuantos.actualizar(str(r["cantidad"]))
        if r["por_categoria"]:
            mayor = max(r["por_categoria"], key=r["por_categoria"].get)
            self.t_mayor.actualizar(f"{mayor} · {moneda(r['por_categoria'][mayor])}")
        else:
            self.t_mayor.actualizar("-")
        malo = gastos.verificar()
        if malo is None:
            self._alerta_sello.pack_forget()
        else:
            self._alerta_sello.configure(
                text=f"  ATENCIÓN: los gastos fueron modificados fuera del programa "
                     f"(gasto {malo}). Los datos pueden no ser confiables.  ")
            self._alerta_sello.pack(fill="x", pady=(0, e.ESPACIO), before=self.tabla)

    def _estado_caja(self):
        dia = caja.estado_dia()
        abierta = bool(dia) and dia["estado"] == caja.ABIERTA
        self.b_anotar.configure(state="normal" if abierta else "disabled")
        if abierta:
            efectivo = gastos.efectivo_en_caja()
            self._texto_caja.configure(
                text=f"Sale del efectivo de la caja de hoy "
                     f"(ahora hay {moneda(efectivo)}).",
                text_color=e.COLOR_TEXTO_SUAVE)
        else:
            self._texto_caja.configure(
                text="La caja de hoy no está abierta. Ábrela en «Caja y reportes» "
                     "para anotar gastos.", text_color=e.COLOR_AVISO)