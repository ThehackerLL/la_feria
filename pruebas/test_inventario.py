"""Pruebas de quitar productos del inventario (base temporal)."""
import tempfile
import unittest
from pathlib import Path

from app import config
from app.base_datos.esquema import crear_tablas
from app.servicios import caja
from app.servicios import inventario, ventas


class PruebasQuitar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._original = (config.DATOS_DIR, config.DB_PATH)
        config.DATOS_DIR = Path(self.tmp.name)
        config.DB_PATH = config.DATOS_DIR / "prueba.db"
        crear_tablas()
        caja.abrir_dia(0)                # sin caja abierta no se vende

    def tearDown(self):
        config.DATOS_DIR, config.DB_PATH = self._original
        self.tmp.cleanup()

    def crear(self, **extra):
        datos = dict(nombre="Casaca jean", categoria="Casacas", costo=55,
                     precio_unidad=95, precio_mayor=80, stock=18)
        datos.update(extra)
        return inventario.crear_producto(**datos)

    def test_sin_historial_se_borra_y_se_puede_crear_otra_vez(self):
        p = self.crear()
        self.assertEqual(inventario.quitar_producto(p.id), "borrado")
        self.assertIsNone(inventario.obtener_producto(p.id))
        otra = self.crear(stock=5)                   # ya no dice "ya existe"
        self.assertEqual((otra.nombre, otra.stock, otra.activo),
                         ("Casaca jean", 5, 1))

    def test_con_ventas_se_oculta_y_el_del_mismo_nombre_es_otro(self):
        """El quitado con ventas se queda oculto: crear uno igual NO lo revive."""
        p = self.crear()
        ventas.registrar_venta(
            [{"producto_id": p.id, "cantidad": 1, "tipo": "unidad",
              "precio": 95}], [{"forma_pago": "Efectivo", "monto": 95}])
        self.assertTrue(inventario.tiene_historial(p.id))
        self.assertEqual(inventario.quitar_producto(p.id), "oculto")
        self.assertEqual(inventario.obtener_producto(p.id).activo, 0)
        self.assertEqual(inventario.buscar_productos("casaca"), [])
        nuevo = self.crear(precio_unidad=99, stock=7)
        self.assertNotEqual(nuevo.id, p.id)               # es otro producto
        self.assertNotEqual(nuevo.codigo, p.codigo)       # y otro código
        self.assertEqual((nuevo.precio_unidad, nuevo.stock, nuevo.activo),
                         (99, 7, 1))
        # el viejo sigue oculto, con sus ventas
        self.assertEqual(inventario.obtener_producto(p.id).activo, 0)

    def test_un_producto_activo_sigue_sin_poder_repetirse(self):
        self.crear()
        with self.assertRaises(ValueError):
            self.crear()

    def test_editar_con_el_nombre_de_uno_quitado(self):
        viejo = self.crear()
        inventario.quitar_producto(viejo.id)          # sin historial: borrado
        otro = self.crear(nombre="Casaja Jean")         # escrito mal
        arreglado = inventario.actualizar_producto(
            otro.id, "Casaca jean", "Casacas", 55, 95, 80, 18, 12)
        self.assertEqual(arreglado.nombre, "Casaca jean")
        # Uno quitado CON ventas no estorba: se queda oculto y el otro se
        # puede llamar igual (son productos distintos).
        p = self.crear(nombre="Gorra")
        ventas.registrar_venta(
            [{"producto_id": p.id, "cantidad": 1, "tipo": "unidad",
              "precio": 95}], [{"forma_pago": "Efectivo", "monto": 95}])
        inventario.quitar_producto(p.id)
        renombrado = inventario.actualizar_producto(
            arreglado.id, "Gorra", "Casacas", 55, 95, 80, 18, 12)
        self.assertEqual(renombrado.nombre, "Gorra")
        self.assertEqual(inventario.obtener_producto(p.id).activo, 0)

    def test_cada_producto_recuerda_como_se_escribe_su_precio_por_mayor(self):
        polo = self.crear(nombre="Polo", precio_mayor=15,
                          mayor_por=inventario.POR_UNIDAD)
        media = self.crear(nombre="Media", precio_mayor=inventario.mayor_por_unidad(22))
        self.assertEqual(polo.mayor_por, "unidad")
        self.assertEqual(media.mayor_por, "docena")            # el de siempre
        self.assertEqual(inventario.mayor_para_mostrar(polo.precio_mayor, "unidad"), 15)
        self.assertEqual(inventario.mayor_para_mostrar(media.precio_mayor, "docena"), 22)
        self.assertEqual(inventario.mayor_escrito_a_unidad(22, "docena"), 1.833333)
        self.assertEqual(inventario.mayor_escrito_a_unidad(15, "unidad"), 15)
        # Editar sin decir el modo no lo cambia; diciéndolo, sí.
        p = inventario.actualizar_producto(polo.id, "Polo", "Polos", 9, 20, 15, 10, 12)
        self.assertEqual(p.mayor_por, "unidad")
        p = inventario.actualizar_producto(polo.id, "Polo", "Polos", 9, 20, 15, 10, 12,
                                           mayor_por="docena")
        self.assertEqual(p.mayor_por, "docena")
        with self.assertRaises(ValueError):
            self.crear(nombre="Otro", mayor_por="caja")

    def test_una_compra_guarda_como_se_escribio_el_precio_por_mayor(self):
        from app.servicios import compras
        item = {"nombre": "Polo nuevo", "categoria": "Polos", "cantidad": 6,
                "costo": 9, "precio_unidad": 20, "precio_mayor": 15,
                "mayor_por": "unidad"}
        compras.registrar_compra([item], pagos=[{"forma_pago": "Efectivo",
                                                 "monto": 54}])
        p = inventario.buscar_por_nombre("Polo nuevo")
        self.assertEqual((p.precio_mayor, p.mayor_por), (15, "unidad"))
        item.update(precio_mayor=inventario.mayor_por_unidad(168), mayor_por="docena")
        compras.registrar_compra([item], pagos=[{"forma_pago": "Efectivo",
                                                 "monto": 54}])
        p = inventario.buscar_por_nombre("Polo nuevo")
        self.assertEqual((p.precio_mayor, p.mayor_por), (14.0, "docena"))

    def test_quitar_uno_que_no_existe(self):
        with self.assertRaises(ValueError):
            inventario.quitar_producto(9999)


if __name__ == "__main__":
    unittest.main()


class PruebasCodigosAlAzar(unittest.TestCase):
    """El número del código es único entre TODOS, no por categoría."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._original = (config.DATOS_DIR, config.DB_PATH)
        config.DATOS_DIR = Path(self.tmp.name)
        config.DB_PATH = config.DATOS_DIR / "prueba.db"
        crear_tablas()
        caja.abrir_dia(0)

    def tearDown(self):
        config.DATOS_DIR, config.DB_PATH = self._original
        self.tmp.cleanup()

    def test_numeros_unicos_entre_categorias(self):
        codigos = [inventario.crear_producto(
            f"Producto {i}", "Polos" if i % 2 else "Camisas", costo=1,
            precio_unidad=2, precio_mayor=1, stock=1).codigo
            for i in range(30)]
        numeros = [c.split("-")[1] for c in codigos]
        self.assertEqual(len(set(numeros)), 30, "hay números repetidos")
        self.assertTrue(all(len(n) == 3 and n.isdigit() for n in numeros))
        prefijos = {c.split("-")[0] for c in codigos}
        self.assertEqual(prefijos, {"POL", "CAM"})   # el prefijo sí es la familia

    def test_el_oculto_tambien_ocupa_su_numero(self):
        p = inventario.crear_producto("Solito", "Polos", costo=1,
                                      precio_unidad=2, precio_mayor=1, stock=1)
        ventas.registrar_venta(
            [{"producto_id": p.id, "cantidad": 1, "tipo": "unidad",
              "precio": 2}], [{"forma_pago": "Efectivo", "monto": 2}])
        inventario.quitar_producto(p.id)             # queda oculto
        otros = [inventario.crear_producto(
            f"Otro {i}", "Polos", costo=1, precio_unidad=2, precio_mayor=1,
            stock=1).codigo.split("-")[1] for i in range(20)]
        self.assertNotIn(p.codigo.split("-")[1], otros)
