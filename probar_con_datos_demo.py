"""Abre el programa con datos de PRUEBA, sin tocar tus datos reales.

Cómo se usa (desde la carpeta del proyecto, con el venv activado):

    python probar_con_datos_demo.py

Crea una base de datos nueva y aparte (en la carpeta temporal de Windows, dentro
de «la_feria_demo») con 30 productos, ventas de los últimos 60 días, gastos,
una venta anulada, una devolución y un cambio. Cada vez que lo ejecutas se
borra lo anterior y se crea de nuevo. Tu base real (datos\\la_feria.db), tus
respaldos y tus reportes NO se usan ni se cambian.

Ingreso:  usuario  Demo    contraseña  demo123
Dueño:    contraseña del dueño  dueno123
"""
import random
import shutil
import sqlite3
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from app import config

CARPETA = Path(tempfile.gettempdir()) / "la_feria_demo"

# Todo apunta a la carpeta de prueba ANTES de usar el resto del programa.
if CARPETA.exists():
    shutil.rmtree(CARPETA, ignore_errors=True)
config.DATOS_BASE = CARPETA
config.DATOS_DIR = CARPETA / "datos"
config.REPORTES_DIR = CARPETA / "reportes"
config.RESPALDOS_DIR = CARPETA / "respaldos"
config.DB_PATH = config.DATOS_DIR / "la_feria.db"
config.DATOS_DIR.mkdir(parents=True)

from app.base_datos.esquema import crear_tablas          # noqa: E402
from app.servicios import (anulaciones, caja, gastos, inventario,   # noqa: E402
                           seguridad, ventas)

PRODUCTOS = [
    # nombre, categoría, costo, precio unidad, precio mayor, stock
    ("Camisa polo", "Camisas", 18, 35, 28, 40),
    ("Polo básico", "Polos", 10, 25, 18, 60),
    ("Polo cuello camisero", "Polos", 14, 30, 24, 45),
    ("Short de niña en oferta", "Shorts", 8, 20, 14, 540),
    ("Short jean de varón", "Shorts", 16, 40, 30, 70),
    ("Polos de niño", "Polos", 6, 15, 10, 495),
    ("Camisa manga corta playera", "Camisas", 15, 32, 25, 85),
    ("Medias importadas tobillera", "Medias", 2, 5, 3, 120),
    ("Casaca jean", "Casacas", 45, 95, 75, 30),
    ("Pantalón jogger", "Pantalones", 22, 50, 40, 55),
    ("Pantalón drill", "Pantalones", 25, 55, 44, 48),
    ("Falda plisada", "Faldas", 12, 28, 22, 36),
    ("Vestido floreado", "Vestidos", 20, 45, 35, 25),
    ("Blusa de seda", "Blusas", 17, 38, 30, 32),
    ("Chompa tejida", "Chompas", 28, 60, 48, 22),
    ("Polera con capucha", "Poleras", 30, 65, 52, 28),
    ("Bividi deportivo", "Ropa deportiva", 9, 22, 16, 64),
    ("Buzo completo", "Ropa deportiva", 40, 85, 68, 18),
    ("Ropa interior pack x3", "Ropa interior", 7, 18, 12, 150),
    ("Boxer algodón", "Ropa interior", 3, 8, 5, 200),
    ("Pijama niño", "Pijamas", 14, 30, 24, 40),
    ("Pijama mujer", "Pijamas", 16, 35, 28, 38),
    ("Gorra visera", "Accesorios", 5, 14, 9, 90),
    ("Correa de cuero", "Accesorios", 11, 26, 20, 44),
    ("Bufanda", "Accesorios", 6, 16, 11, 52),
    ("Guantes lana", "Accesorios", 4, 12, 8, 70),
    ("Zapatilla escolar", "Calzado", 35, 75, 60, 26),
    ("Sandalia playera", "Calzado", 12, 28, 22, 34),
    ("Mochila escolar", "Mochilas", 24, 52, 42, 20),
    ("Cartera de mano", "Carteras", 18, 40, 32, 16),
]


def _fechar(ventas_ids, dias):
    """Mueve la fecha de unas ventas a hace `dias` días (así Semana, Mes y Año
    se ven distintos)."""
    fecha = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d %H:%M:%S")
    con = sqlite3.connect(config.DB_PATH)
    try:
        con.executemany("UPDATE ventas SET fecha = ? WHERE id = ?",
                        [(fecha, i) for i in ventas_ids])
        con.commit()
    finally:
        con.close()


def preparar_datos():
    random.seed(7)
    crear_tablas()
    seguridad.configurar_primera_vez("Demo", "demo123", "dueno123")
    seguridad.iniciar_sesion("Demo", "demo123")
    caja.abrir_dia(200)

    productos = []
    for nombre, cat, costo, precio, mayor, stock in PRODUCTOS:
        productos.append((inventario.crear_producto(nombre, cat, costo, precio,
                                                    mayor, stock=stock),
                          precio, mayor))
    # Creados hace tiempo: así los que no se venden salen en el ranking.
    con = sqlite3.connect(config.DB_PATH)
    try:
        con.execute("UPDATE productos SET creado = '2020-01-01 10:00:00'")
        con.commit()
    finally:
        con.close()

    # Los primeros productos venden mucho; del 20 al 30 casi nada.
    vendidas = []
    for i, (p, precio, mayor) in enumerate(productos):
        if i >= 22:
            continue                     # estos no venden nada
        veces = max(1, 9 - i // 3)       # 9, 9, 9, 8, 8, 8 ... 2
        for _ in range(veces):
            cant = random.randint(1, 3)
            tipo, pr = ("mayor", mayor) if cant >= 3 else ("unidad", precio)
            v = ventas.registrar_venta(
                [{"producto_id": p.id, "cantidad": cant, "tipo": tipo, "precio": pr}],
                [{"forma_pago": random.choice(["Efectivo", "Yape/Plin", "Tarjeta"]),
                  "monto": cant * pr}])
            vendidas.append(v["venta_id"])
    # Repartir las ventas en el tiempo: ~40 % hoy, ~25 % esta semana, el resto
    # del mes y de meses anteriores.
    random.shuffle(vendidas)
    n = len(vendidas)
    _fechar(vendidas[int(n * 0.40):int(n * 0.65)], random.randint(1, 5))
    _fechar(vendidas[int(n * 0.65):int(n * 0.85)], random.randint(8, 25))
    _fechar(vendidas[int(n * 0.85):], random.randint(40, 200))

    # Una venta anulada, una devolución y un cambio (para la Huella digital).
    p0, p1, p2 = productos[0][0], productos[1][0], productos[2][0]
    v = ventas.registrar_venta(
        [{"producto_id": p0.id, "cantidad": 2, "tipo": "unidad", "precio": 35}],
        [{"forma_pago": "Efectivo", "monto": 70}])
    anulaciones.anular_venta(v["venta_id"], "Se equivocaron de producto")
    v = ventas.registrar_venta(
        [{"producto_id": p1.id, "cantidad": 2, "tipo": "unidad", "precio": 25},
         {"producto_id": p2.id, "cantidad": 1, "tipo": "unidad", "precio": 30}],
        [{"forma_pago": "Efectivo", "monto": 80}])
    lineas = anulaciones.detalle_venta(v["venta_id"])["lineas"]
    linea_p2 = next(l for l in lineas if l["producto_id"] == p2.id)
    linea_p1 = next(l for l in lineas if l["producto_id"] == p1.id)
    anulaciones.devolver_producto(v["venta_id"], linea_p2["id"], 1, "Efectivo", True)
    otro = productos[3][0]
    anulaciones.cambiar_producto(v["venta_id"], linea_p1["id"], 1, otro.id, 1,
                                 20, "Efectivo", True)

    # Gastos de hoy.
    gastos.registrar("Desayuno", "Luis Lumart", "Personal", 8)
    gastos.registrar("Luz", "", "Servicios", 40)
    gastos.registrar("Bolsas", "", "Empaque", 15)
    gastos.registrar("Pasaje", "Ana María", "Transporte", 6)
    seguridad.cerrar_sesion()


def main():
    preparar_datos()
    print("=" * 60)
    print("Datos de prueba listos (tus datos reales NO se tocan).")
    print(f"Carpeta de prueba: {CARPETA}")
    print("Ingreso:  usuario Demo   contraseña demo123")
    print("Dueño:    contraseña del dueño  dueno123")
    print("=" * 60)
    from app.interfaz.pantallas.login import VentanaIngreso
    from app.interfaz.ventana_principal import VentanaPrincipal

    while True:
        ingreso = VentanaIngreso()
        ingreso.mainloop()
        if not ingreso.entro:
            break
        principal = VentanaPrincipal()
        principal.mainloop()
        seguridad.cerrar_sesion()
        if not principal.cerro_sesion:
            break


if __name__ == "__main__":
    main()