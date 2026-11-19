"""Seguridad: usuarios con contraseña y las claves del programa.

- Al abrir el programa se entra con USUARIO + CONTRASEÑA. Cada persona que
  vende tiene su usuario; su nombre queda anotado en lo que registra.
- Los usuarios se llaman «Analista-NombreDeLaPersona»: se escribe solo el
  nombre («marta pérez») y queda «Analista-MartaPérez».
- La ganancia se protege con la CLAVE DE ADMINISTRACIÓN (la del dueño). Al
  escribirla bien, la ganancia se ve 60 segundos y luego se oculta sola.
- Las contraseñas nunca se guardan: solo su «huella» (PBKDF2 con sal).
- Clave de recuperación: se muestra UNA vez al crear la primera cuenta. Sirve
  para volver a poner una contraseña olvidada sin perder datos.
- Tras 5 contraseñas malas seguidas, se bloquea 30 segundos.

Las tablas se crean solas (CREATE TABLE IF NOT EXISTS).
"""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta

from app.servicios.inventario import _usar, normalizar

PREFIJO_USUARIO = "Analista-"
LUGAR_INGRESO = "Ingreso al programa"
LUGAR_RECUPERACION = "Clave de recuperación"
SEGUNDOS_GANANCIA = 60
INTENTOS_MAXIMOS = 5
SEGUNDOS_BLOQUEO = 30
MIN_CLAVE = 4
_VUELTAS = 200_000
_ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"     # sin 0/O ni 1/I (se confunden)

_TABLAS = """
CREATE TABLE IF NOT EXISTS usuarios (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    sal    TEXT NOT NULL,
    huella TEXT NOT NULL,
    activo INTEGER NOT NULL DEFAULT 1,
    creado TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS seguridad_ajustes (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
"""

# Estado en memoria (se pierde al cerrar el programa, a propósito).
_estado = {"usuario": None, "ganancia_hasta": None, "fallos": 0,
           "bloqueado_hasta": None}


def reiniciar_estado():
    """Cierra la sesión y bloquea la ganancia (también la usan las pruebas)."""
    _estado.update(usuario=None, ganancia_hasta=None, fallos=0,
                   bloqueado_hasta=None)


def _preparar(con):
    con.executescript(_TABLAS)
    return con


def _ahora(ahora):
    return ahora or datetime.now()


def _anotar(tipo, lugar, usuario, resultado, detalle="", ahora=None):
    """Anota el intento en el registro de accesos (Huella digital → Seguridad).
    Si no se puede anotar, el ingreso sigue igual."""
    try:
        from app.servicios import accesos
        accesos.registrar(tipo, lugar, usuario, resultado, detalle, ahora)
    except Exception:
        pass


def _revisar_bloqueo_anotado(ahora, tipo, lugar, usuario):
    """Como _revisar_bloqueo, pero anota el intento hecho con el programa
    bloqueado."""
    try:
        _revisar_bloqueo(ahora)
    except ValueError:
        _anotar(tipo, lugar, usuario, "bloqueado", "programa bloqueado", ahora)
        raise


# ----------------------------------------------------------------- huellas
def _huella(clave, sal):
    return hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"),
                               bytes.fromhex(sal), _VUELTAS).hex()


def _nueva_huella(clave):
    sal = secrets.token_hex(16)
    return sal, _huella(clave, sal)


def _coincide(clave, sal, huella):
    return hmac.compare_digest(_huella(clave, sal), huella)


def _validar_clave(clave, que="La contraseña"):
    if not isinstance(clave, str) or len(clave) < MIN_CLAVE:
        raise ValueError(f"{que} debe tener al menos {MIN_CLAVE} caracteres.")


def formato_nombre(nombre):
    """'marta pérez' -> 'Analista-MartaPérez' (también acepta 'analista-marta').

    Falla con ValueError si no queda ningún nombre.
    """
    texto = " ".join(str(nombre or "").split())
    if normalizar(texto).startswith(normalizar(PREFIJO_USUARIO)):
        texto = texto[len(PREFIJO_USUARIO):]
    palabras = [p for p in re.split(r"[\s\-]+", texto) if p]
    if not palabras:
        raise ValueError("Escribe el nombre del usuario.")
    return PREFIJO_USUARIO + "".join(p[0].upper() + p[1:].lower()
                                     for p in palabras)


def _validar_nombre(nombre):
    nombre = formato_nombre(nombre)
    if len(nombre) > 40:
        raise ValueError("El nombre del usuario es muy largo.")
    return nombre


# ------------------------------------------------------------ ajustes (dueño)
def _leer(con, clave):
    f = con.execute("SELECT valor FROM seguridad_ajustes WHERE clave = ?",
                    (clave,)).fetchone()
    return f["valor"] if f else None


def _guardar(con, clave, valor):
    con.execute("INSERT INTO seguridad_ajustes (clave, valor) VALUES (?, ?) "
                "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
                (clave, valor))


def leer_ajuste(clave, con=None):
    """Lee un ajuste guardado en la base (lo usa servicios/pestanas)."""
    with _usar(con) as c:
        _preparar(c)
        return _leer(c, clave)


def guardar_ajuste(clave, valor, con=None):
    """Guarda un ajuste en la base (lo usa servicios/pestanas)."""
    with _usar(con) as c:
        _preparar(c)
        _guardar(c, clave, valor)


def _guardar_clave_dueno(con, clave):
    sal, huella = _nueva_huella(clave)
    _guardar(con, "dueno_sal", sal)
    _guardar(con, "dueno_huella", huella)


def _nueva_recuperacion(con):
    """Crea y guarda una clave de recuperación nueva. Devuelve el texto."""
    texto = "".join(secrets.choice(_ALFABETO) for _ in range(16))
    sal, huella = _nueva_huella(texto)
    _guardar(con, "rec_sal", sal)
    _guardar(con, "rec_huella", huella)
    return "-".join(texto[i:i + 4] for i in range(0, 16, 4))


def _limpiar_recuperacion(texto):
    return re.sub(r"[\s\-]", "", str(texto or "")).upper()


# ------------------------------------------------------------ primer arranque
def hay_configuracion(con=None):
    """True si ya se creó la primera cuenta (usuario y clave del dueño)."""
    with _usar(con) as c:
        _preparar(c)
        return (_leer(c, "dueno_huella") is not None and c.execute(
            "SELECT 1 FROM usuarios WHERE activo = 1").fetchone() is not None)


def configurar_primera_vez(nombre, clave_usuario, clave_dueno, con=None):
    """Crea el primer usuario y la clave de administración.

    Devuelve la clave de recuperación (se muestra una sola vez: hay que
    guardarla).
    """
    nombre = _validar_nombre(nombre)
    _validar_clave(clave_usuario, "La contraseña del usuario")
    _validar_clave(clave_dueno, "La clave de administración")
    if clave_usuario == clave_dueno:
        raise ValueError("La clave de administración debe ser distinta a la del "
                         "usuario.")
    with _usar(con) as c:
        _preparar(c)
        if hay_configuracion(c):
            raise ValueError("El programa ya tiene usuarios creados.")
        sal, huella = _nueva_huella(clave_usuario)
        c.execute("INSERT INTO usuarios (nombre, sal, huella, creado) "
                  "VALUES (?, ?, ?, ?)",
                  (nombre, sal, huella,
                   datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        _guardar_clave_dueno(c, clave_dueno)
        return _nueva_recuperacion(c)


# ------------------------------------------------------------------ bloqueo
def _revisar_bloqueo(ahora):
    hasta = _estado["bloqueado_hasta"]
    if hasta and ahora < hasta:
        resta = int((hasta - ahora).total_seconds()) + 1
        raise ValueError(f"Demasiados intentos. Espera {resta} segundos.")
    if hasta:
        _estado["bloqueado_hasta"], _estado["fallos"] = None, 0


def _fallo(ahora):
    _estado["fallos"] += 1
    if _estado["fallos"] >= INTENTOS_MAXIMOS:
        _estado["bloqueado_hasta"] = ahora + timedelta(seconds=SEGUNDOS_BLOQUEO)


def _acierto():
    _estado["fallos"] = 0
    _estado["bloqueado_hasta"] = None


# ----------------------------------------------------------------- usuarios
def _buscar_usuario(c, nombre):
    """El usuario activo con ese nombre (sirve «marta» o «Analista-Marta»)."""
    try:
        buscado = normalizar(formato_nombre(nombre))
    except ValueError:
        return None
    return next((f for f in c.execute(
        "SELECT * FROM usuarios WHERE activo = 1")
        if normalizar(f["nombre"]) == buscado), None)


def listar_usuarios(con=None):
    """Usuarios activos [{'id', 'nombre'}], por orden alfabético."""
    with _usar(con) as c:
        _preparar(c)
        return [{"id": f["id"], "nombre": f["nombre"]} for f in c.execute(
            "SELECT id, nombre FROM usuarios WHERE activo = 1 "
            "ORDER BY nombre COLLATE NOCASE")]


def iniciar_sesion(nombre, clave, ahora=None, con=None):
    """Entra al programa. Devuelve {'id', 'nombre'} o falla con ValueError."""
    ahora = _ahora(ahora)
    escrito = str(nombre or "").strip()
    _revisar_bloqueo_anotado(ahora, "ingreso", LUGAR_INGRESO, escrito)
    with _usar(con) as c:
        _preparar(c)
        u = _buscar_usuario(c, nombre)
    if u is None or not _coincide(str(clave or ""), u["sal"], u["huella"]):
        _fallo(ahora)
        _anotar("ingreso", LUGAR_INGRESO, escrito, "fallo",
                "usuario inexistente" if u is None else "contraseña incorrecta",
                ahora)
        raise ValueError("Usuario o contraseña incorrectos.")
    _acierto()
    _anotar("ingreso", LUGAR_INGRESO, u["nombre"], "acierto", "", ahora)
    _estado["usuario"] = {"id": u["id"], "nombre": u["nombre"]}
    return dict(_estado["usuario"])


def usuario_actual():
    """El usuario que entró ({'id', 'nombre'}) o None."""
    return dict(_estado["usuario"]) if _estado["usuario"] else None


def nombre_usuario():
    """Nombre de quien está en el programa ('' si nadie entró)."""
    return _estado["usuario"]["nombre"] if _estado["usuario"] else ""


def cerrar_sesion():
    reiniciar_estado()


def crear_usuario(nombre, clave, con=None):
    """Agrega un usuario nuevo. Devuelve su id."""
    nombre = _validar_nombre(nombre)
    _validar_clave(clave, "La contraseña del usuario")
    with _usar(con) as c:
        _preparar(c)
        if _buscar_usuario(c, nombre):
            raise ValueError(f"Ya existe un usuario llamado «{nombre}».")
        if _es_clave_de_jefe(c, clave):
            raise ValueError("Esa contraseña es una clave del programa: elige "
                             "otra.")
        sal, huella = _nueva_huella(clave)
        return c.execute(
            "INSERT INTO usuarios (nombre, sal, huella, creado) VALUES (?, ?, ?, ?)",
            (nombre, sal, huella,
             datetime.now().strftime("%Y-%m-%d %H:%M:%S"))).lastrowid


def cambiar_clave_usuario(nombre, clave_actual, clave_nueva, con=None):
    """El usuario cambia su propia contraseña (pide la actual)."""
    _validar_clave(clave_nueva, "La contraseña nueva")
    with _usar(con) as c:
        _preparar(c)
        u = _buscar_usuario(c, nombre)
        if u is None or not _coincide(str(clave_actual or ""), u["sal"],
                                      u["huella"]):
            raise ValueError("La contraseña actual no es correcta.")
        if _es_clave_de_jefe(c, clave_nueva):
            raise ValueError("Esa contraseña es una clave del programa: elige "
                             "otra.")
        sal, huella = _nueva_huella(clave_nueva)
        c.execute("UPDATE usuarios SET sal = ?, huella = ? WHERE id = ?",
                  (sal, huella, u["id"]))


def poner_clave_usuario(usuario_id, clave_nueva, con=None):
    """Pone una contraseña nueva a un usuario que la olvidó (sin pedir la vieja).

    Quien lo llama debe haber comprobado antes la clave de administración."""
    _validar_clave(clave_nueva, "La contraseña nueva")
    with _usar(con) as c:
        _preparar(c)
        if c.execute("SELECT 1 FROM usuarios WHERE id = ? AND activo = 1",
                     (usuario_id,)).fetchone() is None:
            raise ValueError("Ese usuario ya no existe.")
        if _es_clave_de_jefe(c, clave_nueva):
            raise ValueError("Esa contraseña es una clave del programa: elige "
                             "otra.")
        sal, huella = _nueva_huella(clave_nueva)
        c.execute("UPDATE usuarios SET sal = ?, huella = ? WHERE id = ?",
                  (sal, huella, usuario_id))


def quitar_usuario(usuario_id, con=None):
    """Desactiva un usuario (su nombre sigue en lo que ya registró).

    No deja quitar al usuario que está dentro ni al último que queda.
    """
    with _usar(con) as c:
        _preparar(c)
        u = c.execute("SELECT id FROM usuarios WHERE id = ? AND activo = 1",
                      (usuario_id,)).fetchone()
        if u is None:
            raise ValueError("Ese usuario ya no existe.")
        if _estado["usuario"] and _estado["usuario"]["id"] == usuario_id:
            raise ValueError("No puedes quitar al usuario con el que entraste.")
        if c.execute("SELECT COUNT(*) FROM usuarios WHERE activo = 1"
                     ).fetchone()[0] <= 1:
            raise ValueError("Debe quedar al menos un usuario.")
        c.execute("UPDATE usuarios SET activo = 0 WHERE id = ?", (usuario_id,))


# --------------------------------------------------------- ganancia (dueño)
# ------------------------------------------------------------------- claves
# Además de las contraseñas de los usuarios (los que venden) hay varias CLAVES:
#   «admin» (clave de administración, la del dueño de siempre): la ganancia y
#            lo que se le asigne (Caja y reportes, Huella digital, Clientes...).
#   «stock» (clave de stock): lo que lleva el stock (Inventario, Compras...).
#   «p:Pestaña» (clave propia de una pestaña): se crea desde Configuración,
#            hasta MAX_PROPIAS. No lleva nombre: se llama como su pestaña.
# Qué clave abre cada pestaña se elige en Configuración (ver servicios/pestanas).
# Cada clave abre SOLO lo suyo; si se escribe una que existe pero no es la de
# esa pestaña, se anota aparte (señal en Huella digital → Seguridad).
# La clave de recuperación del dueño abre cualquier pestaña (último recurso).
ROL_ADMIN = "admin"
ROL_STOCK = "stock"
ROL_RECUPERACION = "recuperacion"
PREFIJO_PROPIA = "p:"
MAX_PROPIAS = 5
FUERA_DE_LUGAR = " fuera de su lugar"


def rol_propio(pestana):
    """El rol de la clave propia de una pestaña ('p:Clientes')."""
    return PREFIJO_PROPIA + str(pestana)


def es_propia(rol):
    return str(rol or "").startswith(PREFIJO_PROPIA)


def pestana_de(rol):
    """De 'p:Clientes' saca 'Clientes'."""
    return str(rol)[len(PREFIJO_PROPIA):]


def nombre_rol(rol):
    """Cómo se le dice a esa clave en pantalla y en Seguridad."""
    if rol == ROL_ADMIN:
        return "clave de administración"
    if rol == ROL_STOCK:
        return "clave de stock"
    if rol == ROL_RECUPERACION:
        return "clave de recuperación"
    return f"clave propia de {pestana_de(rol)}"


def _prefijo(rol):
    """Con qué nombre se guarda esa clave en la base."""
    if rol == ROL_ADMIN:
        return "dueno"
    if rol == ROL_STOCK:
        return "stock"
    limpio = re.sub(r"[^a-z0-9]+", "_", normalizar(pestana_de(rol))).strip("_")
    return f"clave_{limpio}"


def _hay_clave(c, rol):
    return bool(_leer(c, f"{_prefijo(rol)}_huella"))


def _coincide_rol(c, rol, clave):
    prefijo = _prefijo(rol)
    huella = _leer(c, f"{prefijo}_huella")
    return bool(huella) and _coincide(str(clave or ""),
                                      _leer(c, prefijo + "_sal"), huella)


def _propias_guardadas(c):
    """Las pestañas que hoy tienen clave propia."""
    nombres = []
    for f in c.execute("SELECT clave, valor FROM seguridad_ajustes"):
        if (f["clave"].startswith("clave_") and f["clave"].endswith("_pestana")
                and _leer(c, f["clave"][:-len("pestana")] + "huella")):
            nombres.append(f["valor"])
    return nombres


def _todos_los_roles(c):
    return ([r for r in (ROL_ADMIN, ROL_STOCK) if _hay_clave(c, r)]
            + [rol_propio(n) for n in _propias_guardadas(c)])


def _es_clave_de_jefe(c, clave):
    """True si esa contraseña ya es una de las claves del programa."""
    return any(_coincide_rol(c, r, clave) for r in _todos_los_roles(c))


def claves_propias(con=None):
    """Pestañas que hoy tienen su propia clave creada."""
    with _usar(con) as c:
        _preparar(c)
        return sorted(_propias_guardadas(c))


def clave_creada(rol, con=None):
    """True si esa clave ya existe."""
    with _usar(con) as c:
        _preparar(c)
        return _hay_clave(c, rol)


def clave_stock_creada(con=None):
    return clave_creada(ROL_STOCK, con)


def poner_clave(rol, clave_nueva, clave_admin, ahora=None, con=None):
    """Crea o cambia una clave (stock o la propia de una pestaña).

    Pide la clave de administración. No se puede repetir una clave que ya
    exista ni la contraseña de un usuario."""
    if rol == ROL_ADMIN:
        raise ValueError("La clave de administración se cambia con la clave "
                         "de recuperación.")
    _validar_clave(clave_nueva, f"La {nombre_rol(rol)}")
    comprobar_clave_rol(clave_admin, (ROL_ADMIN,), ahora, con,
                        lugar=f"Poner la {nombre_rol(rol)}")
    with _usar(con) as c:
        _preparar(c)
        nueva = es_propia(rol) and not _hay_clave(c, rol)
        if nueva and len(_propias_guardadas(c)) >= MAX_PROPIAS:
            raise ValueError(f"Ya hay {MAX_PROPIAS} pestañas con clave propia. "
                             "Quítale la clave a una antes de crear otra.")
        for otro in _todos_los_roles(c):
            if otro != rol and _coincide_rol(c, otro, clave_nueva):
                raise ValueError(f"Esa clave ya es la {nombre_rol(otro)}: "
                                 "elige otra distinta.")
        _no_igual_a_usuarios(c, clave_nueva)
        sal, huella = _nueva_huella(clave_nueva)
        prefijo = _prefijo(rol)
        _guardar(c, prefijo + "_sal", sal)
        _guardar(c, prefijo + "_huella", huella)
        if es_propia(rol):
            _guardar(c, prefijo + "_pestana", pestana_de(rol))


def poner_clave_stock(clave_nueva, clave_admin, ahora=None, con=None):
    """Crea o cambia la clave de stock. Pide la clave de administración."""
    poner_clave(ROL_STOCK, clave_nueva, clave_admin, ahora, con)


def borrar_clave(rol, clave_admin, ahora=None, con=None):
    """Borra la clave propia de una pestaña. Pide la de administración."""
    if not es_propia(rol):
        raise ValueError("Esa clave no se puede borrar.")
    comprobar_clave_rol(clave_admin, (ROL_ADMIN,), ahora, con,
                        lugar=f"Borrar la {nombre_rol(rol)}")
    with _usar(con) as c:
        _preparar(c)
        prefijo = _prefijo(rol)
        c.execute("DELETE FROM seguridad_ajustes WHERE clave IN (?, ?, ?)",
                  (prefijo + "_sal", prefijo + "_huella", prefijo + "_pestana"))


def comprobar_clave_rol(clave, roles, ahora=None, con=None, lugar=""):
    """Revisa una clave para entrar a algo que pide una de las `roles`.
    Devuelve el rol con el que entró; si no, ValueError.

    - Cuenta los intentos malos y bloquea igual que en el ingreso.
    - Si es la clave de OTRA pestaña, no entra y se anota «fuera de su lugar».
    - La clave de recuperación del dueño abre siempre (último recurso).
    - Si la clave que pide esa pestaña todavía no se creó, abre la de
      administración (así nada queda trancado al actualizar el programa).
    """
    ahora = _ahora(ahora)
    lugar = lugar or "Clave del programa"
    quien = nombre_usuario()
    _revisar_bloqueo_anotado(ahora, "dueno", lugar, quien)
    with _usar(con) as c:
        _preparar(c)
        existentes = _todos_los_roles(c)
        coinciden = [r for r in existentes if _coincide_rol(c, r, clave)]
        faltan = [r for r in roles if r not in existentes]
        sal, huella = _leer(c, "rec_sal"), _leer(c, "rec_huella")
    es_recuperacion = bool(huella) and _coincide(
        _limpiar_recuperacion(clave), sal, huella)
    permitido = next((r for r in coinciden if r in roles), None)
    if permitido is None and faltan and ROL_ADMIN in coinciden:
        permitido = ROL_ADMIN                   # esa clave todavía no existe
    if permitido is not None:
        _acierto()
        _anotar("dueno", lugar, quien, "acierto", nombre_rol(permitido), ahora)
        return permitido
    if es_recuperacion:
        _acierto()
        _anotar("recuperacion", lugar, quien, "acierto",
                "clave de recuperación del dueño", ahora)
        return ROL_RECUPERACION
    _fallo(ahora)
    if coinciden:
        _anotar("dueno", lugar, quien, "fallo",
                nombre_rol(coinciden[0]) + FUERA_DE_LUGAR, ahora)
        raise ValueError("Esa clave no abre esta pestaña.")
    _anotar("dueno", lugar, quien, "fallo", "contraseña incorrecta", ahora)
    raise ValueError("Clave incorrecta.")


def comprobar_clave_dueno(clave, ahora=None, con=None, lugar=""):
    """Revisa la clave de administración (la contraseña del dueño) sin mostrar
    la ganancia. True si es correcta; si no, ValueError. Cuenta los intentos
    malos igual que en el ingreso. `lugar` es la ventana donde se escribió
    (queda en Huella digital → Seguridad)."""
    comprobar_clave_rol(clave, (ROL_ADMIN,), ahora, con,
                        lugar or "Clave de administración")
    return True


def desbloquear_ganancia(clave, ahora=None, con=None, lugar="Ver ganancia"):
    """Si la contraseña del dueño es correcta, la ganancia se ve 60 segundos.

    Devuelve True; si no es correcta, falla con ValueError.
    """
    ahora = _ahora(ahora)
    comprobar_clave_dueno(clave, ahora, con, lugar)
    _estado["ganancia_hasta"] = ahora + timedelta(seconds=SEGUNDOS_GANANCIA)
    return True


def ganancia_visible(ahora=None):
    """True mientras dure el desbloqueo (60 segundos)."""
    hasta = _estado["ganancia_hasta"]
    return bool(hasta and _ahora(ahora) < hasta)


def segundos_restantes(ahora=None):
    """Segundos que le quedan a la ganancia visible (0 si está oculta)."""
    hasta = _estado["ganancia_hasta"]
    if not hasta:
        return 0
    return max(0, int((hasta - _ahora(ahora)).total_seconds() + 0.999))


def ocultar_ganancia():
    _estado["ganancia_hasta"] = None


def cambiar_clave_dueno(clave_actual, clave_nueva, con=None):
    """El dueño cambia su contraseña (pide la actual)."""
    _validar_clave(clave_nueva, "La clave de administración")
    with _usar(con) as c:
        _preparar(c)
        sal, huella = _leer(c, "dueno_sal"), _leer(c, "dueno_huella")
        if huella is None or not _coincide(str(clave_actual or ""), sal, huella):
            _anotar("dueno", "Cambiar la clave de administración", nombre_usuario(),
                    "fallo", "contraseña incorrecta")
            raise ValueError("La contraseña actual del dueño no es correcta.")
        _no_igual_a_usuarios(c, clave_nueva)
        _guardar_clave_dueno(c, clave_nueva)


def _no_igual_a_usuarios(c, clave):
    for rol in _todos_los_roles(c):
        if rol != ROL_ADMIN and _coincide_rol(c, rol, clave):
            raise ValueError(f"Esa contraseña ya es la {nombre_rol(rol)}: "
                             "elige otra distinta.")
    for u in c.execute("SELECT sal, huella FROM usuarios WHERE activo = 1"):
        if _coincide(clave, u["sal"], u["huella"]):
            raise ValueError("Esa contraseña la usa un usuario: elige otra "
                             "distinta para el dueño.")


# -------------------------------------------------------------- recuperación
def _comprobar_recuperacion(c, clave_recuperacion, ahora, lugar=LUGAR_RECUPERACION):
    quien = nombre_usuario()
    _revisar_bloqueo_anotado(ahora, "recuperacion", lugar, quien)
    sal, huella = _leer(c, "rec_sal"), _leer(c, "rec_huella")
    if huella is None or not _coincide(_limpiar_recuperacion(clave_recuperacion),
                                       sal, huella):
        _fallo(ahora)
        _anotar("recuperacion", lugar, quien, "fallo", "clave incorrecta", ahora)
        raise ValueError("La clave de recuperación no es correcta.")
    _acierto()
    _anotar("recuperacion", lugar, quien, "acierto", "", ahora)


def comprobar_clave_recuperacion(clave, ahora=None, con=None, lugar=""):
    """Revisa la clave de recuperación (solo la guarda el dueño) sin cambiar
    nada. True si es correcta; si no, ValueError. Cuenta los intentos malos
    como en el ingreso y los anota con `lugar` en Huella digital → Seguridad."""
    with _usar(con) as c:
        _preparar(c)
        _comprobar_recuperacion(c, clave, _ahora(ahora),
                                lugar or LUGAR_RECUPERACION)
    return True


def nueva_clave_recuperacion(clave_admin, ahora=None, con=None):
    """El dueño perdió el papel: con la clave de administración se saca una
    clave de recuperación NUEVA (la anterior deja de servir). Queda anotado."""
    comprobar_clave_rol(clave_admin, (ROL_ADMIN,), ahora, con,
                        lugar="Sacar una clave de recuperación nueva")
    with _usar(con) as c:
        _preparar(c)
        return _nueva_recuperacion(c)


def restablecer_clave_usuario(nombre, clave_recuperacion, clave_nueva,
                              ahora=None, con=None):
    """Pone una contraseña nueva a un usuario usando la clave de recuperación.

    Devuelve una clave de recuperación NUEVA (la anterior deja de servir).
    """
    _validar_clave(clave_nueva, "La contraseña nueva")
    with _usar(con) as c:
        _preparar(c)
        _comprobar_recuperacion(c, clave_recuperacion, _ahora(ahora))
        u = _buscar_usuario(c, nombre)
        if u is None:
            raise ValueError("Ese usuario no existe.")
        sal, huella = _nueva_huella(clave_nueva)
        c.execute("UPDATE usuarios SET sal = ?, huella = ? WHERE id = ?",
                  (sal, huella, u["id"]))
        return _nueva_recuperacion(c)


def restablecer_clave_dueno(clave_recuperacion, clave_nueva, ahora=None, con=None):
    """Pone una contraseña de dueño nueva usando la clave de recuperación.

    Devuelve una clave de recuperación NUEVA (la anterior deja de servir).
    """
    _validar_clave(clave_nueva, "La clave de administración")
    with _usar(con) as c:
        _preparar(c)
        _comprobar_recuperacion(c, clave_recuperacion, _ahora(ahora))
        _no_igual_a_usuarios(c, clave_nueva)
        _guardar_clave_dueno(c, clave_nueva)
        return _nueva_recuperacion(c)