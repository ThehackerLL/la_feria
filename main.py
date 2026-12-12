"""Punto de entrada de La Feria (sistema de inventario y ventas)."""
import sys

from app import config, registro_errores
from app.base_datos.esquema import crear_tablas


def _ya_esta_abierto():
    """True si La Feria ya está abierta en esta PC. Se usa un archivo «candado»
    que solo un programa a la vez puede tomar; Windows lo suelta solo al cerrar
    el programa (aunque se cierre de golpe o se vaya la luz)."""
    try:
        import msvcrt
    except ImportError:                      # no es Windows: no se revisa
        return False
    config.DATOS_DIR.mkdir(parents=True, exist_ok=True)
    global _candado
    _candado = open(config.DATOS_DIR / "programa.abierto", "a+")
    try:
        msvcrt.locking(_candado.fileno(), msvcrt.LK_NBLCK, 1)
        return False
    except OSError:
        return True


def main():
    registro_errores.instalar()
    if _ya_esta_abierto():
        from tkinter import messagebox
        messagebox.showinfo(
            "La Feria", "La Feria ya está abierta en esta computadora.\n\n"
                        "Búscala en la barra de abajo de la pantalla.")
        sys.exit(0)
    crear_tablas()
    # Se importa aquí para no cargar la interfaz si algo falla antes.
    from app.interfaz.pantallas.login import VentanaIngreso
    from app.interfaz.ventana_principal import VentanaPrincipal
    from app.servicios import seguridad

    while True:
        ingreso = VentanaIngreso()          # siempre pide usuario y contraseña
        ingreso.mainloop()
        if not ingreso.entro:               # cerró la ventana: no se abre nada
            break
        principal = VentanaPrincipal()
        principal.mainloop()
        seguridad.cerrar_sesion()
        if not principal.cerro_sesion:      # cerró el programa
            break


if __name__ == "__main__":
    main()
