"""Pruebas de precios exactos: la docena a S/ 22 debe sumar 22.00, no 21.96."""
import tempfile
import unittest
from pathlib import Path

from app import config
from app.base_datos.conexion import transaccion
from app.base_datos.esquema import crear_tablas
from app.servicios import caja, compras, inventario, reportes, ventas

EF = "Efectivo"


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._original = (config.DATOS_DIR, config.DB_PATH)
        config.DATOS_DIR = Path(self.tmp.name)
        config.DB_PATH = config.DATOS_DIR / "prueba.db"
        crear_tablas()

    def tearDown(self):
        config.DATOS_DIR, config.DB_PATH = self._original
        self.tmp.cleanup()


class PruebasConversion(BaseTest):
    def test_docena_y_unidad(self):
        self.assertEqual(inventario.mayor_por_unidad(22), 1.833333)
        self.assertEqual(inventario.mayor_por_docena(1.833333), 22.0)
        self.assertEqual(inventario.mayor_por_docena(1.25), 15.0)


class PruebasPreciosViejos(BaseTest):
    """Bases creadas antes: el precio por mayor estaba en 1.83 (2 decimales)."""

    def _base_vieja(self, precios):
        ids = []
        for i, precio in enumerate(precios):
            ids.append(inventario.crear_producto(
                f"Media {i}", "Medias", costo=1, precio_unidad=3,
                precio_mayor=precio, stock=24).id)
        with transaccion() as con:              # como si nunca se hubiera corregido
            con.execute("DELETE FROM migraciones")
        crear_tablas()                          # el programa vuelve a abrir
        return [inventario.obtener_producto(i).precio_mayor for i in ids]

    def test_se_corrigen_una_sola_vez(self):
        corregidos = self._base_vieja([1.83, 1.25, 0])
        self.assertEqual(corregidos, [1.833333, 1.25, 0])
        self.assertEqual(inventario.mayor_por_docena(corregidos[0]), 22.0)
        # Un precio nuevo escrito después no se vuelve a tocar al reabrir.
        p = inventario.crear_producto("Polo", "Camisas", costo=5,
                                      precio_unidad=9, precio_mayor=1.84, stock=1)
        crear_tablas()
        self.assertEqual(inventario.obtener_producto(p.id).precio_mayor, 1.84)


class PruebasVentaPorDocena(BaseTest):
    def test_una_docena_suma_22_exacto(self):
        p = inventario.crear_producto(
            "Media", "Medias", costo=inventario.mayor_por_unidad(15),
            precio_unidad=2.5, precio_mayor=inventario.mayor_por_unidad(22),
            stock=48)
        caja.abrir_dia(0)
        v = ventas.registrar_venta(
            [{"producto_id": p.id, "cantidad": 24, "tipo": "mayor",
              "precio": p.precio_mayor}],
            [{"forma_pago": EF, "monto": 44}])
        self.assertEqual(v["total"], 44.0)                  # 2 docenas
        self.assertEqual(v["ganancia"], 14.0)               # (22 - 15) x 2
        r = caja.resumen_dia()
        self.assertEqual((r["vendido"], r["ganancia"]), (44.0, 14.0))
        hoy = reportes.resumen_periodo("hoy")
        self.assertEqual((hoy["vendido"], hoy["ganancia"]), (44.0, 14.0))


class PruebasCostoExacto(BaseTest):
    def test_compra_por_docena_no_deja_centimos_falsos(self):
        item = {"nombre": "Media", "categoria": "Medias", "cantidad": 12,
                "costo": 100 / 12, "precio_unidad": 10,
                "precio_mayor": inventario.mayor_por_unidad(110)}
        compras.registrar_compra([item], pagos=[{"forma_pago": EF, "monto": 100}])
        # Segunda compra igual: el costo promedio sigue exacto.
        r = compras.registrar_compra([item], pagos=[{"forma_pago": EF,
                                                     "monto": 100}])
        self.assertEqual(r["total"], 100.0)
        p = inventario.buscar_por_nombre("Media")
        self.assertEqual(round(p.costo * 12, 2), 100.0)     # antes: 99.96
        caja.abrir_dia(0)
        v = ventas.registrar_venta(
            [{"producto_id": p.id, "cantidad": 12, "tipo": "mayor",
              "precio": p.precio_mayor}],
            [{"forma_pago": EF, "monto": 110}])
        self.assertEqual((v["total"], v["ganancia"]), (110.0, 10.0))


if __name__ == "__main__":
    unittest.main()
