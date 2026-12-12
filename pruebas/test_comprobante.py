"""Pruebas de la nota de venta que se le da al cliente (base temporal)."""
import tempfile
import unittest
from pathlib import Path

from app import config
from app.base_datos.esquema import crear_tablas
from app.servicios import (anulaciones, caja, clientes, comprobante,
                           inventario, tienda, ventas, whatsapp)

EF = "Efectivo"


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._original = (config.DATOS_DIR, config.DB_PATH)
        config.DATOS_DIR = Path(self.tmp.name)
        config.DB_PATH = config.DATOS_DIR / "prueba.db"
        crear_tablas()
        self.producto = inventario.crear_producto(
            "Calzón algodón dama talla M", "Calzones", costo=3,
            precio_unidad=6, precio_mayor=4.5, stock=120)
        caja.abrir_dia(100)
        tienda.guardar_nombre("Comercial Santa Rosa")
        tienda.guardar_direccion("Jr. Gamarra 1245")
        tienda.guardar_telefono("987 654 321")

    def tearDown(self):
        config.DATOS_DIR, config.DB_PATH = self._original
        self.tmp.cleanup()

    def vender(self, cantidad=12, pagado=None, **extra):
        total = round(cantidad * 4.5, 2)
        pagos = [{"forma_pago": EF, "monto": total if pagado is None else pagado}]
        return ventas.registrar_venta(
            [{"producto_id": self.producto.id, "cantidad": cantidad,
              "tipo": "mayor", "precio": 4.5}], pagos, **extra)


class PruebasDatos(BaseTest):
    def test_lo_que_sale_en_la_nota(self):
        v = self.vender(12)
        d = comprobante.datos(v["venta_id"])
        self.assertEqual(d["numero"], v["numero"])
        self.assertEqual(d["tienda"]["nombre"], "Comercial Santa Rosa")
        self.assertEqual(d["tienda"]["telefono"], "987 654 321")
        self.assertEqual(d["cliente"], clientes.PUBLICO_GENERAL)
        self.assertEqual(d["total"], 54.0)
        self.assertEqual(d["unidades"], 12)
        self.assertEqual(d["pago"], EF)
        linea, = d["lineas"]
        self.assertEqual(linea["docenas"], "1 doc")
        self.assertEqual(linea["cantidad"], 12)
        self.assertEqual(linea["importe"], 54.0)

    def test_docenas_solo_cuando_son_justas(self):
        self.assertEqual(comprobante._docenas(24), "2 doc")
        self.assertEqual(comprobante._docenas(12), "1 doc")
        self.assertEqual(comprobante._docenas(13), "—")
        self.assertEqual(comprobante._docenas(6), "—")

    def test_sello_pagado_debe_y_anulada(self):
        pagada = self.vender(12)
        self.assertEqual(comprobante.datos(pagada["venta_id"])["sello"],
                         "PAGADO")

        cliente = clientes.crear_cliente("Rosa Mamani", "987111222")
        debe = self.vender(12, pagado=20, cliente_id=cliente.id,
                           credito={"cuotas": 1, "dias": 30})
        d = comprobante.datos(debe["venta_id"])
        self.assertTrue(d["sello"].startswith("DEBE"))
        self.assertEqual(d["debe"], 34.0)
        self.assertEqual(d["cliente"], "Rosa Mamani")

        anulaciones.anular_venta(pagada["venta_id"], "Error al cobrar")
        self.assertEqual(comprobante.datos(pagada["venta_id"])["sello"],
                         "ANULADA")

    def test_venta_que_no_existe(self):
        self.assertIsNone(comprobante.datos(9999))
        self.assertEqual(comprobante.texto(9999), "")

    def test_sin_direccion_ni_telefono_no_revienta(self):
        tienda.guardar_direccion("")
        tienda.guardar_telefono("")
        v = self.vender(12)
        texto = comprobante.texto(v["venta_id"])
        self.assertNotIn("Tel.", texto)
        self.assertIsNotNone(comprobante.imagen(v["venta_id"]))

    def test_la_fecha_sale_en_formato_de_la_tienda(self):
        self.assertEqual(comprobante._fecha_hora("2026-12-12 10:42:07"),
                         ("12/12/2026", "10:42 a. m."))
        self.assertEqual(comprobante._fecha_hora("2026-12-12 18:05:00"),
                         ("12/12/2026", "6:05 p. m."))
        self.assertEqual(comprobante._fecha_hora("2026-12-12 00:30:00"),
                         ("12/12/2026", "12:30 a. m."))


class PruebasTexto(BaseTest):
    def test_texto_trae_lo_importante(self):
        v = self.vender(24)
        texto = comprobante.texto(v["venta_id"])
        self.assertIn("Comercial Santa Rosa", texto)
        self.assertIn(v["numero"], texto)
        self.assertIn("Calzón algodón dama talla M", texto)
        self.assertIn("2 doc (24 unid)", texto)
        self.assertIn("TOTAL: S/ 108.00", texto)
        self.assertIn(comprobante.AVISO_LEGAL, texto)

    def test_el_costo_nunca_sale(self):
        v = self.vender(12)
        texto = comprobante.texto(v["venta_id"])
        self.assertNotIn("3.00", texto)           # el costo del producto
        self.assertNotIn("osto", texto)           # ni la palabra «costo»


class PruebasArchivos(BaseTest):
    def test_imagen_y_archivos_temporales(self):
        v = self.vender(12)
        img = comprobante.imagen(v["venta_id"])
        self.assertEqual(img.size[0], comprobante.ANCHO)
        self.assertGreater(img.size[1], 400)

        carpeta = Path(self.tmp.name) / "notas"
        pdf, png = comprobante.archivos(v["venta_id"], carpeta=carpeta,
                                        con_imagen=True)
        self.assertTrue(pdf.exists() and png.exists())
        self.assertGreater(pdf.stat().st_size, 1000)
        self.assertIn(v["numero"], pdf.name)

        comprobante.borrar(pdf, png)
        self.assertFalse(pdf.exists())
        self.assertFalse(png.exists())

    def test_las_notas_viejas_se_borran_solas(self):
        import os, time
        v = self.vender(12)
        carpeta = Path(self.tmp.name) / "notas"
        carpeta.mkdir()
        vieja = carpeta / "Nota de venta V-009999.pdf"   # de otro día
        vieja.write_bytes(b"vieja")
        ayer = time.time() - 48 * 3600
        os.utime(vieja, (ayer, ayer))
        otra = carpeta / "cualquier_cosa.txt"       # no es una nota: no se toca
        otra.write_bytes(b"x")
        os.utime(otra, (ayer, ayer))

        pdf, png = comprobante.archivos(v["venta_id"], carpeta=carpeta)
        self.assertIsNone(png)          # por omisión no se escribe la imagen
        self.assertFalse(vieja.exists())
        self.assertTrue(otra.exists())
        self.assertTrue(pdf.exists())

    def test_telefono_del_cliente_para_mandarsela(self):
        cliente = clientes.crear_cliente("Rosa Mamani", "987111222")
        v = self.vender(12, cliente_id=cliente.id)
        self.assertEqual(comprobante.datos(v["venta_id"])["cliente_telefono"],
                         "987111222")
        suelta = self.vender(12)                   # público general
        self.assertEqual(comprobante.datos(suelta["venta_id"])
                         ["cliente_telefono"], "")

    def test_borrar_lo_que_ya_no_esta_no_falla(self):
        comprobante.borrar(Path(self.tmp.name) / "no_existe.pdf")

    def test_archivos_de_una_venta_que_no_existe(self):
        with self.assertRaises(ValueError):
            comprobante.archivos(9999)


class PruebasWhatsApp(unittest.TestCase):
    def test_numero_con_codigo_de_pais(self):
        self.assertEqual(whatsapp.numero("987 654 321"), "51987654321")
        self.assertEqual(whatsapp.numero("987654321"), "51987654321")
        self.assertEqual(whatsapp.numero("51987654321"), "51987654321")
        self.assertEqual(whatsapp.numero("+51 987-654-321"), "51987654321")

    def test_los_que_no_sirven(self):
        for malo in ("", None, "4235566", "(01) 423 5566", "123456789"):
            self.assertEqual(whatsapp.numero(malo), "", malo)
            self.assertFalse(whatsapp.es_celular(malo), malo)

    def test_enlace_lleva_numero_y_mensaje(self):
        enlace = whatsapp.enlace("987654321", "Hola, su nota V-000382")
        self.assertTrue(enlace.startswith(whatsapp.WEB))
        self.assertIn("phone=51987654321", enlace)
        self.assertIn("V-000382", enlace)

    def test_sin_telefono_dice_por_que(self):
        with self.assertRaises(ValueError) as caso:
            whatsapp.enlace("", "hola")
        self.assertIn("no tiene teléfono", str(caso.exception))
        with self.assertRaises(ValueError) as caso:
            whatsapp.enlace("4235566", "hola")
        self.assertIn("celular", str(caso.exception))

    def test_copiar_un_archivo_que_no_existe(self):
        self.assertFalse(whatsapp.copiar_archivo("D:/no/existe/nada.pdf"))


class PruebasDatosTienda(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._original = (config.DATOS_DIR, config.DB_PATH)
        config.DATOS_DIR = Path(self.tmp.name)
        config.DB_PATH = config.DATOS_DIR / "prueba.db"
        crear_tablas()

    def tearDown(self):
        config.DATOS_DIR, config.DB_PATH = self._original
        self.tmp.cleanup()

    def test_vacios_al_empezar(self):
        self.assertEqual(tienda.direccion(), "")
        self.assertEqual(tienda.telefono(), "")

    def test_guardar_y_leer(self):
        tienda.guardar_direccion("  Jr.  Gamarra   1245  ")
        tienda.guardar_telefono(" 987 654 321 ")
        self.assertEqual(tienda.direccion(), "Jr. Gamarra 1245")
        self.assertEqual(tienda.telefono(), "987 654 321")

    def test_telefono_mal_escrito(self):
        for malo in ("12345", "no tengo", "987-abc-321"):
            with self.assertRaises(ValueError):
                tienda.guardar_telefono(malo)

    def test_telefono_fijo_con_signos(self):
        self.assertEqual(tienda.guardar_telefono("(01) 423-5566"),
                         "(01) 423-5566")

    def test_direccion_muy_larga(self):
        with self.assertRaises(ValueError):
            tienda.guardar_direccion("x" * (tienda.MAX_DIRECCION + 1))


if __name__ == "__main__":
    unittest.main()
