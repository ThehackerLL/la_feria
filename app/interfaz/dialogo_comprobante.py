"""Ventana que muestra la nota de venta del cliente y deja guardarla en PDF.

Se abre desde Ventas (apenas se cobra) y desde Ventas hechas (para una venta
de otro día). La nota se dibuja en el momento con los datos guardados de la
venta: no hay archivos acumulándose en el disco. Solo se crea un archivo si
quien atiende aprieta «Guardar PDF», y lo guarda donde él elija.
"""
import os
from tkinter import filedialog

import customtkinter as ctk

from app.interfaz import estilos as e
from app.interfaz.componentes import boton
from app.servicios import comprobante

# Lo que ocupan el título, el texto de ayuda y los botones alrededor de la
# imagen: sirve para calcular cuánto le queda a la nota sin salirse de la
# ventana del programa (que en la más chica mide 690 de alto).
_MARCO = 252
_ALTO_MINIMO, _ALTO_MAXIMO = 320, 760


class DialogoComprobante(ctk.CTkToplevel):
    """Muestra la nota de venta de una venta ya registrada."""

    def __init__(self, padre, venta_id):
        super().__init__(padre)
        self._venta_id = venta_id
        self._imagen = comprobante.imagen(venta_id)
        self._datos = comprobante.datos(venta_id)
        self.title("Nota de venta")
        self.resizable(False, False)
        self.configure(fg_color=e.COLOR_FONDO)

        cuerpo = ctk.CTkFrame(self)
        cuerpo.pack(fill="both", expand=True, padx=e.MARGEN, pady=e.MARGEN)
        ctk.CTkLabel(cuerpo, text="Nota de venta para el cliente", anchor="w",
                     font=ctk.CTkFont(size=e.TAM_SUBTITULO, weight="bold")
                     ).pack(fill="x", padx=18, pady=(16, 2))
        ctk.CTkLabel(cuerpo, anchor="w", justify="left",
                     text_color=e.COLOR_TEXTO_SUAVE,
                     text="Así se la entregas al cliente. No es boleta ni "
                          "factura."
                     ).pack(fill="x", padx=18, pady=(0, 10))

        ancho, alto = self._medidas(padre)
        ctk.CTkLabel(cuerpo, text="",
                     image=ctk.CTkImage(self._imagen, size=(ancho, alto))
                     ).pack(padx=18)

        self._error = ctk.CTkLabel(cuerpo, text="", anchor="w",
                                   text_color=e.COLOR_PELIGRO,
                                   font=ctk.CTkFont(weight="bold"))
        self._error.pack(fill="x", padx=18, pady=(8, 0))
        pie = ctk.CTkFrame(cuerpo, fg_color="transparent")
        pie.pack(fill="x", padx=18, pady=(8, 16))
        boton(pie, "Cerrar", self._cerrar, "secundario",
              ancho=110).pack(side="right")
        boton(pie, "Guardar PDF", self._guardar, "principal",
              ancho=150).pack(side="right", padx=(0, 8))

        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.bind("<Escape>", lambda _ev: self._cerrar())
        self._centrar(padre)

    def _medidas(self, padre):
        """La imagen entra siempre: se achica guardando la proporción.

        Se mide contra la ventana del programa, así que en una pantalla
        grande la nota se ve grande y en la ventana chica igual entra entera.
        """
        disponible = padre.winfo_toplevel().winfo_height() - _MARCO
        tope = max(_ALTO_MINIMO, min(_ALTO_MAXIMO, disponible))
        ancho, alto = self._imagen.size
        if alto > tope:
            ancho = round(ancho * tope / alto)
            alto = tope
        return ancho, alto

    def _guardar(self):
        nombre = f"Nota de venta {self._datos['numero']}.pdf"
        ruta = filedialog.asksaveasfilename(
            parent=self, title="Guardar la nota de venta",
            initialfile=nombre, defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf"), ("Imagen PNG", "*.png")])
        if not ruta:
            return
        try:
            if ruta.lower().endswith(".png"):
                self._imagen.save(ruta)
            else:
                self._imagen.save(ruta, "PDF", resolution=150)
        except OSError as problema:
            self._error.configure(
                text=f"No se pudo guardar ahí ({problema.strerror or problema}). "
                     "Prueba con otra carpeta.")
            return
        self._error.configure(text="")
        try:
            os.startfile(ruta)          # se abre para que lo vea y lo imprima
        except OSError:
            pass
        self._cerrar()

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

    def _cerrar(self):
        self.grab_release()
        self.destroy()


def ver_comprobante(padre, venta_id):
    """Abre la nota de venta de esa venta y espera a que se cierre."""
    if comprobante.datos(venta_id) is None:
        return False
    dialogo = DialogoComprobante(padre, venta_id)
    padre.wait_window(dialogo)
    return True
