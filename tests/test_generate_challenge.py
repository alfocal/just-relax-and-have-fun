import contextlib
import io
import json
import os
import random
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import build_gallery  # noqa: E402
import generate_challenge  # noqa: E402


def _make_http_stub(
    *,
    random_slugs=(),
    palettes: dict | None = None,
    word_response=None,
    redirect_prefix: str = "/palette-list/",
    recorded_urls: list | None = None,
):
    slug_iter = iter(random_slugs)
    palette_map = palettes or {}

    def fake_http_get(url, *, follow_redirects=True):
        if recorded_urls is not None:
            recorded_urls.append(url)
        if "random-word-api" in url:
            if isinstance(word_response, Exception):
                raise word_response
            if word_response is not None:
                return 200, {}, json.dumps(word_response).encode("utf-8")
        if url == "https://lospec.com/palette-list/random":
            if follow_redirects:
                raise AssertionError("La petición a /random no debe seguir redirects automáticamente")
            try:
                slug = next(slug_iter)
            except StopIteration:
                return 500, {}, b"error"
            return 302, {"Location": f"{redirect_prefix}{slug}"}, b""
        for slug, payload in palette_map.items():
            if url == f"https://lospec.com/palette-list/{slug}.json":
                return 200, {}, json.dumps(payload).encode("utf-8")
        return 404, {}, b"not found"

    return fake_http_get


class WeekInfoTests(unittest.TestCase):
    def test_computes_iso_week_folder_and_spanish_dates_for_midweek_date(self):
        info = generate_challenge.week_info(date(2026, 12, 9))

        self.assertEqual(info.year, 2026)
        self.assertEqual(info.week, 50)
        self.assertEqual(info.folder, "w50")
        self.assertEqual(info.dates, "7 Diciembre 2026 - 13 Diciembre 2026")
        self.assertEqual(info.title, "🏆 Reto Pixel Art - Semana 50 (2026)")

    def test_pads_single_digit_week_folder_and_handles_iso_year_boundary(self):
        # 2026-12-31 pertenece a la semana 53 de 2026 (28 dic 2026 - 3 ene 2027)
        w53 = generate_challenge.week_info(date(2026, 12, 31))
        self.assertEqual((w53.year, w53.week, w53.folder), (2026, 53, "w53"))
        self.assertEqual(w53.dates, "28 Diciembre 2026 - 3 Enero 2027")

        # 2027-01-04 abre la semana 1 de 2027 con carpeta de dos dígitos w01
        w01 = generate_challenge.week_info(date(2027, 1, 4))
        self.assertEqual((w01.year, w01.week, w01.folder), (2027, 1, "w01"))
        self.assertEqual(w01.dates, "4 Enero 2027 - 10 Enero 2027")
        self.assertEqual(w01.title, "🏆 Reto Pixel Art - Semana 1 (2027)")

        # 2025-12-31 ya pertenece a la semana 1 de 2026 según el calendario ISO
        iso_cross = generate_challenge.week_info(date(2025, 12, 31))
        self.assertEqual((iso_cross.year, iso_cross.week, iso_cross.folder), (2026, 1, "w01"))
        self.assertEqual(iso_cross.dates, "29 Diciembre 2025 - 4 Enero 2026")


class FetchLospecPaletteTests(unittest.TestCase):
    def test_resolves_random_redirect_and_parses_palette_json(self):
        http_get = _make_http_stub(
            random_slugs=["homey-honey-12"],
            palettes={
                "homey-honey-12": {
                    "name": "Homey Honey-12",
                    "author": "Qirlfriend",
                    "colors": ["291E1A", "#5a3428", "a6652b"],
                }
            },
        )

        palette = generate_challenge.fetch_lospec_palette(http_get=http_get)

        self.assertEqual(palette.name, "Homey Honey-12")
        self.assertEqual(palette.slug, "homey-honey-12")
        self.assertEqual(palette.url, "https://lospec.com/palette-list/homey-honey-12")
        self.assertEqual(palette.creator, "Qirlfriend")
        self.assertEqual(palette.colors, ("#291e1a", "#5a3428", "#a6652b"))

    def test_retries_when_palette_was_already_used_or_invalid_and_handles_missing_creator(self):
        http_get = _make_http_stub(
            random_slugs=["used-one", "broken-one", "fresh-one"],
            redirect_prefix="https://lospec.com/palette-list/",
            palettes={
                "broken-one": {"name": "Broken", "colors": []},
                "fresh-one": {"name": "Fresh", "author": "", "colors": ["abc", "AABBCC", "010203"]},
            },
        )

        palette = generate_challenge.fetch_lospec_palette(
            used_urls={"http://www.lospec.com/palette-list/used-one/"},
            http_get=http_get,
            max_attempts=5,
        )

        self.assertEqual(palette.slug, "fresh-one")
        self.assertEqual(palette.creator, "")
        self.assertEqual(palette.colors, ("#aabbcc", "#010203"))

    def test_accepts_explicit_slug_or_url_and_fails_clearly_when_attempts_exhausted(self):
        http_get = _make_http_stub(
            palettes={
                "resurrect-64": {"name": "Resurrect 64", "author": "Kerrie Lake", "colors": ["ffffff"]},
            },
        )

        palette = generate_challenge.fetch_lospec_palette(
            slug="https://lospec.com/palette-list/resurrect-64",
            http_get=http_get,
        )
        self.assertEqual(palette.name, "Resurrect 64")
        self.assertEqual(palette.slug, "resurrect-64")

        with self.assertRaises(RuntimeError):
            generate_challenge.fetch_lospec_palette(http_get=http_get, max_attempts=2)

    def test_rejects_random_literal_as_palette_slug(self):
        requested = []
        http_get = _make_http_stub(random_slugs=["random", "random"], recorded_urls=requested)

        with self.assertRaises(RuntimeError):
            generate_challenge.fetch_lospec_palette(http_get=http_get, max_attempts=2)

        self.assertEqual(
            requested,
            ["https://lospec.com/palette-list/random", "https://lospec.com/palette-list/random"],
        )


class CreateWeeklyChallengeTests(unittest.TestCase):
    def test_creates_challenge_md_and_crlf_palette_pal_compatible_with_build_gallery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            words_file = root / "words_es.txt"
            words_file.write_text("Faro\nVolcán\n", encoding="utf-8")
            http_get = _make_http_stub(
                word_response=["farol"],
                random_slugs=["ink-and-cream"],
                palettes={"ink-and-cream": {"name": "Ink and Cream", "author": "LNS", "colors": ["021a21", "e8dcd7"]}},
            )

            result = generate_challenge.create_weekly_challenge(
                root,
                date(2026, 12, 14),
                words_file=words_file,
                http_get=http_get,
                rng=random.Random(0),
            )

            self.assertTrue(result.created)
            self.assertEqual(result.reason, "created")
            expected_md = root / "PixelArt" / "2026" / "w51" / "challenge.md"
            expected_pal = root / "PixelArt" / "2026" / "w51" / "palette.pal"
            self.assertEqual(result.challenge_path, expected_md)
            self.assertEqual(result.palette_path, expected_pal)
            self.assertTrue(expected_md.exists())
            self.assertTrue(expected_pal.exists())

            # El parser oficial de la galería debe entender todo sin pérdidas
            parsed = build_gallery.parse_challenge_md(str(expected_md))
            self.assertEqual(parsed["title"], "🏆 Reto Pixel Art - Semana 51 (2026)")
            self.assertEqual(parsed["theme"], "Farol")
            self.assertEqual(parsed["dates"], "14 Diciembre 2026 - 20 Diciembre 2026")
            self.assertEqual(parsed["palette"]["name"], "Ink and Cream")
            self.assertEqual(parsed["palette"]["url"], "https://lospec.com/palette-list/ink-and-cream")
            self.assertEqual(parsed["palette"]["colors"], ["#021a21", "#e8dcd7"])
            md_text = expected_md.read_text(encoding="utf-8")
            self.assertIn("  - Creador de la paleta: LNS\n", md_text)
            self.assertNotIn("Autor de la paleta", md_text)

            # palette.pal debe tener formato JASC-PAL con CRLF exacto
            raw_pal = expected_pal.read_bytes()
            self.assertEqual(raw_pal, b"JASC-PAL\r\n0100\r\n2\r\n2 26 33\r\n232 220 215\r\n")

    def test_is_idempotent_when_week_already_exists_including_unpadded_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy_dir = root / "PixelArt" / "2027" / "w1"
            legacy_dir.mkdir(parents=True)
            existing_md = legacy_dir / "challenge.md"
            existing_md.write_text("# Reto existente\n", encoding="utf-8")

            def fail_if_called(*args, **kwargs):
                raise AssertionError("No debería hacer peticiones HTTP si la semana ya existe")

            result = generate_challenge.create_weekly_challenge(
                root,
                date(2027, 1, 4),
                http_get=fail_if_called,
            )

            self.assertFalse(result.created)
            self.assertEqual(result.reason, "already_exists")
            self.assertEqual(result.challenge_path, existing_md)
            self.assertEqual(existing_md.read_text(encoding="utf-8"), "# Reto existente\n")
            self.assertFalse((root / "PixelArt" / "2027" / "w01").exists())

    def test_falls_back_to_local_words_when_api_fails_and_skips_used_themes_and_palettes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prev_dir = root / "PixelArt" / "2026" / "w50"
            prev_dir.mkdir(parents=True)
            (prev_dir / "challenge.md").write_text(
                "# 🏆 Reto Pixel Art - Semana 50 (2026)\n"
                "- **💡 Tema:** **Volcán**\n"
                "- **🎨 Paleta:** [Vieja](http://www.lospec.com/palette-list/vieja/) (1 color)\n"
                "  - Colores (HEX): `#000000`\n",
                encoding="utf-8",
            )
            words_file = root / "words_es.txt"
            words_file.write_text("# comentario\nvolcan\nFaro\n", encoding="utf-8")

            http_get = _make_http_stub(
                word_response=OSError("API caída"),
                random_slugs=["vieja", "nueva"],
                palettes={"nueva": {"name": "Nueva", "author": "", "colors": ["112233"]}},
            )

            result = generate_challenge.create_weekly_challenge(
                root,
                date(2026, 12, 14),
                words_file=words_file,
                http_get=http_get,
                rng=random.Random(42),
            )

            self.assertTrue(result.created)
            self.assertEqual(result.theme, "Faro")
            self.assertEqual(result.palette.slug, "nueva")
            md_text = result.challenge_path.read_text(encoding="utf-8")
            self.assertIn("(1 color)", md_text)
            self.assertNotIn("Creador de la paleta:", md_text)

    def test_respects_manual_overrides_and_dry_run_without_writing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            http_get = _make_http_stub(
                palettes={"resurrect-64": {"name": "Resurrect 64", "author": "Kerrie Lake", "colors": ["2e222f", "ffffff"]}},
            )

            result = generate_challenge.create_weekly_challenge(
                root,
                date(2026, 12, 14),
                theme="Estación espacial",
                palette_slug="resurrect-64",
                http_get=http_get,
                dry_run=True,
            )

            self.assertFalse(result.created)
            self.assertEqual(result.reason, "dry_run")
            self.assertEqual(result.theme, "Estación espacial")
            self.assertIn("**Estación espacial**", result.markdown)
            self.assertFalse(result.challenge_path.exists())
            self.assertFalse(result.palette_path.exists())

    def test_skips_invalid_and_already_used_words_returned_by_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prev_dir = root / "PixelArt" / "2026" / "w50"
            prev_dir.mkdir(parents=True)
            (prev_dir / "challenge.md").write_text(
                "# 🏆 Reto Pixel Art - Semana 50 (2026)\n- **💡 Tema:** **Árbol**\n",
                encoding="utf-8",
            )
            http_get = _make_http_stub(
                word_response=["a", "dos palabras", "arbol", "brújula"],
                random_slugs=["test-pal"],
                palettes={"test-pal": {"name": "Test Pal", "colors": ["ffffff"]}},
            )

            result = generate_challenge.create_weekly_challenge(
                root,
                date(2026, 12, 14),
                http_get=http_get,
            )

            self.assertTrue(result.created)
            self.assertEqual(result.theme, "Brújula")

    def test_bundled_spanish_fallback_wordlist_is_populated_and_has_no_duplicates(self):
        words = [
            line.strip()
            for line in (ROOT_DIR / "scripts" / "words_es.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertGreaterEqual(len(words), 100)
        lowered = [w.lower() for w in words]
        self.assertEqual(len(lowered), len(set(lowered)))


def read_github_output(path: Path) -> dict:
    """Lee un archivo GITHUB_OUTPUT con `clave=valor` y `clave<<DELIMITADOR ... DELIMITADOR`."""
    outputs = {}
    lines = path.read_text(encoding="utf-8").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line:
            continue
        if "<<" in line and ("=" not in line or line.index("<<") < line.index("=")):
            key, delimiter = line.split("<<", 1)
            value_lines = []
            while lines[i] != delimiter:
                value_lines.append(lines[i])
                i += 1
            i += 1
            outputs[key] = "\n".join(value_lines)
        else:
            key, value = line.split("=", 1)
            outputs[key] = value
    return outputs


class GithubOutputTests(unittest.TestCase):
    """El generador deja en GITHUB_OUTPUT lo que necesita el workflow para publicar la Release."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.output_path = self.root / "github_output.txt"
        self.output_path.touch()
        patcher = mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(self.output_path)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._tmp.cleanup)

    def run_generator(self, *args, http_get=None):
        with contextlib.redirect_stdout(io.StringIO()):
            code = generate_challenge.main(["--root", str(self.root), *args], http_get=http_get)
        self.assertEqual(code, 0)
        return read_github_output(self.output_path)

    def test_new_challenge_leaves_release_tag_title_notes_and_palette_asset(self):
        http_get = _make_http_stub(
            word_response=["farol"],
            random_slugs=["ink-and-cream"],
            palettes={"ink-and-cream": {"name": "Ink and Cream", "author": "LNS", "colors": ["021a21", "e8dcd7"]}},
        )

        outputs = self.run_generator("--date", "2026-12-16", http_get=http_get)

        self.assertEqual(outputs["created"], "true")
        self.assertEqual(outputs["release_tag"], "2026-w51")
        self.assertEqual(outputs["release_title"], "Semana 51 (2026) — Farol")
        self.assertEqual(outputs["release_asset"], "ink-and-cream.pal")
        notes = outputs["release_notes"]
        self.assertIn("14 Diciembre 2026 - 20 Diciembre 2026", notes)
        self.assertIn("**Tema**: Farol", notes)
        self.assertIn("32 × 32 px", notes)
        self.assertIn("[Ink and Cream](https://lospec.com/palette-list/ink-and-cream) (2 colores)", notes)
        self.assertIn("`#021a21`, `#e8dcd7`", notes)
        self.assertIn("**Creador de la Paleta**: LNS", notes)
        self.assertIn("ink-and-cream.pal", notes)
        self.assertIn("https://alfocal.github.io/just-relax-and-have-fun/#/2026/w51", notes)
        self.assertGreater(notes.count("\n"), 3, "Las notas deben conservar sus saltos de línea")

    def test_existing_challenge_still_leaves_its_release_so_the_workflow_can_create_it_if_missing(self):
        week_dir = self.root / "PixelArt" / "2026" / "w50"
        week_dir.mkdir(parents=True)
        (week_dir / "challenge.md").write_text(
            "# 🏆 Reto Pixel Art - Semana 50 (2026)\n"
            "\n"
            "- **📅 Fechas:** 7 Diciembre 2026 - 13 Diciembre 2026\n"
            "- **💡 Tema:** **Iglesia**\n"
            "- **📏 Tamaño:** 32 × 32 píxeles\n"
            "- **🎨 Paleta:** [Homey Honey-12](https://lospec.com/palette-list/homey-honey-12) (1 color)\n"
            "  - Autor de la paleta: Qirlfriend\n"
            "  - Colores (HEX): `#291e1a`\n",
            encoding="utf-8",
        )

        def fail_if_called(*args, **kwargs):
            raise AssertionError("No debería hacer peticiones HTTP si la semana ya existe")

        outputs = self.run_generator("--date", "2026-12-07", http_get=fail_if_called)

        self.assertEqual(outputs["created"], "false")
        self.assertEqual(outputs["release_tag"], "2026-w50")
        self.assertEqual(outputs["release_title"], "Semana 50 (2026) — Iglesia")
        self.assertEqual(outputs["release_asset"], "homey-honey-12.pal")
        self.assertIn("(1 color)", outputs["release_notes"])
        self.assertIn("**Creador de la Paleta**: Qirlfriend", outputs["release_notes"])
        self.assertIn("https://alfocal.github.io/just-relax-and-have-fun/#/2026/w50", outputs["release_notes"])

    def test_dry_run_leaves_no_release(self):
        http_get = _make_http_stub(
            palettes={"resurrect-64": {"name": "Resurrect 64", "author": "Kerrie Lake", "colors": ["2e222f"]}},
        )

        outputs = self.run_generator(
            "--date", "2026-12-16", "--theme", "Faro", "--palette", "resurrect-64", "--dry-run",
            http_get=http_get,
        )

        self.assertEqual(outputs["created"], "false")
        self.assertNotIn("release_tag", outputs)


if __name__ == "__main__":
    unittest.main()
