"""Pruebas unitarias para verificar la documentación de mantenimiento en README.md."""

from pathlib import Path


class TestDocumentacionReadme:
    """Valida que README.md contiene las secciones exigidas en la Tarea 3."""

    @staticmethod
    def _leer_readme() -> str:
        raiz = Path(__file__).resolve().parents[2]
        ruta_readme = raiz / "README.md"
        assert ruta_readme.exists(), "El archivo README.md debe existir en la raíz."
        return ruta_readme.read_text(encoding="utf-8")

    def test_readme_contiene_estructura_y_pruebas(self):
        """Comprueba que se documenta la estructura del proyecto y Pytest."""
        contenido = self._leer_readme()

        assert "Estructura del proyecto" in contenido
        assert "src/" in contenido
        assert "tests/" in contenido
        assert "uv run pytest" in contenido

    def test_readme_contiene_guia_mantenimiento_completa(self):
        """Comprueba que se documentan modelos, persistencia y workflow de CI."""
        contenido = self._leer_readme()

        assert "Mantenimiento de los modelos y optimización" in contenido
        assert "Mantenimiento de la persistencia de modelos" in contenido
        assert "Mantenimiento del workflow de CI (GitHub Actions)" in contenido
        assert ".github/workflows/ci.yml" in contenido
