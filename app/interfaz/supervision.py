"""Señal de supervisión (barra azul de arriba, junto a «Cerrar sesión»).

Dos cápsulas:
- «Atendiendo: <vendedor> · 3:42 pm»: el nombre de quien vende y la hora.
- «● Supervisión IA activa» con el «ojo IA» (ver ojo_ia.py) y un punto rojo
  que late, como una cámara grabando. El ojo (solo el ojo, sin circuitos)
  es chico, oscuro y serio, y
  SIEMPRE mira de frente al vendedor (un ojo que mira a otro lado vigila
  menos); solo parpadea de vez en cuando, cada 20 a 40 segundos al azar.
- Al cobrar, la pupila se dilata y vuelve, y el ojo parpadea. Al quitar un
  producto o poner un descuento, además, mientras se dilata mira hacia la
  venta (abajo) y luego vuelve a mirar al vendedor: «te vi» (`reaccionar()`).
  Los avisos ponen la cápsula roja o verde y dicen qué quedó registrado
  («Registrado: quitaste …», «Registrado: Vendiste: «…»»).
Lo que dice es cierto: esas acciones se anotan en el registro sellado
(ver servicios/vigilancia.py) y el dueño las ve en Huella digital → Seguridad.
"""
import random
from datetime import datetime

import customtkinter as ctk

from app.interfaz import estilos as e, iconos, ojo_ia
from app.servicios import seguridad

TEXTO_NORMAL = "Supervisión IA activa"
LATIDO_MS = 800            # cada cuánto cambia el punto rojo
RELOJ_MS = 15000           # cada cuánto se actualiza la hora
AVISO_MS = 5000            # cuánto dura un aviso en la cápsula
LARGO_NOMBRE = 18
PRIMER_GESTO_MS = 3000     # el primer parpadeo, poco después de abrir
PREPARAR_MS = 1200         # cuándo empezar a dibujar los cuadros de antemano
PAUSA_PREPARAR_MS = 250    # descanso entre una animación y la siguiente
GESTO_MS = (20000, 40000)  # luego, un parpadeo suelto cada 20 a 40 s (al azar)
ALTO_OJO = 16              # solo el ojo, chico: se ve sin llamar la atención
COLOR_OJO = e.COLOR_TEXTO      # todo el ojo de un solo color, oscuro y serio
_COLORES = dict(linea=COLOR_OJO, acento=COLOR_OJO)
CUADRO_MS = 1000 // ojo_ia.CUADROS_POR_SEGUNDO
_ROJO_SUAVE = "#F2B8B3"    # el punto rojo «apagado» del latido


def hora_corta(ahora=None):
    """'3:42 pm', como se dice en Perú."""
    ahora = ahora or datetime.now()
    hora = ahora.hour % 12 or 12
    return f"{hora}:{ahora.minute:02d} {'am' if ahora.hour < 12 else 'pm'}"


def _capsula(padre):
    return ctk.CTkFrame(padre, fg_color=e.COLOR_TARJETA, corner_radius=14,
                        border_width=1, border_color=e.COLOR_BORDE, height=30)


class SenalSupervision(ctk.CTkFrame):
    def __init__(self, padre):
        super().__init__(padre, fg_color="transparent")
        pequeno = ctk.CTkFont(size=e.TAM_PEQUENO)
        negrita = ctk.CTkFont(size=e.TAM_PEQUENO, weight="bold")

        # Cápsula 1: quién atiende y la hora
        quien = _capsula(self)
        quien.pack(side="left", padx=(0, 8))
        ctk.CTkLabel(quien, text="", width=18, height=22,
                     image=iconos.icono("Cliente", e.COLOR_PRIMARIO, tamano=15)
                     ).pack(side="left", padx=(12, 4), pady=2)
        ctk.CTkLabel(quien, text="Atendiendo:", height=22, font=pequeno,
                     text_color=e.COLOR_TEXTO_SUAVE).pack(side="left")
        self._nombre = ctk.CTkLabel(quien, text="", height=22, font=negrita,
                                    text_color=e.COLOR_TEXTO)
        self._nombre.pack(side="left", padx=(4, 0))
        self._hora = ctk.CTkLabel(quien, text="", height=22, font=pequeno,
                                  text_color=e.COLOR_TEXTO_SUAVE)
        self._hora.pack(side="left", padx=(0, 12))

        # Cápsula 2: la supervisión (punto que late + ojo + texto)
        self._ojo = _capsula(self)
        self._ojo.pack(side="left")
        self._punto = ctk.CTkLabel(self._ojo, text="●", width=10, height=22,
                                   font=ctk.CTkFont(size=e.TAM_PEQUENO + 2),
                                   text_color=e.COLOR_PELIGRO)
        self._punto.pack(side="left", padx=(12, 4), pady=2)
        # El ojo quieto; los cuadros del movimiento y de la pupila se dibujan
        # poco después de abrir (ver _preparar_cuadros), para que la primera
        # venta no se lleve ese trabajo encima.
        self._quieto = ojo_ia.imagen(ALTO_OJO, **_COLORES)
        self._cuadros = None          # el movimiento de siempre
        self._dilatar = {}            # la pupila que se dilata (y si mira la venta)
        self._ocupado_hasta = 0       # mientras reacciona, no hace su ronda
        self._paso = 0                # cambia en cada animación nueva
        self._icono_ojo = ctk.CTkLabel(
            self._ojo, text="", height=ALTO_OJO,
            width=round(ALTO_OJO * ojo_ia.PROPORCION),
            image=self._quieto)
        self._icono_ojo.pack(side="left", padx=(0, 6), pady=2)
        self._texto = ctk.CTkLabel(self._ojo, text=TEXTO_NORMAL, height=22,
                                   font=negrita, text_color=e.COLOR_TEXTO)
        self._texto.pack(side="left", padx=(0, 12))

        self._encendido = True
        self._tarea_aviso = None
        self._latir()
        self._reloj()
        self._tarea_gesto = self.after(PRIMER_GESTO_MS, self._gesto)
        self.after(PREPARAR_MS, self._preparar_cuadros)

    # ------------------------------------------------------------ animación
    def _preparar_cuadros(self, cuales=None):
        """Dibuja de antemano los cuadros de cada movimiento del ojo.

        Cada animación son unos 30 dibujos y cuesta un cuarto de segundo.
        Hacerlo cuando toca significaba ese tirón justo al cobrar la primera
        venta; hecho acá, al abrir, no se nota. Va de a uno, con una pausa
        entre medio, para no congelar la pantalla mientras tanto.
        """
        if not self.winfo_exists():
            return
        if cuales is None:
            cuales = ["parpadeo", False, True]      # False/True: mirar la venta
        if not cuales:
            return
        cual, resto = cuales[0], cuales[1:]
        if cual == "parpadeo":
            if self._cuadros is None:
                self._cuadros = self._dibujar(ojo_ia.parpadeo())
        elif cual not in self._dilatar:
            self._dilatar[cual] = self._dibujar(ojo_ia.dilatar(cual))
        if resto:
            self.after(PAUSA_PREPARAR_MS, lambda: self._preparar_cuadros(resto))

    def _dibujar(self, valores):
        return [ojo_ia.imagen(ALTO_OJO, **_COLORES, **v) for v in valores]

    def _latir(self):
        if not self.winfo_exists():
            return
        self._encendido = not self._encendido
        self._punto.configure(text_color=e.COLOR_PELIGRO if self._encendido
                              else _ROJO_SUAVE)
        self.after(LATIDO_MS, self._latir)

    def _reloj(self):
        if not self.winfo_exists():
            return
        nombre = seguridad.nombre_usuario() or "—"
        if len(nombre) > LARGO_NOMBRE:
            nombre = nombre[:LARGO_NOMBRE - 1] + "…"
        self._nombre.configure(text=nombre)
        self._hora.configure(text=f" · {hora_corta()}")
        self.after(RELOJ_MS, self._reloj)

    def _gesto(self):
        """Hace el movimiento completo (unos 3 segundos) y espera un rato."""
        if not self.winfo_exists():
            return
        if self._cuadros is None:          # si todavía no se prepararon
            self._cuadros = self._dibujar(ojo_ia.parpadeo())
        espera = random.randint(*GESTO_MS)
        if self.tk.call("clock", "milliseconds") >= self._ocupado_hasta:
            self._animar(self._cuadros)
            espera += len(self._cuadros) * CUADRO_MS
        self._tarea_gesto = self.after(espera, self._gesto)

    def _animar(self, cuadros):
        """Pasa los cuadros uno tras otro; al final queda quieto, de frente."""
        self._paso += 1
        paso = self._paso

        def siguiente(i):
            if not self.winfo_exists() or paso != self._paso:
                return                # empezó otra animación
            if i >= len(cuadros):
                if self._quieto is not None:
                    self._icono_ojo.configure(image=self._quieto)
                return
            if cuadros[i] is not None:
                self._icono_ojo.configure(image=cuadros[i])
            self.after(CUADRO_MS, lambda: siguiente(i + 1))
        siguiente(0)

    def reaccionar(self, mirar_venta=False):
        """La pupila se dilata y vuelve, y el ojo parpadea (cobrar, quitar,
        descuento). mirar_venta=True (quitar, descuento): mientras se dilata
        mira hacia la venta y luego vuelve a mirarte de frente."""
        if mirar_venta not in self._dilatar:   # si todavía no se prepararon
            self._dilatar[mirar_venta] = self._dibujar(
                ojo_ia.dilatar(mirar_venta))
        cuadros = self._dilatar[mirar_venta]
        duracion = len(cuadros) * CUADRO_MS
        self._ocupado_hasta = self.tk.call("clock", "milliseconds") + duracion
        self._animar(cuadros)
        # Después de la reacción (y su parpadeo) vuelve a contar el tiempo
        # hasta el próximo parpadeo suelto.
        if self._tarea_gesto is not None:
            self.after_cancel(self._tarea_gesto)
        self._tarea_gesto = self.after(duracion + random.randint(*GESTO_MS),
                                       self._gesto)

    # ------------------------------------------------------------ avisos
    def avisar(self, texto, tipo="error", dilatar=False, mirar_venta=False):
        """Muestra un momento lo que quedó registrado: tipo 'error' (rojo) o
        'ok' (verde, por ejemplo «Registrado: Vendiste: «…»»). dilatar=True: además la
        pupila se dilata."""
        if dilatar:
            self.reaccionar(mirar_venta)
        if not texto:
            return
        fondo, color = ((e.COLOR_OK_FONDO, e.COLOR_OK) if tipo == "ok"
                        else (e.COLOR_PELIGRO_FONDO, e.COLOR_PELIGRO))
        self._ojo.configure(fg_color=fondo, border_color=color)
        for parte in (self._punto, self._icono_ojo, self._texto):
            parte.configure(fg_color=fondo)
        self._texto.configure(text=texto, text_color=color)
        if self._tarea_aviso is not None:
            self.after_cancel(self._tarea_aviso)
        self._tarea_aviso = self.after(AVISO_MS, self._normal)

    def _normal(self):
        self._tarea_aviso = None
        self._ojo.configure(fg_color=e.COLOR_TARJETA, border_color=e.COLOR_BORDE)
        for parte in (self._punto, self._icono_ojo, self._texto):
            parte.configure(fg_color=e.COLOR_TARJETA)
        self._texto.configure(text=TEXTO_NORMAL, text_color=e.COLOR_TEXTO)
