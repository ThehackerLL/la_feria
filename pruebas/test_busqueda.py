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
        self._original = (config.DATOS_BASE, config.DATOS_DIR, config.DB_PATH)
        # También DATOS_BASE: ahí vive ajustes.json, con el modo de búsqueda.
        # Sin esto las pruebas leían el ajuste real de esta PC y cambiaban de
        # resultado según cómo estuviera puesto el programa.
        config.DATOS_BASE = Path(self.tmp.name)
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
        config.DATOS_BASE, config.DATOS_DIR, config.DB_PATH = self._original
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

    def test_codigo_completo_trae_solo_ese(self):
        codigo = inventario.buscar_por_nombre("Pantalón de bebé talla 10").codigo
        self.assertEqual(self.nombres(codigo), ["Pantalón de bebé talla 10"])
        self.assertEqual(self.nombres(codigo.lower()),
                         ["Pantalón de bebé talla 10"])
        # El prefijo solo (sin número) trae a toda la familia
        prefijo = codigo.split("-")[0]
        self.assertGreater(len(self.nombres(prefijo)), 1)

    def test_el_codigo_no_trae_otros_con_ese_numero_en_el_nombre(self):
        """«POL-001» trae ese y nada más, aunque otros nombres lleven un 1."""
        inventario.crear_producto("Polo Basico de varon 20 al 1", "Polos",
                                  costo=18, precio_unidad=30, precio_mayor=18,
                                  stock=28, codigo="POL-001")
        inventario.crear_producto("Polo Basico cuello V - 30 al 1", "Polos",
                                  costo=12, precio_unidad=20, precio_mayor=15,
                                  stock=45, codigo="POL-003")
        inventario.crear_producto("Polo Manga larga - Yerssi 24 al 1", "Polos",
                                  costo=20, precio_unidad=40, precio_mayor=24,
                                  stock=5, codigo="POL-016")
        self.assertEqual(self.nombres("POL-001"),
                         ["Polo Basico de varon 20 al 1"])
        self.assertEqual(self.nombres("pol-016"),
                         ["Polo Manga larga - Yerssi 24 al 1"])
        # El comienzo del código sí trae a todos los de esa familia
        self.assertEqual(len(self.nombres("POL-0")), 3)
        # Y buscar por nombre sigue funcionando igual
        self.assertEqual(len(self.nombres("polo basico")), 2)

    def test_un_numero_con_ceros_adelante_es_un_codigo(self):
        """«002» busca códigos, no la talla 2: nadie escribe «talla 002»."""
        dos = inventario.buscar_por_nombre("Pantalón de bebé talla 2")
        numero = dos.codigo.split("-")[1]          # los dígitos de su código
        self.assertEqual(self.nombres(numero), ["Pantalón de bebé talla 2"])
        # La talla 2 se sigue buscando escribiendo 2, no sus dígitos
        self.assertIn("Pantalón de bebé talla 2", self.nombres("talla 2"))

    def test_tallas_con_letras_y_rangos(self):
        self.assertEqual(self.nombres("boxer xl"), ["Boxer caballero talla XL"])
        self.assertEqual(self.nombres("boxer talla l"), ["Boxer caballero talla L"])
        self.assertEqual(self.nombres("2-4"), ["Calzón niña estampado 2-4 años"])

    def test_solo_numeros_busca_el_codigo(self):
        """Quien solo teclea números quiere el código, no la talla."""
        pan0 = inventario.buscar_por_nombre("Pantalón de bebé talla 0")
        numero = pan0.codigo.split("-")[1]
        self.assertEqual(self.nombres(numero), [pan0.nombre])
        # a medio escribir también encuentra (por el comienzo del número)
        self.assertIn(pan0.nombre, self.nombres(numero[:2]))
        self.assertIn(pan0.nombre, self.nombres(numero[:1]))
        # y la talla se busca con su palabra, no con el número suelto
        self.assertEqual(self.nombres("talla 0"), ["Pantalón de bebé talla 0"])

    def test_el_codigo_se_escribe_con_guion_o_sin_el(self):
        pan0 = inventario.buscar_por_nombre("Pantalón de bebé talla 0")
        for escrito in (pan0.codigo, pan0.codigo.lower(),
                        pan0.codigo.replace("-", ""),
                        pan0.codigo.replace("-", " "),
                        pan0.codigo.replace("-", "").lower()):
            with self.subTest(escrito=escrito):
                self.assertEqual(self.nombres(escrito), [pan0.nombre])

    def test_nombres_con_guion_se_encuentran_escribiendolos(self):
        """«Polo Basico - Peinado»: el guion suelto no debe tapar el nombre."""
        inventario.crear_producto("Polo Basico - Peinado", "Polos", costo=12,
                                  precio_unidad=25, precio_mayor=18, stock=9)
        for escrito in ("Polo Basico - Peinado", "polo basico - peinado",
                        "polo - peinado", "peinado", "polo basico peinado"):
            with self.subTest(escrito=escrito):
                self.assertIn("Polo Basico - Peinado", self.nombres(escrito))

    def test_signos_raros_no_encuentran_nada(self):
        """«.........0» no debe traer la talla 0: los puntos cuentan."""
        self.assertEqual(self.nombres("........0"), [])
        self.assertEqual(self.nombres("pantalon?"), [])
        self.assertEqual(self.nombres("#001"), [])
        # El guion y el espacio sí son separadores de siempre
        self.assertTrue(self.nombres("2-4"))
        self.assertTrue(self.nombres("pantalon bebe"))

    def test_vacio_trae_todos(self):
        self.assertEqual(len(self.nombres("")), 19)


if __name__ == "__main__":
    unittest.main()


class PruebasModoDeBusqueda(unittest.TestCase):
    """Configuración → Búsqueda: por código, por producto o por los dos."""

    # Los mismos productos de arriba, sin repetir sus pruebas.
    setUp = PruebasBusqueda.setUp
    tearDown = PruebasBusqueda.tearDown

    def nombres(self, texto, modo=None):
        return [p.nombre for p in inventario.buscar_productos(texto, modo=modo)]

    def test_por_defecto_busca_en_los_dos(self):
        self.assertEqual(inventario.modo_busqueda(), inventario.AMBOS)

    def test_solo_codigo_no_mira_el_nombre(self):
        pan0 = inventario.buscar_por_nombre("Pantalón de bebé talla 0")
        inventario.poner_modo_busqueda(inventario.POR_CODIGO)
        self.assertEqual(self.nombres(pan0.codigo), [pan0.nombre])
        self.assertEqual(self.nombres(pan0.codigo.replace("-", "")), [pan0.nombre])
        self.assertEqual(self.nombres("pantalon"), [])
        self.assertEqual(self.nombres("talla 0"), [])

    def test_solo_producto_no_mira_el_codigo(self):
        pan0 = inventario.buscar_por_nombre("Pantalón de bebé talla 0")
        inventario.poner_modo_busqueda(inventario.POR_PRODUCTO)
        self.assertEqual(self.nombres("talla 0"), [pan0.nombre])
        self.assertEqual(self.nombres(pan0.codigo), [])
        self.assertEqual(self.nombres(pan0.codigo.split("-")[1]), [])
        self.assertGreater(len(self.nombres("pantalon")), 1)

    def test_el_modo_se_guarda_y_se_lee(self):
        for modo in inventario.MODOS_BUSQUEDA:
            inventario.poner_modo_busqueda(modo)
            self.assertEqual(inventario.modo_busqueda(), modo)
        with self.assertRaises(ValueError):
            inventario.poner_modo_busqueda("cualquier cosa")

    def test_las_otras_pantallas_buscan_siempre_en_los_dos(self):
        """Compras y «Cambiar producto» pasan modo=AMBOS a propósito."""
        pan0 = inventario.buscar_por_nombre("Pantalón de bebé talla 0")
        inventario.poner_modo_busqueda(inventario.POR_CODIGO)
        self.assertEqual(self.nombres("talla 0", modo=inventario.AMBOS),
                         [pan0.nombre])
        self.assertEqual(self.nombres(pan0.codigo, modo=inventario.AMBOS),
                         [pan0.nombre])
