"""Recuadro «Precio por mayor» con dos botones: Por unidad / Por docena.

Así cada producto se escribe como se piensa en la tienda: los calzones y las
medias por docena (S/ 22 la docena) y los polos por unidad (S/ 15 cada uno,
aunque se lleven 3 o 6). Debajo se ve al instante la otra cuenta, sin
calculadora:
    «= S/ 1.83 cada unidad»     o     «= S/ 180.00 la docena»
y un aviso en naranja si el precio queda por debajo del costo o si por mayor
sale más caro que por unidad.

Siempre se guarda el precio POR UNIDAD y exacto (ver servicios/inventario).
"""
import customtkinter as ctk

from app.interfaz import estilos as e, iconos
from app.servicios import inventario
from app.utilidades.formato import moneda
from app.utilidades.validaciones import a_numero

_TEXTO = {inventario.POR_UNIDAD: "Por unidad", inventario.POR_DOCENA: "Por docena"}
_MODO = {texto: modo for modo, texto in _TEXTO.items()}


class CampoPrecioMayor(ctk.CTkFrame):
    def __init__(self, padre, modo=inventario.POR_DOCENA, ancho_texto=320,
                 botones_en=None, corto=False):
        """botones_en: un marco donde poner los botones «Por unidad / Por
        docena» (por ejemplo arriba del formulario). Sin él, van debajo del
        título del campo. corto=True: los botones dicen «Unidad» y «Docena»
        (para columnas angostas, como en Compras)."""
        super().__init__(padre, fg_color="transparent")
        self._exacto = None            # (texto, modo, precio por unidad exacto)
        self._al_cambiar = None        # aviso opcional al cambiar Unidad/Docena
        self._costo = self._unidad = lambda: None
        arriba = ctk.CTkFrame(self, fg_color="transparent")
        arriba.pack(fill="x")
        self._etiqueta = ctk.CTkLabel(arriba, text="Precio por mayor", anchor="w",
                                      text_color=e.COLOR_TEXTO_SUAVE,
                                      font=ctk.CTkFont(size=e.TAM_PEQUENO))
        self._etiqueta.pack(side="left")
        # Dos botones anchos con icono: el elegido en azul, el otro en gris.
        marco = ctk.CTkFrame(botones_en if botones_en is not None else self,
                             fg_color="transparent")
        if botones_en is not None:              # al costado de un título
            marco.pack(side="right")
        else:
            marco.pack(fill="x", pady=(2, 4))
        marco.grid_columnconfigure((0, 1), weight=1, uniform="modo")
        self._botones, self._iconos = {}, {}
        for col, m in enumerate((inventario.POR_UNIDAD, inventario.POR_DOCENA)):
            self._iconos[m] = (iconos.icono(_TEXTO[m], "#FFFFFF", tamano=18),
                               iconos.icono(_TEXTO[m], e.COLOR_TEXTO, tamano=18))
            b = ctk.CTkButton(
                marco, text=_TEXTO[m].split()[-1].capitalize() if corto else _TEXTO[m],
                height=34, compound="left", width=88 if corto else 140,
                font=ctk.CTkFont(size=e.TAM_PEQUENO + 1, weight="bold"),
                command=lambda t=_TEXTO[m]: self._cambio_modo(t))
            b.grid(row=0, column=col, sticky="ew",
                   padx=(0, 4) if col == 0 else (4, 0))
            self._botones[m] = b
        self._afuera = botones_en is not None
        self._modo_actual = modo
        self._marcar(modo)
        self.caja = ctk.CTkEntry(self, height=e.ALTO_CONTROL,
                                 placeholder_text="0.00")
        self.caja.pack(fill="x", pady=(2, 0))
        self.caja.bind("<KeyRelease>", lambda _ev: self.revisar())
        self._ayuda = ctk.CTkLabel(self, text="", anchor="w", justify="left",
                                   height=18,           # una línea: sin espacio de más
                                   wraplength=ancho_texto,
                                   font=ctk.CTkFont(size=e.TAM_PEQUENO,
                                                    weight="bold"))
        self._ayuda.pack(fill="x")

    # ------------------------------------------------------------ uso desde fuera
    def vigilar(self, costo, precio_unidad):
        """costo() y precio_unidad(): devuelven el costo y el precio por unidad
        que hay escritos en la pantalla (o None), para los avisos."""
        self._costo, self._unidad = costo, precio_unidad

    def modo(self):
        return self._modo_actual

    def poner(self, precio_unidad_mayor, modo):
        """Muestra el precio guardado (por unidad) como se escribe en ese modo."""
        self._modo_actual = modo
        self._marcar(modo)
        visto = inventario.mayor_para_mostrar(precio_unidad_mayor, modo)
        texto = f"{visto:.2f}".rstrip("0").rstrip(".") if precio_unidad_mayor else ""
        self._poner_texto(texto)
        self._exacto = (texto, modo, precio_unidad_mayor) if texto else None
        self.revisar()

    def limpiar(self, modo=None):
        self._exacto = None
        if modo:
            self._modo_actual = modo
            self._marcar(modo)
        self._poner_texto("")
        self.revisar()

    def obtener(self):
        """Precio por unidad que se guarda (exacto). Falla con ValueError."""
        texto = self.caja.get().strip()
        if self._exacto and self._exacto[:2] == (texto, self._modo_actual):
            return self._exacto[2]            # no se tocó: el valor exacto
        valor = a_numero(texto, "Precio por mayor")
        return inventario.mayor_escrito_a_unidad(valor, self._modo_actual)

    def al_enter(self, funcion):
        self.caja.bind("<Return>", lambda _ev: funcion())

    # ------------------------------------------------------------------ interno
    def _marcar(self, modo):
        """Pinta el botón elegido. Si los botones están lejos (arriba del
        formulario), el título del campo también dice si es por unidad o por
        docena."""
        for m, b in self._botones.items():
            elegido = (m == modo)
            b.configure(
                fg_color=e.COLOR_PRIMARIO if elegido else e.COLOR_NEUTRO,
                hover_color=e.COLOR_PRIMARIO_HOVER if elegido else e.COLOR_NEUTRO_HOVER,
                text_color="#FFFFFF" if elegido else e.COLOR_TEXTO,
                image=self._iconos[m][0 if elegido else 1])
        if self._afuera:
            self._etiqueta.configure(
                text="Precio por mayor (docena)" if modo == inventario.POR_DOCENA
                else "Precio por mayor (unidad)")

    def _poner_texto(self, texto):
        self.caja.delete(0, "end")
        if texto:
            self.caja.insert(0, texto)

    def _cambio_modo(self, texto_boton):
        """Al cambiar de botón el precio NO cambia: solo se escribe de la otra
        forma (22 la docena pasa a 1.83 por unidad, y al revés)."""
        nuevo = _MODO[texto_boton]
        if nuevo == self._modo_actual:
            return
        try:
            unidad = self.obtener() if self.caja.get().strip() else None
        except ValueError:
            unidad = None
        self._modo_actual = nuevo
        self._marcar(nuevo)
        if unidad is not None:
            self.poner(unidad, nuevo)
        else:
            self.revisar()
        if self._al_cambiar:
            self._al_cambiar(nuevo)

    def al_cambiar_modo(self, funcion):
        """funcion(modo) se llama cuando se aprieta Unidad o Docena."""
        self._al_cambiar = funcion

    def revisar(self):
        """Escribe debajo la otra cuenta y, si hace falta, un aviso."""
        try:
            texto = self.caja.get().strip()
            unidad = self.obtener() if texto else None
        except ValueError as error:
            self._ayuda.configure(text=str(error), text_color=e.COLOR_PELIGRO)
            self._ayuda.pack(fill="x", after=self.caja)
            return
        if not unidad:                       # vacío: no se muestra nada
            self._ayuda.configure(text="")
            self._ayuda.pack_forget()        # ni ocupa lugar
            return
        self._ayuda.pack(fill="x", after=self.caja)
        if self._modo_actual == inventario.POR_DOCENA:
            cuenta = f"= {moneda(unidad)} cada unidad"
        else:
            cuenta = f"= {moneda(inventario.mayor_por_docena(unidad))} la docena"
        avisos = []
        costo, precio = self._leer(self._costo), self._leer(self._unidad)
        if costo and unidad < costo - 0.004:
            avisos.append(f"Ojo: cada unidad queda por debajo del costo "
                          f"({moneda(costo)}).")
        if precio and unidad > precio + 0.004:
            avisos.append(f"Ojo: por mayor sale más caro que por unidad "
                          f"({moneda(precio)}).")
        self._ayuda.configure(text="\n".join([cuenta] + avisos),
                              text_color=e.COLOR_AVISO if avisos
                              else e.COLOR_PRIMARIO)

    @staticmethod
    def _leer(funcion):
        try:
            return funcion()
        except (ValueError, TypeError, ZeroDivisionError):
            return None
