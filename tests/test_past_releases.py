import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import past_releases  # noqa: E402


def challenge_md(week: int, theme: str, *, creator_line: str = "Creador de la paleta: Kerrie Lake") -> str:
    return (
        f"# 🏆 Reto Pixel Art - Semana {week} (2026)\n"
        "\n"
        "- **📅 Fechas:** 12 Octubre 2026 - 18 Octubre 2026\n"
        f"- **💡 Tema:** **{theme}**\n"
        "- **📏 Tamaño:** 32 × 32 píxeles\n"
        "- **🎨 Paleta:** [Resurrect 64](https://lospec.com/palette-list/resurrect-64) (2 colores)\n"
        f"  - {creator_line}\n"
        "  - Colores (HEX): `#2e222f`, `#ffffff`\n"
    )


class PastReleasesTestCase(unittest.TestCase):
    """`PixelArt/` temporal, con dobles para el historial de Git y la lista de Releases."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.pixelart = Path(self._tmp.name) / "PixelArt"
        self.commits = {}

    def add_challenge(self, year: int, week: int, theme: str, **kwargs) -> Path:
        week_dir = self.pixelart / str(year) / f"w{week:02d}"
        week_dir.mkdir(parents=True)
        path = week_dir / "challenge.md"
        path.write_text(challenge_md(week, theme, **kwargs), encoding="utf-8")
        self.commits[path] = f"sha-{year}-{week:02d}"
        return path

    def added_commit(self, path: Path):
        return self.commits.get(Path(path))

    def plan(self, existing_tags=()):
        return past_releases.plan_past_releases(
            self.pixelart, existing_tags=set(existing_tags), added_commit=self.added_commit
        )


class PlanTests(PastReleasesTestCase):
    def test_plans_weeks_without_release_from_oldest_to_newest_at_the_commit_that_added_them(self):
        self.add_challenge(2026, 44, "Viento")
        self.add_challenge(2026, 42, "Descanso")
        self.add_challenge(2026, 43, "Lluvia")

        plan = self.plan()

        self.assertEqual(
            [(item.release.tag, item.sha) for item in plan.releases],
            [("2026-w42", "sha-2026-42"), ("2026-w43", "sha-2026-43"), ("2026-w44", "sha-2026-44")],
        )

    def test_only_the_principal_has_a_release_even_when_the_week_has_three_extras(self):
        principal = self.add_challenge(2026, 42, "Descanso")
        original = self.plan()
        for n in range(1, 4):
            path = principal.parent / "_extras" / str(n) / "challenge.md"
            path.parent.mkdir(parents=True)
            path.write_text(challenge_md(42, f"Luna {n}"), encoding="utf-8")
            self.commits[path] = f"sha-extra-{n}"

        self.assertEqual(self.plan(), original)

    def test_skips_weeks_that_already_have_a_release(self):
        self.add_challenge(2026, 42, "Descanso")
        self.add_challenge(2026, 43, "Lluvia")

        plan = self.plan(existing_tags={"2026-w42"})

        self.assertEqual([item.release.tag for item in plan.releases], ["2026-w43"])

    def test_plans_nothing_when_every_week_already_has_its_release(self):
        self.add_challenge(2026, 42, "Descanso")
        self.add_challenge(2026, 43, "Lluvia")

        plan = self.plan(existing_tags={"2026-w42", "2026-w43"})

        self.assertEqual(plan.releases, [])

    def test_marks_only_the_newest_week_as_latest(self):
        self.add_challenge(2025, 52, "Nieve")
        self.add_challenge(2026, 1, "Año")
        self.add_challenge(2026, 2, "Hielo")

        plan = self.plan()

        self.assertEqual(
            [(item.release.tag, item.latest) for item in plan.releases],
            [("2025-w52", False), ("2026-w01", False), ("2026-w02", True)],
        )

    def test_marks_none_as_latest_when_the_newest_week_already_has_its_release(self):
        # La Release del Reto en curso ya existe: las pasadas no le quitan el puesto de latest
        self.add_challenge(2026, 42, "Descanso")
        self.add_challenge(2026, 51, "Frío")

        plan = self.plan(existing_tags={"2026-w51"})

        self.assertEqual([(item.release.tag, item.latest) for item in plan.releases], [("2026-w42", False)])

    def test_leaves_out_a_week_whose_challenge_is_not_committed_yet(self):
        self.add_challenge(2026, 42, "Descanso")
        uncommitted = self.add_challenge(2026, 43, "Lluvia")
        del self.commits[uncommitted]

        plan = self.plan()

        self.assertEqual([(item.release.tag, item.latest) for item in plan.releases], [("2026-w42", False)])
        self.assertEqual([tag for tag, _ in plan.skipped], ["2026-w43"])

    def test_old_challenge_with_autor_de_la_paleta_gets_notes_with_the_palette_creator(self):
        self.add_challenge(2026, 42, "Descanso", creator_line="Autor de la paleta: Kerrie Lake")

        [item] = self.plan().releases

        self.assertEqual(item.release.title, "Semana 42 (2026) — Descanso")
        self.assertIn("- **Creador de la Paleta**: Kerrie Lake", item.release.notes)
        self.assertEqual(item.release.asset_name, "resurrect-64.pal")


class MainTests(PastReleasesTestCase):
    def setUp(self):
        super().setUp()
        self.created = []

    def create_release(self, item, asset_path):
        # Doble de `gh release create`: el .pal adjunto solo existe mientras dura la llamada
        asset = (asset_path.name, asset_path.read_bytes()) if asset_path else None
        self.created.append((item.release.tag, item.sha, item.release.title, item.latest, asset))

    def run_main(self, *args, existing_tags=()):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = past_releases.main(
                ["--pixelart", str(self.pixelart), *args],
                existing_tags=lambda: set(existing_tags),
                added_commit=self.added_commit,
                create_release=self.create_release,
            )
        return code, out.getvalue()

    def test_dry_run_prints_the_plan_without_creating_anything(self):
        self.add_challenge(2026, 42, "Descanso")
        self.add_challenge(2026, 43, "Lluvia")

        code, output = self.run_main("--dry-run")

        self.assertEqual(code, 0)
        self.assertEqual(self.created, [])
        self.assertIn("2026-w42", output)
        self.assertIn("sha-2026-42", output)
        self.assertIn("Semana 43 (2026) — Lluvia", output)
        self.assertIn("latest", output)

    def test_creates_the_releases_in_order_with_the_palette_attached_under_its_download_name(self):
        self.add_challenge(2026, 42, "Descanso")
        self.add_challenge(2026, 43, "Lluvia")

        code, _ = self.run_main(existing_tags={"2026-w41"})

        pal = b"JASC-PAL\r\n0100\r\n2\r\n46 34 47\r\n255 255 255\r\n"
        self.assertEqual(code, 0)
        self.assertEqual(self.created, [
            ("2026-w42", "sha-2026-42", "Semana 42 (2026) — Descanso", False, ("resurrect-64.pal", pal)),
            ("2026-w43", "sha-2026-43", "Semana 43 (2026) — Lluvia", True, ("resurrect-64.pal", pal)),
        ])

    def test_running_again_creates_nothing(self):
        self.add_challenge(2026, 42, "Descanso")

        code, output = self.run_main(existing_tags={"2026-w42"})

        self.assertEqual(code, 0)
        self.assertEqual(self.created, [])
        self.assertIn("No hay Releases que crear", output)


if __name__ == "__main__":
    unittest.main()
