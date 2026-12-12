import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT_DIR / "scripts"


class GalleryBuild:
    """Repositorio temporal con su propio `PixelArt/`: el constructor se ejecuta desde fuera, como en CI."""

    def __init__(self, root: Path):
        self.root = root
        (root / "scripts").mkdir()
        # Todos los módulos: el constructor importa los suyos (public_urls, feed...)
        for script in SCRIPTS_DIR.glob("*.py"):
            shutil.copy(script, root / "scripts" / script.name)

    def add_challenge(self, year: str, week: str, challenge_md: str) -> None:
        week_dir = self.root / "PixelArt" / year / week
        week_dir.mkdir(parents=True)
        (week_dir / "challenge.md").write_text(challenge_md, encoding="utf-8")

    def run(self) -> dict:
        result = subprocess.run(
            [sys.executable, str(self.root / "scripts" / "build_gallery.py"), "--strict"],
            cwd=self.root, capture_output=True, encoding="utf-8",
        )
        if result.returncode != 0:
            raise AssertionError(f"build_gallery.py falló:\n{result.stdout}\n{result.stderr}")
        return json.loads((self.root / "docs" / "data.json").read_text(encoding="utf-8"))


def challenge_md(creator_line: str) -> str:
    return (
        "# 🏆 Reto Pixel Art - Semana 50 (2026)\n"
        "\n"
        "- **📅 Fechas:** 7 Diciembre 2026 - 13 Diciembre 2026\n"
        "- **💡 Tema:** **Iglesia**\n"
        "- **🎨 Paleta:** [Homey Honey-12](https://lospec.com/palette-list/homey-honey-12) (2 colores)\n"
        f"{creator_line}"
        "  - Colores (HEX): `#291e1a`, `#5a3428`\n"
    )


class PaletteCreatorTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.gallery = GalleryBuild(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def palette_of_only_challenge(self) -> dict:
        data = self.gallery.run()
        self.assertEqual(len(data["challenges"]), 1)
        return data["challenges"][0]["palette"]

    def test_reads_creador_de_la_paleta(self):
        self.gallery.add_challenge("2026", "w51", challenge_md("  - Creador de la paleta: Qirlfriend\n"))

        palette = self.palette_of_only_challenge()

        self.assertEqual(palette["creator"], "Qirlfriend")
        self.assertEqual(palette["name"], "Homey Honey-12")

    def test_still_reads_autor_de_la_paleta_from_older_challenges(self):
        self.gallery.add_challenge("2026", "w50", challenge_md("  - Autor de la paleta: Qirlfriend\n"))

        palette = self.palette_of_only_challenge()

        self.assertEqual(palette["creator"], "Qirlfriend")
        self.assertEqual(palette["name"], "Homey Honey-12")

    def test_creator_is_null_when_challenge_does_not_name_one(self):
        self.gallery.add_challenge("2026", "w49", challenge_md(""))

        palette = self.palette_of_only_challenge()

        self.assertIsNone(palette["creator"])


if __name__ == "__main__":
    unittest.main()
