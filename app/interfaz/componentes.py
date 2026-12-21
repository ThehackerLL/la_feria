"""Piezas visuales reutilizables: botones, campos, tablas, alertas y ventanas.

Todas las pantallas usan estas piezas, así se ven iguales en todo el programa.
"""
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

from app.interfaz import estilos as e, iconos
from app.servicios import escala as tamano

# ------------------------------------------------------------------ botones
_TIPOS_BOTON = {
    "principal": (e.COLOR_PRIMARIO, e.COLOR_PRIMARIO_HOVER, "#FFFFFF"),
    "ok": (e.COLOR_OK, e.COLOR_OK_HOVER, "#FFFFFF"),
    "peligro": (e.COLOR_PELIGRO, e.COLOR_PELIGRO_HOVER, "#FFFFFF"),
    "secundario": (e.COLOR_NEUTRO, e.COLOR_NEUTRO_HOVER, e.COLOR_TEXTO),
}


def boton(padre, texto, comando=None, tipo="principal", ancho=120):
    """Botón estándar. tipo: principal, ok, peligro o secundario."""
    fondo, hover, texto_color = _TIPOS_BOTON[tipo]
    b = ctk.CTkButton(padre, text=texto, command=comando, width=ancho,
                      height=e.ALTO_CONTROL, fg_color=fondo,
                      hover_color=hover, text_color=texto_color,
                      font=ctk.CTkFont(weight="bold"))
    # Icono a la izquierda según lo que dice el botón (ver iconos.ACCIONES),
    # del mismo color que su texto.
    return iconos.por_texto(b, texto, texto_color)


# ------------------------------------------------------------------ campos
def _etiqueta(padre, texto):
    return ctk.CTkLabel(padre, text=texto, anchor="w",
                        text_color=e.COLOR_TEXTO_SUAVE,
                        font=ctk.CTkFont(size=e.TAM_PEQUENO))


class Campo(ctk.CTkFrame):
    """Caja de texto con su etiqueta arriba."""

    def __init__(self, padre, etiqueta, ancho=200, ayuda=""):
        super().__init__(padre, fg_color="transparent")
        self.etiqueta = _etiqueta(self, etiqueta)
        self.etiqueta.pack(fill="x")
        self.caja = ctk.CTkEntry(self, width=ancho, height=e.ALTO_CONTROL,
                                 placeholder_text=ayuda)
        self.caja.pack(fill="x", pady=(2, 0))

    def poner_etiqueta(self, texto):
        """Cambia el texto de arriba (p. ej. al cambiar el modo de búsqueda)."""
        self.etiqueta.configure(text=texto)

    def poner_ayuda(self, texto):
        """Cambia el texto gris de adentro, el que se ve con la caja vacía.

        Solo si de verdad cambia. CustomTkinter, al cambiarle la ayuda a una
        caja vacía, ESCRIBE ese texto adentro como si alguien lo hubiera
        tecleado: la caja muestra «Código, nombre o categoría», lo que se
        escriba después se le pega detrás y el programa lee la caja vacía.
        Como esto se llama cada vez que se refresca la pantalla (y eso pasa
        con cada tecla), rompía la búsqueda apenas se borraba lo escrito.
        """
        if self.caja.cget("placeholder_text") == texto:
            return
        self.caja.configure(placeholder_text=texto)

    def obtener(self):
        return self.caja.get().strip()

    def poner(self, texto):
        self.caja.delete(0, "end")
        self.caja.insert(0, "" if texto is None else str(texto))

    def limpiar(self):
        self.poner("")

    def foco(self):
        self.caja.focus_set()

    def al_escribir(self, funcion):
        """Llama a funcion() cada vez que se suelta una tecla."""
        self.caja.bind("<KeyRelease>", lambda _ev: funcion())

    def al_enter(self, funcion):
        self.caja.bind("<Return>", lambda _ev: funcion())

    def desactivar(self, desactivado=True):
        self.caja.configure(state="disabled" if desactivado else "normal")


class CampoLista(ctk.CTkFrame):
    """Lista desplegable que también deja escribir, con su etiqueta."""

    def __init__(self, padre, etiqueta, valores=(), ancho=200):
        super().__init__(padre, fg_color="transparent")
        _etiqueta(self, etiqueta).pack(fill="x")
        self.caja = ctk.CTkComboBox(self, values=list(valores) or [""],
                                    width=ancho, height=e.ALTO_CONTROL)
        self.caja.set("")
        self.caja.pack(fill="x", pady=(2, 0))

    def poner_etiqueta(self, texto):
        """Cambia el texto de arriba (p. ej. al cambiar el modo de búsqueda)."""
        self.etiqueta.configure(text=texto)

    def poner_ayuda(self, texto):
        """Cambia el texto gris de adentro, el que se ve con la caja vacía.

        Solo si de verdad cambia. CustomTkinter, al cambiarle la ayuda a una
        caja vacía, ESCRIBE ese texto adentro como si alguien lo hubiera
        tecleado: la caja muestra «Código, nombre o categoría», lo que se
        escriba después se le pega detrás y el programa lee la caja vacía.
        Como esto se llama cada vez que se refresca la pantalla (y eso pasa
        con cada tecla), rompía la búsqueda apenas se borraba lo escrito.
        """
        if self.caja.cget("placeholder_text") == texto:
            return
        self.caja.configure(placeholder_text=texto)

    def obtener(self):
        return self.caja.get().strip()

    def poner(self, texto):
        self.caja.set("" if texto is None else str(texto))

    def limpiar(self):
        self.caja.set("")

    def cambiar_valores(self, valores):
        self.caja.configure(values=list(valores) or [""])


# ---------------------------------------------------------------- tarjetas
class TarjetaResumen(ctk.CTkFrame):
    """Cifra grande con su título, para los resúmenes de arriba.

    A la izquierda lleva su icono en un cuadrito celeste (el icono se busca por
    el título en interfaz/iconos.py; `icono` permite elegir otro)."""

    def __init__(self, padre, titulo, valor="0", icono=None):
        super().__init__(padre, border_width=1, border_color=e.COLOR_BORDE)
        imagen = iconos.icono(icono or titulo, e.COLOR_PRIMARIO, tamano=20)
        if imagen is not None:
            insignia = ctk.CTkFrame(self, width=40, height=40, corner_radius=8,
                                    fg_color=e.COLOR_PRIMARIO_SUAVE)
            insignia.pack(side="left", padx=(12, 0), pady=10)
            insignia.pack_propagate(False)
            ctk.CTkLabel(insignia, text="", image=imagen).pack(expand=True)
        textos = ctk.CTkFrame(self, fg_color="transparent")
        # Margen a la derecha: así no tapa el borde redondeado de la tarjeta.
        textos.pack(side="left", fill="x", expand=True, padx=(0, 4), pady=3)
        ctk.CTkLabel(textos, text=titulo, anchor="w", height=18,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     font=ctk.CTkFont(size=e.TAM_PEQUENO)
                     ).pack(fill="x", padx=12, pady=(9, 0))
        self._valor = ctk.CTkLabel(textos, text=valor, anchor="w",
                                   font=ctk.CTkFont(size=e.TAM_CIFRA,
                                                    weight="bold"))
        self._valor.pack(fill="x", padx=12, pady=(0, 7))

    def actualizar(self, valor, color=None):
        self._valor.configure(text=valor, text_color=color or e.COLOR_TEXTO)


# ----------------------------------------------------- marco con desplazamiento
class MarcoDesplazable(ctk.CTkScrollableFrame):
    """Marco que se puede bajar con la rueda del mouse. Su barra aparece SOLO
    si el contenido no entra (ventana chica); si entra, no se ve."""

    def __init__(self, padre, **opciones):
        super().__init__(padre, **opciones)
        for parte in (self, self._parent_canvas):
            parte.bind("<Configure>", lambda _ev: self._revisar_barra(), add="+")
        self.after_idle(self._revisar_barra)

    def _revisar_barra(self):
        try:
            barra, lienzo = self._scrollbar, self._parent_canvas
        except AttributeError:
            return
        if self.winfo_reqheight() <= lienzo.winfo_height():
            if barra.winfo_ismapped():
                barra.grid_remove()
            lienzo.yview_moveto(0)
        elif not barra.winfo_ismapped():
            barra.grid()


# ------------------------------------------------------------------ tabla
class Tabla(ctk.CTkFrame):
    """Tabla con barra de desplazamiento.

    columnas: lista de (id, título, ancho, alineación[, elástica]).
    alineación: "w" (izquierda), "center" o "e" (derecha, para cifras).
    elástica=True en UNA columna (la de texto largo): es la que se estira
    cuando la ventana crece. Los anchos se ajustan solos al escalado de
    pantalla de Windows.
    scroll_x=True añade una barra horizontal que aparece sola cuando las
    columnas no caben (pantallas chicas).
    """

    def __init__(self, padre, columnas, alto=10, scroll_x=False):
        super().__init__(padre, border_width=1, border_color=e.COLOR_BORDE)
        e.configurar_tabla()
        ids = [c[0] for c in columnas]
        self.arbol = ttk.Treeview(self, style="Feria.Treeview", columns=ids,
                                  show="headings", height=alto,
                                  selectmode="browse")
        escala = self.winfo_fpixels("1i") / 96 * tamano.factor()   # 1.0 = 100 %, 1.25 = 125 %
        for id_, titulo, ancho, alineacion, *extra in columnas:
            px = int(ancho * escala)
            self.arbol.heading(id_, text=titulo,
                               anchor="w" if alineacion == "w" else alineacion)
            self.arbol.column(id_, width=px, minwidth=px, anchor=alineacion,
                              stretch=bool(extra and extra[0]))
        barra = ctk.CTkScrollbar(self, command=self.arbol.yview)
        self.arbol.configure(yscrollcommand=barra.set)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.arbol.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=2)
        barra.grid(row=0, column=1, sticky="ns", padx=(0, 2), pady=2)
        if scroll_x:
            self._barra_x = ctk.CTkScrollbar(self, orientation="horizontal",
                                             command=self.arbol.xview)
            self.arbol.configure(xscrollcommand=self._mover_x)
            self._barra_x.grid(row=1, column=0, sticky="ew", padx=2, pady=(0, 2))
            self._barra_x.grid_remove()          # aparece solo si hace falta
        # colores de estado para las filas
        self.arbol.tag_configure("aviso", background=e.COLOR_AVISO_FONDO,
                                 foreground=e.COLOR_AVISO)
        self.arbol.tag_configure("peligro", background=e.COLOR_PELIGRO_FONDO,
                                 foreground=e.COLOR_PELIGRO)
        self.arbol.tag_configure("bueno", background=e.COLOR_OK_FONDO,
                                 foreground=e.COLOR_OK)

    def solo_sus_filas(self):
        """La barra de desplazamiento pide 200 px de alto: se acorta para que
        una tabla corta mida solo sus filas (útil en paneles angostos)."""
        for hijo in self.winfo_children():
            if (isinstance(hijo, ctk.CTkScrollbar)
                    and hijo.cget("orientation") == "vertical"):
                hijo.configure(height=60)     # la horizontal no se toca
        return self

    def _mover_x(self, inicio, fin):
        """Muestra la barra horizontal solo cuando hay columnas fuera de vista."""
        if float(inicio) <= 0 and float(fin) >= 1:
            self._barra_x.grid_remove()
        else:
            self._barra_x.grid()
            self._barra_x.set(inicio, fin)

    def vaciar(self):
        self.arbol.delete(*self.arbol.get_children())

    def cargar(self, filas):
        """filas: lista de (id, valores, estado). estado: '', 'aviso' o 'peligro'."""
        self.vaciar()
        for id_, valores, estado in filas:
            self.arbol.insert("", "end", iid=str(id_), values=valores,
                              tags=(estado,) if estado else ())

    def seleccionado(self):
        """Id de la fila elegida, o None."""
        elegido = self.arbol.selection()
        return elegido[0] if elegido else None

    def al_elegir(self, funcion):
        """Llama a funcion(id) cuando el usuario elige una fila."""
        def _evento(_ev):
            id_ = self.seleccionado()
            if id_ is not None:
                funcion(id_)
        self.arbol.bind("<<TreeviewSelect>>", _evento)

    def al_doble_clic(self, funcion):
        def _evento(_ev):
            id_ = self.seleccionado()
            if id_ is not None:
                funcion(id_)
        self.arbol.bind("<Double-1>", _evento)

    def quitar_seleccion(self):
        self.arbol.selection_remove(self.arbol.selection())


# ------------------------------------------------------------------ alerta
_TIPOS_ALERTA = {
    "error": (e.COLOR_PELIGRO_FONDO, e.COLOR_PELIGRO),
    "aviso": (e.COLOR_AVISO_FONDO, e.COLOR_AVISO),
    "ok": (e.COLOR_OK_FONDO, e.COLOR_OK),
}


SEGUNDOS_ALERTA = {"ok": 2.5, "error": 4}   # cuánto se ve cada mensaje
ANCHO_AVISO = 440                            # el aviso flotante (arriba a la derecha)
_MARCO_AVISO = 84    # lo que ocupan el icono, la ✕ y sus márgenes dentro del aviso
_ICONO_ALERTA = {"error": "Aviso error", "aviso": "Aviso atención", "ok": "Aviso ok"}


# Lo que el aviso flotante nunca debe tapar (en pestañas sin tarjetas arriba)
_INTERACTIVOS = (ctk.CTkButton, ctk.CTkEntry, ctk.CTkOptionMenu, ctk.CTkComboBox,
                 ctk.CTkCheckBox, ctk.CTkSegmentedButton, ctk.CTkTextbox,
                 ttk.Treeview)


def _interactivos(widget, salvo):
    """Botones, casillas y listas que hay dentro de `widget` (sin entrar en ellos)."""
    for hijo in widget.winfo_children():
        if hijo is salvo:
            continue
        if isinstance(hijo, _INTERACTIVOS):
            yield hijo
        else:
            yield from _interactivos(hijo, salvo)


def _fila_de_tarjetas(zona):
    """La fila de tarjetas de arriba de la pestaña que se ve, o None si esa
    pestaña no empieza con tarjetas (el aviso se alinea con ella)."""
    for pantalla in zona.pack_slaves():
        hijos = pantalla.pack_slaves()
        if not hijos:
            continue
        fila = hijos[0]
        if type(fila).__name__ == "FranjaIndicadores" or any(
                isinstance(c, TarjetaResumen) for c in fila.winfo_children()):
            return fila
    return None


class Alerta(ctk.CTkFrame):
    """Mensaje para el usuario (verde = bien, amarillo = atención, rojo = error).

    En la ventana principal es un AVISO FLOTANTE arriba a la derecha, encima
    de las tarjetas y del mismo alto que ellas: no empuja nada, así los botones
    de abajo se ven siempre aunque la ventana sea chica. Se quita solo (ver
    SEGUNDOS_ALERTA), con la ✕ o haciéndole clic, y se esconde si se cambia de
    pestaña. En los diálogos es una franja dentro del diálogo, como siempre.

    Se coloca UNA vez con pack(fill="x") (o grid) donde iría la franja;
    mientras no hay mensaje no ocupa espacio.
    """

    def __init__(self, padre):
        super().__init__(padre, height=0, fg_color="transparent")
        # La franja de los diálogos
        self._banda = ctk.CTkFrame(self, corner_radius=e.RADIO)
        self._texto = ctk.CTkLabel(self._banda, text="", anchor="w",
                                   justify="left", wraplength=700,
                                   font=ctk.CTkFont(weight="bold"))
        self._texto.pack(fill="x", padx=14, pady=8)
        self._pendiente = None
        self._vigia = None
        self._flotante = None        # el aviso flotante (se crea la 1.ª vez)
        self._iconos = {}

    # ------------------------------------------------------------- uso
    def mostrar(self, mensaje, tipo="error", segundos=None):
        """Muestra el mensaje. Se oculta solo: los de éxito a los 2.5 s y los
        de error a los 4 s. `segundos` cambia ese tiempo."""
        fondo, color = _TIPOS_ALERTA[tipo]
        self._cancelar()
        zona = getattr(self.winfo_toplevel(), "zona_avisos", None)
        if zona is not None:
            self._mostrar_flotante(zona, mensaje, tipo, fondo, color)
        else:
            self._banda.configure(fg_color=fondo)
            self._texto.configure(text=mensaje, text_color=color)
            self._banda.pack(fill="x", pady=(0, e.ESPACIO))
        if segundos is None:
            segundos = SEGUNDOS_ALERTA.get(tipo)
        if segundos:
            self._pendiente = self.after(int(segundos * 1000), self.ocultar)

    def ocultar(self):
        self._cancelar()
        if self._flotante is not None:
            self._flotante.place_forget()
        self._banda.pack_forget()
        self.configure(height=0)   # Tk no encoge solo el contenedor

    # ------------------------------------------------------------- flotante
    def _cancelar(self):
        for tarea in (self._pendiente, self._vigia):
            if tarea:
                self.after_cancel(tarea)
        self._pendiente = self._vigia = None

    def _crear_flotante(self, zona):
        f = ctk.CTkFrame(zona, width=ANCHO_AVISO, corner_radius=e.RADIO,
                         border_width=1)
        # Relleno invisible: le da al aviso el alto de las tarjetas
        self._relleno = tk.Frame(f, width=1, height=1, highlightthickness=0)
        self._relleno.pack(side="left", padx=(1, 0), pady=1)
        self._f_icono = ctk.CTkLabel(f, text="", width=24)
        self._f_icono.pack(side="left", padx=(12, 8))
        self._f_cerrar = ctk.CTkLabel(f, text="✕", width=24, cursor="hand2",
                                      font=ctk.CTkFont(weight="bold"))
        self._f_cerrar.pack(side="right", padx=(4, 10))
        self._f_texto = ctk.CTkLabel(f, text="", anchor="w", justify="left",
                                     wraplength=ANCHO_AVISO - 92,
                                     font=ctk.CTkFont(weight="bold"))
        self._f_texto.pack(side="left", fill="x", expand=True, pady=10)
        for parte in (f, self._f_icono, self._f_texto, self._f_cerrar):
            parte.bind("<Button-1>", lambda _ev: self.ocultar())   # clic = cerrar
        self._flotante = f

    def _mostrar_flotante(self, zona, mensaje, tipo, fondo, color):
        if self._flotante is None:
            self._crear_flotante(zona)
        if tipo not in self._iconos:
            self._iconos[tipo] = iconos.icono(_ICONO_ALERTA[tipo], color, tamano=20)
        f = self._flotante
        f.configure(fg_color=fondo, border_color=color)
        self._f_icono.configure(fg_color=fondo, image=self._iconos[tipo])
        self._f_texto.configure(fg_color=fondo, text=mensaje, text_color=color)
        self._f_cerrar.configure(fg_color=fondo, text_color=color)
        escala = f._get_widget_scaling()
        fila = _fila_de_tarjetas(zona)
        if fila is not None:
            # Encima de tarjetas ENTERAS (la última o las dos últimas): mismo
            # alto que ellas y el borde izquierdo en el borde de una tarjeta,
            # así nunca deja una cifra cortada a la mitad.
            tarjetas = sorted((t for t in fila.winfo_children() if t.winfo_ismapped()),
                              key=lambda t: t.winfo_rootx())
            derecha = fila.winfo_rootx() + fila.winfo_width()
            natural = min(self._f_texto.cget("font").measure(mensaje) + _MARCO_AVISO,
                          ANCHO_AVISO)
            izquierda = derecha
            for tarjeta in reversed(tarjetas):
                izquierda = tarjeta.winfo_rootx()
                if (derecha - izquierda) / escala >= natural - 40:
                    break
            texto = (derecha - izquierda) / escala - _MARCO_AVISO
            self._f_texto.configure(width=texto, wraplength=texto)
            alto = fila.winfo_height()
            # Margen de arriba y abajo: 10, o menos si el texto es largo, para
            # que el aviso no se pase del alto de las tarjetas.
            self._f_texto.update_idletasks()
            libre = (alto - 2 - self._f_texto.winfo_reqheight()) / 2 / escala
            self._f_texto.pack_configure(pady=max(2, min(10, libre)))
            y = fila.winfo_rooty() - zona.winfo_rooty()
        else:
            # Sin tarjetas: bajito (alto de un botón) y sin tapar botones.
            self._f_texto.configure(width=0, wraplength=ANCHO_AVISO - _MARCO_AVISO - 8)
            self._f_texto.pack_configure(pady=5)
            alto = round(e.ALTO_CONTROL * escala)
            y = 0
        self._relleno.configure(height=max(alto - 2, 1), bg=fondo)
        f.place(relx=1.0, x=0, y=y / escala, anchor="ne")
        f.lift()
        if fila is None:
            self._apartar(zona, y, escala)
        self._vigia = self.after(200, self._vigilar)

    def _apartar(self, zona, y, escala):
        """Si el aviso cae encima de un botón, casilla o lista: primero lo
        corre a la izquierda, en la misma fila (si hay lugar libre); si no,
        lo baja hasta que quede libre."""
        f = self._flotante
        pantalla = next(iter(zona.pack_slaves()), None)
        if pantalla is None:
            return
        f.update_idletasks()
        ancho, alto = f.winfo_reqwidth(), f.winfo_reqheight()
        izquierda, arriba = zona.winfo_rootx(), zona.winfo_rooty()
        derecha = izquierda + zona.winfo_width()
        espacio = round(6 * escala)

        def choques(x0, y0):
            return [w for w in _interactivos(pantalla, f) if w.winfo_viewable()
                    and w.winfo_rootx() < x0 + ancho
                    and w.winfo_rootx() + w.winfo_width() > x0
                    and w.winfo_rooty() < y0 + alto
                    and w.winfo_rooty() + w.winfo_height() > y0]

        estorban = choques(derecha - ancho, arriba + y)
        if not estorban:
            return
        # 1) A la izquierda de lo que estorba, en la misma fila
        borde = min(w.winfo_rootx() for w in estorban) - espacio
        if borde - ancho >= izquierda and not choques(borde - ancho, arriba + y):
            f.place(relx=1.0, x=-(derecha - borde) / escala, y=y / escala,
                    anchor="ne")
            return
        # 2) Más abajo, pegado a la derecha
        for _ in range(5):
            y = max(w.winfo_rooty() + w.winfo_height() for w in estorban) - arriba + espacio
            f.place(relx=1.0, x=0, y=y / escala, anchor="ne")
            estorban = choques(derecha - ancho, arriba + y)
            if not estorban:
                return

    def _vigilar(self):
        """Si se cambió de pestaña (la pantalla ya no se ve), se esconde."""
        self._vigia = None
        try:
            visible = self.master.winfo_viewable()
        except tk.TclError:
            return
        if not visible:
            self.ocultar()
        else:
            self._vigia = self.after(200, self._vigilar)


# ---------------------------------------------------------------- ventanas
class _Dialogo(ctk.CTkToplevel):
    """Ventana modal centrada sobre la ventana que la abre."""

    def __init__(self, padre, titulo, mensaje, botones):
        """botones: lista de (texto, tipo, resultado)."""
        super().__init__(padre)
        self.resultado = False
        self.title(titulo)
        self.resizable(False, False)
        self.configure(fg_color=e.COLOR_FONDO)
        cuerpo = ctk.CTkFrame(self)
        cuerpo.pack(fill="both", expand=True, padx=e.MARGEN, pady=e.MARGEN)
        ctk.CTkLabel(cuerpo, text=titulo, anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=18, pady=(16, 4))
        ctk.CTkLabel(cuerpo, text=mensaje, anchor="w", justify="left",
                     wraplength=380, text_color=e.COLOR_TEXTO_SUAVE
                     ).pack(fill="x", padx=18, pady=(0, 14))
        fila = ctk.CTkFrame(cuerpo, fg_color="transparent")
        fila.pack(fill="x", padx=18, pady=(0, 16))
        for texto, tipo, resultado in reversed(botones):
            boton(fila, texto, lambda r=resultado: self._cerrar(r),
                  tipo=tipo, ancho=110).pack(side="right", padx=(8, 0))
        self.protocol("WM_DELETE_WINDOW", lambda: self._cerrar(False))
        self.bind("<Escape>", lambda _ev: self._cerrar(False))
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

    def _cerrar(self, resultado):
        self.resultado = resultado
        self.grab_release()
        self.destroy()


def aviso(padre, titulo, mensaje):
    """Ventana con un mensaje y un botón Aceptar."""
    dialogo = _Dialogo(padre, titulo, mensaje, [("Aceptar", "principal", True)])
    padre.wait_window(dialogo)


def confirmar(padre, titulo, mensaje, texto_si="Aceptar", peligro=False):
    """Pregunta Sí/No. Devuelve True si el usuario confirma."""
    dialogo = _Dialogo(padre, titulo, mensaje, [
        ("Cancelar", "secundario", False),
        (texto_si, "peligro" if peligro else "principal", True)])
    padre.wait_window(dialogo)
    return dialogo.resultado