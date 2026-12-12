"""Pruebas del feed Atom de los Retos (`docs/feed.xml`), parte del Aviso semanal.

Usan el andamiaje de `test_build_gallery.py`: el constructor de la galería se
ejecuta sobre un repositorio temporal con su propio `PixelArt/`.
"""

import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date
from pathlib import Path

from test_build_gallery import GalleryBuild

A = "{http://www.w3.org/2005/Atom}"
TAG = "tag:alfocal.github.io,2026:just-relax-and-have-fun:"
GALLERY = "https://alfocal.github.io/just-relax-and-have-fun/"
RFC3339 = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")
IRI = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:\S+$")
TEXT_TYPES = {"text", "html", "xhtml"}

MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
         "Septiembre", "Octubre", "Noviembre", "Diciembre"]


def challenge_md(year, week, tema="Iglesia", creator_line="  - Creador de la paleta: Qirlfriend\n"):
    """Ficha de un Reto con el formato que escribe el generador semanal."""
    start = date.fromisocalendar(year, week, 1)
    end = date.fromisocalendar(year, week, 7)
    return (
        f"# 🏆 Reto Pixel Art - Semana {week} ({year})\n"
        "\n"
        f"- **📅 Fechas:** {start.day} {MESES[start.month - 1]} {start.year}"
        f" - {end.day} {MESES[end.month - 1]} {end.year}\n"
        f"- **💡 Tema:** **{tema}**\n"
        "- **📏 Tamaño:** 32 × 32 píxeles\n"
        "- **🎨 Paleta:** [Homey Honey-12](https://lospec.com/palette-list/homey-honey-12) (2 colores)\n"
        f"{creator_line}"
        "  - Colores (HEX): `#291e1a`, `#5a3428`\n"
    )


def git(repo, *args, when=None):
    """Git aislado de la configuración de quien ejecuta las pruebas."""
    env = {
        "GIT_AUTHOR_NAME": "Prueba",
        "GIT_AUTHOR_EMAIL": "prueba@example.com",
        "GIT_COMMITTER_NAME": "Prueba",
        "GIT_COMMITTER_EMAIL": "prueba@example.com",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
        "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
        "HOME": str(repo),
    }
    if when:
        env["GIT_AUTHOR_DATE"] = when
        env["GIT_COMMITTER_DATE"] = when
    subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)


class AtomAssertions(unittest.TestCase):
    """Reglas obligatorias de Atom 1.0 (RFC 4287), sin dependencias."""

    def assert_date(self, el, where):
        self.assertIsNotNone(el, msg=f"{where}: falta la fecha")
        self.assertRegex(el.text or "", RFC3339, msg=f"{where}: fecha no RFC 3339")

    def assert_text_construct(self, el, where):
        self.assertIsNotNone(el, msg=f"{where}: falta el texto")
        self.assertIn(el.get("type", "text"), TEXT_TYPES, msg=where)
        self.assertTrue((el.text or "").strip(), msg=f"{where}: texto vacío")

    def assert_one(self, parent, tag, where):
        found = parent.findall(A + tag)
        self.assertEqual(len(found), 1, msg=f"{where}: debe haber exactamente un atom:{tag}")
        return found[0]

    def assert_links(self, parent, where):
        links = parent.findall(A + "link")
        for link in links:
            self.assertRegex(link.get("href", ""), IRI, msg=f"{where}: link sin href IRI")
        alternates = Counter(
            (l.get("type"), l.get("hreflang")) for l in links if l.get("rel", "alternate") == "alternate"
        )
        self.assertTrue(all(n == 1 for n in alternates.values()), msg=f"{where}: alternates repetidos")
        return links

    def assert_valid_atom(self, raw):
        self.assertTrue(raw.startswith('<?xml version="1.0" encoding="utf-8"?>'))
        feed = ET.fromstring(raw)
        self.assertEqual(feed.tag, A + "feed")

        self.assertRegex(self.assert_one(feed, "id", "feed").text or "", IRI)
        self.assert_text_construct(self.assert_one(feed, "title", "feed"), "feed/title")
        self.assert_date(self.assert_one(feed, "updated", "feed"), "feed/updated")
        self.assertLessEqual(len(feed.findall(A + "subtitle")), 1)
        links = self.assert_links(feed, "feed")
        self.assertTrue(any(l.get("rel") == "self" for l in links), msg="feed sin link self")

        feed_has_author = bool(feed.findall(A + "author"))
        for author in feed.findall(A + "author"):
            self.assert_one(author, "name", "feed/author")

        entries = feed.findall(A + "entry")
        ids = [e.findtext(A + "id") for e in entries]
        self.assertEqual(len(ids), len(set(ids)), msg="ids de entrada repetidos")
        for entry in entries:
            where = f"entry {entry.findtext(A + 'id')}"
            self.assertRegex(self.assert_one(entry, "id", where).text or "", IRI)
            self.assert_text_construct(self.assert_one(entry, "title", where), where + "/title")
            self.assert_date(self.assert_one(entry, "updated", where), where + "/updated")
            for published in entry.findall(A + "published"):
                self.assert_date(published, where + "/published")
            self.assertLessEqual(len(entry.findall(A + "published")), 1)
            self.assertLessEqual(len(entry.findall(A + "summary")), 1)
            links = self.assert_links(entry, where)
            has_alternate = any(l.get("rel", "alternate") == "alternate" for l in links)
            self.assertTrue(has_alternate or entry.find(A + "content") is not None, msg=where)
            if not feed_has_author:
                self.assertTrue(entry.findall(A + "author"), msg=f"{where}: sin autor")
        return feed


class FeedTest(AtomAssertions):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.gallery = GalleryBuild(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def add_artwork(self, year, week, author, filename):
        path = self.gallery.root / "PixelArt" / str(year) / week / author / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")

    def build_feed(self):
        self.gallery.run()
        raw = (self.gallery.root / "docs" / "feed.xml").read_text(encoding="utf-8")
        return self.assert_valid_atom(raw)

    def test_one_entry_per_challenge_never_per_artwork(self):
        self.gallery.add_challenge("2026", "w50", challenge_md(2026, 50))
        self.add_artwork(2026, "w50", "ana", "iglesia.png")
        self.add_artwork(2026, "w50", "zoe", "campanario.png")
        self.add_artwork(2026, "w50", "zoe", "torre.png")

        entries = self.build_feed().findall(A + "entry")

        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry.findtext(A + "id"), TAG + "2026/w50")
        self.assertEqual(entry.findtext(A + "title"), "Semana 50 (2026) — Iglesia")
        self.assertEqual(
            entry.findtext(A + "summary"),
            "Tema: Iglesia · Paleta: Homey Honey-12 (2 colores), de Qirlfriend"
            " · Fechas: 7 Diciembre 2026 - 13 Diciembre 2026",
        )
        alternate = entry.find(A + "link[@rel='alternate']")
        self.assertEqual(alternate.get("href"), GALLERY + "#/2026/w50")
        self.assertEqual(alternate.get("type"), "text/html")

    def test_entry_mentions_who_proposed_the_theme_and_the_palette(self):
        md = challenge_md(2026, 51, tema="Brújula").replace(
            "- **📏 Tamaño:**", "  - Propuesto por @ana\n- **📏 Tamaño:**"
        ).replace("  - Creador de la paleta:", "  - Propuesta por @bea\n  - Creador de la paleta:")
        self.gallery.add_challenge("2026", "w51", md)

        entry = self.build_feed().find(A + "entry")

        self.assertEqual(
            entry.findtext(A + "summary"),
            "Tema: Brújula, propuesto por @ana"
            " · Paleta: Homey Honey-12 (2 colores), de Qirlfriend, propuesta por @bea"
            " · Fechas: 14 Diciembre 2026 - 20 Diciembre 2026",
        )

    def test_publishes_only_the_latest_52_challenges_newest_first(self):
        for year, week in [(2025, n) for n in range(1, 53)] + [(2026, 1), (2026, 2)]:
            self.gallery.add_challenge(str(year), f"w{week:02d}", challenge_md(year, week))

        entries = self.build_feed().findall(A + "entry")

        weeks = [e.findtext(A + "id").removeprefix(TAG) for e in entries]
        self.assertEqual(len(weeks), 52)
        self.assertEqual(weeks[:3], ["2026/w02", "2026/w01", "2025/w52"])
        self.assertEqual(weeks[-1], "2025/w03")
        self.assertNotIn("2025/w02", weeks)

    def test_without_git_history_the_date_is_monday_at_the_cron_hour(self):
        self.gallery.add_challenge("2026", "w50", challenge_md(2026, 50))
        self.gallery.add_challenge("2026", "w27", challenge_md(2026, 27))

        feed = self.build_feed()

        dates = {
            e.findtext(A + "id").removeprefix(TAG): (e.findtext(A + "published"), e.findtext(A + "updated"))
            for e in feed.findall(A + "entry")
        }
        # Lunes 7 de diciembre y 29 de junio de 2026 a las 07:13 UTC, sin cambio de hora
        self.assertEqual(dates["2026/w50"], ("2026-12-07T07:13:00Z", "2026-12-07T07:13:00Z"))
        self.assertEqual(dates["2026/w27"], ("2026-06-29T07:13:00Z", "2026-06-29T07:13:00Z"))
        self.assertEqual(feed.findtext(A + "updated"), "2026-12-07T07:13:00Z")

    def test_weeks_without_challenge_md_are_not_challenges(self):
        self.gallery.add_challenge("2026", "w49", challenge_md(2026, 49))
        self.add_artwork(2026, "w50", "ana", "iglesia.png")

        entries = self.build_feed().findall(A + "entry")

        self.assertEqual([e.findtext(A + "id") for e in entries], [TAG + "2026/w49"])

    def test_identical_between_builds(self):
        self.gallery.add_challenge("2026", "w50", challenge_md(2026, 50))
        self.gallery.add_challenge("2026", "w49", challenge_md(2026, 49, tema="Faro"))

        first = (self.gallery.root / "docs" / "feed.xml")
        self.build_feed()
        before = first.read_text(encoding="utf-8")
        self.build_feed()

        self.assertEqual(first.read_text(encoding="utf-8"), before)
        self.assertIn(f"<id>{TAG}feed</id>", before)

    def test_feed_without_challenges_is_valid_atom(self):
        (self.gallery.root / "PixelArt").mkdir()

        feed = self.build_feed()

        self.assertEqual(feed.findall(A + "entry"), [])


class FeedArrivalFromGitTest(AtomAssertions):
    def test_the_date_is_the_commit_that_added_challenge_md(self):
        with tempfile.TemporaryDirectory() as tmp:
            gallery = GalleryBuild(Path(tmp))
            gallery.add_challenge("2026", "w50", challenge_md(2026, 50))
            git(gallery.root, "init", "-q", "-b", "main")
            git(gallery.root, "add", "PixelArt")
            git(gallery.root, "commit", "-q", "-m", "Reto", when="2026-12-07T08:21:44+01:00")
            # Un cambio posterior en la ficha no mueve la fecha de llegada
            ficha = gallery.root / "PixelArt" / "2026" / "w50" / "challenge.md"
            ficha.write_text(challenge_md(2026, 50, tema="Catedral"), encoding="utf-8")
            git(gallery.root, "commit", "-q", "-am", "Cambia el Tema", when="2026-12-08T10:00:00+01:00")

            gallery.run()
            raw = (gallery.root / "docs" / "feed.xml").read_text(encoding="utf-8")

        entry = self.assert_valid_atom(raw).find(A + "entry")
        self.assertEqual(entry.findtext(A + "published"), "2026-12-07T07:21:44Z")
        self.assertEqual(entry.findtext(A + "updated"), "2026-12-07T07:21:44Z")
        self.assertEqual(entry.findtext(A + "title"), "Semana 50 (2026) — Catedral")


if __name__ == "__main__":
    unittest.main()
