"""Pruebas de la búsqueda de productos (Inventario, Ventas, Compras): base temporal."""
import tempfile
import unittest
from pathlib import Path

from app import config
from app.base_datos.esquema import crear_tablas
from app.servicios import inventario


class PruebasBusqueda(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._original = (config.DATOS_DIR, config.DB_PATH)
        config.DATOS_DIR = Path(self.tmp.name)
        config.DB_PATH = config.DATOS_DIR / "prueba.db"
        crear_tablas()
        # Varios productos antes, para que los códigos lleguen a PAN-016
        for i in range(10):
            inventario.crear_producto(f"Jean modelo {chr(65 + i)}", "Pantalones",
                                      costo=30, precio_unidad=60)
        for talla in (0, 2, 4, 6, 8, 10):
            inventario.crear_producto(f"Pantalón de bebé talla {talla}", "Pantalones",
                                      costo=8, precio_unidad=15, precio_mayor=12)
        inventario.crear_producto("Calzón niña estampado 2-4 años", "Calzones",
                                  costo=1.2, precio_unidad=3)
        inventario.crear_producto("Boxer caballero talla XL", "Calzones",
                                  costo=2.5, precio_unidad=6)
        inventario.crear_producto("Boxer caballero talla L", "Calzones",
                                  costo=2.5, precio_unidad=6)

    def tearDown(self):
        config.DATOS_DIR, config.DB_PATH = self._original
        self.tmp.cleanup()

    def nombres(self, texto):
        return [p.nombre for p in inventario.buscar_productos(texto)]

    def test_cada_talla_encuentra_solo_la_suya(self):
        for talla in (0, 2, 4, 6, 8, 10):
            with self.subTest(talla=talla):
                self.assertEqual(self.nombres(f"pantalon de bebe talla {talla}"),
                                 [f"Pantalón de bebé talla {talla}"])

    def test_el_cero_no_se_confunde_con_el_diez_ni_con_el_codigo(self):
        self.assertEqual(self.nombres("talla 0"), ["Pantalón de bebé talla 0"])
        self.assertEqual(self.nombres("bebe 0"), ["Pantalón de bebé talla 0"])

    def test_el_seis_no_trae_el_codigo_pan_016(self):
        self.assertEqual(self.nombres("pantalon bebe 6"), ["Pantalón de bebé talla 6"])

    def test_palabras_por_el_comienzo_y_sin_tildes(self):
        self.assertEqual(len(self.nombres("bebe")), 6)
        self.assertEqual(len(self.nombres("pantal")), 16)
        self.assertEqual(self.nombres("pantalón bebé talla 4"),
                         self.nombres("pantalon bebe talla 4"))

    def test_de_y_la_no_cuentan(self):
        self.assertEqual(self.nombres("pantalon de bebe talla 8"),
                         self.nombres("pantalon bebe talla 8"))

    def test_codigo_completo_y_su_comienzo(self):
        codigo = inventario.buscar_por_nombre("Pantalón de bebé talla 10").codigo
        self.assertEqual(self.nombres(codigo), ["Pantalón de bebé talla 10"])
        self.assertGreater(len(self.nombres(codigo[:-1])), 1)

    def test_tallas_con_letras_y_rangos(self):
        self.assertEqual(self.nombres("boxer xl"), ["Boxer caballero talla XL"])
        self.assertEqual(self.nombres("boxer talla l"), ["Boxer caballero talla L"])
        self.assertEqual(self.nombres("2-4"), ["Calzón niña estampado 2-4 años"])

    def test_vacio_trae_todos(self):
        self.assertEqual(len(self.nombres("")), 19)


if __name__ == "__main__":
    unittest.main()
