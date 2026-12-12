import json
import os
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


class PaletteFileTests(unittest.TestCase):
    def test_manual_challenge_keeps_only_the_current_palette_at_its_download_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gallery = GalleryBuild(root)
            original = challenge_md("")
            gallery.add_challenge("2026", "w50", original)
            gallery.run()
            week = root / "PixelArt/2026/w50"
            self.assertTrue((week / "homey-honey-12.pal").is_file())

            updated = original.replace("Homey Honey-12", "N (L) ES")
            (week / "challenge.md").write_text(updated, encoding="utf-8")
            palette = gallery.run()["challenges"][0]["palette"]
            self.assertEqual(palette["file"], {
                "filename": "n-l-es.pal", "path": "PixelArt/2026/w50/n-l-es.pal",
            })
            path = root / palette["file"]["path"]
            self.assertEqual(list(week.glob("*.pal")), [path])
            self.assertEqual(path.read_bytes(), b"JASC-PAL\r\n0100\r\n2\r\n41 30 26\r\n90 52 40\r\n")

            (week / "challenge.md").write_text(updated.replace("#291e1a", "#fff"), encoding="utf-8")
            gallery.run()
            self.assertEqual(path.read_bytes(), b"JASC-PAL\r\n0100\r\n2\r\n255 255 255\r\n90 52 40\r\n")
            os.utime(path, (100, 100))
            gallery.run()
            self.assertEqual(path.stat().st_mtime, 100)

            (week / "challenge.md").write_text(updated.split("  - Colores")[0], encoding="utf-8")
            palette = gallery.run()["challenges"][0]["palette"]
            self.assertIsNone(palette["file"])
            self.assertEqual(list(week.glob("*.pal")), [])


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


class ProposalMentionTests(unittest.TestCase):
    """Cuando el Tema o la Paleta salen del Banco de retos, data.json dice quién hizo la Propuesta."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.gallery = GalleryBuild(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def only_challenge(self) -> dict:
        data = self.gallery.run()
        self.assertEqual(len(data["challenges"]), 1)
        return data["challenges"][0]

    def test_data_json_names_who_proposed_the_theme_and_the_palette(self):
        self.gallery.add_challenge("2026", "w51", (
            "# 🏆 Reto Pixel Art - Semana 51 (2026)\n"
            "\n"
            "- **💡 Tema:** **Brújula**\n"
            "  - Propuesto por @ana\n"
            "- **📏 Tamaño:** 32 × 32 píxeles\n"
            "- **🎨 Paleta:** [Homey Honey-12](https://lospec.com/palette-list/homey-honey-12) (2 colores)\n"
            "  - Propuesta por @bea-2\n"
            "  - Creador de la paleta: Qirlfriend\n"
            "  - Colores (HEX): `#291e1a`, `#5a3428`\n"
        ))

        challenge = self.only_challenge()

        self.assertEqual(challenge["theme"], "Brújula")
        self.assertEqual(challenge["proposedBy"], {"theme": "ana", "palette": "bea-2"})
        self.assertEqual(challenge["palette"]["creator"], "Qirlfriend")

    def test_challenges_drawn_at_random_name_nobody(self):
        self.gallery.add_challenge("2026", "w50", challenge_md("  - Creador de la paleta: Qirlfriend\n"))

        challenge = self.only_challenge()

        self.assertEqual(challenge["proposedBy"], {"theme": None, "palette": None})

    def test_a_malformed_bank_fails_strict_validation(self):
        (self.gallery.root / "banco").mkdir()
        (self.gallery.root / "banco" / "retos.json").write_text(
            '{"temas": [{"tema": "Brújula"}], "paletas": []}', encoding="utf-8"
        )
        self.gallery.add_challenge("2026", "w50", challenge_md(""))

        with self.assertRaises(AssertionError) as failure:
            self.gallery.run()

        self.assertIn("banco/retos.json", str(failure.exception))
        self.assertIn("propuesto_por", str(failure.exception))


if __name__ == "__main__":
    unittest.main()
