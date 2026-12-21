"""Pantalla Ventas: armar la venta y cobrarla.

Se busca el producto, se elige Unidad o Por mayor (el precio se llena solo y
se puede cambiar solo para esta venta), se pone la cantidad y se agrega a la
lista. La cantidad puede ir en unidades, docenas o paquetes: se convierte a
UNIDADES (el precio es siempre por unidad y el stock se descuenta en unidades). Abajo: cliente (opcional), descuento, forma de pago y COBRAR.
«A crédito» vende a un cliente guardado con abono inicial y cuotas.
Se puede poner una venta en espera (solo en memoria) para atender a otra
persona. Si el cliente pide envío, «Envío» guarda los datos antes de cobrar y
al cobrar queda en la pestaña Envíos, ligado a la venta. Atajos: F2 busca un
producto, Enter cobra (con el buscador vacío o fuera de las casillas del
producto) y Ctrl+Z quita una línea de la venta.
Arriba, en la barra azul, se ve quién atiende y «Supervisión IA activa»:
quitar un producto, bajar un precio, dar descuento o descartar una venta en
espera queda anotado (servicios/vigilancia.py) y se le avisa al vendedor.
"""
from datetime import datetime

import tkinter as tk

import customtkinter as ctk

from app.interfaz import estilos as e, iconos
from app.interfaz.componentes import (Alerta, Campo, Tabla, _Dialogo, aviso,
                                      boton, confirmar)
from app.interfaz.dialogo_cliente import elegir_cliente
from app.interfaz.dialogo_comprobante import ver_comprobante
from app.interfaz.dialogo_credito import fecha_corta, plan_credito
from app.interfaz.indicadores_dia import FranjaIndicadores
from app.interfaz.pantallas.envios import DialogoEnvio
from app.servicios import (clientes, envios, inventario, paquetes, seguridad,
                           ventas, vigilancia)
from app.utilidades.formato import entero, moneda
from app.utilidades.validaciones import a_entero, a_numero
from app.servicios.escala import factor as tamano_programa

COLUMNAS_BUSQUEDA = [
    ("codigo", "Código", 72, "w"),
    ("nombre", "Producto", 120, "w", True),   # la que se estira
    ("stock", "Stock", 50, "e"),
    ("unidad", "Unidad", 62, "e"),
    ("mayor", "Mayor", 70, "e"),
]
COLUMNAS_LINEAS = [
    ("n", "#", 40, "center"),
    ("codigo", "Código", 80, "w"),
    ("nombre", "Producto", 180, "w", True),   # la que se estira
    ("tipo", "Tipo", 80, "center"),
    ("cantidad", "Cantidad", 80, "e"),
    ("precio", "Precio", 90, "e"),
    ("subtotal", "Subtotal", 100, "e"),
]
COLUMNAS_ESPERA = [
    ("hora", "Hora", 70, "w"),
    ("cliente", "Cliente", 200, "w", True),   # la que se estira
    ("productos", "Productos", 90, "e"),
    ("subtotal", "Subtotal", 110, "e"),
]
ETIQUETA_TIPO = {"unidad": "Unidad", "mayor": "Mayor"}
BOTON_TIPO = {"unidad": "Unidad", "mayor": "Por mayor"}
MAX_BUSQUEDA = 60
UNIDADES, DOCENAS, PAQUETES = "Unidades", "Docenas", "Paquetes"
VENDE_EN = (UNIDADES, DOCENAS, PAQUETES)
TAMANO_DOCENA = 12
TAMANO_PAQUETE = "12"      # el que aparece de entrada; se puede cambiar
FILAS_LISTA, FILAS_LISTA_CORTA = 5, 2    # filas de la lista de productos
ANCHO_PANEL = 520                       # ancho del panel de la izquierda
ALTO_MINIMO_LISTA_COMPLETA = 700         # por debajo, la lista se acorta
ABREVIATURA = {DOCENAS: "doc.", PAQUETES: "paq."}
DESCUENTO_ESPERA_MS = 700                # tras dejar de teclear el descuento


class _ConfirmarCobro(_Dialogo):
    """«¿Cobrar esta venta?» Todavía NO se ha guardado nada: la X, Esc o
    Cancelar vuelven a la venta (para agregar otro producto, por ejemplo) y
    solo «Cobrar» (o Enter) la registra. Se lee .resultado: True = cobrar."""

    def __init__(self, padre, mensaje):
        super().__init__(padre, "¿Cobrar esta venta?", mensaje,
                         [("Cancelar", "secundario", False),
                          ("Cobrar", "ok", True)])
        self.bind("<Return>", lambda _ev: self._cerrar(True))


class _DialogoEspera(ctk.CTkToplevel):
    """Lista de ventas en espera: recuperar una o descartarla."""

    def __init__(self, padre, espera):
        super().__init__(padre)
        self.elegida = None            # posición de la venta a recuperar
        self.aviso_registrado = None   # texto si se descartó alguna (queda anotado)
        self._espera = espera          # se modifica si se descarta alguna
        self.title("Ventas en espera")
        self.resizable(False, False)
        self.configure(fg_color=e.COLOR_FONDO)
        cuerpo = ctk.CTkFrame(self)
        cuerpo.pack(fill="both", expand=True, padx=e.MARGEN, pady=e.MARGEN)
        ctk.CTkLabel(cuerpo, text="Ventas en espera", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=18, pady=(16, 4))
        ctk.CTkLabel(cuerpo, text="Elige la que quieres recuperar.", anchor="w",
                     text_color=e.COLOR_TEXTO_SUAVE
                     ).pack(fill="x", padx=18, pady=(0, 8))
        self._tabla = Tabla(cuerpo, COLUMNAS_ESPERA, alto=6)
        self._tabla.pack(fill="x", padx=18, pady=4)
        self._tabla.al_elegir(lambda _id: self._habilitar(True))
        self._tabla.al_doble_clic(lambda _id: self._recuperar())
        pie = ctk.CTkFrame(cuerpo, fg_color="transparent")
        pie.pack(fill="x", padx=18, pady=(8, 16))
        self._b_recuperar = boton(pie, "Recuperar", self._recuperar,
                                  "principal", ancho=120)
        self._b_recuperar.pack(side="right")
        self._b_descartar = boton(pie, "Descartar", self._descartar,
                                  "secundario", ancho=110)
        self._b_descartar.pack(side="right", padx=(0, 8))
        boton(pie, "Cerrar", self._cerrar, "secundario",
              ancho=90).pack(side="left")
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.bind("<Escape>", lambda _ev: self._cerrar())
        self._dibujar()
        self._centrar(padre)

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

    def _habilitar(self, activo):
        estado = "normal" if activo else "disabled"
        self._b_recuperar.configure(state=estado)
        self._b_descartar.configure(state=estado)

    def _dibujar(self):
        self._tabla.cargar([
            (i, (v["hora"],
                 v["cliente"].nombre if v["cliente"] else clientes.PUBLICO_GENERAL,
                 sum(l["cantidad"] for l in v["lineas"]),
                 moneda(sum(l["cantidad"] * l["precio"] for l in v["lineas"]))),
             "")
            for i, v in enumerate(self._espera)])
        self._habilitar(False)

    def _recuperar(self):
        elegido = self._tabla.seleccionado()
        if elegido is not None:
            self.elegida = int(elegido)
            self._cerrar()

    def _descartar(self):
        elegido = self._tabla.seleccionado()
        if elegido is None:
            return
        if confirmar(self, "Descartar venta",
                     "Se borrará esta venta en espera. No se puede deshacer.",
                     texto_si="Descartar", peligro=True):
            venta = self._espera.pop(int(elegido))
            self.aviso_registrado = vigilancia.descarto_espera(
                venta["cliente"].nombre if venta["cliente"] else clientes.PUBLICO_GENERAL,
                sum(l["cantidad"] for l in venta["lineas"]),
                sum(l["cantidad"] * l["precio"] for l in venta["lineas"]))
            if not self._espera:
                self._cerrar()
            else:
                self._dibujar()

    def _cerrar(self):
        self.grab_release()
        self.destroy()


class PantallaVentas(ctk.CTkFrame):
    _precio_manual = False     # True si el usuario escribió el precio a mano
    # (texto que se puso en Precio, precio exacto por unidad, tamaño): si al
    # agregar el precio sigue igual, se usa el exacto (1.833333 y no 1.83).
    _sugerido = None
    def __init__(self, padre):
        super().__init__(padre, fg_color="transparent")
        self._lineas = []          # líneas de la venta actual
        self._producto = None      # producto elegido en el buscador
        self._cliente = None       # None = Público general
        self._espera = []          # ventas en espera (solo en memoria)
        self._envio = None         # datos del envío de esta venta (None = sin envío)
        self._aviso_descuento = ""  # el error del descuento que se ve arriba
        self._marcando = False      # moviéndose por la lista con las flechas
        self._ultimo_buscado = None  # lo último que se buscó (ver _buscar)
        # La primera tarjeta mide lo mismo que el panel de abajo, para que la
        # columna de la izquierda quede alineada en cualquier tamaño de ventana.
        self._franja = FranjaIndicadores(self, ancho_primera=ANCHO_PANEL)
        self._franja.pack(fill="x", pady=(0, e.ESPACIO - 4))
        self.alerta = Alerta(self)
        self.alerta.pack(fill="x")
        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True)
        cuerpo.grid_columnconfigure(1, weight=1)
        cuerpo.grid_rowconfigure(0, weight=1)
        self._crear_buscador(cuerpo)
        self._crear_venta(cuerpo)
        self._dibujar_lineas()
        self._buscar(forzar=True)
        self._mostrar_cliente()
        self._mostrar_envio()
        self._actualizar_espera()
        # Atajos: solo actúan cuando esta pestaña es la que se está viendo.
        ventana = self.winfo_toplevel()
        ventana.bind("<F2>", lambda _ev: self._atajo(self.f_buscar.foco),
                     add="+")
        ventana.bind("<Return>", self._enter_cobra, add="+")
        for tecla in ("<Control-z>", "<Control-Z>"):      # también con Bloq Mayús
            ventana.bind(tecla, lambda _ev: self._atajo(self._quitar_con_atajo),
                         add="+")

    def _atajo(self, accion):
        if self.winfo_ismapped():
            accion()

    # ---------------------------------------------------------------- buscador
    def _crear_buscador(self, cuerpo):
        panel = ctk.CTkFrame(cuerpo, width=ANCHO_PANEL, border_width=1,
                             border_color=e.COLOR_BORDE)
        panel.grid(row=0, column=0, sticky="ns", padx=(0, e.MARGEN))
        panel.grid_propagate(False)
        self._panel_buscar = panel
        # En ventanas bajas la lista muestra menos filas, para que siempre
        # quepan los botones de abajo («Agregar a la venta»).
        panel.bind("<Configure>", lambda _ev: self._ajustar_filas(), add="+")
        panel.grid_columnconfigure((0, 1), weight=1, uniform="col")

        ctk.CTkLabel(panel, text="Agregar producto", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).grid(row=0, column=0, columnspan=2, sticky="ew",
                            padx=16, pady=(14, 6))

        self.f_buscar = Campo(panel, "Buscar por código o nombre (F2)",
                              ayuda="Escribe para filtrar")
        self.f_buscar.grid(row=1, column=0, columnspan=2, sticky="ew",
                           padx=16, pady=4)
        self.f_buscar.al_escribir(self._buscar)
        self.f_buscar.al_enter(self._elegir_primero)
        # Flechas: se recorre la lista sin soltar el teclado ni mover la mano
        # al mouse. El cursor se queda escribiendo en el buscador.
        self.f_buscar.caja.bind("<Down>", lambda _ev: self._mover_en_lista(1))
        self.f_buscar.caja.bind("<Up>", lambda _ev: self._mover_en_lista(-1))

        self._lista = Tabla(panel, COLUMNAS_BUSQUEDA, alto=FILAS_LISTA)
        # La barra de desplazamiento pide 200 px de alto: se acorta para que
        # la lista ocupe solo 5 filas y la franja de arriba quepa en pantallas bajas.
        for hijo in self._lista.winfo_children():
            if isinstance(hijo, ctk.CTkScrollbar):
                hijo.configure(height=60)
        self._lista.grid(row=2, column=0, columnspan=2, sticky="ew",
                         padx=16, pady=4)
        self._lista.al_elegir(self._elegir)

        self._elegido = ctk.CTkLabel(panel, text="", anchor="w", justify="left",
                                     wraplength=ANCHO_PANEL - 50,
                                     font=ctk.CTkFont(weight="bold"))
        self._elegido.grid(row=3, column=0, columnspan=2, sticky="ew",
                           padx=16, pady=(8, 2))

        # Unidad / Por mayor: el elegido se ve en azul, el otro en gris
        selector = ctk.CTkFrame(panel, fg_color="transparent")
        selector.grid(row=4, column=0, columnspan=2, sticky="ew", padx=16,
                      pady=4)
        selector.grid_columnconfigure((0, 1), weight=1, uniform="tipo")
        self._botones_tipo = {}
        # Icono de cada botón: blanco cuando está elegido, oscuro si no.
        self._iconos_tipo = {
            tipo: (iconos.icono(nombre, "#FFFFFF", tamano=18),
                   iconos.icono(nombre, e.COLOR_TEXTO, tamano=18))
            for tipo, nombre in (("unidad", "Por unidad"), ("mayor", "Por docena"))}
        for columna, tipo in enumerate(("unidad", "mayor")):
            b = boton(selector, BOTON_TIPO[tipo],
                      lambda t=tipo: self._elegir_tipo(t), "secundario")
            b.configure(compound="left")
            b.grid(row=0, column=columna, sticky="ew",
                   padx=(0, 4) if columna == 0 else (4, 0))
            self._botones_tipo[tipo] = b
        self._tipo_elegido = "unidad"
        self._marcar_tipo()

        # Precio (siempre por unidad) · Cantidad · En qué llega: unidades, docenas o paquetes
        fila = ctk.CTkFrame(panel, fg_color="transparent")
        fila.grid(row=5, column=0, columnspan=2, sticky="ew", padx=16, pady=4)
        fila.grid_columnconfigure(0, weight=3, uniform="precio")
        fila.grid_columnconfigure(1, weight=2, uniform="precio")
        self.f_precio = Campo(fila, "Precio de esta venta", ayuda="0.00")
        self.f_cantidad = Campo(fila, "Cantidad", ayuda="1")
        self.f_precio.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.f_cantidad.grid(row=0, column=1, sticky="ew", padx=(6, 6))
        marco_modo = ctk.CTkFrame(fila, fg_color="transparent")
        marco_modo.grid(row=0, column=2, sticky="ew", padx=(6, 0))
        ctk.CTkLabel(marco_modo, text="En", anchor="w",
                     text_color=e.COLOR_TEXTO_SUAVE,
                     font=ctk.CTkFont(size=e.TAM_PEQUENO)).pack(fill="x")
        self._modo = ctk.CTkOptionMenu(
            marco_modo, values=list(VENDE_EN), width=118, height=e.ALTO_CONTROL,
            font=ctk.CTkFont(weight="bold"),
            dropdown_font=ctk.CTkFont(size=e.TAM_TEXTO),
            command=lambda _valor: self._cambio_modo())
        self._modo.set(UNIDADES)
        self._modo.pack(pady=(2, 0))
        self.f_precio.al_enter(self._agregar)
        self.f_cantidad.al_enter(self._agregar)

        # Solo con docenas o paquetes: tamaño del paquete y resumen de la conversión
        self._fila_conversion = ctk.CTkFrame(panel, fg_color="transparent")
        self._fila_conversion.grid(row=6, column=0, columnspan=2, sticky="ew",
                                   padx=16, pady=(0, 2))
        self._fila_conversion.grid_columnconfigure(1, weight=1)
        self.f_tamano = Campo(self._fila_conversion, "Unidades por paquete",
                              ayuda="12", ancho=150)
        self.f_tamano.grid(row=0, column=0, sticky="w", padx=(0, 10))
        self.f_tamano.al_enter(self._agregar)
        self._conversion = ctk.CTkLabel(
            self._fila_conversion, text="", anchor="w", justify="left",
            wraplength=300, text_color=e.COLOR_PRIMARIO,
            font=ctk.CTkFont(weight="bold"))
        self._conversion.grid(row=0, column=1, sticky="ew")
        self.f_precio.al_escribir(self._precio_escrito)
        self.f_cantidad.al_escribir(self._actualizar_conversion)
        self.f_tamano.al_escribir(self._tamano_escrito)
        self._fila_conversion.grid_remove()

        botones = ctk.CTkFrame(panel, fg_color="transparent")
        botones.grid(row=7, column=0, columnspan=2, sticky="ew", padx=16,
                     pady=(12, 16))
        iconos.poner(boton(botones, "Agregar a la venta", self._agregar,
                           "principal", ancho=190),
                     "Agregar", "#FFFFFF").pack(side="left")
        iconos.poner(boton(botones, "Limpiar", self._limpiar_formulario,
                           "secundario", ancho=100),
                     "Limpiar", e.COLOR_TEXTO).pack(side="left", padx=8)

    # ------------------------------------------------ unidades / docenas / paquetes
    @staticmethod
    def _poner_etiqueta(campo, texto):
        """Cambia el título de un Campo (su etiqueta es lo primero que tiene)."""
        campo.winfo_children()[0].configure(text=texto)

    def _nombre_envase(self, cantidad=2):
        """'docena(s)' o 'paquete(s)' según lo elegido y la cantidad."""
        paquete = self._modo.get() == PAQUETES
        if cantidad == 1:
            return "paquete" if paquete else "docena"
        return "paquetes" if paquete else "docenas"

    def _tamano(self):
        """Unidades que trae cada docena/paquete (1 si es por unidades)."""
        modo = self._modo.get()
        if modo == DOCENAS:
            return TAMANO_DOCENA
        if modo == PAQUETES:
            return a_entero(self.f_tamano.obtener(), "Unidades por paquete",
                            minimo=1)
        return 1

    def _aplicar_modo(self):
        """Pone títulos, tamaño y resumen según lo elegido (no toca el precio)."""
        modo = self._modo.get()
        if modo == UNIDADES:
            self._poner_etiqueta(self.f_cantidad, "Cantidad")
            self._poner_etiqueta(self.f_precio, "Precio de esta venta")
            self._fila_conversion.grid_remove()
            self.after_idle(self._ajustar_filas)
            return
        # Solo en ventanas bajas la lista se acorta (sigue ahí, con su filtro)
        # para que quepa el botón; en pantallas altas se queda como está.
        self.after_idle(self._ajustar_filas)      # la fila de conversión ocupa lugar
        self._poner_etiqueta(self.f_cantidad, f"{modo}")
        self._poner_etiqueta(self.f_precio, f"Precio por {self._nombre_envase(1)}")
        if modo == PAQUETES:
            if not self.f_tamano.obtener():
                self.f_tamano.poner(TAMANO_PAQUETE)
            self.f_tamano.grid()
            self._conversion.grid(row=0, column=1, columnspan=1)
        else:
            self.f_tamano.grid_remove()
            self._conversion.grid(row=0, column=0, columnspan=2)
        self._fila_conversion.grid()
        self._actualizar_conversion()

    def _ajustar_filas(self):
        """Cuántas filas muestra la lista de productos: las 5 de siempre si
        hay espacio; si la ventana es baja, menos (mínimo 2), para que todo lo
        de abajo entre sin cortarse."""
        panel = getattr(self, "_panel_buscar", None)
        if panel is None or not panel.winfo_ismapped():
            return

        def margen(w):
            pady = w.grid_info().get("pady", 0)
            partes = pady if isinstance(pady, (tuple, list)) else (pady, pady)
            return sum(int(str(x)) for x in partes)

        otros = sum(w.winfo_reqheight() + margen(w) for w in panel.grid_slaves()
                    if w is not self._lista)
        libre = panel.winfo_height() - otros - margen(self._lista) - 6
        fila = round(e.ALTO_FILA * tamano_programa())
        filas = max(FILAS_LISTA_CORTA, min(FILAS_LISTA, libre // fila - 1))
        if int(self._lista.arbol.cget("height")) != filas:
            self._lista.arbol.configure(height=filas)

    def _cambio_modo(self):
        """El usuario cambió «En»: docenas y paquetes se venden por mayor."""
        if self._modo.get() == PAQUETES:       # el paquete anotado en Compras, o 12
            guardado = (paquetes.obtener(self._producto.id)
                        if self._producto is not None else None)
            self.f_tamano.poner(guardado or TAMANO_PAQUETE)
        self._aplicar_modo()
        if self._producto is not None:
            self._tipo_elegido = "unidad" if self._modo.get() == UNIDADES else "mayor"
            self._marcar_tipo()
            self._poner_precio_sugerido()

    def _reiniciar_modo(self):
        self._modo.set(UNIDADES)
        self._aplicar_modo()

    def _actualizar_conversion(self):
        """Muestra, mientras escribes, cuántas unidades salen y cuánto cuesta."""
        if self._modo.get() == UNIDADES:
            return
        try:
            tamano = self._tamano()
            envases = a_entero(self.f_cantidad.obtener(), "Cantidad", minimo=0)
            precio = a_numero(self.f_precio.obtener(), "Precio")
        except ValueError:
            self._conversion.configure(text="")
            return
        if envases < 1:
            self._conversion.configure(text="")
            return
        texto = (f"{entero(envases)} {self._nombre_envase(envases)} × "
                 f"{entero(tamano)} = {entero(envases * tamano)} unidades")
        if precio > 0:
            texto += (f" · {moneda(precio / tamano)} cada una"
                      f" · total {moneda(round(envases * precio, 2))}")
        self._conversion.configure(text=texto)

    def _precio_escrito(self):
        self._precio_manual = True
        self._actualizar_conversion()

    def _tamano_escrito(self):
        """Cambió las unidades por paquete: el precio propuesto las acompaña."""
        if not self._precio_manual:
            self._poner_precio_sugerido()
        self._actualizar_conversion()

    @staticmethod
    def _texto_cantidad(linea):
        """'36' o, si se vendió por docenas/paquetes, '36 (3 doc.)'."""
        detalle = linea.get("detalle")
        if not detalle:
            return entero(linea["cantidad"])
        return (f"{entero(linea['cantidad'])} "
                f"({entero(detalle[1])} {ABREVIATURA[detalle[0]]})")

    def refrescar(self):
        """Se llama al abrir la pestaña: el stock pudo cambiar (Compras)."""
        if self._producto is not None:
            self._producto = inventario.obtener_producto(self._producto.id)
            if self._producto is None or not self._producto.activo:
                self._producto = None
        self._poner_etiqueta_buscador()
        self._buscar(forzar=True)        # el stock pudo cambiar en otra pestaña
        self._mostrar_elegido()
        self._franja.refrescar()
        # Al cambiar de pestaña el aviso flotante se esconde solo: si el
        # descuento sigue mal, al volver hay que volver a avisarlo.
        self._aviso_descuento = ""
        self._recalcular()

    def _poner_etiqueta_buscador(self):
        """El buscador dice dónde está buscando (Configuración → Búsqueda)."""
        modo = inventario.modo_busqueda()
        self.f_buscar.poner_etiqueta(inventario.ETIQUETA_BUSCADOR[modo])
        self.f_buscar.poner_ayuda(inventario.AYUDA_BUSCADOR[modo])

    def _buscar(self, forzar=False):
        """Rehace la lista de resultados con lo que hay escrito.

        Se llama al soltar CUALQUIER tecla, también las flechas. Si lo
        escrito no cambió no se rehace la lista: rehacerla borraba la fila
        marcada con ↓, así que la marca volvía siempre a la primera y no
        se podía bajar. `forzar` es para cuando el stock pudo cambiar.
        """
        texto = self.f_buscar.obtener()
        if not forzar and texto == self._ultimo_buscado:
            return
        self._ultimo_buscado = texto
        coincidencias = inventario.buscar_productos(texto)[:MAX_BUSQUEDA]
        self._lista.cargar([
            (p.id, (p.codigo, p.nombre, entero(p.stock),
                    moneda(p.precio_unidad), moneda(p.precio_mayor)),
             "peligro" if p.stock <= 0 else ("aviso" if p.bajo_stock else ""))
            for p in coincidencias])

    def _enter_cobra(self, evento):
        """Enter cobra la venta, salvo que se esté escribiendo en las casillas
        del producto (ahí Enter busca o agrega, como siempre)."""
        if not self.winfo_ismapped():
            return
        foco = str(evento.widget)
        casillas = (self.f_buscar, self.f_precio, self.f_cantidad, self.f_tamano)
        if any(foco.startswith(str(c.caja)) for c in casillas):
            return
        self._cobrar()

    def _elegir_primero(self):
        """Enter en el buscador: elige la primera coincidencia (o la exacta).
        Con el buscador vacío y productos en la venta, cobra."""
        if not self.f_buscar.obtener():
            if self._lineas:
                self._cobrar()
            return
        marcada = self._lista.seleccionado()
        if marcada is not None:              # la que se marcó con las flechas
            self._elegir_marcada(marcada)
            return
        texto = self.f_buscar.obtener().upper()
        productos = inventario.buscar_productos(self.f_buscar.obtener())
        if not productos:
            return
        exacto = [p for p in productos if p.codigo == texto]
        self._tomar((exacto or productos)[0])

    def _elegir_marcada(self, id_):
        producto = inventario.obtener_producto(int(id_))
        if producto is not None:
            self._tomar(producto)

    def _mover_en_lista(self, paso):
        """Baja o sube por los resultados con las flechas del teclado.

        Solo MARCA la fila: el producto se toma con Enter. Si lo tomara al
        marcarlo, el cursor saltaría a Cantidad y la flecha siguiente ya no
        movería la lista.
        """
        filas = self._lista.arbol.get_children()
        if not filas:
            return "break"
        elegida = self._lista.seleccionado()
        if elegida in filas:
            donde = min(max(filas.index(elegida) + paso, 0), len(filas) - 1)
        else:
            donde = 0 if paso > 0 else len(filas) - 1
        self._marcando = True
        self._lista.arbol.selection_set(filas[donde])
        self._lista.arbol.see(filas[donde])
        # El aviso de «fila elegida» llega como evento, antes que esto:
        # por eso la marca se levanta recién cuando Tk queda libre.
        self.after_idle(self._fin_de_la_marca)
        return "break"                       # que la flecha no mueva el cursor

    def _fin_de_la_marca(self):
        self._marcando = False

    def _elegir(self, id_):
        if getattr(self, "_marcando", False):
            return                           # se está marcando con las flechas
        producto = inventario.obtener_producto(int(id_))
        if producto is not None:
            self._tomar(producto)

    def _tomar(self, producto):
        """Deja el producto listo para agregar."""
        if producto.stock <= 0:
            self.alerta.mostrar(f"{producto.nombre} está agotado: no hay "
                                "unidades para vender.", "error")
            self._producto = None
            self._mostrar_elegido()
            return
        self.alerta.ocultar()
        self._producto = producto
        self._mostrar_elegido()
        self._cambio_modo()      # respeta Unidades/Docenas/Paquetes ya elegido
        self.f_cantidad.poner("1")
        self.f_cantidad.foco()
        self.f_cantidad.caja.select_range(0, "end")

    def _en_la_venta(self, producto_id):
        """Unidades de este producto que ya están en la lista."""
        return sum(l["cantidad"] for l in self._lineas
                   if l["producto_id"] == producto_id)

    def _disponible(self):
        return self._producto.stock - self._en_la_venta(self._producto.id)

    def _mostrar_elegido(self):
        if self._producto is None:
            self._elegido.configure(
                text="Elige un producto de la lista.",
                text_color=e.COLOR_TEXTO_SUAVE)
            return
        p = self._producto
        libres = self._disponible()
        self._elegido.configure(
            text=f"{p.codigo} · {p.nombre}\nStock {entero(p.stock)}"
                 f" · disponible para esta venta: {entero(libres)}",
            text_color=e.COLOR_PRIMARIO)

    def _tipo_actual(self):
        return self._tipo_elegido

    def _marcar_tipo(self):
        """Pinta de azul el tipo elegido y de gris el otro."""
        for tipo, b in self._botones_tipo.items():
            activo = (tipo == self._tipo_elegido)
            fondo, hover, texto = (
                (e.COLOR_PRIMARIO, e.COLOR_PRIMARIO_HOVER, "#FFFFFF") if activo
                else (e.COLOR_NEUTRO, e.COLOR_NEUTRO_HOVER, e.COLOR_TEXTO))
            b.configure(fg_color=fondo, hover_color=hover, text_color=texto,
                        image=self._iconos_tipo[tipo][0 if activo else 1])

    def _elegir_tipo(self, tipo):
        self._tipo_elegido = tipo
        self._marcar_tipo()
        self._poner_precio_sugerido()

    def _poner_precio_sugerido(self):
        if self._producto is None:
            return
        unitario = ventas.precio_sugerido(self._producto, self._tipo_actual())
        try:
            tamano = self._tamano()
        except ValueError:
            return                            # tamaño aún inválido: no se toca
        texto = f"{round(unitario * tamano, 2):.2f}"   # por paquete/docena
        self.f_precio.poner(texto)
        self._sugerido = (texto, unitario, tamano)
        self._precio_manual = False

    def _limpiar_formulario(self):
        self._producto = None
        self._sugerido = None
        self.f_buscar.limpiar()
        self.f_precio.limpiar()
        self.f_cantidad.limpiar()
        self._reiniciar_modo()
        self._tipo_elegido = "unidad"
        self._marcar_tipo()
        self._buscar(forzar=True)
        self._lista.quitar_seleccion()
        self._mostrar_elegido()
        self.f_buscar.foco()

    # -------------------------------------------------------- lista de la venta
    def _crear_venta(self, cuerpo):
        derecha = ctk.CTkFrame(cuerpo, fg_color="transparent")
        derecha.grid(row=0, column=1, sticky="nsew")

        # Título y tabla dentro de un mismo recuadro, como «Agregar producto»:
        # así los dos recuadros empiezan a la misma altura.
        recuadro = ctk.CTkFrame(derecha, border_width=1,
                                border_color=e.COLOR_BORDE)
        recuadro.pack(fill="both", expand=True)
        ctk.CTkLabel(recuadro, text="Venta actual", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=16, pady=(14, 6))
        self.tabla = Tabla(recuadro, COLUMNAS_LINEAS, alto=6)  # crece si hay espacio
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.tabla.al_elegir(lambda _id: self._boton_quitar.configure(
            state="normal"))

        pie = ctk.CTkFrame(derecha, border_width=1, border_color=e.COLOR_BORDE)
        pie.pack(fill="x", pady=(e.ESPACIO, 0))
        # Reparto del ancho: cliente/envío 33 % (así el nombre no se corta en
        # ventanas chicas), descuento 13 %, forma de pago 20 % y totales 26 %
        # (las líneas finas no ocupan sitio).
        for columna, peso in ((0, 33), (2, 13), (4, 20), (6, 26)):
            pie.grid_columnconfigure(columna, weight=peso, uniform="pie")
        pequeno = ctk.CTkFont(size=e.TAM_PEQUENO)
        negrita = ctk.CTkFont(weight="bold")

        # Columna 1: cliente y envío (cada uno con su botón a la derecha)
        izquierda = ctk.CTkFrame(pie, fg_color="transparent")
        izquierda.grid(row=0, column=0, sticky="nsew", padx=16, pady=14)

        fila_cliente = ctk.CTkFrame(izquierda, fg_color="transparent")
        fila_cliente.pack(fill="x")
        self._boton_cliente = boton(fila_cliente, "Cambiar",
                                    self._elegir_cliente, "secundario",
                                    ancho=78)
        self._boton_cliente.pack(side="right")
        self._boton_sin_cliente = boton(fila_cliente, "×",
                                        self._quitar_cliente, "secundario",
                                        ancho=32)
        self._insignia(fila_cliente, "Cliente")
        texto_cliente = ctk.CTkFrame(fila_cliente, fg_color="transparent")
        texto_cliente.pack(side="left")
        self._marco_cliente = texto_cliente
        ctk.CTkLabel(texto_cliente, text="Cliente:", anchor="w",
                     text_color=e.COLOR_TEXTO_SUAVE, font=pequeno
                     ).pack(anchor="w")
        self._nombre_cliente = ctk.CTkLabel(texto_cliente, text="",
                                            anchor="w", justify="left",
                                            font=negrita)
        self._nombre_cliente.pack(anchor="w")
        self._ajuste_cliente = self._ajustar_al_espacio(
            fila_cliente, texto_cliente, self._nombre_cliente)

        fila_envio = ctk.CTkFrame(izquierda, fg_color="transparent")
        fila_envio.pack(fill="x", pady=(10, 0))
        self._boton_envio = boton(fila_envio, "Enviar A", self._elegir_envio,
                                  "secundario", ancho=78)
        self._boton_envio.pack(side="right")
        self._boton_sin_envio = boton(fila_envio, "×",
                                      self._quitar_envio, "secundario",
                                      ancho=32)
        self._insignia(fila_envio, "Envío")
        texto_envio = ctk.CTkFrame(fila_envio, fg_color="transparent")
        texto_envio.pack(side="left")
        self._marco_envio = texto_envio
        ctk.CTkLabel(texto_envio, text="Envío:", anchor="w",
                     text_color=e.COLOR_TEXTO_SUAVE, font=pequeno
                     ).pack(anchor="w")
        self._texto_envio = ctk.CTkLabel(texto_envio, text="", anchor="w",
                                         justify="left", font=negrita)
        self._texto_envio.pack(anchor="w")
        self._ajuste_envio = self._ajustar_al_espacio(
            fila_envio, texto_envio, self._texto_envio)

        # Columna 2: descuento
        self._separador_vertical(pie, 1)
        self.f_descuento = Campo(pie, "Descuento", ancho=100,
                                 ayuda="0.00")
        iconos.dentro(self.f_descuento.caja, "Descuento", e.COLOR_TEXTO_SUAVE)
        self.f_descuento.grid(row=0, column=2, sticky="new", padx=12,
                              pady=14)
        # Al escribir el descuento: se recalcula y, al dejar de teclear, el
        # ojo de la supervisión dilata la pupila.
        self.f_descuento.al_escribir(lambda: (self._recalcular(),
                                              self._descuento_escrito()))
        self._tarea_descuento = None
        self._descuento_visto = 0

        # Columna 3: forma de pago
        self._separador_vertical(pie, 3)
        col_pago = ctk.CTkFrame(pie, fg_color="transparent")
        col_pago.grid(row=0, column=4, sticky="new", padx=12, pady=14)
        ctk.CTkLabel(col_pago, text="Forma de pago", anchor="w",
                     text_color=e.COLOR_TEXTO_SUAVE, font=pequeno
                     ).pack(fill="x")
        self._pago = ctk.CTkOptionMenu(
            col_pago, values=list(ventas.FORMAS_PAGO), width=124,
            height=e.ALTO_CONTROL, font=negrita,
            dropdown_font=ctk.CTkFont(size=e.TAM_TEXTO))
        self._pago.set(ventas.FORMAS_PAGO[0])
        self._pago.pack(fill="x", pady=(2, 0))
        iconos.dentro(self._pago, "Forma de pago", e.COLOR_TEXTO)

        # Columna 4: subtotal, descuento y total
        self._separador_vertical(pie, 5)
        caja = ctk.CTkFrame(pie, fg_color=e.COLOR_FONDO, border_width=1,
                            border_color=e.COLOR_BORDE)
        caja.grid(row=0, column=6, sticky="nsew", padx=(12, 16), pady=14)
        caja.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(caja, text="Subtotal", text_color=e.COLOR_TEXTO_SUAVE
                     ).grid(row=0, column=0, sticky="w", padx=(12, 10),
                            pady=(10, 0))
        self._lbl_subtotal = ctk.CTkLabel(caja, text=moneda(0), anchor="e")
        self._lbl_subtotal.grid(row=0, column=1, sticky="e", padx=(0, 12),
                                pady=(10, 0))
        ctk.CTkLabel(caja, text="Descuento", text_color=e.COLOR_TEXTO_SUAVE
                     ).grid(row=1, column=0, sticky="w", padx=(12, 10))
        self._lbl_descuento = ctk.CTkLabel(caja, text=moneda(0), anchor="e")
        self._lbl_descuento.grid(row=1, column=1, sticky="e", padx=(0, 12))
        tk.Frame(caja, height=1, bg=e.COLOR_BORDE
                 ).grid(row=2, column=0, columnspan=2, sticky="sew",
                        padx=12, pady=(6, 4))
        caja.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(caja, text="TOTAL", text_color=e.COLOR_PRIMARIO,
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).grid(row=3, column=0, sticky="w", padx=(12, 10),
                            pady=(0, 10))
        self._total = ctk.CTkLabel(caja, text=moneda(0), anchor="e",
                                   text_color=e.COLOR_PRIMARIO,
                                   font=ctk.CTkFont(size=e.TAM_SUBTITULO + 3,
                                                    weight="bold"))
        self._total.grid(row=3, column=1, sticky="e", padx=(0, 12),
                         pady=(0, 10))

        # Línea fina y, debajo, los botones
        tk.Frame(pie, height=1, bg=e.COLOR_BORDE
                 ).grid(row=1, column=0, columnspan=7, sticky="ew")
        acciones = ctk.CTkFrame(pie, fg_color="transparent")
        acciones.grid(row=2, column=0, columnspan=7, sticky="ew", padx=16,
                      pady=14)
        self._boton_quitar = iconos.poner(
            boton(acciones, "Quitar línea", self._quitar_linea, "secundario",
                  ancho=0), "Quitar línea", e.COLOR_TEXTO)
        self._boton_quitar.pack(side="left")
        # La nota de la venta recién cobrada: apagada hasta que haya una.
        self._boton_nota = iconos.poner(
            boton(acciones, "Nota de venta", self._ver_nota, "secundario",
                  ancho=0), "Nota de venta", e.COLOR_TEXTO)
        self._boton_nota.configure(state="disabled")
        self._boton_nota.pack(side="left", padx=(8, 0))
        self._boton_cobrar = boton(acciones, "COBRAR", self._cobrar,
                                   "ok", ancho=150)
        self._boton_cobrar.configure(height=44,
                                     font=ctk.CTkFont(size=e.TAM_SUBTITULO,
                                                      weight="bold"))
        iconos.poner(self._boton_cobrar, "Cobrar", "#FFFFFF", tamano=22)
        self._boton_cobrar.pack(side="right")
        self._boton_credito = boton(acciones, "A crédito", self._a_credito,
                                    "principal", ancho=120)
        self._boton_credito.configure(height=44, width=0)
        iconos.poner(self._boton_credito, "A crédito", "#FFFFFF")
        self._boton_credito.pack(side="right", padx=(0, 6))
        self._boton_poner = boton(acciones, "Poner en espera",
                                  self._poner_en_espera, "secundario",
                                  ancho=150)
        self._boton_poner.configure(height=44, width=0)
        iconos.poner(self._boton_poner, "Poner en espera", e.COLOR_TEXTO)
        self._boton_poner.pack(side="right", padx=(0, 6))
        self._boton_espera = boton(acciones, "", self._abrir_espera,
                                   "principal", ancho=0)
        self._boton_espera.configure(height=44)
        iconos.poner(self._boton_espera, "Poner en espera", "#FFFFFF")
        # Acá iba «3 productos · 72 unidades». Se quitó: lo mismo está en la
        # tabla de la venta y en la nota que se lleva el cliente, y en la
        # ventana chica no entraba y salía cortado.

    @staticmethod
    def _corto(texto, largo=20):
        """Recorta un texto largo para que no empuje los botones."""
        return texto if len(texto) <= largo else texto[:largo - 1] + "…"

    @staticmethod
    def _ajustar_al_espacio(fila, marco, etiqueta):
        """Si el nombre no entra junto al botón (ventana chica), pasa a dos
        renglones en vez de cortarse («Público gen…»)."""
        def ajustar(_ev=None):
            escala = etiqueta._get_widget_scaling()
            # winfo_reqwidth: el ancho que piden (se sabe aunque aún no se vean)
            usado = sum(w.winfo_reqwidth() + 8 for w in fila.pack_slaves()
                        if w is not marco)
            libre = int((fila.winfo_width() - usado) / escala)
            # Nunca más angosto que la palabra más larga (no partir palabras).
            fuente = etiqueta.cget("font")
            palabras = etiqueta.cget("text").split() or [""]
            mas_larga = max(fuente.measure(p) for p in palabras) + 2
            nuevo = max(mas_larga, libre)
            if nuevo != getattr(etiqueta, "_ancho_libre", None):
                etiqueta._ancho_libre = nuevo
                etiqueta.configure(wraplength=nuevo)
        fila.bind("<Configure>", ajustar, add="+")
        return ajustar

    @staticmethod
    def _insignia(fila, nombre):
        """Circulito celeste con el icono (persona para Cliente, avión para
        Envío), a la izquierda del texto."""
        imagen = iconos.en_circulo(nombre, e.COLOR_PRIMARIO, "#E4ECF6", tamano=30)
        if imagen is not None:
            ctk.CTkLabel(fila, text="", image=imagen, width=30
                         ).pack(side="left", padx=(0, 8))

    @staticmethod
    def _separador_vertical(pie, columna):
        tk.Frame(pie, width=1, bg=e.COLOR_BORDE
                 ).grid(row=0, column=columna, sticky="ns", pady=14)

    def _dibujar_lineas(self):
        self.tabla.cargar([
            (i, (i + 1, l["codigo"], l["nombre"], ETIQUETA_TIPO[l["tipo"]],
                 self._texto_cantidad(l), moneda(l["precio"]),
                 moneda(l["cantidad"] * l["precio"])), "")
            for i, l in enumerate(self._lineas)])
        self._boton_quitar.configure(state="disabled")
        self._recalcular()

    def _subtotal(self):
        return round(sum(l["cantidad"] * l["precio"] for l in self._lineas), 2)

    def _recalcular(self):
        """Actualiza subtotal, descuento y total que se ven abajo."""
        subtotal = self._subtotal()
        unidades = sum(l["cantidad"] for l in self._lineas)
        error = ""
        try:
            descuento = a_numero(self.f_descuento.obtener(), "Descuento")
            if descuento > subtotal:
                raise ValueError("El descuento no puede ser mayor al subtotal "
                                 f"({moneda(subtotal)}).")
            total = round(subtotal - descuento, 2)
        except ValueError as problema:
            error = str(problema)
            descuento, total = 0, subtotal
        self._lbl_subtotal.configure(text=moneda(subtotal))
        self._lbl_descuento.configure(text=moneda(descuento))
        self._total.configure(text=moneda(total))
        self._avisar_descuento(error)

    def _avisar_descuento(self, error):
        """El descuento mal escrito se avisa arriba, no abajo.

        Abajo no cabe en la ventana chica (los botones ganan el espacio), así
        que el aviso va al mensaje flotante y se queda mientras el descuento
        siga mal. Solo se quita el aviso que puso este mismo método: si hay
        otro mensaje en pantalla, no se toca.
        """
        if error:
            if self._aviso_descuento != error:
                self._aviso_descuento = error
                self.alerta.mostrar(error, "aviso")
        elif self._aviso_descuento:
            self._aviso_descuento = ""
            self.alerta.ocultar()

    # ------------------------------------------------------------------ acciones
    def _agregar(self):
        """Pasa el producto elegido a la lista de la venta."""
        try:
            if self._producto is None:
                raise ValueError("Primero elige un producto de la lista.")
            modo = self._modo.get()
            tamano = self._tamano()
            envases = a_entero(self.f_cantidad.obtener() or "1", "Cantidad",
                               minimo=1)
            if envases < 1:
                raise ValueError("Cantidad: debe ser al menos 1.")
            cantidad = envases * tamano                  # siempre en UNIDADES
            pedido = (f"{entero(cantidad)} unidades" if modo == UNIDADES else
                      f"{entero(cantidad)} unidades ({entero(envases)} "
                      f"{self._nombre_envase(envases)})")
            precio_escrito = a_numero(self.f_precio.obtener(), "Precio")
            if precio_escrito <= 0:
                raise ValueError("Precio: escribe el precio de esta venta.")
            # Se guarda por UNIDAD (exacto: S/ 100 la docena = 8.3333… c/u)
            precio = precio_escrito / tamano
            if self._sugerido is not None:
                texto, unitario, tamano_sugerido = self._sugerido
                if (texto, tamano_sugerido) == (self.f_precio.obtener(), tamano):
                    precio = unitario             # el sugerido, sin redondear
            libres = self._disponible()
            if cantidad > libres:
                ya = self._en_la_venta(self._producto.id)
                detalle = (f" ({entero(ya)} ya están en la venta)"
                           if ya else "")
                raise ValueError(
                    f"{self._producto.nombre}: solo hay {entero(libres)} "
                    f"disponibles{detalle} y pediste {pedido}.")
        except ValueError as error:
            self.alerta.mostrar(str(error), "error")
            return
        p, tipo = self._producto, self._tipo_actual()
        detalle = None if modo == UNIDADES else (modo, envases, tamano)
        if modo == PAQUETES:       # si no estaba anotado, se recuerda (Compras manda)
            paquetes.guardar_si_falta(p.id, tamano)
        for indice, linea in enumerate(self._lineas):   # mismo producto, tipo y precio: suma
            if (linea["producto_id"], linea["tipo"], linea["precio"]) == (
                    p.id, tipo, precio):
                linea["cantidad"] += cantidad
                antes = linea.get("detalle")
                # Se conserva «3 doc.» solo si todo lo sumado fue en docenas/paquetes iguales
                if antes and detalle and antes[0] == modo and antes[2] == tamano:
                    linea["detalle"] = (modo, antes[1] + envases, tamano)
                else:
                    linea["detalle"] = None
                break
        else:
            self._lineas.append({
                "producto_id": p.id, "codigo": p.codigo, "nombre": p.nombre,
                "tipo": tipo, "cantidad": cantidad, "precio": precio,
                "detalle": detalle})
            indice = len(self._lineas) - 1
        self._avisar_registro(vigilancia.bajo_precio(
            p.nombre, ventas.precio_sugerido(p, tipo), precio))
        if precio < p.costo:
            self.alerta.mostrar(
                f"Ojo: el precio de {p.nombre} está por debajo de su costo. "
                "Se agregó igual.", "aviso", segundos=8)
        elif modo != UNIDADES:
            self.alerta.mostrar(
                f"Agregado: {entero(envases)} {self._nombre_envase(envases)} × "
                f"{entero(tamano)} = {entero(cantidad)} unidades.", "ok")
        else:
            self.alerta.ocultar()
        self._dibujar_lineas()
        self._limpiar_formulario()
        self._seleccionar_linea(indice)          # lo recién agregado queda elegido

    def _seleccionar_linea(self, indice=None):
        """Deja elegida una línea de «Venta actual» (por defecto la última),
        así se puede quitar sin tener que hacerle clic."""
        if not self._lineas:
            return
        if indice is None or indice >= len(self._lineas):
            indice = len(self._lineas) - 1
        self.tabla.arbol.selection_set(str(indice))
        self.tabla.arbol.see(str(indice))
        self._boton_quitar.configure(state="normal")

    # ------------------------------------------------- nota de la última venta
    def _recordar_venta(self, venta_id):
        """Guarda cuál fue la última venta cobrada y enciende su botón."""
        self._ultima_venta = venta_id
        self._boton_nota.configure(state="normal")

    def _ver_nota(self):
        """Muestra la nota de la última venta, por si el cliente la pide."""
        if getattr(self, "_ultima_venta", None):
            ver_comprobante(self, self._ultima_venta)

    def _quitar_linea(self):
        elegido = self.tabla.seleccionado()
        if elegido is None:
            return
        quitada = self._lineas.pop(int(elegido))
        self._anotar_quitada(quitada)
        self._dibujar_lineas()
        self._mostrar_elegido()
        self._seleccionar_linea()

    def _anotar_quitada(self, linea):
        self._avisar_registro(vigilancia.quito_producto(
            linea["nombre"], linea["cantidad"], linea["precio"]), dilatar=True,
            mirar_venta=True)

    def _quitar_con_atajo(self):
        """Ctrl+Z: quita la línea elegida; si no hay ninguna elegida, la
        última que se agregó (como «deshacer»)."""
        if not self._lineas:
            return
        elegido = self.tabla.seleccionado()
        i = int(elegido) if elegido is not None else len(self._lineas) - 1
        quitada = self._lineas.pop(i)
        self._anotar_quitada(quitada)
        self._dibujar_lineas()
        self._mostrar_elegido()
        self._seleccionar_linea()

    # ------------------------------------------------------------------ envío
    def _mostrar_envio(self):
        if self._envio is None:
            self._texto_envio.configure(text="Sin envío",
                                        text_color=e.COLOR_TEXTO_SUAVE)
            self._boton_envio.configure(text="Enviar A")
            self._boton_sin_envio.pack_forget()
        else:
            self._texto_envio.configure(
                text=self._corto(f"{self._envio['servicio']} · "
                                 f"{self._envio['nombre']}"),
                text_color=e.COLOR_PRIMARIO)
            self._boton_envio.configure(text="Editar")
            self._boton_sin_envio.pack(side="right", padx=(0, 4),
                                       before=self._marco_envio)
        self.after_idle(self._ajuste_envio)      # el espacio libre cambió

    def _elegir_envio(self):
        """Pide los datos del envío. Se guarda al cobrar la venta."""
        dialogo = DialogoEnvio(self, self._envio, cliente=self._cliente,
                               con_venta=False)
        self.wait_window(dialogo)
        if dialogo.resultado:
            self._envio = dialogo.resultado
            self._mostrar_envio()
            self.alerta.mostrar("Envío anotado. Se registra al cobrar la venta.",
                                "ok", segundos=4)

    def _quitar_envio(self):
        self._envio = None
        self._mostrar_envio()

    def _guardar_envio(self, numero_venta):
        """Registra el envío ligado a la venta recién cobrada.

        Devuelve None si todo salió bien (o no había envío), o el motivo si no
        se pudo guardar (la venta ya está guardada de todos modos).
        """
        if self._envio is None:
            return None
        try:
            envios.crear(dict(self._envio, venta=numero_venta))
        except ValueError as error:
            return str(error)
        return None

    # ------------------------------------------------------------------ cliente
    def _mostrar_cliente(self):
        if self._cliente is None:
            self._nombre_cliente.configure(text=clientes.PUBLICO_GENERAL,
                                           text_color=e.COLOR_TEXTO_SUAVE)
            self._boton_sin_cliente.pack_forget()
        else:
            self._nombre_cliente.configure(
                text=self._corto(self._cliente.nombre),
                text_color=e.COLOR_PRIMARIO)
            self._boton_sin_cliente.pack(side="right", padx=(0, 4),
                                         before=self._marco_cliente)
        self.after_idle(self._ajuste_cliente)    # el espacio libre cambió

    def _elegir_cliente(self):
        cliente = elegir_cliente(self)
        if cliente is not None:
            self._cliente = cliente
            self._mostrar_cliente()

    def _quitar_cliente(self):
        self._cliente = None
        self._mostrar_cliente()

    # ------------------------------------------------------------------ cobrar
    def datos_venta(self):
        """Lo que necesita ventas.registrar_venta: items, descuento y forma
        de pago elegida."""
        items = [{k: l[k] for k in ("producto_id", "cantidad", "tipo", "precio")}
                 for l in self._lineas]
        return items, self.f_descuento.obtener(), self._pago.get()

    def _limpiar_venta(self):
        """Deja la pantalla lista para la siguiente venta."""
        self._lineas.clear()
        self._cliente = None
        self._envio = None
        self.f_descuento.limpiar()
        self._descuento_visto = 0
        self._pago.set(ventas.FORMAS_PAGO[0])
        self._mostrar_cliente()
        self._mostrar_envio()
        self._dibujar_lineas()
        self._limpiar_formulario()

    def _cobrar(self):
        """Guarda la venta: descuenta el stock y deja todo listo para otra."""
        items, texto_descuento, forma = self.datos_venta()
        try:
            if not items:
                raise ValueError("Agrega al menos un producto a la venta.")
            descuento = a_numero(texto_descuento, "Descuento")
            total = ventas.calcular_totales(
                ventas.leer_lineas(items), descuento)["total"]
            if total <= 0:
                raise ValueError("El total no puede ser 0: el descuento cubre "
                                 "todo el subtotal.")
        except ValueError as error:
            self.alerta.mostrar(str(error), "error")
            return
        # Antes de guardar se pregunta: X, Esc o Cancelar no registran nada y la
        # venta sigue en pantalla (por si se adelantó y falta un producto).
        cliente = self._cliente.nombre if self._cliente else clientes.PUBLICO_GENERAL
        unidades = sum(int(i["cantidad"]) for i in items)
        resumen = [f"Total: {moneda(total)}"]
        if descuento:
            resumen.append(f"Descuento: {moneda(descuento)}")
        resumen += [f"Forma de pago: {forma}", f"Cliente: {cliente}",
                    f"Vendedor: {seguridad.nombre_usuario() or '—'}"]
        if self._envio:
            resumen.append(f"Envío: {self._envio['servicio']} a "
                           f"{self._envio['nombre']}")
        resumen += [
                    f"{len(items)} {'producto' if len(items) == 1 else 'productos'}"
                    f" · {entero(unidades)} {'unidad' if unidades == 1 else 'unidades'}",
                    "", " "]
        if not self._confirmar_cobro("\n".join(resumen)):
            self.f_buscar.foco()
            return
        try:
            resultado = ventas.registrar_venta(
                items, [{"forma_pago": forma, "monto": total}],
                cliente_id=self._cliente.id if self._cliente else None,
                descuento=descuento)
        except ValueError as error:
            self.alerta.mostrar(str(error), "error")
            self.refrescar()           # el stock pudo haber cambiado
            return
        con_envio = self._envio is not None
        fallo_envio = self._guardar_envio(resultado["numero"])
        primero = self._lineas[0]["nombre"] if self._lineas else ""
        self._recordar_venta(resultado["venta_id"])
        self._limpiar_venta()
        self._venta_revisada(resultado, descuento, primero)
        self._franja.refrescar()
        # Ya está guardada: un mensaje que se quita solo, sin botón que confunda.
        mensaje = (f"Venta {resultado['numero']} registrada · Total "
                   f"{moneda(resultado['total'])} · {forma} · {resultado['cliente']}")
        if fallo_envio:
            self.alerta.mostrar(
                f"{mensaje}. PERO el envío no se guardó ({fallo_envio}) "
                "Regístralo en la pestaña Envíos.", "aviso", segundos=12)
        else:
            self.alerta.mostrar(mensaje + (" · envío registrado" if con_envio
                                           else ""), "ok", segundos=2.5)
        if resultado["stock_bajo"]:
            lineas = ["Stock bajo:"]
            for p in resultado["stock_bajo"]:
                cuando = ("se agotó" if p["stock"] <= 0
                          else f"quedan {entero(p['stock'])}")
                lineas.append(f"• {p['nombre']}: {cuando}")
            aviso(self, "Stock bajo", "\n".join(lineas))
        self.f_buscar.foco()

    def _venta_revisada(self, resultado, descuento, primero):
        """Después de guardar: «Registrado: Vendiste: «…»» con el primer
        producto; si hubo descuento, «Venta revisada ✓ · descuento registrado»
        (y el descuento queda anotado)."""
        texto = vigilancia.descuento(resultado["numero"], descuento,
                                     resultado["total"])
        self._avisar_registro(texto or vigilancia.vendio(primero), "ok",
                              dilatar=True)

    def _senal(self):
        return getattr(self.winfo_toplevel(), "supervision", None)

    def _avisar_registro(self, texto, tipo="error", dilatar=False,
                         mirar_venta=False):
        """Lo muestra un momento en «Supervisión IA activa» (barra de arriba).
        dilatar=True: además la pupila del ojo se dilata (cobrar y quitar);
        mirar_venta=True: y el ojo mira hacia la venta (quitar)."""
        senal = self._senal()
        if senal is not None:
            senal.avisar(texto, tipo, dilatar, mirar_venta)

    def _descuento_escrito(self):
        """Al escribir un descuento, cuando deja de teclear un momento, la
        pupila del ojo se dilata (una vez por cada monto nuevo)."""
        if self._tarea_descuento is not None:
            self.after_cancel(self._tarea_descuento)
        self._tarea_descuento = self.after(DESCUENTO_ESPERA_MS,
                                           self._reaccionar_descuento)

    def _reaccionar_descuento(self):
        self._tarea_descuento = None
        try:
            monto = a_numero(self.f_descuento.obtener(), "Descuento")
        except ValueError:
            return
        if monto > 0 and monto != self._descuento_visto:
            senal = self._senal()
            if senal is not None:
                senal.reaccionar(mirar_venta=True)
        self._descuento_visto = monto

    def _confirmar_cobro(self, mensaje):
        """True si el usuario confirma el cobro (Cobrar o Enter)."""
        dialogo = _ConfirmarCobro(self, mensaje)
        self.wait_window(dialogo)
        return dialogo.resultado

    def _a_credito(self):
        """Vende a crédito: abono inicial (puede ser 0) y el resto en cuotas.

        Solo para clientes guardados: si no hay uno elegido, se pide.
        """
        items, texto_descuento, forma = self.datos_venta()
        try:
            if not items:
                raise ValueError("Agrega al menos un producto a la venta.")
            descuento = a_numero(texto_descuento, "Descuento")
            total = ventas.calcular_totales(
                ventas.leer_lineas(items), descuento)["total"]
            if total <= 0:
                raise ValueError("El total no puede ser 0: el descuento cubre "
                                 "todo el subtotal.")
        except ValueError as error:
            self.alerta.mostrar(str(error), "error")
            return
        if self._cliente is None:
            self._elegir_cliente()
            if self._cliente is None:
                self.alerta.mostrar(
                    "Para vender a crédito elige un cliente guardado (nombre "
                    "y teléfono).", "error")
                return
        self.alerta.ocultar()
        plan = plan_credito(self, total, self._cliente, forma)
        if plan is None:
            return
        pagos = ([{"forma_pago": plan["forma"], "monto": plan["abono"]}]
                 if plan["abono"] > 0 else [])
        try:
            resultado = ventas.registrar_venta(
                items, pagos, cliente_id=self._cliente.id,
                descuento=descuento,
                credito={"cuotas": plan["cuotas"], "dias": plan["dias"]})
        except ValueError as error:
            self.alerta.mostrar(str(error), "error")
            self.refrescar()           # el stock pudo haber cambiado
            return
        con_envio = self._envio is not None
        fallo_envio = self._guardar_envio(resultado["numero"])
        primero = self._lineas[0]["nombre"] if self._lineas else ""
        self._recordar_venta(resultado["venta_id"])
        self._limpiar_venta()
        self._venta_revisada(resultado, descuento, primero)
        self.alerta.ocultar()
        credito = resultado["credito"]
        lineas = [f"Cliente: {resultado['cliente']}",
                  f"Total: {moneda(resultado['total'])}",
                  f"Abono inicial: {moneda(credito['abono'])}"
                  + (f" ({plan['forma']})" if credito["abono"] else ""),
                  f"Queda por pagar: {moneda(credito['saldo'])}", "",
                  "Cuotas:"]
        for c in credito["cuotas"]:
            lineas.append(f"• {c['numero']}. {fecha_corta(c['vence'])}: "
                          f"{moneda(c['monto'])}")
        if fallo_envio:
            lineas += ["", f"OJO: el envío no se guardó ({fallo_envio}). "
                       "Regístralo en la pestaña Envíos."]
        elif con_envio:
            lineas += ["", "Envío registrado en la pestaña Envíos."]
        if resultado["stock_bajo"]:
            lineas.append("")
            lineas.append("Stock bajo:")
            for p in resultado["stock_bajo"]:
                cuando = ("se agotó" if p["stock"] <= 0
                          else f"quedan {entero(p['stock'])}")
                lineas.append(f"• {p['nombre']}: {cuando}")
        self._franja.refrescar()
        aviso(self, f"Venta a crédito {resultado['numero']} registrada",
              "\n".join(lineas))
        self.f_buscar.foco()

    # ------------------------------------------------------------ venta en espera
    def tiene_pendientes(self):
        """True si hay una venta armada o ventas en espera (se perderían al
        cerrar el programa)."""
        return bool(self._lineas or self._espera)

    def _estado_actual(self):
        return {"lineas": [dict(l) for l in self._lineas],
                "cliente": self._cliente, "envio": self._envio,
                "descuento": self.f_descuento.obtener(),
                "pago": self._pago.get(),
                "hora": datetime.now().strftime("%H:%M")}

    def _cargar_estado(self, estado):
        self._lineas = [dict(l) for l in estado["lineas"]]
        self._cliente = estado["cliente"]
        self._envio = estado.get("envio")
        self.f_descuento.poner(estado["descuento"])
        self._pago.set(estado["pago"])
        self._mostrar_cliente()
        self._mostrar_envio()
        self._dibujar_lineas()
        self._limpiar_formulario()

    def _actualizar_espera(self):
        """Muestra el botón «En espera (n)» solo si hay ventas guardadas."""
        if self._espera:
            self._boton_espera.configure(text=f"En espera ({len(self._espera)})")
            self._boton_espera.pack(side="right", padx=(0, 6),
                                    before=self._boton_poner)
        else:
            self._boton_espera.pack_forget()

    def _poner_en_espera(self):
        if not self._lineas:
            self.alerta.mostrar("No hay nada que poner en espera: agrega "
                                "productos primero.", "error")
            return
        self._espera.append(self._estado_actual())
        self._limpiar_venta()
        self._actualizar_espera()
        self.alerta.mostrar("Venta puesta en espera. La recuperas con el botón "
                            "«En espera».", "ok")

    def _abrir_espera(self):
        if not self._espera:
            return
        dialogo = _DialogoEspera(self, self._espera)
        self.wait_window(dialogo)
        self._actualizar_espera()
        self._avisar_registro(dialogo.aviso_registrado)
        if dialogo.elegida is None:
            return
        actual = self._estado_actual() if self._lineas else None
        if actual and not confirmar(
                self, "Venta en curso",
                "Tienes una venta armada. Se pondrá en espera para recuperar "
                "la otra.", texto_si="Cambiar"):
            return
        estado = self._espera.pop(dialogo.elegida)
        if actual:
            self._espera.append(actual)
        self._actualizar_espera()
        self._cargar_estado(estado)
        self.alerta.ocultar()