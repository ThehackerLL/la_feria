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



class PruebasCajaCerrada(BaseTest):
    def _vender(self):
        p = inventario.crear_producto("Polo", "Polos", costo=10,
                                      precio_unidad=20, stock=5)
        return ventas.registrar_venta(
            [{"producto_id": p.id, "cantidad": 1, "tipo": "unidad", "precio": 20}],
            [{"forma_pago": "Efectivo", "monto": 20}])

    def test_sin_abrir_la_caja_no_se_vende(self):
        with self.assertRaises(ValueError) as error:
            self._vender()
        self.assertIn("abre la caja", str(error.exception))

    def test_con_la_caja_abierta_si(self):
        caja.abrir_dia(0)
        self.assertEqual(self._vender()["total"], 20)


class PruebasDiaSinCerrar(BaseTest):
    def test_no_se_abre_hoy_si_ayer_quedo_abierta(self):
        caja.abrir_dia(0, hoy="2026-12-08")
        with self.assertRaises(ValueError) as error:
            caja.abrir_dia(0, hoy="2026-12-09")
        self.assertIn("08/12/2026", str(error.exception))

    def test_al_cerrar_ayer_ya_se_abre_hoy(self):
        caja.abrir_dia(50, hoy="2026-12-08")
        r = caja.cerrar_dia(30, hoy="2026-12-08", nota="faltó")
        self.assertEqual(r["diferencia"], -20)          # lo ve el dueño
        self.assertEqual(caja.abrir_dia(30, hoy="2026-12-09")["apertura"], 30)

if __name__ == "__main__":
    unittest.main()
