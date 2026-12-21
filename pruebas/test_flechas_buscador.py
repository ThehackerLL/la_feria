"""Las flechas ↓ ↑ en el buscador de Ventas (hace falta pantalla).

Se recorre la lista de resultados sin soltar el teclado: la flecha solo MARCA
la fila y Enter toma el producto marcado.
"""
import tempfile
import unittest
from pathlib import Path

from app import config

try:
    import customtkinter as ctk
    _v = ctk.CTk()
    _v.destroy()
    HAY_PANTALLA = True
except Exception:                            # sin pantalla (consola, servidor)
    HAY_PANTALLA = False


@unittest.skipUnless(HAY_PANTALLA, "hace falta una pantalla para abrir ventanas")
class PruebasFlechasBuscador(unittest.TestCase):
    def setUp(self):
        self._original = (config.DATOS_BASE, config.DATOS_DIR, config.DB_PATH)
        self.tmp = tempfile.TemporaryDirectory()
        config.DATOS_BASE = Path(self.tmp.name)
        config.DATOS_DIR = config.DATOS_BASE
        config.DB_PATH = config.DATOS_DIR / "prueba.db"
        from app.base_datos.esquema import crear_tablas
        from app.servicios import caja, inventario, seguridad
        crear_tablas()
        caja.abrir_dia(0)
        seguridad._estado["usuario"] = {"id": 1, "nombre": "Analista-Prueba"}
        self.inventario = inventario
        self.productos = [
            inventario.crear_producto(f"Polo de prueba {n}", "Polos", costo=10,
                                      precio_unidad=20, precio_mayor=15,
                                      stock=50)
            for n in range(1, 5)]

        from app.interfaz import estilos as e
        from app.interfaz.pantallas.ventas import PantallaVentas
        e.aplicar_tema()
        self.ventana = ctk.CTk()
        self.ventana.geometry("1280x700+0+0")
        self.pantalla = PantallaVentas(self.ventana)
        self.pantalla.pack(fill="both", expand=True)
        self.ventana.update()
        self.caja_buscar = self.pantalla.f_buscar.caja._entry

    def tearDown(self):
        self.ventana.update()
        self.ventana.destroy()
        config.DATOS_BASE, config.DATOS_DIR, config.DB_PATH = self._original
        self.tmp.cleanup()

    def escribir(self, texto):
        # Por el Campo, no por la caja de adentro: así se quita la ayuda gris,
        # igual que cuando alguien teclea de verdad.
        self.caja_buscar.focus_set()
        for letra in texto:
            self.pantalla.f_buscar.caja.insert("end", letra)
            self.caja_buscar.event_generate("<KeyRelease>")
        self.ventana.update()
        self.assertEqual(self.pantalla.f_buscar.obtener(), texto)

    def tecla(self, nombre):
        """Una tecla de verdad: se baja Y se suelta.

        Lo de soltarla importa: el buscador rehace la lista al soltar
        cualquier tecla, y eso borraba la fila marcada.
        """
        self.caja_buscar.event_generate(nombre)
        self.caja_buscar.event_generate(nombre.replace("<", "<KeyRelease-"))
        self.ventana.update()
        self.ventana.update_idletasks()      # deja correr el after_idle

    def marcado(self):
        id_ = self.pantalla._lista.seleccionado()
        return self.inventario.obtener_producto(int(id_)) if id_ else None

    def test_la_flecha_marca_pero_no_toma_el_producto(self):
        self.escribir("polo de prueba")
        self.assertGreaterEqual(len(self.pantalla._lista.arbol.get_children()), 4)
        self.assertIsNone(self.pantalla._producto)

        self.tecla("<Down>")
        primero = self.marcado()
        self.assertIsNotNone(primero, "la flecha no marcó ninguna fila")
        self.assertIsNone(self.pantalla._producto,
                          "la flecha no debe tomar el producto, solo marcarlo")

    def test_bajar_y_subir_recorre_la_lista(self):
        self.escribir("polo de prueba")
        self.tecla("<Down>")
        uno = self.marcado().id
        self.tecla("<Down>")
        dos = self.marcado().id
        self.assertNotEqual(uno, dos)
        self.tecla("<Up>")
        self.assertEqual(self.marcado().id, uno)

    def test_no_se_pasa_de_los_extremos(self):
        self.escribir("polo de prueba")
        for _ in range(20):                  # muchas más flechas que filas
            self.tecla("<Down>")
        ultima = self.marcado().id
        self.tecla("<Down>")
        self.assertEqual(self.marcado().id, ultima)
        for _ in range(20):
            self.tecla("<Up>")
        self.tecla("<Up>")
        primera = self.pantalla._lista.arbol.get_children()[0]
        self.assertEqual(self.marcado().id, int(primera))

    def test_el_cursor_se_queda_en_el_buscador(self):
        self.escribir("polo de prueba")
        self.tecla("<Down>")
        self.assertIs(self.ventana.focus_get(), self.caja_buscar)
        self.assertEqual(self.pantalla.f_buscar.obtener(), "polo de prueba")

    def test_enter_toma_la_fila_marcada(self):
        self.escribir("polo de prueba")
        self.tecla("<Down>")
        self.tecla("<Down>")
        marcado = self.marcado()
        self.pantalla._elegir_primero()
        self.ventana.update()
        self.assertEqual(self.pantalla._producto.id, marcado.id)
        self.assertEqual(self.pantalla.f_cantidad.obtener(), "1")

    def test_sin_marcar_nada_enter_toma_el_primero(self):
        """Lo de siempre: quien no usa las flechas no nota ningún cambio."""
        self.escribir("polo de prueba")
        self.pantalla._elegir_primero()
        self.ventana.update()
        primero = self.pantalla._lista.arbol.get_children()[0]
        self.assertEqual(self.pantalla._producto.id, int(primero))

    def test_sin_resultados_la_flecha_no_hace_nada(self):
        self.escribir("zzzzz")
        self.assertEqual(self.pantalla._lista.arbol.get_children(), ())
        self.tecla("<Down>")
        self.assertIsNone(self.marcado())


if __name__ == "__main__":
    unittest.main()
