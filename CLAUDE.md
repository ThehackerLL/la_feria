# La Feria (Sistema POS) — guía para Claude

## Quién usa esto
- **El dueño del proyecto** es peruano y **no es programador**. Respóndele en
  español sencillo, sin palabras técnicas (o explicándolas en una frase).
- **Quien usa el programa** es el personal de una tienda mayorista de ropa
  (calzones, medias, polos, jeans…). Todo lo que se ve en pantalla debe ser
  **simple y claro para una persona que no sabe de computadoras**:
  - textos cortos, en español del Perú, sin jerga ("Guardar", no "Persistir");
  - que el programa haga las cuentas (nunca obligar a usar calculadora);
  - avisos en palabras normales que digan qué pasó y qué hacer;
  - antes de algo que no se deshace, preguntar con un mensaje claro.

## Cómo se abre y se prueba
- Abrir el programa (siempre con el Python del entorno virtual):
  `venv\Scripts\python.exe main.py`
- Pruebas automáticas (deben pasar todas antes de terminar un cambio):
  `venv\Scripts\python.exe -m unittest discover -s pruebas -t .`
- Construir el instalador: `construir.bat` y luego `instalador.iss` en Inno Setup.

## Datos: cuidado
- **Datos reales del negocio: `C:\LaFeria`** (programa instalado). **No tocarlos**;
  para probar, usar copias o la base del proyecto.
- Base de pruebas del proyecto: `datos\la_feria.db`. Respaldos en `respaldos\`.
- Antes de cambiar datos (aunque sean de prueba), hacer un respaldo.
- Nunca subir a git bases de datos, respaldos, Excel ni `ajustes.json`.

## Git
- Trabajar y hacer commit **directo en `main`** (no crear ramas).
- Subir a GitHub (`git push`) lo hace el usuario; pide sus credenciales.

## Cómo está armado
- `app/servicios/`: las cuentas y reglas (ventas, caja, crédito, compras,
  inventario, reportes, respaldos, seguridad…). Aquí van las reglas del negocio.
- `app/interfaz/`: las pantallas (CustomTkinter). Solo muestran y llaman a
  los servicios. Piezas comunes en `componentes.py`; colores en `estilos.py`.
- `app/base_datos/esquema.py`: tablas y arreglos automáticos de la base
  (columnas nuevas y migraciones que corren una sola vez).
- `pruebas/`: pruebas automáticas con una base temporal.

## Reglas del dinero (importantes)
- Precios y costos por unidad se guardan **exactos (hasta 6 decimales)** para
  que una docena a S/ 22 sume 22.00 y no 21.96. Los totales se redondean a 2.
- El precio por mayor se puede escribir **por unidad o por docena** (cada
  producto recuerda cuál); siempre se guarda por unidad.
- La huella digital, los gastos y el registro de accesos **no se borran ni se
  editan** (tienen sellos encadenados). Una venta no se borra: se anula.
- Un producto con ventas o compras no se borra: se oculta.

## Pendientes conocidos
Ver la nota de memoria "revisión 2026-12-05": errores confirmados (la pantalla
solo atrapa ValueError, vender con caja cerrada, reportes que ignoran
reembolsos, conteo doble en la huella, restaurar no cierra, Excel "sin costos")
y decisiones del dueño por tomar. El ticket impreso (BT-58B) espera la impresora.
