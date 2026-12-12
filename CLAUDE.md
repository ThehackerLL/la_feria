# La Feria (Sistema POS) — guía para Claude

## Quién usa esto
- **El dueño del proyecto** es peruano y **es programador**. Respóndele en
  español claro y breve.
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

## Calidad visual de las pantallas (obligatorio en todo cambio de interfaz)
Toda pantalla nueva o modificada debe verse **completa, legible y alineada**.
No se da un cambio por terminado sin haberlo comprobado así:

1. **Nada tapado ni cortado.** Ningún texto, número, botón o casilla puede
   quedar oculto, superpuesto o recortado (por ejemplo, «Analista-Principa»,
   un monto sin su último dígito o un botón fuera de la ventana). Si no entra:
   ajustar anchos, permitir salto de línea, acortar el texto con «…» (solo
   en nombres largos, nunca en cifras) o usar la barra de desplazamiento.
2. **Dos tamaños de ventana.** Revisar con capturas reales en la ventana más
   chica que permite el programa (**1280×690**) y en una pantalla grande
   (**~1900×1000**). Los botones de acción deben verse siempre, sin
   desplazarse.
3. **Respetar la grilla.** Los bloques de una pantalla (tarjetas, tablas,
   paneles) comparten bordes y espacios: el borde de un panel cae bajo el
   borde de una tarjeta, y el espacio entre bloques es el mismo
   (`e.ESPACIO`). Nada «a medio camino».
4. **Mantener el estilo del programa.** Usar las piezas de `componentes.py`
   (`boton`, `Campo`, `Tabla`, `TarjetaResumen`…), los colores y medidas de
   `estilos.py` y los iconos de `iconos.py`. No inventar estilos nuevos para
   un solo lugar; si algo ya existe en otra pantalla, se ve igual.
5. **Mirar con ojo de diseño, no solo de «que funcione».** Además de que nada
   se rompa, revisar: jerarquía (lo importante destaca), columnas en un orden
   lógico (lo clave a la izquierda, textos largos al final), sin huecos
   grandes ni ruido repetido, y colores con significado (verde = bien,
   amarillo = atención, rojo = problema).
6. **Medir cuando la vista engaña.** Si hay duda sobre alineación o tamaño,
   medir los anchos reales de los elementos (por ejemplo, con
   `winfo_width()` o `grid_bbox()`) en lugar de confiar solo en la captura.
7. **Solo lo pedido.** No cambiar textos, orden, columnas ni colores que el
   dueño no pidió; si para arreglar algo hace falta mover otra cosa, avisar
   antes y explicar por qué.

## Reglas del dinero (importantes)
- Precios y costos por unidad se guardan **exactos (hasta 6 decimales)** para
  que una docena a S/ 22 sume 22.00 y no 21.96. Los totales se redondean a 2.
- El precio por mayor se puede escribir **por unidad o por docena** (cada
  producto recuerda cuál); siempre se guarda por unidad.
- La huella digital, los gastos y el registro de accesos **no se borran ni se
  editan** (tienen sellos encadenados). Una venta no se borra: se anula.
- Un producto con ventas o compras no se borra: se oculta.
