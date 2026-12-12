"""Pruebas del registro de errores inesperados (carpeta temporal)."""
import logging
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import config, registro_errores


class PruebasRegistroErrores(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._original = config.DATOS_DIR
        config.DATOS_DIR = Path(self.tmp.name)
        self._limpiar_manejadores()

    def tearDown(self):
        self._limpiar_manejadores()
        config.DATOS_DIR = self._original
        self.tmp.cleanup()

    @staticmethod
    def _limpiar_manejadores():
        for m in list(registro_errores._registro.handlers):
            m.close()
            registro_errores._registro.removeHandler(m)

    def _provocar(self):
        try:
            raise sqlite3.OperationalError("database is locked")
        except sqlite3.Error:
            return sys.exc_info()

    def test_error_de_base_se_anota_y_se_avisa(self):
        with mock.patch.object(registro_errores.messagebox, "showerror") as aviso:
            registro_errores._en_ventana(None, *self._provocar())
        aviso.assert_called_once()
        self.assertIn("NO se guardó", aviso.call_args[0][1])
        texto = (registro_errores.carpeta() / "errores.log").read_text(
            encoding="utf-8")
        self.assertIn("database is locked", texto)
        self.assertIn("OperationalError", texto)

    def test_no_crece_sin_control(self):
        registro_errores._preparar()
        largo = "x" * 10_000
        for _ in range(400):                 # ~4 MB escritos
            registro_errores._registro.error(largo)
        archivos = list(registro_errores.carpeta().glob("errores.log*"))
        self.assertLessEqual(len(archivos), registro_errores.ARCHIVOS)
        total = sum(a.stat().st_size for a in archivos)
        self.assertLess(total, registro_errores.TAMANO_MAXIMO
                        * registro_errores.ARCHIVOS + 50_000)

    def test_anotar_nunca_falla(self):
        with mock.patch.object(registro_errores, "_preparar",
                               side_effect=OSError("sin permiso")):
            registro_errores.anotar(*self._provocar())   # no lanza nada


if __name__ == "__main__":
    unittest.main()
