"""Ventana «Nombres» de la pestaña Gastos (la puede abrir cualquier usuario).

Muestra la lista de nombres que se sugieren al anotar un gasto (conceptos por
categoría y personas) para mantenerla limpia:
- Agregar: un nombre nuevo.
- Quitar: deja de sugerirse (los gastos viejos no cambian).
- Unir: «Luis luma» pasa a ser «Luis Lumart»; los gastos viejos se muestran con
  el nombre bueno.
"""
import customtkinter as ctk

from app.interfaz import estilos as e
from app.interfaz.componentes import Campo, CampoLista, Tabla, boton, confirmar
from app.servicios import gastos

_COLUMNAS = [
    ("nombre", "Nombre", 220, "w", True),
    ("lista", "Lista", 170, "w"),
    ("usos", "Veces usado", 100, "e"),
]
_FILTROS = ("Todos", "Conceptos", "Personas")


def _lista_texto(n):
    return "Personas" if n["tipo"] == "persona" else f"Concepto · {n['categoria']}"


class _Pregunta(ctk.CTkToplevel):
    """Ventana pequeña: una lista desplegable y, si se pide, una caja de texto."""

    def __init__(self, padre, titulo, texto, lista, nombre, texto_boton, accion):
        """lista: (etiqueta, valores) o None. nombre: etiqueta de la caja de texto
        o None. accion(lista, nombre) levanta ValueError si algo está mal."""
        super().__init__(padre)
        self.resultado = False
        self._accion = accion
        self.title(titulo)
        self.resizable(False, False)
        self.configure(fg_color=e.COLOR_FONDO)
        cuerpo = ctk.CTkFrame(self)
        cuerpo.pack(fill="both", expand=True, padx=e.MARGEN, pady=e.MARGEN)
        ctk.CTkLabel(cuerpo, text=titulo, anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=18, pady=(16, 2))
        if texto:
            ctk.CTkLabel(cuerpo, text=texto, anchor="w", justify="left",
                         wraplength=360, text_color=e.COLOR_TEXTO_SUAVE
                         ).pack(fill="x", padx=18, pady=(0, 8))
        self._lista = self._nombre = None
        if lista:
            self._lista = CampoLista(cuerpo, lista[0], lista[1], ancho=360)
            self._lista.pack(fill="x", padx=18, pady=(0, 6))
            if lista[1]:
                self._lista.poner(lista[1][0])
        if nombre:
            self._nombre = Campo(cuerpo, nombre, ancho=360)
            self._nombre.pack(fill="x", padx=18, pady=(0, 6))
            self._nombre.al_enter(self._aceptar)
        self._error = ctk.CTkLabel(cuerpo, text="", anchor="w", justify="left",
                                   wraplength=360, text_color=e.COLOR_PELIGRO,
                                   font=ctk.CTkFont(weight="bold"))
        self._error.pack(fill="x", padx=18, pady=(2, 0))
        pie = ctk.CTkFrame(cuerpo, fg_color="transparent")
        pie.pack(fill="x", padx=18, pady=(8, 16))
        boton(pie, texto_boton, self._aceptar, "ok", ancho=150).pack(side="right")
        boton(pie, "Cancelar", self._cerrar, "secundario",
              ancho=100).pack(side="right", padx=(0, 8))
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.bind("<Escape>", lambda _ev: self._cerrar())
        self.update_idletasks()
        ancho, alto = self.winfo_reqwidth(), self.winfo_reqheight()
        raiz = padre.winfo_toplevel()
        x = raiz.winfo_rootx() + (raiz.winfo_width() - ancho) // 2
        y = raiz.winfo_rooty() + (raiz.winfo_height() - alto) // 2
        self.geometry(f"{ancho}x{alto}+{max(x, 0)}+{max(y, 0)}")
        self.transient(raiz)
        self.wait_visibility()
        self.grab_set()
        if self._nombre:
            self._nombre.caja.focus_set()
        elif self._lista:
            self._lista.caja.focus_set()

    def _aceptar(self):
        try:
            self._accion(self._lista.obtener() if self._lista else "",
                         self._nombre.caja.get() if self._nombre else "")
        except ValueError as error:
            self._error.configure(text=str(error))
            return
        self.resultado = True
        self._cerrar()

    def _cerrar(self):
        self.grab_release()
        self.destroy()


class VentanaNombres(ctk.CTkToplevel):
    def __init__(self, padre):
        super().__init__(padre)
        self.title("Nombres de gastos")
        self.configure(fg_color=e.COLOR_FONDO)
        self.geometry("640x520")
        self.minsize(560, 420)
        self._filtro = "Todos"
        self._nombres = []
        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True, padx=e.MARGEN, pady=e.MARGEN)
        ctk.CTkLabel(cuerpo, text="Nombres que se sugieren al anotar gastos",
                     anchor="w", font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x")
        ctk.CTkLabel(cuerpo, anchor="w", justify="left", wraplength=580,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="Quitar: deja de sugerirse. Unir: un nombre mal escrito "
                          "pasa a ser el bueno (los gastos ya anotados no se "
                          "tocan, pero se muestran con el nombre bueno)."
                     ).pack(fill="x", pady=(2, 8))
        self._error = ctk.CTkLabel(cuerpo, text="", anchor="w", wraplength=580,
                                   text_color=e.COLOR_PELIGRO,
                                   font=ctk.CTkFont(weight="bold"))
        filtros = ctk.CTkFrame(cuerpo, fg_color="transparent")
        filtros.pack(fill="x", pady=(0, 8))
        self._b_filtro = {}
        for f in _FILTROS:
            b = ctk.CTkButton(filtros, text=f, width=100, height=e.ALTO_CONTROL,
                              font=ctk.CTkFont(weight="bold"),
                              command=lambda x=f: self._elegir_filtro(x))
            b.pack(side="left", padx=(0, 8))
            self._b_filtro[f] = b
        boton(filtros, "Agregar…", self._agregar, "ok", ancho=110).pack(side="right")
        pie = ctk.CTkFrame(cuerpo, fg_color="transparent")
        pie.pack(side="bottom", fill="x", pady=(8, 0))
        self._error.pack(side="bottom", fill="x", pady=(6, 0))
        boton(pie, "Cerrar", self.destroy, "secundario", ancho=100).pack(side="right")
        self.b_quitar = boton(pie, "Quitar", self._quitar, "peligro", ancho=100)
        self.b_quitar.pack(side="left", padx=(0, 8))
        self.b_unir = boton(pie, "Unir con…", self._unir, "principal", ancho=120)
        self.b_unir.pack(side="left")
        self.tabla = Tabla(cuerpo, _COLUMNAS, alto=12)
        self.tabla.pack(fill="both", expand=True)
        self.tabla.al_elegir(lambda _i: self._botones("normal"))
        self._botones("disabled")
        self.bind("<Escape>", lambda _ev: self.destroy())
        self.transient(padre.winfo_toplevel())
        self.wait_visibility()
        self.grab_set()
        self.refrescar()

    def _botones(self, estado):
        self.b_quitar.configure(state=estado)
        self.b_unir.configure(state=estado)

    def _elegir_filtro(self, filtro):
        self._filtro = filtro
        self.refrescar()

    def refrescar(self):
        for clave, b in self._b_filtro.items():
            activo = clave == self._filtro
            b.configure(fg_color=e.COLOR_PRIMARIO if activo else e.COLOR_NEUTRO,
                        hover_color=e.COLOR_PRIMARIO_HOVER if activo else e.COLOR_NEUTRO_HOVER,
                        text_color="#FFFFFF" if activo else e.COLOR_TEXTO)
        todos = gastos.nombres_todos()
        self._nombres = [n for n in todos if self._filtro == "Todos"
                         or (self._filtro == "Personas") == (n["tipo"] == "persona")]
        self.tabla.cargar([(n["id"], (n["nombre"], _lista_texto(n), str(n["usos"])), "")
                           for n in self._nombres])
        self._botones("disabled")

    def _elegido(self):
        id_ = self.tabla.seleccionado()
        return next((n for n in self._nombres if str(n["id"]) == str(id_)), None)

    def _avisar(self, texto):
        self._error.configure(text=texto)

    def _agregar(self):
        listas = ["Personas"] + [f"Concepto · {c}" for c in gastos.CATEGORIAS]

        def accion(lista, nombre):
            if lista == "Personas":
                gastos.agregar_nombre("persona", nombre)
            elif lista.startswith("Concepto · "):
                gastos.agregar_nombre("concepto", nombre, lista[len("Concepto · "):])
            else:
                raise ValueError("Lista: elige una de la lista desplegable.")
        pregunta = _Pregunta(self, "Agregar un nombre", "", ("Lista", listas),
                             "Nombre", "Agregar", accion)
        self.wait_window(pregunta)
        if pregunta.resultado:
            self._avisar("")
            self.refrescar()

    def _quitar(self):
        n = self._elegido()
        if n is None:
            return
        if confirmar(self, "Quitar nombre",
                     f"«{n['nombre']}» dejará de sugerirse. Los gastos ya anotados "
                     "no cambian.", texto_si="Quitar", peligro=True):
            try:
                gastos.quitar_nombre(n["id"])
            except ValueError as error:
                self._avisar(str(error))
            self.refrescar()

    def _unir(self):
        n = self._elegido()
        if n is None:
            return
        otros = {o["nombre"]: o["id"] for o in self._nombres
                 if o["id"] != n["id"] and o["tipo"] == n["tipo"]
                 and o["categoria"] == n["categoria"]}
        if not otros:
            self._avisar("No hay otro nombre en esa lista para unir.")
            return

        def accion(lista, _nombre):
            if lista not in otros:
                raise ValueError("Elige un nombre de la lista desplegable.")
            gastos.unir_nombres(n["id"], otros[lista])
        pregunta = _Pregunta(
            self, "Unir nombres",
            f"«{n['nombre']}» pasa a ser el nombre que elijas. Los gastos ya "
            "anotados se mostrarán con ese nombre.",
            ("El nombre bueno es", list(otros)), None, "Unir", accion)
        self.wait_window(pregunta)
        if pregunta.resultado:
            self._avisar("")
            self.refrescar()