"""Franja con los 4 indicadores del día, para verlos mientras se vende:
Venta del día, Ganancia del día, Efectivo y Digital.

Los números salen de servicios/caja.py, los mismos de «Caja del día», así que
coinciden en todas las pantallas. Si la caja de hoy no se abrió, la tarjeta de
Efectivo ofrece «Abrir caja»; si está abierta, «Cerrar caja» (el vendedor
cuenta a ciegas, ver dialogo_caja.cerrar_a_ciegas). Una caja de un día anterior
que quedó abierta se pide cerrar al abrir el programa y antes de abrir la de hoy. La ganancia sale oculta; «Mostrar» pide la clave de administración (60 s).
"""
import customtkinter as ctk

from app.interfaz import estilos as e
from app.interfaz import clave_dueno, iconos
from app.interfaz.componentes import Campo, boton
from app.interfaz.dialogo_caja import cerrar_a_ciegas
from app.servicios import caja, seguridad
from app.utilidades.formato import moneda
from app.utilidades.validaciones import a_numero

OCULTO = "S/ ••••"

# Todas las tarjetas con el mismo color: cuadrito celeste e icono azul.
FONDO_ICONO, COLOR_ICONO = e.COLOR_PRIMARIO_SUAVE, e.COLOR_PRIMARIO


class _DialogoAbrirCaja(ctk.CTkToplevel):
    def __init__(self, padre, sugerida):
        super().__init__(padre)
        self.resultado = None          # el efectivo inicial, o None
        self.title("Abrir caja")
        self.resizable(False, False)
        self.configure(fg_color=e.COLOR_FONDO)
        cuerpo = ctk.CTkFrame(self)
        cuerpo.pack(fill="both", expand=True, padx=e.MARGEN, pady=e.MARGEN)
        ctk.CTkLabel(cuerpo, text="Abrir la caja de hoy", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=18, pady=(16, 2))
        ctk.CTkLabel(cuerpo, anchor="w", justify="left", wraplength=360,
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="Escribe con cuánto efectivo empiezas el día. Ya "
                          "aparece lo que contaste en el último cierre."
                     ).pack(fill="x", padx=18, pady=(0, 8))
        self.f_apertura = Campo(cuerpo, "Efectivo con el que empiezas",
                                ayuda="0.00", ancho=360)
        self.f_apertura.pack(fill="x", padx=18)
        self.f_apertura.poner(f"{sugerida:.2f}")
        self.f_apertura.al_enter(self._abrir)
        self._error = ctk.CTkLabel(cuerpo, text="", anchor="w", justify="left",
                                   wraplength=360, text_color=e.COLOR_PELIGRO,
                                   font=ctk.CTkFont(weight="bold"))
        self._error.pack(fill="x", padx=18, pady=(6, 0))
        pie = ctk.CTkFrame(cuerpo, fg_color="transparent")
        pie.pack(fill="x", padx=18, pady=(8, 16))
        boton(pie, "Abrir caja", self._abrir, "ok", ancho=130).pack(side="right")
        boton(pie, "Cancelar", self._cancelar, "secundario",
              ancho=100).pack(side="right", padx=(0, 8))
        self.protocol("WM_DELETE_WINDOW", self._cancelar)
        self.bind("<Escape>", lambda _ev: self._cancelar())
        self._centrar(padre)
        self.f_apertura.foco()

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

    def _terminar(self, resultado):
        self.resultado = resultado
        self.grab_release()
        self.destroy()

    def _cancelar(self):
        self._terminar(None)

    def _abrir(self):
        try:
            monto = a_numero(self.f_apertura.obtener(), "Efectivo con el que empiezas")
            caja.abrir_dia(monto)
        except ValueError as error:
            self._error.configure(text=str(error))
            return
        self._terminar(monto)


class FranjaIndicadores(ctk.CTkFrame):
    # Se ve solo si el dueño puso su contraseña hace menos de 60 segundos
    # (el estado se comparte con Caja del día y Reportes).
    @property
    def ver_ganancia(self):
        return seguridad.ganancia_visible()

    def __init__(self, padre, ancho_primera=None):
        """ancho_primera: ancho fijo de la primera tarjeta, para que quede
        alineada con el panel que va justo debajo. Las otras tres se reparten
        el resto. Sin ella, las cuatro miden lo mismo."""
        super().__init__(padre, fg_color="transparent")
        self._valores, self._titulos = {}, {}
        for i, (clave, titulo) in enumerate([
                ("vendido", "Venta del día"), ("ganancia", "Ganancia del día"),
                ("efectivo", "Efectivo"), ("digital", "Digital")]):
            if i == 0 and ancho_primera:
                # minsize va en píxeles de verdad: hay que aplicarle el
                # tamaño del programa, que CustomTkinter sí aplica a los
                # anchos de los paneles.
                f = ctk.ScalingTracker.get_widget_scaling(self)
                self.grid_columnconfigure(
                    0, weight=0,
                    minsize=round((ancho_primera + e.ESPACIO // 2) * f))
            else:
                self.grid_columnconfigure(i, weight=1, uniform="ind")
            tarjeta = ctk.CTkFrame(self, border_width=1, border_color=e.COLOR_BORDE,
                                   corner_radius=8)
            tarjeta.grid(row=0, column=i, sticky="ew",
                         padx=(0 if i == 0 else e.ESPACIO // 2,
                               0 if i == 3 else e.ESPACIO // 2))
            # Cuadrito redondeado de color con el icono de la tarjeta.
            imagen = iconos.icono(titulo, COLOR_ICONO, tamano=20)
            if imagen is not None:
                insignia = ctk.CTkFrame(tarjeta, width=34, height=34,
                                        corner_radius=8, fg_color=FONDO_ICONO)
                insignia.pack(side="left", padx=(12, 0), pady=4)
                insignia.pack_propagate(False)
                ctk.CTkLabel(insignia, text="", image=imagen).pack(expand=True)
            textos = ctk.CTkFrame(tarjeta, fg_color="transparent")
            # Margen a la derecha: así no tapa el borde redondeado de la tarjeta.
            textos.pack(side="left", fill="x", expand=True, padx=(0, 4), pady=1)
            self._titulos[clave] = ctk.CTkLabel(
                textos, text=titulo, anchor="w", text_color=e.COLOR_TEXTO_SUAVE,
                font=ctk.CTkFont(size=e.TAM_PEQUENO))
            self._titulos[clave].pack(fill="x", padx=12, pady=(4, 0))
            self._valores[clave] = ctk.CTkLabel(
                textos, text="", anchor="w",
                font=ctk.CTkFont(size=e.TAM_SUBTITULO + 2, weight="bold"))
            self._valores[clave].pack(fill="x", padx=12, pady=(0, 4))
            if clave == "ganancia":
                self._b_ojo = self._boton_chico(tarjeta, "Mostrar", self._alternar)
                # Si la tarjeta queda angosta (ventana chica), el botón muestra
                # solo el ojo para no taparse con «Ganancia del día».
                self._compacto = False
                tarjeta.bind("<Configure>", self._ajustar_ojo, add="+")
            if clave == "efectivo":
                self._b_abrir = self._boton_chico(tarjeta, "Abrir caja", self._abrir,
                                                  principal=True)
                self._b_cerrar = self._boton_chico(tarjeta, "Cerrar caja",
                                                   self._cerrar)
                self._b_cerrar.configure(width=90)
                # Si el monto y «Cerrar caja» no entran juntos (ventana chica),
                # el botón queda solo con el candado.
                self._tarjeta_efectivo = tarjeta
                self._cerrar_compacto = False
                tarjeta.bind("<Configure>", lambda _e: self._ajustar_cerrar(),
                             add="+")
        self.refrescar()
        # Al abrir el programa: si quedó una caja de otro día sin cerrar, se
        # pide cerrarla (contando el efectivo) apenas se ve la pantalla.
        self.after(800, self._cerrar_pendientes)
        clave_dueno.vigilar(self, self.refrescar)

    @staticmethod
    def _boton_chico(tarjeta, texto, comando, principal=False):
        b = ctk.CTkButton(
            tarjeta, text=texto, width=84 if principal else 64, height=26,
            command=comando, font=ctk.CTkFont(size=e.TAM_PEQUENO, weight="bold"),
            fg_color=e.COLOR_PRIMARIO if principal else e.COLOR_NEUTRO,
            hover_color=e.COLOR_PRIMARIO_HOVER if principal else e.COLOR_NEUTRO_HOVER,
            text_color="#FFFFFF" if principal else e.COLOR_TEXTO)
        iconos.por_texto(b, texto, "#FFFFFF" if principal else e.COLOR_TEXTO,
                         tamano=14)
        b.place(relx=1.0, x=-10, rely=0.5, anchor="e")
        return b

    def _alternar(self):
        clave_dueno.alternar(self)
        self.refrescar()

    def _cerrar_pendientes(self):
        """Cierra (a ciegas) las cajas de días anteriores que quedaron abiertas.
        Devuelve True si ya no queda ninguna."""
        if not self.winfo_exists():
            return False
        for fecha in caja.dias_pendientes():
            if not cerrar_a_ciegas(self, fecha, anterior=True):
                self.refrescar()
                return False
        self.refrescar()
        return True

    def _cerrar(self):
        """«Cerrar caja» de hoy, a ciegas."""
        if cerrar_a_ciegas(self, caja._dia(None)):
            self.refrescar()

    def _abrir(self):
        if not self._cerrar_pendientes():      # primero, los días sin cerrar
            return
        dialogo = _DialogoAbrirCaja(self, caja.sugerir_apertura())
        self.wait_window(dialogo)
        self.refrescar()

    ANCHO_MINIMO_OJO = 265      # por debajo de esto, el botón queda solo con el ojo

    def _ajustar_ojo(self, evento):
        escala = ctk.ScalingTracker.get_widget_scaling(self)
        compacto = evento.width / escala < self.ANCHO_MINIMO_OJO
        if compacto != self._compacto:
            self._compacto = compacto
            self._poner_texto_ojo()

    def _ajustar_cerrar(self):
        """«Cerrar caja» con texto si cabe junto al monto; si no, solo el
        candado (así no tapa el monto)."""
        tarjeta = getattr(self, "_tarjeta_efectivo", None)
        if tarjeta is None or not tarjeta.winfo_exists():
            return
        escala = ctk.ScalingTracker.get_widget_scaling(self)
        ancho = tarjeta.winfo_width() / escala
        if ancho <= 1:
            return
        monto = self._valores["efectivo"]._label.winfo_reqwidth() / escala
        # insignia (12+34) + margen del texto (12) + monto + aire (12)
        # + botón con texto (90) + margen derecho (10)
        compacto = 12 + 34 + 12 + monto + 12 + 90 + 10 > ancho
        if compacto != self._cerrar_compacto:
            self._cerrar_compacto = compacto
            self._b_cerrar.configure(text="" if compacto else "Cerrar caja",
                                     width=30 if compacto else 90)

    def _poner_texto_ojo(self):
        if getattr(self, "_compacto", False):
            self._b_ojo.configure(text="", width=30)
        else:
            self._b_ojo.configure(text="Ocultar" if self.ver_ganancia else "Mostrar",
                                  width=64)

    def refrescar(self):
        """Vuelve a leer los números (se llama después de cada venta)."""
        i = caja.indicadores_dia()
        self._valores["vendido"].configure(text=moneda(i["vendido"]))
        self._valores["ganancia"].configure(
            text=moneda(i["ganancia"]) if self.ver_ganancia else OCULTO)
        self._poner_texto_ojo()
        self._valores["digital"].configure(text=moneda(i["digital"]))
        if i["estado"] is None:                        # caja sin abrir
            # El botón «Abrir caja» ya dice que está sin abrir (y así el título
            # no queda debajo del botón en pantallas chicas).
            self._titulos["efectivo"].configure(text="Efectivo")
            self._valores["efectivo"].configure(text="—", text_color=e.COLOR_TEXTO_SUAVE)
            self._b_abrir.place(relx=1.0, x=-10, rely=0.5, anchor="e")
            self._b_cerrar.place_forget()
        else:
            cerrada = not i["abierta"]
            self._titulos["efectivo"].configure(
                text="Efectivo (caja cerrada)" if cerrada else "Efectivo")
            self._valores["efectivo"].configure(
                text=moneda(i["efectivo"]),
                text_color=e.COLOR_TEXTO_SUAVE if cerrada else e.COLOR_TEXTO)
            self._b_abrir.place_forget()
            if cerrada:
                self._b_cerrar.place_forget()
            else:
                self._b_cerrar.place(relx=1.0, x=-10, rely=0.5, anchor="e")
                self.after_idle(self._ajustar_cerrar)   # el monto pudo crecer