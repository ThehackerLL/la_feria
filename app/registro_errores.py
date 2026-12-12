"""Errores inesperados: se avisan en palabras simples y se anotan en un archivo.

Las pantallas ya muestran los errores de «dato mal escrito» (ValueError). Todo
lo demás (base de datos bloqueada o dañada, un error de programación…) antes
quedaba mudo en el programa instalado. Ahora:
  - la persona ve un aviso claro (sabe que NO se guardó);
  - el detalle técnico queda en datos/errores/errores.log, para el dueño.

El archivo no crece sin control: máximo 3 archivos de 500 KB (1.5 MB en total);
al llenarse se borra el más viejo.
"""
import logging
import sys
import tkinter
from logging.handlers import RotatingFileHandler
from tkinter import messagebox

from app import config

TAMANO_MAXIMO = 500_000        # bytes por archivo
ARCHIVOS = 3                   # el actual + 2 anteriores

AVISO = ("Algo salió mal y esta acción NO se guardó.\n\n"
         "Intenta de nuevo. Si vuelve a pasar, avisa al administrador.")

_registro = logging.getLogger("la_feria.errores")


def carpeta():
    return config.DATOS_DIR / "errores"


def _preparar():
    if _registro.handlers:
        return
    carpeta().mkdir(parents=True, exist_ok=True)
    manejador = RotatingFileHandler(carpeta() / "errores.log",
                                    maxBytes=TAMANO_MAXIMO,
                                    backupCount=ARCHIVOS - 1, encoding="utf-8")
    manejador.setFormatter(logging.Formatter("%(asctime)s  %(message)s",
                                             "%Y-%m-%d %H:%M:%S"))
    _registro.addHandler(manejador)
    _registro.setLevel(logging.ERROR)
    _registro.propagate = False


def anotar(tipo, valor, rastro):
    """Guarda el error con su detalle técnico. Nunca falla."""
    try:
        _preparar()
        from app.servicios import seguridad
        usuario = seguridad.nombre_usuario() or "-"
        _registro.error("Usuario: %s", usuario, exc_info=(tipo, valor, rastro))
    except Exception:
        pass


def _avisar():
    try:
        messagebox.showerror("La Feria", AVISO)
    except Exception:
        pass


def _en_ventana(self, tipo, valor, rastro):
    """Errores dentro de la ventana (botones, teclas…)."""
    anotar(tipo, valor, rastro)
    _avisar()


def _fuera_de_ventana(tipo, valor, rastro):
    """Errores fuera de la ventana (al abrir el programa, por ejemplo)."""
    if issubclass(tipo, KeyboardInterrupt):
        sys.__excepthook__(tipo, valor, rastro)
        return
    anotar(tipo, valor, rastro)
    _avisar()


def instalar():
    """Se llama una vez al empezar: vale para todas las ventanas."""
    tkinter.Tk.report_callback_exception = _en_ventana
    sys.excepthook = _fuera_de_ventana
