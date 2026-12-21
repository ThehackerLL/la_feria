"""Pruebas del Campo de texto: la caja con su etiqueta y su ayuda gris.

Abren una ventana de verdad (hace falta pantalla). Si no hay, se saltan.
"""
import unittest

try:
    import customtkinter as ctk
    from app.interfaz import estilos as e
    from app.interfaz.componentes import Campo
    _ventana = ctk.CTk()
    _ventana.destroy()
    HAY_PANTALLA = True
except Exception:                            # sin pantalla (consola, servidor)
    HAY_PANTALLA = False


@unittest.skipUnless(HAY_PANTALLA, "hace falta una pantalla para abrir ventanas")
class PruebasCampo(unittest.TestCase):
    def setUp(self):
        e.aplicar_tema()
        self.ventana = ctk.CTk()
        self.ventana.geometry("400x120+0+0")
        self.campo = Campo(self.ventana, "Buscar", ancho=320,
                           ayuda="Código, nombre o categoría")
        self.campo.pack()
        self.ventana.update()

    def tearDown(self):
        # CustomTkinter deja un «after» para el icono de la barra de título;
        # si se cierra la ventana antes, Tk se queja en la consola.
        self.ventana.update()
        self.ventana.update_idletasks()
        self.ventana.destroy()

    def escrito(self):
        """Lo que se VE en la caja, aunque el programa lea otra cosa."""
        return self.campo.caja._entry.get()

    def test_la_ayuda_no_se_mete_en_la_caja_al_repetirla(self):
        """El caso que rompía la búsqueda de Inventario.

        La pantalla se refresca con cada tecla y vuelve a poner la ayuda. Si
        en ese momento la caja está vacía, CustomTkinter escribe la ayuda
        DENTRO: lo que se teclee después se le pega detrás y el programa lee
        la caja vacía.
        """
        self.campo.caja.focus_set()
        self.campo.caja.insert("end", "pol")
        self.ventana.update()
        self.assertEqual(self.campo.obtener(), "pol")

        self.campo.caja.delete(0, "end")          # el vendedor borra para
        self.ventana.update()                     # buscar otra cosa
        self.campo.poner_ayuda("Código, nombre o categoría")
        self.ventana.update()
        self.assertEqual(self.escrito(), "", "la ayuda se metió en la caja")

        self.campo.caja._entry.insert("end", "c")
        self.ventana.update()
        self.assertEqual(self.escrito(), "c")
        self.assertEqual(self.campo.obtener(), "c")

    def test_cambiar_la_ayuda_no_pisa_lo_escrito(self):
        self.campo.caja.focus_set()
        self.campo.caja.insert("end", "camisa")
        self.ventana.update()
        self.campo.poner_ayuda("Código: 934, pan934, PAN-934")
        self.ventana.update()
        self.assertEqual(self.campo.obtener(), "camisa")

    def test_la_ayuda_sigue_viéndose_con_la_caja_vacía(self):
        self.assertEqual(self.escrito(), "Código, nombre o categoría")
        self.assertEqual(self.campo.obtener(), "")

    def test_poner_etiqueta_cambia_el_texto_de_arriba(self):
        self.campo.poner_etiqueta("Buscar por código (F2)")
        self.assertEqual(self.campo.etiqueta.cget("text"),
                         "Buscar por código (F2)")


if __name__ == "__main__":
    unittest.main()
