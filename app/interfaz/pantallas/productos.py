"""Pantalla Inventario: resumen, búsqueda, tabla y formulario de productos."""
import customtkinter as ctk

from app import config
from app.interfaz import estilos as e
from app.interfaz.dialogo_formulario import pedir_formulario
from app.interfaz.componentes import (Alerta, Campo, CampoLista,
                                      MarcoDesplazable, Tabla, TarjetaResumen,
                                      boton, confirmar)
from app.interfaz.precio_mayor import CampoPrecioMayor
from app.servicios import inventario
from app.utilidades.formato import entero, moneda
from app.utilidades.validaciones import a_entero, a_numero

CODIGO_NUEVO = "Automático"              # lo que se ve en Código al crear

COLUMNAS = [
    ("codigo", "Código", 80, "w"),
    ("categoria", "Categoría", 110, "w"),
    ("nombre", "Producto", 160, "w", True),   # la que se estira
    ("costo", "Costo", 85, "e"),
    ("unidad", "P. unidad", 90, "e"),
    ("mayor", "P. mayor", 90, "e"),
    ("stock", "Stock", 60, "e"),
    ("valor", "Valor stock", 110, "e"),
]


class PantallaProductos(ctk.CTkFrame):
    def __init__(self, padre):
        super().__init__(padre, fg_color="transparent")
        self._crear_resumen()
        self.alerta = Alerta(self)
        self.alerta.pack(fill="x")
        self._cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        self._cuerpo.pack(fill="both", expand=True)
        # Misma grilla que las 4 tarjetas: la lista ocupa 3 y el formulario 1
        self._cuerpo.grid_columnconfigure((0, 1, 2, 3), weight=1,
                                          uniform="tarjeta")
        self._cuerpo.grid_rowconfigure(0, weight=1)
        self._crear_lista()
        self._crear_formulario()
        self.tabla.al_elegir(self._cargar_en_formulario)
        self._producto_id = None          # None = producto nuevo
        self._cargado = {}                # valores exactos del producto elegido
        self.nuevo()
        self.refrescar()

    # ---------------------------------------------------------------- resumen
    def _crear_resumen(self):
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", pady=(0, e.ESPACIO))
        self._tarjetas = {}
        for i, (clave, titulo) in enumerate([
                ("productos", "Productos"), ("unidades", "Unidades en stock"),
                ("valor", "Valor del stock (a costo)"),
                ("bajo", "Con stock bajo")]):
            fila.grid_columnconfigure(i, weight=1, uniform="tarjeta")
            tarjeta = TarjetaResumen(fila, titulo)
            tarjeta.grid(row=0, column=i, sticky="ew",
                         padx=(0 if i == 0 else e.ESPACIO // 2,
                               0 if i == 3 else e.ESPACIO // 2))
            self._tarjetas[clave] = tarjeta

    # ------------------------------------------------------------------ lista
    def _crear_lista(self):
        # Buscador y tabla en un mismo recuadro, que empieza a la misma altura
        # que el del formulario. Sin ancho propio, para no deformar la grilla.
        izquierda = ctk.CTkFrame(self._cuerpo, width=1, height=1,
                                 border_width=1, border_color=e.COLOR_BORDE)
        izquierda.grid(row=0, column=0, columnspan=3, sticky="nsew",
                       padx=(0, e.ESPACIO // 2))
        izquierda.pack_propagate(False)

        barra = ctk.CTkFrame(izquierda, fg_color="transparent")
        barra.pack(fill="x", padx=16, pady=(21, e.ESPACIO))  # título a la altura del otro
        self.buscador = Campo(barra, "Buscar", ancho=320,
                              ayuda="Código, nombre o categoría")
        self.buscador.pack(side="left")
        # «Buscar» es el título de este recuadro: en negrita, como el del
        # formulario («Nuevo producto»).
        self.buscador.winfo_children()[0].configure(
            text_color=e.COLOR_TEXTO,
            font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold"))
        self.buscador.al_escribir(self.refrescar)
        self._solo_bajo = ctk.CTkCheckBox(
            barra, text="Solo stock bajo", command=self.refrescar)
        self._solo_bajo.pack(side="left", padx=e.MARGEN, pady=(18, 0))
        self._contador = ctk.CTkLabel(barra, text="",
                                      text_color=e.COLOR_TEXTO_SUAVE)
        self._contador.pack(side="right", pady=(18, 0))

        self.tabla = Tabla(izquierda, COLUMNAS, alto=6, scroll_x=True)
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    # --------------------------------------------------------------- refrescar
    def refrescar(self):
        """Vuelve a leer la base de datos y dibuja resumen y tabla."""
        self.buscador.poner_ayuda(
            inventario.AYUDA_BUSCADOR[inventario.modo_busqueda()])
        resumen = inventario.resumen_stock()
        self._tarjetas["productos"].actualizar(entero(resumen["productos"]))
        self._tarjetas["unidades"].actualizar(entero(resumen["unidades"]))
        self._tarjetas["valor"].actualizar(moneda(resumen["valor"]))
        self._tarjetas["bajo"].actualizar(
            entero(resumen["bajo_stock"]),
            e.COLOR_AVISO if resumen["bajo_stock"] else None)

        productos = inventario.buscar_productos(
            self.buscador.obtener(), solo_bajo_stock=bool(self._solo_bajo.get()))
        filas = []
        for p in productos:
            estado = "peligro" if p.stock == 0 else (
                "aviso" if p.bajo_stock else "")
            filas.append((p.id, (
                p.codigo, p.categoria, p.nombre, moneda(p.costo),
                moneda(p.precio_unidad), moneda(p.precio_mayor),
                entero(p.stock), moneda(p.valor_stock)), estado))
        seleccionado = self.tabla.seleccionado()
        self.tabla.cargar(filas)
        if seleccionado is not None and self.tabla.arbol.exists(seleccionado):
            self.tabla.arbol.selection_set(seleccionado)
        self._contador.configure(
            text=f"Mostrando {len(filas)} de {resumen['productos']}")

    # ------------------------------------------------------------- formulario
    def _crear_formulario(self):
        marco = ctk.CTkFrame(self._cuerpo, width=1, border_width=1,
                             border_color=e.COLOR_BORDE)
        marco.grid(row=0, column=3, sticky="nsew", padx=(e.ESPACIO // 2, 0))
        marco.pack_propagate(False)
        # «Quitar categoría» queda siempre abajo; los campos van en un marco que
        # se baja con la rueda solo si la ventana es chica (si no, no hay barra).
        boton(marco, "Quitar categoría", self.quitar_categoria, "secundario"
              ).pack(side="bottom", fill="x", padx=16, pady=(4, 12))
        panel = MarcoDesplazable(marco, fg_color="transparent")
        panel.pack(fill="both", expand=True, padx=1, pady=(1, 0))
        panel.grid_columnconfigure((0, 1), weight=1, uniform="col")

        # Arriba, en una sola fila: el título y, a su costado, cómo se escribe
        # el precio por mayor (por unidad o por docena).
        fila_modo = ctk.CTkFrame(panel, fg_color="transparent")
        fila_modo.grid(row=0, column=0, columnspan=2, sticky="ew", padx=16,
                       pady=(12, 6))
        self._titulo_form = ctk.CTkLabel(
            fila_modo, text="", anchor="w",
            font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold"))
        self._titulo_form.pack(side="left", padx=(0, 8))
        # «Unidad / Docena» en su propia fila, debajo del título: al costado
        # no entran en el ancho de una tarjeta.
        fila_botones_modo = ctk.CTkFrame(panel, fg_color="transparent")
        fila_botones_modo.grid(row=1, column=0, columnspan=2, sticky="ew",
                               padx=16, pady=(0, 6))
        self.f_categoria = CampoLista(panel, "Categoría")
        self.f_categoria.grid(row=2, column=0, columnspan=2, sticky="ew",
                              padx=16, pady=2)
        self.f_nombre = Campo(panel, "Producto")
        self.f_nombre.grid(row=3, column=0, columnspan=2, sticky="ew",
                           padx=16, pady=2)
        self.f_costo = Campo(panel, "Costo", ayuda="0.00")
        self.f_unidad = Campo(panel, "Precio unidad", ayuda="0.00")
        # Precio por mayor: con botones «Por unidad / Por docena» y la cuenta
        # hecha debajo (ver interfaz/precio_mayor.py).
        self.f_mayor = CampoPrecioMayor(panel, ancho_texto=150,
                                        botones_en=fila_botones_modo, corto=True)
        # Los dos botones ocupan todo el ancho, mitad y mitad
        next(iter(self.f_mayor._botones.values())).master.pack_configure(
            side="top", fill="x", expand=True)
        # Con «Docena» el costo también se escribe por docena (se guarda
        # siempre por unidad, exacto).
        self._costo_docena = False
        self.f_mayor.al_cambiar_modo(self._cambiar_modo_costo)
        self.f_mayor.vigilar(self._costo_unidad_o_nada,
                             lambda: a_numero(self.f_unidad.obtener()))
        self.f_mayor.al_enter(self.guardar)
        self.f_stock = Campo(panel, "Stock", ayuda="0")
        # El stock mínimo y el código los pone el programa: se ven, pero no se
        # escriben (en gris).
        self.f_minimo = Campo(panel, "Stock mínimo")
        self.f_codigo = Campo(panel, "Código")
        for campo in (self.f_minimo, self.f_codigo):
            campo.caja.configure(fg_color=e.COLOR_NEUTRO,
                                 text_color=e.COLOR_TEXTO_SUAVE)
        self._poner_fijo(self.f_minimo, config.STOCK_MINIMO_DEFECTO)
        self._minimo_actual = config.STOCK_MINIMO_DEFECTO
        self._poner_codigo(CODIGO_NUEVO)
        # El mismo orden de siempre: Stock | Costo, Mayor | Unidad, Mínimo | Código.
        pares = [(self.f_stock, self.f_costo), (self.f_mayor, self.f_unidad),
                 (self.f_minimo, self.f_codigo)]
        for fila, (izq, der) in enumerate(pares, start=4):
            izq.grid(row=fila, column=0, sticky="new", padx=(16, 6), pady=2)
            der.grid(row=fila, column=1, sticky="new", padx=(6, 16), pady=2)
        # Títulos de las casillas más bajitos (pegados a su casilla): así todo
        # el formulario entra sin barra aun con la ventana chica.
        for campo in (self.f_categoria, self.f_nombre, self.f_stock, self.f_costo,
                      self.f_unidad, self.f_minimo, self.f_codigo):
            campo.winfo_children()[0].configure(height=18)
        self.f_mayor._etiqueta.configure(height=18)
        # «Precio por mayor (docena)» no entra en una línea si la columna es
        # angosta: entonces baja a dos líneas, y «Precio unidad» (al lado)
        # toma el mismo alto para que las dos casillas queden parejas.
        self.f_mayor.bind("<Configure>", self._ajustar_etiqueta_mayor, add="+")

        self._campos = [self.f_nombre, self.f_costo, self.f_unidad,
                        self.f_stock]
        for campo in self._campos:
            campo.al_enter(self.guardar)
        for campo in (self.f_costo, self.f_unidad):   # los avisos del por mayor
            campo.caja.bind("<KeyRelease>", lambda _ev: self.f_mayor.revisar(),
                            add="+")
        self._ordenar_tab([self.f_categoria.caja, self.f_nombre.caja,
                           self.f_stock.caja, self.f_costo.caja,
                           self.f_mayor.caja, self.f_unidad.caja])

        # Guardar / Nuevo / Quitar quedan fijos abajo (fuera de la parte que se
        # desplaza): siempre se ven, aunque la ventana sea chica.
        botones = ctk.CTkFrame(marco, fg_color="transparent")
        botones.pack(side="bottom", fill="x", padx=16, pady=(6, 2),
                     before=panel._parent_frame)
        botones.grid_columnconfigure((0, 1, 2), weight=1)
        boton(botones, "Guardar", self.guardar, "ok", ancho=1
              ).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        boton(botones, "Nuevo", self.nuevo, "secundario", ancho=1
              ).grid(row=0, column=1, sticky="ew", padx=3)
        self._boton_quitar = boton(botones, "Quitar", self.quitar, "peligro",
                                   ancho=1)
        self._boton_quitar.grid(row=0, column=2, sticky="ew", padx=(3, 0))

    def _ajustar_etiqueta_mayor(self, _evento=None):
        ancho = self.f_mayor.winfo_width()
        etiqueta = self.f_mayor._etiqueta
        if ancho <= 1:
            return
        etiqueta.configure(wraplength=0)
        angosta = etiqueta._label.winfo_reqwidth() > ancho
        etiqueta.configure(wraplength=ancho if angosta else 0,
                           height=34 if angosta else 18, anchor="sw",
                           justify="left")
        self.f_unidad.winfo_children()[0].configure(
            height=34 if angosta else 18, anchor="sw")

    @staticmethod
    def _ordenar_tab(cajas):
        """Tab pasa de una caja a la siguiente en este orden (Mayús+Tab, a la
        anterior); la última vuelve a la primera."""
        for i, caja in enumerate(cajas):
            siguiente, anterior = cajas[(i + 1) % len(cajas)], cajas[i - 1]

            def ir(destino):
                def mover(_ev):
                    destino.focus_set()
                    if hasattr(destino, "select_range"):
                        destino.select_range(0, "end")
                    return "break"
                return mover
            caja.bind("<Tab>", ir(siguiente))
            caja.bind("<ISO_Left_Tab>", ir(anterior))
            caja.bind("<Shift-Tab>", ir(anterior))

    @staticmethod
    def _poner_fijo(campo, valor):
        """Los campos en gris están deshabilitados: se habilitan un instante
        para mostrar su valor."""
        campo.desactivar(False)
        campo.poner(valor)
        campo.desactivar(True)

    def _poner_codigo(self, texto):
        self._codigo_actual = "" if texto == CODIGO_NUEVO else texto
        self._poner_fijo(self.f_codigo, texto)

    def _poner_minimo(self, valor):
        self._minimo_actual = int(valor)
        self._poner_fijo(self.f_minimo, valor)

    def _actualizar_categorias(self):
        self.f_categoria.cambiar_valores(inventario.listar_categorias())

    @staticmethod
    def _texto_numero(valor):
        """18.0 -> '18', 12.5 -> '12.5' (como lo escribiría una persona)."""
        return f"{valor:.2f}".rstrip("0").rstrip(".")

    def nuevo(self):
        """Deja el formulario vacío para crear un producto."""
        self._producto_id = None
        self._cargado = {}
        self.tabla.quitar_seleccion()
        self._titulo_form.configure(text="Nuevo producto")
        self._actualizar_categorias()
        self.f_categoria.limpiar()
        for campo in self._campos:
            campo.limpiar()
        self.f_mayor.limpiar(inventario.POR_UNIDAD)
        self._poner_modo_costo(False)
        self._poner_minimo(config.STOCK_MINIMO_DEFECTO)
        self._poner_codigo(CODIGO_NUEVO)
        self._boton_quitar.configure(state="disabled")
        self.f_nombre.foco()

    def _cargar_en_formulario(self, id_):
        """Se llama al elegir una fila de la tabla."""
        producto = inventario.obtener_producto(int(id_))
        if producto is None:
            return
        self._producto_id = producto.id
        self.alerta.ocultar()
        self._titulo_form.configure(text="Nuevo producto")   # el título no cambia (pedido del dueño)
        self._actualizar_categorias()
        self.f_categoria.poner(producto.categoria)
        self.f_nombre.poner(producto.nombre)
        self._poner_codigo(producto.codigo)
        # Se recuerda el valor exacto (8.333333) y lo que se ve (8.33): si no se
        # toca el campo, al guardar se conserva el exacto y no se pierden céntimos.
        self._cargado = {}
        self._poner_modo_costo(False)        # al tocar un producto: por unidad
        for campo, exacto in ((self.f_costo, producto.costo),
                              (self.f_unidad, producto.precio_unidad)):
            texto = self._texto_numero(exacto)
            campo.poner(texto)
            self._cargado[id(campo)] = (texto, exacto)
        # Al tocar un producto, el precio por mayor se ve siempre por unidad
        # (pedido del dueño): los botones no cambian solos según el producto.
        self.f_mayor.poner(producto.precio_mayor, inventario.POR_UNIDAD)
        self.f_stock.poner(producto.stock)
        self._poner_minimo(producto.stock_minimo)
        self._boton_quitar.configure(state="normal")

    # ------------------------------------------------- costo por unidad/docena
    def _poner_modo_costo(self, docena):
        self._costo_docena = docena
        self.f_costo.winfo_children()[0].configure(
            text="Costo (docena)" if docena else "Costo")

    def _costo_unidad(self):
        """Costo por unidad (exacto). Si está en docena, lo divide entre 12.
        Vacío: None. Mal escrito: ValueError."""
        texto = self.f_costo.obtener()
        cargado = self._cargado.get(id(self.f_costo))
        if cargado and texto == cargado[0]:
            return cargado[1]                 # sin tocar: el valor exacto
        if not texto.strip():
            return None
        valor = a_numero(texto, "Costo")
        return round(valor / inventario.DOCENA, 6) if self._costo_docena else valor

    def _costo_unidad_o_nada(self):
        try:
            return self._costo_unidad()
        except ValueError:
            return None

    def _cambiar_modo_costo(self, modo):
        """Al apretar Unidad o Docena, el costo se reescribe de la otra forma
        (el valor no cambia: 1.50 la unidad = 18 la docena)."""
        unidad = self._costo_unidad_o_nada()
        docena = modo == inventario.POR_DOCENA
        self._poner_modo_costo(docena)
        if unidad is None:
            return
        visto = unidad * inventario.DOCENA if docena else unidad
        texto = self._texto_numero(visto)
        self.f_costo.poner(texto)
        self._cargado[id(self.f_costo)] = (texto, unidad)
        self.f_mayor.revisar()

    def _numero(self, campo, nombre, convertir=None):
        """El número escrito (convertido si hace falta). Si el campo sigue como
        se cargó, devuelve el valor exacto guardado."""
        texto = campo.obtener()
        cargado = self._cargado.get(id(campo))
        if cargado and texto == cargado[0]:
            return cargado[1]
        valor = a_numero(texto, nombre)
        return convertir(valor) if convertir else valor

    def guardar(self):
        """Crea el producto, o guarda los cambios si se está editando uno."""
        try:
            datos = dict(
                nombre=self.f_nombre.obtener(),
                categoria=self.f_categoria.obtener(),
                costo=self._costo_unidad() or 0.0,   # vacío = 0, como antes
                precio_unidad=self._numero(self.f_unidad, "Precio unidad"),
                precio_mayor=self.f_mayor.obtener(),
                mayor_por=self.f_mayor.modo(),
                stock=a_entero(self.f_stock.obtener(), "Stock"),
                stock_minimo=self._minimo_actual,
                codigo=self._codigo_actual)
            if self._producto_id is None:
                previo = inventario.buscar_por_nombre(datos["nombre"],
                                                      incluir_inactivos=True)
                producto = inventario.crear_producto(**datos)
                verbo = ("creado" if previo is None or previo.activo else
                         "creado (ya existía quitado: volvió con sus ventas "
                         "anteriores y su mismo código)")
            else:
                producto = inventario.actualizar_producto(
                    self._producto_id, **datos)
                verbo = "actualizado"
        except ValueError as error:
            self.alerta.mostrar(str(error), "error")
            return
        self.nuevo()
        self.refrescar()
        self.alerta.mostrar(
            f"Producto {verbo}: {producto.codigo} - {producto.nombre}", "ok")

    def quitar_categoria(self):
        """Quita la categoría elegida: sus productos pasan a otra."""
        categoria = " ".join(self.f_categoria.obtener().split())
        if not categoria:
            self.alerta.mostrar("Elige arriba la categoría que quieres quitar.",
                                "error")
            return
        n = inventario.productos_de_categoria(categoria)
        if n == 0:
            self.alerta.mostrar(
                f"La categoría «{categoria}» no tiene productos: ya no aparece "
                "en la lista.", "aviso")
            return

        def accion(valores):
            inventario.quitar_categoria(categoria, valores["nueva"])
        if pedir_formulario(
                self, "Quitar categoría",
                [("nueva", "Los productos pasan a la categoría", False)],
                "Quitar categoría", accion, peligro=True,
                texto=f"«{categoria}» tiene {n} producto(s). Escribe la "
                      "categoría correcta (por ejemplo la bien escrita). Los "
                      "códigos no cambian."):
            self.nuevo()
            self.refrescar()
            self.alerta.mostrar(f"Categoría «{categoria}» quitada.", "ok")

    def quitar(self):
        """Quita el producto elegido: lo borra si nunca se vendió ni compró; si
        ya tiene historial, lo oculta (ver inventario.quitar_producto)."""
        if self._producto_id is None:
            return
        nombre = self.f_nombre.obtener()
        if inventario.tiene_historial(self._producto_id):
            texto = (f"¿Quitar \"{nombre}\" del inventario?\n\n"
                     "Ya tiene ventas o compras, así que no se borra: se oculta "
                     "y sus ventas anteriores se conservan. Si después creas "
                     "un producto con el mismo nombre, vuelve a aparecer.")
        else:
            texto = (f"¿Borrar \"{nombre}\"?\n\n"
                     "Nunca se vendió ni se compró, así que se borra por "
                     "completo. Después puedes crear otro con el mismo nombre.")
        if not confirmar(self, "Quitar producto", texto,
                         texto_si="Quitar", peligro=True):
            return
        try:
            resultado = inventario.quitar_producto(self._producto_id)
        except ValueError as error:
            self.alerta.mostrar(str(error), "error")
            return
        self.nuevo()
        self.refrescar()
        self.alerta.mostrar(
            f"Producto borrado: {nombre}" if resultado == "borrado"
            else f"Producto quitado (oculto, con su historial): {nombre}", "ok")