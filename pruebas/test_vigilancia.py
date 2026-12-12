"""Pruebas de la supervisión de Ventas: lo delicado queda anotado (base temporal)."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from app import config
from app.base_datos.esquema import crear_tablas
from app.interfaz.supervision import hora_corta
from app.servicios import accesos, vigilancia


class PruebasVigilancia(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._original = (config.DATOS_DIR, config.DB_PATH)
        config.DATOS_DIR = Path(self.tmp.name)
        config.DB_PATH = config.DATOS_DIR / "prueba.db"
        crear_tablas()

    def tearDown(self):
        config.DATOS_DIR, config.DB_PATH = self._original
        self.tmp.cleanup()

    def anotado(self):
        return [f for f in accesos.listar("todas") if f["tipo"] == "caja"]

    def test_quitar_producto_se_anota_y_avisa(self):
        aviso = vigilancia.quito_producto("Blusa manga larga negra", 3, 32)
        self.assertEqual(aviso, "Registrado: quitaste «Blusa manga la…»")
        fila, = self.anotado()
        self.assertEqual((fila["lugar"], fila["resultado"]), ("Ventas", "accion"))
        self.assertIn("Blusa manga larga negra · 3 unidades · S/ 96.00",
                      fila["detalle"])

    def test_precio_igual_o_mayor_no_se_anota(self):
        self.assertIsNone(vigilancia.bajo_precio("Polo", 25, 25))
        self.assertIsNone(vigilancia.bajo_precio("Polo", 25, 30))
        self.assertIsNone(vigilancia.bajo_precio("Calzón", 1.833333, 1.8333333))
        self.assertEqual(self.anotado(), [])

    def test_precio_mas_bajo_se_anota(self):
        self.assertIsNotNone(vigilancia.bajo_precio("Polo", 25, 20))
        self.assertIn("de S/ 25.00 a S/ 20.00", self.anotado()[0]["detalle"])

    def test_descuento_y_descartar(self):
        self.assertIsNone(vigilancia.descuento("V-000001", 0, 50))
        self.assertIn("descuento", vigilancia.descuento("V-000002", 5, 45))
        vigilancia.descarto_espera("Público general", 4, 60)
        self.assertEqual(len(self.anotado()), 2)

    def test_no_cuenta_como_fallo_ni_rompe_el_sello(self):
        vigilancia.quito_producto("Polo", 1, 25)
        filas, senales = accesos.analizar(accesos.listar("todas"))
        self.assertEqual(accesos.totales(filas)["fallos"], 0)
        self.assertEqual(accesos.totales(filas)["personas"], 0)
        self.assertEqual(senales, [])
        self.assertIsNone(accesos.verificar())

    def test_aviso_al_vender(self):
        self.assertEqual(vigilancia.vendio("Gorro de lana negro"),
                         "Registrado: Vendiste: «Gorro de lan...»")
        self.assertEqual(vigilancia.vendio("Polo azul"),
                         "Registrado: Vendiste: «Polo azul»")
        self.assertEqual(self.anotado(), [])          # no anota nada

    def test_fallos_del_dia_por_lugar_y_desde_el_quinto_en_rojo(self):
        # 5 fallos en Inventario el mismo día, aunque acierte entre medio
        for minuto in range(5):
            accesos.registrar("dueno", "Entrar a Inventario", "Analista-Ana",
                              "fallo", "contraseña incorrecta",
                              datetime(2026, 12, 9, 15, minuto * 10))
            accesos.registrar("dueno", "Entrar a Inventario", "Analista-Ana",
                              "acierto", "", datetime(2026, 12, 9, 15, minuto * 10 + 1))
        accesos.registrar("dueno", "Entrar a Clientes", "Analista-Ana", "fallo",
                          "contraseña incorrecta", datetime(2026, 12, 9, 16, 0))
        accesos.registrar("dueno", "Entrar a Inventario", "Analista-Ana", "fallo",
                          "contraseña incorrecta", datetime(2026, 12, 10, 9, 0))
        filas, _ = accesos.analizar(accesos.listar("todas"))
        inv = sorted((f for f in filas if f["lugar"] == "Entrar a Inventario"
                      and f["resultado"] == "fallo"), key=lambda f: f["fecha"])
        self.assertEqual([f["fallos_dia"] for f in inv], [1, 2, 3, 4, 5, 1])
        self.assertEqual([f["color"] == "peligro" for f in inv],
                         [False, False, False, False, True, False])
        otra = next(f for f in filas if f["lugar"] == "Entrar a Clientes")
        self.assertEqual(otra["fallos_dia"], 1)       # otro lugar: cuenta aparte

    def test_vista_accion_separa_cada_accion_en_columnas(self):
        vigilancia.quito_producto("Blusa negra", 3, 32)
        vigilancia.bajo_precio("Polo", 25, 20)
        vigilancia.descuento("V-000002", 5, 45)
        vigilancia.descarto_espera("Público general", 4, 1060)
        filas = {f["accion"]: f for f in vigilancia.listar("todas")}
        q = filas[vigilancia.QUITO]
        self.assertEqual((q["sobre"], q["cantidad"], q["monto"]), ("Blusa negra", 3, 96))
        self.assertEqual(filas[vigilancia.BAJO_PRECIO]["monto"], 5)   # rebaja c/u
        self.assertEqual(filas[vigilancia.DESCUENTO]["sobre"], "Venta V-000002")
        self.assertEqual(filas[vigilancia.DESCARTO]["monto"], 1060)
        tot = vigilancia.totales(list(filas.values()))
        self.assertEqual(tot[vigilancia.QUITO], (1, 96))

    def test_hora_corta(self):
        self.assertEqual(hora_corta(datetime(2026, 12, 9, 15, 42)), "3:42 pm")
        self.assertEqual(hora_corta(datetime(2026, 12, 9, 0, 5)), "12:05 am")
        self.assertEqual(hora_corta(datetime(2026, 12, 9, 12, 0)), "12:00 pm")


if __name__ == "__main__":
    unittest.main()
