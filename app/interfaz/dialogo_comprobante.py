"""Ventana que muestra la nota de venta del cliente, la manda o la guarda.

Se abre desde Ventas (apenas se cobra) y desde Ventas hechas (para una venta
de otro día). La nota se dibuja en el momento con los datos guardados de la
venta: no se guardan archivos salvo que se pidan.

«Enviar por WhatsApp» solo se puede si el cliente de esa venta tiene un
celular guardado (una venta a público general no tiene a quién mandarle).
Deja el PDF copiado y abre el chat; el último paso —pegar y enviar— lo hace
la persona, porque WhatsApp no deja que un programa mande mensajes solo.
"""
import os
from tkinter import filedialog

import customtkinter as ctk

from app.interfaz import estilos as e, iconos
from app.interfaz.componentes import boton
from app.servicios import comprobante, whatsapp

# La nota se ve siempre del mismo tamaño, el chico: es para mirarla un
# momento y mandarla, no para leerla a pantalla completa. Solo se achica más
# si la ventana del programa fuera todavía más baja que la mínima (690).
_MARCO = 252            # lo que ocupan el título, la ayuda y los botones
_ALTO_NOTA = 430        # alto de la imagen de la nota, en puntos
_ALTO_MINIMO = 320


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

        self._error = ctk.CTkLabel(cuerpo, text="", anchor="w", justify="left",
                                   wraplength=ancho - 20,
                                   font=ctk.CTkFont(weight="bold"))
        self._error.pack(fill="x", padx=18, pady=(8, 0))
        pie = ctk.CTkFrame(cuerpo, fg_color="transparent")
        pie.pack(fill="x", padx=18, pady=(8, 16))
        boton(pie, "Cerrar", self._cerrar, "secundario",
              ancho=100).pack(side="right")
        boton(pie, "Guardar PDF", self._guardar, "secundario",
              ancho=140).pack(side="right", padx=(0, 8))
        self._b_whatsapp = boton(pie, "Enviar por WhatsApp", self._enviar,
                                 "ok", ancho=190)
        self._b_whatsapp.pack(side="right", padx=(0, 8))
        self._preparar_whatsapp()
        whatsapp.preparar()      # mientras se mira la nota, se va averiguando

        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.bind("<Escape>", lambda _ev: self._cerrar())
        self._centrar(padre)

    # ------------------------------------------------------------- WhatsApp
    def _preparar_whatsapp(self):
        """Apaga el botón y dice por qué, cuando no se le puede mandar."""
        telefono = self._datos["cliente_telefono"]
        if not telefono:
            motivo = ("Esta venta no tiene cliente con teléfono, así que no "
                      "hay a quién mandársela. Guárdala en PDF.")
        elif not whatsapp.es_celular(telefono):
            motivo = (f"El teléfono del cliente ({telefono}) no es un celular: "
                      "WhatsApp solo funciona con celulares.")
        else:
            # Se avisa antes de apretar: al abrirse, WhatsApp tapa el
            # programa y este cartel ya no se vería.
            self._avisar("Al enviar se abre WhatsApp con el mensaje escrito. "
                         "Ahí pega el PDF con Ctrl+V y dale Enter.",
                         e.COLOR_TEXTO_SUAVE)
            return
        # Apagado y además gris: un botón verde apagado sigue pareciendo que
        # se puede apretar.
        self._b_whatsapp.configure(state="disabled", fg_color=e.COLOR_NEUTRO,
                                   hover_color=e.COLOR_NEUTRO,
                                   text_color=e.COLOR_TEXTO_SUAVE)
        iconos.marcar(self._b_whatsapp, "Enviar por WhatsApp",
                      e.COLOR_TEXTO_SUAVE)
        self._avisar(motivo, e.COLOR_TEXTO_SUAVE)

    def _mensaje(self):
        """El texto que va escrito en el chat, antes de pegar el PDF."""
        d = self._datos
        return (f"Hola. Le mandamos su nota de venta {d['numero']} de "
                f"{d['tienda']['nombre']}. ¡Gracias por su compra!")

    def _enviar(self):
        try:
            pdf, _png = comprobante.archivos(self._venta_id)
        except (OSError, ValueError) as problema:
            self._avisar(f"No se pudo preparar el PDF ({problema}).",
                         e.COLOR_PELIGRO)
            return
        copiado = whatsapp.copiar_archivo(pdf)
        try:
            donde = whatsapp.abrir_chat(self._datos["cliente_telefono"],
                                        self._mensaje())
        except ValueError as problema:
            self._avisar(str(problema), e.COLOR_PELIGRO)
            return
        programa = ("WhatsApp" if donde == "app"
                    else "WhatsApp Web en el navegador")
        if copiado:
            self._avisar(f"Se abrió {programa} con el mensaje escrito. El PDF "
                         "quedó copiado: pega con Ctrl+V y dale Enter.",
                         e.COLOR_OK)
        else:
            self._avisar(f"Se abrió {programa} con el mensaje escrito, pero el "
                         f"PDF no se pudo copiar. Está en:\n{pdf}",
                         e.COLOR_AVISO)

    def _avisar(self, texto, color):
        self._error.configure(text=texto, text_color=color)

    def _medidas(self, padre):
        """La imagen entra siempre: se achica guardando la proporción.

        Mide igual en pantalla grande y chica; solo cede si la ventana del
        programa no le da ni eso.
        """
        disponible = padre.winfo_toplevel().winfo_height() - _MARCO
        tope = max(_ALTO_MINIMO, min(_ALTO_NOTA, disponible))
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
            self._avisar(f"No se pudo guardar ahí "
                         f"({problema.strerror or problema}). Prueba con otra "
                         "carpeta.", e.COLOR_PELIGRO)
            return
        self._avisar("", e.COLOR_TEXTO_SUAVE)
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
