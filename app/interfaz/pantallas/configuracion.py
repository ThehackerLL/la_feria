"""Pantalla Configuración: usuarios y contraseñas, respaldos y carpeta de los Excel.

El programa respalda solo (al abrir si pasó un día, y al cerrar si hubo
cambios). Aquí se puede respaldar a mano, ver los respaldos guardados,
elegir una carpeta para una copia extra (Google Drive, USB) y restaurar.
También se elige la carpeta (p. ej. de Google Drive) donde se copia cada Excel
de reportes, para verlo desde el celular.
Datos de la tienda: el nombre que se ve en el programa y en los Excel (cambiarlo
pide la clave de administración).
Pestañas visibles: se pueden ocultar Crédito, Proveedores, Envíos y Clientes en
esta PC (solo visual; pide la clave de administración).
Usuarios y contraseñas: crear y quitar usuarios y cambiar contraseñas (casi todo
pide la clave de administración).
Cada cambio hecho aquí queda anotado en Huella digital → Seguridad.
Zona oculta (Ctrl+Mayús+S y la clave de recuperación): claves de las pestañas,
pestañas visibles, respaldos y la carpeta de los Excel.
"""
import os
from datetime import date, datetime
from tkinter import filedialog

import customtkinter as ctk

from app import config
from app.interfaz import estilos as e
from app.interfaz.clave_dueno import DialogoClaveDueno
from app.interfaz.componentes import Alerta, Tabla, aviso, boton, confirmar
from app.interfaz.dialogo_formulario import pedir_formulario
from app.servicios import (accesos, escala, inventario, pestanas, respaldos,
                           seguridad, tienda)

_NINGUNA = "Sin clave (entra cualquiera)"
_ADMIN = "Clave de administración"
_STOCK = "Clave de stock"
_PROPIA = "Clave propia de la pestaña"
_OPCIONES = (_NINGUNA, _ADMIN, _STOCK, _PROPIA)
_ROL_TEXTO = {_NINGUNA: "", _ADMIN: seguridad.ROL_ADMIN, _STOCK: seguridad.ROL_STOCK}
_TEXTO_ROL = {seguridad.ROL_ADMIN: _ADMIN, seguridad.ROL_STOCK: _STOCK}

COLUMNAS = [
    ("fecha", "Fecha y hora", 190, "w"),
    ("tipo", "Tipo", 170, "w", True),
    ("tamano", "Tamaño", 100, "e"),
]
DIAS_AVISO = 3        # más de estos días sin respaldo se ve en ámbar


def _fecha_texto(dt):
    hoy = date.today()
    if dt.date() == hoy:
        return f"hoy a las {dt:%H:%M}"
    if (hoy - dt.date()).days == 1:
        return f"ayer a las {dt:%H:%M}"
    return f"{dt:%d/%m/%Y} a las {dt:%H:%M}"


def _tamano_texto(bytes_):
    return (f"{bytes_ / 1024:.0f} KB" if bytes_ < 1024 * 1024
            else f"{bytes_ / 1024 / 1024:.1f} MB")


class PantallaConfiguracion(ctk.CTkFrame):
    def __init__(self, padre):
        super().__init__(padre, fg_color="transparent")
        self._lista = []           # respaldos que se ven en la tabla
        self.alerta = Alerta(self)
        self.alerta.pack(fill="x")
        # Con scroll: en ventanas bajas todas las secciones siguen alcanzables.
        self._cuerpo = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self._cuerpo.pack(fill="both", expand=True)
        # «Pestañas visibles» y «Respaldos» no se ven: están en una zona oculta
        # que solo abre el dueño con Ctrl+Mayús+S (pide la clave de recuperación).
        self._zona = ctk.CTkFrame(self._cuerpo, fg_color="transparent")
        self._crear_tienda()
        self._crear_busqueda()
        self._crear_tamano()
        self._crear_usuarios()
        self._crear_zona_oculta()
        raiz = self.winfo_toplevel()
        for atajo in ("<Control-Shift-S>", "<Control-Shift-s>"):
            raiz.bind(atajo, self._atajo_zona, add="+")

    # --------------------------------------------------------------- armado
    def _crear_tienda(self):
        panel = ctk.CTkFrame(self._cuerpo, border_width=1,
                             border_color=e.COLOR_BORDE)
        panel.pack(fill="x", pady=(0, e.ESPACIO))
        panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(panel, text="Datos de la tienda", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).grid(row=0, column=0, columnspan=2, sticky="ew",
                            padx=16, pady=(14, 2))
        ctk.CTkLabel(panel, anchor="w", justify="left", wraplength=760,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="El nombre se ve arriba en el programa, en la ventana "
                          "de ingreso y en los Excel. Los tres salen en la nota "
                          "de venta que se lleva el cliente."
                     ).grid(row=1, column=0, columnspan=2, sticky="ew",
                            padx=16, pady=(0, 8))
        self._nombre_tienda = ctk.CTkLabel(
            panel, text="", anchor="w", font=ctk.CTkFont(weight="bold"))
        self._nombre_tienda.grid(row=2, column=0, sticky="ew", padx=16)
        self._datos_tienda = ctk.CTkLabel(
            panel, text="", anchor="w", justify="left",
            text_color=e.COLOR_TEXTO_SUAVE)
        self._datos_tienda.grid(row=3, column=0, sticky="ew", padx=16,
                                pady=(2, 16))
        boton(panel, "Cambiar datos", self._cambiar_nombre_tienda,
              "secundario", ancho=160).grid(row=2, column=1, rowspan=2,
                                            padx=(8, 16), pady=(0, 16))

    # ------------------------------------------------------------ zona oculta
    def _crear_zona_oculta(self):
        ctk.CTkLabel(self._zona, anchor="w", text_color=e.COLOR_TEXTO_SUAVE,
                     text="Zona del dueño. Se cierra sola al salir de "
                          "Configuración, o con Ctrl+Mayús+S."
                     ).pack(fill="x", pady=(0, e.ESPACIO))
        self._crear_claves()
        self._crear_pestanas()
        self._crear_respaldos()
        self._crear_excel()

    def _cerrar_zona(self):
        self._zona.pack_forget()
        self._subir()

    def _subir(self):
        """Vuelve al inicio de la pantalla (si no, al achicarse el contenido
        queda el área en blanco por estar desplazada hacia abajo)."""
        try:
            self.update_idletasks()
            self._cuerpo._parent_canvas.yview_moveto(0.0)
        except Exception:
            pass

    def _atajo_zona(self, _evento=None):
        """Ctrl+Mayús+S: abre o cierra la zona oculta (solo con Configuración a
        la vista; para abrirla hace falta la clave de recuperación)."""
        if not self.winfo_ismapped():
            return
        if self._zona.winfo_ismapped():
            self._cerrar_zona()
            return
        dialogo = DialogoClaveDueno(
            self, titulo="Zona oculta de Configuración",
            texto="Escribe la clave de recuperación del dueño.",
            texto_boton="Abrir", accion=seguridad.comprobar_clave_recuperacion,
            encabezado="Clave de recuperación", etiqueta="Clave de recuperación")
        self.wait_window(dialogo)
        if not dialogo.resultado:
            return
        self._zona.pack(fill="x", pady=(e.ESPACIO, 0))
        self.update_idletasks()
        try:
            self._cuerpo._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass

    # ------------------------------------------------------- pestañas visibles
    def _crear_pestanas(self):
        panel = ctk.CTkFrame(self._zona, border_width=1,
                             border_color=e.COLOR_BORDE)
        panel.pack(fill="x", pady=(0, e.ESPACIO))
        ctk.CTkLabel(panel, text="Pestañas visibles en esta PC", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=16, pady=(14, 2))
        ctk.CTkLabel(panel, anchor="w", justify="left", wraplength=760,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="Quita de la barra las pestañas que esta computadora no "
                          "usa. Solo se ocultan: no se borra nada y el resto del "
                          "programa sigue igual. Ventas y Configuración siempre "
                          "se ven. Cambiar esto pide la clave de administración."
                     ).pack(fill="x", padx=16, pady=(0, 8))
        fila = ctk.CTkFrame(panel, fg_color="transparent")
        fila.pack(fill="x", padx=16, pady=(0, 16))
        self._casillas = {}
        for nombre in pestanas.OCULTABLES:
            casilla = ctk.CTkCheckBox(
                fila, text=nombre,
                command=lambda n=nombre: self._cambiar_pestana(n))
            casilla.pack(side="left", padx=(0, 24))
            self._casillas[nombre] = casilla

    # ---------------------------------------------------- claves de las pestañas
    def _crear_claves(self):
        panel = ctk.CTkFrame(self._zona, border_width=1,
                             border_color=e.COLOR_BORDE)
        panel.pack(fill="x", pady=(0, e.ESPACIO))
        panel.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(panel, text="Claves de las pestañas", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).grid(row=0, column=0, columnspan=3, sticky="ew",
                            padx=16, pady=(14, 2))
        ctk.CTkLabel(panel, anchor="w", justify="left", wraplength=760,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="Elige qué clave abre cada pestaña. «Propia» es una "
                          f"clave solo de esa pestaña, que creas aquí mismo "
                          f"(hasta {seguridad.MAX_PROPIAS}). Cada cambio pide "
                          "la clave de administración. Ventas no entra en la "
                          "lista: ahí se entra con el usuario."
                     ).grid(row=1, column=0, columnspan=3, sticky="ew",
                            padx=16, pady=(0, 8))
        self._menus_claves, self._b_propia = {}, {}
        for i, nombre in enumerate(pestanas.CON_CLAVE, start=2):
            ctk.CTkLabel(panel, text=nombre, anchor="w", width=170
                         ).grid(row=i, column=0, sticky="w", padx=(16, 8), pady=3)
            menu = ctk.CTkOptionMenu(
                panel, width=210, height=e.ALTO_CONTROL, values=list(_OPCIONES),
                command=lambda v, n=nombre: self._elegir_clave(n, v))
            menu.grid(row=i, column=1, sticky="w", pady=3)
            b = boton(panel, "Cambiar su clave",
                      lambda n=nombre: self._cambiar_propia(n),
                      "secundario", ancho=170)
            b.grid(row=i, column=2, sticky="e", padx=(8, 16), pady=3)
            self._menus_claves[nombre], self._b_propia[nombre] = menu, b
        ctk.CTkFrame(panel, height=10, fg_color="transparent").grid(
            row=len(pestanas.CON_CLAVE) + 2, column=0)

    def _cargar_claves(self):
        for nombre, menu in self._menus_claves.items():
            rol = pestanas.rol_de(nombre)
            propia = seguridad.es_propia(rol or "")
            menu.set(_TEXTO_ROL.get(rol, _PROPIA) if rol else _NINGUNA)
            if propia:
                self._b_propia[nombre].grid()
            else:
                self._b_propia[nombre].grid_remove()

    def _pedir_admin(self, titulo):
        """Pide la clave de administración. Devuelve la clave escrita (así se
        puede usar en el mismo paso) o None si se canceló."""
        guardada = {}

        def accion(clave, lugar=""):
            seguridad.comprobar_clave_dueno(clave, lugar=lugar)
            guardada["clave"] = clave
        dialogo = DialogoClaveDueno(
            self, titulo=titulo,
            texto="Escribe la clave de administración para cambiarlo.",
            texto_boton="Guardar", accion=accion,
            encabezado="Clave de administración", etiqueta="Clave")
        self.wait_window(dialogo)
        return guardada.get("clave") if dialogo.resultado else None

    def _elegir_clave(self, nombre, texto):
        """Cambió el menú de una pestaña: se guarda qué clave la abre."""
        anterior = pestanas.rol_de(nombre)
        rol = _ROL_TEXTO.get(texto, "")
        if texto == _PROPIA:
            rol = seguridad.rol_propio(nombre)
            admin = (self._pedir_admin(f"Clave de {nombre}")
                     if seguridad.clave_creada(rol)
                     else self._crear_propia(nombre, rol))
        else:
            admin = self._pedir_admin(f"Clave de {nombre}")
        if not admin:
            self._cargar_claves()                 # se canceló: nada cambia
            return
        try:
            pestanas.poner_rol(nombre, rol)
            if seguridad.es_propia(anterior or "") and anterior != rol:
                seguridad.borrar_clave(anterior, admin)
                accesos.anotar_cambio(
                    "Claves", f"Se borró la clave propia de «{nombre}»")
            accesos.anotar_cambio(
                "Claves de las pestañas",
                f"«{nombre}» ahora se abre con la {seguridad.nombre_rol(rol)}"
                if rol else f"«{nombre}» ahora no pide clave")
        except ValueError as error:
            self.alerta.mostrar(str(error), "error")
        else:
            self.alerta.mostrar(
                f"«{nombre}»: {texto[0].lower() + texto[1:]}." if rol
                else f"«{nombre}» ahora no pide clave.", "ok")
        self._cargar_claves()

    def _crear_propia(self, nombre, rol):
        """Pide la clave nueva de esa pestaña y la de administración.
        Devuelve la clave de administración escrita, o None."""
        guardada = {}

        def accion(v):
            self._iguales(v["clave"], v["repetir"])
            seguridad.poner_clave(rol, v["clave"], v["admin"])
            accesos.anotar_cambio("Claves",
                                  f"Se creó la clave propia de «{nombre}»")
            guardada["clave"] = v["admin"]
        pedir_formulario(
            self, f"Clave propia de {nombre}",
            [("clave", f"Clave nueva para {nombre}", True),
             ("repetir", "Repite la clave nueva", True),
             ("admin", "Clave de administración", True)],
            "Crear", accion,
            texto=f"Esta clave abrirá solo «{nombre}». Si después le pones otra "
                  "clave a esta pestaña o se la quitas, esta se borra.")
        return guardada.get("clave")

    def _cambiar_propia(self, nombre):
        """Cambia la contraseña de la clave propia de una pestaña."""
        rol = seguridad.rol_propio(nombre)

        def accion(v):
            self._iguales(v["clave"], v["repetir"])
            seguridad.poner_clave(rol, v["clave"], v["admin"])
            accesos.anotar_cambio("Claves",
                                  f"Se cambió la clave propia de «{nombre}»")
        if pedir_formulario(
                self, f"Cambiar la clave de {nombre}",
                [("clave", f"Clave nueva para {nombre}", True),
                 ("repetir", "Repite la clave nueva", True),
                 ("admin", "Clave de administración", True)],
                "Cambiar", accion,
                texto=f"Solo cambia la clave que abre «{nombre}»."):
            self.alerta.mostrar(f"La clave de «{nombre}» se cambió.", "ok")

    # ------------------------------------------------------------- búsqueda
    def _crear_busqueda(self):
        panel = ctk.CTkFrame(self._cuerpo, border_width=1,
                             border_color=e.COLOR_BORDE)
        panel.pack(fill="x", pady=(0, e.ESPACIO))
        ctk.CTkLabel(panel, text="Búsqueda de productos", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=16, pady=(14, 2))
        ctk.CTkLabel(panel, anchor="w", justify="left", wraplength=760,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="Dónde busca el buscador de Ventas y de Inventario. "
                          "Buscar en una sola cosa trae menos resultados de más."
                     ).pack(fill="x", padx=16, pady=(0, 8))
        fila = ctk.CTkFrame(panel, fg_color="transparent")
        fila.pack(fill="x", padx=16, pady=(0, 4))
        self._modo_busqueda = ctk.StringVar(value=inventario.modo_busqueda())
        for modo in inventario.MODOS_BUSQUEDA:
            ctk.CTkRadioButton(
                fila, text=inventario.NOMBRE_MODO[modo],
                variable=self._modo_busqueda, value=modo,
                command=lambda m=modo: self._cambiar_busqueda(m)
            ).pack(side="left", padx=(0, 24))
        self._nota_busqueda = ctk.CTkLabel(panel, text="", anchor="w",
                                           justify="left", wraplength=760,
                                           text_color=e.COLOR_TEXTO_SUAVE)
        self._nota_busqueda.pack(fill="x", padx=16, pady=(0, 14))

    def _cambiar_busqueda(self, modo):
        try:
            inventario.poner_modo_busqueda(modo)
        except ValueError as error:
            self.alerta.mostrar(str(error), "error")
            return
        self._cargar_busqueda()
        self.alerta.mostrar(
            f"La búsqueda de Ventas e Inventario ahora es "
            f"«{inventario.NOMBRE_MODO[modo].lower()}».", "ok")

    def _cargar_busqueda(self):
        modo = inventario.modo_busqueda()
        self._modo_busqueda.set(modo)
        self._nota_busqueda.configure(text=inventario.AYUDA_MODO[modo])

    def _crear_tamano(self):
        panel = ctk.CTkFrame(self._cuerpo, border_width=1,
                             border_color=e.COLOR_BORDE)
        panel.pack(fill="x", pady=(0, e.ESPACIO))
        ctk.CTkLabel(panel, text="Tamaño del programa en esta PC", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=16, pady=(14, 2))
        ctk.CTkLabel(panel, anchor="w", justify="left", wraplength=760,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="Agranda la letra y todo el programa por igual. Se aplica "
                          "al cerrar y volver a abrir el programa. Solo se ofrecen "
                          "los tamaños que caben en la pantalla de esta PC."
                     ).pack(fill="x", padx=16, pady=(0, 8))
        fila = ctk.CTkFrame(panel, fg_color="transparent")
        fila.pack(fill="x", padx=16, pady=(0, 4))
        self._tamano = ctk.IntVar(value=escala.porcentaje())
        self._radios = {}
        for pct in escala.OPCIONES:
            radio = ctk.CTkRadioButton(
                fila, text="Normal" if pct == 100 else f"{pct} %",
                variable=self._tamano, value=pct,
                command=lambda p=pct: self._cambiar_tamano(p))
            radio.pack(side="left", padx=(0, 24))
            self._radios[pct] = radio
        self._nota_tamano = ctk.CTkLabel(panel, text="", anchor="w",
                                         justify="left", wraplength=760,
                                         text_color=e.COLOR_TEXTO_SUAVE)
        self._nota_tamano.pack(fill="x", padx=16, pady=(0, 14))

    def _cargar_tamano(self):
        """Marca el tamaño guardado y apaga los que no caben en la pantalla."""
        ventana = self.winfo_toplevel()
        aplicado = getattr(ventana, "factor_aplicado", 1.0)
        barra = getattr(ventana, "_barra", None)
        ancho_barra = (barra.winfo_reqwidth() / aplicado) if barra else 1100
        ancho, alto = self.winfo_screenwidth(), self.winfo_screenheight()
        self._tamano.set(escala.porcentaje())
        sin_espacio = []
        for pct, radio in self._radios.items():
            cabe = escala.cabe(pct, ancho, alto, ancho_barra)
            radio.configure(state="normal" if cabe or pct == escala.porcentaje()
                            else "disabled")
            if not cabe:
                sin_espacio.append(pct)
        self._nota_tamano.configure(
            text=(f"Pantalla de esta PC: {ancho} × {alto}."
                  + (f" No caben: {', '.join(str(p) + ' %' for p in sin_espacio)}."
                     if sin_espacio else "")))

    def _cambiar_tamano(self, pct):
        escala.poner(pct)
        self.alerta.mostrar(
            "Tamaño guardado. Cierra el programa y ábrelo de nuevo para verlo.",
            "ok")

    def _cargar_pestanas(self):
        for nombre, casilla in self._casillas.items():
            if pestanas.esta_oculta(nombre):
                casilla.deselect()
            else:
                casilla.select()

    def _cambiar_pestana(self, nombre):
        """Marcada = se ve. Pide la clave de administración; si no se escribe bien,
        la casilla vuelve a como estaba."""
        casilla = self._casillas[nombre]
        quiere_ver = bool(casilla.get())
        dialogo = DialogoClaveDueno(
            self, titulo=f"{'Mostrar' if quiere_ver else 'Ocultar'} {nombre}",
            texto="Escribe la clave de administración para cambiar las "
                  "pestañas de esta PC.",
            texto_boton="Guardar", accion=seguridad.comprobar_clave_dueno,
            encabezado="Clave de administración", etiqueta="Clave")
        self.wait_window(dialogo)
        if not dialogo.resultado:
            self._cargar_pestanas()          # vuelve a como estaba
            return
        pestanas.poner_visible(nombre, quiere_ver)
        accesos.anotar_cambio(
            "Pestañas visibles",
            f"«{nombre}» {'se muestra' if quiere_ver else 'se ocultó'} en esta PC")
        ventana = self.winfo_toplevel()
        if hasattr(ventana, "actualizar_pestanas"):
            ventana.actualizar_pestanas()
        self.alerta.mostrar(f"«{nombre}» ahora está {'visible' if quiere_ver else 'oculta'}.",
                            "ok")

    def _cambiar_nombre_tienda(self):
        antes = tienda.datos()

        def accion(v):
            seguridad.comprobar_clave_dueno(v["dueno"],
                                            lugar="Cambiar los datos de la tienda")
            tienda.guardar_nombre(v["nombre"])
            tienda.guardar_direccion(v["direccion"])
            tienda.guardar_telefono(v["telefono"])
            ahora = tienda.datos()
            cambios = [f"{clave}: «{antes[clave]}» → «{ahora[clave]}»"
                       for clave in ("nombre", "direccion", "telefono")
                       if antes[clave] != ahora[clave]]
            if cambios:
                accesos.anotar_cambio("Datos de la tienda", "; ".join(cambios))

        campos = [("nombre", "Nombre de la tienda", False),
                  ("direccion", "Dirección (opcional)", False),
                  ("telefono", "Teléfono de la tienda", False),
                  ("dueno", "Clave de administración", True)]
        if pedir_formulario(self, "Datos de la tienda", campos, "Guardar",
                            accion, valores=antes):
            self._cargar_tienda()
            ventana = self.winfo_toplevel()
            if hasattr(ventana, "actualizar_nombre"):
                ventana.actualizar_nombre()
            self.alerta.mostrar("Los datos de la tienda se guardaron.", "ok")

    def _cargar_tienda(self):
        d = tienda.datos()
        self._nombre_tienda.configure(text=f"Nombre de la tienda:  {d['nombre']}")
        self._datos_tienda.configure(
            text=f"{d['direccion'] or 'Sin dirección'}   ·   "
                 f"{('Tel. ' + d['telefono']) if d['telefono'] else 'Sin teléfono'}")

    def _crear_usuarios(self):
        panel = ctk.CTkFrame(self._cuerpo, border_width=1,
                             border_color=e.COLOR_BORDE)
        panel.pack(fill="x", pady=(0, e.ESPACIO))
        panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(panel, text="Usuarios y contraseñas", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).grid(row=0, column=0, columnspan=2, sticky="ew",
                            padx=16, pady=(14, 2))
        ctk.CTkLabel(panel, anchor="w", justify="left", wraplength=760,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="Cada persona que vende entra con su usuario y su "
                          "contraseña; su nombre queda anotado en lo que registra. "
                          "Aparte están las claves que abren las pestañas: la "
                          "de administración (también la ganancia), la de stock "
                          "y las propias de cada pestaña. Cada una abre solo "
                          "lo suyo."
                     ).grid(row=1, column=0, columnspan=2, sticky="ew",
                            padx=16, pady=(0, 8))
        self._t_usuarios = Tabla(panel, [("nombre", "Usuario", 300, "w", True),
                                         ("estado", "", 120, "w")], alto=4)
        for hijo in self._t_usuarios.winfo_children():
            if isinstance(hijo, ctk.CTkScrollbar):
                hijo.configure(height=60)
        self._t_usuarios.grid(row=2, column=0, columnspan=2, sticky="ew",
                              padx=16, pady=(0, 8))
        fila = ctk.CTkFrame(panel, fg_color="transparent")
        fila.grid(row=3, column=0, columnspan=2, sticky="w", padx=16,
                  pady=(0, 6))
        boton(fila, "Nuevo usuario", self._nuevo_usuario, "principal",
              ancho=140).pack(side="left", padx=(0, 8))
        boton(fila, "Quitar usuario", self._quitar_usuario, "peligro",
              ancho=140).pack(side="left", padx=(0, 8))
        boton(fila, "Contraseña nueva para el usuario",
              self._clave_a_usuario, "secundario",
              ancho=230).pack(side="left")
        fila2 = ctk.CTkFrame(panel, fg_color="transparent")
        fila2.grid(row=4, column=0, columnspan=2, sticky="w", padx=16,
                   pady=(0, 16))
        boton(fila2, "Cambiar mi contraseña", self._cambiar_mi_clave,
              "secundario", ancho=190).pack(side="left", padx=(0, 8))
        boton(fila2, "Cambiar clave de administración",
              self._cambiar_clave_dueno, "secundario",
              ancho=230).pack(side="left", padx=(0, 8))
        self._b_stock = boton(fila2, "Clave de stock", self._clave_stock,
                              "secundario", ancho=200)
        self._b_stock.pack(side="left", padx=(0, 8))
        boton(fila2, "Nueva clave de recuperación", self._nueva_recuperacion,
              "secundario", ancho=230).pack(side="left")

    def _crear_respaldos(self):
        panel = ctk.CTkFrame(self._zona, border_width=1,
                             border_color=e.COLOR_BORDE)
        panel.pack(fill="x")
        panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(panel, text="Respaldos", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 2))
        ctk.CTkLabel(panel, anchor="w", justify="left", wraplength=760,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="Una copia de seguridad de todo: productos, ventas, "
                          "clientes y deudas. El programa la hace solo; si algún "
                          "día se daña la PC, desde aquí se recupera."
                     ).grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))

        self._estado = ctk.CTkLabel(panel, text="", anchor="w",
                                    font=ctk.CTkFont(weight="bold"))
        self._estado.grid(row=2, column=0, sticky="ew", padx=16, pady=(4, 0))

        extra = ctk.CTkFrame(panel, fg_color="transparent")
        extra.grid(row=3, column=0, sticky="ew", padx=16, pady=(8, 0))
        extra.grid_columnconfigure(0, weight=1)
        self._texto_extra = ctk.CTkLabel(extra, text="", anchor="w",
                                         justify="left", wraplength=520)
        self._texto_extra.grid(row=0, column=0, sticky="ew")
        boton(extra, "Elegir carpeta…", self._elegir_extra, "secundario",
              ancho=140).grid(row=0, column=1, padx=(8, 0))
        self._quitar_extra = boton(extra, "Quitar", self._quitar_extra_accion,
                                   "secundario", ancho=80)
        self._quitar_extra.grid(row=0, column=2, padx=(8, 0))

        acciones = ctk.CTkFrame(panel, fg_color="transparent")
        acciones.grid(row=4, column=0, sticky="ew", padx=16, pady=(14, 8))
        boton(acciones, "Respaldar ahora", self._respaldar_ahora, "principal",
              ancho=160).pack(side="left")
        boton(acciones, "Abrir carpeta", self._abrir_carpeta, "secundario",
              ancho=130).pack(side="left", padx=8)
        boton(acciones, "Restaurar desde otro archivo…", self._restaurar_archivo,
              "secundario", ancho=230).pack(side="left")

        ctk.CTkLabel(panel, text="Respaldos guardados en esta PC", anchor="w",
                     font=ctk.CTkFont(weight="bold")
                     ).grid(row=5, column=0, sticky="ew", padx=16, pady=(8, 4))
        self._tabla = Tabla(panel, COLUMNAS, alto=7)
        self._tabla.grid(row=6, column=0, sticky="ew", padx=16)
        self._tabla.al_elegir(lambda _id: self._boton_restaurar.configure(
            state="normal"))
        self._boton_restaurar = boton(panel, "Restaurar el elegido",
                                      self._restaurar_elegido, "peligro",
                                      ancho=190)
        self._boton_restaurar.grid(row=7, column=0, sticky="w", padx=16,
                                   pady=(10, 16))
        self._boton_restaurar.configure(state="disabled")

    def _crear_excel(self):
        panel = ctk.CTkFrame(self._zona, border_width=1,
                             border_color=e.COLOR_BORDE)
        panel.pack(fill="x", pady=(e.ESPACIO, 0))
        panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(panel, text="Excel de reportes", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).grid(row=0, column=0, columnspan=3, sticky="ew",
                            padx=16, pady=(14, 2))
        ctk.CTkLabel(panel, anchor="w", justify="left", wraplength=760,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="Cada Excel que exportes en Reportes se guarda directo "
                          "en la carpeta que elijas (por ejemplo una de Google "
                          "Drive), sin dejar copia en esta PC, y así lo ves desde "
                          "el celular. Si Drive no está disponible, se guarda en "
                          "la PC. Ojo: el Excel lleva la ganancia de cada producto "
                          "elige una carpeta que solo vean personas de confianza."
                     ).grid(row=1, column=0, columnspan=3, sticky="ew",
                            padx=16, pady=(0, 8))
        self._texto_excel = ctk.CTkLabel(panel, text="", anchor="w",
                                         justify="left", wraplength=520)
        self._texto_excel.grid(row=2, column=0, sticky="ew", padx=16,
                               pady=(0, 16))
        boton(panel, "Elegir carpeta…", self._elegir_excel, "secundario",
              ancho=140).grid(row=2, column=1, padx=(8, 0), pady=(0, 16))
        self._quitar_excel = boton(panel, "Quitar", self._quitar_excel_accion,
                                   "secundario", ancho=80)
        self._quitar_excel.grid(row=2, column=2, padx=(8, 16), pady=(0, 16))

    # ------------------------------------------------------ usuarios y claves
    def _cargar_usuarios(self):
        yo = seguridad.nombre_usuario()
        self._usuarios = seguridad.listar_usuarios()
        self._t_usuarios.cargar([
            (u["id"], (u["nombre"], "(tú)" if u["nombre"] == yo else ""), "")
            for u in self._usuarios])
        self._b_stock.configure(text="Cambiar clave de stock"
                                if seguridad.clave_stock_creada()
                                else "Crear clave de stock")

    def _usuario_elegido(self):
        elegido = self._t_usuarios.seleccionado()
        if elegido is None:
            self.alerta.mostrar("Primero elige un usuario de la lista.", "aviso")
            return None
        return next((u for u in self._usuarios if str(u["id"]) == str(elegido)),
                    None)

    @staticmethod
    def _iguales(a, b):
        if a != b:
            raise ValueError("Las dos contraseñas nuevas no son iguales.")

    def _nuevo_usuario(self):
        def accion(v):
            seguridad.comprobar_clave_dueno(v["dueno"], lugar="Crear un usuario")
            self._iguales(v["clave"], v["repetir"])
            self._nombre_creado = seguridad.formato_nombre(v["nombre"])
            seguridad.crear_usuario(v["nombre"], v["clave"])
            accesos.anotar_cambio("Usuarios",
                                  f"Se creó el usuario «{self._nombre_creado}»")
        if pedir_formulario(
                self, "Nuevo usuario",
                [("nombre", "Nombre de la persona (ej.: Marta)", False),
                 ("clave", "Contraseña del usuario", True),
                 ("repetir", "Repite la contraseña", True),
                 ("dueno", "Clave de administración", True)],
                "Crear usuario", accion,
                texto="El usuario se llamará Analista-Nombre."):
            self._cargar_usuarios()
            self.alerta.mostrar(f"Usuario {self._nombre_creado} creado.", "ok")

    def _quitar_usuario(self):
        u = self._usuario_elegido()
        if u is None:
            return
        def accion(v):
            seguridad.comprobar_clave_dueno(v["dueno"], lugar="Quitar un usuario")
            seguridad.quitar_usuario(u["id"])
            accesos.anotar_cambio("Usuarios",
                                  f"Se quitó el usuario «{u['nombre']}»")
        if pedir_formulario(
                self, "Quitar usuario", [("dueno", "Clave de administración", True)],
                "Quitar", accion, peligro=True,
                texto=f"Se quitará a {u['nombre']}. Lo que ya registró conserva "
                      "su nombre."):
            self._cargar_usuarios()
            self.alerta.mostrar(f"Usuario {u['nombre']} quitado.", "ok")

    def _clave_a_usuario(self):
        u = self._usuario_elegido()
        if u is None:
            return
        def accion(v):
            seguridad.comprobar_clave_dueno(
                v["dueno"], lugar="Cambiar la contraseña de un usuario")
            self._iguales(v["clave"], v["repetir"])
            seguridad.poner_clave_usuario(u["id"], v["clave"])
            accesos.anotar_cambio(
                "Usuarios",
                f"Se le puso contraseña nueva a «{u['nombre']}»")
        if pedir_formulario(
                self, "Contraseña nueva",
                [("clave", f"Contraseña nueva para {u['nombre']}", True),
                 ("repetir", "Repite la contraseña", True),
                 ("dueno", "Clave de administración", True)],
                "Guardar", accion,
                texto="Sirve cuando el usuario olvidó la suya."):
            self.alerta.mostrar(f"Contraseña de {u['nombre']} cambiada.", "ok")

    def _cambiar_mi_clave(self):
        def accion(v):
            self._iguales(v["clave"], v["repetir"])
            seguridad.cambiar_clave_usuario(seguridad.nombre_usuario(),
                                            v["actual"], v["clave"])
            accesos.anotar_cambio(
                "Usuarios",
                f"«{seguridad.nombre_usuario()}» cambió su contraseña")
        if pedir_formulario(
                self, "Cambiar mi contraseña",
                [("actual", "Contraseña actual", True),
                 ("clave", "Contraseña nueva", True),
                 ("repetir", "Repite la contraseña nueva", True)],
                "Cambiar", accion,
                texto=f"Usuario: {seguridad.nombre_usuario()}"):
            self.alerta.mostrar("Tu contraseña se cambió.", "ok")

    def _cambiar_clave_dueno(self):
        """Pone otra clave de administración. Pide la clave de recuperación
        (la guarda el dueño) y entrega una clave de recuperación nueva."""
        recuperacion = []

        def accion(v):
            self._iguales(v["clave"], v["repetir"])
            recuperacion.append(seguridad.restablecer_clave_dueno(
                v["recuperacion"], v["clave"]))
            accesos.anotar_cambio("Claves", "Se cambió la clave de "
                                            "administración")
        if pedir_formulario(
                self, "Cambiar clave de administración",
                [("recuperacion", "Clave de recuperación", True),
                 ("clave", "Clave de administración nueva", True),
                 ("repetir", "Repite la clave nueva", True)],
                "Cambiar", accion,
                texto="Se pide la clave de recuperación del dueño. Al cambiar, "
                      "se entrega una clave de recuperación NUEVA: la anterior "
                      "deja de servir."):
            from app.interfaz.pantallas.login import _DialogoClaveRecuperacion
            dialogo = _DialogoClaveRecuperacion(self, recuperacion[0])
            self.wait_window(dialogo)
            self.alerta.mostrar("La clave de administración se cambió.", "ok")

    def _nueva_recuperacion(self):
        """El dueño perdió el papel: saca una clave de recuperación nueva con
        la clave de administración. La anterior deja de servir."""
        if not confirmar(self, "Clave de recuperación nueva",
                         "La clave de recuperación que tengas anotada dejará de "
                         "servir y se mostrará una nueva. ¿Seguir?",
                         "Sí, sacar una nueva"):
            return
        nueva = []

        def accion(clave, lugar=""):
            nueva.append(seguridad.nueva_clave_recuperacion(clave))
            accesos.anotar_cambio("Claves", "Se sacó una clave de recuperación "
                                            "nueva (la anterior ya no sirve)")
        dialogo = DialogoClaveDueno(
            self, titulo="Nueva clave de recuperación",
            texto="Escribe la clave de administración.",
            texto_boton="Crear", accion=accion,
            encabezado="Clave de administración", etiqueta="Clave")
        self.wait_window(dialogo)
        if not dialogo.resultado:
            return
        from app.interfaz.pantallas.login import _DialogoClaveRecuperacion
        self.wait_window(_DialogoClaveRecuperacion(
            self, nueva[0], "Guarda tu clave de recuperación nueva"))
        self.alerta.mostrar("Clave de recuperación nueva. La anterior ya no "
                            "sirve.", "ok")

    def _clave_stock(self):
        """Crea o cambia la clave de stock (Inventario, Compras, Proveedores)."""
        def accion(v):
            self._iguales(v["clave"], v["repetir"])
            seguridad.poner_clave_stock(v["clave"], v["admin"])
            accesos.anotar_cambio(
                "Claves", ("Se cambió la clave de stock" if creada
                           else "Se creó la clave de stock"))
        creada = seguridad.clave_stock_creada()
        if pedir_formulario(
                self, "Cambiar la clave de stock" if creada
                else "Crear la clave de stock",
                [("clave", "Clave de stock nueva", True),
                 ("repetir", "Repite la clave nueva", True),
                 ("admin", "Clave de administración", True)],
                "Guardar", accion,
                texto="La usa quien lleva el stock: abre Inventario, Compras "
                      "y Proveedores, y nada más."):
            self._cargar_usuarios()
            self.alerta.mostrar("La clave de stock quedó guardada.", "ok")

    # ------------------------------------------------------------- mostrar
    def refrescar(self):
        """Se llama al abrir la pestaña."""
        self._cerrar_zona()
        self._cargar_tienda()
        self._cargar_busqueda()
        self._cargar_pestanas()
        self._cargar_tamano()
        self._cargar_claves()
        self._cargar_usuarios()
        self._lista = respaldos.listar()
        self._tabla.cargar([
            (i, (_fecha_texto(r["fecha"]).capitalize(),
                 respaldos.NOMBRE_TIPO[r["tipo"]], _tamano_texto(r["tamano"])), "")
            for i, r in enumerate(self._lista)])
        self._boton_restaurar.configure(state="disabled")

        if not self._lista:
            self._estado.configure(
                text="Todavía no hay respaldos. Pulsa «Respaldar ahora».",
                text_color=e.COLOR_PELIGRO)
        else:
            reciente = self._lista[0]
            dias = (datetime.now() - reciente["fecha"]).days
            self._estado.configure(
                text=f"Último respaldo: {_fecha_texto(reciente['fecha'])} "
                     f"({respaldos.NOMBRE_TIPO[reciente['tipo']].lower()})",
                text_color=e.COLOR_OK if dias <= DIAS_AVISO else e.COLOR_AVISO)

        carpeta = respaldos.carpeta_extra()
        if carpeta is None:
            self._texto_extra.configure(
                text="Copia extra: ninguna. Puedes elegir una carpeta de Google "
                     "Drive o un USB para tener una segunda copia fuera de la PC.",
                text_color=e.COLOR_TEXTO_SUAVE)
            self._quitar_extra.configure(state="disabled")
        else:
            disponible = carpeta.exists()
            self._texto_extra.configure(
                text=f"Copia extra: {carpeta}\n" +
                     ("Disponible." if disponible else
                      "No disponible ahora (¿está conectado el USB?)."),
                text_color=e.COLOR_TEXTO if disponible else e.COLOR_AVISO)
            self._quitar_extra.configure(state="normal")

        carpeta = respaldos.carpeta_excel()
        if carpeta is None:
            self._texto_excel.configure(
                text="Carpeta de los Excel: ninguna (se guardan en esta PC, "
                     "en la carpeta «reportes»).",
                text_color=e.COLOR_TEXTO_SUAVE)
            self._quitar_excel.configure(state="disabled")
        else:
            disponible = carpeta.exists()
            self._texto_excel.configure(
                text=f"Carpeta de los Excel: {carpeta}\n" +
                     ("Disponible." if disponible else
                      "No disponible ahora (¿está abierto Google Drive?). "
                      "Mientras tanto los Excel se guardan en la PC."),
                text_color=e.COLOR_TEXTO if disponible else e.COLOR_AVISO)
            self._quitar_excel.configure(state="normal")

    # ------------------------------------------------------------- acciones
    def _respaldar_ahora(self):
        try:
            resultado = respaldos.crear(respaldos.MANUAL)
            accesos.anotar_cambio("Respaldos", "Se hizo un respaldo a mano")
        except (ValueError, OSError) as error:
            self.alerta.mostrar(str(error), "error")
            return
        self.refrescar()
        if resultado["extra"] == "error":
            self.alerta.mostrar(
                "Respaldo hecho en esta PC, pero NO se pudo copiar a "
                f"{resultado['extra_carpeta']}. ¿Está conectado el USB?",
                "aviso", segundos=10)
        elif resultado["extra"] == "ok":
            self.alerta.mostrar("Respaldo hecho y copiado también a la copia "
                                "extra.", "ok")
        else:
            self.alerta.mostrar("Respaldo hecho.", "ok")

    def _elegir_extra(self):
        carpeta = filedialog.askdirectory(
            parent=self.winfo_toplevel(),
            title="Carpeta para la copia extra (Google Drive, USB…)")
        if not carpeta:
            return
        try:
            respaldos.poner_carpeta_extra(carpeta)
            accesos.anotar_cambio("Respaldos",
                                  "Se eligió una carpeta para la copia extra")
        except OSError as error:
            self.alerta.mostrar(f"No se pudo guardar la carpeta: {error}", "error")
            return
        self.refrescar()
        self.alerta.mostrar("Listo. Desde ahora cada respaldo se copia también "
                            "ahí.", "ok")

    def _quitar_extra_accion(self):
        respaldos.poner_carpeta_extra(None)
        accesos.anotar_cambio("Respaldos",
                              "Se quitó la carpeta de la copia extra")
        self.refrescar()
        self.alerta.mostrar("Ya no se hace copia extra. Los respaldos ya "
                            "copiados no se borran.", "ok")

    def _elegir_excel(self):
        carpeta = filedialog.askdirectory(
            parent=self.winfo_toplevel(),
            title="Carpeta para los Excel de reportes (Google Drive…)")
        if not carpeta:
            return
        try:
            respaldos.poner_carpeta_excel(carpeta)
            accesos.anotar_cambio("Carpeta de los Excel",
                                  "Se eligió otra carpeta para los Excel")
        except OSError as error:
            self.alerta.mostrar(f"No se pudo guardar la carpeta: {error}", "error")
            return
        self.refrescar()
        self.alerta.mostrar("Listo. Desde ahora cada Excel que exportes se "
                            "guardará ahí.", "ok")

    def _quitar_excel_accion(self):
        respaldos.poner_carpeta_excel(None)
        accesos.anotar_cambio("Carpeta de los Excel",
                              "Se quitó la carpeta elegida para los Excel")
        self.refrescar()
        self.alerta.mostrar("Los Excel volverán a guardarse en la carpeta "
                            "«reportes» de esta PC. Los que ya estaban en la otra "
                            "carpeta no se borran.", "ok")

    def _abrir_carpeta(self):
        try:
            config.RESPALDOS_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(config.RESPALDOS_DIR)
        except (AttributeError, OSError):
            self.alerta.mostrar(f"La carpeta está en: {config.RESPALDOS_DIR}",
                                "aviso", segundos=10)

    def _restaurar_elegido(self):
        elegido = self._tabla.seleccionado()
        if elegido is None:
            return
        r = self._lista[int(elegido)]
        self._restaurar(r["ruta"], f"del {_fecha_texto(r['fecha'])}")

    def _restaurar_archivo(self):
        inicio = respaldos.carpeta_extra()
        ruta = filedialog.askopenfilename(
            parent=self.winfo_toplevel(), title="Elige el respaldo a restaurar",
            initialdir=str(inicio if inicio and inicio.exists()
                           else config.RESPALDOS_DIR),
            filetypes=[("Respaldo de La Feria", "*.db"), ("Todos", "*.*")])
        if ruta:
            self._restaurar(ruta, "del archivo elegido")

    def _restaurar(self, ruta, descripcion):
        if not confirmar(
                self, "Restaurar respaldo",
                f"Se reemplazarán TODOS los datos actuales (inventario, ventas, "
                f"clientes, deudas) por los {descripcion}.\n\n"
                "Antes se guarda un respaldo de lo que hay ahora, por si te "
                "arrepientes.\n\nEl programa se cerrará y tendrás que abrirlo "
                "otra vez.", texto_si="Restaurar", peligro=True):
            return
        try:
            respaldos.restaurar(ruta)
        except (ValueError, OSError) as error:
            self.alerta.mostrar(str(error), "error")
            return
        aviso(self, "Respaldo restaurado",
              "Listo. El programa se cerrará; ábrelo otra vez para ver los "
              "datos restaurados.")
        self.winfo_toplevel().destroy()