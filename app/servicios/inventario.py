"""Lógica de productos y stock."""
import random
import re
import unicodedata
from contextlib import contextmanager

from app import config
from app.base_datos.conexion import transaccion
from app.modelos.producto import Producto

COLUMNAS = ("id, codigo, categoria, nombre, costo, precio_unidad, "
            "precio_mayor, stock, stock_minimo, activo, creado, mayor_por")

# El precio por mayor se ESCRIBE por docena (S/ 22 la docena) pero se guarda
# por unidad y exacto (22 / 12 = 1.833333): así 12 unidades vuelven a sumar
# 22.00 y no 21.96.
DOCENA = 12


def mayor_por_docena(precio_unidad_mayor):
    """1.833333 -> 22.0 (lo que se muestra en pantalla)."""
    return round((precio_unidad_mayor or 0) * DOCENA, 2)


def mayor_por_unidad(precio_docena):
    """22 -> 1.833333 (lo que se guarda)."""
    return round((precio_docena or 0) / DOCENA, 6)


# Cada producto recuerda cómo se escribe su precio por mayor: por docena
# (calzones, medias) o por unidad (polos que se venden de 3 o de 6).
POR_UNIDAD, POR_DOCENA = "unidad", "docena"
MODOS_MAYOR = (POR_UNIDAD, POR_DOCENA)


def mayor_escrito_a_unidad(valor, modo):
    """Lo escrito en pantalla -> precio por unidad que se guarda."""
    return mayor_por_unidad(valor) if modo == POR_DOCENA else round(valor or 0, 6)


def mayor_para_mostrar(precio_unidad_mayor, modo):
    """Precio por unidad guardado -> lo que se escribe en pantalla."""
    if modo == POR_DOCENA:
        return mayor_por_docena(precio_unidad_mayor)
    return round(precio_unidad_mayor or 0, 2)


def _modo(mayor_por):
    if mayor_por not in MODOS_MAYOR:
        raise ValueError("Precio por mayor: elige si es por unidad o por docena.")
    return mayor_por


def _sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def normalizar(texto):
    """Para comparar: sin tildes, sin mayúsculas, sin espacios repetidos."""
    return " ".join(_sin_tildes(str(texto)).casefold().split())


@contextmanager
def _usar(con):
    """Usa la conexión recibida o abre una transacción propia."""
    if con is not None:
        yield con
    else:
        with transaccion() as nueva:
            yield nueva


def _a_producto(fila):
    return Producto(**dict(fila)) if fila else None


def _obtener(con, producto_id):
    fila = con.execute(f"SELECT {COLUMNAS} FROM productos WHERE id = ?",
                       (producto_id,)).fetchone()
    return _a_producto(fila)

# ------------------------------------------------------------------ códigos
def prefijo_categoria(categoria):
    """'Camisas' -> 'CAM', 'Pantalón' -> 'PAN'."""
    letras = re.sub(r"[^A-Za-z]", "", _sin_tildes(categoria)).upper()
    return (letras[:3] or "GEN").ljust(3, "X")


def _numeros_usados(con):
    """Los números que ya tiene algún producto, ocultos incluidos."""
    usados = set()
    for fila in con.execute("SELECT codigo FROM productos"):
        final = re.search(r"(\d+)$", fila["codigo"])
        if final:
            usados.add(int(final.group(1)))
    return usados


def _digitos_necesarios(cuantos_usados):
    """3 cifras alcanzan para 999 productos; si se llena, se usa una más."""
    digitos = DIGITOS_CODIGO
    while cuantos_usados >= 10 ** digitos - 1:
        digitos += 1
    return digitos


def _generar_codigo(con, categoria):
    """Un código libre para la categoría: PREFIJO + un número AL AZAR.

    El número es único entre TODOS los productos (no por familia), así
    escribir solo los dígitos en el buscador lleva a un único producto. Al
    azar y no correlativo: el número no dice nada, solo identifica.

    Los códigos que ya existen NO se tocan nunca: en las tiendas que ya usan
    el programa están anotados en papel. Esto vale solo para los nuevos.
    """
    prefijo = prefijo_categoria(categoria)
    usados = _numeros_usados(con)
    digitos = _digitos_necesarios(len(usados))
    libres = [n for n in range(1, 10 ** digitos) if n not in usados]
    return f"{prefijo}-{random.choice(libres):0{digitos}d}"


def generar_codigo(categoria):
    """Siguiente código libre para una categoría (ej. 'CAM-004')."""
    with _usar(None) as con:
        return _generar_codigo(con, categoria)

# ------------------------------------------------------------------ búsquedas
def obtener_producto(producto_id, con=None):
    with _usar(con) as c:
        return _obtener(c, producto_id)


def buscar_por_codigo(codigo, incluir_inactivos=False, con=None):
    sql = f"SELECT {COLUMNAS} FROM productos WHERE codigo = ?"
    if not incluir_inactivos:
        sql += " AND activo = 1"
    with _usar(con) as c:
        return _a_producto(c.execute(sql, (codigo.strip().upper(),)).fetchone())


def buscar_por_nombre(nombre, incluir_inactivos=False, con=None):
    """Busca un producto por nombre exacto (sin importar mayúsculas ni tildes)."""
    buscado = normalizar(nombre)
    sql = f"SELECT {COLUMNAS} FROM productos"
    if not incluir_inactivos:
        sql += " WHERE activo = 1"
    with _usar(con) as c:
        for fila in c.execute(sql):
            if normalizar(fila["nombre"]) == buscado:
                return _a_producto(fila)
    return None


def buscar_existente(codigo="", nombre="", incluir_inactivos=True, con=None):
    """Si hay código, busca por código. Si no, por nombre exacto."""
    if codigo and codigo.strip():
        return buscar_por_codigo(codigo, incluir_inactivos, con)
    if nombre and nombre.strip():
        return buscar_por_nombre(nombre, incluir_inactivos, con)
    return None


# Palabras de enlace que no ayudan a encontrar nada («pantalón DE bebé»)
DIGITOS_CODIGO = 3     # «POL-052»: 3 cifras alcanzan para 999 productos

# Dónde busca el buscador de Ventas e Inventario (Configuración → Búsqueda).
POR_CODIGO, POR_PRODUCTO, AMBOS = "codigo", "producto", "ambos"
MODOS_BUSQUEDA = (POR_CODIGO, POR_PRODUCTO, AMBOS)
NOMBRE_MODO = {POR_CODIGO: "Por código", POR_PRODUCTO: "Por producto",
               AMBOS: "Por código y producto"}
ETIQUETA_BUSCADOR = {POR_CODIGO: "Buscar por código (F2)",
                     POR_PRODUCTO: "Buscar por producto (F2)",
                     AMBOS: "Buscar por código o nombre (F2)"}
AYUDA_BUSCADOR = {POR_CODIGO: "Código: 934, pan934, PAN-934",
                  POR_PRODUCTO: "Nombre o categoría del producto",
                  AMBOS: "Código, nombre o categoría"}
AYUDA_MODO = {
    POR_CODIGO: "Se escribe el código: 934, pan934, PAN-934. Lo más rápido "
                "si tu gente se sabe los códigos.",
    POR_PRODUCTO: "Se escribe el nombre: polo básico, talla 0, calzón niña.",
    AMBOS: "Se puede escribir cualquiera de los dos. Es como viene de fábrica.",
}
_CLAVE_MODO = "busqueda_productos"

_PALABRAS_VACIAS = {"de", "del", "la", "las", "el", "los", "y"}


def _piezas(texto):
    """Las palabras de un texto ya normalizado, separando también los guiones
    («2-4 años» -> «2», «4», «anos»)."""
    return re.findall(r"[a-z0-9ñ]+", texto)


def _numero_de_codigo(pieza):
    """True si ese número es parte de un código y no una talla.

    Nadie escribe «talla 002»: los ceros adelante solo aparecen en los
    códigos («PAN-016»). Así «0» sigue encontrando la talla 0 y «002»
    encuentra los códigos que terminan en 002.
    """
    return len(pieza) > 1 and pieza.startswith("0")


def _sin_guiones(texto):
    return re.sub(r"[-\s]+", "", texto)


def _numero_final(codigo):
    """Los dígitos del final del código: «pan-934» -> «934»."""
    final = re.search(r"(\d+)$", codigo)
    return final.group(1) if final else ""


def _solo_letras_y_numeros(palabra):
    """True si la palabra son letras y números (los guiones no estorban).

    Los guiones se aceptan porque los llevan los códigos («POL-001») y las
    tallas en rango («2-4»). Cualquier otro signo (puntos, comas, #…) hace
    que no encuentre nada: si no, «.........0» tiraba los puntos y buscaba
    el 0 como si no se hubiera escrito nada raro.
    """
    return bool(re.fullmatch(r"[a-z0-9ñ]+", _sin_guiones(palabra)))


def _parece_codigo(palabra):
    """True si lo escrito mezcla letras y números («pol-001», «pan016»).

    Las tallas en rango («2-4») son solo números: esas no son códigos.
    """
    return (any(c.isalpha() for c in palabra)
            and any(c.isdigit() for c in palabra))


def coincide(texto, producto, modo=AMBOS):
    """True si lo escrito encuentra a este producto.

    `modo` dice dónde mirar: solo el código, solo el producto (nombre y
    categoría) o las dos cosas. Se elige en Configuración y vale para Ventas
    e Inventario; el resto del programa busca siempre en las dos.

    Reglas (cuando el modo las deja):
    - cada palabra escrita tiene que encontrarse (en cualquier orden);
    - si se escriben SOLO números, es el código: «934» o «93» encuentran
      PAN-934; la talla se busca con su palabra («talla 0»);
    - dentro de una frase, un número tiene que ser un número completo del
      nombre: «bebe 0» encuentra «talla 0», pero no el 0 de «talla 10»;
    - los dígitos de un código lo encuentran solo a él («437» -> PAN-437),
      y un número con ceros adelante siempre es código, nunca talla;
    - una palabra encuentra las palabras que EMPIEZAN así: «pantal» encuentra
      «Pantalón», «bebe» encuentra «bebé» (no trozos del medio);
    - lo que mezcla letras y números es un CÓDIGO y solo busca en el código:
      «POL-001» trae ese producto y ninguno más, aunque otros nombres
      tengan un 1 suelto;
    - «de», «la», «el»… no cuentan."""
    por_codigo = modo in (POR_CODIGO, AMBOS)
    por_producto = modo in (POR_PRODUCTO, AMBOS)
    codigo = normalizar(producto.codigo)
    numeros_codigo = [p for p in _piezas(codigo) if p.isdigit()] if por_codigo else []

    solo_numeros = normalizar(texto).strip()
    if solo_numeros.isdigit() and por_codigo:
        # Solo números: es el código. Quien atiende teclea «934» (o «93»
        # mientras lo piensa) y no quiere tallas, quiere ese producto.
        # La talla se busca con su palabra: «talla 0».
        return _numero_final(codigo).startswith(solo_numeros)

    escrito = [w for w in normalizar(texto).split() if w not in _PALABRAS_VACIAS]
    palabras = (_piezas(normalizar(f"{producto.nombre} {producto.categoria}"))
                if por_producto else [])
    numeros = {int(w) for w in palabras if w.isdigit()}
    letras = [w for w in palabras if not w.isdigit()]
    if por_codigo:
        letras += _piezas(codigo)

    def encuentra(pieza):
        if pieza.isdigit():
            if pieza in numeros_codigo:
                return True                  # son los dígitos de su código
            if _numero_de_codigo(pieza):     # con ceros adelante: solo código
                return any(n.startswith(pieza) for n in numeros_codigo)
            return int(pieza) in numeros
        return any(w.startswith(pieza) for w in letras)

    for palabra in escrito:
        if not _sin_guiones(palabra):
            # Un guion suelto, de los que separan nombres como «Polo Basico
            # - Peinado». No dice nada: se pasa por alto, como «de» o «la».
            continue
        if not _solo_letras_y_numeros(palabra):
            return False                   # escribió signos raros
        if _parece_codigo(palabra):
            # Un código se busca SOLO contra el código. Si no, «POL-001» se
            # partía en «pol» y «001», y el 001 (que es 1) encontraba a
            # cualquier producto con un 1 en el nombre: «Polo … 20 al 1».
            # El guion no hace falta: «pan934» es lo mismo que «PAN-934».
            if not por_codigo:
                return False
            if not _sin_guiones(codigo).startswith(_sin_guiones(palabra)):
                return False
            continue
        piezas = _piezas(palabra)
        if not piezas or not all(encuentra(p) for p in piezas):
            return False
    return True


def modo_busqueda():
    """Dónde busca el buscador de Ventas e Inventario en esta PC.

    Se guarda en ajustes.json, igual que las pestañas ocultas: es de cada
    computadora y restaurar un respaldo no lo cambia.
    """
    from app.servicios import respaldos
    guardado = respaldos.leer_ajustes().get(_CLAVE_MODO)
    return guardado if guardado in MODOS_BUSQUEDA else AMBOS


def poner_modo_busqueda(modo):
    """Cambia dónde busca Ventas e Inventario. Devuelve el modo guardado."""
    if modo not in MODOS_BUSQUEDA:
        raise ValueError("Elige por código, por producto o por los dos.")
    from app.servicios import respaldos
    ajustes = respaldos.leer_ajustes()
    ajustes[_CLAVE_MODO] = modo
    respaldos.guardar_ajustes(ajustes)
    return modo


def buscar_productos(texto="", solo_bajo_stock=False, con=None, modo=None):
    """Lista productos activos que coinciden con lo escrito (ver coincide()).

    modo None = el elegido en Configuración (Ventas e Inventario). Las demás
    pantallas pasan `modo=AMBOS` para buscar siempre en las dos cosas.
    """
    if modo is None:
        modo = modo_busqueda()
    with _usar(con) as c:
        filas = c.execute(f"SELECT {COLUMNAS} FROM productos WHERE activo = 1 "
                          "ORDER BY categoria, codigo").fetchall()
    resultado = []
    for fila in filas:
        p = _a_producto(fila)
        if solo_bajo_stock and not p.bajo_stock:
            continue
        if coincide(texto, p, modo):
            resultado.append(p)
    return resultado


def listar_categorias(con=None):
    with _usar(con) as c:
        filas = c.execute("SELECT DISTINCT categoria FROM productos "
                          "WHERE activo = 1 ORDER BY categoria").fetchall()
    return [f["categoria"] for f in filas]

# --------------------------------------------------------------------- crear
def _categoria_canonica(con, categoria):
    """Si 'camisas' ya existe como 'Camisas', reutiliza la forma existente."""
    categoria = " ".join(categoria.split())
    for fila in con.execute("SELECT DISTINCT categoria FROM productos"):
        if normalizar(fila["categoria"]) == normalizar(categoria):
            return fila["categoria"]
    return categoria


def _nombre_repetido(con, nombre, excepto_id=None):
    """Devuelve el producto que ya usa ese nombre, o None."""
    buscado = normalizar(nombre)
    for fila in con.execute(f"SELECT {COLUMNAS} FROM productos"):
        if fila["id"] != excepto_id and normalizar(fila["nombre"]) == buscado:
            return _a_producto(fila)
    return None


def _validar(nombre, categoria, costo, precio_unidad, precio_mayor,
             stock, stock_minimo):
    nombre = " ".join(str(nombre).split())
    categoria = " ".join(str(categoria).split())
    if not nombre:
        raise ValueError("Escribe el nombre del producto.")
    if not categoria:
        raise ValueError("Escribe la categoría del producto.")
    if min(costo, precio_unidad, precio_mayor) < 0:
        raise ValueError("Costo y precios no pueden ser negativos.")
    if stock < 0 or stock_minimo < 0:
        raise ValueError("El stock no puede ser negativo.")
    return nombre, categoria


def crear_producto(nombre, categoria, costo=0, precio_unidad=0, precio_mayor=0,
                   stock=0, stock_minimo=None, codigo="", con=None,
                   mayor_por=POR_DOCENA):
    """Crea un producto. Si no se da código, se genera uno automático.

    Si había un producto quitado con el mismo nombre, NO se revive: el que se
    crea es un producto nuevo, con su propio código. El viejo se queda oculto
    con sus ventas.
    """
    mayor_por = _modo(mayor_por)
    if stock_minimo is None:
        stock_minimo = config.STOCK_MINIMO_DEFECTO
    nombre, categoria = _validar(nombre, categoria, costo, precio_unidad,
                                 precio_mayor, stock, stock_minimo)
    with _usar(con) as c:
        repetido = _nombre_repetido(c, nombre)
        if repetido and repetido.activo:
            raise ValueError(f"Ya existe un producto con ese nombre: "
                             f"{repetido.codigo}.")
        categoria = _categoria_canonica(c, categoria)
        if repetido and not tiene_historial(repetido.id, con=c):
            _borrar(c, repetido.id)          # quitado y sin historial: estorba
        # Si el repetido está quitado pero tiene ventas, se queda donde está:
        # este producto nuevo es otro, con su propio código. Antes revivía al
        # viejo, y aparecía un producto «nuevo» con ventas de hace meses.
        codigo = (codigo or "").strip().upper() or _generar_codigo(c, categoria)
        if c.execute("SELECT 1 FROM productos WHERE codigo = ?",
                     (codigo,)).fetchone():
            raise ValueError(f"El código {codigo} ya existe.")
        cur = c.execute(
            "INSERT INTO productos (codigo, categoria, nombre, costo, "
            "precio_unidad, precio_mayor, stock, stock_minimo, mayor_por) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (codigo, categoria, nombre, costo, precio_unidad, precio_mayor,
             stock, stock_minimo, mayor_por))
        return _obtener(c, cur.lastrowid)
    


# ---------------------------------------------------------- editar y quitar
def actualizar_producto(producto_id, nombre, categoria, costo, precio_unidad,
                        precio_mayor, stock, stock_minimo, codigo="",
                        mayor_por=None):
    """Edita un producto. Si el código viene vacío, se conserva el actual.
    mayor_por None = no cambia cómo se escribe su precio por mayor."""
    if mayor_por is not None:
        _modo(mayor_por)
    nombre, categoria = _validar(nombre, categoria, costo, precio_unidad,
                                 precio_mayor, stock, stock_minimo)
    with _usar(None) as c:
        actual = _obtener(c, producto_id)
        if actual is None:
            raise ValueError("El producto ya no existe.")
        repetido = _nombre_repetido(c, nombre, excepto_id=producto_id)
        if repetido and repetido.activo:
            raise ValueError(f"Ya existe otro producto con ese nombre: "
                             f"{repetido.codigo}.")
        if repetido and not tiene_historial(repetido.id, con=c):
            _borrar(c, repetido.id)          # quitado y sin historial: estorba
        categoria = _categoria_canonica(c, categoria)
        codigo = (codigo or "").strip().upper() or actual.codigo
        otro = c.execute("SELECT 1 FROM productos WHERE codigo = ? AND id != ?",
                         (codigo, producto_id)).fetchone()
        if otro:
            raise ValueError(f"El código {codigo} ya lo usa otro producto.")
        c.execute(
            "UPDATE productos SET codigo=?, categoria=?, nombre=?, costo=?, "
            "precio_unidad=?, precio_mayor=?, stock=?, stock_minimo=?, "
            "mayor_por=? WHERE id=?",
            (codigo, categoria, nombre, costo, precio_unidad, precio_mayor,
             stock, stock_minimo, mayor_por or actual.mayor_por, producto_id))
        return _obtener(c, producto_id)


def productos_de_categoria(categoria, con=None):
    """Cuántos productos (en el inventario) tiene esa categoría."""
    with _usar(con) as c:
        fila = c.execute("SELECT COUNT(*) AS n FROM productos WHERE activo = 1 "
                         "AND categoria = ?", (categoria,)).fetchone()
    return fila["n"]


def quitar_categoria(categoria, nueva):
    """Quita una categoría: sus productos pasan a `nueva`. Los códigos no
    cambian. Devuelve cuántos productos se movieron."""
    categoria = " ".join(str(categoria).split())
    nueva = " ".join(str(nueva).split())
    if not categoria:
        raise ValueError("Elige la categoría que quieres quitar.")
    if not nueva:
        raise ValueError("Escribe la categoría a la que pasarán los productos.")
    with _usar(None) as c:
        existe = c.execute("SELECT categoria FROM productos WHERE activo = 1 "
                           "AND categoria = ? LIMIT 1", (categoria,)).fetchone()
        if not existe:
            raise ValueError("Esa categoría no tiene productos: ya no aparece.")
        if normalizar(nueva) == normalizar(categoria):
            raise ValueError("Elige una categoría distinta a la que quitas.")
        destino = _categoria_canonica(c, nueva)
        cursor = c.execute("UPDATE productos SET categoria = ? "
                           "WHERE categoria = ?", (destino, categoria))
        return cursor.rowcount


def desactivar_producto(producto_id):
    """'Quita' un producto sin perder su historial (queda oculto)."""
    with _usar(None) as c:
        c.execute("UPDATE productos SET activo = 0 WHERE id = ?",
                  (producto_id,))


# Dónde puede aparecer un producto ya vendido, comprado o cambiado.
_HISTORIAL = (("venta_detalle", "producto_id"), ("compra_detalle", "producto_id"),
              ("devoluciones", "producto_id"), ("devoluciones", "producto_nuevo_id"),
              ("huella", "producto_id"))


def tiene_historial(producto_id, con=None):
    """True si el producto ya se vendió, se compró o entró en un cambio."""
    with _usar(con) as c:
        tablas = {f["name"] for f in c.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
        return any(
            c.execute(f"SELECT 1 FROM {tabla} WHERE {columna} = ? LIMIT 1",
                      (producto_id,)).fetchone()
            for tabla, columna in _HISTORIAL if tabla in tablas)


def _borrar(c, producto_id):
    """Borra de verdad un producto SIN historial (y su tamaño de paquete)."""
    if c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' "
                 "AND name = 'producto_paquete'").fetchone():
        c.execute("DELETE FROM producto_paquete WHERE producto_id = ?",
                  (producto_id,))
    c.execute("DELETE FROM productos WHERE id = ?", (producto_id,))


def quitar_producto(producto_id):
    """Quita un producto del inventario. Devuelve 'borrado' u 'oculto'.

    - Si nunca se vendió, compró ni cambió: se BORRA por completo de la base
      (el nombre queda libre para crear otro igual).
    - Si ya tiene historial no se puede borrar (las ventas, la caja, los
      reportes y la huella lo necesitan): se oculta. Si después se crea otro
      producto con el mismo nombre, este vuelve con los datos nuevos.
    """
    with _usar(None) as c:
        if _obtener(c, producto_id) is None:
            raise ValueError("El producto ya no existe.")
        if tiene_historial(producto_id, con=c):
            c.execute("UPDATE productos SET activo = 0 WHERE id = ?",
                      (producto_id,))
            return "oculto"
        _borrar(c, producto_id)
        return "borrado"


# ------------------------------------------------------------------- resumen
def resumen_stock(con=None):
    """Totales para las tarjetas de la pantalla de inventario."""
    with _usar(con) as c:
        fila = c.execute(
            "SELECT COUNT(*) AS productos, "
            "COALESCE(SUM(stock), 0) AS unidades, "
            "COALESCE(SUM(stock * costo), 0) AS valor, "
            "COALESCE(SUM(CASE WHEN stock <= stock_minimo THEN 1 ELSE 0 END), 0) "
            "AS bajo_stock FROM productos WHERE activo = 1").fetchone()
    return {"productos": fila["productos"], "unidades": fila["unidades"],
            "valor": round(fila["valor"], 2), "bajo_stock": fila["bajo_stock"]}