"""Ventana principal: barra de pestañas arriba y la pantalla elegida debajo."""
import importlib
from datetime import date

import customtkinter as ctk

from app import config
from app.interfaz import clave_dueno, estilos as e, iconos
from app.interfaz.componentes import _Dialogo, aviso, confirmar
from app.servicios import (creditos, escala, integridad, pestanas, respaldos,
                           tienda)
from app.utilidades.formato import moneda
from app.interfaz.icono import poner_icono
from app.interfaz.supervision import SenalSupervision

# (nombre en la pestaña, módulo, clase, etapa en que se construye)
# Una pantalla solo aparece cuando su archivo ya tiene la clase escrita.
PESTANAS = [
    ("Ventas", "ventas", "PantallaVentas", "Etapa 2"),
    ("Gastos", "gastos", "PantallaGastos", "Etapa 7"),
    ("Compras", "compras", "PantallaCompras", "Etapa 1"),
    ("Inventario", "productos", "PantallaProductos", "Etapa 1"),
    ("Envíos", "envios", "PantallaEnvios", "Etapa 5"),
    ("Crédito", "creditos", "PantallaCreditos", "Etapa 5"),
    ("Proveedores", "proveedores", "PantallaProveedores", "Etapa 1"),
    ("Clientes", "clientes", "PantallaClientes", "Etapa 5"),
    ("Huella digital", "huella", "PantallaHuella", "Etapa 6"),
    ("Caja y reportes", "caja", "PantallaCaja", "Etapa 4"),
    ("Configuración", "configuracion", "PantallaConfiguracion", "Etapa 6"),
]
# Qué pestañas piden clave y cuál: ver pestanas.ROLES (se puede quitar o poner
# desde Configuración). Ventas no pide otra: ya entró con su usuario.
PESTANA_INICIAL = "Ventas"       # la pestaña que se ve al abrir el programa

_MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def _cargar_clase(modulo, clase):
    """Devuelve la clase de la pantalla, o None si todavía no está escrita."""
    ruta = f"app.interfaz.pantallas.{modulo}"
    try:
        return getattr(importlib.import_module(ruta), clase, None)
    except ModuleNotFoundError as error:
        if error.name == ruta:
            return None
        raise


class Proximamente(ctk.CTkFrame):
    """Pantalla de relleno para lo que todavía no está construido."""

    def __init__(self, padre, nombre, etapa):
        super().__init__(padre, fg_color="transparent")
        centro = ctk.CTkFrame(self, border_width=1, border_color=e.COLOR_BORDE)
        centro.place(relx=0.5, rely=0.4, anchor="center")
        ctk.CTkLabel(centro, text=nombre,
                     font=ctk.CTkFont(size=e.TAM_TITULO, weight="bold")
                     ).pack(padx=48, pady=(28, 4))
        ctk.CTkLabel(centro, text=f"Próximamente ({etapa})",
                     text_color=e.COLOR_TEXTO_SUAVE
                     ).pack(padx=48, pady=(0, 28))


class VentanaPrincipal(ctk.CTk):
    def __init__(self):
        e.aplicar_tema()
        super().__init__()
        e.configurar_tabla()
        self.title(f"{tienda.nombre()} - Sistema POS")
        poner_icono(self)
        # Tamaño que cabe en la pantalla (con el tamaño del programa elegido).
        f = self.factor_aplicado = escala.factor()
        ancho = min(1280, int(self.winfo_screenwidth() / f))
        alto = min(760, int((self.winfo_screenheight()
                             - escala.MARGEN_VERTICAL) / f))
        self.geometry(f"{ancho}x{alto}")
        self.minsize(min(1280, ancho), min(690, alto))

        self._botones = {}
        self._iconos = {}              # pestaña -> (icono normal, icono elegida)
        self._barra = None
        self._pantallas = {}
        self._activa = None
        self._desbloqueada = None      # pestaña protegida abierta ahora
        self.cerro_sesion = False      # True: vuelve a la pantalla de ingreso

        self._crear_encabezado()
        self._zona = ctk.CTkFrame(self, fg_color="transparent")
        self._zona.pack(fill="both", expand=True, padx=e.MARGEN,
                        pady=(e.ESPACIO, e.MARGEN))
        # Los avisos (componentes.Alerta) flotan arriba a la derecha de aquí.
        self.zona_avisos = self._zona
        self.mostrar(PESTANA_INICIAL)
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.after(100, self._revisar_integridad)
        self.after(200, self._respaldo_al_abrir)
        self.after(400, self._avisar_vencidas)   # cuando la ventana ya se vio

    # ------------------------------------------------------------- encabezado
    def _crear_encabezado(self):
        """Barra azul en dos filas: arriba el nombre de la tienda con la fecha,
        y a la derecha quién atiende, «Supervisión IA activa» (ver
        interfaz/supervision.py) y «Cerrar sesión»; abajo las pestañas con su icono. (En una sola
        fila no cabían en una pantalla de 1280 de ancho.)"""
        barra = ctk.CTkFrame(self, corner_radius=0, fg_color=e.COLOR_BARRA,
                             border_width=0)
        barra.pack(fill="x")
        self._barra = barra
        arriba = ctk.CTkFrame(barra, fg_color="transparent", corner_radius=0)
        arriba.pack(fill="x", padx=e.MARGEN + 4, pady=(8, 0))
        self._fila_pestanas = ctk.CTkFrame(barra, fg_color="transparent",
                                           corner_radius=0)
        self._fila_pestanas.pack(fill="x", padx=e.MARGEN, pady=(4, 8))

        self._lbl_tienda = ctk.CTkLabel(
            arriba, text=tienda.nombre(), text_color=e.COLOR_BARRA_TEXTO,
            font=ctk.CTkFont(size=e.TAM_TITULO, weight="bold"))
        self._lbl_tienda.pack(side="left")
        hoy = date.today()
        ctk.CTkLabel(arriba, text=f"{hoy.day} de {_MESES[hoy.month - 1]} de {hoy.year}",
                     text_color=e.COLOR_BARRA_TEXTO_SUAVE
                     ).pack(side="left", padx=(16, 0))
        ctk.CTkButton(
            arriba, text="Cerrar sesión", width=0, height=30,
            fg_color=e.COLOR_NEUTRO, hover_color=e.COLOR_NEUTRO_HOVER,
            text_color=e.COLOR_TEXTO, font=ctk.CTkFont(weight="bold"),
            image=iconos.icono("Cerrar sesión", e.COLOR_TEXTO), compound="left",
            command=lambda: self._cerrar(cerrar_sesion=True)
        ).pack(side="right")
        # «Atendiendo: <usuario> · hora» y «Supervisión IA activa»: Ventas le
        # pide que avise lo que queda registrado (self.supervision.avisar).
        self.supervision = SenalSupervision(arriba)
        self.supervision.pack(side="right", padx=(0, 12))

        for nombre, *_ in PESTANAS:
            # Dos colores del icono: claro sobre la barra azul y azul cuando
            # la pestaña está elegida (fondo blanco).
            self._iconos[nombre] = (
                iconos.icono(nombre, e.COLOR_BARRA_TEXTO_SUAVE),
                iconos.icono(nombre, e.COLOR_PRIMARIO))
            boton = ctk.CTkButton(
                self._fila_pestanas, text=nombre, width=0, height=e.ALTO_CONTROL,
                fg_color="transparent", hover_color=e.COLOR_BARRA_HOVER,
                text_color=e.COLOR_BARRA_TEXTO_SUAVE,
                font=ctk.CTkFont(weight="bold"),
                image=self._iconos[nombre][0], compound="left",
                command=lambda n=nombre: self.mostrar(n))
            self._botones[nombre] = boton
        self._poner_botones()
        # línea fina bajo la barra
        ctk.CTkFrame(self, height=1, corner_radius=0,
                     fg_color=e.COLOR_BORDE).pack(fill="x")

    def _poner_botones(self):
        """Coloca los botones de las pestañas en orden, sin los ocultos."""
        ocultas = pestanas.ocultas()
        for boton in self._botones.values():
            boton.pack_forget()
        for nombre, *_ in PESTANAS:
            if nombre not in ocultas:
                self._botones[nombre].pack(side="left", padx=(0, 3))

    def actualizar_pestanas(self):
        """Aplica lo elegido en Configuración → Pestañas (ocultar o mostrar)."""
        self._poner_botones()

    def actualizar_nombre(self):
        """Muestra el nombre de la tienda que se acaba de guardar."""
        nombre = tienda.nombre()
        self._lbl_tienda.configure(text=nombre)
        self.title(f"{nombre} - Sistema POS")

    # --------------------------------------------------------------- pestañas
    def mostrar(self, nombre):
        """Muestra la pantalla de la pestaña elegida (se crea la 1.ª vez).

        Las pestañas protegidas piden su clave cada vez que se
        entra desde otra pestaña; si no se escribe bien, no se cambia."""
        if pestanas.esta_oculta(nombre):
            return                      # oculta en esta PC: no se puede abrir
        rol = pestanas.rol_de(nombre)
        if rol and self._desbloqueada != nombre:
            if not clave_dueno.pedir_acceso(self, nombre, rol):
                return
        self._desbloqueada = nombre if rol else None
        if nombre not in self._pantallas:
            self._pantallas[nombre] = self._crear_pantalla(nombre)
        if self._activa is not None:
            self._pantallas[self._activa].pack_forget()
        self._pantallas[nombre].pack(fill="both", expand=True)
        self._activa = nombre
        for n, boton in self._botones.items():
            activa = (n == nombre)
            boton.configure(
                fg_color="#FFFFFF" if activa else "transparent",
                text_color=e.COLOR_PRIMARIO if activa else e.COLOR_BARRA_TEXTO_SUAVE,
                image=self._iconos[n][1 if activa else 0])
        # Si la pantalla sabe refrescarse (p. ej. el stock cambió), lo hace.
        refrescar = getattr(self._pantallas[nombre], "refrescar", None)
        if callable(refrescar):
            refrescar()

    def _crear_pantalla(self, nombre):
        for titulo, modulo, clase, etapa in PESTANAS:
            if titulo == nombre:
                pantalla = _cargar_clase(modulo, clase)
                if pantalla is None:
                    return Proximamente(self._zona, nombre, etapa)
                return pantalla(self._zona)
        raise KeyError(nombre)

    # ---------------------------------------------------------------- respaldo
    def _revisar_integridad(self):
        """Mira si la base de datos fue devuelta a una versión anterior (queda en
        Huella digital → Seguridad) y deja la marca al día. En silencio."""
        try:
            integridad.ocultar_carpeta_de_datos()
            integridad.revisar()
        except Exception:
            pass
        self._guardar_marca()

    def _guardar_marca(self):
        """Cada 5 minutos deja al día la marca de la base de datos."""
        try:
            integridad.guardar_ahora()
        except Exception:
            pass
        self.after(300000, self._guardar_marca)

    def _respaldo_al_abrir(self):
        """Si pasó más de un día sin respaldo (p. ej. la PC se apagó sin cerrar
        el programa), lo hace ahora. Solo avisa si falla."""
        try:
            respaldos.respaldar_si_toca()
        except (ValueError, OSError) as error:
            aviso(self, "No se pudo respaldar",
                  f"{error}\n\nRevisa la pestaña Configuración.")

    # ---------------------------------------------------------- cuotas vencidas
    def _avisar_vencidas(self):
        """Al abrir el programa: avisa si hay cuotas de crédito vencidas."""
        resumen = creditos.resumen_creditos()
        cuotas, clientes = resumen["cuotas_vencidas"], resumen["clientes_vencidos"]
        if not cuotas or pestanas.esta_oculta("Crédito"):
            return        # (con Crédito oculto en esta PC, el aviso no tiene a dónde llevar)
        texto = (f"Hay {cuotas} {'cuota vencida' if cuotas == 1 else 'cuotas vencidas'}"
                 f" de {clientes} {'cliente' if clientes == 1 else 'clientes'}"
                 f" por {moneda(resumen['vencido'])}.")
        dialogo = _Dialogo(self, "Cuotas vencidas", texto, [
            ("Más tarde", "secundario", False),
            ("Ver créditos", "principal", True)])
        self.wait_window(dialogo)
        if dialogo.resultado:
            self.mostrar("Crédito")

    # ----------------------------------------------------------------- cerrar
    def _cerrar(self, cerrar_sesion=False):
        """Cierra el programa (o solo la sesión, para entrar con otro usuario);
        si hay una venta sin terminar, avisa antes."""
        ventas = self._pantallas.get("Ventas")
        hay_pendientes = getattr(ventas, "tiene_pendientes", None)
        if callable(hay_pendientes) and hay_pendientes():
            if not confirmar(
                    self, "Hay una venta sin terminar",
                    "Hay una venta sin cobrar o ventas en espera. Si cierras "
                    "ahora se perderán.",
                    texto_si="Cerrar sesión" if cerrar_sesion else "Cerrar",
                    peligro=True):
                return
        self._respaldar_al_cerrar()
        try:
            integridad.guardar_ahora()
        except Exception:
            pass
        self.cerro_sesion = cerrar_sesion
        self.destroy()

    def _respaldar_al_cerrar(self):
        """Respalda si hubo cambios. Nunca impide cerrar, pero avisa si algo falló."""
        try:
            resultado = respaldos.respaldar_al_cerrar()
        except (ValueError, OSError) as error:
            aviso(self, "No se pudo respaldar",
                  f"{error}\n\nEl programa se cerrará igual. Haz un respaldo "
                  "a mano en Configuración cuando puedas.")
            return
        if resultado and resultado["extra"] == "error":
            aviso(self, "Copia extra pendiente",
                  "El respaldo se guardó en esta PC, pero no se pudo copiar a:\n"
                  f"{resultado['extra_carpeta']}\n\n¿Está conectado el USB o "
                  "disponible la carpeta de Drive?")