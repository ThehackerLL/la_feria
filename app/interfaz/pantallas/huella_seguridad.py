"""Huella digital → Seguridad: quién intentó entrar, qué se cambió y qué llama la atención.

Muestra cada intento (bien o mal) de ingresar al programa, de escribir una
clave del programa (con la ventana donde lo hizo) y de usar la clave de
recuperación, y además cada CAMBIO hecho en Configuración (quién creó un
usuario, quién le quitó la clave a una pestaña...). Lo que hizo el vendedor
en Ventas (quitar un producto, bajar un precio…) está en la vista «Acción».
Arriba, cinco tarjetas del periodo elegido y, debajo, las
«señales»: frases claras cuando algo parece un intento de averiguar una clave
(muchos fallos, acertar tras fallar, probar varios lugares o usuarios, un
usuario que no existe, intentos de madrugada).
Lo anotado no se puede borrar ni cambiar; si alguien lo edita por fuera, sale
un aviso rojo.
Columnas: Fecha y hora, Quién, Dónde, Qué pasó, Gravedad (Alta, Atención,
Normal: la misma que el color de la fila), Fallos del día, Horario y Detalle.
La más nueva va primero (hoy, después ayer…).
"""
import customtkinter as ctk

from app.interfaz import estilos as e, iconos
from app.interfaz.componentes import Tabla, TarjetaResumen
from app.servicios import accesos
from app.utilidades.formato import entero

_COLUMNAS = [
    ("fecha", "Fecha y hora", 135, "w"),
    ("usuario", "Quién", 170, "w"),
    ("lugar", "Dónde", 210, "w"),
    ("paso", "Qué pasó", 95, "w"),
    ("gravedad", "Gravedad", 90, "w"),
    ("fallos", "Fallos del día", 110, "center"),
    ("horario", "Horario", 130, "w"),
    ("nota", "Detalle", 330, "w", True),     # la que se estira: se lee completa
]
_PASO = {"acierto": "Entró", "fallo": "Falló", "bloqueado": "Bloqueado",
         "alerta": "ALERTA", "cambio": "Cambio", "accion": "Acción"}
_MAX_SENALES = 3


# Gravedad de cada fila (la misma que su color): se puede leer y ordenar.
_GRAVEDAD = {"peligro": "Alta", "aviso": "Atención", "": "Normal"}


def _detalle(f):
    """El motivo o lo que pasó, siempre con mayúscula al inicio (así la
    columna se lee pareja): «Contraseña incorrecta», «Clave de
    administración», «Fuera de horario», «Acertó tras 7 fallos»…"""
    texto = (f["nota"] or f["detalle"] or "").strip()
    return texto[:1].upper() + texto[1:] if texto else "-"


def _fecha_hora(texto):
    """'2026-11-02 14:40:05' -> '02/11/2026 14:40'."""
    dia, _, hora = str(texto).partition(" ")
    a, m, d = (dia.split("-") + ["", "", ""])[:3]
    return f"{d}/{m}/{a} {hora[:5]}".strip()


class PantallaSeguridad(ctk.CTkFrame):
    def __init__(self, padre):
        super().__init__(padre, fg_color="transparent")
        self._periodo = "7 días"
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", pady=(0, e.ESPACIO))
        self._b_periodo = {}
        for p in accesos.PERIODOS:
            b = ctk.CTkButton(fila, text=p.capitalize(), width=100,
                              height=e.ALTO_CONTROL, font=ctk.CTkFont(weight="bold"),
                              command=lambda x=p: self._elegir(x))
            b.pack(side="left", padx=(0, 8))
            self._b_periodo[p] = b
        self._cuenta = ctk.CTkLabel(fila, text="", text_color=e.COLOR_TEXTO_SUAVE)
        self._cuenta.pack(side="left", padx=(8, 0))
        # Filtros de la tabla: «Fallos» y «Cambio». Marcados juntos
        # muestran todo lo marcado; ninguno marcado = todo. (Lo que hizo el
        # vendedor en Ventas está aparte, en la vista «Acción».)
        self._cambio = ctk.CTkCheckBox(fila, text="Cambio", command=self.refrescar)
        self._cambio.pack(side="right")
        self._solo_fallos = ctk.CTkCheckBox(fila, text="Fallos",
                                            command=self.refrescar)
        self._solo_fallos.pack(side="right", padx=(0, 12))
        tarjetas = ctk.CTkFrame(self, fg_color="transparent")
        tarjetas.pack(fill="x", pady=(0, e.ESPACIO))
        self._t = {}
        _TARJETAS = [("fallos", "Intentos fallidos"),
                     ("bloqueos", "Con el programa bloqueado"),
                     ("aciertos", "Entradas correctas"),
                     ("cambios", "Cambios hechos"),
                     ("senales", "Gravedad alta")]
        for i, (clave, titulo) in enumerate(_TARJETAS):
            tarjetas.grid_columnconfigure(i, weight=1, uniform="tarjeta")
            t = TarjetaResumen(tarjetas, titulo)
            t.grid(row=0, column=i, sticky="ew",
                   padx=(0 if i == 0 else e.ESPACIO // 2,
                         0 if i == len(_TARJETAS) - 1 else e.ESPACIO // 2))
            self._t[clave] = t
        self._caja = ctk.CTkFrame(self, fg_color="transparent")
        self._caja.pack(fill="x", pady=(0, e.ESPACIO))
        self._alerta = ctk.CTkLabel(
            self, text="", anchor="w", justify="left", wraplength=900,
            fg_color=e.COLOR_PELIGRO_FONDO, text_color=e.COLOR_PELIGRO,
            corner_radius=e.RADIO, font=ctk.CTkFont(weight="bold"))
        self.tabla = Tabla(self, _COLUMNAS, alto=12, scroll_x=True)
        self.tabla.pack(fill="both", expand=True)

    def _elegir(self, periodo):
        self._periodo = periodo
        self.refrescar()

    def _dibujar_senales(self, senales):
        for hijo in self._caja.winfo_children():
            hijo.destroy()
        if not senales:
            self._etiqueta("Sin señales raras en este periodo.",
                           e.COLOR_OK, e.COLOR_OK_FONDO)
            return
        for s in senales[:_MAX_SENALES]:
            grave = s["nivel"] == "peligro"
            self._etiqueta(s["texto"],
                           e.COLOR_PELIGRO if grave else e.COLOR_AVISO,
                           e.COLOR_PELIGRO_FONDO if grave else e.COLOR_AVISO_FONDO)
        resto = len(senales) - _MAX_SENALES
        if resto > 0:
            self._etiqueta(f"Y {resto} señal{'es' if resto > 1 else ''} más "
                           "(mira las filas marcadas de la tabla).",
                           e.COLOR_TEXTO_SUAVE, "transparent")

    def _etiqueta(self, texto, color, fondo):
        ctk.CTkLabel(self._caja, text=f"  {texto}  ", anchor="w", justify="left",
                     wraplength=1000, fg_color=fondo, text_color=color,
                     corner_radius=e.RADIO, font=ctk.CTkFont(weight="bold")
                     ).pack(fill="x", pady=(0, 4))

    def refrescar(self):
        for clave, b in self._b_periodo.items():
            activo = clave == self._periodo
            b.configure(fg_color=e.COLOR_PRIMARIO if activo else e.COLOR_NEUTRO,
                        hover_color=e.COLOR_PRIMARIO_HOVER if activo else e.COLOR_NEUTRO_HOVER,
                        text_color="#FFFFFF" if activo else e.COLOR_TEXTO)
            iconos.periodo(b, clave, activo)
        filas, senales = accesos.analizar(accesos.listar(self._periodo))
        filas = [f for f in filas if f["tipo"] != "caja"]   # van en «Acción»
        r = accesos.totales(filas)
        self._t["fallos"].actualizar(entero(r["fallos"]),
                                     e.COLOR_AVISO if r["fallos"] else None)
        self._t["bloqueos"].actualizar(entero(r["bloqueados"]),
                                       e.COLOR_PELIGRO if r["bloqueados"] else None)
        self._t["aciertos"].actualizar(entero(r["aciertos"]))
        self._t["cambios"].actualizar(entero(r["cambios"]))
        # Gravedad alta: las filas en rojo del periodo (se pueden contar en la tabla).
        altas = sum(1 for f in filas if f["color"] == "peligro")
        self._t["senales"].actualizar(entero(altas),
                                      e.COLOR_PELIGRO if altas else None)
        # Las frases de señales ya no se muestran: la tabla (Gravedad, Fallos
        # del día, Horario y el color) dice lo mismo, fila por fila.
        self._caja.pack_forget()
        quiere = set()
        if self._solo_fallos.get():
            quiere |= {"fallo", "bloqueado", "alerta"}
        if self._cambio.get():
            quiere.add("cambio")
        mostrar = [f for f in filas if f["resultado"] in quiere] if quiere else filas
        self.tabla.cargar([
            (f["id"], (_fecha_hora(f["fecha"]), f["usuario"], f["lugar"],
                       _PASO[f["resultado"]], _GRAVEDAD[f["color"]],
                       f.get("fallos_dia", ""),
                       "Fuera de horario" if f.get("fuera_horario") else "-",
                       _detalle(f)),
             f["color"])
            for f in mostrar])
        n = len(mostrar)
        texto = f"{n} {'registro' if n == 1 else 'registros'}"
        if len(filas) >= accesos.LIMITE:
            texto += f" (se muestran los últimos {accesos.LIMITE})"
        self._cuenta.configure(text=texto)
        malo = accesos.verificar()
        if malo is None:
            self._alerta.pack_forget()
        else:
            self._alerta.configure(
                text=f"  ATENCIÓN: este registro fue modificado fuera del programa "
                     f"(línea {malo}). Los datos pueden no ser confiables.  ")
            self._alerta.pack(fill="x", pady=(0, e.ESPACIO), before=self.tabla)