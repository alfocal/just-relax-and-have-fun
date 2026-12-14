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


class ExtraTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.gallery = GalleryBuild(self.root)
        self.gallery.add_challenge("2026", "w50", challenge_md(""))
        self.week = self.root / "PixelArt/2026/w50"

    def test_extra_has_its_own_requester_artworks_and_palette(self):
        extra_md = challenge_md("  - Creador de la paleta: Sol\n").replace("Iglesia", "Luna")
        extra_md += "- Solicitado por @ana-2\n"
        self.gallery.add_challenge("2026", "w50/_extras/1", extra_md)
        extra = self.week / "_extras/1"
        (extra / "bea").mkdir()
        (extra / "bea/luna.png").touch()

        principal, first = self.gallery.run()["challenges"]

        self.assertEqual((principal["extra"], principal["requestedBy"], principal["submissions"]), (0, None, []))
        self.assertEqual((first["extra"], first["requestedBy"], first["theme"]), (1, "ana-2", "Luna"))
        self.assertEqual(first["palette"]["creator"], "Sol")
        self.assertEqual(first["palette"]["file"]["path"], "PixelArt/2026/w50/_extras/1/homey-honey-12.pal")
        [submission] = first["submissions"]
        self.assertEqual(submission["author"], "bea")
        self.assertEqual(submission["artworks"][0]["image"]["path"], "PixelArt/2026/w50/_extras/1/bea/luna.png")

        (extra / "challenge.md").write_text(extra_md.replace("Homey Honey-12", "Noche"), encoding="utf-8")
        self.gallery.run()
        self.assertEqual(list(extra.glob("*.pal")), [extra / "noche.pal"])
        self.assertEqual(list(self.week.glob("*.pal")), [self.week / "homey-honey-12.pal"])

    def test_three_extras_without_artworks_appear_in_order_without_changing_the_feed(self):
        [principal] = self.gallery.run()["challenges"]
        feed = self.root / "docs/feed.xml"
        original = feed.read_bytes()

        for n in (3, 1, 2):
            self.gallery.add_challenge("2026", f"w50/_extras/{n}",
                                       challenge_md("").replace("Iglesia", f"Luna {n}") + "- Solicitado por @ana\n")

        challenges = self.gallery.run()["challenges"]
        self.assertEqual(challenges[0], principal)
        self.assertEqual([(c["extra"], c["theme"]) for c in challenges],
                         [(0, "Iglesia"), (1, "Luna 1"), (2, "Luna 2"), (3, "Luna 3")])
        self.assertEqual(feed.read_bytes(), original)

    def test_totals_distinguish_weeks_challenges_and_artworks_without_variants(self):
        for n in range(1, 4):
            self.gallery.add_challenge("2026", f"w50/_extras/{n}", challenge_md("") + "- Solicitado por @ana\n")
        for path in (self.week, self.week / "_extras/1", self.week / "_extras/2"):
            (path / "ana").mkdir()
            for filename in ("luna.png", "luna_8x.png", "luna.aseprite", "luna-timelapse.gif"):
                (path / "ana" / filename).touch()
        (self.week / "_extras/2/ana/sol.png").touch()

        data = self.gallery.run()
        self.assertEqual((data["totalWeeks"], data["totalChallenges"], data["totalArtworks"]), (1, 4, 4))

        self.gallery.add_challenge("2025", "w50", challenge_md(""))
        data = self.gallery.run()
        self.assertEqual((data["totalWeeks"], data["totalChallenges"], data["totalArtworks"]), (2, 5, 4))

    def test_un_archivo_no_puede_ocupar_el_lugar_de_la_carpeta_de_extras(self):
        (self.week / "_extras").touch()
        with self.assertRaisesRegex(AssertionError, "w50/_extras"):
            self.gallery.run()

    def test_reserved_folder_cannot_be_an_author_in_an_extra(self):
        self.gallery.add_challenge("2026", "w50/_extras/1", challenge_md("") + "- Solicitado por @ana\n")
        invalid = self.week / "_extras/1/_extras"
        invalid.mkdir()
        (invalid / "luna.png").touch()
        with self.assertRaisesRegex(AssertionError, "w50/_extras/1/_extras"):
            self.gallery.run()

    def test_strict_rejects_an_extra_without_a_challenge_and_skipped_or_invalid_numbers(self):
        for folder in ("1", "2", "4", "ana"):
            with self.subTest(folder=folder), tempfile.TemporaryDirectory() as tmp:
                gallery = GalleryBuild(Path(tmp))
                gallery.add_challenge("2026", "w50", challenge_md(""))
                if folder == "1":
                    path = gallery.root / "PixelArt/2026/w50/_extras/1/ana"
                    path.mkdir(parents=True)
                    (path / "luna.png").touch()
                else:
                    gallery.add_challenge("2026", f"w50/_extras/{folder}", challenge_md(""))

                with self.assertRaisesRegex(AssertionError, f"w50/_extras/{folder}"):
                    gallery.run()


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
